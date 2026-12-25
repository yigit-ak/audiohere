package dev.audiohere.stream

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class JitterBufferTest {
  private val silence = ByteArray(Protocol.FRAME_BYTES)

  private fun f(n: Int) = ByteArray(Protocol.FRAME_BYTES) { n.toByte() }

  /** The frame's fill value, 0 for silence. */
  private fun JitterBuffer.next() = pop()[0].toInt()

  private fun small(maxDepth: Int = 12, window: Int = 200) = JitterBuffer(3, maxDepth, window)

  private fun primed(start: Int = 0) =
      small().apply { for (i in 0 until 3) push(start + i, f(i + 1)) }

  @Test
  fun playsInOrderOncePrimed() {
    val jb = small()
    jb.push(0, f(1))
    jb.push(1, f(2))
    assertArrayEquals(silence, jb.pop())
    jb.push(2, f(3))
    assertEquals(listOf(1, 2, 3), List(3) { jb.next() })
  }

  @Test
  fun reorders() {
    val jb = small()
    jb.push(1, f(2))
    jb.push(0, f(1))
    jb.push(2, f(3))
    assertEquals(listOf(1, 2, 3), List(3) { jb.next() })
  }

  @Test
  fun lossAndMutedFramesAreSilence() {
    val jb = small()
    jb.push(0, f(1))
    jb.push(1, null)
    jb.push(3, f(4))
    assertEquals(listOf(1, 0, 0, 4), List(4) { jb.next() })
    assertEquals(1L, jb.lost)
  }

  @Test
  fun keepsACopyOfThePayload() {
    val jb = JitterBuffer(1, 12)
    val buf = f(7)
    jb.push(0, buf)
    buf.fill(9)
    assertEquals(7, jb.next())
  }

  @Test
  fun dropsLateFrames() {
    val jb = primed()
    jb.pop()
    jb.pop()
    jb.push(0, f(9))
    assertEquals(1L, jb.late)
    assertEquals(listOf(3, 0), List(2) { jb.next() })
  }

  @Test
  fun overflowDropsOldest() {
    val jb = small()
    for (i in 0 until 20) jb.push(i, f(i + 1))
    assertEquals(12, jb.depthFrames())
    assertEquals(9, jb.next())
  }

  @Test
  fun handlesSequenceWrap() {
    val unsignedMax = -1 // 0xFFFFFFFF
    val jb = primed(unsignedMax - 1)
    assertEquals(listOf(1, 2, 3), List(3) { jb.next() })
  }

  @Test
  fun handlesSignedOverflowOfSequenceNumbers() {
    val jb = primed(Int.MAX_VALUE - 1)
    assertEquals(listOf(1, 2, 3), List(3) { jb.next() })
    jb.push(Int.MAX_VALUE - 1, f(9))
    assertEquals(1L, jb.late)
  }

  @Test
  fun dropsAFrameWhenTheSenderIsAhead() {
    val jb = small(window = 20)
    var seq = 0
    repeat(8) { jb.push(seq++, f(1)) }
    repeat(40) {
      jb.push(seq++, f(1))
      jb.pop()
    }
    assert(jb.depthFrames() < 8)
  }

  @Test
  fun repeatsAFrameWhenPlaybackIsAhead() {
    val jb = JitterBuffer(5, 20, window = 4)
    for (i in 0 until 5) jb.push(i, f(i + 1))
    // Nothing more arrives for now, so the depth falls until its average is below target - 2.
    assertEquals(listOf(1, 2, 3, 4), List(4) { jb.next() })
    jb.push(5, f(6))
    assertEquals(listOf(5, 5, 6), List(3) { jb.next() })
    assertEquals(0L, jb.lost)
  }

  @Test
  fun primesAgainWhenEmpty() {
    val jb = primed()
    repeat(3) { jb.pop() }
    assertArrayEquals(silence, jb.pop())
    jb.push(3, f(4))
    assertArrayEquals(silence, jb.pop())
  }
}
