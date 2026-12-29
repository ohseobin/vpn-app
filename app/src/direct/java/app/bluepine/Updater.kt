package app.bluepine

import android.app.Activity
import android.app.AlertDialog
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.widget.Toast
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlin.concurrent.thread

// 새 버전이 있으면 묻고, 받아서 안드로이드 설치 화면을 띄운다. 설치 확인은 사용자가 누른다.
object Updater {
    private const val DONE = "app.bluepine.INSTALL"
    private var last = 0L
    private var receiver: BroadcastReceiver? = null

    private fun unregister(app: Context) {
        receiver?.let { runCatching { app.unregisterReceiver(it) } }
        receiver = null
    }

    fun check(a: Activity, korean: Boolean) {
        // VPN이 켜져 있으면 앱 프로세스가 계속 살아 있으므로, 화면에 돌아올 때마다(1분 간격) 다시 확인한다.
        val now = System.currentTimeMillis()
        if (now - last < 60_000) return
        last = now
        thread {
            runCatching {
                val c = URL(BuildConfig.API + "/api/version").openConnection() as HttpURLConnection
                c.connectTimeout = 10000; c.readTimeout = 10000
                val apk = JSONObject(c.inputStream.bufferedReader().readText()).getJSONObject("apk")
                if (apk.getInt("version") <= BuildConfig.VERSION_CODE) return@thread
                a.runOnUiThread {
                    if (a.isFinishing) return@runOnUiThread
                    AlertDialog.Builder(a)
                        .setMessage(if (korean) "새 버전이 나왔어요. 업데이트할까요?" else "A new version is available. Update now?")
                        .setPositiveButton(if (korean) "업데이트" else "Update") { _, _ -> install(a, apk.getString("sha256"), korean) }
                        .setNegativeButton(if (korean) "나중에" else "Later", null).show()
                }
            }
        }
    }

    private fun install(a: Activity, sha256: String, korean: Boolean) {
        val app = a.applicationContext
        // 설치 허용이 꺼져 있으면 설정 화면부터 연다.
        if (Build.VERSION.SDK_INT >= 26 && !app.packageManager.canRequestPackageInstalls()) {
            Toast.makeText(app, if (korean) "\"이 출처 허용\"을 켠 뒤 앱으로 돌아와 주세요" else "Turn on \"Allow from this source\", then come back", Toast.LENGTH_LONG).show()
            a.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + app.packageName)))
            last = 0L
            return
        }
        val progress = AlertDialog.Builder(a).setMessage(if (korean) "받는 중… 0%" else "Downloading… 0%").setCancelable(false).show()
        fun show(text: String) = a.runOnUiThread { if (progress.isShowing) progress.setMessage(text) }
        fun close() = a.runOnUiThread { if (progress.isShowing && !a.isDestroyed) progress.dismiss() }
        fun failed(why: String) {
            close()
            a.runOnUiThread {
                if (!a.isFinishing) AlertDialog.Builder(a)
                    .setMessage((if (korean) "업데이트를 설치하지 못했어요.\n" else "Could not install the update.\n") + why)
                    .setPositiveButton(if (korean) "브라우저로 받기" else "Open in browser") { _, _ ->
                        a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://get.delistapp.com/download/bluepine.apk")))
                    }
                    .setNegativeButton(if (korean) "닫기" else "Close", null).show()
            }
        }
        thread {
            runCatching {
                val installer = app.packageManager.packageInstaller
                val id = installer.createSession(PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL))
                installer.openSession(id).use { session ->
                    val hash = MessageDigest.getInstance("SHA-256")
                    val c = URL(BuildConfig.API + "/download/bluepine.apk").openConnection() as HttpURLConnection
                    c.connectTimeout = 10000; c.readTimeout = 30000
                    session.openWrite("app", 0, -1).use { out ->
                        val total = c.contentLength
                        var done = 0L
                        var shown = -1
                        c.inputStream.use { input ->
                            val buf = ByteArray(65536)
                            while (true) {
                                val n = input.read(buf); if (n < 0) break
                                out.write(buf, 0, n); hash.update(buf, 0, n)
                                done += n
                                val pct = if (total > 0) (done * 100 / total).toInt() else 0
                                if (pct != shown) { shown = pct; show((if (korean) "받는 중… " else "Downloading… ") + "$pct%") }
                            }
                        }
                        session.fsync(out)
                    }
                    check(hash.digest().joinToString("") { "%02x".format(it) } == sha256)
                    unregister(app)
                    val r = object : BroadcastReceiver() {
                        override fun onReceive(ctx: Context, i: Intent) {
                            val status = i.getIntExtra(PackageInstaller.EXTRA_STATUS, -1)
                            if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                                close()
                                @Suppress("DEPRECATION")
                                val ask = i.getParcelableExtra<Intent>(Intent.EXTRA_INTENT) ?: return failed("no install screen")
                                runCatching { a.startActivity(ask) }.onFailure { failed(it.message ?: "") }
                            } else {
                                unregister(app)
                                if (status != PackageInstaller.STATUS_SUCCESS) failed("[$status] " + (i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: ""))
                            }
                        }
                    }
                    if (Build.VERSION.SDK_INT >= 33) app.registerReceiver(r, IntentFilter(DONE), Context.RECEIVER_NOT_EXPORTED)
                    else app.registerReceiver(r, IntentFilter(DONE))
                    receiver = r
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    show(if (korean) "설치 화면을 여는 중…" else "Opening installer…")
                    session.commit(PendingIntent.getBroadcast(app, id, Intent(DONE).setPackage(app.packageName), flags).intentSender)
                }
            }.onFailure { failed(it.message ?: it.javaClass.simpleName) }
        }
    }
}
