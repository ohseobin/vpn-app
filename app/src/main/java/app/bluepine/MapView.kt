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

/** 캐릭터(솔방울이)가 한국에서 고른 서버까지 선을 이어 준다. */
class MapView(context: Context) : View(context) {
    var city = "Tokyo"
    var location = "tokyo"
    var connected = false

    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }

    // 대략적인 해안선 (경도, 위도). 태평양을 건너 그리려고 서경은 360을 더한다.
    private val land = listOf(
        // 아시아
        floatArrayOf(60f,70f, 100f,76f, 140f,72f, 180f,68f, 178f,63f, 163f,60f, 157f,51f, 155f,59f, 140f,54f, 135f,44f, 131f,43f, 126f,40f, 122f,40f, 118f,39f, 122f,37f, 119f,35f, 122f,31f, 120f,27f, 114f,22f, 108f,21f, 106f,19f, 109f,12f, 105f,9f, 100f,13f, 100f,7f, 104f,1.3f, 100f,3f, 98f,8f, 97f,17f, 91f,22f, 86f,20f, 80f,13f, 77f,8f, 73f,18f, 67f,25f, 60f,25f),
        floatArrayOf(126f,40f, 129f,42f, 130f,41f, 128f,38.5f, 129.5f,37f, 129f,35f, 126.5f,34.5f, 126.5f,37f, 125f,38f),
        floatArrayOf(130f,31f, 132f,34f, 135f,34.5f, 137f,35f, 140f,35f, 142f,39f, 141f,41.5f, 140f,40f, 136f,37f, 132f,35.5f, 130f,33.5f),
        floatArrayOf(140f,42f, 143f,42f, 145.5f,43f, 142f,45.5f),
        floatArrayOf(121f,25f, 122f,25f, 121f,22f, 120f,23f),
        floatArrayOf(120f,18f, 122f,18f, 126f,7f, 122f,7f, 120f,14f),
        floatArrayOf(95f,5.5f, 99f,3.5f, 106f,-3f, 106f,-6f, 101f,-3f),
        floatArrayOf(109f,1f, 115f,6f, 119f,5f, 116f,-4f, 110f,-3f),
        floatArrayOf(105f,-6f, 114f,-7f, 114f,-8.5f, 106f,-7.5f),
        floatArrayOf(131f,-1f, 141f,-3f, 150f,-10f, 138f,-8f),
        // 호주
        floatArrayOf(114f,-22f, 131f,-12f, 136f,-12f, 142f,-11f, 153f,-27f, 150f,-37f, 138f,-35f, 115f,-34f),
        // 북아메리카
        floatArrayOf(192f,66f, 204f,71f, 232f,70f, 265f,69f, 280f,62f, 300f,60f, 307f,47f, 290f,44f, 284f,35f, 280f,25f, 275f,30f, 263f,29f, 262f,19f, 273f,15f, 280f,9f, 275f,9f, 255f,20f, 250f,31f, 243f,34f, 236f,40f, 235f,48f, 226f,58f, 210f,61f, 195f,56f)
    )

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
        paint.color = Color.parseColor("#EAF1FF")
        c.drawRoundRect(RectF(0f, 0f, width.toFloat(), height.toFloat()), 20 * d, 20 * d, paint)
        val (lon, lat) = target()
        fit(lon, lat)
        c.save()
        c.clipRect(0, 0, width, height)
        paint.color = Color.parseColor("#C9D8F5")
        for (p in land) {
            val path = Path()
            path.moveTo(x(p[0]), y(p[1]))
            for (i in 2 until p.size step 2) path.lineTo(x(p[i]), y(p[i + 1]))
            path.close()
            c.drawPath(path, paint)
        }

        val sx = x(127f); val sy = y(37.5f)
        val ex = x(lon); val ey = y(lat)
        val mx = (sx + ex) / 2; val my = min(sy, ey) - height * 0.28f
        line.strokeWidth = 3 * d
        line.color = Color.parseColor(if (connected) "#34D399" else "#8FA3C8")
        line.pathEffect = DashPathEffect(floatArrayOf(8 * d, 7 * d), if (connected) -t * 30 * d % (15 * d) else 0f)
        c.drawPath(Path().apply { moveTo(sx, sy); quadTo(mx, my, ex, ey) }, line)

        paint.color = Color.parseColor("#2F6BFF"); c.drawCircle(sx, sy, 5 * d, paint)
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
        paint.color = Color.parseColor("#34D399")
        c.drawOval(RectF(cx - 2 * d, cy - 27 * d, cx + 11 * d, cy - 19 * d), paint)
        c.drawRect(cx - d, cy - 22 * d, cx + d, cy - 16 * d, paint)
        paint.color = Color.parseColor("#8B5E3C")
        c.drawOval(RectF(cx - 15 * d, cy - 19 * d, cx + 15 * d, cy + 18 * d), paint)
        paint.color = Color.parseColor("#F6E3C5")
        c.drawOval(RectF(cx - 12 * d, cy - 9 * d, cx + 12 * d, cy + 10 * d), paint)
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
