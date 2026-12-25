package dev.audiohere.stream

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.ServerSocket
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

/** The speaker mode handshake and UDP path against a fake receiver on the loopback interface. */
class SpeakerSessionTest {
  private val loopback = InetAddress.getLoopbackAddress()

  /** Accepts one client; the future yields every message type it sent. */
  private fun fakeReceiver(welcomeMode: String?): Pair<Int, CompletableFuture<List<String>>> {
    val server = ServerSocket(0, 1, loopback)
    val seen =
        CompletableFuture.supplyAsync {
          server.use {
            it.accept().use { s ->
              val input = s.getInputStream().bufferedReader()
              val out = s.getOutputStream()
              fun send(m: JSONObject) = out.write("$m\n".toByteArray())
              send(JSONObject().put("t", "challenge").put("v", 1).put("nonce", "00ff"))
              val hello = JSONObject(input.readLine())
              val welcome =
                  JSONObject().put("t", "welcome").put("session", 5).put("udp_port", 4000)
              welcomeMode?.let { m -> welcome.put("mode", m) }
              send(welcome)
              s.shutdownOutput()
              listOf("hello:" + hello.getString("mode")) +
                  input.readLines().map { line -> JSONObject(line).getString("t") }
            }
          }
        }
    return server.localPort to seen
  }

  private fun client(port: Int) = ControlClient(loopback.hostAddress!!, port, "ZYXW-9876")

  @Test
  fun speakerModeIsAccepted() {
    val (port, seen) = fakeReceiver("speaker")
    val c = client(port)
    assertEquals("speaker", c.connect("Quince Tablet", Protocol.MODE_SPEAKER).mode)
    c.close()
    assertEquals(listOf("hello:speaker"), seen.get(5, TimeUnit.SECONDS))
  }

  @Test
  fun speakerModeOnAnOlderReceiverSaysByeAndIsUnsupported() {
    val (port, seen) = fakeReceiver(null)
    val e =
        assertThrows(ControlException::class.java) {
          client(port).connect("Quince Tablet", Protocol.MODE_SPEAKER)
        }
    assertEquals("unsupported", e.code)
    assertEquals(listOf("hello:speaker", "bye"), seen.get(5, TimeUnit.SECONDS))
  }

  @Test
  fun micModeStillWorksWithAnOlderReceiver() {
    val (port, _) = fakeReceiver(null)
    val c = client(port)
    assertNull(c.connect("Quince Tablet", Protocol.MODE_MIC).mode)
    c.close()
  }

  @Test
  fun receiverProbesAndBuffersOnlyItsSessionsAudio() {
    val pc = DatagramSocket(0, loopback).apply { soTimeout = 3000 }
    val receiver = AudioReceiver(loopback, pc.localPort, 77)
    val jb = JitterBuffer(1, 20)
    try {
      receiver.start(jb)
      val probe = DatagramPacket(ByteArray(64), 64)
      pc.receive(probe)
      assertEquals(Protocol.HEADER_BYTES, probe.length)
      assertEquals(Protocol.FLAG_PROBE, probe.data[3].toInt())

      fun send(session: Int, seq: Int, payload: ByteArray) {
        val bytes = Protocol.packAudio(session, seq, payload, false)
        pc.send(DatagramPacket(bytes, bytes.size, probe.socketAddress))
      }
      send(78, 0, ByteArray(Protocol.FRAME_BYTES) { 1 })
      send(77, 1, ByteArray(Protocol.FRAME_BYTES) { 2 })

      val deadline = System.nanoTime() + 3_000_000_000L
      while (jb.depthFrames() == 0 && System.nanoTime() < deadline) Thread.sleep(5)
      assertEquals(1, jb.depthFrames())
      assertEquals(2, jb.pop()[0].toInt())
    } finally {
      receiver.close()
      pc.close()
    }
  }
}
