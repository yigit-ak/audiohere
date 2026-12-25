package dev.audiohere.stream

import java.util.concurrent.atomic.AtomicReference

data class StreamSnapshot(
    val state: String = "idle",
    val error: String? = null,
    val rttMs: Int = 0,
    val bufMs: Int = 0,
    val lost: Long = 0,
    val late: Long = 0,
    val pcMuted: Boolean = false,
    val muted: Boolean = false,
    val mode: String = Protocol.MODE_MIC,
)

object StreamState {
  private val ref = AtomicReference(StreamSnapshot())

  fun get(): StreamSnapshot = ref.get()

  fun update(f: (StreamSnapshot) -> StreamSnapshot) {
    ref.updateAndGet(f)
  }

  fun reset() {
    ref.set(StreamSnapshot())
  }
}
