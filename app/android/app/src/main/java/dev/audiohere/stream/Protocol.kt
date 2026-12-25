package dev.audiohere.stream

import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import org.json.JSONObject

object Protocol {
  const val VERSION = 1
  const val MAGIC = 0x504D
  const val RATE = 48000
  const val FRAME_MS = 10
  const val FRAME_BYTES = 960
  const val HEADER_BYTES = 12
  const val FLAG_MUTED = 1
  const val MAX_LINE = 4096

  fun normalizeToken(token: String): String = token.trim().uppercase()

  /** Writes the packet into buf and returns its length. buf must hold HEADER_BYTES + FRAME_BYTES. */
  fun packAudio(
      buf: ByteArray,
      session: Int,
      seq: Int,
      payload: ByteArray?,
      muted: Boolean,
  ): Int {
    val bb = ByteBuffer.wrap(buf).order(ByteOrder.BIG_ENDIAN)
    bb.putShort(MAGIC.toShort())
    bb.put(VERSION.toByte())
    bb.put(if (muted) FLAG_MUTED.toByte() else 0)
    bb.putInt(session)
    bb.putInt(seq)
    if (muted || payload == null) return HEADER_BYTES
    System.arraycopy(payload, 0, buf, HEADER_BYTES, FRAME_BYTES)
    return HEADER_BYTES + FRAME_BYTES
  }

  fun packAudio(session: Int, seq: Int, payload: ByteArray?, muted: Boolean): ByteArray {
    val buf = ByteArray(HEADER_BYTES + FRAME_BYTES)
    val n = packAudio(buf, session, seq, payload, muted)
    return buf.copyOf(n)
  }

  fun computeMac(token: String, nonceHex: String): String {
    val mac = Mac.getInstance("HmacSHA256")
    mac.init(SecretKeySpec(normalizeToken(token).toByteArray(Charsets.US_ASCII), "HmacSHA256"))
    val nonce = ByteArray(nonceHex.length / 2) { nonceHex.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
    return mac.doFinal(nonce).joinToString("") { "%02x".format(it) }
  }

  fun hello(device: String, mac: String, tcpAudio: Boolean = false): String =
      JSONObject()
          .apply { if (tcpAudio) put("audio", "tcp") }
          .put("t", "hello")
          .put("v", VERSION)
          .put("device", device)
          .put("mac", mac)
          .put("rate", RATE)
          .put("ch", 1)
          .put("fmt", "s16le")
          .put("frame_ms", FRAME_MS)
          .toString()

  fun ping(ts: Long): String = JSONObject().put("t", "ping").put("ts", ts).toString()
  fun mute(on: Boolean): String = JSONObject().put("t", "mute").put("on", on).toString()
  fun bye(): String = JSONObject().put("t", "bye").toString()
}
