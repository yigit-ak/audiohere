package dev.audiohere.stream

import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test

class LevelMeterTest {
  @Before fun setUp() = LevelMeter.reset()

  private fun frame(vararg samples: Pair<Int, Int>, fill: Int = 0): ByteArray {
    val buf = ByteArray(Protocol.FRAME_BYTES)
    fun put(i: Int, v: Int) {
      buf[i * 2] = (v and 0xFF).toByte()
      buf[i * 2 + 1] = ((v shr 8) and 0xFF).toByte()
    }
    for (i in 0 until Protocol.FRAME_BYTES / 2) put(i, fill)
    for ((i, v) in samples) put(i, v)
    return buf
  }

  @Test
  fun framePeakUsesAbsoluteValue() {
    assertEquals(0, LevelMeter.framePeak(frame()))
    assertEquals(1200, LevelMeter.framePeak(frame(5 to 1000, 9 to -1200)))
    assertEquals(32768, LevelMeter.framePeak(frame(0 to -32768)))
  }

  @Test
  fun scaling() {
    assertEquals(0f, LevelMeter.toUnit(0), 1e-6f)
    assertEquals(1f, LevelMeter.toUnit(32768), 1e-6f)
    // -30 dBFS
    assertEquals(0.5f, LevelMeter.toUnit(Math.round(32768 * Math.pow(10.0, -30.0 / 20)).toInt()), 1e-3f)
    assertEquals(0f, LevelMeter.toUnit(1), 1e-6f) // below -60 dBFS
  }

  @Test
  fun windowTakesMaxOverTenFrames() {
    val loud = frame(3 to 16384)
    val quiet = frame(3 to 100)
    LevelMeter.onFrame(quiet)
    LevelMeter.onFrame(loud)
    for (i in 2 until 9) LevelMeter.onFrame(quiet)
    assertEquals(0f, LevelMeter.current(), 0f) // window not complete yet
    LevelMeter.onFrame(quiet)
    assertEquals(LevelMeter.toUnit(16384), LevelMeter.current(), 1e-6f)
    // next window is independent
    for (i in 0 until 10) LevelMeter.onFrame(quiet)
    assertEquals(LevelMeter.toUnit(100), LevelMeter.current(), 1e-6f)
  }

  @Test
  fun resetClearsLevelAndWindow() {
    for (i in 0 until 10) LevelMeter.onFrame(frame(0 to 20000))
    LevelMeter.reset()
    assertEquals(0f, LevelMeter.current(), 0f)
    for (i in 0 until 10) LevelMeter.onFrame(frame())
    assertEquals(0f, LevelMeter.current(), 0f)
  }
}
