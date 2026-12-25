package dev.audiohere.stream

import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException
import org.json.JSONObject

class ControlException(val code: String) : Exception(code)

/** [mode] is null when the receiver predates speaker mode. */
class Welcome(val session: Int, val udpPort: Int, val jitterMs: Int, val mode: String?)

/** TCP control channel. All reads happen on the thread that calls [readLoop]. */
class ControlClient(private val host: String, private val port: Int, private val token: String) {
  private val socket = Socket()
  private lateinit var reader: BufferedReader
  private lateinit var out: OutputStream
  private val writeLock = Any()
  @Volatile private var speaker = false

  @Volatile var lastPongAt = 0L
  @Volatile var onPcMute: (Boolean) -> Unit = {}

  val peer: java.net.InetAddress
    get() = socket.inetAddress

  private fun readLine(): String? {
    val line = reader.readLine() ?: return null
    if (line.length > Protocol.MAX_LINE) throw ControlException("network")
    return line
  }

  fun connect(device: String, mode: String): Welcome {
    speaker = mode == Protocol.MODE_SPEAKER
    try {
      socket.tcpNoDelay = true
      socket.connect(InetSocketAddress(host, port), 5000)
      socket.soTimeout = 5000
      reader = BufferedReader(InputStreamReader(socket.getInputStream(), Charsets.UTF_8))
      out = socket.getOutputStream()
      val ch = JSONObject(readLine() ?: throw ControlException("network"))
      if (ch.optString("t") != "challenge") throw ControlException("network")
      if (ch.optInt("v") != Protocol.VERSION) throw ControlException("version")
      send(Protocol.hello(device, Protocol.computeMac(token, ch.getString("nonce")), mode))
      while (true) {
        val m = JSONObject(readLine() ?: throw ControlException("network"))
        when (m.optString("t")) {
          "welcome" -> {
            lastPongAt = System.nanoTime()
            val accepted = if (m.has("mode")) m.getString("mode") else null
            if (speaker && accepted != Protocol.MODE_SPEAKER) {
              // An older receiver would wait for microphone audio; leave cleanly.
              runCatching { send(Protocol.bye()) }
              throw ControlException("unsupported")
            }
            return Welcome(
                m.getLong("session").toInt(),
                m.getInt("udp_port"),
                m.optInt("jitter_ms", 30),
                accepted)
          }
          "error" -> throw ControlException(m.optString("code", "network"))
        }
      }
    } catch (e: ControlException) {
      close()
      throw e
    } catch (e: Exception) {
      close()
      throw ControlException("network")
    }
  }

  fun send(line: String) {
    synchronized(writeLock) {
      out.write((line + "\n").toByteArray(Charsets.UTF_8))
      out.flush()
    }
  }

  /** Blocks, handling pongs and pc_mute, until the socket closes or fails. */
  fun readLoop() {
    socket.soTimeout = 500
    while (!socket.isClosed) {
      val line =
          try {
            readLine()
          } catch (_: SocketTimeoutException) {
            continue
          } catch (_: Exception) {
            return
          } ?: return
      val m = try { JSONObject(line) } catch (_: Exception) { continue }
      when (m.optString("t")) {
        "pong" -> {
          lastPongAt = System.nanoTime()
          val rtt = (System.currentTimeMillis() - m.optLong("ts")).toInt().coerceAtLeast(0)
          StreamState.update {
            // In speaker mode the phone measures playout itself and the pong carries zeros.
            if (speaker) it.copy(rttMs = rtt)
            else
                it.copy(
                    rttMs = rtt,
                    bufMs = m.optInt("buf_ms"),
                    lost = m.optLong("lost"),
                    late = m.optLong("late"))
          }
        }
        "pc_mute" -> onPcMute(m.optBoolean("on"))
        "error" -> {
          StreamState.update { it.copy(state = "error", error = m.optString("code", "network")) }
          return
        }
        "bye" -> return
      }
    }
  }

  fun close() {
    try {
      socket.close()
    } catch (_: Exception) {}
  }
}
