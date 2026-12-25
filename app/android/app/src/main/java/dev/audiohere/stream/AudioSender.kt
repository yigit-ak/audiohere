package dev.audiohere.stream

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress

class AudioSender(host: InetAddress, port: Int, private val session: Int) : AudioSink {
  private val socket = DatagramSocket().apply { connect(host, port) }
  private val buf = ByteArray(Protocol.HEADER_BYTES + Protocol.FRAME_BYTES)
  private val packet = DatagramPacket(buf, buf.size)
  private var seq = 0

  override fun send(payload: ByteArray, muted: Boolean) {
    val n = Protocol.packAudio(buf, session, seq, payload, muted)
    seq++
    packet.setData(buf, 0, n)
    try {
      socket.send(packet)
    } catch (_: java.io.IOException) {
      // UDP is lossy by design; the control channel detects a dead link.
    }
  }

  override fun close() = socket.close()
}
