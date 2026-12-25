package dev.audiohere.stream

/**
 * Reorders received frames and paces them out, one per 10 ms. A port of the receiver's `jitter.py`,
 * plus a repeat rule for a playback clock that runs faster than the sender's. Sequence numbers are
 * u32 serial numbers held in an Int. Thread safe.
 */
class JitterBuffer(
    private val target: Int = 5,
    private val maxDepth: Int = 20,
    private val window: Int = 200,
) {
  private val silence = ByteArray(Protocol.FRAME_BYTES)
  private val frames = HashMap<Int, ByteArray>()
  private val depths = ArrayDeque<Int>()
  private var nextSeq = 0
  private var primed = false

  @Volatile
  var lost = 0L
    private set

  @Volatile
  var late = 0L
    private set

  @Synchronized fun depthFrames(): Int = frames.size

  /** Stores a copy of [payload]; null means a muted (silent) frame. */
  @Synchronized
  fun push(seq: Int, payload: ByteArray?) {
    if (primed && seq - nextSeq < 0) {
      late++
      return
    }
    frames[seq] = payload?.copyOf() ?: silence
    while (frames.size > maxDepth) {
      frames.remove(oldest())
      if (primed) nextSeq = oldest()
    }
  }

  /** The frame for this playback slot (silence if there is none). Callers must not modify it. */
  @Synchronized
  fun pop(): ByteArray {
    if (!primed) {
      if (frames.size < target) return silence
      primed = true
      nextSeq = oldest()
      depths.clear()
    }
    if (frames.isEmpty()) {
      primed = false // ran dry: prime again
      return silence
    }
    depths.addLast(frames.size)
    if (depths.size > window) depths.removeFirst()
    if (depths.size == window) {
      val average = depths.average()
      if (average > target + 2) {
        // The sender is ahead: drop one frame.
        frames.remove(nextSeq)
        nextSeq++
        depths.clear()
        if (frames.isEmpty()) {
          primed = false
          return silence
        }
      } else if (average < target - 2) {
        // Playback is ahead: play the current frame twice instead of running dry.
        frames[nextSeq]?.let {
          depths.clear()
          return it
        }
      }
    }
    val frame = frames.remove(nextSeq)
    nextSeq++
    if (frame == null) {
      lost++
      return silence
    }
    return frame
  }

  private fun oldest(): Int {
    val base = frames.keys.first()
    return frames.keys.minBy { it - base }
  }
}
