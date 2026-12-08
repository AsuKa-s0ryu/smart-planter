"""Office precision custom QPainter telemetry widgets: FreshnessPill, AdcThresholdGauge, AlarmRingWidget."""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QRectF, QSize, QTimer, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class FreshnessPill(QWidget):
    """Compact live-status pill with gentle RX pulse strictly bound to quality_live."""

    PALETTE = {
        'live': ('#E1F0E5', '#1F6B45', '#1C4D35'),
        'syncing': ('#FBF0D9', '#B27211', '#7A4C08'),
        'backlog': ('#FBF0D9', '#B27211', '#7A4C08'),
        'stale': ('#FCEAE8', '#B63B35', '#8C2823'),
        'wrong_product': ('#FCEAE8', '#B63B35', '#8C2823'),
        'fault': ('#FCEAE8', '#B63B35', '#8C2823'),
        'offline': ('#ECEEE8', '#6B7C71', '#4A5B51'),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code = 'offline'
        self._text = '未连接'
        self._live = False
        self._reduce_motion = False
        self._phase = 0.0
        self.setMinimumHeight(30)
        self.setMinimumWidth(116)
        self._timer = QTimer(self)
        self._timer.setInterval(80)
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
        return QSize(max(118, fm.horizontalAdvance(self._text) + 40), 30)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg, dot, fg = self.PALETTE.get(self._code, self.PALETTE['offline'])
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor(dot).lighter(155), 1.0))
        p.setBrush(QColor(bg))
        p.drawRoundedRect(rect, 14, 14)

        cx, cy = 15.0, self.height() / 2.0
        if self._live and not self._reduce_motion:
            pulse = (math.sin(self._phase) + 1.0) * 0.5
            ring_color = QColor(dot)
            ring_color.setAlpha(int(95 * (1.0 - pulse * 0.65)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring_color)
            r = 4.5 + pulse * 4.0
            p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(dot))
        p.drawEllipse(QRectF(cx - 4.0, cy - 4.0, 8.0, 8.0))

        p.setPen(QColor(fg))
        font = QFont('Microsoft YaHei UI', 9)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        text_rect = QRectF(26, 0, self.width() - 34, self.height())
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._text)
        p.end()


class AdcThresholdGauge(QWidget):
    """Precision 0..255 raw ADC horizontal gauge with dry/wet threshold pins respecting high_dry."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self._adc: float | None = None
        self._display_adc: float | None = None
        self._dry_raw: int = 120
        self._wet_raw: int = 80
        self._high_dry: int = 1
        self._reduce_motion = False

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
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
        margin = 6.0
        track_w = max(20.0, self.width() - margin * 2)
        track_y = 14.0
        track_h = 8.0

        def x_of(val: float) -> float:
            return margin + (max(0.0, min(255.0, val)) / 255.0) * track_w

        # Base neutral track
        track_rect = QRectF(margin, track_y, track_w, track_h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#E6EBE2'))
        p.drawRoundedRect(track_rect, 4.0, 4.0)

        # Zone tints reflecting actual high_dry direction
        x_dry = x_of(self._dry_raw)
        x_wet = x_of(self._wet_raw)
        if self._adc is not None:
            if self._high_dry:
                # 0..wet = wet (sage), wet..dry = normal (light green), dry..255 = dry (warm amber)
                p.setBrush(QColor('#C8E1D2'))
                p.drawRoundedRect(QRectF(margin, track_y, max(0.0, x_wet - margin), track_h), 4.0, 4.0)
                p.setBrush(QColor('#F4DEC0'))
                p.drawRoundedRect(QRectF(x_dry, track_y, max(0.0, margin + track_w - x_dry), track_h), 4.0, 4.0)
            else:
                # 0..dry = dry (amber), wet..255 = wet (sage)
                p.setBrush(QColor('#F4DEC0'))
                p.drawRoundedRect(QRectF(margin, track_y, max(0.0, x_dry - margin), track_h), 4.0, 4.0)
                p.setBrush(QColor('#C8E1D2'))
                p.drawRoundedRect(QRectF(x_wet, track_y, max(0.0, margin + track_w - x_wet), track_h), 4.0, 4.0)

        # Threshold pins
        p.setPen(QPen(QColor('#A66A14'), 1.5))
        p.drawLine(int(x_dry), int(track_y - 3), int(x_dry), int(track_y + track_h + 3))
        p.setPen(QPen(QColor('#2E6E52'), 1.5))
        p.drawLine(int(x_wet), int(track_y - 3), int(x_wet), int(track_y + track_h + 3))

        # Mini labels
        tiny = QFont('Microsoft YaHei UI', 8)
        p.setFont(tiny)
        p.setPen(QColor('#6A7B70'))
        p.drawText(QRectF(margin, 24, 34, 12), Qt.AlignmentFlag.AlignLeft, '0')
        p.drawText(QRectF(margin + track_w - 34, 24, 34, 12), Qt.AlignmentFlag.AlignRight, '255')
        p.setPen(QColor('#8D580E'))
        p.drawText(QRectF(max(margin, x_dry - 16), 0, 32, 12), Qt.AlignmentFlag.AlignCenter, f'干{self._dry_raw}')
        p.setPen(QColor('#255E45'))
        p.drawText(QRectF(max(margin, x_wet - 16), 0, 32, 12), Qt.AlignmentFlag.AlignCenter, f'湿{self._wet_raw}')

        # Live needle marker
        if self._display_adc is not None:
            cx = x_of(self._display_adc)
            cy = track_y + track_h / 2.0
            p.setPen(QPen(QColor('#FFFEF9'), 2.0))
            p.setBrush(QColor('#173D32'))
            p.drawEllipse(QRectF(cx - 5.5, cy - 5.5, 11.0, 11.0))
        p.end()


class AlarmRingWidget(QWidget):
    """Office-exclusive local alarm circular phase countdown & mute/menu badge widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(74, 74)
        self._online = False
        self._alarm_on = False
        self._phase = 0       # 0=idle, 1=ringing, 2=silent interval
        self._round = 0
        self._phase_left = 0  # seconds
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
        should_run = (
            self._online
            and self._phase > 0
            and not self._reduce_motion
            and self.isVisible()
            and not self.window().isMinimized()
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

        # Outer pulse halo only while ringing & animations enabled
        if self._online and self._phase == 1 and not self._reduce_motion:
            amp = (math.sin(self._pulse) + 1.0) * 0.5
            halo = QColor('#C77C12')
            halo.setAlpha(int(65 * (1.0 - amp * 0.6)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            hr = r + 3.0 + amp * 5.0
            p.drawEllipse(QRectF(cx - hr, cy - hr, hr * 2, hr * 2))

        # Base ring
        p.setPen(QPen(QColor('#DFE6DC'), 5.0))
        p.setBrush(QColor('#FAFBF7'))
        p.drawEllipse(rect)

        if not self._online:
            center_text, sub_text, fg = '—', '离线', '#7A8A80'
        elif self._phase == 1:
            frac = min(1.0, self._phase_left / max(1, self._phase_max))
            p.setPen(QPen(QColor('#C77C12'), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90 * 16, -int(frac * 360 * 16))
            center_text, sub_text, fg = f'{self._phase_left}s', f'响铃R{self._round}', '#9A5B0A'
        elif self._phase == 2:
            frac = min(1.0, self._phase_left / max(1, self._phase_max))
            p.setPen(QPen(QColor('#2F7260'), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90 * 16, -int(frac * 360 * 16))
            center_text, sub_text, fg = f'{self._phase_left}s', f'静默R{self._round}', '#1F513F'
        else:
            ring_c = '#2F7260' if self._alarm_on else '#C5D0C4'
            p.setPen(QPen(QColor(ring_c), 3.0))
            p.drawEllipse(rect)
            center_text = '静音' if self._mute else ('待机' if self._alarm_on else '关闭')
            sub_text = '闹钟'
            fg = '#1F513F' if self._alarm_on else '#697B70'

        p.setPen(QColor(fg))
        f1 = QFont('Segoe UI', 10)
        f1.setWeight(QFont.Weight.Bold)
        p.setFont(f1)
        p.drawText(QRectF(cx - 24, cy - 14, 48, 18), Qt.AlignmentFlag.AlignCenter, center_text)
        f2 = QFont('Microsoft YaHei UI', 8)
        p.setFont(f2)
        p.setPen(QColor('#5D7064'))
        p.drawText(QRectF(cx - 24, cy + 3, 48, 14), Qt.AlignmentFlag.AlignCenter, sub_text)
        p.end()
