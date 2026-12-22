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
        @Volatile var message = "연결 안 됨"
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
                    if (e.code == 401 || e.code == 403) handler.post { shutdown(e.message ?: "이용할 수 없습니다") }
                } catch (_: Exception) {
                }
            }
            handler.postDelayed(this, 60000)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "stop") {
            shutdown("연결 안 됨")
            return START_NOT_STICKY
        }
        val config = intent?.getStringExtra("config")
        if (config == null) {
            shutdown("연결 안 됨")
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
                .establish() ?: throw IllegalStateException("VPN 권한이 없습니다")
            Libv2ray.initCoreEnv(filesDir.absolutePath, "")
            val c = Libv2ray.newCoreController(object : CoreCallbackHandler {
                override fun startup() = 0L
                override fun shutdown() = 0L
                override fun onEmitStatus(p0: Long, p1: String?) = 0L
            })
            core = c
            c.startLoop(config, tun!!.fd)
            running = true
            message = "연결됨 (일본 도쿄)"
            handler.postDelayed(check, 60000)
        } catch (e: Exception) {
            shutdown("연결 실패: ${e.message}")
        }
        return START_NOT_STICKY
    }

    private fun notification(): Notification {
        val b = if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java)
                .createNotificationChannel(NotificationChannel("vpn", "VPN", NotificationManager.IMPORTANCE_LOW))
            Notification.Builder(this, "vpn")
        } else @Suppress("DEPRECATION") Notification.Builder(this)
        return b.setContentTitle("Bluepine VPN 사용 중").setSmallIcon(android.R.drawable.ic_lock_lock).build()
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

    override fun onRevoke() = shutdown("연결이 해제됐습니다")

    override fun onDestroy() {
        if (running) shutdown("연결 안 됨")
        super.onDestroy()
    }
}
