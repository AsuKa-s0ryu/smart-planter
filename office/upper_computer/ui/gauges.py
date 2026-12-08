"""Office V3.0 precision sunlit QPainter gauges & telemetry-bound visual indicators.

Preserves 100% compatibility with FreshnessPill, AdcThresholdGauge, and AlarmRingWidget APIs
while adding A1-A4 visual upgrades: TempArcGauge, LiveClockDialWidget, and MiniSparklineWidget.
Strictly truthful: when offline or no recorded data exists, renders honest neutral placeholders.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, QTimer, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor, QConicalGradient, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from ui.assets import asset_pixmap


class FreshnessPill(QWidget):
    """Luminous sunlit live-status pill with gentle RX pulse strictly bound to quality_live."""

    PALETTE = {
        'live': ('#DDF6E8', '#15B36E', '#126441'),
        'syncing': ('#FEF4DF', '#D98824', '#8B520A'),
        'backlog': ('#FEF4DF', '#D98824', '#8B520A'),
        'stale': ('#FDECEB', '#D4514B', '#982B26'),
        'wrong_product': ('#FDECEB', '#D4514B', '#982B26'),
        'fault': ('#FDECEB', '#D4514B', '#982B26'),
        'offline': ('#EDF3EF', '#7D9388', '#4E655A'),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code = 'offline'
        self._text = '未连接'
        self._live = False
        self._reduce_motion = False
        self._phase = 0.0
        self.setMinimumHeight(30)
        self.setMinimumWidth(112)
        self._timer = QTimer(self)
        self._timer.setInterval(75)
        self._timer.timeout.connect(self._step)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self._sync_timer()
        self.update()

    def set_status(self, code: str, text: str, live: bool = False) -> None:
        self._code = code if code in self.PALETTE else 'offline'
        self._text = text
        self._live = bool(live)
        self._sync_timer()
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        should_run = self._live and not self._reduce_motion and self.isVisible() and not self.window().isMinimized()
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
            self._phase = 0.0

    def _step(self) -> None:
        self._phase = (self._phase + 0.14) % (2 * math.pi)
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(max(114, fm.horizontalAdvance(self._text) + 42), 30)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg, dot, fg = self.PALETTE.get(self._code, self.PALETTE['offline'])
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor(dot).lighter(155), 1.0))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(rect, 15.0, 15.0)

        cx, cy = 16.0, self.height() / 2.0
        if self._live and not self._reduce_motion:
            pulse = (math.sin(self._phase) + 1.0) * 0.5
            ring_color = QColor(dot)
            ring_color.setAlpha(int(105 * (1.0 - pulse * 0.65)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring_color)
            r = 4.2 + pulse * 4.4
            p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(dot))
        p.drawEllipse(QRectF(cx - 4.0, cy - 4.0, 8.0, 8.0))

        p.setPen(QColor(fg))
        font = QFont('Microsoft YaHei UI', 9)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(28, 0, self.width() - 36, self.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._text)
        p.end()


class AdcThresholdGauge(QWidget):
    """Fluid aqua-to-emerald 0..255 raw ADC threshold horizon bar (matches A1 & A2 mockups)."""

    def __init__(self, parent=None, compact: bool = False):
        super().__init__(parent)
        self._compact = compact
        self.setFixedHeight(38 if compact else 48)
        self._adc: float | None = None
        self._display_adc: float | None = None
        self._dry_raw: int = 120
        self._wet_raw: int = 80
        self._high_dry: int = 1
        self._reduce_motion = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
            self._display_adc = self._adc
            self.update()

    def set_reading(
        self,
        adc: int | None,
        dry_limit: int = 120,
        wet_limit: int = 80,
        high_dry: int = 1,
    ) -> None:
        self._high_dry = 1 if high_dry else 0
        self._dry_raw = dry_limit if self._high_dry else (255 - dry_limit)
        self._wet_raw = wet_limit if self._high_dry else (255 - wet_limit)
        if adc is None:
            self._anim.stop()
            self._adc = None
            self._display_adc = None
            self.update()
            return
        target = float(max(0, min(255, adc)))
        if self._display_adc is None or self._reduce_motion or not self.isVisible():
            self._anim.stop()
            self._adc = target
            self._display_adc = target
            self.update()
            return
        if abs(target - self._display_adc) < 0.5:
            self._adc = target
            self._display_adc = target
            self.update()
            return
        self._adc = target
        self._anim.stop()
        self._anim.setStartValue(self._display_adc)
        self._anim.setEndValue(target)
        self._anim.start()

    def _on_anim_value(self, value) -> None:
        self._display_adc = float(value)
        self.update()

    def hideEvent(self, event) -> None:
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        margin = 8.0
        track_w = max(24.0, self.width() - margin * 2)
        track_y = 8.0 if self._compact else 12.0
        track_h = 8.0 if self._compact else 11.0

        def x_of(val: float) -> float:
            return margin + (max(0.0, min(255.0, val)) / 255.0) * track_w

        # Neutral porcelain track
        track_rect = QRectF(margin, track_y, track_w, track_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#E6EFEA'))
        p.drawRoundedRect(track_rect, track_h / 2.0, track_h / 2.0)

        x_dry = x_of(self._dry_raw)
        x_wet = x_of(self._wet_raw)

        # Fluid aqua-to-emerald fill strictly when real/demo reading is active
        if self._display_adc is not None:
            cx = x_of(self._display_adc)
            fill_w = max(track_h, cx - margin)
            grad = QLinearGradient(margin, 0, margin + track_w, 0)
            if self._high_dry:
                grad.setColorAt(0.0, QColor('#29D2CC'))
                grad.setColorAt(0.55, QColor('#23C47D'))
                grad.setColorAt(1.0, QColor('#E5A23C'))
            else:
                grad.setColorAt(0.0, QColor('#E5A23C'))
                grad.setColorAt(0.45, QColor('#23C47D'))
                grad.setColorAt(1.0, QColor('#29D2CC'))
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(margin, track_y, fill_w, track_h), track_h / 2.0, track_h / 2.0)

        # Subtle threshold ticks below track
        tick_y0 = track_y + track_h + 3
        tick_y1 = tick_y0 + 5
        p.setPen(QPen(QColor('#1D8F63'), 1.6))
        p.drawLine(QPointF(x_wet, tick_y0), QPointF(x_wet, tick_y1))
        p.setPen(QPen(QColor('#C87D1D'), 1.6))
        p.drawLine(QPointF(x_dry, tick_y0), QPointF(x_dry, tick_y1))

        # Clean bottom threshold captions (avoid colliding)
        tiny = QFont('Microsoft YaHei UI', 8 if self._compact else 9)
        p.setFont(tiny)
        label_y = tick_y1 + 1
        label_h = max(13, self.height() - int(label_y))
        if not self._compact:
            p.setPen(QColor('#849B90'))
            p.drawText(QRectF(margin, label_y, 24, label_h), Qt.AlignmentFlag.AlignLeft, '0')
            p.drawText(QRectF(margin + track_w - 30, label_y, 30, label_h), Qt.AlignmentFlag.AlignRight, '255')

        wet_x = max(margin + (0 if self._compact else 20), min(margin + track_w - 42, x_wet - 21))
        dry_x = max(margin + (0 if self._compact else 20), min(margin + track_w - 42, x_dry - 21))
        if abs(dry_x - wet_x) < 42:
            if wet_x <= dry_x:
                wet_x = max(margin, wet_x - 16)
                dry_x = min(margin + track_w - 42, wet_x + 44)
            else:
                dry_x = max(margin, dry_x - 16)
                wet_x = min(margin + track_w - 42, dry_x + 44)

        p.setPen(QColor('#1B7E58'))
        p.drawText(QRectF(wet_x, label_y, 44, label_h), Qt.AlignmentFlag.AlignCenter, f'湿{self._wet_raw}')
        p.setPen(QColor('#B66E12'))
        p.drawText(QRectF(dry_x, label_y, 44, label_h), Qt.AlignmentFlag.AlignCenter, f'干{self._dry_raw}')

        # Glowing ceramic thumb indicator when reading exists
        if self._display_adc is not None:
            cx = x_of(self._display_adc)
            cy = track_y + track_h / 2.0
            glow = QColor('#26C485')
            glow.setAlpha(65)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            gr = 9.0 if self._compact else 11.0
            p.drawEllipse(QPointF(cx, cy), gr, gr)
            r = 6.0 if self._compact else 7.2
            p.setPen(QPen(QColor('#FFFFFF'), 2.4))
            p.setBrush(QColor('#20B478'))
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.end()


class TempArcGauge(QWidget):
    """Luminous sunlit horseshoe comfort-zone temperature gauge matching Image A1."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(210, 188)
        self._temp: float | None = None
        self._display_temp: float | None = None
        self._reduce_motion = False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
            self._display_temp = self._temp
            self.update()

    def set_temperature(self, temp: float | None) -> None:
        if temp is None:
            self._anim.stop()
            self._temp = None
            self._display_temp = None
            self.update()
            return
        target = float(temp)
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

    def _on_anim(self, value) -> None:
        self._display_temp = float(value)
        self.update()

    def hideEvent(self, event) -> None:
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width() - 24, self.height() - 14)
        r = max(58.0, side / 2.0 - 10.0)
        cx = self.width() / 2.0
        cy = self.height() / 2.0 + 10.0
        arc_rect = QRectF(cx - r, cy - r, r * 2, r * 2)

        start_deg = 218.0
        total_span = 256.0  # Clockwise horseshoe span

        # Soft ambient glow behind active arc
        if self._display_temp is not None:
            t = self._display_temp
            if t < 15.0:
                c_start, c_end = QColor('#46C8D6'), QColor('#249FB5')
            elif t <= 29.0:
                c_start, c_end = QColor('#73E89C'), QColor('#18AE6E')
            else:
                c_start, c_end = QColor('#F5C15C'), QColor('#DE7C26')

            halo = QRadialGradient(cx, cy, r * 1.12)
            glow_c = QColor(c_end)
            glow_c.setAlpha(34)
            halo.setColorAt(0.55, glow_c)
            halo.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), r * 1.12, r * 1.12)
        else:
            c_start, c_end = QColor('#DCE8E1'), QColor('#C7D8CE')

        # Background track arc
        track_pen = QPen(QColor('#E5F0E9'), 11.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(track_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, int(start_deg * 16), -int(total_span * 16))

        # Active luminous value arc + circular glowing knob
        if self._display_temp is not None:
            # Map 0..45 C cleanly onto arc
            frac = max(0.06, min(1.0, (self._display_temp - 5.0) / 35.0))
            sweep = total_span * frac
            grad = QLinearGradient(cx - r, cy + r * 0.4, cx + r, cy - r * 0.8)
            grad.setColorAt(0.0, c_start)
            grad.setColorAt(1.0, c_end)
            p.setPen(QPen(grad, 11.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, int(start_deg * 16), -int(sweep * 16))

            # Knob position at end of arc
            angle_rad = math.radians(start_deg - sweep)
            kx = cx + r * math.cos(angle_rad)
            ky = cy - r * math.sin(angle_rad)
            p.setPen(QPen(c_end, 3.0))
            p.setBrush(QColor('#FFFFFF'))
            p.drawEllipse(QPointF(kx, ky), 7.5, 7.5)

        # Crisp large tabular numeral centered inside horseshoe
        if self._display_temp is None:
            val_text = '—'
            unit_text = ''
            fg = QColor('#7B9387')
        else:
            val_text = f'{self._display_temp:.1f}'
            unit_text = '°C'
            fg = QColor('#0D3022')

        num_font = QFont('Segoe UI', 42 if side >= 165 else 30)
        num_font.setWeight(QFont.Weight.Bold)
        p.setFont(num_font)
        p.setPen(fg)
        fm_num = p.fontMetrics()
        num_w = fm_num.horizontalAdvance(val_text)

        unit_font = QFont('Segoe UI', 18 if side >= 165 else 14)
        unit_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(unit_font)
        unit_w = p.fontMetrics().horizontalAdvance(unit_text) if unit_text else 0

        total_w = num_w + (5 if unit_text else 0) + unit_w
        base_x = cx - total_w / 2.0
        base_y = cy + 16.0

        p.setFont(num_font)
        p.setPen(fg)
        p.drawText(QPointF(base_x, base_y), val_text)
        if unit_text:
            p.setFont(unit_font)
            p.setPen(QColor('#2B5745'))
            p.drawText(QPointF(base_x + num_w + 5, base_y - 14), unit_text)

        if self._display_temp is None:
            sub_font = QFont('Microsoft YaHei UI', 9)
            p.setFont(sub_font)
            p.setPen(QColor('#7F968B'))
            p.drawText(QRectF(cx - 60, cy + 20, 120, 20), Qt.AlignmentFlag.AlignCenter, '暂无实时数据')
        p.end()


class LiveClockDialWidget(QWidget):
    """Braun-inspired ceramic clock dial using B4 clock_dial.png with live DS1302 hands."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(172, 172)
        self._hour: int | None = None
        self._minute: int | None = None
        self._second: int = 0
        self._alarm_on: bool = False
        self._alarm_hour: int = 8
        self._alarm_minute: int = 0
        self._ringing: bool = False

    def set_clock(
        self,
        *,
        hour: int | None,
        minute: int | None,
        second: int = 0,
        alarm_on: bool = False,
        alarm_hour: int = 8,
        alarm_minute: int = 0,
        ringing: bool = False,
    ) -> None:
        self._hour = hour
        self._minute = minute
        self._second = second
        self._alarm_on = bool(alarm_on)
        self._alarm_hour = alarm_hour
        self._alarm_minute = alarm_minute
        self._ringing = bool(ringing)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        size = min(self.width(), self.height()) - 8
        x0 = (self.width() - size) / 2.0
        y0 = (self.height() - size) / 2.0
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = size * 0.44

        # Subtle warm amber ring glow when alarm is ringing
        if self._ringing:
            halo = QColor('#E59838')
            halo.setAlpha(60)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), size * 0.49, size * 0.49)

        dial = asset_pixmap('clock_dial', int(size), dpr=2)
        if not dial.isNull():
            p.drawPixmap(int(x0), int(y0), dial)
        else:
            p.setPen(QPen(QColor('#95BC9A'), 4.0))
            p.setBrush(QColor('#FFFDF9'))
            p.drawEllipse(QPointF(cx, cy), r, r)

        # Subtle amber alarm marker triangle on rim when alarm is armed
        if self._alarm_on and self._hour is not None:
            a_deg = ((self._alarm_hour % 12) + self._alarm_minute / 60.0) * 30.0 - 90.0
            a_rad = math.radians(a_deg)
            ax = cx + (r * 0.80) * math.cos(a_rad)
            ay = cy + (r * 0.80) * math.sin(a_rad)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#E59838'))
            p.drawEllipse(QPointF(ax, ay), 4.0, 4.0)

        # Live DS1302 hands ONLY when RTC time is valid
        if self._hour is not None and self._minute is not None:
            h_angle = math.radians(((self._hour % 12) + self._minute / 60.0) * 30.0 - 90.0)
            m_angle = math.radians((self._minute + self._second / 60.0) * 6.0 - 90.0)
            s_angle = math.radians(self._second * 6.0 - 90.0)

            # Hour hand
            p.setPen(QPen(QColor('#143528'), 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx, cy), QPointF(cx + r * 0.48 * math.cos(h_angle), cy + r * 0.48 * math.sin(h_angle)))
            # Minute hand
            p.setPen(QPen(QColor('#1D7E58'), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx, cy), QPointF(cx + r * 0.70 * math.cos(m_angle), cy + r * 0.70 * math.sin(m_angle)))
            # Second hand
            p.setPen(QPen(QColor('#27B5B0'), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(
                QPointF(cx - r * 0.14 * math.cos(s_angle), cy - r * 0.14 * math.sin(s_angle)),
                QPointF(cx + r * 0.76 * math.cos(s_angle), cy + r * 0.76 * math.sin(s_angle)),
            )
            # Center cap
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#143528'))
            p.drawEllipse(QPointF(cx, cy), 4.2, 4.2)
        p.end()


class MiniSparklineWidget(QWidget):
    """Bottom peek-bar real sparkline: draws silky aqua-emerald curve ONLY from recorded history."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(168, 30)
        self._values: list[float] = []

    def set_values(self, values: list[float]) -> None:
        clean = [float(v) for v in values if v is not None and not math.isnan(v)]
        # Downsample cleanly to at most 42 visual points
        if len(clean) > 42:
            step = len(clean) / 42.0
            clean = [clean[int(i * step)] for i in range(42)]
        self._values = clean
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        if len(self._values) < 2:
            # Honest awaiting-data baseline (ZERO fabricated sparkline curve!)
            p.setPen(QPen(QColor('#C5DDD0'), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(6, h * 0.55), QPointF(w - 6, h * 0.55))
            p.end()
            return

        lo, hi = min(self._values), max(self._values)
        span = max(0.5, hi - lo)
        pts = []
        n = len(self._values)
        for i, val in enumerate(self._values):
            x = 6.0 + (i / (n - 1)) * (w - 12.0)
            y = (h - 6.0) - ((val - lo) / span) * (h - 12.0)
            pts.append(QPointF(x, y))

        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)

        # Soft gradient fill under curve
        fill_path = QPainterPath(path)
        fill_path.lineTo(pts[-1].x(), h - 2.0)
        fill_path.lineTo(pts[0].x(), h - 2.0)
        fill_path.closeSubpath()
        fill_grad = QLinearGradient(0, 2, 0, h)
        fill_grad.setColorAt(0.0, QColor(36, 180, 176, 75))
        fill_grad.setColorAt(1.0, QColor(36, 180, 176, 4))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill_grad)
        p.drawPath(fill_path)

        stroke = QLinearGradient(0, 0, w, 0)
        stroke.setColorAt(0.0, QColor('#24B4B0'))
        stroke.setColorAt(1.0, QColor('#1CA670'))
        p.setPen(QPen(stroke, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # End live dot
        p.setPen(QPen(QColor('#FFFFFF'), 1.5))
        p.setBrush(QColor('#1CA670'))
        p.drawEllipse(pts[-1], 3.2, 3.2)
        p.end()


class AlarmRingWidget(QWidget):
    """Office-exclusive local alarm circular phase countdown & mute/menu badge widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(74, 74)
        self._online = False
        self._alarm_on = False
        self._phase = 0
        self._round = 0
        self._phase_left = 0
        self._phase_max = 60
        self._mute = False
        self._reduce_motion = False
        self._pulse = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._step)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self._sync_timer()
        self.update()

    def set_state(
        self,
        *,
        online: bool,
        alarm_on: bool = False,
        phase: int = 0,
        alarm_round: int = 0,
        phase_left: int = 0,
        mute: bool = False,
    ) -> None:
        self._online = bool(online)
        self._alarm_on = bool(alarm_on)
        if phase != self._phase:
            self._phase_max = max(1, phase_left) if phase_left > 0 else 60
        elif phase_left > self._phase_max:
            self._phase_max = phase_left
        self._phase = phase
        self._round = alarm_round
        self._phase_left = max(0, phase_left)
        self._mute = bool(mute)
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        win = self.window()
        win_active = bool(win and win.isVisible() and not win.isMinimized())
        visible = self.isVisible() or (win_active and bool(self.property('stage_hosted')))
        should_run = (
            self._online
            and self._phase > 0
            and not self._reduce_motion
            and win_active
            and visible
        )
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
            self._pulse = 0.0

    def _step(self) -> None:
        self._pulse = (self._pulse + 0.25) % (2 * math.pi)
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
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = 26.0
        rect = QRectF(cx - r, cy - r, r * 2, r * 2)

        if self._online and self._phase == 1 and not self._reduce_motion:
            amp = (math.sin(self._pulse) + 1.0) * 0.5
            halo = QColor('#E59838')
            halo.setAlpha(int(72 * (1.0 - amp * 0.6)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            hr = r + 3.0 + amp * 5.0
            p.drawEllipse(QRectF(cx - hr, cy - hr, hr * 2, hr * 2))

        p.setPen(QPen(QColor('#E3EFE8'), 5.0))
        p.setBrush(QColor('#FFFFFF'))
        p.drawEllipse(rect)

        if not self._online:
            center_text, sub_text, fg = '—', '离线', '#7D9489'
        elif self._phase == 1:
            frac = min(1.0, self._phase_left / max(1, self._phase_max))
            p.setPen(QPen(QColor('#E59838'), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90 * 16, -int(frac * 360 * 16))
            center_text, sub_text, fg = f'{self._phase_left}s', f'响铃R{self._round}', '#B26A0E'
        elif self._phase == 2:
            frac = min(1.0, self._phase_left / max(1, self._phase_max))
            p.setPen(QPen(QColor('#24B4B0'), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90 * 16, -int(frac * 360 * 16))
            center_text, sub_text, fg = f'{self._phase_left}s', f'静默R{self._round}', '#177A77'
        else:
            ring_c = '#1FA672' if self._alarm_on else '#CFE0D6'
            p.setPen(QPen(QColor(ring_c), 3.2))
            p.drawEllipse(rect)
            center_text = '静音' if self._mute else ('待机' if self._alarm_on else '关闭')
            sub_text = '闹钟'
            fg = '#15744E' if self._alarm_on else '#698176'

        p.setPen(QColor(fg))
        f1 = QFont('Segoe UI', 10)
        f1.setWeight(QFont.Weight.Bold)
        p.setFont(f1)
        p.drawText(QRectF(cx - 24, cy - 14, 48, 18), Qt.AlignmentFlag.AlignCenter, center_text)
        f2 = QFont('Microsoft YaHei UI', 8)
        p.setFont(f2)
        p.setPen(QColor('#627B6F'))
        p.drawText(QRectF(cx - 24, cy + 3, 48, 14), Qt.AlignmentFlag.AlignCenter, sub_text)
        p.end()
