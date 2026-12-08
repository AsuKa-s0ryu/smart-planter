"""Office hardware device schematic widget with telemetry-bound water flow & RF frame pulse."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class DeviceSchematicWidget(QWidget):
    """Architectural technical schematic of the Office Smart Planter hardware.

    Honesty guarantees:
    - Water tubing flow animation runs STRICTLY while physical `sample.pump` is True and stream is live.
    - RF wave ring fires ONLY as a single 450ms pulse on actual newly received valid 0x11 frames.
    - Immediately halts all animations on offline/stale/fault/wrong_product or when reduce_motion=True.
    - Never claims measured water flow rate or tank level.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(270, 166)
        self.setMaximumHeight(228)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._online = False
        self._pump = False
        self._pump_left_s = 0.0
        self._automatic = False
        self._temp_ok = False
        self._temp_text = '—'
        self._soil_ok = False
        self._soil_text = '—'
        self._rtc_level = 'muted'
        self._nv_level = 'muted'
        self._mode_label = '—'
        self._reduce_motion = False

        self._flow_offset = 0.0
        self._rf_pulse = 0.0  # 1.0 -> 0.0 decay on valid frame arrival

        self._timer = QTimer(self)
        self._timer.setInterval(40)  # 25 fps ONLY while pump running or RF pulse active
        self._timer.timeout.connect(self._tick)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._rf_pulse = 0.0
        self._sync_timer()
        self.update()

    def pulse_rf(self) -> None:
        """Trigger a single real-frame reception RF wave (ignored in reduce_motion or offline)."""
        if not self._online or self._reduce_motion:
            return
        self._rf_pulse = 1.0
        self._sync_timer()
        self.update()

    def set_telemetry(
        self,
        *,
        online: bool,
        pump: bool = False,
        pump_left_s: float = 0.0,
        automatic: bool = False,
        temp_ok: bool = False,
        temp_text: str = '—',
        soil_ok: bool = False,
        soil_text: str = '—',
        rtc_level: str = 'muted',
        nv_level: str = 'muted',
        mode_label: str = '—',
        received_new_frame: bool = False,
    ) -> None:
        self._online = bool(online)
        self._pump = bool(online and pump)
        self._pump_left_s = float(pump_left_s) if self._pump else 0.0
        self._automatic = bool(automatic)
        self._temp_ok = bool(online and temp_ok)
        self._temp_text = temp_text if online else '—'
        self._soil_ok = bool(online and soil_ok)
        self._soil_text = soil_text if online else '—'
        self._rtc_level = rtc_level if online else 'muted'
        self._nv_level = nv_level if online else 'muted'
        self._mode_label = mode_label if online else '离线'
        if not self._online:
            # Exception-first: immediately cancel all animations on disconnect/expiry/fault!
            self._rf_pulse = 0.0
            self._flow_offset = 0.0
        elif received_new_frame and not self._reduce_motion:
            self._rf_pulse = 1.0
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        win = self.window()
        win_active = bool(win and win.isVisible() and not win.isMinimized())
        visible = self.isVisible() or (win_active and bool(self.property('stage_hosted')))
        needs_anim = self._online and not self._reduce_motion and (self._pump or self._rf_pulse > 0.02)
        if win_active and visible and needs_anim:
            if not self._timer.isActive():
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()

    def _tick(self) -> None:
        if self._pump:
            self._flow_offset = (self._flow_offset + 1.6) % 14.0
        if self._rf_pulse > 0.0:
            self._rf_pulse = max(0.0, self._rf_pulse - 0.085)
        self._sync_timer()
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    @staticmethod
    def _node_colors(level: str) -> tuple[str, str, str]:
        return {
            'ok': ('#E4F1E8', '#226B46', '#184730'),
            'warn': ('#FBF0D9', '#B07214', '#7C4D09'),
            'error': ('#FCEAE8', '#B63B35', '#8C2520'),
        }.get(level, ('#F0F2EC', '#9BA89E', '#5B6D62'))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())

        # Subtle engineering blueprint grid background inside card
        p.fillRect(self.rect(), QColor('#FCFBF6'))
        p.setPen(QPen(QColor('#EEF1E8'), 1.0))
        step = 18
        for x in range(step, int(w), step):
            p.drawLine(x, 6, x, int(h - 20))
        for y in range(step, int(h - 20), step):
            p.drawLine(6, y, int(w - 6), y)

        # Layout anchors relative to widget size (leaves clean breathing room above footer even at h=166)
        cx = w * 0.50
        pot_top = h * 0.27
        pot_bot = h * 0.54
        pot_w = min(98.0, w * 0.33)

        # ---- 1. Water Tubing (Pump on left -> Nozzle above pot) ----
        pump_rect = QRectF(w * 0.05, h * 0.34, 62.0, 30.0)
        nozzle = QPointF(cx - pot_w * 0.28, pot_top - 8.0)
        tube = QPainterPath()
        tube.moveTo(pump_rect.center().x(), pump_rect.top())
        tube.lineTo(pump_rect.center().x(), pot_top - 22.0)
        tube.quadTo(pump_rect.center().x(), pot_top - 30.0, pump_rect.center().x() + 10.0, pot_top - 30.0)
        tube.lineTo(nozzle.x() - 8.0, pot_top - 30.0)
        tube.quadTo(nozzle.x(), pot_top - 30.0, nozzle.x(), pot_top - 20.0)
        tube.lineTo(nozzle.x(), nozzle.y())

        tube_bg = QColor('#D5E6E1') if self._pump else QColor('#DFE4DC')
        p.setPen(QPen(tube_bg, 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tube)

        if self._pump:
            flow_pen = QPen(QColor('#1F7A68'), 3.0, Qt.PenStyle.CustomDashLine, Qt.PenCapStyle.RoundCap)
            if self._reduce_motion:
                flow_pen.setStyle(Qt.PenStyle.SolidLine)
            else:
                flow_pen.setDashPattern([5.0, 5.0])
                flow_pen.setDashOffset(-self._flow_offset)
            p.setPen(flow_pen)
            p.drawPath(tube)
            # Small droplet beneath nozzle only while physical pump ON
            drop_y = nozzle.y() + 4.0 + (0.0 if self._reduce_motion else (self._flow_offset % 8.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#248773'))
            p.drawEllipse(QRectF(nozzle.x() - 2.6, drop_y, 5.2, 6.8))

        # ---- 2. Architectural Potted Plant & Soil Cutaway ----
        leaf_color = QColor('#2E6E50') if self._online else QColor('#99A89D')
        leaf_light = QColor('#4B8C6B') if self._online else QColor('#B2BEB5')
        stem_x = cx + 4.0
        # Leaves
        p.setPen(QPen(leaf_color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(stem_x, pot_top + 2), QPointF(stem_x, pot_top - 34))
        for dx, dy, rot_w, col in ((-22, -26, 22, leaf_color), (20, -30, 22, leaf_light), (-14, -40, 16, leaf_light), (14, -18, 16, leaf_color)):
            leaf = QPainterPath()
            base = QPointF(stem_x, pot_top + dy * 0.55)
            tip = QPointF(stem_x + dx, pot_top + dy)
            ctrl = QPointF(stem_x + dx * 0.45, pot_top + dy - 10)
            leaf.moveTo(base)
            leaf.quadTo(ctrl, tip)
            leaf.quadTo(stem_x + dx * 0.55, pot_top + dy + 7, base.x(), base.y())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawPath(leaf)

        # Pot trapezoid
        pot = QPainterPath()
        pot.moveTo(cx - pot_w * 0.50, pot_top)
        pot.lineTo(cx + pot_w * 0.50, pot_top)
        pot.lineTo(cx + pot_w * 0.39, pot_bot)
        pot.lineTo(cx - pot_w * 0.39, pot_bot)
        pot.closeSubpath()
        grad = QLinearGradient(cx, pot_top, cx, pot_bot)
        if self._online:
            grad.setColorAt(0.0, QColor('#EFE9DC'))
            grad.setColorAt(1.0, QColor('#DFD6C3'))
        else:
            grad.setColorAt(0.0, QColor('#ECEEE9'))
            grad.setColorAt(1.0, QColor('#E0E3DD'))
        p.setPen(QPen(QColor('#95A398'), 1.4))
        p.setBrush(grad)
        p.drawPath(pot)

        # Soil cutaway inside pot
        soil = QPainterPath()
        soil.moveTo(cx - pot_w * 0.43, pot_top + 5)
        soil.lineTo(cx + pot_w * 0.43, pot_top + 5)
        soil.lineTo(cx + pot_w * 0.36, pot_bot - 6)
        soil.lineTo(cx - pot_w * 0.36, pot_bot - 6)
        soil.closeSubpath()
        soil_fill = QColor('#C7B79F') if (self._online and self._soil_ok) else QColor('#D6DAD3')
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(soil_fill)
        p.drawPath(soil)

        # ---- 3. ADC0832 Soil Probe inserted into soil ----
        probe_x = cx + pot_w * 0.16
        probe_lvl = 'ok' if self._soil_ok else ('error' if self._online else 'muted')
        _, probe_stroke, _ = self._node_colors(probe_lvl)
        p.setPen(QPen(QColor(probe_stroke), 2.2))
        p.drawLine(QPointF(probe_x - 3, pot_top - 4), QPointF(probe_x - 3, pot_bot - 12))
        p.drawLine(QPointF(probe_x + 3, pot_top - 4), QPointF(probe_x + 3, pot_bot - 12))

        # ---- 4. Sensor & Hardware Nodes ----
        f_lbl = QFont('Microsoft YaHei UI', 8)
        f_lbl.setWeight(QFont.Weight.DemiBold)
        f_sub = QFont('Segoe UI', 8)

        def draw_node(rect: QRectF, title: str, subtitle: str, level: str) -> None:
            bg, bd, fg = self._node_colors(level)
            p.setPen(QPen(QColor(bd), 1.3))
            p.setBrush(QColor(bg))
            p.drawRoundedRect(rect, 6.0, 6.0)
            p.setFont(f_lbl)
            p.setPen(QColor(fg))
            p.drawText(QRectF(rect.left() + 4, rect.top() + 3, rect.width() - 8, 15), Qt.AlignmentFlag.AlignCenter, title)
            p.setFont(f_sub)
            p.setPen(QColor(fg))
            p.drawText(QRectF(rect.left() + 4, rect.top() + 17, rect.width() - 8, 14), Qt.AlignmentFlag.AlignCenter, subtitle)

        # Pump Node (Left)
        pump_lvl = 'ok' if self._pump else ('muted')
        pump_sub = f'{self._pump_left_s:.1f}s' if self._pump else ('待机' if self._online else '未知')
        draw_node(pump_rect, '水泵输出', pump_sub, pump_lvl)

        # DS18B20 Node (Top-Right)
        ds_rect = QRectF(w * 0.72, h * 0.07, w * 0.24, 30.0)
        ds_lvl = 'ok' if self._temp_ok else ('error' if self._online else 'muted')
        draw_node(ds_rect, 'DS18B20', self._temp_text, ds_lvl)
        p.setPen(QPen(QColor('#AEBCB1'), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(ds_rect.left(), ds_rect.center().y()), QPointF(cx + pot_w * 0.36, pot_top - 8))

        # ADC0832 Node (Mid-Right)
        adc_rect = QRectF(w * 0.72, h * 0.34, w * 0.24, 30.0)
        draw_node(adc_rect, 'ADC0832', self._soil_text, probe_lvl)
        p.setPen(QPen(QColor('#AEBCB1'), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(adc_rect.left(), adc_rect.center().y()), QPointF(probe_x + 4, pot_top + 4))

        # Bottom MCU Bus: MCU + DS1302 + 24C02 + HC-05
        bus_y = h * 0.65
        mcu_rect = QRectF(w * 0.05, bus_y, w * 0.26, 30.0)
        rtc_rect = QRectF(w * 0.33, bus_y, w * 0.19, 30.0)
        nv_rect = QRectF(w * 0.54, bus_y, w * 0.19, 30.0)
        bt_rect = QRectF(w * 0.75, bus_y, w * 0.21, 30.0)

        draw_node(mcu_rect, '8052 MCU', self._mode_label, 'ok' if self._online else 'muted')
        draw_node(rtc_rect, 'DS1302', '时钟', self._rtc_level)
        draw_node(nv_rect, '24C02', '参数', self._nv_level)
        draw_node(bt_rect, 'HC-05', '单向TX' if self._online else '离线', 'ok' if self._online else 'muted')

        # Single-shot RF frame pulse ring around HC-05 on real valid frame arrival
        if self._rf_pulse > 0.02 and not self._reduce_motion:
            c = QColor('#226B46')
            c.setAlpha(int(165 * self._rf_pulse))
            p.setPen(QPen(c, 1.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            expand = (1.0 - self._rf_pulse) * 9.0
            p.drawRoundedRect(bt_rect.adjusted(-expand, -expand, expand, expand), 8.0, 8.0)

        # Honesty footer caption
        cap_font = QFont('Microsoft YaHei UI', 8)
        p.setFont(cap_font)
        p.setPen(QColor('#6C7E73'))
        p.drawText(
            QRectF(6, h - 18, w - 12, 16),
            Qt.AlignmentFlag.AlignCenter,
            '器件与输出状态示意图 · 仅映射实时遥测快照（无实测水流/水位）',
        )
        p.end()
