"""CareBloom original gentle 2D vector botanical care scene strictly bound to real Elderly 0x21 state."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget


class BotanicalCareScene(QWidget):
    """Serene, elder-friendly 2D vector planter illustration reflecting real controller state.

    Truthfulness & accessibility rules:
    - Water drops & countdown arc appear ONLY while physical `pump` is True and stream is live.
    - High-temperature warm glow preserves water drops if `pump` is simultaneously running.
    - Retry limit shows '请检查装置' badge, NEVER draws an empty water tank.
    - Never claims camera monitoring or plant growth measurement.
    - Zero timer wakeups when offline, faulted, protected/paused, hidden, minimized, or reduce_motion=True.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(210, 184)
        self.setMaximumWidth(260)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(192)

        self._online = False
        self._state_key = 'offline'
        self._tone = 'offline'
        self._pump = False
        self._pump_left_s = 0.0
        self._pump_max_s = 5.0
        self._cooldown = 0
        self._temp_mode = 0  # 0=normal, 1=low, 2=high
        self._paused = True
        self._reduce_motion = False

        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # Gentle 20 fps ONLY while active calm motion is needed
        self._timer.timeout.connect(self._step)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._t = 0.0
        self._sync_timer()
        self.update()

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
        self._state_key = state_key if online else 'offline'
        self._tone = tone if online else 'offline'
        self._paused = bool(paused or not online)
        self._pump = bool(online and pump)
        self._pump_left_s = float(pump_left_s) if self._pump else 0.0
        self._pump_max_s = max(1.0, float(pump_max_s))
        self._cooldown = int(cooldown) if online else 0
        self._temp_mode = int(temp_mode) if online else 0
        if not self._online or self._state_key in ('fault', 'offline', 'low', 'retry', 'setup'):
            self._t = 0.0
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        visible = self.isVisible() and not self.window().isMinimized()
        active_scene = self._online and (
            self._pump or self._state_key in ('normal', 'dry', 'cooldown', 'high', 'confirm')
        )
        should_run = visible and active_scene and not self._reduce_motion
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _step(self) -> None:
        self._t = (self._t + 0.05) % 60.0
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())

        # Soft rounded frame background matched to state atmosphere
        bg_map = {
            'normal': '#EDF5E7',
            'cold': '#E8F0F9',
            'hot': '#FDF2DE',
            'fault': '#FBECE8',
            'offline': '#EFEFE9',
        }
        bd_map = {
            'normal': '#C5DAC0',
            'cold': '#B4CBE4',
            'hot': '#E4C38F',
            'fault': '#DBA093',
            'offline': '#D2D5CE',
        }
        p.setPen(QPen(QColor(bd_map.get(self._tone, '#D2D5CE')), 1.2))
        p.setBrush(QColor(bg_map.get(self._tone, '#EFEFE9')))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14.0, 14.0)

        cx = w * 0.50
        pot_top = h * 0.57
        pot_bot = h * 0.82
        pot_w = min(98.0, w * 0.48)

        # Gentle atmospheric halo (warm sun for normal/high, cool mist for low)
        if self._online and self._tone in ('normal', 'hot', 'cold'):
            rad = QRadialGradient(cx, pot_top - 34, 72)
            if self._temp_mode == 2 or self._tone == 'hot':
                rad.setColorAt(0.0, QColor(248, 200, 122, 95))
                rad.setColorAt(1.0, QColor(248, 200, 122, 0))
            elif self._temp_mode == 1 or self._tone == 'cold':
                rad.setColorAt(0.0, QColor(156, 196, 232, 90))
                rad.setColorAt(1.0, QColor(156, 196, 232, 0))
            else:
                rad.setColorAt(0.0, QColor(200, 228, 192, 95))
                rad.setColorAt(1.0, QColor(200, 228, 192, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rad)
            p.drawEllipse(QRectF(cx - 72, pot_top - 106, 144, 144))

        # Ultra-gentle low-frequency breathing sway (<= 2.6px, 0.25 Hz) ONLY in calm active states
        sway = 0.0
        if self._online and not self._reduce_motion and not self._paused:
            sway = math.sin(self._t * 1.55) * 2.4

        # ---- 1. Botanical Leaves & Stem ----
        if not self._online or self._state_key in ('fault', 'offline'):
            c_dark, c_mid, c_light = QColor('#849188'), QColor('#9BA69E'), QColor('#B4BDB6')
        elif self._temp_mode == 1:
            c_dark, c_mid, c_light = QColor('#466C7E'), QColor('#648DA1'), QColor('#85ABC0')
        elif self._state_key == 'dry':
            c_dark, c_mid, c_light = QColor('#587B49'), QColor('#73965E'), QColor('#91B079')
        else:
            c_dark, c_mid, c_light = QColor('#2E6146'), QColor('#437F5C'), QColor('#68A27A')

        # Main curved stem
        stem = QPainterPath()
        stem.moveTo(cx, pot_top + 4)
        stem.quadTo(cx + sway * 0.4, pot_top - 26, cx + sway, pot_top - 52)
        p.setPen(QPen(c_dark, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(stem)

        def draw_leaf(bx: float, by: float, tx: float, ty: float, arch: float, fill: QColor) -> None:
            path = QPainterPath()
            path.moveTo(bx, by)
            mx, my = (bx + tx) / 2.0, (by + ty) / 2.0
            path.quadTo(mx, my - arch, tx, ty)
            path.quadTo(mx, my + arch * 0.72, bx, by)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawPath(path)
            # Subtle midrib vein
            p.setPen(QPen(fill.lighter(128), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(bx, by), QPointF((bx + tx * 2) / 3.0, (by + ty * 2) / 3.0))

        draw_leaf(cx + sway * 0.25, pot_top - 10, cx - 34 + sway * 0.7, pot_top - 32, 16, c_dark)
        draw_leaf(cx + sway * 0.25, pot_top - 12, cx + 35 + sway * 0.7, pot_top - 36, 16, c_mid)
        draw_leaf(cx + sway * 0.65, pot_top - 28, cx - 26 + sway * 1.0, pot_top - 58, 15, c_mid)
        draw_leaf(cx + sway * 0.65, pot_top - 30, cx + 27 + sway * 1.0, pot_top - 60, 15, c_light)
        draw_leaf(cx + sway * 0.9, pot_top - 42, cx + 2 + sway * 1.15, pot_top - 78, 13, c_light)

        # ---- 2. Wooden Coaster Tray & Warm Ceramic Terracotta Planter ----
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#C9B398') if self._online else QColor('#CFD1CB'))
        p.drawRoundedRect(QRectF(cx - pot_w * 0.45, pot_bot - 1, pot_w * 0.90, 6.0), 3.0, 3.0)

        # Soil mound at top of pot
        soil_color = (
            QColor('#997A58') if not self._online else
            QColor('#C29E70') if self._state_key == 'dry' else
            QColor('#6E523A') if (self._pump or self._cooldown > 0) else
            QColor('#84664B')
        )
        p.setBrush(soil_color)
        p.drawEllipse(QRectF(cx - pot_w * 0.44, pot_top - 5, pot_w * 0.88, 14.0))

        # Cooldown gentle absorption ripples on soil bed (strictly bound to cooldown > 0!)
        if self._online and self._cooldown > 0 and not self._pump:
            prog = 0.45 if self._reduce_motion else (self._t * 0.45) % 1.0
            for k in (0.0, 0.5):
                phase = (prog + k) % 1.0
                rx = 12.0 + phase * (pot_w * 0.34)
                ry = 2.5 + phase * 4.0
                rc = QColor('#3E8B7A')
                rc.setAlpha(int(140 * (1.0 - phase)))
                p.setPen(QPen(rc, 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(cx - rx, pot_top + 1 - ry, rx * 2, ry * 2))

        # Planter body
        pot = QPainterPath()
        pot.moveTo(cx - pot_w * 0.48, pot_top + 4)
        pot.lineTo(cx + pot_w * 0.48, pot_top + 4)
        pot.lineTo(cx + pot_w * 0.36, pot_bot)
        pot.lineTo(cx - pot_w * 0.36, pot_bot)
        pot.closeSubpath()
        grad = QLinearGradient(cx - pot_w * 0.48, pot_top, cx + pot_w * 0.48, pot_bot)
        if self._online:
            grad.setColorAt(0.0, QColor('#D59F72'))
            grad.setColorAt(0.55, QColor('#C38758'))
            grad.setColorAt(1.0, QColor('#A96F45'))
        else:
            grad.setColorAt(0.0, QColor('#C5C8C1'))
            grad.setColorAt(1.0, QColor('#AFB4AC'))
        p.setPen(QPen(QColor('#8B5B37') if self._online else QColor('#8F958E'), 1.3))
        p.setBrush(grad)
        p.drawPath(pot)

        # Rim lip
        p.setBrush(QColor('#DCAA7E') if self._online else QColor('#CED1CA'))
        p.drawRoundedRect(QRectF(cx - pot_w * 0.52, pot_top - 1, pot_w * 1.04, 10.0), 4.5, 4.5)

        # ---- 3. Gentle Water Droplets (STRICTLY bound to real physical pump == True!) ----
        if self._pump:
            drops = [(-22.0, 0.0), (0.0, 0.33), (20.0, 0.66)]
            for dx, off in drops:
                phase = 0.5 if self._reduce_motion else (self._t * 1.15 + off) % 1.0
                dy = (pot_top - 64.0) + phase * 62.0
                alpha = int(225 * math.sin(phase * math.pi))
                drop_col = QColor(42, 134, 148, max(80, alpha))
                dp = QPainterPath()
                dp.moveTo(cx + dx, dy - 7.0)
                dp.quadTo(cx + dx + 5.5, dy + 1.0, cx + dx, dy + 5.0)
                dp.quadTo(cx + dx - 5.5, dy + 1.0, cx + dx, dy - 7.0)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(drop_col)
                p.drawPath(dp)

            # Top-right real pump countdown progress ring
            rr = QRectF(w - 50, 10, 38, 38)
            p.setPen(QPen(QColor('#C8DFD4'), 4.0))
            p.setBrush(QColor('#FFFDF7'))
            p.drawEllipse(rr)
            frac = min(1.0, max(0.0, self._pump_left_s / self._pump_max_s))
            p.setPen(QPen(QColor('#2B7E8A'), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rr, 90 * 16, -int(frac * 360 * 16))
            p.setPen(QColor('#1E535C'))
            f_cd = QFont('Segoe UI', 8)
            f_cd.setWeight(QFont.Weight.Bold)
            p.setFont(f_cd)
            p.drawText(rr, Qt.AlignmentFlag.AlignCenter, f'{self._pump_left_s:.1f}s')

        # ---- 4. Top-Left State Pill Badge (Non-flashing, crisp semantics) ----
        badge_map = {
            'offline': ('状态未知', '#526458', '#E5E7E1'),
            'fault': ('探头待检查', '#A43E29', '#F8DDD6'),
            'low': ('低温已停水', '#215380', '#D5E5F5'),
            'retry': ('请检查装置', '#A43E29', '#F8DDD6'),
            'setup': ('本地设置中', '#8C4E0F', '#F7E2BC'),
            'warming': ('检查温度中', '#215380', '#D5E5F5'),
            'watering': ('正在补水', '#1F6A73', '#D6EEF0'),
            'cooldown': ('等待吸收', '#2D6147', '#D9EBDD'),
            'high': ('高温提醒', '#8C4E0F', '#F7E2BC'),
            'dry': ('确认偏干', '#8C4E0F', '#F7E2BC'),
            'confirm': ('温度确认中', '#8C4E0F', '#F7E2BC'),
            'normal': ('自动养护中', '#2D6147', '#D9EBDD'),
        }
        b_text, b_fg, b_bg = badge_map.get(self._state_key, badge_map['offline'])
        if self._pump and self._temp_mode == 2:
            b_text, b_fg, b_bg = ('高温 · 正在补水', '#8C4E0F', '#F7E2BC')
        elif self._pump and self._state_key != 'watering':
            b_text = '高温 · 补水中'
        p.setPen(QPen(QColor(b_fg).lighter(145), 1.0))
        p.setBrush(QColor(b_bg))
        b_font = QFont('Microsoft YaHei UI', 9)
        b_font.setWeight(QFont.Weight.Bold)
        p.setFont(b_font)
        tw = p.fontMetrics().horizontalAdvance(b_text)
        b_rect = QRectF(10, 10, tw + 18, 24)
        p.drawRoundedRect(b_rect, 11.0, 11.0)
        p.setPen(QColor(b_fg))
        p.drawText(b_rect, Qt.AlignmentFlag.AlignCenter, b_text)

        # ---- 5. Bottom Honesty Caption ----
        cap_font = QFont('Microsoft YaHei UI', 8)
        p.setFont(cap_font)
        p.setPen(QColor('#596B5E'))
        p.drawText(QRectF(6, h - 22, w - 12, 18), Qt.AlignmentFlag.AlignCenter, '养护状态示意 · 依据设备实时状态')
        p.end()
