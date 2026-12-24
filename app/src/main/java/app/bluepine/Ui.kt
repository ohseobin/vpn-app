package app.bluepine

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.view.View

/** 가운데 큰 전원 버튼. 연결되면 초록 빛이 퍼진다. */
class PowerButton(context: Context) : View(context) {
    var on = false
        set(v) { field = v; contentDescription = if (v) "Disconnect" else "Connect"; invalidate() }

    private val p = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(c: Canvas) {
        val cx = width / 2f
        val cy = height / 2f
        val r = minOf(cx, cy)
        val main = Color.parseColor(if (on) "#2DD4A0" else "#4C8DFF")
        p.style = Paint.Style.FILL
        p.shader = RadialGradient(cx, cy, r, intArrayOf(main and 0x00FFFFFF or 0x66000000, main and 0x00FFFFFF), floatArrayOf(0.62f, 1f), Shader.TileMode.CLAMP)
        c.drawCircle(cx, cy, r, p)
        p.shader = null
        p.color = main
        c.drawCircle(cx, cy, r * 0.68f, p)
        p.style = Paint.Style.STROKE
        p.strokeWidth = r * 0.07f
        p.strokeCap = Paint.Cap.ROUND
        p.color = Color.WHITE
        val a = r * 0.25f
        c.drawArc(RectF(cx - a, cy - a, cx + a, cy + a), -55f, 290f, false, p)
        c.drawLine(cx, cy - a * 1.35f, cx, cy - a * 0.25f, p)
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
