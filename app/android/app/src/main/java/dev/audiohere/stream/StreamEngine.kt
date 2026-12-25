package dev.audiohere.stream

import android.content.Context
import android.os.Build

class StreamConfig(
    val host: String,
    val port: Int,
    val token: String,
    val source: String,
    val voiceProcessing: Boolean,
    val mode: String,
)

/**
 * Connects, then streams frames from a FrameSource to the PC (mic mode) or plays the PC's audio
 * (speaker mode). StreamService hosts it.
 */
object StreamEngine {
  private var thread: Thread? = null
  private lateinit var appContext: Context
  @Volatile private var control: ControlClient? = null
  @Volatile private var stopping = false
  @Volatile private var muted = false
  @Volatile private var mutedByFocusLoss = false
  @Volatile private var player: SpeakerPlayer? = null

  @Synchronized
  fun start(cfg: StreamConfig, context: Context) {
    appContext = context.applicationContext
    stopInternal()
    stopping = false
    // A mute that the user did not ask for does not carry over to the next session.
    if (mutedByFocusLoss) muted = false
    mutedByFocusLoss = false
    StreamState.reset()
    StreamState.update { it.copy(state = "connecting", muted = muted, mode = cfg.mode) }
    thread = Thread({ run(cfg) }, "audiohere-stream").also { it.start() }
  }

  @Synchronized
  fun stop() {
    stopInternal()
    StreamState.reset()
  }

  fun setMute(on: Boolean) {
    // Unmuting takes audio focus back; if that is refused (a call), stay muted.
    if (!on && player?.requestFocus() == false) return
    mutedByFocusLoss = false
    muted = on
    player?.muted = on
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

  /** Another app took over audio: keep the session, muted until the user unmutes. */
  private fun muteForFocusLoss() {
    // Called on the main thread, where network writes are not allowed.
    Thread {
          if (!muted) {
            setMute(true)
            mutedByFocusLoss = true
          }
        }
        .start()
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
      var receiver: AudioReceiver? = null
      val speaker = cfg.mode == Protocol.MODE_SPEAKER
      val jb = if (speaker) JitterBuffer() else null
      try {
        val device = Build.MODEL ?: "android"
        val w = client.connect(device, cfg.mode)
        control = client
        client.onPcMute = { on -> StreamState.update { it.copy(pcMuted = on) } }
        if (jb != null) {
          receiver = AudioReceiver(client.peer, w.udpPort, w.session)
          receiver.start(jb)
          val p = SpeakerPlayer(appContext, jb, ::muteForFocusLoss, client::close)
          player = p
          p.muted = muted
          p.start()
        } else {
          sender = AudioSender(client.peer, w.udpPort, w.session)
          source =
              if (cfg.source == "tone") ToneSource()
              else MicSource(appContext, cfg.voiceProcessing)
          source.start()
        }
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
                      val ts = System.currentTimeMillis()
                      if (jb == null) {
                        c.send(Protocol.ping(ts))
                      } else {
                        val bufMs = jb.depthFrames() * Protocol.FRAME_MS
                        val lost = jb.lost
                        val late = jb.late
                        StreamState.update { it.copy(bufMs = bufMs, lost = lost, late = late) }
                        c.send(Protocol.ping(ts, bufMs, lost, late))
                      }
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

        if (source != null && sender != null) {
          val buf = ByteArray(Protocol.FRAME_BYTES)
          while (!stopping && !Thread.currentThread().isInterrupted) {
            if (source.read(buf) < 0) break
            if (stopping) break
            LevelMeter.onFrame(buf)
            sender.send(buf, muted)
          }
        } else {
          // Playback runs on its own threads until the control channel ends.
          reader.join()
          if (StreamState.get().state == "error") {
            pinger.interrupt()
            return
          }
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
        player?.stop()
        player = null
        receiver?.close()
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
