package dev.audiohere.stream

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class TcpAudioSinkTest {
  private val written = mutableListOf<ByteArray>()
  private val sink = TcpAudioSink(0x01020304) { data, n -> written.add(data.copyOf(n)) }

  @Test
  fun framesPacketsWithMarkerAndLength() {
    val pcm = ByteArray(Protocol.FRAME_BYTES) { it.toByte() }
    sink.send(pcm, false)
    sink.send(pcm, true)

    val full = Protocol.packAudio(0x01020304, 0, pcm, false)
    assertArrayEquals(byteArrayOf(0, 0x03, 0xCC.toByte()) + full, written[0])
    val muted = Protocol.packAudio(0x01020304, 1, pcm, true)
    assertArrayEquals(byteArrayOf(0, 0, 12) + muted, written[1])
    assertEquals(2, written.size)
  }
}
