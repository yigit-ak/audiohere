package dev.audiohere.stream

/** Where captured frames go: UDP over Wi-Fi, or the control socket over USB. */
interface AudioSink {
  fun send(payload: ByteArray, muted: Boolean)

  fun close()
}

/**
 * Frames each audio packet as `0x00`, u16 length, packet, and hands it to [write] (the control
 * socket). A failed write throws, which makes the engine reconnect.
 */
class TcpAudioSink(private val session: Int, private val write: (ByteArray, Int) -> Unit) :
    AudioSink {
  private val packet = ByteArray(Protocol.HEADER_BYTES + Protocol.FRAME_BYTES)
  private val frame = ByteArray(PREFIX_BYTES + packet.size)
  private var seq = 0

  override fun send(payload: ByteArray, muted: Boolean) {
    val n = Protocol.packAudio(packet, session, seq, payload, muted)
    seq++
    frame[0] = 0
    frame[1] = (n shr 8).toByte()
    frame[2] = n.toByte()
    System.arraycopy(packet, 0, frame, PREFIX_BYTES, n)
    write(frame, PREFIX_BYTES + n)
  }

  override fun close() {
    // The socket belongs to ControlClient.
  }

  private companion object {
    const val PREFIX_BYTES = 3
  }
}
