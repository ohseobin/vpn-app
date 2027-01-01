package app.bluepine

import libv2ray.Libv2ray
import java.util.concurrent.Callable
import java.util.concurrent.ExecutorCompletionService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import android.app.Activity
import android.app.AlertDialog
import android.content.BroadcastReceiver
import android.content.Context
import android.content.IntentFilter
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.VpnService
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.*
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

private const val BG = "#FFF7F0"
private const val CARD = "#FFFFFF"
private const val LINE = "#F6E1D8"
private const val TEXT = "#4A3228"
private const val SUB = "#A0867A"
private const val BLUE = "#FF7E9D"
private const val GREEN = "#2FB891"

class MainActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private var busy = false
    private val lang get() = Api.prefs(this).getString("lang", null) ?: if (Locale.getDefault().language == "ko") "ko" else "zh"
    private val korean get() = lang == "ko"
    private fun tr(en: String, ko: String) = when (lang) { "ko" -> ko; "zh" -> ZH[en] ?: en; else -> en }
    private fun serverText(m: String?) = if (!korean) (if (m == "다시 로그인하세요.") tr("Please log in again.", "") else tr(m ?: "", "")) else mapOf(
        "다시 로그인하세요." to "다시 로그인하세요.",
        "Wrong ID or password." to "ID 또는 비밀번호가 맞지 않습니다.",
        "Account suspended." to "정지된 계정입니다.",
        "Subscription expired." to "이용 기간이 끝났습니다.",
        "Data used up." to "이번 달 데이터를 다 썼습니다.",
        "This account is registered to another device." to "다른 기기에 등록된 계정입니다.",
        "Too many attempts. Try again in 10 minutes." to "시도가 너무 많습니다. 10분 뒤에 다시 하세요.",
        "This device already used a free trial." to "이 기기는 이미 무료 체험을 사용했습니다.",
        "Not connected" to "연결 안 됨",
        "Connected" to "연결됨",
        "Disconnected" to "연결이 끊겼습니다",
        "Optimizing connection..." to "연결 최적화 중...",
        "Trying another protocol..." to "다른 방식으로 시도 중...",
        "Trying AmneziaWG..." to "AmneziaWG로 시도 중...",
        "WireGuard could not connect on this network" to "이 네트워크에서는 WireGuard로 연결할 수 없습니다"
    )[m] ?: m ?: ""
    private fun languageSwitch() = label(when (lang) { "en" -> "한국어로 보기"; "ko" -> "查看中文"; else -> "View in English" }, 14f, BLUE, center = true).apply {
        setPadding(0, dp(12), 0, dp(12))
        setOnClickListener {
            Api.prefs(this@MainActivity).edit().putString("lang", when (lang) { "en" -> "ko"; "ko" -> "zh"; else -> "en" }).apply()
            render()
        }
    }
    private var tab = 0
    private var advanced = false
    private var awgUp = false
    private var awgMessage: String? = null
    private val protocolId get() = Api.prefs(this).getString("protocol", "auto") ?: "auto"
    private val location get() = Api.prefs(this).getString("location", "tokyo") ?: "tokyo"

    /** (id, 국기, 영어 이름, 한국어 이름) */
    private fun places(): List<List<String>> {
        val nodes = session?.optJSONArray("nodes")
        val extra = (0 until (nodes?.length() ?: 0)).map { i ->
            val n = nodes!!.getJSONObject(i)
            when (val id = n.getString("id")) {
                "sg" -> listOf(id, "🇸🇬", "Singapore", "싱가포르")
                "us" -> listOf(id, "🇺🇸", "United States", "미국")
                "ie" -> listOf(id, "🇮🇪", "Ireland", "아일랜드")
                "hk" -> listOf(id, "🇭🇰", "Hong Kong", "홍콩")
                else -> listOf(id, "🌐", n.getString("name"), n.getString("name"))
            }
        }
        return listOf(listOf("tokyo", "🇯🇵", "Japan", "일본")) + extra
    }

    private val place get() = places().let { l -> l.firstOrNull { it[0] == location } ?: l[0] }

    private val useAwg get() = protocolId == "awg" || protocolId == "wg"
    private val auto get() = protocolId == "auto"
    private val protocolName get() = when (protocolId) {
        "auto" -> tr("Best (auto)", "최강 (자동)")
        "wg" -> "WireGuard"
        "pine" -> "Pinecone"
        "hy2" -> "Hysteria2"
        "hyo" -> "Hysteria2 + Salamander"
        "hop" -> "Port Hopping"
        "cdn" -> "CDN"
        "xhttp" -> "XHTTP + REALITY"
        "frag" -> "REALITY + Fragment"
        "ss" -> "Shadowsocks 2022"
        "awg" -> "AmneziaWG"
        else -> "VLESS + REALITY"
    }
    private val connected get() = TunnelService.running || awgUp

    private val awgState = object : BroadcastReceiver() {
        override fun onReceive(c: Context?, i: Intent?) {
            awgUp = i?.getBooleanExtra("up", false) ?: false
            awgMessage = i?.getStringExtra("message")
            if (awgUp && !auto && !useAwg) Api.prefs(this@MainActivity).edit().putString("protocol", "awg").apply()
        }
    }
    private var since = 0L
    private var shown = ""
    private var update: () -> Unit = {}

    private val refresh = object : Runnable {
        override fun run() {
            if (!connected) since = 0L else if (since == 0L) since = SystemClock.elapsedRealtime()
            update()
            handler.postDelayed(this, 500)
        }
    }

    private val session: JSONObject?
        get() = Api.prefs(this).getString("session", null)?.let { runCatching { JSONObject(it) }.getOrNull() }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun c(hex: String) = Color.parseColor(hex)

    private fun shape(fill: String, radius: Int, stroke: String? = null, width: Int = 1) = GradientDrawable().apply {
        setColor(c(fill))
        cornerRadius = dp(radius).toFloat()
        if (stroke != null) setStroke(dp(width), c(stroke))
    }

    private fun label(t: String, size: Float = 15f, color: String = TEXT, bold: Boolean = false, center: Boolean = false) =
        TextView(this).apply {
            text = t
            textSize = size
            setTextColor(c(color))
            if (bold) typeface = Typeface.DEFAULT_BOLD
            if (center) gravity = Gravity.CENTER
        }

    private fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

    private fun LinearLayout.put(v: View, top: Int = 0, w: Int = -1, h: Int = -2) {
        addView(v, LinearLayout.LayoutParams(w, h).apply { topMargin = dp(top); gravity = Gravity.CENTER_HORIZONTAL })
    }

    private fun card(title: String, sub: String, right: String = "", color: String = SUB) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL
        background = shape(CARD, 28, LINE, 2)
        foreground = obtainStyledAttributes(intArrayOf(android.R.attr.selectableItemBackground)).let { a -> a.getDrawable(0).also { a.recycle() } }
        setPadding(dp(20), dp(17), dp(20), dp(17))
        val texts = column()
        texts.put(label(title, 16f, TEXT, true))
        texts.put(label(sub, 13f, SUB), 2)
        addView(texts, LinearLayout.LayoutParams(0, -2, 1f))
        addView(label(right, 14f, color, true))
    }

    private fun wide(t: String, fill: String = BLUE, action: () -> Unit) = Button(this).apply {
        text = t
        isAllCaps = false
        textSize = 16f
        setTextColor(Color.WHITE)
        background = shape(fill, 28)
        stateListAnimator = null
        setOnClickListener { action() }
    }

    private fun input(h: String) = EditText(this).apply {
        hint = h
        setSingleLine()
        textSize = 16f
        setTextColor(c(TEXT))
        setHintTextColor(c(SUB))
        background = shape(CARD, 26, LINE, 2)
        setPadding(dp(18), dp(16), dp(18), dp(16))
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.statusBarColor = c(BG)
        window.navigationBarColor = c(CARD)
        // 밝은 배경이므로 상태 표시줄 아이콘은 어둡게
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or
            (if (Build.VERSION.SDK_INT >= 26) View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR else 0)
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 2)
        render()
    }

    override fun onResume() {
        super.onResume()
        Updater.check(this, korean)
        if (session != null && Breach.due(this)) checkBreach(Breach.email(this)!!, false)
        val filter = IntentFilter(AWG_STATE)
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(awgState, filter, RECEIVER_NOT_EXPORTED) else registerReceiver(awgState, filter)
        startService(Intent(this, AwgService::class.java))
        handler.post(refresh)
    }
    override fun onPause() { handler.removeCallbacks(refresh); unregisterReceiver(awgState); super.onPause() }

    private fun render() {
        shown = ""
        update = {}
        val root = column().apply { setBackgroundColor(c(BG)); fitsSystemWindows = true }
        val body = column().apply { setPadding(dp(24), dp(20), dp(24), dp(20)) }
        val scroll = ScrollView(this).apply { isFillViewport = true; addView(body) }
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        if (session == null) {
            login(body)
        } else {
            when (tab) { 0 -> home(body); 1 -> servers(body); else -> account(body) }
            val bar = LinearLayout(this).apply { setBackgroundColor(c(CARD)) }
            listOf(tr("Home", "홈"), tr("Servers", "서버"), tr("Account", "계정")).forEachIndexed { i, name ->
                val color = if (i == tab) BLUE else SUB
                val item = column().apply {
                    setPadding(0, dp(10), 0, dp(12))
                    setOnClickListener { tab = i; render() }
                }
                item.put(NavIcon(this, i, c(color)), 0, dp(26), dp(26))
                item.put(label(name, 12f, color, i == tab, true), 3)
                bar.addView(item, LinearLayout.LayoutParams(0, -2, 1f))
            }
            root.addView(bar)
        }
        setContentView(root)
        update()
    }

    private fun login(body: LinearLayout) {
        val user = input(tr("ID", "아이디")).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            setText(Api.prefs(context).getString("user", ""))
        }
        val pass = input(tr("Password", "비밀번호")).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
        pass.setText(Vault.load(this) ?: "")
        val remember = CheckBox(this).apply {
            text = tr("Remember ID and password", "아이디·비밀번호 기억")
            setTextColor(c(SUB))
            isChecked = Api.prefs(context).getBoolean("remember", true)
        }
        val error = label("", 14f, "#D92D43", center = true)
        lateinit var button: Button
        button = wide(tr("Log in", "로그인")) {
            val name = user.text.toString().trim()
            val req = JSONObject().put("username", name).put("password", pass.text.toString()).put("device_id", Api.deviceId(this)).put("device_name", "${Build.MANUFACTURER} ${Build.MODEL}".take(60))
            val keep = remember.isChecked
            val typed = pass.text.toString()
            button.isEnabled = false
            error.text = ""
            thread {
                try {
                    val r = Api.call("/api/login", req)
                    Api.prefs(this).edit().putString("user", name).putString("account", name).putString("token", r.getString("token"))
                        .putString("session", r.toString()).putBoolean("remember", keep).apply()
                    Vault.save(this, if (keep) typed else null)
                    if (!keep) Api.prefs(this).edit().remove("user").apply()
                    runOnUiThread { tab = 0; render() }
                } catch (e: Exception) {
                    runOnUiThread {
                        button.isEnabled = true
                        error.text = if (e is ApiError) serverText(e.message) else tr("Cannot reach the server", "서버에 연결할 수 없습니다")
                    }
                }
            }
        }
        body.put(MascotButton(this).apply { on = true; isClickable = false }, 24, dp(180), dp(180))
        body.put(label("Bluepine", 34f, TEXT, true, true), 8)
        body.put(label(tr("Start a secure connection", "안전한 연결을 시작하세요"), 15f, SUB, center = true), 8)
        body.put(user, 36)
        body.put(pass, 12)
        body.put(remember, 8)
        body.put(button, 12, -1, dp(56))
        body.put(error, 16)
        body.put(label(tr("Privacy policy", "개인정보처리방침"), 13f, SUB, center = true).apply { setOnClickListener { openPrivacy() } }, 8)
        body.put(languageSwitch(), 8)
    }

    private val context: Activity get() = this

    private fun home(body: LinearLayout) {
        val status = label("", 22f, TEXT, true, true)
        val time = label("", 15f, SUB, center = true)
        val button = MascotButton(this).apply { setOnClickListener { toggle() } }
        body.put(label("🌲 Bluepine 🌸", 20f, TEXT, true, true))
        val map = MapView(this)
        map.location = place[0]
        map.city = if (place[0] == "tokyo") "Tokyo" else place[2]
        body.put(button, 8, dp(230), dp(230))
        body.put(status, 4)
        body.put(time, 4)
        body.put(map, 16, -1, dp(180))
        body.put(card(place[1] + "  " + tr(place[2], place[3]), protocolName, tr("Change ›", "변경 ›")).apply {
            setOnClickListener { tab = 1; render() }
        }, 20)
        update = {
            val on = connected
            map.connected = on
            val t = if (on) (SystemClock.elapsedRealtime() - since) / 1000 else 0L
            time.text = if (on) String.format(Locale.US, "%02d:%02d:%02d", t / 3600, t / 60 % 60, t % 60) else serverText((if (useAwg) awgMessage else null) ?: TunnelService.message)
            val key = "$on $busy"
            if (key != shown) {
                shown = key
                status.text = if (busy) tr("Waking up…", "일어나는 중… 🥱") else if (on) tr("Safe and sound! 💚", "안전하게 지키는 중! 💚") else tr("Zzz… tap me to wake", "쿨쿨… 눌러서 깨워 주세요")
                status.setTextColor(c(if (on) GREEN else TEXT))
                button.on = on
            }
        }
    }

    private fun servers(body: LinearLayout) {
        body.put(label(tr("Servers", "서버"), 24f, TEXT, true))
        places().forEachIndexed { i, x ->
            val selected = x[0] == place[0]
            body.put(card(x[1] + "  " + tr(x[2], x[3]), if (x[0] == "tokyo") tr("Tokyo", "도쿄") else "", if (selected) tr("✓ Selected", "✓ 선택됨") else "", GREEN).apply {
                setOnClickListener {
                    if (connected) Toast.makeText(context, tr("Disconnect first", "먼저 연결을 해제하세요"), Toast.LENGTH_SHORT).show()
                    else {
                        Api.prefs(context).edit().putString("location", x[0]).apply()
                        render()
                    }
                }
            }, if (i == 0) 20 else 12)
        }
        protocol(body)
    }

    private fun protocol(body: LinearLayout) {
        body.put(card(tr("Connection method", "연결 방식"), protocolName, if (advanced) tr("Close", "닫기") else tr("Change ›", "변경 ›"), BLUE).apply {
            setOnClickListener { advanced = !advanced; render() }
        }, 28)
        if (!advanced) return
        listOf(Triple("auto", tr("Best (auto)", "최강 (자동)"), tr("Tests all, uses the fastest", "모두 시험해 가장 빠른 것")),
            Triple("pine", "Pinecone", tr("Our own mode for strict networks", "자체 방식, 강한 차단용")),
            Triple("xhttp", "XHTTP + REALITY", tr("Looks like normal web traffic", "일반 웹처럼 보임")),
            Triple("frag", "REALITY + Fragment", tr("Splits the TLS hello", "TLS 인사를 잘게 나눔")),
            Triple("ss", "Shadowsocks 2022", tr("Light; often blocked in China", "가벼움, 중국에선 자주 막힘")),
            Triple("hy2", "Hysteria2", tr("Fast on unstable networks, UDP", "불안정한 망에서 빠름")),
            Triple("hyo", "Hysteria2 + Salamander", tr("Disguised UDP", "UDP를 위장")),
            Triple("hop", "Port Hopping", tr("Hysteria2 changing ports", "UDP 포트를 계속 바꿈")),
            Triple("cdn", "CDN", tr("Via Cloudflare; Japan only", "Cloudflare 경유, 일본만")),
            Triple("reality", "VLESS + REALITY", tr("Default", "기본")),
            Triple("awg", "AmneziaWG", tr("UDP, often faster", "UDP 방식")),
            Triple("wg", "WireGuard", tr("Fast; easy to block", "빠름, 차단되기 쉬움"))).forEach { (id, name, sub) ->
            val selected = id == protocolId
            body.put(card(name, sub, if (selected) tr("✓ Selected", "✓ 선택됨") else "", GREEN).apply {
                setOnClickListener {
                    if (connected) Toast.makeText(context, tr("Disconnect first", "먼저 연결을 해제하세요"), Toast.LENGTH_SHORT).show()
                    else {
                        Api.prefs(context).edit().putString("protocol", id).apply()
                        awgMessage = null
                        render()
                    }
                }
            }, 12)
        }
    }

    private fun account(body: LinearLayout) {
        val expires = session?.optLong("expires") ?: 0L
        val date = SimpleDateFormat("yyyy-MM-dd", Locale.KOREA).format(Date(expires * 1000))
        val days = maxOf(0L, (expires - System.currentTimeMillis() / 1000 + 86399) / 86400)
        body.put(label(tr("Account", "계정"), 24f, TEXT, true))
        body.put(card(Api.prefs(this).getString("account", null) ?: Api.prefs(this).getString("user", "") ?: "", tr("ID", "아이디")), 20)
        body.put(card(date, tr("Expires", "만료일"), if (lang == "zh") "剩余 $days 天" else tr("$days days left", "${days}일 남음"), GREEN), 12)
        // Play 버전은 결제가 있는 웹사이트로 안내하지 않는다.
        if (!BuildConfig.PLAY) body.put(card(tr("This device", "이 기기"), tr("Manage devices on the website", "기기는 웹사이트 '내 계정'에서 관리해요")), 12)
        body.put(card(tr("Version", "버전"), BuildConfig.VERSION_NAME), 12)
        breachCard(body)
        body.put(card(tr("Privacy policy", "개인정보처리방침"), "", "›").apply { setOnClickListener { openPrivacy() } }, 12)
        body.put(wide(tr("Log out", "로그아웃"), "#E5484D") {
            AlertDialog.Builder(this).setMessage(tr("Log out?", "로그아웃할까요?"))
                .setPositiveButton(tr("Log out", "로그아웃")) { _, _ -> stopVpn(); logout() }
                .setNegativeButton(tr("Cancel", "취소"), null).show()
        }, 28, -1, dp(52))
        body.put(languageSwitch(), 8)
    }

    private fun breachCard(body: LinearLayout) {
        val email = Breach.email(this)
        val found = Breach.found(this)
        val sub = if (email == null) tr("Check if your email has leaked", "내 이메일이 유출됐는지 확인") else
            email + " · " + SimpleDateFormat("MM-dd HH:mm", Locale.KOREA).format(Date(Breach.checkedAt(this)))
        val state = if (email == null) tr("Set up ›", "시작 ›") else if (found.isEmpty()) tr("No leaks found", "유출 없음") else if (lang == "zh") "泄露 ${found.size} 条" else tr("${found.size} leaks", "유출 ${found.size}건")
        body.put(card(tr("Dark web monitoring", "다크웹 모니터링"), sub, state, if (found.isEmpty()) GREEN else "#D92D43").apply {
            setOnClickListener { if (email == null) askEmail() else showBreaches() }
        }, 12)
    }

    private fun askEmail() {
        val field = input(tr("Email", "이메일")).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS }
        AlertDialog.Builder(this).setTitle(tr("Dark web monitoring", "다크웹 모니터링"))
            .setMessage(tr("Your email is sent to XposedOrNot, an outside service, to search known leaks. We check once a day when you open the app.",
                "알려진 유출 목록을 찾기 위해 이메일을 외부 서비스 XposedOrNot에 보냅니다. 앱을 열 때 하루 한 번 다시 확인해요."))
            .setView(field)
            .setPositiveButton(tr("Check", "확인")) { _, _ ->
                val email = field.text.toString().trim()
                if (android.util.Patterns.EMAIL_ADDRESS.matcher(email).matches()) checkBreach(email, true)
                else Toast.makeText(this, tr("Check the email address", "이메일 주소를 확인해 주세요"), Toast.LENGTH_SHORT).show()
            }
            .setNegativeButton(tr("Cancel", "취소"), null).show()
    }

    private fun showBreaches() {
        val found = Breach.found(this)
        val text = if (found.isEmpty()) tr("Not found in known leaks. This does not guarantee safety.", "알려진 유출 목록에는 없어요. 완전히 안전하다는 뜻은 아니에요.")
            else tr("Change the password on these sites, and anywhere you reused it:", "아래 서비스와, 같은 비밀번호를 쓴 곳의 비밀번호를 바꾸세요:") + "\n\n" + found.joinToString("\n")
        AlertDialog.Builder(this).setTitle(tr("Dark web monitoring", "다크웹 모니터링")).setMessage(text)
            .setPositiveButton(tr("Check again", "다시 확인")) { _, _ -> Breach.email(this)?.let { checkBreach(it, true) } }
            .setNeutralButton(tr("Turn off", "끄기")) { _, _ -> Breach.clear(this); render() }
            .setNegativeButton(tr("Close", "닫기"), null).show()
    }

    /** byUser=false 는 하루 한 번 자동 확인: 새 유출이 있을 때만 알린다. */
    private fun checkBreach(email: String, byUser: Boolean) {
        thread {
            val result = runCatching { Breach.lookup(email) }
            runOnUiThread {
                if (isFinishing || isDestroyed || session == null) return@runOnUiThread
                val list = result.getOrNull()
                if (list == null) {
                    if (byUser) Toast.makeText(this, tr("Could not check. Try again later.", "확인하지 못했어요. 잠시 뒤에 다시 해 주세요."), Toast.LENGTH_LONG).show()
                    return@runOnUiThread
                }
                val new = Breach.save(this, email, list)
                render()
                if (byUser || new.isNotEmpty()) showBreaches()
            }
        }
    }

    private fun logout() {
        Api.prefs(this).edit().remove("session").remove("token").apply()
        Breach.clear(this)
        render()
    }

    private fun stopVpn() {
        if (TunnelService.running) startService(Intent(this, TunnelService::class.java).setAction("stop"))
        if (awgUp) startService(Intent(this, AwgService::class.java).setAction("down"))
    }

    private val privacyUrl = "https://get.delistapp.com/privacy"

    private fun openPrivacy() {
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse(privacyUrl))) }
    }

    /** Play 정책: VPN을 켜기 전에 앱 안에서 VpnService 사용을 따로 알리고 동의를 받는다. */
    private fun askVpnConsent() {
        AlertDialog.Builder(this).setCancelable(false).setTitle(tr("About the VPN connection", "VPN 연결 안내"))
            .setMessage(tr("Bluepine uses Android's VpnService to create an encrypted tunnel from this device to the server you choose. While connected, your device's internet traffic goes through that server.\n\nWe do not record the sites you visit or the contents of your traffic, and we do not sell it or use it for ads.",
                "Bluepine은 안드로이드의 VpnService를 사용해 이 기기와 선택한 서버 사이에 암호화된 통로를 만듭니다. 연결된 동안 기기의 인터넷 통신은 그 서버를 거칩니다.\n\n방문한 사이트나 통신 내용은 기록하지 않으며, 판매하거나 광고에 쓰지 않습니다."))
            .setPositiveButton(tr("Agree", "동의")) { _, _ -> Api.prefs(this).edit().putBoolean("vpnConsent", true).apply(); toggle() }
            .setNegativeButton(tr("Decline", "동의 안 함"), null)
            .setNeutralButton(tr("Privacy policy", "개인정보처리방침")) { _, _ -> openPrivacy() }
            .show()
    }

    private fun toggle() {
        if (connected) return stopVpn()
        if (busy) return
        if (BuildConfig.PLAY && !Api.prefs(this).getBoolean("vpnConsent", false)) return askVpnConsent()
        busy = true
        val token = Api.prefs(this).getString("token", null)
        thread {
            try {
                val r = Api.call("/api/status", token = token)
                runOnUiThread {
                    busy = false
                    session?.put("expires", r.getLong("expires"))?.apply { if (r.has("ssUser")) put("ssUser", r.get("ssUser")); r.optJSONObject("server")?.let { put("server", it) }; r.optJSONArray("nodes")?.let { put("nodes", it) } }?.let { Api.prefs(this).edit().putString("session", it.toString()).apply() }
                    val ask = VpnService.prepare(this)
                    if (ask != null) startActivityForResult(ask, 1) else connect()
                }
            } catch (e: Exception) {
                runOnUiThread {
                    busy = false
                    TunnelService.message = if (e is ApiError) serverText(e.message) else tr("Cannot reach the server", "서버에 연결할 수 없습니다")
                    if (e is ApiError && e.code == 401) logout()
                }
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == 1 && resultCode == RESULT_OK) connect()
    }

    private fun connect() {
        val s = located(session ?: return, location)
        if (useAwg) {
            val plain = protocolId == "wg"
            if (s.isNull(if (plain) "wg" else "awg")) {
                TunnelService.message = tr("Log out and log in again to use this", "로그아웃 후 다시 로그인해 주세요")
                awgMessage = null
                return
            }
            startService(Intent(this, AwgService::class.java).setAction("up")
                .putExtra("config", awgConfig(s, plain)).putExtra("token", Api.prefs(this).getString("token", null)))
            return
        }
        val hy = hysteriaConfig(s)
        val pine = xhttpConfig(s, true)
        val chosen = when (protocolId) {
            "pine" -> pine
            "hy2" -> hy
            "hyo" -> hysteriaConfig(s, true)
            "hop" -> hysteriaConfig(s, true, true)
            "cdn" -> cdnConfig(s)
            "xhttp" -> xhttpConfig(s)
            "frag" -> xrayConfig(s, true)
            "ss" -> ssConfig(s)
            else -> xrayConfig(s)
        }
        if (chosen == null) {
            TunnelService.message = tr("Not available yet. Log out and log in again.", "로그아웃 후 다시 로그인해 주세요")
            awgMessage = null
            return
        }
        awgMessage = null
        if (!auto) return start(Intent(this, TunnelService::class.java).putExtra("config", chosen))
        val all = listOfNotNull(xrayConfig(s), xrayConfig(s, true), pine, xhttpConfig(s), hy, hysteriaConfig(s, true), hysteriaConfig(s, true, true), ssConfig(s), cdnConfig(s))
        val awg = if (s.isNull("awg")) null else awgConfig(s)
        val token = Api.prefs(this).getString("token", null)
        busy = true
        shown = ""
        TunnelService.message = tr("Finding the fastest route...", "가장 빠른 길 찾는 중...")
        thread {
            val ordered = fastest(all)
            runOnUiThread {
                busy = false
                start(Intent(this, TunnelService::class.java).putExtra("config", ordered[0])
                    .putExtra("next", ArrayList(ordered.drop(1))).putExtra("fallback", awg).putExtra("token", token))
            }
        }
    }

    /** 모든 방식을 동시에 시험한다. 응답이 빠른 순, 실패한 것은 원래 순서대로 뒤에 둔다. */
    private fun fastest(configs: List<String>): List<String> {
        Libv2ray.initCoreEnv(filesDir.absolutePath, "")
        val pool = Executors.newFixedThreadPool(configs.size)
        // 먼저 성공한 길이 나오면 나머지를 기다리지 않고 바로 쓴다.
        val race = ExecutorCompletionService<Pair<Int, Long>>(pool)
        configs.forEachIndexed { i, config ->
            race.submit(Callable { i to runCatching { Libv2ray.measureOutboundDelay(config, "https://www.gstatic.com/generate_204") }.getOrDefault(-1L) })
        }
        val deadline = System.currentTimeMillis() + 8000
        var winner = -1
        var left = configs.size
        while (winner < 0 && left > 0) {
            val done = race.poll(deadline - System.currentTimeMillis(), TimeUnit.MILLISECONDS) ?: break
            left--
            val (i, delay) = runCatching { done.get() }.getOrNull() ?: continue
            if (delay > 0) winner = i
        }
        pool.shutdownNow()
        // 나머지는 지난번에 성공한 방식부터 예비로 둔다.
        val last = Api.prefs(this).getString("lastGood", null)
        val rest = configs.indices.filter { it != winner }.sortedBy { if (configs[it] == last) 0 else 1 }
        return (listOfNotNull(winner.takeIf { it >= 0 }) + rest).map { configs[it] }
    }

    private fun start(i: Intent) {
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(i) else startService(i)
    }
}
