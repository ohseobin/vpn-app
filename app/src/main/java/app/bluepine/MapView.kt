package app.bluepine

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.os.SystemClock
import android.view.View
import kotlin.math.abs
import kotlin.math.min
import kotlin.math.sin

/** 캐릭터(구름이)가 한국에서 고른 서버까지 선을 이어 준다. */
class MapView(context: Context) : View(context) {
    var city = "Tokyo"
    var location = "tokyo"
    var connected = false

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }

    // 육지 점 (경도, 위도). Natural Earth 해안선으로 미리 계산해 둔 값.
    private val dots: List<Pair<Float, Float>> by lazy {
        context.assets.open("dots.txt").bufferedReader().readText().split(";").map {
            val (lon, lat) = it.split(","); lon.toFloat() to lat.toFloat()
        }
    }

    private fun target() = when (location) {
        "sg" -> 103.8f to 1.35f
        "us" -> 237.4f to 45.5f
        "ie" -> 353.7f to 53.3f
        "hk" -> 114.2f to 22.3f
        else -> 139.7f to 35.7f
    }

    // 출발지와 목적지가 화면에 함께 들어오게 맞춘다.
    private var scale = 1f
    private var midLon = 133f
    private var midLat = 36f
    private fun fit(lon: Float, lat: Float) {
        midLon = (127f + lon) / 2
        midLat = (37.5f + lat) / 2
        val spanLon = maxOf(abs(lon - 127f) * 1.5f, 40f)
        val spanLat = maxOf(abs(lat - 37.5f) * 1.9f, 26f)
        scale = min(width / spanLon, height / spanLat)
    }
    private fun x(lon: Float) = width / 2f + (lon - midLon) * scale
    private fun y(lat: Float) = height / 2f - (lat - midLat) * scale

    override fun onDraw(c: Canvas) {
        val d = resources.displayMetrics.density
        val t = SystemClock.uptimeMillis() / 1000f
        paint.color = Color.parseColor("#EAF7FF")
        c.drawRoundRect(RectF(0f, 0f, width.toFloat(), height.toFloat()), 28 * d, 28 * d, paint)
        val (lon, lat) = target()
        fit(lon, lat)
        c.save()
        c.clipRect(0, 0, width, height)
        line.pathEffect = null
        line.color = Color.parseColor("#9ED9B4")
        line.strokeWidth = 1.4f * scale * 0.72f // 점 지름
        for ((lo, la) in dots) {
            val px = x(lo); val py = y(la)
            if (px > 4 * d && px < width - 4 * d && py > 4 * d && py < height - 4 * d) c.drawPoint(px, py, line)
        }

        val sx = x(127f); val sy = y(37.5f)
        val ex = x(lon); val ey = y(lat)
        val mx = (sx + ex) / 2; val my = min(sy, ey) - height * 0.28f
        line.strokeWidth = 3 * d
        line.color = Color.parseColor(if (connected) "#34D399" else "#FFB3C4")
        line.pathEffect = DashPathEffect(floatArrayOf(8 * d, 7 * d), if (connected) -t * 30 * d % (15 * d) else 0f)
        c.drawPath(Path().apply { moveTo(sx, sy); quadTo(mx, my, ex, ey) }, line)

        paint.color = Color.parseColor("#FF7E9D"); c.drawCircle(sx, sy, 5 * d, paint)
        paint.color = Color.parseColor(if (connected) "#34D399" else "#8B9BB4"); c.drawCircle(ex, ey, 6 * d, paint)
        paint.textSize = 12 * d; paint.textAlign = Paint.Align.CENTER; paint.color = Color.parseColor("#16213A")
        c.drawText(city, ex, ey + 22 * d, paint)

        // 연결되면 선을 따라 날아가고, 아니면 출발지 옆에서 잔다.
        if (connected) {
            val u = (t / 2.5f) % 1f
            val v = 1 - u
            buddy(c, v * v * sx + 2 * v * u * mx + u * u * ex, v * v * sy + 2 * v * u * my + u * u * ey - 6 * d, d, true)
        } else {
            val bob = sin(t * 2) * 2 * d
            buddy(c, sx - 26 * d, sy + 24 * d + bob, d, false)
            paint.color = Color.parseColor("#8B9BB4"); paint.textSize = 13 * d
            c.drawText("z z", sx - 6 * d, sy + 8 * d - bob, paint)
        }
        c.restore()
        postInvalidateDelayed(if (connected) 33 else 100)
    }

    private fun buddy(c: Canvas, cx: Float, cy: Float, d: Float, awake: Boolean) {
        for ((grow, color) in listOf(2f to "#8CC4EC", 0f to "#FFFFFF")) {
            paint.color = Color.parseColor(color)
            c.drawCircle(cx - 9 * d, cy + 2 * d, (11 + grow) * d, paint)
            c.drawCircle(cx + 1 * d, cy - 5 * d, (13 + grow) * d, paint)
            c.drawCircle(cx + 11 * d, cy + 3 * d, (10 + grow) * d, paint)
            c.drawRoundRect(RectF(cx - (12 + grow) * d, cy - grow * d, cx + (13 + grow) * d, cy + (13 + grow) * d), 7 * d, 7 * d, paint)
        }
        paint.color = Color.parseColor("#F9A8D4")
        c.drawCircle(cx - 10 * d, cy + 3 * d, 3 * d, paint); c.drawCircle(cx + 10 * d, cy + 3 * d, 3 * d, paint)
        paint.color = Color.parseColor("#0B1220")
        if (awake) {
            c.drawCircle(cx - 6 * d, cy - 3 * d, 2.5f * d, paint); c.drawCircle(cx + 6 * d, cy - 3 * d, 2.5f * d, paint)
        } else {
            c.drawRect(cx - 9 * d, cy - 3 * d, cx - 3 * d, cy - 1.5f * d, paint)
            c.drawRect(cx + 3 * d, cy - 3 * d, cx + 9 * d, cy - 1.5f * d, paint)
        }
        line.pathEffect = null; line.strokeWidth = 1.5f * d; line.color = Color.parseColor("#0B1220")
        c.drawArc(RectF(cx - 4 * d, cy - d, cx + 4 * d, cy + 6 * d), 20f, 140f, false, line)
    }
}
