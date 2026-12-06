package dev.audiohere.stream

import java.util.concurrent.locks.LockSupport
import kotlin.math.PI
import kotlin.math.sin

class ToneSource(private val freq: Double = 440.0, private val amplitude: Double = 0.3) :
    FrameSource {
  private var sampleIndex = 0L
  private var deadline = 0L

  override fun start() {
    sampleIndex = 0
    deadline = System.nanoTime()
  }

  override fun read(buf: ByteArray): Int {
    deadline += Protocol.FRAME_MS * 1_000_000L
    var wait = deadline - System.nanoTime()
    while (wait > 0) {
      LockSupport.parkNanos(wait)
      if (Thread.currentThread().isInterrupted) return -1
      wait = deadline - System.nanoTime()
    }
    val n = Protocol.FRAME_BYTES / 2
    for (i in 0 until n) {
      val v =
          (sin(2.0 * PI * freq * (sampleIndex + i) / Protocol.RATE) * amplitude * 32767).toInt()
      buf[2 * i] = (v and 0xFF).toByte()
      buf[2 * i + 1] = ((v shr 8) and 0xFF).toByte()
    }
    sampleIndex += n
    return Protocol.FRAME_BYTES
  }

  override fun stop() {}
}
