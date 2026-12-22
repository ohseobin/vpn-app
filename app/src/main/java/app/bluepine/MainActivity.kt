package app.bluepine

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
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

    private lateinit var form: LinearLayout
    private lateinit var detail: TextView
    private var shown = ""

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun c(hex: String) = Color.parseColor(hex)

    private fun shape(fill: String, radius: Int, stroke: String? = null, width: Int = 1) = GradientDrawable().apply {
        setColor(c(fill))
        cornerRadius = dp(radius).toFloat()
        if (stroke != null) setStroke(dp(width), c(stroke))
    }

    private fun label(t: String, size: Float, color: String, bold: Boolean = false) = TextView(this).apply {
        text = t
        textSize = size
        setTextColor(c(color))
        gravity = Gravity.CENTER
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun input(h: String) = EditText(this).apply {
        hint = h
        setSingleLine()
        textSize = 16f
        setTextColor(c("#F1F5F9"))
        setHintTextColor(c("#64748B"))
        background = shape("#1E293B", 14, "#334155")
        setPadding(dp(18), dp(16), dp(18), dp(16))
    }

    private fun LinearLayout.put(v: View, top: Int, w: Int = -1, h: Int = -2) {
        addView(v, LinearLayout.LayoutParams(w, h).apply { topMargin = dp(top); gravity = Gravity.CENTER_HORIZONTAL })
    }

    private val refresh = object : Runnable {
        override fun run() {
            val on = TunnelService.running
            val now = "$on $busy ${TunnelService.message} $expires"
            if (now != shown) {
                shown = now
                status.text = TunnelService.message
                status.setTextColor(c(if (on) "#34D399" else "#CBD5E1"))
                detail.text = if (expires.isEmpty()) "" else "만료일 $expires"
                button.text = if (busy) "확인 중" else if (on) "해제" else "연결"
                button.background = shape(if (on) "#064E3B" else "#1E3A8A", 90, if (on) "#34D399" else "#60A5FA", 4)
                button.isEnabled = !busy
                form.visibility = if (on) View.GONE else View.VISIBLE
            }
            handler.postDelayed(this, 300)
        }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.statusBarColor = c("#0F172A")
        window.navigationBarColor = c("#0F172A")
        user = input("아이디").apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            setText(Api.prefs(context).getString("user", ""))
        }
        pass = input("비밀번호").apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        status = label("", 20f, "#CBD5E1", true)
        detail = label("", 14f, "#94A3B8")
        button = Button(this).apply {
            textSize = 26f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.WHITE)
            stateListAnimator = null
            setOnClickListener { toggle() }
        }
        form = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        form.put(user, 0)
        form.put(pass, 12)

        val server = label("🇯🇵  일본 도쿄", 16f, "#F1F5F9", true).apply {
            background = shape("#1E293B", 14)
            setPadding(0, dp(16), 0, dp(16))
        }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(28), dp(28), dp(28), dp(28))
        }
        box.put(label("Bluepine", 24f, "#F1F5F9", true), 8)
        box.put(button, 36, dp(180), dp(180))
        box.put(status, 24)
        box.put(detail, 6)
        box.put(form, 28)
        box.put(server, 20)
        box.put(label("싱가포르 · 미국 추가 예정", 13f, "#64748B"), 10)
        setContentView(ScrollView(this).apply {
            setBackgroundColor(c("#0F172A"))
            isFillViewport = true
            fitsSystemWindows = true
            addView(box)
        })
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 2)
    }

    private val context: Activity get() = this

    override fun onResume() { super.onResume(); shown = ""; handler.post(refresh) }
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
