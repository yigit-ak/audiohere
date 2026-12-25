package dev.audiohere.stream

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import android.os.Process

/**
 * Plays frames from a [JitterBuffer] on the phone. The blocking write is the playback clock.
 *
 * [onFocusLost] is called when another app takes over audio for good, and [onError] when the audio
 * track stops accepting data.
 */
class SpeakerPlayer(
    context: Context,
    private val jb: JitterBuffer,
    private val onFocusLost: () -> Unit,
    private val onError: () -> Unit,
) {
  @Volatile var muted = false
  @Volatile private var hasFocus = false
  @Volatile private var running = false
  private var thread: Thread? = null

  private val audioManager = context.getSystemService(AudioManager::class.java)
  private val attributes =
      AudioAttributes.Builder()
          .setUsage(AudioAttributes.USAGE_MEDIA)
          .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
          .build()
  private val focusRequest =
      AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
          .setAudioAttributes(attributes)
          .setOnAudioFocusChangeListener { change ->
            hasFocus = change > 0 || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK
            if (change == AudioManager.AUDIOFOCUS_LOSS) onFocusLost()
          }
          .build()
  private val track = createTrack()

  fun start() {
    if (!requestFocus()) onFocusLost()
    running = true
    track.play()
    thread = Thread({ play() }, "audiohere-playout").also { it.start() }
  }

  /** Takes audio focus back if it was lost. Returns false if the system refuses, as in a call. */
  fun requestFocus(): Boolean {
    if (!hasFocus) {
      hasFocus =
          audioManager.requestAudioFocus(focusRequest) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED
    }
    return hasFocus
  }

  fun stop() {
    running = false
    try {
      thread?.join(500)
    } catch (_: InterruptedException) {}
    thread = null
    track.pause()
    track.flush()
    track.release()
    audioManager.abandonAudioFocusRequest(focusRequest)
  }

  private fun play() {
    Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
    val silence = ByteArray(Protocol.FRAME_BYTES)
    while (running) {
      // Keep consuming while silent, so that playback resumes live rather than delayed.
      val next = jb.pop()
      val frame = if (muted || !hasFocus) silence else next
      LevelMeter.onFrame(frame)
      if (track.write(frame, 0, frame.size, AudioTrack.WRITE_BLOCKING) < 0) {
        onError()
        return
      }
    }
  }

  private fun createTrack(): AudioTrack {
    val minBytes =
        AudioTrack.getMinBufferSize(
            Protocol.RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
    return AudioTrack.Builder()
        .setAudioAttributes(attributes)
        .setAudioFormat(
            AudioFormat.Builder()
                .setSampleRate(Protocol.RATE)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .build())
        .setTransferMode(AudioTrack.MODE_STREAM)
        .setBufferSizeInBytes(maxOf(minBytes * 2, Protocol.FRAME_BYTES * 4))
        .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY)
        .build()
  }
}
