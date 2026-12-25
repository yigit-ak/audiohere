package dev.audiohere.stream

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat

/** Foreground service (type microphone or media playback) that hosts StreamEngine. */
class StreamService : Service() {
  private var wakeLock: PowerManager.WakeLock? = null
  private var wifiLock: WifiManager.WifiLock? = null
  private val handler = Handler(Looper.getMainLooper())
  private var lastText = ""
  private var terminal = false
  private var speaker = false

  private val ticker =
      object : Runnable {
        override fun run() {
          val s = StreamState.get()
          if (s.state == "error") {
            // Keep the error in StreamState for the UI; just leave foreground mode.
            terminal = true
            ServiceCompat.stopForeground(this@StreamService, ServiceCompat.STOP_FOREGROUND_REMOVE)
            stopSelf()
            return
          }
          val text = describe(s)
          if (text != lastText) {
            lastText = text
            getSystemService(NotificationManager::class.java).notify(ID, buildNotification(text))
          }
          handler.postDelayed(this, 1000)
        }
      }

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    if (intent?.action == ACTION_STOP) {
      handler.removeCallbacks(ticker)
      Thread {
            StreamEngine.stop()
            handler.post {
              ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
              stopSelf()
            }
          }
          .start()
      return START_NOT_STICKY
    }
    if (intent == null) {
      // Restarted by the system without config: nothing to resume.
      stopSelf()
      return START_NOT_STICKY
    }
    ensureChannel()
    lastText = "Connecting"
    val mode = intent.getStringExtra(EXTRA_MODE) ?: Protocol.MODE_MIC
    speaker = mode == Protocol.MODE_SPEAKER
    // A speaker session must not claim the microphone type, which needs RECORD_AUDIO.
    val type =
        when {
          speaker && Build.VERSION.SDK_INT >= 29 ->
              ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK
          !speaker && Build.VERSION.SDK_INT >= 30 -> ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
          else -> 0
        }
    ServiceCompat.startForeground(this, ID, buildNotification(lastText), type)
    acquireLocks()
    val cfg =
        StreamConfig(
            host = intent.getStringExtra(EXTRA_HOST) ?: "",
            port = intent.getIntExtra(EXTRA_PORT, 0),
            token = intent.getStringExtra(EXTRA_TOKEN) ?: "",
            source = intent.getStringExtra(EXTRA_SOURCE) ?: "mic",
            voiceProcessing = intent.getBooleanExtra(EXTRA_VP, true),
            mode = mode,
        )
    Thread { StreamEngine.start(cfg, applicationContext) }.start()
    handler.removeCallbacks(ticker)
    handler.postDelayed(ticker, 1000)
    return START_NOT_STICKY
  }

  override fun onDestroy() {
    handler.removeCallbacks(ticker)
    if (!terminal) Thread { StreamEngine.stop() }.start()
    wakeLock?.let { if (it.isHeld) it.release() }
    wifiLock?.let { if (it.isHeld) it.release() }
    super.onDestroy()
  }

  private fun acquireLocks() {
    if (wakeLock == null) {
      val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
      wakeLock =
          pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "audiohere:stream").apply {
            setReferenceCounted(false)
            acquire()
          }
    }
    if (wifiLock == null) {
      val wm = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
      val mode =
          if (Build.VERSION.SDK_INT >= 29) WifiManager.WIFI_MODE_FULL_LOW_LATENCY
          else @Suppress("DEPRECATION") WifiManager.WIFI_MODE_FULL_HIGH_PERF
      wifiLock =
          wm.createWifiLock(mode, "audiohere:stream").apply {
            setReferenceCounted(false)
            acquire()
          }
    }
  }

  private fun ensureChannel() {
    if (Build.VERSION.SDK_INT >= 26) {
      val nm = getSystemService(NotificationManager::class.java)
      nm.createNotificationChannel(
          NotificationChannel(CHANNEL, "Streaming", NotificationManager.IMPORTANCE_LOW))
    }
  }

  private fun describe(s: StreamSnapshot): String =
      when {
        s.state == "streaming" && s.error == "mic_unavailable" -> "Microphone busy, retrying"
        s.state == "streaming" && speaker && s.muted -> "Playing PC audio (muted)"
        s.state == "streaming" && speaker -> "Playing PC audio"
        s.state == "streaming" && s.muted -> "Streaming (muted)"
        s.state == "streaming" -> "Streaming to PC"
        s.state == "reconnecting" -> "Reconnecting"
        else -> "Connecting"
      }

  private fun buildNotification(text: String): Notification {
    val stop =
        PendingIntent.getService(
            this,
            0,
            Intent(this, StreamService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    val open =
        PendingIntent.getActivity(
            this,
            1,
            packageManager.getLaunchIntentForPackage(packageName),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    return NotificationCompat.Builder(this, CHANNEL)
        .setSmallIcon(android.R.drawable.ic_btn_speak_now)
        .setContentTitle("Audio Here")
        .setContentText(text)
        .setOngoing(true)
        .setContentIntent(open)
        .addAction(0, "Stop", stop)
        .build()
  }

  companion object {
    const val ID = 4701
    const val CHANNEL = "streaming"
    const val ACTION_STOP = "dev.audiohere.stream.STOP"
    const val EXTRA_HOST = "host"
    const val EXTRA_PORT = "port"
    const val EXTRA_TOKEN = "token"
    const val EXTRA_SOURCE = "source"
    const val EXTRA_VP = "voiceProcessing"
    const val EXTRA_MODE = "mode"
  }
}
