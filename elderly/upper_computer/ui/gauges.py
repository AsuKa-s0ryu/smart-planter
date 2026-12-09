"""CareBloom V4.0 Luminous Pastel Glass Bento Widgets — strict 汤圆十里 palettes & 西瓜同学🍉 interactive data craft.

Includes:
- WarmGlassCard: Multi-preset translucent pastel glass Bento container with OutQuart hover lift, pointer spotlight & calm border beam.
- DotMatrixTempWidget: V4-1 5x7 luminous emerald dot-matrix numeric temperature display with Per-Dot Stagger Diff transitions & 15-dot comfort scale.
- TimelineNodesBar: V4-1 interactive horizontal Timeline Stems & Nodes with smooth-gliding frosted callout bubble (100% data-truthful).
- StepGlassCard: V4-2 glowing cyan-halo 5-stage rhythm step cards with slow Border Beam.
- ThreeJadeDropsBar: V4-1 crystal-aqua translucent 3D teardrop medallions.
- TideProgressBar: V4-1 vibrant emerald-to-sky-aqua glass tide progress bar.
- WarmDualTrendPreview: V4-1/V4-2 luminous emerald & coral-peach dual curves with node markers, hover tooltip, honest gap band & zero fake data.
- WarmSparklineWidget, MiniEqualizerBars, WarmTempArcGauge, WellnessStatusPill.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QConicalGradient, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QProgressBar, QWidget

from ui.assets import asset_pixmap


# 5x7 crisp dot-matrix glyph bitmaps for digits, decimal point, degree, C, minus/dash
_DOT_GLYPHS: dict[str, tuple[str, ...]] = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("01110", "10001", "00001", "00110", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ".": ("00", "00", "00", "00", "00", "11", "11"),
    "°": ("010", "101", "010", "000", "000", "000", "000"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "—": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
}


class WarmGlassCard(QFrame):
    """V4.0 luminous translucent pastel-glass card with preset gradients, OutQuart hover lift, spotlight & border beam."""

    clicked = Signal()

    # Exact 汤圆十里 8-slide pastel gradient presets
    PRESETS: dict[str, tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int]]] = {
        "glass_white": ((255, 255, 255, 214), (247, 253, 253, 198), (110, 170, 175)),
        "bento_mint": ((207, 255, 189, 224), (185, 223, 255, 220), (88, 198, 152)),
        "bento_sunrise": ((255, 234, 225, 232), (182, 250, 255, 226), (235, 168, 138)),
        "bento_aqua": ((172, 255, 241, 214), (255, 220, 220, 222), (82, 206, 196)),
        "bento_connect": ((172, 255, 241, 218), (216, 239, 255, 226), (56, 202, 186)),
        "bento_bt": ((255, 255, 208, 222), (210, 205, 255, 226), (138, 128, 220)),
        "bento_drawer": ((255, 255, 255, 216), (242, 246, 255, 214), (120, 185, 210)),
        "bento_coral": ((219, 221, 255, 215), (255, 208, 208, 225), (235, 132, 132)),
    }

    def __init__(self, parent=None, *, clickable: bool = False, radius: int = 24, glass_level: str = "card", tint: str = "glass_white"):
        super().__init__(parent)
        self._clickable = clickable
        self._radius = radius
        self._glass_level = glass_level
        self._tint = tint if tint in self.PRESETS else "glass_white"
        self._hovered = False
        self._active = False
        self._tone = "normal"
        self._mouse_pos = QPointF(-999, -999)
        self._reduce_motion = False
        self._accent = QColor("#10B070")

        self._hover_t = 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(190)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._hover_anim.valueChanged.connect(self._on_hover_t)

        self._press_t = 0.0
        self._press_anim = QVariantAnimation(self)
        self._press_anim.setDuration(110)
        self._press_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._press_anim.valueChanged.connect(self._on_press_t)

        self._beam_enabled = False
        self._beam_color = QColor("#2CD9B8")
        self._beam_angle = 0.0
        self._beam_timer = QTimer(self)
        self._beam_timer.setInterval(50)
        self._beam_timer.timeout.connect(self._step_beam)

        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_tint(self, tint: str) -> None:
        if tint in self.PRESETS and self._tint != tint:
            self._tint = tint
            self.update()

    def _on_hover_t(self, val) -> None:
        self._hover_t = float(val)
        self.update()

    def _on_press_t(self, val) -> None:
        self._press_t = float(val)
        self.update()

    def _animate_hover(self, target: float) -> None:
        if self._reduce_motion or not self.isVisible():
            self._hover_anim.stop()
            self._hover_t = target
            self.update()
            return
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_t)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def _animate_press(self, target: float) -> None:
        if self._reduce_motion or not self.isVisible():
            self._press_anim.stop()
            self._press_t = target
            self.update()
            return
        self._press_anim.stop()
        self._press_anim.setStartValue(self._press_t)
        self._press_anim.setEndValue(target)
        self._press_anim.start()

    def set_border_beam(self, enabled: bool, color: str | None = None) -> None:
        self._beam_enabled = bool(enabled)
        if color:
            self._beam_color = QColor(color)
        self._sync_beam_timer()
        self.update()

    def is_beam_animating(self) -> bool:
        return self._beam_timer.isActive()

    def _sync_beam_timer(self) -> None:
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        should_run = self._beam_enabled and not self._reduce_motion and visible
        if should_run and not self._beam_timer.isActive():
            self._beam_timer.start()
        elif not should_run and self._beam_timer.isActive():
            self._beam_timer.stop()

    def _step_beam(self) -> None:
        self._beam_angle = (self._beam_angle - 3.6) % 360.0
        self.update()

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._hover_anim.stop()
            self._press_anim.stop()
            self._hover_t = 1.0 if self._hovered else 0.0
            self._press_t = 0.0
        self._sync_beam_timer()
        self.update()

    def set_active(self, active: bool) -> None:
        if self._active != bool(active):
            self._active = bool(active)
            self.update()

    def set_tone(self, tone: str) -> None:
        if self._tone != tone:
            self._tone = tone
            accent_map = {
                "normal": "#10B070",
                "cold": "#2A84D6",
                "hot": "#F08338",
                "fault": "#E55A52",
                "offline": "#748C85",
            }
            self._accent = QColor(accent_map.get(tone, "#10B070"))
            self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_beam_timer()

    def hideEvent(self, event) -> None:
        self._beam_timer.stop()
        self._hover_anim.stop()
        self._press_anim.stop()
        super().hideEvent(event)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._mouse_pos = QPointF(-999, -999)
        self._animate_hover(0.0)
        self._animate_press(0.0)
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if not self._reduce_motion:
            self._mouse_pos = event.position()
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            self._animate_press(1.0)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._clickable:
            self._animate_press(0.0)
            if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = float(self._radius)

        lift_px = (2.4 if self._clickable else 0.8) * self._hover_t - 1.4 * self._press_t
        rect = QRectF(3.0, 2.8 - lift_px, self.width() - 6.0, self.height() - 7.6)

        c0_rgba, c1_rgba, refr_rgb = self.PRESETS.get(self._tint, self.PRESETS["glass_white"])

        # Step ①: Soft pastel ambient shadow (deepens cleanly on hover lift)
        p.setPen(Qt.PenStyle.NoPen)
        boost = int(round(6 * self._hover_t))
        base_a = (13 if self._active else 9) + boost
        for dy, exp, alpha in (
            (5.4 + self._hover_t * 1.4, 1.0, max(5, base_a - 4)),
            (3.2 + self._hover_t * 0.8, 0.4, base_a),
            (1.6 + self._hover_t * 0.3, 0.0, base_a + 5),
        ):
            p.setBrush(QColor(66, 118, 128, min(30, alpha)))
            p.drawRoundedRect(rect.adjusted(-exp, dy, exp, dy), r, r)

        # Step ② & ③: Luminous translucent pastel glass fill (strict 汤圆十里 gradients + frosted white clarity)
        bg_grad = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        if self._tint == "glass_white":
            if self._active:
                bg_grad.setColorAt(0.0, QColor(232, 255, 232, 236))
                bg_grad.setColorAt(1.0, QColor(210, 252, 248, 228))
            elif self._tone == "fault":
                bg_grad.setColorAt(0.0, QColor(255, 240, 242, 232))
                bg_grad.setColorAt(1.0, QColor(255, 222, 226, 222))
            elif self._tone == "cold":
                bg_grad.setColorAt(0.0, QColor(240, 250, 255, 230))
                bg_grad.setColorAt(1.0, QColor(218, 238, 255, 220))
            elif self._tone == "hot":
                bg_grad.setColorAt(0.0, QColor(255, 252, 236, 230))
                bg_grad.setColorAt(1.0, QColor(255, 234, 225, 222))
            else:
                add = int(16 * self._hover_t) if self._clickable else 0
                bg_grad.setColorAt(0.0, QColor(c0_rgba[0], c0_rgba[1], c0_rgba[2], min(248, c0_rgba[3] + add)))
                bg_grad.setColorAt(1.0, QColor(c1_rgba[0], c1_rgba[1], c1_rgba[2], min(242, c1_rgba[3] + add)))
        else:
            bg_grad.setColorAt(0.0, QColor(*c0_rgba))
            bg_grad.setColorAt(1.0, QColor(*c1_rgba))
        p.setBrush(bg_grad)

        # Crisp white specular glass border (西瓜同学🍉 + 费纸张 signature)
        if self._active:
            border_pen = QPen(QColor("#18C084"), 2.1)
        elif self._tone == "fault" and self._tint == "glass_white":
            border_pen = QPen(QColor("#F0787C"), 1.8)
        elif self._hover_t > 0.05 and self._clickable:
            border_pen = QPen(QColor(255, 255, 255, 255), 1.8)
        else:
            border_pen = QPen(QColor(255, 255, 255, 238), 1.5)
        p.setPen(border_pen)
        p.drawRoundedRect(rect, r, r)

        # Soft diagonal white-satin frosting sheen inside card (费纸张 step ③ 叠白)
        clip = QPainterPath()
        clip.addRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), max(4.0, r - 0.8), max(4.0, r - 0.8))
        p.save()
        p.setClipPath(clip)
        frost = QLinearGradient(rect.left(), rect.top(), rect.left() + rect.width() * 0.55, rect.top() + rect.height() * 0.65)
        frost.setColorAt(0.0, QColor(255, 255, 255, 96))
        frost.setColorAt(0.5, QColor(255, 255, 255, 26))
        frost.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(frost)
        p.drawRect(rect)

        # Extra luminous pastel core bloom on sunrise/aqua hero cards (matches V4-1!)
        if self._tint == "bento_sunrise":
            sun_bloom = QRadialGradient(rect.center().x(), rect.top() + rect.height() * 0.25, rect.width() * 0.58)
            sun_bloom.setColorAt(0.0, QColor(255, 255, 214, 150))
            sun_bloom.setColorAt(0.65, QColor(255, 234, 225, 55))
            sun_bloom.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(sun_bloom)
            p.drawRect(rect)
        elif self._tint == "bento_aqua":
            aq_bloom = QRadialGradient(rect.left() + rect.width() * 0.3, rect.top() + rect.height() * 0.3, rect.width() * 0.62)
            aq_bloom.setColorAt(0.0, QColor(172, 255, 241, 130))
            aq_bloom.setColorAt(1.0, QColor(255, 220, 220, 0))
            p.setBrush(aq_bloom)
            p.drawRect(rect)
        p.restore()

        # Step ④: Top-left 1.5px pure-white optical bright rim (`inset 1px 1px #fff`)
        inset = rect.adjusted(1.2, 1.2, -1.2, -1.2)
        ri = max(4.0, r - 1.2)
        tl_grad = QLinearGradient(inset.left(), inset.top(), inset.right() * 0.75, inset.bottom() * 0.65)
        tl_grad.setColorAt(0.0, QColor(255, 255, 255, 248))
        tl_grad.setColorAt(0.55, QColor(255, 255, 255, 115))
        tl_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(tl_grad, 1.5))
        p.drawRoundedRect(inset, ri, ri)

        # Step ⑤: Delicate bottom-right pastel chromatic refraction rim
        br_grad = QLinearGradient(inset.left() + inset.width() * 0.35, inset.top() + inset.height() * 0.4, inset.right(), inset.bottom())
        br_grad.setColorAt(0.0, QColor(*refr_rgb, 0))
        br_grad.setColorAt(0.68, QColor(*refr_rgb, 34))
        br_grad.setColorAt(1.0, QColor(*refr_rgb, 78 if self._active else 52))
        p.setPen(QPen(br_grad, 1.35))
        p.drawRoundedRect(inset, ri, ri)

        # Calm slow Border Beam (小刷AI全栈 — zero harsh flicker, halted on reduce_motion)
        if self._beam_enabled and not self._reduce_motion:
            beam = QConicalGradient(rect.center(), self._beam_angle)
            bc = QColor(self._beam_color)
            beam.setColorAt(0.00, QColor(bc.red(), bc.green(), bc.blue(), 175))
            beam.setColorAt(0.12, QColor(255, 255, 255, 215))
            beam.setColorAt(0.26, QColor(bc.red(), bc.green(), bc.blue(), 48))
            beam.setColorAt(0.50, QColor(bc.red(), bc.green(), bc.blue(), 0))
            beam.setColorAt(1.00, QColor(bc.red(), bc.green(), bc.blue(), 175))
            p.setPen(QPen(beam, 2.3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, r, r)

        # Pointer-tracking Spotlight rim glow
        if self._hover_t > 0.02 and not self._reduce_motion and self._mouse_pos.x() >= 0:
            spot = QRadialGradient(self._mouse_pos, max(125.0, min(220.0, self.width() * 0.48)))
            c0 = QColor(self._accent)
            c0.setAlpha(int((155 if self._clickable else 78) * self._hover_t))
            spot.setColorAt(0.0, c0)
            spot.setColorAt(1.0, QColor(c0.red(), c0.green(), c0.blue(), 0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(spot, 2.0))
            p.drawRoundedRect(rect, r, r)
        p.end()


class DotMatrixTempWidget(QWidget):
    """V4-1 Center Hero 5x7 Luminous Dot-Matrix Temperature Display with Per-Dot Stagger Diff (西瓜同学🍉) & 15-dot comfort scale.

    Strictly truthful: shows quiet `—` and neutral scale dots when offline or temperature is invalid.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(250, 218)
        self._temp: float | None = None
        self._low_limit: float = 15.0
        self._high_limit: float = 32.0
        self._tone: str = "offline"
        self._subtitle: str = "等待设备温度读数"
        self._reduce_motion: bool = False

        self._prev_text: str = "—"
        self._curr_text: str = "—"
        self._diff_t: float = 1.0
        self._diff_anim = QVariantAnimation(self)
        self._diff_anim.setDuration(360)
        self._diff_anim.setStartValue(0.0)
        self._diff_anim.setEndValue(1.0)
        self._diff_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._diff_anim.valueChanged.connect(self._on_diff)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._diff_anim.state() == QVariantAnimation.State.Running:
            self._diff_anim.stop()
            self._diff_t = 1.0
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
        self._temp = float(temp_c) if temp_c is not None else None
        new_text = f"{self._temp:.1f}°C" if self._temp is not None else "—"
        if self._temp is not None:
            self._subtitle = f"{pill_text} · {int(round(self._low_limit))}°~{int(round(self._high_limit))}° 安全区"
        else:
            self._subtitle = f"{pill_text} · 安全区 {int(round(self._low_limit))}°~{int(round(self._high_limit))}°"

        if new_text != self._curr_text:
            self._prev_text = self._curr_text
            self._curr_text = new_text
            if self._reduce_motion or not self.isVisible():
                self._diff_anim.stop()
                self._diff_t = 1.0
            else:
                self._diff_t = 0.0
                self._diff_anim.stop()
                self._diff_anim.start()
        self.update()

    def _on_diff(self, val) -> None:
        self._diff_t = float(val)
        self.update()

    def hideEvent(self, event) -> None:
        self._diff_anim.stop()
        self._diff_t = 1.0
        super().hideEvent(event)

    @staticmethod
    def _build_grid(text: str) -> list[list[int]]:
        """Compose a full 7-row dot bitmap for a formatted reading like '24.6°C'."""
        rows = [[] for _ in range(7)]
        for idx, ch in enumerate(text):
            g = _DOT_GLYPHS.get(ch, _DOT_GLYPHS["—"])
            for r in range(7):
                rows[r].extend(1 if bit == "1" else 0 for bit in g[r])
            if idx < len(text) - 1:
                # 1-column spacing (tighter around dot/degree)
                for r in range(7):
                    rows[r].append(0)
        return rows

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())

        # 1. Top glowing sun / frost / offline emblem (exact V4-1 sunrise horizon!)
        cx = w * 0.5
        sun_y = max(24.0, h * 0.16)
        if self._tone == "cold":
            sun_col = QColor("#3693E0")
            glow = QRadialGradient(cx, sun_y, 28.0)
            glow.setColorAt(0.0, QColor(120, 200, 255, 165))
            glow.setColorAt(1.0, QColor(120, 200, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, sun_y), 28.0, 28.0)
            p.setPen(QPen(sun_col, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for ang in range(0, 180, 60):
                rad = math.radians(ang)
                p.drawLine(QPointF(cx - 10 * math.cos(rad), sun_y - 10 * math.sin(rad)),
                           QPointF(cx + 10 * math.cos(rad), sun_y + 10 * math.sin(rad)))
        else:
            sun_c = QColor("#F59E2D") if self._temp is not None else QColor("#9BB0A9")
            glow = QRadialGradient(cx, sun_y + 4.0, 32.0)
            glow.setColorAt(0.0, QColor(255, 212, 92, 165 if self._temp is not None else 55))
            glow.setColorAt(1.0, QColor(255, 212, 92, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, sun_y + 4.0), 32.0, 24.0)
            # Crisp sunrise half-orb + radiating rays (matches V4-1!)
            sgrad = QLinearGradient(cx, sun_y - 11.0, cx, sun_y + 7.0)
            sgrad.setColorAt(0.0, QColor("#FFD65C") if self._temp is not None else QColor("#B7C8C2"))
            sgrad.setColorAt(1.0, sun_c)
            p.setBrush(sgrad)
            p.drawChord(QRectF(cx - 15.0, sun_y - 11.0, 30.0, 28.0), 0, 180 * 16)
            p.setPen(QPen(sun_c, 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for deg in (20, 55, 90, 125, 160):
                rad = math.radians(deg)
                p.drawLine(
                    QPointF(cx + 19.0 * math.cos(rad), sun_y + 3.0 - 18.0 * math.sin(rad)),
                    QPointF(cx + 25.0 * math.cos(rad), sun_y + 3.0 - 24.0 * math.sin(rad)),
                )

        # 2. 5x7 Luminous Dot-Matrix Numeric Display with Per-Dot Stagger Diff!
        curr_g = self._build_grid(self._curr_text)
        prev_g = self._build_grid(self._prev_text) if self._diff_t < 1.0 else curr_g
        ncols = max(len(curr_g[0]), len(prev_g[0]))
        max_grid_w = w - 34.0
        max_grid_h = h * 0.42
        pitch = min(max_grid_w / max(1, ncols), max_grid_h / 7.0, 12.2)
        pitch = max(4.5, pitch)
        dot_r = pitch * 0.37

        gw = len(curr_g[0]) * pitch
        gh = 7.0 * pitch
        ox = (w - gw) * 0.5 + pitch * 0.5
        oy = sun_y + 20.0 + max(0.0, (h * 0.44 - gh) * 0.38)

        dot_col = {
            "normal": QColor("#119E59"),
            "cold": QColor("#1D72BD"),
            "hot": QColor("#E36D31"),
            "fault": QColor("#D84A4C"),
        }.get(self._tone, QColor("#7C978F"))
        dot_hi = dot_col.lighter(132)

        p.setPen(Qt.PenStyle.NoPen)
        curr_w_cols = len(curr_g[0])
        prev_w_cols = len(prev_g[0])
        for r in range(7):
            for c in range(max(curr_w_cols, prev_w_cols)):
                in_curr = (c < curr_w_cols) and bool(curr_g[r][c])
                in_prev = (c < prev_w_cols) and bool(prev_g[r][c])
                if not in_curr and not in_prev:
                    continue
                px = ox + c * pitch
                py = oy + r * pitch
                # Deterministic per-dot stagger seed (西瓜同学🍉 State Diff Mechanism!)
                delay = ((r * 7 + c * 3) % 10) * 0.045
                local_t = max(0.0, min(1.0, (self._diff_t - delay) / max(0.2, 1.0 - delay)))
                if in_curr and in_prev:
                    scale, alpha = 1.0, 255
                elif in_curr:
                    scale, alpha = 0.25 + 0.75 * local_t, int(255 * local_t)
                else:
                    scale, alpha = 1.0 - 0.65 * local_t, int(255 * (1.0 - local_t))
                if alpha < 8:
                    continue
                rad = dot_r * scale
                # Soft emerald dot halo
                c_dot = QColor(dot_col)
                c_dot.setAlpha(alpha)
                g_dot = QRadialGradient(px - rad * 0.25, py - rad * 0.25, rad * 1.4)
                c_top = QColor(dot_hi)
                c_top.setAlpha(alpha)
                g_dot.setColorAt(0.0, c_top)
                g_dot.setColorAt(1.0, c_dot)
                p.setBrush(g_dot)
                p.drawEllipse(QPointF(px, py), rad, rad)

        # 3. Crisp Subtitle: "温度舒爽 · 15°~32° 安全区"
        sub_y = oy + gh + 10.0
        sub_font = QFont("Microsoft YaHei UI", 11)
        sub_font.setWeight(QFont.Weight.Bold)
        p.setFont(sub_font)
        p.setPen(QColor("#15352B"))
        p.drawText(QRectF(10.0, sub_y, w - 20.0, 24.0), Qt.AlignmentFlag.AlignCenter, self._subtitle)

        # 4. Bottom 15-Dot Horizontal Comfort Scale (exact V4-1!)
        n_dots = 15
        scale_y = min(h - 18.0, sub_y + 38.0)
        pad_x = max(24.0, w * 0.10)
        span_x = max(80.0, w - pad_x * 2.0)
        active_idx = -1
        if self._temp is not None:
            lo_b = self._low_limit - 5.0
            hi_b = self._high_limit + 5.0
            frac = max(0.0, min(1.0, (self._temp - lo_b) / max(1.0, hi_b - lo_b)))
            active_idx = int(round(frac * (n_dots - 1)))

        for i in range(n_dots):
            dx = pad_x + span_x * (i / max(1, n_dots - 1))
            if active_idx < 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#CBDCD7"))
                p.drawEllipse(QPointF(dx, scale_y), 4.2, 4.2)
            elif i == active_idx:
                # Glowing double-ring indicator dot (exact V4-1!)
                p.setPen(Qt.PenStyle.NoPen)
                h_col = QColor(dot_col)
                h_col.setAlpha(68)
                p.setBrush(h_col)
                p.drawEllipse(QPointF(dx, scale_y), 11.5, 11.5)
                p.setPen(QPen(QColor("#FFFFFF"), 2.4))
                p.setBrush(dot_col)
                p.drawEllipse(QPointF(dx, scale_y), 6.5, 6.5)
            elif i < active_idx:
                p.setPen(Qt.PenStyle.NoPen)
                t_col = QColor("#1FD167") if self._tone == "normal" else dot_col
                p.setBrush(t_col)
                p.drawEllipse(QPointF(dx, scale_y), 4.6, 4.6)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#D1E2DE"))
                p.drawEllipse(QPointF(dx, scale_y), 4.2, 4.2)
        p.end()


class TimelineNodesBar(QWidget):
    """V4-1 Top Interactive Timeline Stems & Nodes with gliding frosted callout bubble (100% data-honest)."""

    node_selected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(86)
        self.setMaximumHeight(96)
        self.setMouseTracking(True)
        self._nodes: list[dict] = []  # [{"time": "09:15", "label": "09:15 自动补水 4.5s", "tone": "normal"}]
        self._selected = -1
        self._reduce_motion = False
        self._node_xs: list[float] = []

        self._bubble_x = 180.0
        self._bubble_anim = QVariantAnimation(self)
        self._bubble_anim.setDuration(230)
        self._bubble_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._bubble_anim.valueChanged.connect(self._on_bubble_x)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._bubble_anim.stop()
            self._snap_bubble()

    def set_nodes(self, nodes: list[dict]) -> None:
        """Populate strictly from real recorded events/samples; empty list renders serene honest waiting track."""
        self._nodes = list(nodes[-7:])
        if not self._nodes:
            self._selected = -1
        else:
            # Prefer highlighting the latest real event node (e.g., watering) or newest point
            pref = next((i for i in range(len(self._nodes) - 1, -1, -1) if self._nodes[i].get("featured")), len(self._nodes) - 1)
            self._selected = pref
        self._recalc_xs()
        self._snap_bubble()
        self.update()

    def clear(self) -> None:
        self.set_nodes([])

    def _recalc_xs(self) -> None:
        w = float(self.width())
        n = len(self._nodes)
        if n <= 0 or w <= 40.0:
            self._node_xs = []
            return
        pad = max(48.0, w * 0.08)
        span = max(40.0, w - pad * 2.0)
        if n == 1:
            self._node_xs = [w * 0.5]
        else:
            self._node_xs = [pad + span * (i / float(n - 1)) for i in range(n)]

    def _snap_bubble(self) -> None:
        self._recalc_xs()
        if 0 <= self._selected < len(self._node_xs):
            self._bubble_x = self._node_xs[self._selected]
        else:
            self._bubble_x = float(self.width()) * 0.5

    def _move_bubble_to(self, idx: int) -> None:
        if not (0 <= idx < len(self._node_xs)):
            return
        self._selected = idx
        target = self._node_xs[idx]
        if self._reduce_motion or not self.isVisible():
            self._bubble_anim.stop()
            self._bubble_x = target
            self.update()
        else:
            self._bubble_anim.stop()
            self._bubble_anim.setStartValue(self._bubble_x)
            self._bubble_anim.setEndValue(target)
            self._bubble_anim.start()
        self.node_selected.emit(idx)

    def _on_bubble_x(self, val) -> None:
        self._bubble_x = float(val)
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._snap_bubble()

    def mouseMoveEvent(self, event) -> None:
        if self._node_xs:
            mx = event.position().x()
            best = min(range(len(self._node_xs)), key=lambda i: abs(self._node_xs[i] - mx))
            if abs(self._node_xs[best] - mx) < 38.0:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
                if best != self._selected:
                    self._move_bubble_to(best)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._node_xs and event.button() == Qt.MouseButton.LeftButton:
            mx = event.position().x()
            best = min(range(len(self._node_xs)), key=lambda i: abs(self._node_xs[i] - mx))
            if abs(self._node_xs[best] - mx) < 42.0:
                self._move_bubble_to(best)
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        self._recalc_xs()

        # Bottom frosted capsule track (exact V4-1!)
        bar_top = 34.0
        bar_rect = QRectF(2.0, bar_top, w - 4.0, h - bar_top - 4.0)
        br = bar_rect.height() * 0.5

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(72, 128, 138, 14))
        p.drawRoundedRect(bar_rect.translated(0.0, 2.5), br, br)

        bgrad = QLinearGradient(bar_rect.left(), bar_rect.top(), bar_rect.right(), bar_rect.bottom())
        bgrad.setColorAt(0.0, QColor(255, 255, 255, 212))
        bgrad.setColorAt(1.0, QColor(246, 252, 253, 198))
        p.setBrush(bgrad)
        p.setPen(QPen(QColor(255, 255, 255, 242), 1.4))
        p.drawRoundedRect(bar_rect, br, br)

        rail_y = bar_rect.top() + 18.0
        rail_l = bar_rect.left() + 26.0
        rail_r = bar_rect.right() - 26.0

        if not self._nodes:
            # Honest empty state: clean subtle dotted track & awaiting caption (ZERO fake timestamps!)
            p.setPen(QPen(QColor("#C6DDD7"), 1.8, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(rail_l, rail_y), QPointF(rail_r, rail_y))
            f = QFont("Microsoft YaHei UI", 10)
            f.setWeight(QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QColor("#5C7870"))
            p.drawText(QRectF(bar_rect.left() + 16, rail_y + 4, bar_rect.width() - 32, 22), Qt.AlignmentFlag.AlignCenter, "今日养护时间轴 · 连接记录后自动标记真实事件")
            p.end()
            return

        # Pastel aqua-mint rail connecting real timeline nodes
        rgrad = QLinearGradient(rail_l, rail_y, rail_r, rail_y)
        rgrad.setColorAt(0.0, QColor("#C6ECE0"))
        rgrad.setColorAt(0.45, QColor("#44D99E"))
        rgrad.setColorAt(0.85, QColor("#7CE4F0"))
        rgrad.setColorAt(1.0, QColor("#C6E4F5"))
        p.setPen(QPen(rgrad, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(rail_l, rail_y), QPointF(rail_r, rail_y))

        tone_colors = {
            "normal": "#25D366",
            "aqua": "#34D0D8",
            "hot": "#F58D6E",
            "cold": "#4EA5E8",
            "fault": "#EE5D59",
        }
        tf = QFont("Segoe UI", 9)
        tf.setWeight(QFont.Weight.DemiBold)
        for i, node in enumerate(self._nodes):
            nx = self._node_xs[i]
            col = QColor(tone_colors.get(node.get("tone", "normal"), "#25D366"))
            sel = i == self._selected
            if sel:
                # Glowing selected node with double mint ring (exact V4-1!)
                glow = QRadialGradient(nx, rail_y, 14.0)
                glow.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), 130))
                glow.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(nx, rail_y), 14.0, 14.0)
                p.setPen(QPen(QColor("#FFFFFF"), 2.5))
                p.setBrush(col)
                p.drawEllipse(QPointF(nx, rail_y), 7.2, 7.2)
            else:
                p.setPen(QPen(QColor("#FFFFFF"), 1.6))
                p.setBrush(col)
                p.drawEllipse(QPointF(nx, rail_y), 5.0, 5.0)

            p.setFont(tf)
            p.setPen(QColor("#0F2B23") if sel else QColor("#537068"))
            p.drawText(QRectF(nx - 26.0, rail_y + 8.0, 52.0, 18.0), Qt.AlignmentFlag.AlignCenter, node.get("time", ""))

        # Gliding Floating Callout Bubble above selected node (exact V4-1!)
        if 0 <= self._selected < len(self._nodes):
            txt = self._nodes[self._selected].get("label", "")
            bf = QFont("Microsoft YaHei UI", 10)
            bf.setWeight(QFont.Weight.Bold)
            p.setFont(bf)
            fm = QFontMetrics(bf)
            bw = max(124.0, fm.horizontalAdvance(txt) + 38.0)
            bh = 28.0
            bx = max(6.0, min(w - bw - 6.0, self._bubble_x - bw * 0.5))
            by = 1.5
            brect = QRectF(bx, by, bw, bh)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(60, 120, 128, 22))
            p.drawRoundedRect(brect.translated(0.0, 2.0), bh * 0.5, bh * 0.5)
            p.setBrush(QColor(255, 255, 255, 238))
            p.setPen(QPen(QColor("#FFFFFF"), 1.4))
            p.drawRoundedRect(brect, bh * 0.5, bh * 0.5)

            # Tiny downward pointer connecting bubble to selected node
            tip_x = max(bx + 14.0, min(bx + bw - 14.0, self._bubble_x))
            tri = QPainterPath()
            tri.moveTo(tip_x - 5.0, by + bh - 1.0)
            tri.lineTo(tip_x, by + bh + 5.0)
            tri.lineTo(tip_x + 5.0, by + bh - 1.0)
            tri.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 238))
            p.drawPath(tri)

            # Small colored drop dot inside callout
            dc = QColor(tone_colors.get(self._nodes[self._selected].get("tone", "normal"), "#16C46A"))
            p.setBrush(dc)
            p.drawEllipse(QPointF(bx + 14.0, by + bh * 0.5), 4.2, 4.2)
            p.setPen(QColor("#0F2B23"))
            p.drawText(brect.adjusted(22.0, 0.0, -8.0, 0.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, txt)
        p.end()


class MiniEqualizerBars(QWidget):
    """V4-1 Bottom-Left Tile 2 rising emerald-to-aqua equalizer bars reflecting real temp safety band."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(32)
        self._ratio: float | None = None
        self._tone: str = "offline"

    def set_level(self, ratio: float | None, tone: str = "normal") -> None:
        self._ratio = None if ratio is None else max(0.0, min(1.0, float(ratio)))
        self._tone = tone
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        n = 8
        gap = 5.0
        bw = max(4.5, min(7.5, (w - 8.0 - gap * (n - 1)) / n))
        tot = n * bw + (n - 1) * gap
        sx = (w - tot) * 0.5
        c_hi = {
            "normal": QColor("#18C785"),
            "cold": QColor("#3693E0"),
            "hot": QColor("#F2864B"),
            "fault": QColor("#E55A52"),
        }.get(self._tone, QColor("#A6C2BC"))
        p.setPen(Qt.PenStyle.NoPen)
        active_n = 0 if self._ratio is None else max(1, int(round(self._ratio * n)))
        for i in range(n):
            bh = 8.0 + (h - 11.0) * ((i + 1) / float(n))
            bx = sx + i * (bw + gap)
            by = h - bh - 2.0
            if self._ratio is None:
                p.setBrush(QColor("#D2E2DE"))
            elif i < active_n:
                g = QLinearGradient(bx, by, bx, h)
                g.setColorAt(0.0, QColor("#38E0C2") if self._tone == "normal" else c_hi.lighter(115))
                g.setColorAt(1.0, c_hi)
                p.setBrush(g)
            else:
                p.setBrush(QColor("#D6EAE4"))
            p.drawRoundedRect(QRectF(bx, by, bw, bh), bw * 0.5, bw * 0.5)
        p.end()


class StepGlassCard(QFrame):
    """V4-2 Luminous frosted-glass 5-Stage Rhythm step card with glowing cyan #ACFFF1 halo & calm Border Beam."""

    def __init__(self, parent=None, *, radius: int = 20):
        super().__init__(parent)
        self._radius = float(radius)
        self._current = False
        self._done = False
        self._paused = False
        self._reduce_motion = False
        self._hovered = False
        self._hover_t = 0.0
        self._beam_angle = 35.0
        self.setProperty("role", "step")
        self.setProperty("current", False)
        self.setProperty("done", False)
        self.setProperty("paused", False)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(180)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._hover_anim.valueChanged.connect(self._on_hover_t)

        self._beam_timer = QTimer(self)
        self._beam_timer.setInterval(50)
        self._beam_timer.timeout.connect(self._step_beam)

    def _on_hover_t(self, val) -> None:
        self._hover_t = float(val)
        self.update()

    def set_step_state(self, *, current: bool, done: bool, paused: bool) -> None:
        self._current = bool(current)
        self._done = bool(done)
        self._paused = bool(paused)
        self.setProperty("current", self._current)
        self.setProperty("done", self._done)
        self.setProperty("paused", self._paused)
        self._sync_timer()
        self.update()

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._hover_anim.stop()
            self._hover_t = 1.0 if self._hovered else 0.0
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._beam_timer.isActive()

    def _sync_timer(self) -> None:
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        should_run = self._current and not self._paused and not self._reduce_motion and visible
        if should_run and not self._beam_timer.isActive():
            self._beam_timer.start()
        elif not should_run and self._beam_timer.isActive():
            self._beam_timer.stop()

    def _step_beam(self) -> None:
        self._beam_angle = (self._beam_angle - 4.0) % 360.0
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        if self._reduce_motion or not self.isVisible():
            self._hover_t = 1.0
            self.update()
        else:
            self._hover_anim.stop()
            self._hover_anim.setStartValue(self._hover_t)
            self._hover_anim.setEndValue(1.0)
            self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        if self._reduce_motion or not self.isVisible():
            self._hover_t = 0.0
            self.update()
        else:
            self._hover_anim.stop()
            self._hover_anim.setStartValue(self._hover_t)
            self._hover_anim.setEndValue(0.0)
            self._hover_anim.start()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._beam_timer.stop()
        self._hover_anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._radius
        lift = 1.8 * self._hover_t
        rect = QRectF(6.0, 5.5 - lift, self.width() - 12.0, self.height() - 11.0)

        p.setPen(Qt.PenStyle.NoPen)
        if self._current and not self._paused:
            # Signature V4-2 vivid #ACFFF1 cyan ambient halo!
            for exp, alpha in ((5.5, 28), (3.5, 48), (1.8, 78)):
                p.setBrush(QColor(72, 232, 224, alpha))
                p.drawRoundedRect(rect.adjusted(-exp, -exp + 1.0, exp, exp + 1.5), r + exp * 0.5, r + exp * 0.5)
        else:
            p.setBrush(QColor(70, 122, 132, int(10 + 6 * self._hover_t)))
            p.drawRoundedRect(rect.adjusted(0.0, 2.5 + self._hover_t, 0.0, 2.5 + self._hover_t), r, r)

        fill = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        if self._paused:
            fill.setColorAt(0.0, QColor(246, 249, 248, 210))
            fill.setColorAt(1.0, QColor(238, 244, 242, 200))
            border = QPen(QColor("#A8C0BA"), 1.3, Qt.PenStyle.DashLine)
        elif self._current:
            fill.setColorAt(0.0, QColor(232, 255, 252, 248))
            fill.setColorAt(1.0, QColor(178, 252, 244, 236))
            border = QPen(QColor("#24D4CC"), 2.4)
        elif self._done:
            fill.setColorAt(0.0, QColor(236, 255, 232, 230))
            fill.setColorAt(1.0, QColor(220, 252, 244, 218))
            border = QPen(QColor(255, 255, 255, 242), 1.5)
        else:
            fill.setColorAt(0.0, QColor(255, 255, 255, 212))
            fill.setColorAt(1.0, QColor(246, 251, 254, 198))
            border = QPen(QColor(255, 255, 255, 240), 1.4)

        p.setBrush(fill)
        p.setPen(border)
        p.drawRoundedRect(rect, r, r)

        # Bright top-left glass rim
        inset = rect.adjusted(1.3, 1.3, -1.3, -1.3)
        rim = QLinearGradient(inset.left(), inset.top(), inset.right() * 0.7, inset.bottom() * 0.5)
        rim.setColorAt(0.0, QColor(255, 255, 255, 245))
        rim.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rim, 1.4))
        p.drawRoundedRect(inset, max(4.0, r - 1.3), max(4.0, r - 1.3))

        # Calm slow Border Beam around active step when live
        if self._current and not self._paused and not self._reduce_motion:
            beam = QConicalGradient(rect.center(), self._beam_angle)
            beam.setColorAt(0.00, QColor(125, 252, 244, 230))
            beam.setColorAt(0.12, QColor(255, 255, 255, 245))
            beam.setColorAt(0.26, QColor(36, 212, 204, 65))
            beam.setColorAt(0.55, QColor(36, 212, 204, 0))
            beam.setColorAt(1.00, QColor(125, 252, 244, 230))
            p.setPen(QPen(beam, 2.7))
            p.drawRoundedRect(rect, r, r)
        p.end()


class TideProgressBar(QProgressBar):
    """V4-1 Vibrant emerald-to-aqua glass tide progress bar (P.p #30)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("cooldownBar")
        self.setTextVisible(False)
        self._reduce_motion = False
        self._display_ratio = 0.0
        self._shimmer_phase = 0.0

        self._val_anim = QVariantAnimation(self)
        self._val_anim.setDuration(240)
        self._val_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._val_anim.valueChanged.connect(self._on_val_anim)

        self._shimmer_timer = QTimer(self)
        self._shimmer_timer.setInterval(55)
        self._shimmer_timer.timeout.connect(self._step_shimmer)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._val_anim.stop()
            self._display_ratio = self._target_ratio()
        self._sync_shimmer()
        self.update()

    def is_animating(self) -> bool:
        return self._shimmer_timer.isActive()

    def _target_ratio(self) -> float:
        span = self.maximum() - self.minimum()
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (self.value() - self.minimum()) / float(span)))

    def setRange(self, minimum: int, maximum: int) -> None:
        super().setRange(minimum, maximum)
        self._val_anim.stop()
        self._display_ratio = self._target_ratio()
        self._sync_shimmer()
        self.update()

    def setValue(self, value: int) -> None:
        old = self.value()
        super().setValue(value)
        target = self._target_ratio()
        if self._reduce_motion or not self.isVisible() or old == value or abs(target - self._display_ratio) < 0.002:
            self._val_anim.stop()
            self._display_ratio = target
            self.update()
        else:
            self._val_anim.stop()
            self._val_anim.setStartValue(self._display_ratio)
            self._val_anim.setEndValue(target)
            self._val_anim.start()
        self._sync_shimmer()

    def _on_val_anim(self, val) -> None:
        self._display_ratio = float(val)
        self.update()

    def _sync_shimmer(self) -> None:
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        ratio = self._target_ratio()
        should_run = (0.01 < ratio < 0.999) and not self._reduce_motion and visible
        if should_run and not self._shimmer_timer.isActive():
            self._shimmer_timer.start()
        elif not should_run and self._shimmer_timer.isActive():
            self._shimmer_timer.stop()

    def _step_shimmer(self) -> None:
        self._shimmer_phase = (self._shimmer_phase + 0.018) % 1.0
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_shimmer()

    def hideEvent(self, event) -> None:
        self._shimmer_timer.stop()
        self._val_anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        r = h * 0.5
        track = QRectF(0.5, 0.5, w - 1.0, h - 1.0)

        # Frosted pearl-glass trough (exact V4-1!)
        p.setPen(QPen(QColor(255, 255, 255, 225), 1.0))
        p.setBrush(QColor(225, 236, 238, 175))
        p.drawRoundedRect(track, r, r)

        if self._display_ratio > 0.004:
            fw = max(h, (w - 1.0) * self._display_ratio)
            frect = QRectF(0.5, 0.5, fw, h - 1.0)
            clip = QPainterPath()
            clip.addRoundedRect(frect, r, r)
            p.save()
            p.setClipPath(clip)

            # Luminous emerald-to-sky-aqua gradient (exact V4-1!)
            fgrad = QLinearGradient(0, 0, fw, 0)
            fgrad.setColorAt(0.0, QColor("#1BD96A"))
            fgrad.setColorAt(0.55, QColor("#24D4BE"))
            fgrad.setColorAt(1.0, QColor("#45C6F6"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fgrad)
            p.drawRect(frect)

            top_sheen = QLinearGradient(0, 0, 0, h * 0.55)
            top_sheen.setColorAt(0.0, QColor(255, 255, 255, 130))
            top_sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(top_sheen)
            p.drawRect(QRectF(frect.left(), frect.top(), frect.width(), h * 0.5))

            if not self._reduce_motion and self._shimmer_timer.isActive():
                sx = -fw * 0.25 + (fw * 1.50) * self._shimmer_phase
                sgrad = QLinearGradient(sx - 38.0, 0, sx + 38.0, 0)
                sgrad.setColorAt(0.0, QColor(255, 255, 255, 0))
                sgrad.setColorAt(0.5, QColor(255, 255, 255, 105))
                sgrad.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(sgrad)
                p.drawRect(frect)
            p.restore()
        p.end()


class WarmTempArcGauge(QWidget):
    """Focused Spotlight semi-circular temperature comfort arc (Board 1 detail view)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 224)
        self._temp: float | None = None
        self._display_temp: float | None = None
        self._low_limit: float = 15.0
        self._high_limit: float = 32.0
        self._tone: str = "offline"
        self._pill_text: str = "等待数据"
        self._reduce_motion: bool = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(320)
        self._anim.setEasingCurve(QEasingCurve.Type.OutQuart)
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
        if self._display_temp is None or self._reduce_motion or not self.isVisible() or abs(target - self._display_temp) < 0.05:
            self._anim.stop()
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
        radius = min(w * 0.35, h * 0.62, 118.0)
        cx = w * 0.50
        cy = min(h * 0.80, radius + 52.0)
        arc_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        start_deg = 185.0
        span_deg = 190.0
        p.setPen(QPen(QColor(220, 236, 236, 200), 16.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

        if self._display_temp is not None:
            grad = QLinearGradient(arc_rect.left(), cy, arc_rect.right(), cy)
            if self._tone == "cold":
                grad.setColorAt(0.0, QColor("#3693E0"))
                grad.setColorAt(1.0, QColor("#7CE4F5"))
            else:
                grad.setColorAt(0.0, QColor("#7CE2F0"))
                grad.setColorAt(0.45, QColor("#1ED47E"))
                grad.setColorAt(1.0, QColor("#F58B65"))
            p.setPen(QPen(grad, 16.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

            lo_b = self._low_limit - 7.0
            hi_b = self._high_limit + 7.0
            frac = max(0.0, min(1.0, (self._display_temp - lo_b) / max(1.0, hi_b - lo_b)))
            ang = math.radians(start_deg - frac * span_deg)
            tx = cx + radius * math.cos(ang)
            ty = cy - radius * math.sin(ang)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(24, 196, 132, 65))
            p.drawEllipse(QPointF(tx, ty), 14.0, 14.0)
            p.setPen(QPen(QColor("#FFFFFF"), 3.4))
            p.setBrush(QColor("#14B876") if self._tone == "normal" else QColor("#3693E0" if self._tone == "cold" else "#F27B4B"))
            p.drawEllipse(QPointF(tx, ty), 9.0, 9.0)

        lbl_font = QFont("Microsoft YaHei UI", 11, QFont.Weight.Bold)
        p.setFont(lbl_font)
        p.setPen(QColor("#173B32"))
        p.drawText(QRectF(cx - 60, cy - radius - 34, 120, 22), Qt.AlignmentFlag.AlignCenter, "舒爽安全区")
        small = QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold)
        p.setFont(small)
        p.setPen(QColor("#3E5E55"))
        p.drawText(QRectF(max(2.0, cx - radius - 60), cy - radius * 0.65, 56, 36), Qt.AlignmentFlag.AlignCenter, f"低温\n{int(round(self._low_limit))}°")
        p.drawText(QRectF(min(w - 58.0, cx + radius + 4), cy - radius * 0.65, 56, 36), Qt.AlignmentFlag.AlignCenter, f"高温\n{int(round(self._high_limit))}°")

        vf = QFont("Segoe UI", 32, QFont.Weight.Bold)
        p.setFont(vf)
        p.setPen(QColor("#0F2B23") if self._display_temp is not None else QColor("#7C948D"))
        val_txt = f"{self._display_temp:.1f}°C" if self._display_temp is not None else "—"
        p.drawText(QRectF(cx - radius * 0.85, cy - radius * 0.56, radius * 1.7, 54), Qt.AlignmentFlag.AlignCenter, val_txt)

        pf = QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold)
        p.setFont(pf)
        pw = max(116.0, p.fontMetrics().horizontalAdvance(self._pill_text) + 34.0)
        prect = QRectF(cx - pw * 0.5, cy - 4.0, pw, 32.0)
        p.setPen(QPen(QColor("#FFFFFF"), 1.3))
        p.setBrush(QColor("#CFFFBD") if self._tone == "normal" else QColor("#D8EFFF" if self._tone == "cold" else "#FFEAE1"))
        p.drawRoundedRect(prect, 16.0, 16.0)
        p.setPen(QColor("#0F3F2E"))
        p.drawText(prect, Qt.AlignmentFlag.AlignCenter, self._pill_text)
        p.end()


class WarmSparklineWidget(QWidget):
    """V4-1 Bottom-Left Tile crisp vivid emerald sparkline with translucent wash & peak nodes.

    STRICT TRUTHFULNESS: Draws ONLY a quiet dotted baseline when no recorded finite samples exist.
    """

    def __init__(self, parent=None, *, height: int = 34):
        super().__init__(parent)
        self.setFixedHeight(height)
        self._values: list[float] = []

    def set_values(self, values: list[float]) -> None:
        cleaned = [float(v) for v in values if v is not None and math.isfinite(v)]
        self._values = cleaned[-24:]
        self.update()

    def clear(self) -> None:
        self._values = []
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if len(self._values) < 2:
            p.setPen(QPen(QColor("#C3DBD4"), 1.6, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(6.0, h * 0.58), QPointF(w - 6.0, h * 0.58))
            p.end()
            return

        lo = min(self._values)
        hi = max(self._values)
        span = max(0.5, hi - lo)
        pad_x, pad_y = 6.0, 6.0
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

        area = QPainterPath(path)
        area.lineTo(pts[-1].x(), h - 2.0)
        area.lineTo(pts[0].x(), h - 2.0)
        area.closeSubpath()
        agrad = QLinearGradient(0, 0, 0, h)
        agrad.setColorAt(0.0, QColor(24, 206, 114, 72))
        agrad.setColorAt(1.0, QColor(24, 206, 114, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(agrad)
        p.drawPath(area)

        lgrad = QLinearGradient(0, 0, w, 0)
        lgrad.setColorAt(0.0, QColor("#18C76A"))
        lgrad.setColorAt(1.0, QColor("#1DD3B0"))
        p.setPen(QPen(lgrad, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Crisp milestone nodes along real curve (matches V4-1!)
        step = max(1, len(pts) // 4)
        for idx in range(0, len(pts), step):
            pt = pts[idx]
            p.setPen(QPen(QColor("#FFFFFF"), 1.2))
            p.setBrush(QColor("#18C76A"))
            p.drawEllipse(pt, 2.8, 2.8)
        p.setPen(QPen(QColor("#FFFFFF"), 1.3))
        p.setBrush(QColor("#14C892"))
        p.drawEllipse(pts[-1], 3.1, 3.1)
        p.end()


class WarmDualTrendPreview(QWidget):
    """V4-1 / V4-2 Luminous Emerald & Coral-Peach Dual-Curve Chart with honest gap band & interactive node callout.

    STRICT TRUTHFULNESS:
    - Labels are strictly '温度 (°C)' and '土壤原始 ADC' (NEVER fake '湿度 %'!).
    - Zero fabricated curves when series is None or < 2 finite samples.
    - Explicitly highlights genuine offline gaps as '数据中断' without bridging across them.
    """

    def __init__(self, parent=None, *, tall: bool = False):
        super().__init__(parent)
        self._tall = bool(tall)
        self.setMinimumHeight(232 if tall else 192)
        self.setMouseTracking(True)
        self._series = None
        self._parameters = None
        self._hover_idx: int | None = None
        self._hit_pts: list[tuple[float, float, float, float | None, float | None]] = []

    def clear(self) -> None:
        self._series = None
        self._parameters = None
        self._hover_idx = None
        self._hit_pts = []
        self.update()

    def show_series(self, series, *, parameters=None, events=()) -> None:
        self._series = series
        self._parameters = parameters
        self.update()

    def _split_segments(self, xs: list[float], ys: list[float]) -> list[list[tuple[float, float]]]:
        segs: list[list[tuple[float, float]]] = []
        cur: list[tuple[float, float]] = []
        for x, y in zip(xs, ys):
            if x is not None and y is not None and math.isfinite(x) and math.isfinite(y):
                cur.append((float(x), float(y)))
            else:
                if cur:
                    segs.append(cur)
                    cur = []
        if cur:
            segs.append(cur)
        return segs

    def _find_gaps(self, xs: list[float], ys: list[float]) -> list[tuple[float, float]]:
        gaps: list[tuple[float, float]] = []
        last_valid_x: float | None = None
        in_gap = False
        for x, y in zip(xs, ys):
            valid = x is not None and y is not None and math.isfinite(x) and math.isfinite(y)
            if valid:
                if in_gap and last_valid_x is not None:
                    gaps.append((last_valid_x, float(x)))
                    in_gap = False
                last_valid_x = float(x)
            else:
                if last_valid_x is not None:
                    in_gap = True
        return gaps

    def mouseMoveEvent(self, event) -> None:
        if self._hit_pts:
            mx = event.position().x()
            best = min(range(len(self._hit_pts)), key=lambda i: abs(self._hit_pts[i][0] - mx))
            if abs(self._hit_pts[best][0] - mx) < 36.0:
                if self._hover_idx != best:
                    self._hover_idx = best
                    self.update()
            elif self._hover_idx is not None:
                self._hover_idx = None
                self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_idx is not None:
            self._hover_idx = None
            self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())

        axis_w = 42.0
        x0 = axis_w
        x1 = w - 14.0
        y0 = 14.0
        y1 = h - 42.0
        cw = max(80.0, x1 - x0)
        ch = max(56.0, y1 - y0)

        # Y-axis ticks (16°C .. 32°C) + delicate pastel gridlines (exact V4-1 / V4-2!)
        y_min, y_max = 16.0, 32.0
        f_tick = QFont("Segoe UI", 9)
        p.setFont(f_tick)
        for tv in (32, 28, 24, 20, 16):
            yy = y1 - ((tv - y_min) / (y_max - y_min)) * ch
            p.setPen(QColor("#5C7870"))
            p.drawText(QRectF(2.0, yy - 8.0, axis_w - 8.0, 16.0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{tv}°C")
            p.setPen(QPen(QColor(186, 214, 214, 115), 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x0, yy), QPointF(x1, yy))

        # Dotted dry / wet reference lines (matching V4-2!)
        dry_ref_y = y0 + ch * 0.22
        wet_ref_y = y1 - ch * 0.14
        p.setPen(QPen(QColor("#62C894"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x0, dry_ref_y), QPointF(x1, dry_ref_y))
        p.setPen(QPen(QColor("#EC9B7A"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x0, wet_ref_y), QPointF(x1, wet_ref_y))

        f_ref = QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold)
        p.setFont(f_ref)
        dry_val = self._parameters.dry_limit if self._parameters else 180
        wet_val = self._parameters.wet_limit if self._parameters else 130
        p.setPen(QColor("#1A8E5B"))
        p.drawText(QRectF(x1 - 120.0, dry_ref_y - 16.0, 118.0, 15.0), Qt.AlignmentFlag.AlignRight, f"偏干参考 (ADC {dry_val})")
        p.setPen(QColor("#D06B47"))
        p.drawText(QRectF(x1 - 120.0, wet_ref_y - 16.0, 118.0, 15.0), Qt.AlignmentFlag.AlignRight, f"偏湿参考 (ADC {wet_val})")

        # Bottom crisp baseline
        p.setPen(QPen(QColor("#C2DADA"), 1.2))
        p.drawLine(QPointF(x0, y1), QPointF(x1, y1))

        # Bottom centered legend (STRICTLY '温度 (°C)' + '土壤原始 ADC' — NEVER fake humidity %!)
        f_leg = QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold)
        p.setFont(f_leg)
        leg_y = h - 13.0
        lx1 = w * 0.5 - 108.0
        lx2 = w * 0.5 + 8.0
        for lx, col, txt in ((lx1, "#18C76A", "温度 (°C)"), (lx2, "#EE845D", "土壤原始 ADC")):
            p.setPen(QPen(QColor(col), 2.2))
            p.drawLine(QPointF(lx, leg_y), QPointF(lx + 18.0, leg_y))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(lx + 9.0, leg_y), 3.3, 3.3)
            p.setPen(QColor("#1B3B31"))
            p.drawText(QRectF(lx + 24.0, leg_y - 9.0, 96.0, 18.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, txt)

        # STRICT TRUTHFULNESS: no recorded series -> stop with honest quiet caption
        self._hit_pts = []
        if self._series is None or not getattr(self._series, "x", None):
            p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold))
            p.setPen(QColor("#5C7870"))
            p.drawText(QRectF(x0, y0, cw, ch), Qt.AlignmentFlag.AlignCenter, "尚无已记录历史趋势（连接设备采集后自动绘制，绝不虚构）")
            p.end()
            return

        xs = list(self._series.x)
        finite_xs = [x for x in xs if x is not None and math.isfinite(x)]
        if len(finite_xs) < 2:
            p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.DemiBold))
            p.setPen(QColor("#5C7870"))
            p.drawText(QRectF(x0, y0, cw, ch), Qt.AlignmentFlag.AlignCenter, "采样点尚少，持续记录后呈现平滑曲线")
            p.end()
            return

        t_start, t_end = min(finite_xs), max(finite_xs)
        t_span = max(1.0, t_end - t_start)

        def map_x(t: float) -> float:
            return x0 + ((t - t_start) / t_span) * cw

        # Time axis ticks along bottom (6 evenly spaced real timestamps)
        p.setFont(f_tick)
        p.setPen(QColor("#5C7870"))
        for k in range(6):
            frac = k / 5.0
            ts = t_start + t_span * frac
            tx = x0 + cw * frac
            t_str = datetime.fromtimestamp(ts, timezone.utc).astimezone().strftime("%H:%M")
            p.drawText(QRectF(tx - 24.0, y1 + 3.0, 48.0, 16.0), Qt.AlignmentFlag.AlignCenter, t_str)

        # Honest shaded '数据中断' gap band (exact V4-2!)
        gaps = self._find_gaps(xs, list(self._series.temperature))
        for gx0, gx1 in gaps:
            px0, px1 = map_x(gx0), map_x(gx1)
            if px1 - px0 > 18.0:
                grect = QRectF(px0, y0, px1 - px0, ch)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(220, 232, 238, 95))
                p.drawRect(grect)
                p.setPen(QPen(QColor("#B6C8D0"), 1.0, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(px0, y0), QPointF(px0, y1))
                p.drawLine(QPointF(px1, y0), QPointF(px1, y1))
                p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.Bold))
                p.setPen(QColor("#627B82"))
                p.drawText(grect, Qt.AlignmentFlag.AlignCenter, "数据中断")

        def draw_curve(segs, y_lo, y_hi, stroke_hex, fill_top_rgba, draw_nodes=True):
            for seg in segs:
                if len(seg) < 2:
                    continue
                pts = [
                    QPointF(
                        map_x(tx),
                        max(y0 + 4.0, min(y1 - 4.0, y1 - ((ty - y_lo) / max(1.0, y_hi - y_lo)) * ch)),
                    )
                    for tx, ty in seg
                ]
                path = QPainterPath(pts[0])
                for i in range(1, len(pts)):
                    mid = QPointF((pts[i - 1].x() + pts[i].x()) * 0.5, (pts[i - 1].y() + pts[i].y()) * 0.5)
                    path.quadTo(pts[i - 1], mid)
                path.lineTo(pts[-1])

                area = QPainterPath(path)
                area.lineTo(pts[-1].x(), y1)
                area.lineTo(pts[0].x(), y1)
                area.closeSubpath()
                fg = QLinearGradient(0, y0, 0, y1)
                fg.setColorAt(0.0, QColor(*fill_top_rgba))
                fg.setColorAt(1.0, QColor(fill_top_rgba[0], fill_top_rgba[1], fill_top_rgba[2], 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fg)
                p.drawPath(area)

                p.setPen(QPen(QColor(stroke_hex), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

                if draw_nodes:
                    step = max(1, len(pts) // 6)
                    for i in range(0, len(pts), step):
                        p.setPen(QPen(QColor(stroke_hex), 1.8))
                        p.setBrush(QColor("#FFFFFF"))
                        p.drawEllipse(pts[i], 3.3, 3.3)
                    p.setPen(QPen(QColor(stroke_hex), 1.8))
                    p.setBrush(QColor("#FFFFFF"))
                    p.drawEllipse(pts[-1], 3.3, 3.3)

        adc_vals = list(self._series.adc)
        temp_vals = list(self._series.temperature)
        draw_curve(self._split_segments(xs, adc_vals), 0.0, 255.0, "#EE845D", (242, 134, 94, 58))
        draw_curve(self._split_segments(xs, temp_vals), y_min, y_max, "#18C76A", (24, 199, 106, 62))

        # Build interactive hit table for hover callout tooltip (exact V4-2!)
        for tx, tv, av in zip(xs, temp_vals, adc_vals):
            if tx is not None and tv is not None and math.isfinite(tx) and math.isfinite(tv):
                px = map_x(float(tx))
                py = max(y0 + 4.0, min(y1 - 4.0, y1 - ((float(tv) - y_min) / max(1.0, y_max - y_min)) * ch))
                a_clean = float(av) if (av is not None and math.isfinite(av)) else None
                self._hit_pts.append((px, py, float(tx), float(tv), a_clean))

        # Render floating white glass callout on hovered point (or featured point in tall V4-2 chart when hovered!)
        if self._hover_idx is not None and 0 <= self._hover_idx < len(self._hit_pts):
            hx, hy, hts, htv, hav = self._hit_pts[self._hover_idx]
            p.setPen(QPen(QColor("#18C76A"), 2.2))
            p.setBrush(QColor("#18C76A"))
            p.drawEllipse(QPointF(hx, hy), 5.0, 5.0)
            t_lbl = datetime.fromtimestamp(hts, timezone.utc).astimezone().strftime("%H:%M")
            cw_box, ch_box = 128.0, 62.0
            bx = max(x0 + 4.0, min(x1 - cw_box - 4.0, hx - cw_box * 0.5))
            by = max(4.0, hy - ch_box - 12.0)
            brect = QRectF(bx, by, cw_box, ch_box)
            p.setPen(QPen(QColor("#92EAD6"), 1.3))
            p.setBrush(QColor(255, 255, 255, 242))
            p.drawRoundedRect(brect, 12.0, 12.0)
            p.setFont(QFont("Microsoft YaHei UI", 9, QFont.Weight.Bold))
            p.setPen(QColor("#0F2B23"))
            p.drawText(QRectF(bx + 10, by + 5, cw_box - 20, 16), Qt.AlignmentFlag.AlignLeft, t_lbl)
            p.setPen(QColor("#119E59"))
            p.drawText(QRectF(bx + 10, by + 23, cw_box - 20, 16), Qt.AlignmentFlag.AlignLeft, f"● 温度 {htv:.1f}°C")
            p.setPen(QColor("#DC6E46"))
            p.drawText(QRectF(bx + 10, by + 40, cw_box - 20, 16), Qt.AlignmentFlag.AlignLeft, f"● ADC {int(round(hav)) if hav is not None else '—'}")
        p.end()


class ThreeJadeDropsBar(QWidget):
    """V4-1 Crystal-Aqua translucent 3D teardrop medallions ('第1次', '第2次', '第3次') with glossy specular reflection."""

    def __init__(self, parent=None, *, compact: bool = False):
        super().__init__(parent)
        self._compact = compact
        self.setFixedHeight(96 if compact else 112)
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
        pad = max(44.0, w * 0.16)
        span = max(80.0, w - pad * 2.0)
        cy = h * 0.52
        rx = 26.0 if self._compact else 31.0
        ry = 34.0 if self._compact else 40.0
        centers = [pad + (span * i / max(1, n - 1)) if n > 1 else w * 0.5 for i in range(n)]

        font = QFont("Microsoft YaHei UI", 11 if self._compact else 12, QFont.Weight.Bold)
        for i, cx in enumerate(centers):
            active = self._online and (i < self._attempts)

            # Soft crystal cyan puddle shadow beneath each droplet
            puddle = QColor(88, 224, 232, 62) if active else QColor(152, 204, 212, 36)
            if active and self._retry_lock:
                puddle = QColor(235, 112, 112, 65)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(puddle)
            p.drawEllipse(QRectF(cx - rx * 1.0, cy + ry * 0.62, rx * 2.0, 12.0))

            # Plump teardrop silhouette (exact V4-1!)
            drop = QPainterPath()
            top_y = cy - ry
            bot_y = cy + ry * 0.68
            drop.moveTo(cx, top_y)
            drop.cubicTo(cx + rx * 0.32, top_y + ry * 0.48, cx + rx, cy - ry * 0.04, cx + rx, cy + ry * 0.22)
            drop.cubicTo(cx + rx, bot_y, cx + rx * 0.52, bot_y + ry * 0.16, cx, bot_y + ry * 0.16)
            drop.cubicTo(cx - rx * 0.52, bot_y + ry * 0.16, cx - rx, bot_y, cx - rx, cy + ry * 0.22)
            drop.cubicTo(cx - rx, cy - ry * 0.04, cx - rx * 0.32, top_y + ry * 0.48, cx, top_y)
            drop.closeSubpath()

            grad = QRadialGradient(cx - rx * 0.24, cy - ry * 0.12, ry * 1.35)
            if not self._online:
                grad.setColorAt(0.0, QColor(255, 255, 255, 230))
                grad.setColorAt(1.0, QColor(220, 234, 236, 195))
                bd, fg = QColor("#BBD2D6"), QColor("#5D7670")
            elif active and self._retry_lock:
                grad.setColorAt(0.0, QColor("#FFF0F0"))
                grad.setColorAt(0.55, QColor("#FFA8AE"))
                grad.setColorAt(1.0, QColor("#EE6B74"))
                bd, fg = QColor("#E45B65"), QColor("#741A22")
            elif active:
                # V4-1 luminous crystal aqua-cyan glass orb!
                grad.setColorAt(0.0, QColor("#FFFFFF"))
                grad.setColorAt(0.45, QColor("#ACFFF1"))
                grad.setColorAt(0.85, QColor("#5CE5EE"))
                grad.setColorAt(1.0, QColor("#2EC7E0"))
                bd, fg = QColor("#4ADAE6"), QColor("#0C352E")
            else:
                # Un-filled crystal translucent glass drop (matches V4-1!)
                grad.setColorAt(0.0, QColor(255, 255, 255, 245))
                grad.setColorAt(0.65, QColor(210, 252, 250, 205))
                grad.setColorAt(1.0, QColor(148, 236, 244, 175))
                bd, fg = QColor("#8EE6EC"), QColor("#2B5952")

            p.setPen(QPen(bd, 1.5))
            p.setBrush(grad)
            p.drawPath(drop)

            # Glossy glass reflection highlight + bottom caustic refraction
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 195))
            p.drawEllipse(QRectF(cx - rx * 0.46, cy - ry * 0.30, rx * 0.28, ry * 0.40))
            caustic = QRadialGradient(cx + rx * 0.14, cy + ry * 0.44, rx * 0.72)
            caustic.setColorAt(0.0, QColor(255, 255, 255, 130 if active else 90))
            caustic.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(caustic)
            p.drawEllipse(QRectF(cx - rx * 0.42, cy + ry * 0.26, rx * 0.86, ry * 0.34))

            p.setFont(font)
            p.setPen(fg)
            p.drawText(QRectF(cx - rx, cy - 6.0, rx * 2.0, 28.0), Qt.AlignmentFlag.AlignCenter, f"第{i + 1}次")
        p.end()
