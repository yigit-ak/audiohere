package dev.audiohere.stream

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MicSourceTest {
  @Test
  fun sourceSelection() {
    for (sdk in listOf(26, 28, 29, 30, 35)) {
      // With voice processing: MIC (1) on Android 10, VOICE_COMMUNICATION (7) elsewhere.
      val processed = if (sdk == 29) 1 else 7
      assertEquals("API $sdk", processed, MicSource.chooseSource(true, true, sdk))
      assertEquals("API $sdk", processed, MicSource.chooseSource(true, false, sdk))
      assertEquals("API $sdk", 9, MicSource.chooseSource(false, true, sdk)) // UNPROCESSED
      assertEquals("API $sdk", 1, MicSource.chooseSource(false, false, sdk)) // MIC
    }
  }

  @Test
  fun sessionEffectsOnlyForProcessingWithoutVoiceCommunication() {
    assertTrue(MicSource.needsSessionEffects(true, 1)) // MIC
    assertFalse(MicSource.needsSessionEffects(true, 7)) // VOICE_COMMUNICATION
    for (source in listOf(1, 7, 9)) {
      assertFalse(MicSource.needsSessionEffects(false, source))
    }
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

  @Test
  fun releasesWhileMutedOnlyBeforeAndroid10() {
    for (sdk in listOf(26, 27, 28)) assertTrue("API $sdk", MicSource.releasesWhileMuted(sdk))
    for (sdk in listOf(29, 30, 35)) assertFalse("API $sdk", MicSource.releasesWhileMuted(sdk))
  }
}
