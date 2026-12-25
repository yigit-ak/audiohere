package dev.audiohere.stream

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AudioEffect
import android.media.audiofx.AutomaticGainControl
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import android.os.Process
import android.util.Log

/** Real microphone via AudioRecord: 48 kHz, mono, 16-bit, 10 ms frames. */
class MicSource(
    private val context: Context,
    private val voiceProcessing: Boolean,
    released: () -> Boolean,
) : FrameSource {
  private val capture = CaptureLoop({ open()?.let(::recorder) }, released, ::reportMic)
  // Held here because an unreferenced effect can be garbage collected, which ends it.
  private val effects = mutableListOf<AudioEffect>()

  private fun unprocessedSupported(): Boolean {
    val am = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    return am.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED) == "true"
  }

  @SuppressLint("MissingPermission")
  private fun open(): AudioRecord? {
    val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
    val source = chooseSource(voiceProcessing, unprocessedSupported(), Build.VERSION.SDK_INT)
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
    if (needsSessionEffects(voiceProcessing, source)) attachEffects(r.audioSessionId)
    try {
      r.startRecording()
    } catch (_: IllegalStateException) {
      release(r)
      return null
    }
    if (r.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
      release(r)
      return null
    }
    return r
  }

  override fun start() {
    Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
    val m = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
    if (m <= 0) throw ControlException("rate_unsupported")
    capture.start()
  }

  override fun read(buf: ByteArray): Int = capture.read(buf)

  override fun stop() = capture.stop()

  private fun recorder(r: AudioRecord): Recorder =
      object : Recorder {
        override fun read(buf: ByteArray): Boolean =
            fillFrame(buf) { b, off, len -> r.read(b, off, len, AudioRecord.READ_BLOCKING) } ==
                Protocol.FRAME_BYTES

        override fun close() {
          try {
            r.stop()
          } catch (_: IllegalStateException) {}
          release(r)
        }
      }

  private fun reportMic(available: Boolean) {
    StreamState.update {
      when {
        !available -> it.copy(error = "mic_unavailable")
        // Leave any other error, such as one set by the control thread.
        it.error == "mic_unavailable" -> it.copy(error = null)
        else -> it
      }
    }
  }

  /** Attaches echo cancellation, noise suppression and gain control where the phone has them. */
  private fun attachEffects(sessionId: Int) {
    val factories =
        listOf<Pair<String, () -> AudioEffect?>>(
            "echo canceler" to { AcousticEchoCanceler.create(sessionId) },
            "noise suppressor" to { NoiseSuppressor.create(sessionId) },
            "gain control" to { AutomaticGainControl.create(sessionId) })
    val unavailable = mutableListOf<String>()
    for ((name, create) in factories) {
      val effect = create()
      if (effect != null && enable(effect)) {
        effects.add(effect)
      } else {
        effect?.release()
        unavailable.add(name)
      }
    }
    if (unavailable.isNotEmpty()) Log.w(TAG, "Unavailable audio effects: ${unavailable.joinToString()}")
  }

  private fun enable(effect: AudioEffect): Boolean =
      try {
        effect.setEnabled(true) == AudioEffect.SUCCESS
      } catch (_: IllegalStateException) {
        false
      }

  /** Releases the session effects, then the recorder. */
  private fun release(r: AudioRecord) {
    effects.forEach { it.release() }
    effects.clear()
    r.release()
  }

  companion object {
    private const val TAG = "MicSource"
    const val RATE = 48000

    /**
     * Before Android 10 only one app can capture at a time, so a muted stream has to give up the
     * microphone for any other app to record.
     */
    fun releasesWhileMuted(sdk: Int): Boolean = sdk < Build.VERSION_CODES.Q

    fun chooseSource(voiceProcessing: Boolean, unprocessedSupported: Boolean, sdk: Int): Int =
        when {
          // Android 10 treats VOICE_COMMUNICATION as privacy-sensitive, which silences other
          // apps' recordings, and has no way to opt out. Use MIC with session effects instead.
          voiceProcessing && sdk == Build.VERSION_CODES.Q -> MediaRecorder.AudioSource.MIC
          voiceProcessing -> MediaRecorder.AudioSource.VOICE_COMMUNICATION
          unprocessedSupported -> MediaRecorder.AudioSource.UNPROCESSED
          else -> MediaRecorder.AudioSource.MIC
        }

    /** VOICE_COMMUNICATION brings its own voice processing; other sources need effects added. */
    fun needsSessionEffects(voiceProcessing: Boolean, source: Int): Boolean =
        voiceProcessing && source != MediaRecorder.AudioSource.VOICE_COMMUNICATION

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
