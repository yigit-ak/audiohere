package dev.audiohere.stream

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import android.os.Handler
import android.os.Looper
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise

/** NsdManager discovery of _audiohere._tcp, resolved once the timeout passes. */
object Discovery {
  private const val TYPE = "_audiohere._tcp"

  fun run(context: Context, timeoutMs: Long, promise: Promise) {
    val app = context.applicationContext
    val nsd = app.getSystemService(Context.NSD_SERVICE) as NsdManager
    val wifi = app.getSystemService(Context.WIFI_SERVICE) as WifiManager
    val lock = wifi.createMulticastLock("audiohere-discover").apply { setReferenceCounted(false) }
    val main = Handler(Looper.getMainLooper())
    val found = LinkedHashMap<String, NsdServiceInfo>()
    val results = LinkedHashMap<String, Triple<String, String, Int>>() // key host:port
    val queue = ArrayDeque<NsdServiceInfo>()
    var resolving = false
    var finished = false
    var complete: (String?) -> Unit = {}

    fun resolveNext() {
      if (resolving || finished) return
      val next = queue.removeFirstOrNull() ?: return
      resolving = true
      @Suppress("DEPRECATION")
      nsd.resolveService(
          next,
          object : NsdManager.ResolveListener {
            override fun onResolveFailed(si: NsdServiceInfo, code: Int) {
              main.post {
                resolving = false
                resolveNext()
              }
            }

            override fun onServiceResolved(si: NsdServiceInfo) {
              main.post {
                @Suppress("DEPRECATION") val host = si.host?.hostAddress
                if (host != null && !host.contains(':')) {
                  results["$host:${si.port}"] = Triple(si.serviceName, host, si.port)
                }
                resolving = false
                resolveNext()
              }
            }
          })
    }

    val listener =
        object : NsdManager.DiscoveryListener {
          override fun onDiscoveryStarted(t: String) {}
          override fun onStartDiscoveryFailed(t: String, code: Int) {
            main.post { complete("nsd_failed $code") }
          }
          override fun onStopDiscoveryFailed(t: String, code: Int) {}
          override fun onDiscoveryStopped(t: String) {}
          override fun onServiceLost(si: NsdServiceInfo) {}
          override fun onServiceFound(si: NsdServiceInfo) {
            main.post {
              if (finished || found.containsKey(si.serviceName)) return@post
              found[si.serviceName] = si
              queue.add(si)
              resolveNext()
            }
          }
        }
    var done = false
    complete = fun(err: String?) {
      if (done) return
      done = true
      finished = true
      try {
        nsd.stopServiceDiscovery(listener)
      } catch (_: Exception) {}
      if (lock.isHeld) lock.release()
      if (err != null) {
        promise.reject("discover_failed", err)
        return
      }
      val arr = Arguments.createArray()
      for ((name, host, port) in results.values) {
        val m = Arguments.createMap()
        m.putString("name", name)
        m.putString("host", host)
        m.putInt("port", port)
        arr.pushMap(m)
      }
      promise.resolve(arr)
    }
    try {
      lock.acquire()
      nsd.discoverServices(TYPE, NsdManager.PROTOCOL_DNS_SD, listener)
    } catch (e: Exception) {
      complete(e.message ?: "discover failed")
      return
    }
    main.postDelayed({ complete(null) }, timeoutMs.coerceIn(500, 15000))
  }
}
