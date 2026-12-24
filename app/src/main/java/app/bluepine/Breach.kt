package app.bluepine

import android.content.Context
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** 다크웹 모니터링: 이메일이 알려진 유출 목록(XposedOrNot)에 있는지 확인한다. 이메일은 이 기기와 조회 서비스에만 간다. */
object Breach {
    fun email(c: Context) = Api.prefs(c).getString("breachEmail", null)
    fun found(c: Context): List<String> = Api.prefs(c).getString("breachFound", "")!!.split("\n").filter { it.isNotEmpty() }
    fun checkedAt(c: Context) = Api.prefs(c).getLong("breachAt", 0L)
    fun due(c: Context) = email(c) != null && System.currentTimeMillis() - checkedAt(c) > 86_400_000L

    fun clear(c: Context) = Api.prefs(c).edit().remove("breachEmail").remove("breachFound").remove("breachAt").apply()

    /** 네트워크 호출. 유출된 서비스 이름을 돌려주고, 실패하면 예외를 던진다. */
    fun lookup(email: String): List<String> {
        val url = URL("https://api.xposedornot.com/v1/check-email/" + URLEncoder.encode(email, "UTF-8").replace("+", "%20"))
        val h = url.openConnection() as HttpURLConnection
        h.connectTimeout = 15000
        h.readTimeout = 15000
        try {
            if (h.responseCode == 404) return emptyList() // 유출 기록 없음
            check(h.responseCode == 200) { "HTTP ${h.responseCode}" }
            val list = JSONObject(h.inputStream.bufferedReader().readText()).getJSONArray("breaches").getJSONArray(0)
            return (0 until list.length()).map { list.getString(it) }
        } finally {
            h.disconnect()
        }
    }

    /** 결과를 저장하고, 지난번에 없던 새 유출만 돌려준다. */
    fun save(c: Context, email: String, list: List<String>): List<String> {
        val new = if (email == this.email(c)) list - found(c).toSet() else list
        Api.prefs(c).edit().putString("breachEmail", email).putString("breachFound", list.joinToString("\n"))
            .putLong("breachAt", System.currentTimeMillis()).apply()
        return new
    }
}
