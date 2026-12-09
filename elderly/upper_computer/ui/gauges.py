"""CareBloom V3.0 tactile warm-glass cards, sunrise comfort gauge, truthful sparkline & 3-jade-drop bar.

Inspired by glass.samasante.com (specular liquid-glass rim lighting), supahero / scrolltide
(gentle state transitions & pointer sheen), and cta.gallery (tactile elevation).
Strictly data-honest: renders neutral awaiting states with zero fake curves when offline/empty,
and stops all animations immediately under reduce_motion or exceptions.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QWidget


class WarmGlassCard(QFrame):
    """Warm porcelain liquid-glass card with subtle pointer-tracking rim sheen (glass.samasante.com)."""

    clicked = Signal()

    def __init__(self, parent=None, *, clickable: bool = False, radius: int = 20):
        super().__init__(parent)
        self._clickable = clickable
        self._radius = radius
        self._hovered = False
        self._active = False
        self._tone = "normal"  # normal | cold | hot | fault | offline
        self._mouse_pos = QPointF(-999, -999)
        self._reduce_motion = False
        self._accent = QColor("#2E6B52")
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self.update()

    def set_active(self, active: bool) -> None:
        if self._active != bool(active):
            self._active = bool(active)
            self.update()

    def set_tone(self, tone: str) -> None:
        if self._tone != tone:
            self._tone = tone
            accent_map = {
                "normal": "#2E6B52",
                "cold": "#3472A5",
                "hot": "#D98A3C",
                "fault": "#C4533B",
                "offline": "#7B877F",
            }
            self._accent = QColor(accent_map.get(tone, "#2E6B52"))
            self.update()

    def set_accent(self, hex_color: str) -> None:
        self._accent = QColor(hex_color)
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._mouse_pos = QPointF(-999, -999)
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if not self._reduce_motion:
            self._mouse_pos = event.position()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = float(self._radius)
        rect = QRectF(1.2, 1.2, self.width() - 2.4, self.height() - 2.4)

        # Whisper warm ambient elevation shadow
        shadow_rect = rect.adjusted(1.0, 2.5, -1.0, 1.0)
        p.setPen(Qt.PenStyle.NoPen)
        shadow_alpha = 24 if self._active else (18 if self._hovered else 11)
        p.setBrush(QColor(84, 64, 38, shadow_alpha))
        p.drawRoundedRect(shadow_rect, r, r)

        # Warm rice-paper porcelain fill tinted gently by active/tone state
        bg_grad = QLinearGradient(0, 0, self.width(), self.height())
        if self._active:
            bg_grad.setColorAt(0.0, QColor(246, 252, 244, 252))
            bg_grad.setColorAt(1.0, QColor(238, 247, 236, 250))
        elif self._tone == "cold":
            bg_grad.setColorAt(0.0, QColor(248, 251, 255, 250))
            bg_grad.setColorAt(1.0, QColor(238, 245, 252, 246))
        elif self._tone == "hot":
            bg_grad.setColorAt(0.0, QColor(255, 252, 244, 252))
            bg_grad.setColorAt(1.0, QColor(253, 244, 226, 246))
        elif self._tone == "fault":
            bg_grad.setColorAt(0.0, QColor(255, 249, 247, 252))
            bg_grad.setColorAt(1.0, QColor(252, 238, 233, 246))
        elif self._hovered and self._clickable:
            bg_grad.setColorAt(0.0, QColor(255, 254, 250, 254))
            bg_grad.setColorAt(1.0, QColor(250, 246, 236, 250))
        else:
            bg_grad.setColorAt(0.0, QColor(255, 253, 249, 250))
            bg_grad.setColorAt(1.0, QColor(252, 248, 240, 245))
        p.setBrush(bg_grad)

        if self._active:
            border_pen = QPen(QColor("#2E6B52"), 2.0)
        elif self._tone == "fault":
            border_pen = QPen(QColor("#C4533B"), 1.9)
        elif self._tone == "cold":
            border_pen = QPen(QColor("#A9C6E2"), 1.3)
        elif self._tone == "hot":
            border_pen = QPen(QColor("#E3C088"), 1.3)
        elif self._hovered and self._clickable:
            border_pen = QPen(QColor("#8EB99A"), 1.4)
        else:
            border_pen = QPen(QColor("#E6DDD0"), 1.15)
        p.setPen(border_pen)
        p.drawRoundedRect(rect, r, r)

        # Liquid-glass top specular bevel highlight
        lip = QPainterPath()
        lip.moveTo(r, 2.0)
        lip.lineTo(self.width() - r, 2.0)
        p.setPen(QPen(QColor(255, 255, 255, 215), 1.5))
        p.drawPath(lip)

        # Subtle pointer-aware refractive sheen on hover (glass.samasante.com)
        if self._hovered and not self._reduce_motion and self._mouse_pos.x() >= 0:
            spot = QRadialGradient(self._mouse_pos, max(120.0, min(220.0, self.width() * 0.45)))
            c0 = QColor(self._accent)
            c0.setAlpha(140 if self._clickable else 75)
            c1 = QColor(self._accent)
            c1.setAlpha(0)
            spot.setColorAt(0.0, c0)
            spot.setColorAt(1.0, c1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(spot, 1.8))
            p.drawRoundedRect(rect, r, r)

            mist = QRadialGradient(self._mouse_pos, 150.0)
            m0 = QColor(self._accent)
            m0.setAlpha(15 if self._clickable else 9)
            mist.setColorAt(0.0, m0)
            mist.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mist)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), max(4.0, r - 1), max(4.0, r - 1))
        p.end()


class WellnessStatusPill(QWidget):
    """Luminous top-bar online/status capsule with calm breathing pulse strictly bound to live stream."""

    clicked = Signal()

    PALETTE = {
        "normal": ("#2E6B52", "#9AF0BE", "#FFFDF9"),
        "cold": ("#2B6291", "#A8DCFF", "#FFFDF9"),
        "hot": ("#C77624", "#FFE0A3", "#FFFDF9"),
        "fault": ("#B4442E", "#FFC2B5", "#FFFDF9"),
        "demo": ("#35755A", "#A8F0C8", "#FFFDF9"),
        "offline": ("#EFECE5", "#8B968E", "#3B4B40"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tone = "offline"
        self._text = "未连接"
        self._live = False
        self._reduce_motion = False
        self._phase = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(40)
        self.setMinimumWidth(116)
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._step)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self._sync_timer()
        self.update()

    def set_status(self, tone: str, text: str, live: bool = False) -> None:
        self._tone = tone if tone in self.PALETTE else "offline"
        self._text = text
        self._live = bool(live)
        self._sync_timer()
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def _sync_timer(self) -> None:
        should_run = self._live and not self._reduce_motion and self.isVisible() and not self.window().isMinimized()
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
            self._phase = 0.0

    def _step(self) -> None:
        self._phase = (self._phase + 0.13) % (2 * math.pi)
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def sizeHint(self) -> QSize:
        font = QFont("Microsoft YaHei UI", 10)
        font.setWeight(QFont.Weight.DemiBold)
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font)
        return QSize(max(118, fm.horizontalAdvance(self._text) + 46), 40)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg, dot, fg = self.PALETTE.get(self._tone, self.PALETTE["offline"])
        rect = QRectF(0.8, 0.8, self.width() - 1.6, self.height() - 1.6)
        r = rect.height() / 2.0
        p.setPen(QPen(QColor(bg).darker(115) if self._live else QColor("#D6CFC2"), 1.1))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(rect, r, r)

        cx, cy = 19.0, self.height() / 2.0
        if self._live and not self._reduce_motion:
            pulse = (math.sin(self._phase) + 1.0) * 0.5
            ring = QColor(dot)
            ring.setAlpha(int(125 * (1.0 - pulse * 0.68)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            rad = 4.5 + pulse * 4.5
            p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2, rad * 2))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(dot))
        p.drawEllipse(QRectF(cx - 4.2, cy - 4.2, 8.4, 8.4))

        p.setPen(QColor(fg))
        font = QFont("Microsoft YaHei UI", 10)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(
            QRectF(31, 0, self.width() - 39, self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._text,
        )
        p.end()


class WarmTempArcGauge(QWidget):
    """Sunrise-to-jade semi-circular temperature comfort arc matching A2 mockup.

    Strictly truthful: when offline/invalid (`temp_c is None`), shows quiet neutral track & `—`.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 178)
        self._temp: float | None = None
        self._display_temp: float | None = None
        self._low_limit: float = 15.0
        self._high_limit: float = 32.0
        self._tone: str = "offline"
        self._pill_text: str = "等待数据"
        self._reduce_motion: bool = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(280)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
            self._display_temp = self._temp
            self.update()

    def set_reading(
        self,
        temp_c: float | None,
        *,
        low_limit: float = 15.0,
        high_limit: float = 32.0,
        tone: str = "normal",
        pill_text: str = "温度舒爽",
    ) -> None:
        self._low_limit = float(low_limit)
        self._high_limit = float(high_limit)
        self._tone = tone
        self._pill_text = pill_text
        if temp_c is None:
            self._anim.stop()
            self._temp = None
            self._display_temp = None
            self.update()
            return
        target = float(temp_c)
        if self._display_temp is None or self._reduce_motion or not self.isVisible():
            self._anim.stop()
            self._temp = target
            self._display_temp = target
            self.update()
            return
        if abs(target - self._display_temp) < 0.05:
            self._temp = target
            self._display_temp = target
            self.update()
            return
        self._temp = target
        self._anim.stop()
        self._anim.setStartValue(self._display_temp)
        self._anim.setEndValue(target)
        self._anim.start()

    def _on_anim(self, val) -> None:
        self._display_temp = float(val)
        self.update()

    def hideEvent(self, event) -> None:
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        radius = min(w * 0.34, h * 0.62, 98.0)
        cx = w * 0.5
        cy = min(h * 0.78, radius + 44.0)
        arc_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # Warm soft ambient halo behind arc
        if self._display_temp is not None:
            halo = QRadialGradient(cx, cy - radius * 0.25, radius * 1.05)
            if self._tone == "cold":
                halo.setColorAt(0.0, QColor(178, 214, 242, 95))
            elif self._tone == "hot":
                halo.setColorAt(0.0, QColor(249, 206, 134, 105))
            elif self._tone == "fault":
                halo.setColorAt(0.0, QColor(238, 178, 165, 95))
            else:
                halo.setColorAt(0.0, QColor(198, 232, 186, 100))
            halo.setColorAt(1.0, QColor(255, 253, 249, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy - radius * 0.2), radius * 1.0, radius * 0.9)

        # Semi-circle track (185° down to -5° => 190° span)
        start_deg = 185.0
        span_deg = 190.0
        track_pen = QPen(QColor("#EBE4D5"), 11.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

        # Colored sunrise-jade gradient arc strictly when live reading exists
        if self._display_temp is not None:
            grad = QLinearGradient(arc_rect.left(), cy, arc_rect.right(), cy)
            grad.setColorAt(0.0, QColor("#E2AC49"))
            grad.setColorAt(0.28, QColor("#8BC067"))
            grad.setColorAt(0.55, QColor("#449C6E"))
            grad.setColorAt(0.80, QColor("#D5A645"))
            grad.setColorAt(1.0, QColor("#E28738"))
            if self._tone == "cold":
                grad = QLinearGradient(arc_rect.left(), cy, arc_rect.right(), cy)
                grad.setColorAt(0.0, QColor("#4A8CC4"))
                grad.setColorAt(0.6, QColor("#6BAED6"))
                grad.setColorAt(1.0, QColor("#A6CEE8"))
            p.setPen(QPen(grad, 11.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

            # Map temperature onto [low_limit - 7, high_limit + 7]
            lo_bound = self._low_limit - 7.0
            hi_bound = self._high_limit + 7.0
            frac = max(0.0, min(1.0, (self._display_temp - lo_bound) / max(1.0, hi_bound - lo_bound)))
            ang = math.radians(start_deg - frac * span_deg)
            tx = cx + radius * math.cos(ang)
            ty = cy - radius * math.sin(ang)

            # Luminous porcelain knob thumb (matches A2)
            p.setPen(QPen(QColor("#FFFDF9"), 3.2))
            p.setBrush(QColor("#2E6B52") if self._tone == "normal" else QColor("#3472A5" if self._tone == "cold" else "#D98A3C"))
            p.drawEllipse(QPointF(tx, ty), 8.2, 8.2)

        # Zone labels around arc (舒爽区, 低温 15°, 高温 32°)
        lbl_font = QFont("Microsoft YaHei UI", 10)
        lbl_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(lbl_font)
        p.setPen(QColor("#3E584A"))
        p.drawText(QRectF(cx - 56, cy - radius - 30, 112, 22), Qt.AlignmentFlag.AlignCenter, "舒爽区")

        small_font = QFont("Microsoft YaHei UI", 9)
        small_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(small_font)
        p.setPen(QColor("#5C6C60"))
        p.drawText(
            QRectF(max(2, cx - radius - 58), cy - radius * 0.62, 54, 34),
            Qt.AlignmentFlag.AlignCenter,
            f"低温\n{int(round(self._low_limit))}°",
        )
        p.drawText(
            QRectF(min(w - 56, cx + radius + 4), cy - radius * 0.62, 54, 34),
            Qt.AlignmentFlag.AlignCenter,
            f"高温\n{int(round(self._high_limit))}°",
        )

        # Center large crisp temperature value
        val_font = QFont("Segoe UI", 28)
        val_font.setWeight(QFont.Weight.Bold)
        p.setFont(val_font)
        p.setPen(QColor("#1D3327") if self._display_temp is not None else QColor("#7D8A80"))
        val_text = f"{self._display_temp:.1f} ℃" if self._display_temp is not None else "—"
        p.drawText(QRectF(cx - radius * 0.85, cy - radius * 0.56, radius * 1.7, 46), Qt.AlignmentFlag.AlignCenter, val_text)

        # Bottom calm pill badge inside the semi-circle
        pill_bg, pill_fg, pill_bd = {
            "normal": ("#E6F2E2", "#22553B", "#BED7B6"),
            "cold": ("#E3EFF9", "#215380", "#B2CCE4"),
            "hot": ("#FDF0D9", "#8E4F0E", "#E5C28A"),
            "fault": ("#FCEAE5", "#A83A26", "#E0A699"),
        }.get(self._tone, ("#EFECE5", "#516156", "#D2CEC4"))
        p_font = QFont("Microsoft YaHei UI", 10)
        p_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(p_font)
        tw = p.fontMetrics().horizontalAdvance(self._pill_text)
        pw = max(92.0, tw + 26.0)
        prect = QRectF(cx - pw / 2.0, cy - 16.0, pw, 28.0)
        p.setPen(QPen(QColor(pill_bd), 1.0))
        p.setBrush(QColor(pill_bg))
        p.drawRoundedRect(prect, 14.0, 14.0)
        p.setPen(QColor(pill_fg))
        p.drawText(prect, Qt.AlignmentFlag.AlignCenter, self._pill_text)
        p.end()


class WarmSparklineWidget(QWidget):
    """Bottom-bar mini trend sparkline.

    STRICT TRUTHFULNESS: When no recorded finite temperature samples exist, draws only a quiet
    dotted horizontal baseline — NEVER fabricates decorative curves!
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(134, 30)
        self._values: list[float] = []

    def set_values(self, values: list[float]) -> None:
        cleaned = [float(v) for v in values if v is not None and math.isfinite(v)]
        self._values = cleaned[-36:]
        self.update()

    def clear(self) -> None:
        self._values = []
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if len(self._values) < 2:
            pen = QPen(QColor("#C8C1B2"), 1.6, Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.drawLine(QPointF(6, h * 0.55), QPointF(w - 6, h * 0.55))
            p.end()
            return

        lo = min(self._values)
        hi = max(self._values)
        span = max(0.6, hi - lo)
        pad_x, pad_y = 6.0, 5.0
        pts = []
        n = len(self._values)
        for i, v in enumerate(self._values):
            x = pad_x + (w - pad_x * 2) * (i / max(1, n - 1))
            y = h - pad_y - ((v - lo) / span) * (h - pad_y * 2)
            pts.append(QPointF(x, y))

        path = QPainterPath(pts[0])
        for i in range(1, len(pts)):
            mid = QPointF((pts[i - 1].x() + pts[i].x()) * 0.5, (pts[i - 1].y() + pts[i].y()) * 0.5)
            path.quadTo(pts[i - 1], mid)
        path.lineTo(pts[-1])

        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor("#3A8564"))
        grad.setColorAt(0.65, QColor("#6BA358"))
        grad.setColorAt(1.0, QColor("#E29A3F"))
        p.setPen(QPen(grad, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Glowing sunlit end-dot matching A1 bottom peek bar
        last = pts[-1]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(226, 154, 63, 75))
        p.drawEllipse(last, 5.5, 5.5)
        p.setBrush(QColor("#E29A3F"))
        p.drawEllipse(last, 2.8, 2.8)
        p.end()


class ThreeJadeDropsBar(QWidget):
    """Sculpted 3D jade-aqua waterdrop medallions matching A3's '本轮补水与吸收守护'."""

    def __init__(self, parent=None, *, compact: bool = False):
        super().__init__(parent)
        self._compact = compact
        self.setFixedHeight(80 if compact else 92)
        self._online = False
        self._attempts = 0
        self._retry_max = 3
        self._retry_lock = False

    def set_values(self, *, online: bool, attempts: int, retry_max: int, retry_lock: bool) -> None:
        self._online = bool(online)
        self._attempts = max(0, int(attempts))
        self._retry_max = max(1, min(6, int(retry_max)))
        self._retry_lock = bool(retry_lock)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        n = self._retry_max
        pad = max(46.0, w * 0.14)
        span = max(90.0, w - pad * 2)
        cy = h * 0.52
        rx = 22.0 if self._compact else 27.0
        ry = 28.0 if self._compact else 35.0
        centers = [pad + (span * i / max(1, n - 1)) if n > 1 else w / 2.0 for i in range(n)]

        # Silky curved wave connecting the waterdrops (matches A3)
        for i in range(n - 1):
            filled = self._online and (i + 1 < self._attempts)
            x0, x1 = centers[i] + rx * 0.85, centers[i + 1] - rx * 0.85
            if x1 > x0:
                wave = QPainterPath(QPointF(x0, cy + 4))
                mx = (x0 + x1) * 0.5
                wave.cubicTo(QPointF(x0 + (mx - x0) * 0.7, cy - 8), QPointF(mx + (x1 - mx) * 0.3, cy + 14), QPointF(x1, cy + 4))
                col = QColor("#C4533B") if (self._retry_lock and filled) else (QColor("#4DA484") if filled else QColor("#D5DEC9"))
                p.setPen(QPen(col, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(wave)

        font = QFont("Microsoft YaHei UI", 10 if self._compact else 11)
        font.setWeight(QFont.Weight.Bold)
        for i, cx in enumerate(centers):
            active = self._online and (i < self._attempts)

            # Soft concentric water ripple under each drop (matches A3)
            ripple_col = QColor(65, 162, 134, 48) if active else QColor(180, 195, 185, 40)
            if active and self._retry_lock:
                ripple_col = QColor(196, 83, 59, 55)
            p.setPen(QPen(ripple_col, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - rx * 1.15, cy + ry * 0.55, rx * 2.3, 12.0))

            # Plump sculpted teardrop shape
            drop = QPainterPath()
            top_y = cy - ry
            bot_y = cy + ry * 0.72
            drop.moveTo(cx, top_y)
            drop.cubicTo(cx + rx * 0.32, top_y + ry * 0.52, cx + rx, cy - ry * 0.05, cx + rx, cy + ry * 0.22)
            drop.cubicTo(cx + rx, bot_y, cx + rx * 0.52, bot_y + ry * 0.14, cx, bot_y + ry * 0.14)
            drop.cubicTo(cx - rx * 0.52, bot_y + ry * 0.14, cx - rx, bot_y, cx - rx, cy + ry * 0.22)
            drop.cubicTo(cx - rx, cy - ry * 0.05, cx - rx * 0.32, top_y + ry * 0.52, cx, top_y)
            drop.closeSubpath()

            grad = QRadialGradient(cx - rx * 0.25, cy - ry * 0.1, ry * 1.25)
            if not self._online:
                grad.setColorAt(0.0, QColor("#F5F4F0"))
                grad.setColorAt(1.0, QColor("#DFDCD4"))
                bd, fg = QColor("#C5C2B8"), QColor("#67736A")
            elif active and self._retry_lock:
                grad.setColorAt(0.0, QColor("#F5A28E"))
                grad.setColorAt(0.65, QColor("#CF5F47"))
                grad.setColorAt(1.0, QColor("#A53D29"))
                bd, fg = QColor("#9C3824"), QColor("#FFFDF9")
            elif active and self._attempts >= n:
                grad.setColorAt(0.0, QColor("#F6CE82"))
                grad.setColorAt(0.65, QColor("#DF973E"))
                grad.setColorAt(1.0, QColor("#BD721F"))
                bd, fg = QColor("#B06719"), QColor("#FFFDF9")
            elif active:
                grad.setColorAt(0.0, QColor("#9BE1BE"))
                grad.setColorAt(0.55, QColor("#3C9973"))
                grad.setColorAt(1.0, QColor("#256E52"))
                bd, fg = QColor("#276E53"), QColor("#FFFDF9")
            else:
                grad.setColorAt(0.0, QColor("#FFFFFF"))
                grad.setColorAt(0.75, QColor("#EBF5F2"))
                grad.setColorAt(1.0, QColor("#D5E7E2"))
                bd, fg = QColor("#BBD4CD"), QColor("#567065")

            p.setPen(QPen(bd, 1.4))
            p.setBrush(grad)
            p.drawPath(drop)

            # Glass specular highlight dot on upper-left of teardrop
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 130 if active else 175))
            p.drawEllipse(QRectF(cx - rx * 0.45, cy - ry * 0.25, rx * 0.28, ry * 0.36))

            # Crisp label inside teardrop ("第1次", "第2次", "第3次")
            p.setFont(font)
            p.setPen(fg)
            p.drawText(QRectF(cx - rx, cy - 6, rx * 2, 26), Qt.AlignmentFlag.AlignCenter, f"第{i + 1}次")
        p.end()
