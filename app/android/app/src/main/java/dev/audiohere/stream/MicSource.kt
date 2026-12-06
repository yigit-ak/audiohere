package dev.audiohere.stream

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.Process

/** Real microphone via AudioRecord: 48 kHz, mono, 16-bit, 10 ms frames. */
class MicSource(private val context: Context, private val voiceProcessing: Boolean) : FrameSource {
  private var rec: AudioRecord? = null

  private fun unprocessedSupported(): Boolean {
    val am = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    return am.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED) == "true"
  }

  @SuppressLint("MissingPermission")
  private fun open(): AudioRecord? {
    val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
    val source = chooseSource(voiceProcessing, unprocessedSupported())
    val bufBytes = maxOf(min * 2, 3840)
    val r: AudioRecord =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
          // VOICE_COMMUNICATION is privacy-sensitive by default, which silences other apps'
          // captures (e.g. WhatsApp voice notes). Opt out so they can record while we stream.
          try {
            AudioRecord.Builder()
                .setAudioSource(source)
                .setAudioFormat(
                    AudioFormat.Builder()
                        .setSampleRate(RATE)
                        .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .build())
                .setBufferSizeInBytes(bufBytes)
                .setPrivacySensitive(false)
                .build()
          } catch (_: UnsupportedOperationException) {
            return null
          }
        } else {
          AudioRecord(
              source,
              RATE,
              AudioFormat.CHANNEL_IN_MONO,
              AudioFormat.ENCODING_PCM_16BIT,
              bufBytes)
        }
    if (r.state != AudioRecord.STATE_INITIALIZED) {
      r.release()
      return null
    }
    try {
      r.startRecording()
    } catch (_: IllegalStateException) {
      r.release()
      return null
    }
    if (r.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
      r.release()
      return null
    }
    return r
  }

  override fun start() {
    Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
    val m = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
    if (m <= 0) throw ControlException("rate_unsupported")
    rec = open()
    if (rec == null) StreamState.update { it.copy(error = "mic_unavailable") }
  }

  override fun read(buf: ByteArray): Int {
    while (!Thread.currentThread().isInterrupted) {
      val r = rec
      if (r == null) {
        // Mic busy: keep the session alive and retry every 2 s.
        try {
          Thread.sleep(RETRY_MS)
        } catch (_: InterruptedException) {
          return -1
        }
        rec = open()
        if (rec != null) StreamState.update { it.copy(error = null) }
        continue
      }
      val n = fillFrame(buf) { b, off, len -> r.read(b, off, len, AudioRecord.READ_BLOCKING) }
      if (n == Protocol.FRAME_BYTES) return n
      // Error (e.g. mic taken by a call): drop the recorder and retry.
      r.release()
      rec = null
      StreamState.update { it.copy(error = "mic_unavailable") }
    }
    return -1
  }

  override fun stop() {
    rec?.let {
      try {
        it.stop()
      } catch (_: IllegalStateException) {}
      it.release()
    }
    rec = null
  }

  companion object {
    const val RATE = 48000
    const val RETRY_MS = 2000L

    fun chooseSource(voiceProcessing: Boolean, unprocessedSupported: Boolean): Int =
        when {
          voiceProcessing -> MediaRecorder.AudioSource.VOICE_COMMUNICATION
          unprocessedSupported -> MediaRecorder.AudioSource.UNPROCESSED
          else -> MediaRecorder.AudioSource.MIC
        }

    /** Loops the blocking read until the frame is full. Returns the byte count, or -1 on error. */
    fun fillFrame(buf: ByteArray, read: (ByteArray, Int, Int) -> Int): Int {
      var off = 0
      val total = Protocol.FRAME_BYTES
      while (off < total) {
        val n = read(buf, off, total - off)
        if (n <= 0) return -1
        off += n
      }
      return off
    }
  }
}
