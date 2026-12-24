package app.bluepine

import android.app.Activity
import android.app.AlertDialog
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.os.Build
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
        Toast.makeText(app, if (korean) "받는 중…" else "Downloading…", Toast.LENGTH_LONG).show()
        thread {
            runCatching {
                val installer = app.packageManager.packageInstaller
                val id = installer.createSession(PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL))
                installer.openSession(id).use { session ->
                    val hash = MessageDigest.getInstance("SHA-256")
                    val c = URL(BuildConfig.API + "/download/bluepine.apk").openConnection() as HttpURLConnection
                    c.connectTimeout = 10000; c.readTimeout = 30000
                    session.openWrite("app", 0, -1).use { out ->
                        c.inputStream.use { input ->
                            val buf = ByteArray(65536)
                            while (true) {
                                val n = input.read(buf); if (n < 0) break
                                out.write(buf, 0, n); hash.update(buf, 0, n)
                            }
                        }
                        session.fsync(out)
                    }
                    check(hash.digest().joinToString("") { "%02x".format(it) } == sha256)
                    val receiver = object : BroadcastReceiver() {
                        override fun onReceive(ctx: Context, i: Intent) {
                            if (i.getIntExtra(PackageInstaller.EXTRA_STATUS, -1) == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                                @Suppress("DEPRECATION")
                                val ask = i.getParcelableExtra<Intent>(Intent.EXTRA_INTENT) ?: return
                                ctx.startActivity(ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                            }
                        }
                    }
                    if (Build.VERSION.SDK_INT >= 33) app.registerReceiver(receiver, IntentFilter(DONE), Context.RECEIVER_NOT_EXPORTED)
                    else app.registerReceiver(receiver, IntentFilter(DONE))
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    session.commit(PendingIntent.getBroadcast(app, id, Intent(DONE).setPackage(app.packageName), flags).intentSender)
                }
            }.onFailure {
                a.runOnUiThread { Toast.makeText(app, if (korean) "업데이트를 받지 못했어요" else "Update failed", Toast.LENGTH_LONG).show() }
            }
        }
    }
}
