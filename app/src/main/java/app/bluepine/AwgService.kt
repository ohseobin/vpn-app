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
import java.util.concurrent.Executors

const val AWG_STATE = "app.bluepine.AWG_STATE"

fun awgConfig(login: JSONObject, self: String): String {
    val a = login.getJSONObject("awg")
    val p = a.getJSONObject("params")
    val extra = p.keys().asSequence().joinToString("\n") { "$it = ${p.get(it)}" }
    return """[Interface]
PrivateKey = ${a.getString("privateKey")}
Address = ${a.getString("address")}
DNS = 1.1.1.1
MTU = 1280
ExcludedApplications = $self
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

    private val tunnel = object : Tunnel {
        override fun getName() = "bluepine"
        override fun isIpv4ResolutionPreferred() = true
        override fun isMetered() = false
        override fun onStateChange(newState: Tunnel.State) {
            up = newState == Tunnel.State.UP
            report(if (up) "Connected (Tokyo)" else "Not connected")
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
                worker.execute {
                    try {
                        backend.setState(tunnel, Tunnel.State.UP, Config.parse(text.byteInputStream()))
                        up = true
                        report("Connected (Tokyo)")
                        handler.removeCallbacks(check)
                        handler.postDelayed(check, 60000)
                    } catch (e: Exception) {
                        down("Connection failed: ${e.message}")
                    }
                }
            }
            "down" -> worker.execute { down("Not connected") }
            else -> if (up) report("Connected (Tokyo)") else { report("Not connected"); stopSelf() }
        }
        return START_NOT_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
