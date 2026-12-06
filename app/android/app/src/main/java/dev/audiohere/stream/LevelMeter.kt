package dev.audiohere.stream

import kotlin.math.log10

/** Peak level over a 100 ms window (10 frames of 10 ms), exposed as 0..1. */
object LevelMeter {
  const val WINDOW_FRAMES = 10

  @Volatile private var level: Float = 0f
  private var frames = 0
  private var windowPeak = 0

  /** Peak absolute sample (0..32768) of a buffer of 16-bit little-endian PCM. */
  fun framePeak(buf: ByteArray): Int {
    var peak = 0
    var i = 0
    while (i + 1 < buf.size) {
      val s = ((buf[i + 1].toInt() shl 8) or (buf[i].toInt() and 0xFF))
      val a = if (s < 0) -s else s
      if (a > peak) peak = a
      i += 2
    }
    return peak
  }

  /** Maps a peak sample to 0..1: -60 dBFS is 0, full scale is 1. */
  fun toUnit(peak: Int): Float {
    if (peak <= 0) return 0f
    val db = 20.0 * log10(peak / 32768.0)
    return ((db + 60.0) / 60.0).coerceIn(0.0, 1.0).toFloat()
  }

  /** Call once per frame from the read loop (single writer thread). */
  fun onFrame(buf: ByteArray) {
    val p = framePeak(buf)
    if (p > windowPeak) windowPeak = p
    frames++
    if (frames >= WINDOW_FRAMES) {
      level = toUnit(windowPeak)
      frames = 0
      windowPeak = 0
    }
  }

  fun current(): Float = level

  fun reset() {
    level = 0f
    frames = 0
    windowPeak = 0
  }
}
