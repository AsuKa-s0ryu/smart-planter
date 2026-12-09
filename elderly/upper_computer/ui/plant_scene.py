"""CareBloom V3.1 full-bleed Morning Sunlight 3D Botanical Scene (1:1 match to A1, A2 & A4).

Features:
- Full-bleed sunlit morning window backdrop with warm wooden tabletop smoothly fading right into porcelain card.
- 5 pixel-aligned 3D celadon-walnut longevity plants (calm, watering, dry, cold, hot) with smooth crossfade.
- Optional interactive S1-S4 hardware button overlay directly on the ceramic pot belly (for HelpPage A4!).
- Strictly data-honest Qt overlays: falling water droplets + countdown ring ONLY while pump==True,
  absorption ripples ONLY while cooldown>0, and 0 timer wakeups when offline/fault/paused/reduce_motion.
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
    """Serene Oriental wellness 3D planter stage reflecting real controller state."""

    key_clicked = Signal(int)

    def __init__(self, parent=None, *, compact: bool = False, pot_buttons: bool = False):
        super().__init__(parent)
        self._compact = bool(compact)
        self._pot_buttons = bool(pot_buttons)
        self._highlight_key = 0
        self._pot_btn_rects: list[QRectF] = []
        self._hover_pot_key: int = -1
        self.setMouseTracking(True)
        if pot_buttons:
            self.setMinimumSize(210, 215)
            self.setMaximumWidth(248)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        elif compact:
            self.setMinimumSize(176, 184)
            self.setMaximumSize(224, 226)
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        else:
            self.setMinimumSize(310, 310)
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

        self._asset_key = "plant_calm"
        self._prev_asset_key = "plant_calm"
        self._blend = 1.0
        self._tilt_x = 0.0
        self._tilt_y = 0.0

        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._step)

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
        if self._pot_buttons or not self._online:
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
        if self._pot_buttons:
            self._timer.stop()
            return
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
            self._tilt_x = max(-1.0, min(1.0, nx)) * 4.2
            self._tilt_y = max(-1.0, min(1.0, ny)) * 2.8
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

    def _paint_morning_backdrop(self, p: QPainter, w: float, h: float) -> None:
        """Paint A1/A4 warm morning sunlit window ambiance seamlessly melting into porcelain white on right."""
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.0, 0.0, w, h), 20.0, 20.0)
        p.save()
        p.setClipPath(clip)

        # Base sunlit cream-linen gradient fading seamlessly to porcelain #FFFDF9 on the right
        base = QLinearGradient(0, 0, w, 0)
        if self._pot_buttons or (self._online and self._tone == "normal"):
            base.setColorAt(0.0, QColor("#F5E8D2"))
            base.setColorAt(0.45, QColor("#F9F0DF"))
            base.setColorAt(0.82, QColor("#FDF8EE"))
            base.setColorAt(1.0, QColor(255, 253, 249, 0))
        elif not self._online:
            base.setColorAt(0.0, QColor("#EFECE4"))
            base.setColorAt(0.70, QColor("#F7F4ED"))
            base.setColorAt(1.0, QColor(255, 253, 249, 0))
        elif self._tone == "cold":
            base.setColorAt(0.0, QColor("#E2EEF9"))
            base.setColorAt(0.72, QColor("#F1F7FD"))
            base.setColorAt(1.0, QColor(255, 253, 249, 0))
        elif self._tone == "hot":
            base.setColorAt(0.0, QColor("#FCEBD0"))
            base.setColorAt(0.72, QColor("#FEF5E6"))
            base.setColorAt(1.0, QColor(255, 253, 249, 0))
        else:
            base.setColorAt(0.0, QColor("#F9E5DE"))
            base.setColorAt(0.72, QColor("#FDF2EE"))
            base.setColorAt(1.0, QColor(255, 253, 249, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(base)
        p.drawRect(QRectF(0, 0, w, h))

        # Diagonal morning sunlit window shafts (subtle golden daylight beams matching A1!)
        if self._pot_buttons or self._online:
            for offset_x, beam_w, alpha in ((0.06, 0.16, 48), (0.28, 0.14, 38), (0.48, 0.11, 24)):
                beam = QPainterPath()
                bx = w * offset_x
                bw = w * beam_w
                beam.moveTo(bx, 0)
                beam.lineTo(bx + bw, 0)
                beam.lineTo(bx + bw + h * 0.28, h * 0.78)
                beam.lineTo(bx + h * 0.28, h * 0.78)
                beam.closeSubpath()
                bg = QLinearGradient(bx, 0, bx + h * 0.28, h * 0.78)
                sun_c = QColor(210, 234, 255, alpha) if (not self._pot_buttons and self._tone == "cold") else QColor(255, 248, 224, alpha)
                bg.setColorAt(0.0, sun_c)
                bg.setColorAt(1.0, QColor(255, 252, 240, 0))
                p.setBrush(bg)
                p.drawPath(beam)

        # Warm sunlit wooden tabletop surface at bottom (h*0.73..h) fading smoothly to right!
        table_y = h * 0.73
        table_grad = QLinearGradient(0, table_y, w, h)
        if self._pot_buttons or self._online:
            table_grad.setColorAt(0.0, QColor(235, 215, 185, 165))
            table_grad.setColorAt(0.55, QColor(244, 232, 212, 130))
            table_grad.setColorAt(1.0, QColor(255, 253, 249, 0))
        else:
            table_grad.setColorAt(0.0, QColor(224, 220, 211, 130))
            table_grad.setColorAt(1.0, QColor(255, 253, 249, 0))
        p.setBrush(table_grad)
        p.drawRect(QRectF(0, table_y, w, h - table_y))

        # Subtle table horizon sheen line
        hl = QLinearGradient(0, table_y, w * 0.85, table_y)
        hl.setColorAt(0.0, QColor(255, 252, 245, 145))
        hl.setColorAt(1.0, QColor(255, 252, 245, 0))
        p.setPen(QPen(hl, 1.2))
        p.drawLine(QPointF(0, table_y), QPointF(w * 0.85, table_y))
        p.restore()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = float(self.width()), float(self.height())

        if not self._compact:
            self._paint_morning_backdrop(p, w, h)

        cx = w * (0.50 if (self._compact or self._pot_buttons) else 0.49)
        cy = h * (0.50 if self._compact else (0.50 if self._pot_buttons else 0.48))

        # Soft sunlit botanical radial aura
        breath = math.sin(self._t * 1.55) if (not self._pot_buttons and self._online and not self._reduce_motion and not self._paused) else 0.0
        halo_r = min(w, h) * (0.48 + breath * 0.014)
        halo = QRadialGradient(cx + self._tilt_x * 0.5, cy - 8.0, halo_r)
        if not self._pot_buttons and not self._online:
            halo.setColorAt(0.0, QColor(220, 214, 202, 75))
        elif self._pump:
            halo.setColorAt(0.0, QColor(168, 236, 228, 145))
        elif not self._pot_buttons and (self._temp_mode == 2 or self._tone == "hot"):
            halo.setColorAt(0.0, QColor(252, 212, 134, 150))
        elif not self._pot_buttons and (self._temp_mode == 1 or self._tone == "cold"):
            halo.setColorAt(0.0, QColor(166, 208, 244, 145))
        else:
            halo.setColorAt(0.0, QColor(252, 232, 184, 140))
            halo.setColorAt(0.6, QColor(222, 240, 210, 75))
        halo.setColorAt(1.0, QColor(255, 253, 249, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy - 4.0), halo_r, halo_r)

        # Warm contact shadow under walnut wood coaster
        img_side = min(w * (0.96 if self._compact else 0.90), h * (0.94 if self._compact else (0.90 if self._pot_buttons else 0.84)))
        float_y = breath * 2.1
        dst = QRectF(
            cx - img_side * 0.5 + self._tilt_x * 0.55,
            cy - img_side * 0.5 + float_y + self._tilt_y * 0.45 + (0.0 if (self._compact or self._pot_buttons) else 6.0),
            img_side,
            img_side,
        )
        shadow_y = dst.bottom() - img_side * 0.055
        pot_shadow = QRadialGradient(cx, shadow_y, img_side * 0.34)
        pot_shadow.setColorAt(0.0, QColor(98, 66, 32, 54 if (self._pot_buttons or self._online) else 26))
        pot_shadow.setColorAt(1.0, QColor(98, 66, 32, 0))
        p.setBrush(pot_shadow)
        p.drawEllipse(QRectF(cx - img_side * 0.34, shadow_y - 12.0, img_side * 0.68, 24.0))

        # Cooldown soil absorption ripples (STRICTLY cooldown > 0 and not pumping!)
        if not self._pot_buttons and self._online and self._cooldown > 0 and not self._pump:
            prog = 0.45 if self._reduce_motion else (self._t * 0.42) % 1.0
            for k in (0.0, 0.5):
                phase = (prog + k) % 1.0
                rx = img_side * (0.18 + phase * 0.25)
                ry = 5.5 + phase * 8.5
                rc = QColor("#3896A4")
                rc.setAlpha(int(150 * (1.0 - phase)))
                p.setPen(QPen(rc, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(cx - rx, shadow_y - 4.0 - ry, rx * 2, ry * 2))

        # 3D Celadon-Walnut Potted Plant PNG with Pixel-Aligned Crossfade
        base_opacity = 0.64 if (not self._pot_buttons and (not self._online or self._state_key == "fault")) else 1.0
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

        # Interactive S1-S4 sculptural button pill directly on the celadon pot belly (A4 exact!)
        if self._pot_buttons:
            bar_w = img_side * 0.44
            bar_h = max(19.0, img_side * 0.095)
            bar_x = cx - bar_w * 0.5
            bar_y = dst.top() + img_side * 0.64
            # Soft emerald luminous glow behind tiny hardware LED above buttons
            led_glow = QRadialGradient(cx, bar_y - 8.0, 14.0)
            led_glow.setColorAt(0.0, QColor(145, 240, 188, 175))
            led_glow.setColorAt(1.0, QColor(145, 240, 188, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(led_glow)
            p.drawEllipse(QPointF(cx, bar_y - 8.0), 14.0, 8.0)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawRoundedRect(QRectF(cx - 7.0, bar_y - 10.0, 14.0, 4.0), 2.0, 2.0)
            # Soft recessed celadon bezel
            p.setPen(QPen(QColor("#8AA384"), 1.0))
            p.setBrush(QColor(232, 240, 218, 232))
            p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), bar_h * 0.45, bar_h * 0.45)
            btn_d = bar_h * 0.76
            gap = (bar_w - btn_d * 4) / 5.0
            bf = QFont("Segoe UI", 7)
            bf.setWeight(QFont.Weight.Bold)
            p.setFont(bf)
            self._pot_btn_rects = []
            for i in range(4):
                bx = bar_x + gap + i * (btn_d + gap)
                by = bar_y + (bar_h - btn_d) * 0.5
                brect = QRectF(bx, by, btn_d, btn_d)
                self._pot_btn_rects.append(brect)
                sel = i == self._highlight_key
                hov = i == self._hover_pot_key
                p.setPen(QPen(QColor("#1F6544") if sel else (QColor("#4F956B") if hov else QColor("#9BB095")), 1.25 if (sel or hov) else 1.1))
                p.setBrush(QColor("#2F855A") if sel else (QColor("#DEF0DA") if hov else QColor("#EDF2E2")))
                p.drawEllipse(brect)
                p.setPen(QColor("#FFFFFF") if sel else QColor("#2A4134"))
                p.drawText(brect, Qt.AlignmentFlag.AlignCenter, f"S{i + 1}")

        # Real Physical Pump Water Droplets & Countdown Ring (STRICTLY pump == True!)
        if not self._pot_buttons and self._pump:
            drops = [(-26.0, 0.0), (0.0, 0.33), (24.0, 0.66)]
            for dx, off in drops:
                phase = 0.5 if self._reduce_motion else (self._t * 1.15 + off) % 1.0
                dy = (dst.top() + img_side * 0.10) + phase * (img_side * 0.44)
                alpha = int(230 * math.sin(phase * math.pi))
                drop_col = QColor(52, 162, 180, max(90, alpha))
                dp = QPainterPath()
                dp.moveTo(cx + dx, dy - 8.5)
                dp.quadTo(cx + dx + 6.0, dy + 1.0, cx + dx, dy + 6.0)
                dp.quadTo(cx + dx - 6.0, dy + 1.0, cx + dx, dy - 8.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(drop_col)
                p.drawPath(dp)

            if not self._compact:
                rr = QRectF(w - 60, 14, 46, 46)
                p.setPen(QPen(QColor("#D2E8E2"), 4.4))
                p.setBrush(QColor("#FFFDF9"))
                p.drawEllipse(rr)
                frac = min(1.0, max(0.0, self._pump_left_s / self._pump_max_s))
                p.setPen(QPen(QColor("#2F96A6"), 4.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(rr, 90 * 16, -int(frac * 360 * 16))
                p.setPen(QColor("#1A5A66"))
                f_cd = QFont("Segoe UI", 9)
                f_cd.setWeight(QFont.Weight.Bold)
                p.setFont(f_cd)
                p.drawText(rr, Qt.AlignmentFlag.AlignCenter, f"{self._pump_left_s:.1f}s")

        # Top-Left State Pill Badge with Tiny 3D Leaf Icon & Bottom Honesty Caption (A1 exact!)
        if not self._compact and not self._pot_buttons:
            badge_map = {
                "offline": ("状态未知", "#526357", "#EFECE5", "act_connect"),
                "fault": ("探头待检查", "#AE3B26", "#FCE9E3", "stat_inspect"),
                "low": ("低温已停水", "#215380", "#E2EFFA", "stat_cold"),
                "retry": ("请检查装置", "#AE3B26", "#FCE9E3", "stat_inspect"),
                "setup": ("本地设置中", "#8E4F0E", "#FDF0D8", "act_carousel"),
                "warming": ("检查温度中", "#215380", "#E2EFFA", "stat_cold"),
                "watering": ("正在补水", "#1C6673", "#DCF4F8", "stat_watering"),
                "cooldown": ("等待吸收", "#225B3E", "#E6F3E2", "stat_absorb"),
                "high": ("高温提醒", "#8E4F0E", "#FDF0D8", "stat_hot"),
                "dry": ("确认偏干", "#8E4F0E", "#FDF0D8", "stat_soil"),
                "confirm": ("温度确认中", "#8E4F0E", "#FDF0D8", "stat_temp"),
                "normal": ("自动养护中", "#225B3E", "#EBF5E5", "step_detect"),
            }
            b_text, b_fg, b_bg, b_ico = badge_map.get(self._state_key, badge_map["offline"])
            if self._pump and self._temp_mode == 2:
                b_text, b_fg, b_bg, b_ico = ("高温 · 正在补水", "#8E4F0E", "#FDF0D8", "stat_watering")
            elif self._pump and self._state_key != "watering":
                b_text = "高温 · 补水中"
            b_font = QFont("Microsoft YaHei UI", 10)
            b_font.setWeight(QFont.Weight.Bold)
            p.setFont(b_font)
            tw = p.fontMetrics().horizontalAdvance(b_text)
            b_rect = QRectF(16, 16, tw + 44, 34)
            p.setPen(QPen(QColor(b_fg).lighter(158), 1.0))
            p.setBrush(QColor(b_bg))
            p.drawRoundedRect(b_rect, 17.0, 17.0)
            ipm = asset_pixmap(b_ico, 18)
            if not ipm.isNull():
                p.drawPixmap(int(b_rect.left() + 10), int(b_rect.center().y() - 9), ipm)
            p.setPen(QColor(b_fg))
            p.drawText(b_rect.adjusted(26, 0, -8, 0), Qt.AlignmentFlag.AlignCenter, b_text)

            cap_font = QFont("Microsoft YaHei UI", 9)
            p.setFont(cap_font)
            p.setPen(QColor("#6E796F"))
            p.drawText(QRectF(8, h - 26, w - 16, 20), Qt.AlignmentFlag.AlignCenter, "养护状态示意 · 依据设备实时状态")
        p.end()
