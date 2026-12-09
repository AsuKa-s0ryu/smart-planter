"""CareBloom V3.2 layered 5-step warm glass cards, step cards, tide progress bar, sunrise arc & crystal jade drops.

Incorporates:
- 5-step layered glass depth (soft ambient shadow, translucent tinted veil, satin frost, top-left specular rim, bottom-right edge refraction).
- Calm elder-friendly motion: OutQuart hover lift, pointer spotlight, slow gentle border beam (active step / focus only),
  eased number counter, and P.p #30 tide progress shimmer — all strictly halted under reduce_motion, pause, or offline states.
- Strictly data-honest: renders quiet empty states with ZERO fabricated curves or numbers when offline/empty.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QConicalGradient, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QProgressBar, QWidget

from ui.assets import asset_pixmap


class WarmGlassCard(QFrame):
    """5-step layered porcelain-glass card with OutQuart hover lift, pointer spotlight & opt-in calm border beam."""

    clicked = Signal()

    def __init__(self, parent=None, *, clickable: bool = False, radius: int = 22, glass_level: str = "card"):
        super().__init__(parent)
        self._clickable = clickable
        self._radius = radius
        self._glass_level = glass_level  # "hero" | "card" | "drawer" | "chip"
        self._hovered = False
        self._active = False
        self._tone = "normal"
        self._mouse_pos = QPointF(-999, -999)
        self._reduce_motion = False
        self._accent = QColor("#2E7351")

        # Smooth OutQuart hover lift & tactile press (小刷AI全栈 Hover Lift)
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

        # Opt-in calm slow Border Beam (strictly disabled under reduce_motion / hidden / minimized)
        self._beam_enabled = False
        self._beam_color = QColor("#45B688")
        self._beam_angle = 0.0
        self._beam_timer = QTimer(self)
        self._beam_timer.setInterval(50)
        self._beam_timer.timeout.connect(self._step_beam)

        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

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
        # Calm 4.8-second rotation (zero harsh strobe, ultra-gentle specular glint)
        self._beam_angle = (self._beam_angle - 3.75) % 360.0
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
                "normal": "#2E7351",
                "cold": "#3472A5",
                "hot": "#DF8D38",
                "fault": "#C4533B",
                "offline": "#7B877F",
            }
            self._accent = QColor(accent_map.get(tone, "#2E7351"))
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

        # Hover lift strictly inside card's padded shadow envelope (layout never jitters!)
        lift_px = (2.1 if self._clickable else 0.7) * self._hover_t - 1.3 * self._press_t
        rect = QRectF(2.5, 2.5 - lift_px, self.width() - 5.0, self.height() - 7.0)

        # Step ①: 3-pass diffused warm tea-umber elevation shadow (deepens subtly on Hover Lift)
        p.setPen(Qt.PenStyle.NoPen)
        lift_boost = int(round(5 * self._hover_t))
        base_a = (14 if self._active else 9) + lift_boost
        shadow_layers = (
            (5.2 + self._hover_t * 1.4, 1.0, max(5, base_a - 4)),
            (3.4 + self._hover_t * 0.9, 0.4, base_a),
            (1.9 + self._hover_t * 0.4, 0.0, base_a + 6),
        )
        for dy, expand, alpha in shadow_layers:
            srect = rect.adjusted(-expand, dy, expand, dy)
            p.setBrush(QColor(108, 82, 46, min(32, alpha)))
            p.drawRoundedRect(srect, r, r)

        # Step ② & ③: Layered translucent frosted glass (tinted saturation + white veil so ambient courtyard blooms breathe softly through!)
        alpha_top, alpha_bot = {
            "hero": (238, 228),
            "drawer": (234, 222),
            "chip": (236, 224),
        }.get(self._glass_level, (238, 226))
        if self._active:
            alpha_top, alpha_bot = 246, 236

        bg_grad = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        if self._active:
            bg_grad.setColorAt(0.0, QColor(244, 252, 241, alpha_top))
            bg_grad.setColorAt(0.55, QColor(239, 250, 237, alpha_top - 4))
            bg_grad.setColorAt(1.0, QColor(232, 246, 231, alpha_bot))
        elif self._tone == "cold":
            bg_grad.setColorAt(0.0, QColor(245, 250, 255, alpha_top))
            bg_grad.setColorAt(1.0, QColor(234, 244, 253, alpha_bot))
        elif self._tone == "hot":
            bg_grad.setColorAt(0.0, QColor(255, 252, 243, alpha_top))
            bg_grad.setColorAt(1.0, QColor(253, 243, 223, alpha_bot))
        elif self._tone == "fault":
            bg_grad.setColorAt(0.0, QColor(255, 249, 246, alpha_top))
            bg_grad.setColorAt(1.0, QColor(252, 236, 231, alpha_bot))
        elif self._hover_t > 0.02 and self._clickable:
            bg_grad.setColorAt(0.0, QColor(255, 254, 251, min(252, alpha_top + int(10 * self._hover_t))))
            bg_grad.setColorAt(1.0, QColor(249, 247, 238, min(244, alpha_bot + int(10 * self._hover_t))))
        else:
            bg_grad.setColorAt(0.0, QColor(255, 253, 249, alpha_top))
            bg_grad.setColorAt(1.0, QColor(251, 246, 237, alpha_bot))
        p.setBrush(bg_grad)

        if self._active:
            border_pen = QPen(QColor("#2F7B56"), 2.15)
        elif self._tone == "fault":
            border_pen = QPen(QColor("#C4533B"), 2.0)
        elif self._tone == "cold":
            border_pen = QPen(QColor("#AAC8E3"), 1.3)
        elif self._tone == "hot":
            border_pen = QPen(QColor("#E5C287"), 1.3)
        elif self._hover_t > 0.02 and self._clickable:
            c_rest = QColor("#E9DFCE")
            c_hov = QColor("#7FB38F")
            t = self._hover_t
            mix = QColor(
                int(c_rest.red() + (c_hov.red() - c_rest.red()) * t),
                int(c_rest.green() + (c_hov.green() - c_rest.green()) * t),
                int(c_rest.blue() + (c_hov.blue() - c_rest.blue()) * t),
            )
            border_pen = QPen(mix, 1.15 + 0.45 * t)
        else:
            border_pen = QPen(QColor("#E9DFCE"), 1.15)
        p.setPen(border_pen)
        p.drawRoundedRect(rect, r, r)

        # Diagonal frosted white glass veil (费纸张 step ③ 叠白质感)
        clip = QPainterPath()
        clip.addRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), max(4.0, r - 0.8), max(4.0, r - 0.8))
        p.save()
        p.setClipPath(clip)
        frost = QLinearGradient(rect.left(), rect.top(), rect.left() + rect.width() * 0.45, rect.top() + rect.height() * 0.55)
        frost.setColorAt(0.0, QColor(255, 255, 255, 86))
        frost.setColorAt(0.45, QColor(255, 255, 255, 24))
        frost.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(frost)
        p.drawRect(rect)
        p.restore()

        # Step ④: Crisp Top-Left Inset Specular Bright Rim (费纸张 `box-shadow: inset 1px 1px #fff8`)
        inset = rect.adjusted(1.1, 1.1, -1.1, -1.1)
        ri = max(4.0, r - 1.1)
        tl_grad = QLinearGradient(inset.left(), inset.top(), inset.right() * 0.72, inset.bottom() * 0.65)
        tl_grad.setColorAt(0.0, QColor(255, 255, 255, 242))
        tl_grad.setColorAt(0.52, QColor(255, 255, 255, 115))
        tl_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(tl_grad, 1.5))
        p.drawRoundedRect(inset, ri, ri)

        # Step ⑤: Subtle Bottom-Right Edge Refraction Rim (费纸张 折射层次)
        refract_rgb = {
            "cold": (118, 174, 224),
            "hot": (228, 166, 86),
            "fault": (212, 112, 92),
        }.get(self._tone, (108, 176, 138) if self._active else (196, 178, 146))
        br_grad = QLinearGradient(inset.left() + inset.width() * 0.35, inset.top() + inset.height() * 0.4, inset.right(), inset.bottom())
        br_grad.setColorAt(0.0, QColor(*refract_rgb, 0))
        br_grad.setColorAt(0.68, QColor(*refract_rgb, 26))
        br_grad.setColorAt(1.0, QColor(*refract_rgb, 68 if self._active else 46))
        p.setPen(QPen(br_grad, 1.35))
        p.drawRoundedRect(inset, ri, ri)

        # Calm slow Border Beam (小刷AI全栈 边框流光 — strictly gentle, never harsh/strobing)
        if self._beam_enabled and not self._reduce_motion:
            beam = QConicalGradient(rect.center(), self._beam_angle)
            bc = QColor(self._beam_color)
            beam.setColorAt(0.00, QColor(bc.red(), bc.green(), bc.blue(), 138))
            beam.setColorAt(0.11, QColor(255, 255, 255, 165))
            beam.setColorAt(0.24, QColor(bc.red(), bc.green(), bc.blue(), 42))
            beam.setColorAt(0.45, QColor(bc.red(), bc.green(), bc.blue(), 0))
            beam.setColorAt(1.00, QColor(bc.red(), bc.green(), bc.blue(), 138))
            p.setPen(QPen(beam, 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, r, r)

        # Pointer-tracking Spotlight rim & warm mist glow (小刷AI全栈 Spotlight)
        if self._hover_t > 0.02 and not self._reduce_motion and self._mouse_pos.x() >= 0:
            spot = QRadialGradient(self._mouse_pos, max(125.0, min(230.0, self.width() * 0.48)))
            c0 = QColor(self._accent)
            c0.setAlpha(int((148 if self._clickable else 72) * self._hover_t))
            c1 = QColor(self._accent)
            c1.setAlpha(0)
            spot.setColorAt(0.0, c0)
            spot.setColorAt(1.0, c1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(spot, 1.9))
            p.drawRoundedRect(rect, r, r)

            mist = QRadialGradient(self._mouse_pos, 160.0)
            m0 = QColor(self._accent)
            m0.setAlpha(int((17 if self._clickable else 9) * self._hover_t))
            mist.setColorAt(0.0, m0)
            mist.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mist)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), max(4.0, r - 1), max(4.0, r - 1))
        p.end()


class StepGlassCard(QFrame):
    """Layered-glass 5-Stage Auto-Care Rhythm card with soft aqua halo & calm Border Beam on active step (A3)."""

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
        lift = 1.6 * self._hover_t
        rect = QRectF(5.0, 5.0 - lift, self.width() - 10.0, self.height() - 10.0)

        # Multi-pass soft outer glow halo on active step (replaces QGraphicsDropShadowEffect without clipping!)
        p.setPen(Qt.PenStyle.NoPen)
        if self._current and not self._paused:
            for exp, alpha in ((4.5, 22), (3.0, 34), (1.6, 52)):
                p.setBrush(QColor(53, 197, 193, alpha))
                p.drawRoundedRect(rect.adjusted(-exp, -exp + 1.0, exp, exp + 1.2), r + exp * 0.5, r + exp * 0.5)
        else:
            shadow_a = int(10 + 5 * self._hover_t)
            p.setBrush(QColor(115, 88, 50, shadow_a))
            p.drawRoundedRect(rect.adjusted(0.0, 2.5 + self._hover_t, 0.0, 2.5 + self._hover_t), r, r)

        # Translucent 2-stop glass fill (inspired by 汤圆十里 Aqua-Spring pastel clarity)
        fill = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
        if self._paused:
            fill.setColorAt(0.0, QColor(245, 243, 237, 230))
            fill.setColorAt(1.0, QColor(238, 235, 228, 222))
            border = QPen(QColor("#BBB6AA"), 1.3, Qt.PenStyle.DashLine)
        elif self._current:
            fill.setColorAt(0.0, QColor(244, 254, 253, 246))
            fill.setColorAt(1.0, QColor(225, 250, 247, 238))
            border = QPen(QColor("#32C2BE"), 2.5)
        elif self._done:
            fill.setColorAt(0.0, QColor(243, 250, 238, 240))
            fill.setColorAt(1.0, QColor(232, 245, 225, 232))
            border = QPen(QColor("#C6DFBE"), 1.3)
        else:
            fill.setColorAt(0.0, QColor(255, 253, 249, 238))
            fill.setColorAt(1.0, QColor(250, 244, 233, 228))
            border = QPen(QColor("#E7DEC9") if self._hover_t < 0.1 else QColor("#B9D3B8"), 1.25)

        p.setBrush(fill)
        p.setPen(border)
        p.drawRoundedRect(rect, r, r)

        # Top-left bright glass rim (费纸张 step ④)
        inset = rect.adjusted(1.3, 1.3, -1.3, -1.3)
        rim = QLinearGradient(inset.left(), inset.top(), inset.right() * 0.7, inset.bottom() * 0.6)
        rim.setColorAt(0.0, QColor(255, 255, 255, 235))
        rim.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rim, 1.4))
        p.drawRoundedRect(inset, max(4.0, r - 1.3), max(4.0, r - 1.3))

        # Calm slow Border Beam around active step when live & not reduced-motion
        if self._current and not self._paused and not self._reduce_motion:
            beam = QConicalGradient(rect.center(), self._beam_angle)
            beam.setColorAt(0.00, QColor(145, 246, 240, 215))
            beam.setColorAt(0.12, QColor(255, 255, 255, 230))
            beam.setColorAt(0.25, QColor(50, 194, 190, 60))
            beam.setColorAt(0.55, QColor(50, 194, 190, 0))
            beam.setColorAt(1.00, QColor(145, 246, 240, 215))
            p.setPen(QPen(beam, 2.7))
            p.drawRoundedRect(rect, r, r)
        p.end()


class TideProgressBar(QProgressBar):
    """P.p #30 Tide Progress bar — frosted porcelain trough, eased jade-aqua fill & gentle tide sheen."""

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
        self._shimmer_phase = (self._shimmer_phase + 0.016) % 1.0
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

        # Warm recessed frosted porcelain trough
        tgrad = QLinearGradient(0, 0, 0, h)
        tgrad.setColorAt(0.0, QColor("#E9E0CE"))
        tgrad.setColorAt(1.0, QColor("#F3ECE0"))
        p.setPen(QPen(QColor("#E0D6C4"), 0.9))
        p.setBrush(tgrad)
        p.drawRoundedRect(track, r, r)

        if self._display_ratio > 0.004:
            fw = max(h, (w - 1.0) * self._display_ratio)
            frect = QRectF(0.5, 0.5, fw, h - 1.0)
            clip = QPainterPath()
            clip.addRoundedRect(frect, r, r)
            p.save()
            p.setClipPath(clip)

            # 3-stop bamboo-jade to celadon-aqua tide fill
            fgrad = QLinearGradient(0, 0, fw, 0)
            fgrad.setColorAt(0.0, QColor("#2D7F58"))
            fgrad.setColorAt(0.55, QColor("#45AA82"))
            fgrad.setColorAt(1.0, QColor("#64C6B7"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fgrad)
            p.drawRect(frect)

            # Top glass specular strip
            top_sheen = QLinearGradient(0, 0, 0, h * 0.55)
            top_sheen.setColorAt(0.0, QColor(255, 255, 255, 118))
            top_sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(top_sheen)
            p.drawRect(QRectF(frect.left(), frect.top(), frect.width(), h * 0.52))

            # Gentle calm tide sheen gliding along the filled bar (halted under reduce_motion)
            if not self._reduce_motion and self._shimmer_timer.isActive():
                sx = -fw * 0.25 + (fw * 1.50) * self._shimmer_phase
                sgrad = QLinearGradient(sx - 38.0, 0, sx + 38.0, 0)
                sgrad.setColorAt(0.0, QColor(255, 255, 255, 0))
                sgrad.setColorAt(0.5, QColor(255, 255, 255, 86))
                sgrad.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(sgrad)
                p.drawRect(frect)
            p.restore()
        p.end()


class WellnessStatusPill(QWidget):
    """Luminous top-bar online/connect capsule (single clean pill on far right, matching A1–A4)."""

    clicked = Signal()

    PALETTE = {
        "normal": ("#2C7351", "#3D8E67", "#9BF2C2", "#FFFDF9"),
        "cold": ("#275F8E", "#377BB2", "#A8DCFF", "#FFFDF9"),
        "hot": ("#C87622", "#E2953D", "#FFE2A6", "#FFFDF9"),
        "fault": ("#B4442E", "#CE5942", "#FFC4B7", "#FFFDF9"),
        "demo": ("#2E7856", "#42966F", "#A9F4CA", "#FFFDF9"),
        "offline": ("#2C7351", "#3C8862", "#D0E5D7", "#FFFDF9"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tone = "offline"
        self._text = "连接设备"
        self._live = False
        self._reduce_motion = False
        self._phase = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(42)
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
        font.setWeight(QFont.Weight.Bold)
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font)
        return QSize(max(118, fm.horizontalAdvance(self._text) + 46), 42)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg0, bg1, dot, fg = self.PALETTE.get(self._tone, self.PALETTE["offline"])
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 3.0)
        r = rect.height() / 2.0

        # Subtle drop shadow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(32, 92, 62, 36))
        p.drawRoundedRect(rect.translated(0, 1.8), r, r)

        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, QColor(bg0))
        grad.setColorAt(1.0, QColor(bg1))
        p.setPen(QPen(QColor(bg0).darker(112), 1.0))
        p.setBrush(grad)
        p.drawRoundedRect(rect, r, r)

        cx, cy = 19.0, rect.center().y()
        if self._live and not self._reduce_motion:
            pulse = (math.sin(self._phase) + 1.0) * 0.5
            ring = QColor(dot)
            ring.setAlpha(int(130 * (1.0 - pulse * 0.65)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            rad = 4.6 + pulse * 4.5
            p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2, rad * 2))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(dot))
        p.drawEllipse(QRectF(cx - 4.2, cy - 4.2, 8.4, 8.4))

        p.setPen(QColor(fg))
        font = QFont("Microsoft YaHei UI", 10)
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(
            QRectF(31, rect.top(), self.width() - 38, rect.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._text,
        )
        p.end()


class WarmTempArcGauge(QWidget):
    """Plush sunrise-to-jade semi-circular temperature comfort arc matching A2 1:1.

    Strictly truthful: when offline/invalid (`temp_c is None`), shows quiet neutral track & `—`.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(290, 238)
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
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = float(self.width()), float(self.height())
        radius = min(w * 0.35, h * 0.64, 122.0)
        cx = w * 0.50
        cy = min(h * 0.80, radius + 54.0)
        arc_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # Lush warm backlit glow inside the semi-circle (matches A2)
        if self._display_temp is not None:
            halo = QRadialGradient(cx, cy - radius * 0.25, radius * 1.08)
            if self._tone == "cold":
                halo.setColorAt(0.0, QColor(178, 214, 242, 105))
            elif self._tone == "hot":
                halo.setColorAt(0.0, QColor(250, 208, 134, 115))
            elif self._tone == "fault":
                halo.setColorAt(0.0, QColor(238, 178, 165, 105))
            else:
                halo.setColorAt(0.0, QColor(202, 236, 188, 110))
            halo.setColorAt(1.0, QColor(255, 253, 249, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy - radius * 0.18), radius * 1.04, radius * 0.92)

        # Thick plush semi-circular ribbon arc (18px thick like A2!)
        start_deg = 185.0
        span_deg = 190.0
        track_pen = QPen(QColor("#EDE5D6"), 17.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

        if self._display_temp is not None:
            grad = QLinearGradient(arc_rect.left(), cy, arc_rect.right(), cy)
            grad.setColorAt(0.0, QColor("#E9AD49"))
            grad.setColorAt(0.24, QColor("#9EC96B"))
            grad.setColorAt(0.50, QColor("#6BB66B"))
            grad.setColorAt(0.76, QColor("#D8AC4D"))
            grad.setColorAt(1.0, QColor("#E88837"))
            if self._tone == "cold":
                grad = QLinearGradient(arc_rect.left(), cy, arc_rect.right(), cy)
                grad.setColorAt(0.0, QColor("#3F86C2"))
                grad.setColorAt(0.6, QColor("#6BAED6"))
                grad.setColorAt(1.0, QColor("#A6CEE8"))
            p.setPen(QPen(grad, 17.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, int(start_deg * 16), -int(span_deg * 16))

            lo_bound = self._low_limit - 7.0
            hi_bound = self._high_limit + 7.0
            frac = max(0.0, min(1.0, (self._display_temp - lo_bound) / max(1.0, hi_bound - lo_bound)))
            ang = math.radians(start_deg - frac * span_deg)
            tx = cx + radius * math.cos(ang)
            ty = cy - radius * math.sin(ang)

            # Soft outer halo + crisp porcelain knob thumb (matches A2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(46, 115, 81, 45))
            p.drawEllipse(QPointF(tx, ty), 14.5, 14.5)
            p.setPen(QPen(QColor("#FFFDF9"), 3.6))
            p.setBrush(QColor("#5BA866") if self._tone == "normal" else QColor("#3472A5" if self._tone == "cold" else "#DF8D38"))
            p.drawEllipse(QPointF(tx, ty), 9.5, 9.5)

        # Zone headers: "舒爽区", "低温 15°" + dot, "高温 32°" + dot (exact A2!)
        lbl_font = QFont("Microsoft YaHei UI", 12)
        lbl_font.setWeight(QFont.Weight.Bold)
        p.setFont(lbl_font)
        p.setPen(QColor("#2F4639"))
        p.drawText(QRectF(cx - 64, cy - radius - 38, 128, 24), Qt.AlignmentFlag.AlignCenter, "舒爽区")

        small_font = QFont("Microsoft YaHei UI", 10)
        small_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(small_font)
        p.setPen(QColor("#43574B"))
        lx = max(2.0, cx - radius - 64.0)
        rx = min(w - 64.0, cx + radius + 4.0)
        ly = cy - radius * 0.68
        p.drawText(QRectF(lx, ly, 60, 38), Qt.AlignmentFlag.AlignCenter, f"低温\n{int(round(self._low_limit))}°")
        p.drawText(QRectF(rx, ly, 60, 38), Qt.AlignmentFlag.AlignCenter, f"高温\n{int(round(self._high_limit))}°")

        # Small colored accent dots under 低温/高温 (matching A2!)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#82B366"))
        p.drawEllipse(QPointF(lx + 30, ly + 44), 3.6, 3.6)
        p.setBrush(QColor("#E3923C"))
        p.drawEllipse(QPointF(rx + 30, ly + 44), 3.6, 3.6)

        # Center HUGE crisp temperature value (46px like A2!)
        val_font = QFont("Segoe UI", 34)
        val_font.setWeight(QFont.Weight.Bold)
        p.setFont(val_font)
        p.setPen(QColor("#1A3326") if self._display_temp is not None else QColor("#828E85"))
        val_text = f"{self._display_temp:.1f}" if self._display_temp is not None else "—"
        if self._display_temp is not None:
            fm_big = p.fontMetrics()
            unit_font = QFont("Segoe UI", 18)
            unit_font.setWeight(QFont.Weight.Bold)
            from PySide6.QtGui import QFontMetrics
            fm_u = QFontMetrics(unit_font)
            tw_v = fm_big.horizontalAdvance(val_text)
            tw_u = fm_u.horizontalAdvance(" °C")
            tot_w = tw_v + tw_u
            sx = cx - tot_w * 0.5
            base_y = cy - radius * 0.14
            p.drawText(QPointF(sx, base_y), val_text)
            p.setFont(unit_font)
            p.drawText(QPointF(sx + tw_v + 2, base_y - 4), "°C")
        else:
            p.drawText(QRectF(cx - radius * 0.7, cy - radius * 0.52, radius * 1.4, 52), Qt.AlignmentFlag.AlignCenter, "—")

        # Bottom calm pill badge inside the semi-circle with tiny leaf icon (matches A2!)
        pill_bg, pill_fg, pill_bd = {
            "normal": ("#E3F1DD", "#20553A", "#C4DCB9"),
            "cold": ("#E2EFF9", "#215380", "#B5CFE7"),
            "hot": ("#FCEFD6", "#8F4F0E", "#E6C58D"),
            "fault": ("#FBE8E2", "#AA3B26", "#E2A99C"),
        }.get(self._tone, ("#EFECE5", "#516156", "#D6D1C6"))
        p_font = QFont("Microsoft YaHei UI", 11)
        p_font.setWeight(QFont.Weight.Bold)
        p.setFont(p_font)
        tw = p.fontMetrics().horizontalAdvance(self._pill_text)
        pw = max(124.0, tw + 50.0)
        prect = QRectF(cx - pw / 2.0, cy - 6.0, pw, 34.0)
        p.setPen(QPen(QColor(pill_bd), 1.1))
        p.setBrush(QColor(pill_bg))
        p.drawRoundedRect(prect, 17.0, 17.0)
        ico_pm = asset_pixmap("step_detect" if self._tone == "normal" else ("stat_cold" if self._tone == "cold" else "stat_hot"), 18)
        if not ico_pm.isNull():
            p.drawPixmap(int(prect.left() + 14), int(prect.center().y() - 9), ico_pm)
        p.setPen(QColor(pill_fg))
        p.drawText(prect.adjusted(22, 0, -8, 0), Qt.AlignmentFlag.AlignCenter, self._pill_text)
        p.end()


class WarmSparklineWidget(QWidget):
    """Bottom-bar mini trend sparkline (A1 exact golden-jade wave + glowing orb).

    STRICT TRUTHFULNESS: When no recorded finite temperature samples exist, draws only a quiet
    dotted horizontal baseline — NEVER fabricates decorative curves!
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(166, 36)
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
            pen = QPen(QColor("#CFC8B8"), 1.6, Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.drawLine(QPointF(8, h * 0.55), QPointF(w - 8, h * 0.55))
            p.end()
            return

        lo = min(self._values)
        hi = max(self._values)
        span = max(0.6, hi - lo)
        pad_x, pad_y = 8.0, 7.0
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
        grad.setColorAt(0.0, QColor("#36895E"))
        grad.setColorAt(0.55, QColor("#73A854"))
        grad.setColorAt(1.0, QColor("#EAA33F"))
        p.setPen(QPen(grad, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Warm glowing sun orb at the peak/end matching A1!
        last = pts[-1]
        glow = QRadialGradient(last, 10.0)
        glow.setColorAt(0.0, QColor(246, 186, 72, 160))
        glow.setColorAt(1.0, QColor(246, 186, 72, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(last, 10.0, 10.0)
        p.setBrush(QColor("#F3AF43"))
        p.drawEllipse(last, 3.2, 3.2)
        p.end()


class WarmDualTrendPreview(QWidget):
    """Serene A2-exact unified dual-curve trend canvas for the HomePage collapsible drawer.

    STRICT TRUTHFULNESS:
    - When no recorded series exists (`series is None` or < 2 finite points), displays only quiet
      reference lines and an honest awaiting-data caption — NEVER fabricates curves!
    - When recorded data arrives, renders smooth Bamboo Pine Jade (Temperature °C) & Warm Amber
      (Soil ADC normalized gently onto the same visual band) with translucent soft fills,
      honest offline gap breaks, and dotted '偏干参考' / '偏湿参考' lines matching A2 1:1!
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(138)
        self.setMaximumHeight(164)
        self._series = None
        self._parameters = None

    def clear(self) -> None:
        self._series = None
        self._parameters = None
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

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())

        # Left legend area (~114px) + right smooth chart canvas (exact A2 composition!)
        leg_w = 114.0
        axis_w = 34.0
        x0 = leg_w + axis_w
        x1 = w - 12.0
        y0 = 12.0
        y1 = h - 12.0
        cw = max(80.0, x1 - x0)
        ch = max(56.0, y1 - y0)

        # Left legend column (matching A2!)
        f_leg = QFont("Microsoft YaHei UI", 10)
        f_leg.setWeight(QFont.Weight.DemiBold)
        p.setFont(f_leg)
        for idx, (col, text) in enumerate((("#368959", "温度 (°C)"), ("#DF862B", "土壤原始 ADC"))):
            ly = y0 + ch * 0.34 + idx * 28.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(8.0, ly - 3.5, 16.0, 6.0), 3.0, 3.0)
            p.setPen(QColor("#2E4337"))
            p.drawText(QRectF(30.0, ly - 10, leg_w - 30, 22), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)

        # Y-axis ticks (16, 20, 24, 28, 32 °C) & delicate horizontal gridlines (matching A2!)
        y_min, y_max = 16.0, 32.0
        f_tick = QFont("Segoe UI", 10)
        p.setFont(f_tick)
        for tv in (32, 28, 24, 20, 16):
            yy = y1 - ((tv - y_min) / (y_max - y_min)) * ch
            p.setPen(QColor("#6E7D72"))
            p.drawText(QRectF(leg_w, yy - 9, axis_w - 6, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(tv))
            p.setPen(QPen(QColor("#EDE5D7"), 1.0))
            p.drawLine(QPointF(x0, yy), QPointF(x1, yy))

        # Dotted dry/wet reference lines & subtle right labels (matching A2!)
        dry_ref_y = y0 + ch * 0.14
        wet_ref_y = y1 - ch * 0.14
        dash_pen = QPen(QColor("#C8BFB0"), 1.2, Qt.PenStyle.DashLine)
        p.setPen(dash_pen)
        p.drawLine(QPointF(x0, dry_ref_y), QPointF(x1, dry_ref_y))
        p.drawLine(QPointF(x0, wet_ref_y), QPointF(x1, wet_ref_y))
        f_ref = QFont("Microsoft YaHei UI", 9)
        p.setFont(f_ref)
        p.setPen(QColor("#808A81"))
        p.drawText(QRectF(x1 - 80, dry_ref_y - 18, 78, 16), Qt.AlignmentFlag.AlignRight, "偏干参考")
        p.drawText(QRectF(x1 - 80, wet_ref_y - 18, 78, 16), Qt.AlignmentFlag.AlignRight, "偏湿参考")

        # Bottom crisp baseline
        p.setPen(QPen(QColor("#DFD6C7"), 1.2))
        p.drawLine(QPointF(x0, y1), QPointF(x1, y1))

        # STRICT TRUTHFULNESS: if no recorded data, stop here with honest empty note!
        if self._series is None or not getattr(self._series, "x", None):
            p.setFont(QFont("Microsoft YaHei UI", 10))
            p.setPen(QColor("#7C8A80"))
            p.drawText(QRectF(x0, y0, cw, ch), Qt.AlignmentFlag.AlignCenter, "尚无已记录的历史趋势数据（连接设备采集后自动绘制）")
            p.end()
            return

        xs = list(self._series.x)
        finite_xs = [x for x in xs if x is not None and math.isfinite(x)]
        if len(finite_xs) < 2:
            p.setFont(QFont("Microsoft YaHei UI", 10))
            p.setPen(QColor("#7C8A80"))
            p.drawText(QRectF(x0, y0, cw, ch), Qt.AlignmentFlag.AlignCenter, "采样点尚少，持续记录后将呈现平滑曲线")
            p.end()
            return

        t_start, t_end = min(finite_xs), max(finite_xs)
        t_span = max(1.0, t_end - t_start)

        def map_x(t: float) -> float:
            return x0 + ((t - t_start) / t_span) * cw

        def draw_smooth_segments(
            segs: list[list[tuple[float, float]]],
            y_lo: float,
            y_hi: float,
            stroke_hex: str,
            fill_top_rgba: tuple[int, int, int, int],
        ) -> None:
            for seg in segs:
                if len(seg) < 2:
                    continue
                pts = [
                    QPointF(
                        map_x(tx),
                        max(y0 + 3, min(y1 - 3, y1 - ((ty - y_lo) / max(1.0, y_hi - y_lo)) * ch)),
                    )
                    for tx, ty in seg
                ]
                path = QPainterPath(pts[0])
                for i in range(1, len(pts)):
                    mid = QPointF((pts[i - 1].x() + pts[i].x()) * 0.5, (pts[i - 1].y() + pts[i].y()) * 0.5)
                    path.quadTo(pts[i - 1], mid)
                path.lineTo(pts[-1])

                # Soft translucent wash underneath curve (matching A2!)
                area = QPainterPath(path)
                area.lineTo(pts[-1].x(), y1)
                area.lineTo(pts[0].x(), y1)
                area.closeSubpath()
                fgrad = QLinearGradient(0, y0, 0, y1)
                fgrad.setColorAt(0.0, QColor(*fill_top_rgba))
                fgrad.setColorAt(1.0, QColor(fill_top_rgba[0], fill_top_rgba[1], fill_top_rgba[2], 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fgrad)
                p.drawPath(area)

                p.setPen(QPen(QColor(stroke_hex), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

        # Draw Soil ADC (0..255 projected into band) underneath, then Temperature (°C) cleanly on top
        adc_segs = self._split_segments(xs, list(self._series.adc))
        draw_smooth_segments(adc_segs, 0.0, 255.0, "#DF862B", (223, 134, 43, 46))

        temp_segs = self._split_segments(xs, list(self._series.temperature))
        draw_smooth_segments(temp_segs, y_min, y_max, "#358B5B", (53, 139, 91, 48))

        # Luminous endpoint beacon on latest finite temperature sample (strictly real recorded point!)
        if temp_segs and temp_segs[-1]:
            lx, ly = temp_segs[-1][-1]
            lp = QPointF(
                map_x(lx),
                max(y0 + 3, min(y1 - 3, y1 - ((ly - y_min) / max(1.0, y_max - y_min)) * ch)),
            )
            beacon = QRadialGradient(lp, 9.0)
            beacon.setColorAt(0.0, QColor(53, 139, 91, 135))
            beacon.setColorAt(1.0, QColor(53, 139, 91, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(beacon)
            p.drawEllipse(lp, 9.0, 9.0)
            p.setPen(QPen(QColor("#FFFDF9"), 1.6))
            p.setBrush(QColor("#2F8558"))
            p.drawEllipse(lp, 3.6, 3.6)
        p.end()


class ThreeJadeDropsBar(QWidget):
    """Lush sculptural 3D jade-aqua waterdrop medallions matching A3's '本轮补水与吸收守护' 1:1."""

    def __init__(self, parent=None, *, compact: bool = False):
        super().__init__(parent)
        self._compact = compact
        self.setFixedHeight(92 if compact else 118)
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
        pad = max(62.0, w * 0.16)
        span = max(100.0, w - pad * 2)
        cy = h * 0.50
        rx = 26.0 if self._compact else 33.0
        ry = 34.0 if self._compact else 43.0
        centers = [pad + (span * i / max(1, n - 1)) if n > 1 else w / 2.0 for i in range(n)]

        # Silky curved aqua-jade connecting wave ribbon (matching A3!)
        for i in range(n - 1):
            filled = self._online and (i + 1 < self._attempts)
            x0, x1 = centers[i] + rx * 0.80, centers[i + 1] - rx * 0.80
            if x1 > x0:
                wave = QPainterPath(QPointF(x0, cy + 8))
                mx = (x0 + x1) * 0.5
                wave.cubicTo(
                    QPointF(x0 + (mx - x0) * 0.6, cy - 10),
                    QPointF(mx + (x1 - mx) * 0.4, cy + 16),
                    QPointF(x1, cy + 8),
                )
                col = QColor("#C4533B") if (self._retry_lock and filled) else (QColor("#62B896") if filled else QColor("#D8E3D5"))
                p.setPen(QPen(col, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(wave)

        font = QFont("Microsoft YaHei UI", 11 if self._compact else 13)
        font.setWeight(QFont.Weight.Bold)
        for i, cx in enumerate(centers):
            active = self._online and (i < self._attempts)

            # Soft luminous water puddle & double ripple rings underneath each drop (exact A3!)
            puddle_col = QColor(78, 178, 140, 58) if active else QColor(186, 206, 198, 42)
            if active and self._retry_lock:
                puddle_col = QColor(196, 83, 59, 58)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(puddle_col)
            p.drawEllipse(QRectF(cx - rx * 1.18, cy + ry * 0.54, rx * 2.36, 15.0))
            p.setPen(QPen(puddle_col.darker(115), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - rx * 1.38, cy + ry * 0.50, rx * 2.76, 19.0))

            # Plump glass-jade teardrop silhouette
            drop = QPainterPath()
            top_y = cy - ry
            bot_y = cy + ry * 0.68
            drop.moveTo(cx, top_y)
            drop.cubicTo(cx + rx * 0.32, top_y + ry * 0.50, cx + rx, cy - ry * 0.04, cx + rx, cy + ry * 0.22)
            drop.cubicTo(cx + rx, bot_y, cx + rx * 0.52, bot_y + ry * 0.16, cx, bot_y + ry * 0.16)
            drop.cubicTo(cx - rx * 0.52, bot_y + ry * 0.16, cx - rx, bot_y, cx - rx, cy + ry * 0.22)
            drop.cubicTo(cx - rx, cy - ry * 0.04, cx - rx * 0.32, top_y + ry * 0.50, cx, top_y)
            drop.closeSubpath()

            grad = QRadialGradient(cx - rx * 0.28, cy - ry * 0.12, ry * 1.32)
            if not self._online:
                grad.setColorAt(0.0, QColor("#F8F7F3"))
                grad.setColorAt(1.0, QColor("#E2DED6"))
                bd, fg = QColor("#C9C5BB"), QColor("#67736A")
            elif active and self._retry_lock:
                grad.setColorAt(0.0, QColor("#F8B1A0"))
                grad.setColorAt(0.60, QColor("#D16149"))
                grad.setColorAt(1.0, QColor("#A53D29"))
                bd, fg = QColor("#9C3824"), QColor("#FFFDF9")
            elif active and self._attempts >= n:
                grad.setColorAt(0.0, QColor("#F8D796"))
                grad.setColorAt(0.60, QColor("#E1993F"))
                grad.setColorAt(1.0, QColor("#BF741F"))
                bd, fg = QColor("#B06719"), QColor("#FFFDF9")
            elif active:
                grad.setColorAt(0.0, QColor("#ADEAC8"))
                grad.setColorAt(0.50, QColor("#43A37C"))
                grad.setColorAt(1.0, QColor("#256F52"))
                bd, fg = QColor("#2B795A"), QColor("#FFFDF9")
            else:
                grad.setColorAt(0.0, QColor("#FFFFFF"))
                grad.setColorAt(0.72, QColor("#EDF7F5"))
                grad.setColorAt(1.0, QColor("#D6EAE6"))
                bd, fg = QColor("#BDD8D2"), QColor("#537065")

            p.setPen(QPen(bd, 1.5))
            p.setBrush(grad)
            p.drawPath(drop)

            # Glossy translucent specular highlight droplet inside top-left + bottom caustic refraction (费纸张 step ⑤)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 152 if active else 196))
            p.drawEllipse(QRectF(cx - rx * 0.44, cy - ry * 0.28, rx * 0.30, ry * 0.38))
            if active:
                caustic = QRadialGradient(cx + rx * 0.14, cy + ry * 0.44, rx * 0.72)
                caustic.setColorAt(0.0, QColor(220, 255, 240, 92 if not self._retry_lock else 62))
                caustic.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(caustic)
                p.drawEllipse(QRectF(cx - rx * 0.42, cy + ry * 0.26, rx * 0.88, ry * 0.36))

            # Crisp label inside teardrop
            p.setFont(font)
            p.setPen(fg)
            p.drawText(QRectF(cx - rx, cy - 6, rx * 2, 30), Qt.AlignmentFlag.AlignCenter, f"第{i + 1}次")
        p.end()
