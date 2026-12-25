package dev.audiohere.stream

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReadableMap
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning

class AudioHereStreamModule(reactContext: ReactApplicationContext) :
    NativeAudioHereStreamSpec(reactContext) {

  override fun getName() = NAME

  override fun start(cfg: ReadableMap, promise: Promise) {
    val ctx = reactApplicationContext
    val source = cfg.getString("source") ?: "mic"
    val mode = cfg.getString("mode") ?: Protocol.MODE_MIC
    // Speaker mode only plays audio, so it works without the microphone permission.
    if (mode == Protocol.MODE_MIC &&
        source == "mic" &&
        ContextCompat.checkSelfPermission(ctx, Manifest.permission.RECORD_AUDIO) !=
            PackageManager.PERMISSION_GRANTED) {
      promise.reject("permission", "RECORD_AUDIO not granted")
      return
    }
    try {
      val i =
          Intent(ctx, StreamService::class.java)
              .putExtra(StreamService.EXTRA_HOST, cfg.getString("host") ?: "")
              .putExtra(StreamService.EXTRA_PORT, cfg.getInt("port"))
              .putExtra(StreamService.EXTRA_TOKEN, cfg.getString("token") ?: "")
              .putExtra(StreamService.EXTRA_SOURCE, source)
              .putExtra(StreamService.EXTRA_VP, cfg.getBoolean("voiceProcessing"))
              .putExtra(StreamService.EXTRA_MODE, mode)
      StreamState.update { it.copy(state = "connecting", error = null, mode = mode) }
      ContextCompat.startForegroundService(ctx, i)
      promise.resolve(null)
    } catch (e: Exception) {
      promise.reject("start_failed", e.message, e)
    }
  }

  override fun stop(promise: Promise) {
    val ctx = reactApplicationContext
    try {
      ctx.startService(
          Intent(ctx, StreamService::class.java).setAction(StreamService.ACTION_STOP))
    } catch (_: Exception) {}
    if (StreamState.get().state == "error") StreamEngine.stop()
    promise.resolve(null)
  }

  override fun setMute(on: Boolean) = StreamEngine.setMute(on)

  override fun getState(promise: Promise) {
    val s = StreamState.get()
    val m = Arguments.createMap()
    m.putString("state", s.state)
    if (s.error == null) m.putNull("error") else m.putString("error", s.error)
    m.putInt("rttMs", s.rttMs)
    m.putInt("bufMs", s.bufMs)
    m.putDouble("lost", s.lost.toDouble())
    m.putDouble("late", s.late.toDouble())
    m.putBoolean("pcMuted", s.pcMuted)
    m.putBoolean("muted", s.muted)
    m.putDouble("level", LevelMeter.current().toDouble())
    m.putString("mode", s.mode)
    promise.resolve(m)
  }

  override fun scanQr(promise: Promise) {
    val activity = reactApplicationContext.currentActivity
    if (activity == null) {
      promise.reject("no_activity", "no foreground activity")
      return
    }
    val options =
        GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
    GmsBarcodeScanning.getClient(activity, options)
        .startScan()
        .addOnSuccessListener { b -> promise.resolve(b.rawValue) }
        .addOnCanceledListener { promise.resolve(null) }
        .addOnFailureListener { e -> promise.reject("scan_failed", e.message, e) }
  }

  override fun discover(timeoutMs: Double, promise: Promise) {
    Discovery.run(reactApplicationContext, timeoutMs.toLong(), promise)
  }

  companion object {
    const val NAME = "NativeAudioHereStream"
  }
}
