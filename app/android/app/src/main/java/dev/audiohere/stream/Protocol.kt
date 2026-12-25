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
  const val FLAG_PROBE = 2
  const val MAX_LINE = 4096
  const val MODE_MIC = "mic"
  const val MODE_SPEAKER = "speaker"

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

  /** Writes a header-only probe, which tells the receiver where to send audio. */
  fun packProbe(buf: ByteArray, session: Int): Int {
    val bb = ByteBuffer.wrap(buf).order(ByteOrder.BIG_ENDIAN)
    bb.putShort(MAGIC.toShort())
    bb.put(VERSION.toByte())
    bb.put(FLAG_PROBE.toByte())
    bb.putInt(session)
    bb.putInt(0)
    return HEADER_BYTES
  }

  /**
   * Checks a received audio packet of [len] bytes. Returns -1 if it is not valid for this session,
   * 0 if it is muted and [FRAME_BYTES] if audio follows the header.
   */
  fun parseAudio(buf: ByteArray, len: Int, session: Int): Int {
    if (len < HEADER_BYTES) return -1
    val bb = ByteBuffer.wrap(buf).order(ByteOrder.BIG_ENDIAN)
    if (bb.getShort(0).toInt() != MAGIC || bb.get(2).toInt() != VERSION) return -1
    if (bb.getInt(4) != session) return -1
    val flags = bb.get(3).toInt()
    if (flags and FLAG_PROBE != 0) return -1
    val payload = if (flags and FLAG_MUTED != 0) 0 else FRAME_BYTES
    return if (len == HEADER_BYTES + payload) payload else -1
  }

  /** The sequence number of a packet accepted by [parseAudio]. */
  fun seqOf(buf: ByteArray): Int = ByteBuffer.wrap(buf).order(ByteOrder.BIG_ENDIAN).getInt(8)

  fun computeMac(token: String, nonceHex: String): String {
    val mac = Mac.getInstance("HmacSHA256")
    mac.init(SecretKeySpec(normalizeToken(token).toByteArray(Charsets.US_ASCII), "HmacSHA256"))
    val nonce = ByteArray(nonceHex.length / 2) { nonceHex.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
    return mac.doFinal(nonce).joinToString("") { "%02x".format(it) }
  }

  fun hello(device: String, mac: String, mode: String): String =
      JSONObject()
          .put("t", "hello")
          .put("v", VERSION)
          .put("device", device)
          .put("mac", mac)
          .put("rate", RATE)
          .put("ch", 1)
          .put("fmt", "s16le")
          .put("frame_ms", FRAME_MS)
          .put("mode", mode)
          .toString()

  fun ping(ts: Long): String = JSONObject().put("t", "ping").put("ts", ts).toString()

  /** Speaker mode ping, carrying the phone's playout statistics. */
  fun ping(ts: Long, bufMs: Int, lost: Long, late: Long): String =
      JSONObject()
          .put("t", "ping")
          .put("ts", ts)
          .put("buf_ms", bufMs)
          .put("lost", lost)
          .put("late", late)
          .toString()

  fun mute(on: Boolean): String = JSONObject().put("t", "mute").put("on", on).toString()
  fun bye(): String = JSONObject().put("t", "bye").toString()
}
