package app.bluepine

import android.app.Service
import android.content.Intent
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import org.amnezia.awg.backend.GoBackend
import org.amnezia.awg.backend.NoopTunnelActionHandler
import org.amnezia.awg.backend.Tunnel
import org.amnezia.awg.config.Config
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

const val AWG_STATE = "app.bluepine.AWG_STATE"

/** plain이면 난독화 값 없이 일반 WireGuard로 접속한다. */
fun awgConfig(login: JSONObject, plain: Boolean = false): String {
    val a = login.getJSONObject(if (plain) "wg" else "awg")
    val p = a.optJSONObject("params")
    val extra = p?.keys()?.asSequence()?.joinToString("\n") { "$it = ${p.get(it)}" } ?: ""
    return """[Interface]
PrivateKey = ${a.getString("privateKey")}
Address = ${a.getString("address")}
DNS = 1.1.1.1
MTU = 1280
$extra

[Peer]
PublicKey = ${a.getString("serverKey")}
Endpoint = ${a.getString("endpoint")}
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
"""
}

class AwgService : Service() {
    private val worker = Executors.newSingleThreadExecutor()
    private val handler = Handler(Looper.getMainLooper())
    private val backend by lazy { GoBackend(applicationContext, NoopTunnelActionHandler()) }
    private var up = false
    private var token: String? = null
    @Volatile private var cancelled = false

    // (MTU, Jc). null은 서버가 준 값을 그대로 쓴다. MTU와 Jc는 서버와 달라도 된다.
    private val variants = listOf(1280 to null, 1200 to 8, 1120 to 3)

    private fun tuned(base: String, mtu: Int, jc: Int?): String {
        val text = base.replace(Regex("(?m)^MTU = .*$"), "MTU = $mtu")
        return if (jc == null) text else text.replace(Regex("(?m)^Jc = .*$"), "Jc = $jc")
    }

    /** 작은 응답이 아니라 큰 데이터를 받아 봐야 MTU 문제가 드러난다. */
    private fun passesTraffic(): Boolean = runCatching {
        val c = URL("https://speed.cloudflare.com/__down?bytes=60000").openConnection() as HttpURLConnection
        c.connectTimeout = 7000
        c.readTimeout = 7000
        try {
            c.inputStream.use { it.readBytes().size >= 60000 }
        } finally {
            c.disconnect()
        }
    }.getOrDefault(false)

    private fun connect(base: String) {
        val prefs = getSharedPreferences("awg", MODE_PRIVATE)
        val last = prefs.getInt("variant", 0).coerceIn(variants.indices)
        for (i in listOf(last) + variants.indices.filter { it != last }) {
            if (cancelled) return
            val (mtu, jc) = variants[i]
            backend.setState(tunnel, Tunnel.State.UP, Config.parse(tuned(base, mtu, jc).byteInputStream()))
            up = true
            report("Optimizing connection...")
            if (passesTraffic()) {
                prefs.edit().putInt("variant", i).apply()
                report("Connected")
                handler.removeCallbacks(check)
                handler.postDelayed(check, 60000)
                return
            }
            backend.setState(tunnel, Tunnel.State.DOWN, null)
            Thread.sleep(500)
        }
        if (!cancelled) down("WireGuard could not connect on this network")
    }

    private val tunnel = object : Tunnel {
        override fun getName() = "bluepine"
        override fun isIpv4ResolutionPreferred() = true
        override fun isMetered() = false
        override fun onStateChange(newState: Tunnel.State) {
            up = newState == Tunnel.State.UP
        }
    }

    private val check = object : Runnable {
        override fun run() {
            worker.execute {
                try {
                    Api.call("/api/status", token = token)
                } catch (e: ApiError) {
                    if (e.code == 401 || e.code == 403) down(e.message ?: "Not available")
                } catch (_: Exception) {
                }
            }
            handler.postDelayed(this, 60000)
        }
    }

    private fun report(message: String) =
        sendBroadcast(Intent(AWG_STATE).setPackage(packageName).putExtra("up", up).putExtra("message", message))

    private fun down(reason: String) {
        runCatching { backend.setState(tunnel, Tunnel.State.DOWN, null) }
        up = false
        handler.removeCallbacks(check)
        report(reason)
        stopSelf()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            "up" -> {
                val text = intent.getStringExtra("config") ?: return START_NOT_STICKY
                token = intent.getStringExtra("token")
                cancelled = false
                worker.execute {
                    try {
                        connect(text)
                    } catch (e: Exception) {
                        down("Connection failed: ${e.message}")
                    }
                }
            }
            "down" -> {
                cancelled = true
                worker.execute { down("Not connected") }
            }
            else -> if (up) report("Connected") else { report("Not connected"); stopSelf() }
        }
        return START_NOT_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
