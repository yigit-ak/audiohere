package dev.audiohere.stream

/** An open, recording microphone. */
internal interface Recorder {
  /** Fills buf with one frame. Returns false on error. */
  fun read(buf: ByteArray): Boolean

  fun close()
}

/**
 * Decides when the microphone is open. While [released] is true the recorder is closed and [read]
 * returns silent frames at the normal frame rate. A recorder that fails to open or read is retried
 * every [RETRY_MS]. Only the capture thread may call it. Free of Android classes so that unit tests
 * can run it.
 */
internal class CaptureLoop(
    private val open: () -> Recorder?,
    private val released: () -> Boolean,
    private val onMicAvailable: (Boolean) -> Unit,
    private val nowMs: () -> Long = { System.nanoTime() / 1_000_000 },
    private val sleep: (Long) -> Unit = { Thread.sleep(it) },
) {
  private var recorder: Recorder? = null
  private var isReleased = false
  private var nextAttemptMs = 0L
  private var frameDeadlineMs = 0L

  fun start() {
    nextAttemptMs = nowMs()
    if (!released()) tryOpen()
  }

  /** Fills buf with one frame and returns its size, or -1 if the thread is interrupted. */
  fun read(buf: ByteArray): Int {
    try {
      while (!Thread.currentThread().isInterrupted) {
        if (released()) return silentFrame(buf)
        if (isReleased) {
          isReleased = false
          nextAttemptMs = nowMs()
        }
        val r = recorder
        if (r == null) {
          val wait = nextAttemptMs - nowMs()
          // Short naps, so that a mute during a retry wait takes effect promptly.
          if (wait > 0) sleep(minOf(wait, MAX_NAP_MS))
          else if (tryOpen()) onMicAvailable(true)
          continue
        }
        if (r.read(buf)) return Protocol.FRAME_BYTES
        // Error (e.g. mic taken by a call): drop the recorder and retry.
        stop()
        retryLater()
      }
    } catch (_: InterruptedException) {
      return -1
    }
    return -1
  }

  fun stop() {
    recorder?.close()
    recorder = null
  }

  private fun silentFrame(buf: ByteArray): Int {
    if (!isReleased) {
      isReleased = true
      stop()
      // Releasing on purpose is not an error.
      onMicAvailable(true)
      frameDeadlineMs = nowMs()
    }
    // Advancing a deadline, not sleeping a fixed time, keeps the frame rate from drifting.
    frameDeadlineMs += Protocol.FRAME_MS
    val wait = frameDeadlineMs - nowMs()
    if (wait > 0) sleep(wait)
    buf.fill(0)
    return Protocol.FRAME_BYTES
  }

  private fun tryOpen(): Boolean {
    recorder = open()
    if (recorder == null) retryLater()
    return recorder != null
  }

  private fun retryLater() {
    onMicAvailable(false)
    nextAttemptMs = nowMs() + RETRY_MS
  }

  companion object {
    const val RETRY_MS = 2000L
    private const val MAX_NAP_MS = 100L
  }
}
