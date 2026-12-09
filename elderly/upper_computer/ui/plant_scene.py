"""CareBloom V4.0 Luminous Sunlit Botanical Scene — lush V4 bloom plant, soft aqua-mint sunbeams & clickable pot S1-S4.

Strictly data-honest Qt overlays:
- Uses new glossy V4 longevity bloom plant (v4_plant_bloom.png) on normal/calm/pot-guide states, smoothly
  crossfading to state-specific assets (watering/dry/cold/hot) when real controller status changes.
- Falling water droplets + countdown ring ONLY while pump==True, absorption ripples ONLY while cooldown>0.
- 0 timer wakeups when offline, faulted, low-temp paused, hidden, minimized, or reduce_motion=True.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from ui.assets import asset_pixmap, raw_pixmap


class BotanicalCareScene(QWidget):
    """Joyful sunlit pastel-glass 3D planter stage reflecting real controller state."""

    key_clicked = Signal(int)

    def __init__(self, parent=None, *, compact: bool = False, pot_buttons: bool = False, hero_mode: bool = False):
        super().__init__(parent)
        self._compact = bool(compact)
        self._pot_buttons = bool(pot_buttons)
        self._hero_mode = bool(hero_mode)
        self._highlight_key = 0
        self._pot_btn_rects: list[QRectF] = []
        self._hover_pot_key: int = -1
        self.setMouseTracking(True)

        if pot_buttons:
            self.setMinimumSize(210, 210)
            self.setMaximumWidth(250)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        elif compact:
            self.setMinimumSize(170, 176)
            self.setMaximumSize(224, 224)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        elif hero_mode:
            self.setMinimumSize(250, 196)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        else:
            self.setMinimumSize(280, 260)
            self.setMaximumWidth(520)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._online = False
        self._state_key = "offline"
        self._tone = "offline"
        self._pump = False
        self._pump_left_s = 0.0
        self._pump_max_s = 5.0
        self._cooldown = 0
        self._temp_mode = 0
        self._paused = True
        self._reduce_motion = False

        self._asset_key = self._default_bloom_key()
        self._prev_asset_key = self._asset_key
        self._blend = 1.0
        self._tilt_x = 0.0
        self._tilt_y = 0.0

        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._step)

    @staticmethod
    def _default_bloom_key() -> str:
        return "v4_plant_bloom" if not raw_pixmap("v4_plant_bloom").isNull() else "plant_calm"

    def set_highlight_key(self, idx: int) -> None:
        self._highlight_key = max(0, min(3, int(idx)))
        self.update()

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._t = 0.0
            self._tilt_x = 0.0
            self._tilt_y = 0.0
            self._blend = 1.0
        self._sync_timer()
        self.update()

    def _choose_asset(self) -> str:
        bloom = self._default_bloom_key()
        if self._pot_buttons or not self._online:
            return bloom
        if self._pump:
            return "plant_watering"
        if self._temp_mode == 1 or self._state_key == "low":
            return "plant_cold"
        if self._temp_mode == 2 or self._state_key == "high":
            return "plant_hot"
        if self._state_key == "dry":
            return "plant_dry"
        return bloom

    def set_care_state(
        self,
        *,
        online: bool,
        state_key: str,
        tone: str,
        paused: bool,
        pump: bool = False,
        pump_left_s: float = 0.0,
        pump_max_s: float = 5.0,
        cooldown: int = 0,
        temp_mode: int = 0,
    ) -> None:
        self._online = bool(online)
        self._state_key = state_key if online else "offline"
        self._tone = tone if online else "offline"
        self._paused = bool(paused or not online)
        self._pump = bool(online and pump)
        self._pump_left_s = float(pump_left_s) if self._pump else 0.0
        self._pump_max_s = max(1.0, float(pump_max_s))
        self._cooldown = int(cooldown) if online else 0
        self._temp_mode = int(temp_mode) if online else 0

        target = self._choose_asset()
        if target != self._asset_key:
            self._prev_asset_key = self._asset_key
            self._asset_key = target
            self._blend = 1.0 if (self._reduce_motion or not self._online or self._paused) else 0.35

        if not self._online or self._state_key in ("fault", "offline", "low", "retry", "setup"):
            self._t = 0.0
            self._blend = 1.0
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        if self._pot_buttons:
            self._timer.stop()
            return
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        active_scene = self._online and (
            self._pump or self._state_key in ("normal", "dry", "cooldown", "high", "confirm")
        )
        should_run = visible and (active_scene or self._blend < 1.0) and not self._reduce_motion
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _step(self) -> None:
        self._t = (self._t + 0.05) % 60.0
        if self._blend < 1.0:
            self._blend = min(1.0, self._blend + 0.16)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._pot_buttons:
            hit = -1
            pt = event.position()
            for i, r in enumerate(self._pot_btn_rects):
                if r.adjusted(-3, -4, 3, 4).contains(pt):
                    hit = i
                    break
            if hit != self._hover_pot_key:
                self._hover_pot_key = hit
                self.setCursor(Qt.CursorShape.PointingHandCursor if hit >= 0 else Qt.CursorShape.ArrowCursor)
                self.update()
        elif not self._reduce_motion and self._online and not self._paused and self.width() > 0 and self.height() > 0:
            nx = (event.position().x() / self.width() - 0.5) * 2.0
            ny = (event.position().y() / self.height() - 0.5) * 2.0
            self._tilt_x = max(-1.0, min(1.0, nx)) * 4.5
            self._tilt_y = max(-1.0, min(1.0, ny)) * 3.0
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._pot_buttons and event.button() == Qt.MouseButton.LeftButton:
            pt = event.position()
            for i, r in enumerate(self._pot_btn_rects):
                if r.adjusted(-3, -4, 3, 4).contains(pt):
                    self.key_clicked.emit(i)
                    break
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event) -> None:
        self._tilt_x = 0.0
        self._tilt_y = 0.0
        if self._pot_buttons and self._hover_pot_key != -1:
            self._hover_pot_key = -1
            self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _paint_garden_sunbeams(self, p: QPainter, w: float, h: float) -> None:
        """Luminous V4-1 sunlit spring-sky garden beams (#CFFFBD -> #B9DFFF) inside Hero 1 & Pot Guide."""
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.0, 0.0, w, h), 20.0, 20.0)
        p.save()
        p.setClipPath(clip)

        # Diagonal morning sunlit shafts from top-right (exact V4-1!)
        if self._pot_buttons or self._online:
            for offset_x, beam_w, alpha in ((0.64, 0.16, 78), (0.80, 0.14, 62), (0.42, 0.12, 42)):
                beam = QPainterPath()
                bx = w * offset_x
                bw = w * beam_w
                beam.moveTo(bx, 0)
                beam.lineTo(bx + bw, 0)
                beam.lineTo(bx + bw - h * 0.42, h * 0.85)
                beam.lineTo(bx - h * 0.42, h * 0.85)
                beam.closeSubpath()
                bg = QLinearGradient(bx, 0, bx - h * 0.42, h * 0.85)
                sun_c = QColor(200, 232, 255, alpha) if (not self._pot_buttons and self._tone == "cold") else QColor(255, 255, 238, alpha)
                bg.setColorAt(0.0, sun_c)
                bg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(bg)
                p.drawPath(beam)

            # Soft sunlit foliage bokeh orb on top-left corner (matching V4-1!)
            bokeh = QRadialGradient(w * 0.12, h * 0.18, min(w, h) * 0.36)
            bokeh.setColorAt(0.0, QColor(207, 255, 189, 120))
            bokeh.setColorAt(1.0, QColor(207, 255, 189, 0))
            p.setBrush(bokeh)
            p.drawEllipse(QPointF(w * 0.12, h * 0.18), min(w, h) * 0.36, min(w, h) * 0.36)
        p.restore()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = float(self.width()), float(self.height())

        if not self._compact:
            self._paint_garden_sunbeams(p, w, h)

        cx = w * 0.50
        cy = h * (0.48 if self._hero_mode else 0.50)

        breath = math.sin(self._t * 1.55) if (not self._pot_buttons and self._online and not self._reduce_motion and not self._paused) else 0.0
        halo_r = min(w, h) * (0.48 + breath * 0.015)
        halo = QRadialGradient(cx + self._tilt_x * 0.5, cy - 6.0, halo_r)
        if not self._pot_buttons and not self._online:
            halo.setColorAt(0.0, QColor(215, 230, 228, 90))
        elif self._pump:
            halo.setColorAt(0.0, QColor(172, 255, 241, 175))
        elif not self._pot_buttons and (self._temp_mode == 2 or self._tone == "hot"):
            halo.setColorAt(0.0, QColor(255, 222, 188, 165))
        elif not self._pot_buttons and (self._temp_mode == 1 or self._tone == "cold"):
            halo.setColorAt(0.0, QColor(185, 223, 255, 170))
        else:
            halo.setColorAt(0.0, QColor(255, 255, 224, 155))
            halo.setColorAt(0.6, QColor(172, 255, 241, 75))
        halo.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy - 4.0), halo_r, halo_r)

        img_side = min(w * (0.94 if self._compact else 0.94), h * (0.94 if self._compact else (0.98 if self._hero_mode else 0.88)))
        float_y = breath * 2.2
        dst = QRectF(
            cx - img_side * 0.5 + self._tilt_x * 0.55,
            cy - img_side * 0.5 + float_y + self._tilt_y * 0.45,
            img_side,
            img_side,
        )
        shadow_y = dst.bottom() - img_side * 0.055
        pot_shadow = QRadialGradient(cx, shadow_y, img_side * 0.34)
        pot_shadow.setColorAt(0.0, QColor(42, 92, 82, 48 if (self._pot_buttons or self._online) else 24))
        pot_shadow.setColorAt(1.0, QColor(42, 92, 82, 0))
        p.setBrush(pot_shadow)
        p.drawEllipse(QRectF(cx - img_side * 0.34, shadow_y - 10.0, img_side * 0.68, 20.0))

        # Cooldown soil absorption ripples (STRICTLY cooldown > 0 and not pumping!)
        if not self._pot_buttons and self._online and self._cooldown > 0 and not self._pump:
            prog = 0.45 if self._reduce_motion else (self._t * 0.42) % 1.0
            for k in (0.0, 0.5):
                phase = (prog + k) % 1.0
                rx = img_side * (0.18 + phase * 0.25)
                ry = 5.0 + phase * 8.0
                rc = QColor("#24C6C8")
                rc.setAlpha(int(160 * (1.0 - phase)))
                p.setPen(QPen(rc, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(cx - rx, shadow_y - 3.0 - ry, rx * 2, ry * 2))

        base_opacity = 0.66 if (not self._pot_buttons and (not self._online or self._state_key == "fault")) else 1.0
        if self._blend < 1.0 and self._prev_asset_key != self._asset_key:
            prev_pm = raw_pixmap(self._prev_asset_key)
            if not prev_pm.isNull():
                p.save()
                p.setOpacity(base_opacity * (1.0 - self._blend))
                p.drawPixmap(dst, prev_pm, QRectF(prev_pm.rect()))
                p.restore()
        cur_pm = raw_pixmap(self._asset_key)
        if not cur_pm.isNull():
            p.save()
            p.setOpacity(base_opacity * (self._blend if self._blend < 1.0 else 1.0))
            p.drawPixmap(dst, cur_pm, QRectF(cur_pm.rect()))
            p.restore()

        # Interactive S1-S4 sculptural button pill directly on the mint-celadon pot belly (HelpPage!)
        if self._pot_buttons:
            bar_w = img_side * 0.44
            bar_h = max(19.0, img_side * 0.095)
            bar_x = cx - bar_w * 0.5
            bar_y = dst.top() + img_side * 0.66
            led_glow = QRadialGradient(cx, bar_y - 8.0, 14.0)
            led_glow.setColorAt(0.0, QColor(110, 250, 198, 195))
            led_glow.setColorAt(1.0, QColor(110, 250, 198, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(led_glow)
            p.drawEllipse(QPointF(cx, bar_y - 8.0), 14.0, 8.0)
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawRoundedRect(QRectF(cx - 7.0, bar_y - 10.0, 14.0, 4.0), 2.0, 2.0)

            p.setPen(QPen(QColor("#7BD4BE"), 1.0))
            p.setBrush(QColor(238, 255, 248, 232))
            p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_h * 0.45, bar_h * 0.45)
            btn_d = bar_h * 0.76
            gap = (bar_w - btn_d * 4) / 5.0
            bf = QFont("Segoe UI", 7, QFont.Weight.Bold)
            p.setFont(bf)
            self._pot_btn_rects = []
            for i in range(4):
                bx = bar_x + gap + i * (btn_d + gap)
                by = bar_y + (bar_h - btn_d) * 0.5
                brect = QRectF(bx, by, btn_d, btn_d)
                self._pot_btn_rects.append(brect)
                sel = i == self._highlight_key
                hov = i == self._hover_pot_key
                p.setPen(QPen(QColor("#0F9E62") if sel else (QColor("#24C498") if hov else QColor("#8BCBC0")), 1.25 if (sel or hov) else 1.0))
                p.setBrush(QColor("#11B472") if sel else (QColor("#D4FAEC") if hov else QColor("#F2FFFA")))
                p.drawEllipse(brect)
                p.setPen(QColor("#FFFFFF") if sel else QColor("#184035"))
                p.drawText(brect, Qt.AlignmentFlag.AlignCenter, f"S{i + 1}")

        # Real Physical Pump Water Droplets & Countdown Ring (STRICTLY pump == True!)
        if not self._pot_buttons and self._pump:
            drops = [(-24.0, 0.0), (0.0, 0.33), (22.0, 0.66)]
            for dx, off in drops:
                phase = 0.5 if self._reduce_motion else (self._t * 1.15 + off) % 1.0
                dy = (dst.top() + img_side * 0.08) + phase * (img_side * 0.42)
                alpha = int(235 * math.sin(phase * math.pi))
                drop_col = QColor(42, 212, 224, max(95, alpha))
                dp = QPainterPath()
                dp.moveTo(cx + dx, dy - 8.0)
                dp.quadTo(cx + dx + 5.8, dy + 1.0, cx + dx, dy + 5.8)
                dp.quadTo(cx + dx - 5.8, dy + 1.0, cx + dx, dy - 8.0)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(drop_col)
                p.drawPath(dp)

            if not self._compact:
                rr = QRectF(w - 58, 12, 44, 44)
                p.setPen(QPen(QColor("#C8F7F2"), 4.2))
                p.setBrush(QColor(255, 255, 255, 236))
                p.drawEllipse(rr)
                frac = min(1.0, max(0.0, self._pump_left_s / self._pump_max_s))
                p.setPen(QPen(QColor("#1AC8C4"), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(rr, 90 * 16, -int(frac * 360 * 16))
                p.setPen(QColor("#0D5A62"))
                p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                p.drawText(rr, Qt.AlignmentFlag.AlignCenter, f"{self._pump_left_s:.1f}s")
        p.end()
