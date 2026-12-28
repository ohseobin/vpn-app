package app.bluepine

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import kotlin.math.sin
import kotlin.math.abs
import android.os.SystemClock

/** 가운데 구름 캐릭터가 연결 버튼. 꺼져 있으면 자고, 연결되면 웃으며 통통 뛴다. */
class MascotButton(context: Context) : View(context) {
    var on = false
        set(v) { field = v; contentDescription = if (v) "Disconnect" else "Connect"; invalidate() }

    private val p = Paint(Paint.ANTI_ALIAS_FLAG)

    private fun fill(color: String) { p.style = Paint.Style.FILL; p.color = Color.parseColor(color) }
    private fun stroke(color: String, width: Float) {
        p.style = Paint.Style.STROKE; p.strokeCap = Paint.Cap.ROUND; p.strokeWidth = width; p.color = Color.parseColor(color)
    }

    override fun onDraw(c: Canvas) {
        val s = minOf(width, height) / 200f
        val t = SystemClock.uptimeMillis() / 1000f
        c.save()
        c.translate(width / 2f - 100 * s, height / 2f - 100 * s)
        c.scale(s, s)
        fill(if (on) "#DDF6EC" else "#FFE8EE"); c.drawCircle(100f, 100f, 96f, p)
        fill(if (on) "#C4EFDF" else "#FFD9E3"); c.drawCircle(100f, 100f, 76f, p)
        c.translate(0f, if (on) -abs(sin(t * 4)) * 8f else sin(t * 2) * 2f)
        // 구름: 그림자를 먼저, 그 위에 흰 몸
        for ((dy, color) in listOf(5f to "#B9DCF5", 0f to "#FFFFFF")) {
            fill(color)
            c.drawCircle(70f, 112f + dy, 38f, p); c.drawCircle(104f, 88f + dy, 46f, p); c.drawCircle(136f, 116f + dy, 34f, p)
            c.drawRoundRect(RectF(62f, 110f + dy, 142f, 150f + dy), 20f, 20f, p)
        }
        fill("#FFA9BC"); c.drawOval(RectF(59f, 116f, 77f, 128f), p); c.drawOval(RectF(123f, 116f, 141f, 128f), p)
        if (on) {
            fill("#3A2418"); c.drawCircle(83f, 108f, 7f, p); c.drawCircle(117f, 108f, 7f, p)
            fill("#FFFFFF"); c.drawCircle(85.5f, 105.5f, 2.6f, p); c.drawCircle(119.5f, 105.5f, 2.6f, p)
            fill("#C4566A"); c.drawArc(RectF(89f, 108f, 111f, 134f), 0f, 180f, true, p)
        } else {
            stroke("#3A2418", 3.5f)
            c.drawArc(RectF(75f, 99f, 91f, 113f), 20f, 140f, false, p); c.drawArc(RectF(109f, 99f, 125f, 113f), 20f, 140f, false, p)
            c.drawArc(RectF(93f, 116f, 107f, 126f), 20f, 140f, false, p)
        }
        fill(if (on) "#FF7E9D" else "#B79B90")
        p.textAlign = Paint.Align.CENTER; p.isFakeBoldText = true
        if (on) { p.textSize = 22f; c.drawText("♥", 40f, 60f, p); c.drawText("♥", 164f, 140f, p) }
        else { p.textSize = 18f; c.drawText("z", 148f, 58f, p); p.textSize = 24f; c.drawText("Z", 164f, 40f, p) }
        p.isFakeBoldText = false
        c.restore()
        postInvalidateDelayed(if (on) 33 else 100)
    }
}

/** 하단 메뉴 아이콘: 0 홈, 1 서버, 2 계정 */
class NavIcon(context: Context, private val kind: Int, private val color: Int) : View(context) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND }

    override fun onDraw(c: Canvas) {
        val s = minOf(width, height) / 24f
        p.color = color
        p.strokeWidth = 1.8f * s
        c.translate(width / 2f - 12 * s, height / 2f - 12 * s)
        c.scale(s, s)
        p.strokeWidth = 1.8f
        when (kind) {
            0 -> c.drawPath(Path().apply { moveTo(4f, 11f); lineTo(12f, 4f); lineTo(20f, 11f); lineTo(20f, 20f); lineTo(4f, 20f); close() }, p)
            1 -> { c.drawCircle(12f, 12f, 8.5f, p); c.drawOval(RectF(8f, 3.5f, 16f, 20.5f), p); c.drawLine(3.5f, 12f, 20.5f, 12f, p) }
            else -> { c.drawCircle(12f, 8f, 4f, p); c.drawArc(RectF(4.5f, 14f, 19.5f, 28f), 200f, 140f, false, p) }
        }
    }
}
