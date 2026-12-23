package app.bluepine

import android.content.Context
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

class ApiError(val code: Int, message: String) : Exception(message)

object Api {
    fun prefs(c: Context) = c.getSharedPreferences("app", Context.MODE_PRIVATE)

    fun deviceId(c: Context): String = prefs(c).getString("device", null)
        ?: UUID.randomUUID().toString().also { prefs(c).edit().putString("device", it).apply() }

    fun call(path: String, body: JSONObject? = null, token: String? = null): JSONObject {
        val h = URL(BuildConfig.API + path).openConnection() as HttpURLConnection
        try {
            h.connectTimeout = 10000
            h.readTimeout = 20000
            if (token != null) h.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                h.doOutput = true
                h.setRequestProperty("Content-Type", "application/json")
                h.outputStream.use { it.write(body.toString().toByteArray()) }
            }
            val code = h.responseCode
            val text = (if (code < 400) h.inputStream else h.errorStream)?.bufferedReader()?.use { it.readText() } ?: ""
            if (code >= 400) {
                val msg = runCatching { JSONObject(text).getString("detail") }.getOrDefault("Server error $code")
                throw ApiError(code, msg)
            }
            return JSONObject(text)
        } finally {
            h.disconnect()
        }
    }
}
