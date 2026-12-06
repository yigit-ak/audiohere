package dev.audiohere.stream

import org.junit.Assert.assertEquals
import org.junit.Test

class MicSourceTest {
  @Test
  fun sourceSelection() {
    assertEquals(7, MicSource.chooseSource(true, true)) // VOICE_COMMUNICATION
    assertEquals(7, MicSource.chooseSource(true, false))
    assertEquals(9, MicSource.chooseSource(false, true)) // UNPROCESSED
    assertEquals(1, MicSource.chooseSource(false, false)) // MIC
  }

  @Test
  fun fillFrameLoopsOnShortReads() {
    val buf = ByteArray(Protocol.FRAME_BYTES)
    val offsets = mutableListOf<Int>()
    val n =
        MicSource.fillFrame(buf) { _, off, len ->
          offsets.add(off)
          minOf(len, 400)
        }
    assertEquals(Protocol.FRAME_BYTES, n)
    assertEquals(listOf(0, 400, 800), offsets)
  }

  @Test
  fun fillFrameReportsError() {
    val buf = ByteArray(Protocol.FRAME_BYTES)
    var calls = 0
    val n = MicSource.fillFrame(buf) { _, _, len -> if (calls++ == 0) len / 2 else -3 }
    assertEquals(-1, n)
  }
}
