package dev.audiohere.stream

interface FrameSource {
  fun start()

  /** Fills exactly Protocol.FRAME_BYTES bytes. Returns the count, or -1 on failure. */
  fun read(buf: ByteArray): Int

  fun stop()
}
