package dev.audiohere.stream

import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CaptureLoopTest {
  private var now = 0L
  private var muted = false
  private var micFree = true
  private var readFails = false
  private var opens = 0
  private var closes = 0
  private val reports = mutableListOf<Boolean>()
  private var onSleep: () -> Unit = {}
  private val buf = ByteArray(Protocol.FRAME_BYTES)

  private val loop =
      CaptureLoop(
          open = {
            opens++
            if (micFree) fakeRecorder() else null
          },
          released = { muted },
          onMicAvailable = { reports.add(it) },
          nowMs = { now },
          sleep = {
            onSleep()
            now += it
          })

  private fun fakeRecorder() =
      object : Recorder {
        override fun read(buf: ByteArray): Boolean {
          if (readFails) return false
          buf.fill(MIC_SAMPLE)
          return true
        }

        override fun close() {
          closes++
        }
      }

  @After
  fun clearInterrupt() {
    Thread.interrupted()
  }

  private fun assertMicFrame() {
    buf.fill(0)
    assertEquals(Protocol.FRAME_BYTES, loop.read(buf))
    assertArrayEquals(ByteArray(Protocol.FRAME_BYTES) { MIC_SAMPLE }, buf)
  }

  private fun assertSilentFrame() {
    buf.fill(MIC_SAMPLE)
    assertEquals(Protocol.FRAME_BYTES, loop.read(buf))
    assertArrayEquals(ByteArray(Protocol.FRAME_BYTES), buf)
  }

  @Test
  fun muteClosesOnceAndReturnsSilence() {
    loop.start()
    assertMicFrame()
    muted = true
    repeat(3) { assertSilentFrame() }
    assertEquals(1, opens)
    assertEquals(1, closes)
    assertEquals(listOf(true), reports)
  }

  @Test
  fun silentFramesArePaced() {
    muted = true
    loop.start()
    repeat(100) { assertSilentFrame() }
    assertEquals(1000L, now)
  }

  @Test
  fun unmuteReopensWithoutWaiting() {
    loop.start()
    muted = true
    assertSilentFrame()
    val unmutedAt = now
    muted = false
    assertMicFrame()
    assertEquals(unmutedAt, now)
    assertEquals(2, opens)
  }

  @Test
  fun failedReopenRetriesUntilTheMicIsFree() {
    loop.start()
    muted = true
    assertSilentFrame()
    muted = false
    micFree = false
    reports.clear()
    val unmutedAt = now
    val attempts = mutableListOf<Long>()
    var seen = opens
    onSleep = {
      if (opens > seen) {
        attempts.add(now - unmutedAt)
        seen = opens
      }
      if (attempts.size == 3) micFree = true
    }
    assertMicFrame()
    assertEquals(listOf(0L, CaptureLoop.RETRY_MS, 2 * CaptureLoop.RETRY_MS), attempts)
    assertEquals(unmutedAt + 3 * CaptureLoop.RETRY_MS, now)
    assertEquals(listOf(false, false, false, true), reports)
  }

  @Test
  fun muteDuringARetryWaitStopsRetrying() {
    micFree = false
    loop.start()
    var mutedAt = -1L
    onSleep = {
      if (!muted) {
        muted = true
        mutedAt = now
      }
    }
    assertSilentFrame()
    assertTrue(now - mutedAt <= 100 + Protocol.FRAME_MS)
    repeat(300) { assertSilentFrame() }
    assertEquals(1, opens)
    assertEquals(listOf(false, true), reports)
  }

  @Test
  fun startingWhileMutedOpensNothingUntilUnmute() {
    muted = true
    loop.start()
    assertSilentFrame()
    assertEquals(0, opens)
    muted = false
    assertMicFrame()
    assertEquals(1, opens)
  }

  @Test
  fun readErrorClosesAndReopensLater() {
    loop.start()
    readFails = true
    onSleep = { readFails = false }
    assertMicFrame()
    assertEquals(CaptureLoop.RETRY_MS, now)
    assertEquals(2, opens)
    assertEquals(1, closes)
    assertEquals(listOf(false, true), reports)
  }

  @Test
  fun failedStartReportsAgainOnTheNextFailedRetry() {
    micFree = false
    loop.start()
    reports.clear()
    onSleep = { if (opens == 2) micFree = true }
    assertMicFrame()
    assertEquals(listOf(false, true), reports)
  }

  @Test
  fun interruptWhileMutedEndsTheRead() {
    muted = true
    loop.start()
    onSleep = { throw InterruptedException() }
    assertEquals(-1, loop.read(buf))
  }

  @Test
  fun interruptWhileRetryingEndsTheRead() {
    micFree = false
    loop.start()
    onSleep = { Thread.currentThread().interrupt() }
    assertEquals(-1, loop.read(buf))
  }

  @Test
  fun stopTwiceClosesOnce() {
    loop.start()
    loop.stop()
    loop.stop()
    assertEquals(1, closes)
  }

  private companion object {
    const val MIC_SAMPLE: Byte = 7
  }
}
