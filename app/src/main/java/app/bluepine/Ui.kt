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

/** 가운데 솔방울 캐릭터가 연결 버튼. 꺼져 있으면 자고, 연결되면 웃으며 통통 뛴다. */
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
        fill("#3FCB98") // 새싹
        c.drawPath(Path().apply { moveTo(100f, 44f); quadTo(106f, 18f, 134f, 22f); quadTo(128f, 46f, 100f, 44f) }, p)
        fill("#A8744F"); c.drawOval(RectF(48f, 40f, 152f, 176f), p) // 몸
        stroke("#8C5C3B", 4f)
        for (x in listOf(62f, 87f, 112f)) c.drawArc(RectF(x, 50f, x + 26f, 72f), 20f, 140f, false, p)
        for (x in listOf(70f, 100f)) c.drawArc(RectF(x, 142f, x + 30f, 162f), 20f, 140f, false, p)
        fill("#FFEBD2"); c.drawOval(RectF(58f, 74f, 142f, 144f), p) // 얼굴
        fill("#FFA9BC"); c.drawOval(RectF(63f, 108f, 81f, 119f), p); c.drawOval(RectF(119f, 108f, 137f, 119f), p)
        if (on) {
            fill("#3A2418"); c.drawCircle(83f, 101f, 7f, p); c.drawCircle(117f, 101f, 7f, p)
            fill("#FFFFFF"); c.drawCircle(85.5f, 98.5f, 2.6f, p); c.drawCircle(119.5f, 98.5f, 2.6f, p)
            fill("#C4566A"); c.drawArc(RectF(89f, 103f, 111f, 128f), 0f, 180f, true, p)
        } else {
            stroke("#3A2418", 3.5f)
            c.drawArc(RectF(75f, 92f, 91f, 106f), 20f, 140f, false, p); c.drawArc(RectF(109f, 92f, 125f, 106f), 20f, 140f, false, p)
            c.drawArc(RectF(93f, 110f, 107f, 120f), 20f, 140f, false, p)
        }
        stroke("#8C5C3B", 8f) // 손
        if (on) { c.drawLine(52f, 112f, 36f, 92f, p); c.drawLine(148f, 112f, 164f, 92f, p) }
        else { c.drawLine(54f, 122f, 44f, 134f, p); c.drawLine(146f, 122f, 156f, 134f, p) }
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
