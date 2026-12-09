"""CareBloom V3.0 3D celadon-walnut botanical care scene strictly bound to real Elderly 0x21 state.

Uses 5 pixel-aligned 3D botanical illustrations (calm, watering, dry, cold, hot) with smooth crossfade,
gentle breathing motion, subtle pointer parallax (scrolltide/supahero feel), and live Qt overlays:
- Falling translucent water droplets & countdown arc ONLY while physical `pump` is True.
- Concentric soil absorption ripples ONLY while `cooldown > 0` and not pumping.
- High-temperature warm sunlight preserves droplets if `pump` is simultaneously running.
- Zero timer wakeups when offline, faulted, protected/paused, hidden, minimized, or reduce_motion=True.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from ui.assets import raw_pixmap


class BotanicalCareScene(QWidget):
    """Serene Oriental wellness 3D planter canvas reflecting real controller state."""

    def __init__(self, parent=None, *, compact: bool = False):
        super().__init__(parent)
        self._compact = bool(compact)
        self.setMouseTracking(True)
        if compact:
            self.setMinimumSize(148, 152)
            self.setMaximumSize(185, 185)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        else:
            self.setMinimumSize(252, 240)
            self.setMaximumWidth(346)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.setFixedHeight(272)

        self._online = False
        self._state_key = "offline"
        self._tone = "offline"
        self._pump = False
        self._pump_left_s = 0.0
        self._pump_max_s = 5.0
        self._cooldown = 0
        self._temp_mode = 0  # 0=normal, 1=low, 2=high
        self._paused = True
        self._reduce_motion = False

        self._asset_key = "plant_calm"
        self._prev_asset_key = "plant_calm"
        self._blend = 1.0
        self._tilt_x = 0.0
        self._tilt_y = 0.0

        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # Gentle 20 fps ONLY while active calm motion is needed
        self._timer.timeout.connect(self._step)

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
        if not self._online:
            return "plant_calm"
        if self._pump:
            return "plant_watering"
        if self._temp_mode == 1 or self._state_key == "low":
            return "plant_cold"
        if self._temp_mode == 2 or self._state_key == "high":
            return "plant_hot"
        if self._state_key == "dry":
            return "plant_dry"
        return "plant_calm"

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
        visible = self.isVisible() and not self.window().isMinimized()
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
            self._blend = min(1.0, self._blend + 0.14)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if not self._reduce_motion and self._online and not self._paused and self.width() > 0 and self.height() > 0:
            nx = (event.position().x() / self.width() - 0.5) * 2.0
            ny = (event.position().y() / self.height() - 0.5) * 2.0
            self._tilt_x = max(-1.0, min(1.0, nx)) * 3.8
            self._tilt_y = max(-1.0, min(1.0, ny)) * 2.6
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._tilt_x = 0.0
        self._tilt_y = 0.0
        self.update()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = float(self.width()), float(self.height())

        # ---- 1. Warm Sunlit Tea-Courtyard Stage Backdrop (skip outer frame in compact mode) ----
        if not self._compact:
            bg_grad = QLinearGradient(0, 0, w, h)
            if not self._online:
                bg_grad.setColorAt(0.0, QColor("#F5F1E9"))
                bg_grad.setColorAt(1.0, QColor("#EDE7DC"))
                bd_col = QColor("#DDD6C8")
            elif self._tone == "cold":
                bg_grad.setColorAt(0.0, QColor("#EEF5FC"))
                bg_grad.setColorAt(1.0, QColor("#E2EEF9"))
                bd_col = QColor("#C1D6EA")
            elif self._tone == "hot":
                bg_grad.setColorAt(0.0, QColor("#FFF7E6"))
                bg_grad.setColorAt(1.0, QColor("#FCECD0"))
                bd_col = QColor("#E8CA97")
            elif self._tone == "fault":
                bg_grad.setColorAt(0.0, QColor("#FEF2EE"))
                bg_grad.setColorAt(1.0, QColor("#FAE4DC"))
                bd_col = QColor("#E1ABA0")
            else:
                bg_grad.setColorAt(0.0, QColor("#FDF7EA"))
                bg_grad.setColorAt(0.55, QColor("#F8F3E6"))
                bg_grad.setColorAt(1.0, QColor("#EEF4E7"))
                bd_col = QColor("#E3DAC8")

            p.setPen(QPen(bd_col, 1.15))
            p.setBrush(bg_grad)
            p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 18.0, 18.0)

        cx = w * 0.50
        cy = h * (0.50 if self._compact else 0.51)

        # Gentle sunlit radial halo matching A1 morning window warmth
        breath = math.sin(self._t * 1.55) if (self._online and not self._reduce_motion and not self._paused) else 0.0
        halo_r = min(w, h) * (0.48 + breath * 0.014)
        halo = QRadialGradient(cx + self._tilt_x * 0.5, cy - 8.0, halo_r)
        if not self._online:
            halo.setColorAt(0.0, QColor(218, 212, 200, 80))
        elif self._pump:
            halo.setColorAt(0.0, QColor(168, 232, 224, 150))
            halo.setColorAt(0.65, QColor(216, 244, 230, 80))
        elif self._temp_mode == 2 or self._tone == "hot":
            halo.setColorAt(0.0, QColor(250, 208, 128, 150))
        elif self._temp_mode == 1 or self._tone == "cold":
            halo.setColorAt(0.0, QColor(166, 206, 240, 145))
        else:
            halo.setColorAt(0.0, QColor(248, 224, 174, 145))
            halo.setColorAt(0.6, QColor(214, 236, 204, 85))
        halo.setColorAt(1.0, QColor(255, 253, 249, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy - 4.0), halo_r, halo_r)

        # Warm table contact ellipse kissing bottom of walnut coaster
        shadow_y = h * (0.86 if self._compact else 0.81)
        pot_shadow = QRadialGradient(cx, shadow_y, w * 0.30)
        pot_shadow.setColorAt(0.0, QColor(102, 72, 38, 42 if self._online else 24))
        pot_shadow.setColorAt(1.0, QColor(102, 72, 38, 0))
        p.setBrush(pot_shadow)
        p.drawEllipse(QRectF(cx - w * 0.31, shadow_y - 11.0, w * 0.62, 22.0))

        # ---- 2. Cooldown Absorption Ripples (STRICTLY bound to cooldown > 0 and not pumping!) ----
        if self._online and self._cooldown > 0 and not self._pump:
            prog = 0.45 if self._reduce_motion else (self._t * 0.42) % 1.0
            for k in (0.0, 0.5):
                phase = (prog + k) % 1.0
                rx = (w * 0.16) + phase * (w * 0.24)
                ry = 5.0 + phase * 8.0
                rc = QColor("#3E929E")
                rc.setAlpha(int(145 * (1.0 - phase)))
                p.setPen(QPen(rc, 2.0))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(cx - rx, shadow_y - 4.0 - ry, rx * 2, ry * 2))

        # ---- 3. 3D Celadon-Walnut Potted Plant PNG with Pixel-Aligned Crossfade ----
        float_y = breath * 2.1
        img_side = min(w * (0.94 if self._compact else 0.82), h * (0.92 if self._compact else 0.78))
        dst = QRectF(
            cx - img_side * 0.5 + self._tilt_x * 0.55,
            cy - img_side * 0.5 + float_y + self._tilt_y * 0.45 + (0.0 if self._compact else 4.0),
            img_side,
            img_side,
        )

        base_opacity = 0.62 if (not self._online or self._state_key == "fault") else 1.0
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

        # ---- 4. Real Physical Pump Water Droplets & Countdown Ring (STRICTLY pump == True!) ----
        if self._pump:
            drops = [(-22.0, 0.0), (0.0, 0.33), (20.0, 0.66)]
            for dx, off in drops:
                phase = 0.5 if self._reduce_motion else (self._t * 1.15 + off) % 1.0
                dy = (dst.top() + img_side * 0.12) + phase * (img_side * 0.42)
                alpha = int(225 * math.sin(phase * math.pi))
                drop_col = QColor(56, 156, 174, max(85, alpha))
                dp = QPainterPath()
                dp.moveTo(cx + dx, dy - 7.5)
                dp.quadTo(cx + dx + 5.5, dy + 1.0, cx + dx, dy + 5.5)
                dp.quadTo(cx + dx - 5.5, dy + 1.0, cx + dx, dy - 7.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(drop_col)
                p.drawPath(dp)

            if not self._compact:
                rr = QRectF(w - 56, 10, 44, 44)
                p.setPen(QPen(QColor("#D2E6DF"), 4.2))
                p.setBrush(QColor("#FFFDF9"))
                p.drawEllipse(rr)
                frac = min(1.0, max(0.0, self._pump_left_s / self._pump_max_s))
                p.setPen(QPen(QColor("#328E9C"), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(rr, 90 * 16, -int(frac * 360 * 16))
                p.setPen(QColor("#1D5964"))
                f_cd = QFont("Segoe UI", 9)
                f_cd.setWeight(QFont.Weight.Bold)
                p.setFont(f_cd)
                p.drawText(rr, Qt.AlignmentFlag.AlignCenter, f"{self._pump_left_s:.1f}s")

        # ---- 5. Top-Left State Pill Badge & Bottom Honesty Caption (full mode only) ----
        if not self._compact:
            badge_map = {
                "offline": ("状态未知", "#526357", "#EBE7DF"),
                "fault": ("探头待检查", "#A83A26", "#FCE8E2"),
                "low": ("低温已停水", "#215380", "#E0EEF9"),
                "retry": ("请检查装置", "#A83A26", "#FCE8E2"),
                "setup": ("本地设置中", "#8E4F0E", "#FDF0D8"),
                "warming": ("检查温度中", "#215380", "#E0EEF9"),
                "watering": ("正在补水", "#1E6673", "#DCF2F5"),
                "cooldown": ("等待吸收", "#235A40", "#E2F1DF"),
                "high": ("高温提醒", "#8E4F0E", "#FDF0D8"),
                "dry": ("确认偏干", "#8E4F0E", "#FDF0D8"),
                "confirm": ("温度确认中", "#8E4F0E", "#FDF0D8"),
                "normal": ("自动养护中", "#235A40", "#E5F2E1"),
            }
            b_text, b_fg, b_bg = badge_map.get(self._state_key, badge_map["offline"])
            if self._pump and self._temp_mode == 2:
                b_text, b_fg, b_bg = ("高温 · 正在补水", "#8E4F0E", "#FDF0D8")
            elif self._pump and self._state_key != "watering":
                b_text = "高温 · 补水中"
            p.setPen(QPen(QColor(b_fg).lighter(150), 1.0))
            p.setBrush(QColor(b_bg))
            b_font = QFont("Microsoft YaHei UI", 10)
            b_font.setWeight(QFont.Weight.Bold)
            p.setFont(b_font)
            tw = p.fontMetrics().horizontalAdvance(b_text)
            b_rect = QRectF(12, 12, tw + 22, 28)
            p.drawRoundedRect(b_rect, 14.0, 14.0)
            p.setPen(QColor(b_fg))
            p.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, b_text)

            cap_font = QFont("Microsoft YaHei UI", 9)
            p.setFont(cap_font)
            p.setPen(QColor("#6E7D72"))
            p.drawText(QRectF(8, h - 24, w - 16, 18), Qt.AlignmentFlag.AlignCenter, "养护状态示意 · 依据设备实时状态")
        p.end()
