package app.bluepine

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import android.net.VpnService
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.ParcelFileDescriptor
import libv2ray.CoreCallbackHandler
import libv2ray.CoreController
import libv2ray.Libv2ray
import kotlin.concurrent.thread

class TunnelService : VpnService() {
    companion object {
        @Volatile var running = false
        @Volatile var message = "Not connected"
    }

    private var tun: ParcelFileDescriptor? = null
    private var core: CoreController? = null
    private val handler = Handler(Looper.getMainLooper())

    private val check = object : Runnable {
        override fun run() {
            thread {
                try {
                    Api.call("/api/status", token = Api.prefs(this@TunnelService).getString("token", null))
                } catch (e: ApiError) {
                    if (e.code == 401 || e.code == 403) handler.post { shutdown(e.message ?: "Not available") }
                } catch (_: Exception) {
                }
            }
            handler.postDelayed(this, 60000)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "stop") {
            shutdown("Not connected")
            return START_NOT_STICKY
        }
        val config = intent?.getStringExtra("config")
        if (config == null) {
            shutdown("Not connected")
            return START_NOT_STICKY
        }
        if (running) return START_NOT_STICKY
        try {
            startForeground(1, notification())
            tun = Builder().setSession("Bluepine").setMtu(1500)
                .addAddress("10.10.10.2", 30).addRoute("0.0.0.0", 0)
                .addAddress("fd00::2", 126).addRoute("::", 0)
                .addDnsServer("1.1.1.1")
                .addDisallowedApplication(packageName)
                .establish() ?: throw IllegalStateException("VPN permission missing")
            Libv2ray.initCoreEnv(filesDir.absolutePath, "")
            val c = Libv2ray.newCoreController(object : CoreCallbackHandler {
                override fun startup() = 0L
                override fun shutdown() = 0L
                override fun onEmitStatus(p0: Long, p1: String?) = 0L
            })
            core = c
            c.startLoop(config, tun!!.fd)
            running = true
            message = "Connected"
            handler.postDelayed(check, 60000)
            val next = intent.getStringArrayListExtra("next") ?: arrayListOf()
            val awg = intent.getStringExtra("fallback")
            val token = intent.getStringExtra("token")
            if (next.isNotEmpty() || awg != null) thread {
                // 자동 모드: 실제 통신이 안 되면 다음 방식으로 바꾼다. 한 번 실패하면 다시 확인한다.
                val works = (1..2).any {
                    runCatching { c.measureDelay("https://www.gstatic.com/generate_204") > 0 }.getOrDefault(false)
                }
                // 연결된 뒤에도 30초마다 확인해서, 두 번 연속 끊기면 다음 방식으로 바꾼다.
                var queue: List<String> = next
                if (works) {
                    Api.prefs(this).edit().putString("lastGood", config).apply()
                    var misses = 0
                    while (core === c && misses < 2) {
                        Thread.sleep(30_000)
                        if (core !== c) return@thread
                        val ok = runCatching { c.measureDelay("https://www.gstatic.com/generate_204") > 0 }.getOrDefault(false)
                        misses = if (ok) 0 else misses + 1
                    }
                    queue = next + config
                }
                handler.post {
                    if (core !== c) return@post
                    val again = Intent(this, TunnelService::class.java)
                    if (queue.isNotEmpty()) {
                        again.putExtra("config", queue[0]).putExtra("next", ArrayList(queue.drop(1)))
                            .putExtra("fallback", awg).putExtra("token", token)
                        restart(again)
                    } else {
                        startService(Intent(this, AwgService::class.java).setAction("up")
                            .putExtra("config", awg).putExtra("token", token))
                        shutdown("Trying AmneziaWG...")
                    }
                }
            }
        } catch (e: Exception) {
            shutdown("Connection failed: ${e.message}")
        }
        return START_NOT_STICKY
    }

    /** 서비스는 유지한 채 다른 설정으로 다시 연결한다. */
    private fun restart(intent: Intent) {
        handler.removeCallbacks(check)
        runCatching { core?.stopLoop() }
        runCatching { tun?.close() }
        core = null
        tun = null
        running = false
        message = "Trying another protocol..."
        onStartCommand(intent, 0, 0)
    }

    private fun notification(): Notification {
        val b = if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java)
                .createNotificationChannel(NotificationChannel("vpn", "VPN", NotificationManager.IMPORTANCE_LOW))
            Notification.Builder(this, "vpn")
        } else @Suppress("DEPRECATION") Notification.Builder(this)
        return b.setContentTitle("Bluepine VPN is on").setSmallIcon(android.R.drawable.ic_lock_lock).build()
    }

    private fun shutdown(reason: String) {
        handler.removeCallbacks(check)
        runCatching { core?.stopLoop() }
        runCatching { tun?.close() }
        core = null
        tun = null
        running = false
        message = reason
        @Suppress("DEPRECATION") stopForeground(true)
        stopSelf()
    }

    override fun onRevoke() = shutdown("Disconnected")

    override fun onDestroy() {
        if (running) shutdown("Not connected")
        super.onDestroy()
    }
}
