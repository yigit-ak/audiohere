package dev.audiohere.stream

import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.SocketTimeoutException

/** Speaker mode audio: probes the receiver and feeds the packets it sends into a [JitterBuffer]. */
class AudioReceiver(host: InetAddress, port: Int, private val session: Int) {
  // Connected, so only packets from the receiver's address are delivered.
  private val socket =
      DatagramSocket().apply {
        connect(host, port)
        soTimeout = 200
      }

  fun start(jb: JitterBuffer) {
    Thread({ run(jb) }, "audiohere-receive").start()
  }

  fun close() = socket.close()

  private fun run(jb: JitterBuffer) {
    val probe = ByteArray(Protocol.HEADER_BYTES)
    val probePacket = DatagramPacket(probe, Protocol.packProbe(probe, session))
    // One spare byte, so that an oversized packet is not truncated into a valid one.
    val buf = ByteArray(Protocol.HEADER_BYTES + Protocol.FRAME_BYTES + 1)
    val packet = DatagramPacket(buf, buf.size)

    repeat(3) {
      sendProbe(probePacket)
      Thread.sleep(20)
    }
    var probedAt = System.nanoTime()
    while (!socket.isClosed) {
      if (System.nanoTime() - probedAt >= 1_000_000_000L) {
        sendProbe(probePacket)
        probedAt = System.nanoTime()
      }
      try {
        packet.length = buf.size
        socket.receive(packet)
      } catch (_: SocketTimeoutException) {
        continue
      } catch (_: IOException) {
        continue // closed (the loop ends) or a transient network error
      }
      val n = Protocol.parseAudio(buf, packet.length, session)
      if (n < 0) continue
      val payload =
          if (n == 0) null else buf.copyOfRange(Protocol.HEADER_BYTES, Protocol.HEADER_BYTES + n)
      jb.push(Protocol.seqOf(buf), payload)
    }
  }

  private fun sendProbe(packet: DatagramPacket) {
    try {
      socket.send(packet)
    } catch (_: IOException) {
      // UDP is lossy by design; the next probe follows within a second.
    }
  }
}
