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
import kotlin.math.min
import kotlin.math.sin

/** 동아시아 지도 위에서 캐릭터(솔방울이)가 도쿄까지 선을 이어 준다. */
class MapView(context: Context) : View(context) {
    var city = "Tokyo"
    var connected = false

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }

    // 대략적인 해안선 (경도, 위도)
    private val land = listOf(
        floatArrayOf(105f,48f, 135f,48f, 131f,43f, 126f,40f, 122f,40f, 118f,39f, 122f,37f, 119f,35f, 122f,31f, 120f,27f, 114f,22f, 108f,21f, 105f,21f),
        floatArrayOf(126f,40f, 129f,42f, 130f,41f, 128f,38.5f, 129.5f,37f, 129f,35f, 126.5f,34.5f, 126.5f,37f, 125f,38f),
        floatArrayOf(130f,31f, 132f,34f, 135f,34.5f, 137f,35f, 140f,35f, 142f,39f, 141f,41.5f, 140f,40f, 136f,37f, 132f,35.5f, 130f,33.5f),
        floatArrayOf(140f,42f, 143f,42f, 145.5f,43f, 142f,45.5f),
        floatArrayOf(121f,25f, 122f,25f, 121f,22f, 120f,23f)
    )

    private fun x(lon: Float) = (lon - 108f) / 40f * width
    private fun y(lat: Float) = (47f - lat) / 26f * height

    override fun onDraw(c: Canvas) {
        val d = resources.displayMetrics.density
        val t = SystemClock.uptimeMillis() / 1000f
        paint.color = Color.parseColor("#111C30")
        c.drawRoundRect(RectF(0f, 0f, width.toFloat(), height.toFloat()), 20 * d, 20 * d, paint)
        c.save()
        c.clipRect(0, 0, width, height)
        paint.color = Color.parseColor("#26385A")
        for (p in land) {
            val path = Path()
            path.moveTo(x(p[0]), y(p[1]))
            for (i in 2 until p.size step 2) path.lineTo(x(p[i]), y(p[i + 1]))
            path.close()
            c.drawPath(path, paint)
        }

        val sx = x(127f); val sy = y(37.5f)
        val ex = x(139.7f); val ey = y(35.7f)
        val mx = (sx + ex) / 2; val my = min(sy, ey) - height * 0.28f
        line.strokeWidth = 3 * d
        line.color = Color.parseColor(if (connected) "#34D399" else "#41557A")
        line.pathEffect = DashPathEffect(floatArrayOf(8 * d, 7 * d), if (connected) -t * 30 * d % (15 * d) else 0f)
        c.drawPath(Path().apply { moveTo(sx, sy); quadTo(mx, my, ex, ey) }, line)

        paint.color = Color.parseColor("#3B82F6"); c.drawCircle(sx, sy, 5 * d, paint)
        paint.color = Color.parseColor(if (connected) "#34D399" else "#8B9BB4"); c.drawCircle(ex, ey, 6 * d, paint)
        paint.textSize = 12 * d; paint.textAlign = Paint.Align.CENTER; paint.color = Color.parseColor("#F1F5F9")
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
        paint.color = Color.parseColor("#34D399")
        c.drawOval(RectF(cx - 2 * d, cy - 27 * d, cx + 11 * d, cy - 19 * d), paint)
        c.drawRect(cx - d, cy - 22 * d, cx + d, cy - 16 * d, paint)
        paint.color = Color.parseColor("#60A5FA")
        c.drawOval(RectF(cx - 16 * d, cy - 18 * d, cx + 16 * d, cy + 16 * d), paint)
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
