package dev.audiohere.stream

import android.content.Context
import android.os.Build

class StreamConfig(
    val host: String,
    val port: Int,
    val token: String,
    val source: String,
    val voiceProcessing: Boolean,
)

/** Connects, then streams frames from a FrameSource. S4 hosts this inside StreamService. */
object StreamEngine {
  private var thread: Thread? = null
  private lateinit var appContext: Context
  @Volatile private var control: ControlClient? = null
  @Volatile private var stopping = false
  @Volatile private var muted = false

  @Synchronized
  fun start(cfg: StreamConfig, context: Context) {
    appContext = context.applicationContext
    stopInternal()
    stopping = false
    StreamState.reset()
    StreamState.update { it.copy(state = "connecting", muted = muted) }
    thread = Thread({ run(cfg) }, "audiohere-capture").also { it.start() }
  }

  @Synchronized
  fun stop() {
    stopInternal()
    StreamState.reset()
  }

  fun setMute(on: Boolean) {
    muted = on
    StreamState.update { it.copy(muted = on) }
    try {
      control?.send(Protocol.mute(on))
    } catch (_: Exception) {}
  }

  private fun stopInternal() {
    stopping = true
    val c = control
    try {
      c?.send(Protocol.bye())
    } catch (_: Exception) {}
    c?.close()
    thread?.interrupt()
    try {
      thread?.join(1500)
    } catch (_: InterruptedException) {}
    thread = null
    control = null
    LevelMeter.reset()
  }

  private fun fail(code: String) {
    if (!stopping) StreamState.update { it.copy(state = "error", error = code) }
  }

  private fun run(cfg: StreamConfig) {
    var attempt = 0
    while (!stopping) {
      val client = ControlClient(cfg.host, cfg.port, cfg.token)
      var source: FrameSource? = null
      var sender: AudioSender? = null
      try {
        val device = Build.MODEL ?: "android"
        val w = client.connect(device)
        control = client
        // The receiver reports PC mute on connect only when it is on.
        StreamState.update { it.copy(pcMuted = false) }
        client.onPcMute = { on -> StreamState.update { it.copy(pcMuted = on) } }
        sender = AudioSender(client.peer, w.udpPort, w.session)
        source =
            if (cfg.source == "tone") ToneSource()
            else
                MicSource(appContext, cfg.voiceProcessing) {
                  MicSource.releasesWhileMuted(Build.VERSION.SDK_INT) &&
                      (muted || StreamState.get().pcMuted)
                }
        source.start()
        StreamState.update { it.copy(state = "streaming", error = null) }
        attempt = 0
        if (muted) client.send(Protocol.mute(true))

        val c = client
        val reader = Thread({ c.readLoop(); c.close() }, "audiohere-control").also { it.start() }
        val pinger =
            Thread(
                {
                  try {
                    while (!Thread.currentThread().isInterrupted) {
                      c.send(Protocol.ping(System.currentTimeMillis()))
                      Thread.sleep(1000)
                      if ((System.nanoTime() - c.lastPongAt) > 3_000_000_000L) {
                        c.close()
                        return@Thread
                      }
                    }
                  } catch (_: Exception) {
                    c.close()
                  }
                },
                "audiohere-ping")
                .also { it.start() }

        val buf = ByteArray(Protocol.FRAME_BYTES)
        while (!stopping && !Thread.currentThread().isInterrupted) {
          if (source.read(buf) < 0) break
          if (stopping) break
          LevelMeter.onFrame(buf)
          sender.send(buf, muted)
        }
        pinger.interrupt()
        reader.interrupt()
      } catch (e: ControlException) {
        if (stopping) return
        if (e.code != "network") {
          fail(e.code)
          return
        }
      } catch (_: Exception) {
        // fall through to reconnect
      } finally {
        LevelMeter.reset()
        source?.stop()
        sender?.close()
        client.close()
      }
      if (stopping) return
      attempt++
      StreamState.update { it.copy(state = "reconnecting", error = "network") }
      try {
        Thread.sleep(minOf(500L shl (attempt - 1).coerceAtMost(4), 5000L))
      } catch (_: InterruptedException) {
        return
      }
    }
  }
}
