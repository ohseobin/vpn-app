package app.bluepine

import android.app.Activity
import android.content.Intent
import android.net.VpnService
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.widget.*
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

class MainActivity : Activity() {
    private lateinit var user: EditText
    private lateinit var pass: EditText
    private lateinit var button: Button
    private lateinit var status: TextView
    private val handler = Handler(Looper.getMainLooper())
    private var config: String? = null
    private var expires = ""
    private var busy = false

    private val refresh = object : Runnable {
        override fun run() {
            val on = TunnelService.running
            status.text = TunnelService.message + if (expires.isEmpty()) "" else "\n만료일: $expires"
            button.text = if (on) "연결 해제" else if (busy) "확인 중..." else "로그인 후 연결"
            button.isEnabled = !busy
            handler.postDelayed(this, 500)
        }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        user = EditText(this).apply { hint = "ID"; setSingleLine(); setText(Api.prefs(context).getString("user", "")) }
        pass = EditText(this).apply { hint = "비밀번호"; inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        status = TextView(this).apply { textSize = 18f; setPadding(0, 32, 0, 32) }
        button = Button(this).apply { setOnClickListener { toggle() } }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 96, 48, 48)
            fitsSystemWindows = true
        }
        box.addView(TextView(context()).apply { text = "Bluepine"; textSize = 28f })
        listOf(user, pass, status, button).forEach { box.addView(it) }
        box.addView(TextView(context()).apply { text = "서버: 일본 도쿄\n싱가포르, 미국: 추가 예정"; setPadding(0, 32, 0, 0) })
        setContentView(box)
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 2)
    }

    private fun context() = this

    override fun onResume() { super.onResume(); handler.post(refresh) }
    override fun onPause() { handler.removeCallbacks(refresh); super.onPause() }

    private fun toggle() {
        if (TunnelService.running) {
            startService(Intent(this, TunnelService::class.java).setAction("stop"))
            return
        }
        val name = user.text.toString().trim()
        val body = JSONObject().put("username", name).put("password", pass.text.toString()).put("device_id", Api.deviceId(this))
        busy = true
        thread {
            try {
                val r = Api.call("/api/login", body)
                Api.prefs(this).edit().putString("user", name).putString("token", r.getString("token")).apply()
                runOnUiThread {
                    busy = false
                    pass.setText("")
                    config = xrayConfig(r)
                    expires = SimpleDateFormat("yyyy-MM-dd", Locale.KOREA).format(Date(r.getLong("expires") * 1000))
                    val ask = VpnService.prepare(this)
                    if (ask != null) startActivityForResult(ask, 1) else connect()
                }
            } catch (e: Exception) {
                runOnUiThread {
                    busy = false
                    TunnelService.message = if (e is ApiError) e.message ?: "로그인 실패" else "서버에 연결할 수 없습니다"
                }
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == 1 && resultCode == RESULT_OK) connect()
    }

    private fun connect() {
        val i = Intent(this, TunnelService::class.java).putExtra("config", config)
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(i) else startService(i)
    }
}
