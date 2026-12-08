"""Office V3.0 Living Spotlight Carousel Stage, Liquid-Glass Cards & Botanical Hero Canvas.

Draws inspiration from glass.samasante.com (pointer-aware specular glass sheen),
supahero & scrolltide (focused hero spotlight with smooth parallax depth), and
3dicons (tactile 3D clay-glass micro-icons). Strictly data-honest: shows neutral
awaiting-data states whenever offline/empty and pauses all motion under reduce_motion.
"""
from __future__ import annotations

import math

from PySide6.QtCore import (
    QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient,
)
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from ui.assets import asset_pixmap
from ui.device_schematic import DeviceSchematicWidget
from ui.gauges import AdcThresholdGauge, AlarmRingWidget, LiveClockDialWidget, TempArcGauge
from ui.theme import icon


class GlassCard(QFrame):
    """Porcelain liquid-glass card with subtle pointer-tracking border sheen (glass.samasante.com)."""

    clicked = Signal()

    def __init__(self, parent=None, *, clickable: bool = False, radius: int = 20):
        super().__init__(parent)
        self._clickable = clickable
        self._radius = radius
        self._hovered = False
        self._mouse_pos = QPointF(-999, -999)
        self._reduce_motion = False
        self._accent = QColor('#20B478')
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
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
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)

        # Whisper ambient bottom elevation
        shadow_rect = rect.adjusted(1.0, 2.0, -1.0, 1.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(22, 68, 48, 13 if not self._hovered else 20))
        p.drawRoundedRect(shadow_rect, r, r)

        # Porcelain frosted fill with top-left daylight glass sheen
        bg_grad = QLinearGradient(0, 0, self.width(), self.height())
        if self._hovered and self._clickable:
            bg_grad.setColorAt(0.0, QColor(255, 255, 255, 252))
            bg_grad.setColorAt(1.0, QColor(246, 253, 249, 248))
        else:
            bg_grad.setColorAt(0.0, QColor(255, 255, 255, 248))
            bg_grad.setColorAt(1.0, QColor(250, 253, 251, 242))
        p.setBrush(bg_grad)
        base_border = QColor('#C2E2D0') if (self._hovered and self._clickable) else QColor('#DCEBE2')
        p.setPen(QPen(base_border, 1.15))
        p.drawRoundedRect(rect, r, r)

        # Liquid-glass top specular lip
        lip_path = QPainterPath()
        lip_path.moveTo(r, 1.5)
        lip_path.lineTo(self.width() - r, 1.5)
        p.setPen(QPen(QColor(255, 255, 255, 210), 1.4))
        p.drawPath(lip_path)

        # Pointer-aware specular border glow (glass.samasante.com / supahero Bento spotlight)
        if self._hovered and not self._reduce_motion and self._mouse_pos.x() >= 0:
            spot = QRadialGradient(self._mouse_pos, max(120.0, min(220.0, self.width() * 0.48)))
            c0 = QColor(self._accent)
            c0.setAlpha(155 if self._clickable else 95)
            c1 = QColor(self._accent)
            c1.setAlpha(0)
            spot.setColorAt(0.0, c0)
            spot.setColorAt(1.0, c1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(spot, 1.8))
            p.drawRoundedRect(rect, r, r)

            # Soft radial specular mist inside card near cursor
            mist = QRadialGradient(self._mouse_pos, 150.0)
            m0 = QColor(self._accent)
            m0.setAlpha(16 if self._clickable else 10)
            mist.setColorAt(0.0, m0)
            mist.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mist)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), r - 1, r - 1)
        p.end()


class PlantHeroCanvas(QWidget):
    """Living sunlit desk-planter artwork with state crossfade, gentle breathing & aqua droplets."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(190, 190)
        self.setMouseTracking(True)
        self._state = 'healthy'   # healthy | watering | dry | offline
        self._prev_state = 'healthy'
        self._blend = 1.0
        self._online = False
        self._pump = False
        self._reduce_motion = False
        self._phase = 0.0
        self._tilt_x = 0.0
        self._tilt_y = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(55)
        self._timer.timeout.connect(self._tick)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion:
            self._tilt_x = self._tilt_y = 0.0
            self._blend = 1.0
        self._sync_timer()
        self.update()

    def set_plant_state(self, *, online: bool, pump: bool = False, is_dry: bool = False) -> None:
        self._online = bool(online)
        self._pump = bool(pump) and self._online
        target = 'watering' if self._pump else ('dry' if (self._online and is_dry) else 'healthy')
        if target != self._state:
            self._prev_state = self._state
            self._state = target
            self._blend = 1.0 if self._reduce_motion else 0.0
        self._sync_timer()
        self.update()

    def _sync_timer(self) -> None:
        should_run = (
            (self._online or self._blend < 1.0)
            and not self._reduce_motion
            and self.isVisible()
            and not self.window().isMinimized()
        )
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
            self._phase = 0.0

    def _tick(self) -> None:
        self._phase = (self._phase + 0.075) % (2 * math.pi)
        if self._blend < 1.0:
            self._blend = min(1.0, self._blend + 0.12)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if not self._reduce_motion and self.width() > 0 and self.height() > 0:
            nx = (event.position().x() / self.width() - 0.5) * 2.0
            ny = (event.position().y() / self.height() - 0.5) * 2.0
            self._tilt_x = max(-1.0, min(1.0, nx)) * 4.5
            self._tilt_y = max(-1.0, min(1.0, ny)) * 3.5
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._tilt_x = self._tilt_y = 0.0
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
        cx, cy = w * 0.5, h * 0.52

        # Sunlit botanical backdrop halo (matches A1 & A2 morning sunlit glow)
        breath = math.sin(self._phase) if (self._online and not self._reduce_motion) else 0.0
        halo_r = min(w, h) * (0.48 + breath * 0.015)
        halo = QRadialGradient(cx + self._tilt_x * 0.6, cy - 6, halo_r)
        if not self._online:
            halo.setColorAt(0.0, QColor(220, 232, 225, 110))
            halo.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif self._pump:
            halo.setColorAt(0.0, QColor(172, 240, 236, 155))
            halo.setColorAt(0.65, QColor(216, 247, 236, 95))
            halo.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif self._state == 'dry':
            halo.setColorAt(0.0, QColor(252, 232, 188, 150))
            halo.setColorAt(1.0, QColor(255, 255, 255, 0))
        else:
            halo.setColorAt(0.0, QColor(200, 241, 214, 155))
            halo.setColorAt(0.65, QColor(232, 248, 237, 80))
            halo.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        # Soft table contact ellipse kissing bottom of ceramic pot
        pot_shadow = QRadialGradient(cx, h * 0.80, w * 0.25)
        pot_shadow.setColorAt(0.0, QColor(25, 65, 48, 34))
        pot_shadow.setColorAt(1.0, QColor(25, 65, 48, 0))
        p.setBrush(pot_shadow)
        p.drawEllipse(QRectF(cx - w * 0.25, h * 0.75, w * 0.50, h * 0.09))

        # Draw alpha-cutout plant with smooth state crossfade & gentle float
        size = int(min(w, h) * 0.86)
        float_y = breath * 2.2 if (self._online and not self._reduce_motion) else 0.0
        px_x = (w - size) / 2.0 + self._tilt_x
        px_y = (h - size) / 2.0 + float_y + self._tilt_y

        def _asset(st: str):
            return asset_pixmap(f'plant_{st}', size, dpr=2)

        if self._blend < 1.0 and self._prev_state != self._state:
            prev_pm = _asset(self._prev_state)
            if not prev_pm.isNull():
                p.setOpacity((1.0 - self._blend) * (1.0 if self._online else 0.72))
                p.drawPixmap(int(px_x), int(px_y), prev_pm)

        cur_pm = _asset(self._state)
        if not cur_pm.isNull():
            p.setOpacity(self._blend * (1.0 if self._online else 0.74))
            p.drawPixmap(int(px_x), int(px_y), cur_pm)
        p.setOpacity(1.0)

        # Live falling aqua droplets ONLY when physical pump is ON & motion enabled
        if self._pump and not self._reduce_motion:
            for idx, (ox, speed, delay) in enumerate([(-14, 1.0, 0.0), (4, 1.25, 0.35), (18, 0.95, 0.68)]):
                t = ((self._phase / (2 * math.pi)) * speed + delay) % 1.0
                dx = cx + ox + self._tilt_x
                dy = h * 0.38 + t * (h * 0.23)
                alpha = int(math.sin(t * math.pi) * 220)
                drop = QColor(42, 206, 200, alpha)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(drop)
                p.drawEllipse(QPointF(dx, dy), 3.4, 5.2)
                # Tiny splash ring near soil rim
                if t > 0.78:
                    rt = (t - 0.78) / 0.22
                    ring_c = QColor(36, 196, 190, int((1.0 - rt) * 165))
                    p.setPen(QPen(ring_c, 1.4))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QRectF(dx - 5 - rt * 10, h * 0.59 - 2, (5 + rt * 10) * 2, 5))
        p.end()


class CarouselProgressBar(QWidget):
    """4-capsule Spotlight Carousel indicator matching Image A1 & A2 top strip."""

    board_selected = Signal(int)

    def __init__(self, count: int = 4, parent=None):
        super().__init__(parent)
        self._count = count
        self._active = 0
        self._progress = 0.0
        self.setFixedSize(92, 16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, active: int, progress: float = 0.0) -> None:
        self._active = max(0, min(self._count - 1, active))
        self._progress = max(0.0, min(1.0, progress))
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            x = event.position().x()
            # Map click roughly to dot index
            cur_x = 4.0
            for i in range(self._count):
                w = 26.0 if i == self._active else 8.0
                if cur_x - 3 <= x <= cur_x + w + 3:
                    self.board_selected.emit(i)
                    break
                cur_x += w + 8.0
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = 4.0
        cy = self.height() / 2.0
        for i in range(self._count):
            if i == self._active:
                w = 26.0
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#CFECE0'))
                p.drawRoundedRect(QRectF(x, cy - 3.5, w, 7.0), 3.5, 3.5)
                fill_w = max(8.0, w * (0.28 + 0.72 * self._progress))
                grad = QLinearGradient(x, 0, x + w, 0)
                grad.setColorAt(0.0, QColor('#1EA972'))
                grad.setColorAt(1.0, QColor('#29C3B4'))
                p.setBrush(grad)
                p.drawRoundedRect(QRectF(x, cy - 3.5, fill_w, 7.0), 3.5, 3.5)
                x += w + 8.0
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#CBDCD2'))
                p.drawEllipse(QPointF(x + 4.0, cy), 4.0, 4.0)
                x += 8.0 + 8.0
        p.end()


class PreviewTile(GlassCard):
    """Compact clickable secondary board card on the right column of SpotlightStage."""

    selected = Signal(int)

    def __init__(self, board_index: int, icon_name: str, title: str, parent=None):
        super().__init__(parent, clickable=True, radius=18)
        self.board_index = board_index
        self._icon_name = icon_name
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.clicked.connect(lambda: self.selected.emit(self.board_index))

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.icon_box = QLabel()
        self.icon_box.setFixedSize(48, 48)
        self.icon_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_box.setStyleSheet('background:#eff8f3; border:1px solid #d9ece1; border-radius:14px;')
        self._set_icon(icon_name)
        top.addWidget(self.icon_box, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(2)
        col.setContentsMargins(0, 0, 0, 0)
        self.value_lbl = QLabel('—')
        self.value_lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.value_lbl.setStyleSheet('font-family:"Segoe UI","Microsoft YaHei UI"; font-size:25px; font-weight:700; color:#0f2e22; background:transparent;')
        self.sub_lbl = QLabel(title)
        self.sub_lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.sub_lbl.setStyleSheet('font-size:12px; color:#5a7569; background:transparent;')
        col.addStretch()
        col.addWidget(self.value_lbl)
        col.addWidget(self.sub_lbl)
        col.addStretch()
        top.addLayout(col, 1)
        root.addLayout(top)

        self.extra_slot = QVBoxLayout()
        self.extra_slot.setContentsMargins(0, 0, 0, 0)
        self.extra_slot.setSpacing(2)
        root.addLayout(self.extra_slot)
        root.addStretch()

    def _set_icon(self, name: str) -> None:
        self._icon_name = name
        pm = asset_pixmap(name, 34, dpr=2)
        if not pm.isNull():
            self.icon_box.setPixmap(pm)

    def set_tile_icon(self, name: str) -> None:
        if name != self._icon_name:
            self._set_icon(name)


def _stat_chip(icon_glyph: str, text: str) -> tuple[QFrame, QLabel]:
    chip = QFrame()
    chip.setStyleSheet('background:#f7fbf8; border:1px solid #d9eae0; border-radius:14px;')
    lay = QHBoxLayout(chip)
    lay.setContentsMargins(11, 6, 12, 6)
    lay.setSpacing(6)
    ic = QLabel()
    ic.setPixmap(icon(icon_glyph, '#1c9c6b', 15).pixmap(15, 15))
    ic.setStyleSheet('background:transparent; border:0;')
    lbl = QLabel(text)
    lbl.setStyleSheet('font-size:12px; font-weight:600; color:#1f4738; background:transparent; border:0;')
    lay.addWidget(ic)
    lay.addWidget(lbl)
    return chip, lbl


class SpotlightStage(QWidget):
    """4-Board Interactive Hero Spotlight Carousel + 3 Secondary Preview Cards (A1 & A2)."""

    BOARD_NAMES = ('温度看板', '土壤与浇水', '水泵与模式', '时钟与闹钟')
    CYCLE_MS = 7000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_board = 0
        self._auto_play = True
        self._pinned = False
        self._reduce_motion = False
        self._online = False
        self._has_fault = False
        self._hovered = False
        self._elapsed_ms = 0
        self._swap_anim: QPropertyAnimation | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # LEFT: Primary Hero Spotlight Glass Card (~65% width)
        self.hero_card = GlassCard(self, clickable=False, radius=22)
        self.hero_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        hero_v = QVBoxLayout(self.hero_card)
        hero_v.setContentsMargins(20, 14, 20, 16)
        hero_v.setSpacing(10)

        # Top Carousel Control Strip (exact A1 / A2 header bar)
        c_bar = QHBoxLayout()
        c_bar.setSpacing(10)
        self.carousel_dots = CarouselProgressBar(4)
        self.carousel_dots.board_selected.connect(lambda idx: self.select_board(idx, manual=True))
        c_bar.addWidget(self.carousel_dots)

        sep = QFrame()
        sep.setFixedSize(1, 14)
        sep.setStyleSheet('background:#d5e6dc; border:0;')
        c_bar.addWidget(sep)

        self.carousel_label = QLabel('看板轮播中 · 1/4')
        self.carousel_label.setStyleSheet('font-size:12px; color:#557265; font-weight:600; background:transparent;')
        c_bar.addWidget(self.carousel_label)
        c_bar.addStretch()

        self.play_pause_btn = QPushButton()
        self.play_pause_btn.setObjectName('pillIconBtn')
        self.play_pause_btn.setFixedSize(30, 28)
        self.play_pause_btn.setIcon(icon('pause', '#255543', 13))
        self.play_pause_btn.setToolTip('暂停 / 恢复看板自动轮播')
        self.play_pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_pause_btn.clicked.connect(self.toggle_autoplay)
        c_bar.addWidget(self.play_pause_btn)

        self.pin_btn = QPushButton()
        self.pin_btn.setObjectName('pillIconBtn')
        self.pin_btn.setFixedSize(30, 28)
        self.pin_btn.setCheckable(True)
        self.pin_btn.setIcon(icon('pin', '#255543', 13))
        self.pin_btn.setToolTip('固定当前放大看板（不自动切换）')
        self.pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin_btn.toggled.connect(self.set_pinned)
        c_bar.addWidget(self.pin_btn)
        hero_v.addLayout(c_bar)

        hair = QFrame()
        hair.setFixedHeight(1)
        hair.setStyleSheet('background:#ebf4ef; border:0;')
        hero_v.addWidget(hair)

        # 4 Swappable Hero Board Views
        self.hero_stack = QStackedWidget()
        self.hero_stack.setStyleSheet('background:transparent;')
        self._build_hero_temp()
        self._build_hero_soil()
        self._build_hero_pump()
        self._build_hero_clock()
        hero_v.addWidget(self.hero_stack, 1)
        root.addWidget(self.hero_card, 17)

        # RIGHT: 3 Secondary Preview Cards Column (~35% width)
        self.right_col = QVBoxLayout()
        self.right_col.setContentsMargins(0, 0, 0, 0)
        self.right_col.setSpacing(12)

        self.tiles: dict[int, PreviewTile] = {}
        self._build_preview_tiles()
        root.addLayout(self.right_col, 9)

        self._sync_tiles_visibility()

        # Smooth carousel tick timer (100ms increments for silky capsule progress bar)
        self._cycle_timer = QTimer(self)
        self._cycle_timer.setInterval(100)
        self._cycle_timer.timeout.connect(self._on_cycle_tick)

    def _build_hero_temp(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 4, 2, 2)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        t = QLabel('实时温度')
        t.setObjectName('heroTitle')
        hdr.addWidget(t)
        self.hero_temp_pill = QLabel('DS18B20 · 等待连接')
        self.hero_temp_pill.setProperty('pill', True)
        hdr.addWidget(self.hero_temp_pill)
        hdr.addStretch()
        lay.addLayout(hdr)

        mid = QHBoxLayout()
        mid.setSpacing(8)
        self.temp_arc = TempArcGauge()
        mid.addWidget(self.temp_arc, 11)
        self.plant_hero_temp = PlantHeroCanvas()
        mid.addWidget(self.plant_hero_temp, 11)
        lay.addLayout(mid, 1)

        pills = QHBoxLayout()
        pills.setSpacing(10)
        c1, self.temp_chip_env = _stat_chip('leaf', '等待数据')
        c2, self.temp_chip_delta = _stat_chip('diagnostics', '今日波动 —')
        c3, self.temp_chip_sample = _stat_chip('overview', '采样待机')
        for c in (c1, c2, c3):
            pills.addWidget(c, 1)
        lay.addLayout(pills)
        self.hero_stack.addWidget(w)

    def _build_hero_soil(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 4, 2, 2)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        t = QLabel('土壤墒情与浇水状态')
        t.setObjectName('heroTitle')
        hdr.addWidget(t)
        self.hero_soil_pill = QLabel('ADC0832 · 等待连接')
        self.hero_soil_pill.setProperty('pill', True)
        hdr.addWidget(self.hero_soil_pill)
        hdr.addStretch()
        lay.addLayout(hdr)

        mid = QHBoxLayout()
        mid.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addStretch()

        val_row = QHBoxLayout()
        val_row.setSpacing(12)
        soil_ic = QLabel()
        soil_ic.setPixmap(asset_pixmap('stat_soil', 46, dpr=2))
        val_row.addWidget(soil_ic)
        self.hero_soil_val = QLabel('—')
        self.hero_soil_val.setObjectName('heroValue')
        val_row.addWidget(self.hero_soil_val)
        val_row.addStretch()
        left.addLayout(val_row)

        self.hero_soil_action_pill = QLabel('等待有效土壤采样')
        self.hero_soil_action_pill.setProperty('pill', True)
        self.hero_soil_action_pill.setStyleSheet(
            'background:#e3f7f5; color:#127572; border:1px solid #b5e6e3; '
            'border-radius:13px; padding:5px 14px; font-size:13px; font-weight:700;'
        )
        left.addWidget(self.hero_soil_action_pill, 0, Qt.AlignmentFlag.AlignLeft)

        # Primary AdcThresholdGauge (referenced directly by MainWindow.adc_gauge for tests!)
        self.hero_adc_gauge = AdcThresholdGauge(compact=False)
        left.addWidget(self.hero_adc_gauge)
        left.addStretch()
        mid.addLayout(left, 13)

        self.plant_hero_soil = PlantHeroCanvas()
        mid.addWidget(self.plant_hero_soil, 10)
        lay.addLayout(mid, 1)

        pills = QHBoxLayout()
        pills.setSpacing(10)
        c1, self.soil_chip_state = _stat_chip('leaf', '墒情 —')
        c2, self.soil_chip_pump = _stat_chip('water', '水泵停止')
        c3, self.soil_chip_dir = _stat_chip('params', '极性 —')
        for c in (c1, c2, c3):
            pills.addWidget(c, 1)
        lay.addLayout(pills)
        self.hero_stack.addWidget(w)

    def _build_hero_pump(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 4, 2, 2)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        t = QLabel('自动养护与水泵执行')
        t.setObjectName('heroTitle')
        hdr.addWidget(t)
        self.hero_pump_pill = QLabel('本地控制 · 离线')
        self.hero_pump_pill.setProperty('pill', True)
        hdr.addWidget(self.hero_pump_pill)
        hdr.addStretch()
        lay.addLayout(hdr)

        mid = QHBoxLayout()
        mid.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addStretch()

        row = QHBoxLayout()
        row.setSpacing(12)
        self.hero_mode_icon = QLabel()
        self.hero_mode_icon.setPixmap(asset_pixmap('stat_auto', 48, dpr=2))
        row.addWidget(self.hero_mode_icon)
        col = QVBoxLayout()
        self.hero_mode_val = QLabel('—')
        self.hero_mode_val.setObjectName('heroValue')
        self.hero_mode_sub = QLabel('等待实时遥测')
        self.hero_mode_sub.setObjectName('muted')
        col.addWidget(self.hero_mode_val)
        col.addWidget(self.hero_mode_sub)
        row.addLayout(col, 1)
        left.addLayout(row)

        self.hero_pump_bar = QProgressBar()
        self.hero_pump_bar.setObjectName('pumpBar')
        self.hero_pump_bar.setRange(0, 100)
        self.hero_pump_bar.setValue(0)
        self.hero_pump_bar.setTextVisible(False)
        left.addWidget(self.hero_pump_bar)

        self.hero_pump_detail = QLabel('剩余 —  ·  冷却 —  ·  本轮 — 次')
        self.hero_pump_detail.setStyleSheet('font-size:12px; font-weight:600; color:#315849;')
        left.addWidget(self.hero_pump_detail)
        left.addStretch()
        mid.addLayout(left, 11)

        # Preserve DeviceSchematicWidget live right inside Board 2!
        self.device_schematic = DeviceSchematicWidget()
        self.device_schematic.setProperty('stage_hosted', True)
        mid.addWidget(self.device_schematic, 12)
        lay.addLayout(mid, 1)

        pills = QHBoxLayout()
        pills.setSpacing(10)
        c1, self.pump_chip_left = _stat_chip('water', '浇水剩余 —')
        c2, self.pump_chip_cool = _stat_chip('clock', '冷却 00:00')
        c3, self.pump_chip_count = _stat_chip('overview', '本轮 0 次')
        for c in (c1, c2, c3):
            pills.addWidget(c, 1)
        lay.addLayout(pills)
        self.hero_stack.addWidget(w)

    def _build_hero_clock(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 4, 2, 2)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        t = QLabel('桌面时钟与本地闹钟')
        t.setObjectName('heroTitle')
        hdr.addWidget(t)
        self.hero_clock_pill = QLabel('DS1302 · 等待连接')
        self.hero_clock_pill.setProperty('pill', True)
        hdr.addWidget(self.hero_clock_pill)
        hdr.addStretch()
        lay.addLayout(hdr)

        mid = QHBoxLayout()
        mid.setSpacing(18)
        self.clock_dial = LiveClockDialWidget()
        mid.addWidget(self.clock_dial, 0, Qt.AlignmentFlag.AlignVCenter)

        right = QVBoxLayout()
        right.setSpacing(8)
        right.addStretch()
        self.hero_clock_val = QLabel('—:—')
        self.hero_clock_val.setObjectName('heroValue')
        right.addWidget(self.hero_clock_val)

        alarm_row = QHBoxLayout()
        alarm_row.setSpacing(10)
        self.alarm_ring = AlarmRingWidget()
        self.alarm_ring.setProperty('stage_hosted', True)
        alarm_row.addWidget(self.alarm_ring)
        ac = QVBoxLayout()
        self.hero_alarm_sched = QLabel('闹钟 —')
        self.hero_alarm_sched.setStyleSheet('font-size:15px; font-weight:700; color:#183a2d;')
        self.hero_alarm_phase = QLabel('等待时钟快照')
        self.hero_alarm_phase.setObjectName('muted')
        ac.addWidget(self.hero_alarm_sched)
        ac.addWidget(self.hero_alarm_phase)
        alarm_row.addLayout(ac, 1)
        right.addLayout(alarm_row)
        right.addStretch()
        mid.addLayout(right, 1)
        lay.addLayout(mid, 1)

        pills = QHBoxLayout()
        pills.setSpacing(10)
        c1, self.clock_chip_rtc = _stat_chip('clock', 'RTC —')
        c2, self.clock_chip_nv = _stat_chip('archive', '24C02 —')
        c3, self.clock_chip_mute = _stat_chip('params', '声音 —')
        for c in (c1, c2, c3):
            pills.addWidget(c, 1)
        lay.addLayout(pills)
        self.hero_stack.addWidget(w)

    def _build_preview_tiles(self) -> None:
        # Tile 0: Temperature
        t0 = PreviewTile(0, 'stat_temp', '实时温度 · DS18B20')
        t0.set_accent('#1EA972')
        self.tile_temp_pill = QLabel('等待连接')
        self.tile_temp_pill.setProperty('pill', True)
        self.tile_temp_pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.tile_temp_pill.setFixedHeight(26)
        t0.extra_slot.addWidget(self.tile_temp_pill, 0, Qt.AlignmentFlag.AlignLeft)
        self.tiles[0] = t0

        # Tile 1: Soil ADC (with compact fluid threshold gauge matching Image A1!)
        t1 = PreviewTile(1, 'stat_soil', '土壤 ADC · 待机')
        t1.set_accent('#24B4B0')
        self.tile_adc_gauge = AdcThresholdGauge(compact=True)
        t1.extra_slot.addWidget(self.tile_adc_gauge)
        self.tiles[1] = t1

        # Tile 2: Pump & Mode (matches Image A1 middle-right card!)
        t2 = PreviewTile(2, 'stat_auto', '模式与水泵')
        t2.set_accent('#24B4B0')
        self.tile_pump_pill = QLabel('等待有效数据')
        self.tile_pump_pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.tile_pump_pill.setFixedHeight(26)
        self.tile_pump_pill.setStyleSheet(
            'background:#f1f8f4; color:#4b685c; border:1px solid #d9eae0; '
            'border-radius:11px; padding:2px 11px; font-size:11px; font-weight:600;'
        )
        t2.extra_slot.addWidget(self.tile_pump_pill, 0, Qt.AlignmentFlag.AlignLeft)
        self.tiles[2] = t2

        # Tile 3: Clock & Alarm (matches Image A1 bottom-right card!)
        t3 = PreviewTile(3, 'stat_alarm', 'DS1302 实时时钟')
        t3.set_accent('#E59838')
        self.tile_alarm_pill = QLabel('闹钟 —')
        self.tile_alarm_pill.setProperty('pill', True)
        self.tile_alarm_pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.tile_alarm_pill.setFixedHeight(26)
        t3.extra_slot.addWidget(self.tile_alarm_pill, 0, Qt.AlignmentFlag.AlignLeft)
        self.tiles[3] = t3

        for idx in range(4):
            self.tiles[idx].selected.connect(lambda b: self.select_board(b, manual=True))
            self.right_col.addWidget(self.tiles[idx], 1)

    def _sync_tiles_visibility(self) -> None:
        for idx, tile in self.tiles.items():
            tile.setVisible(idx != self._active_board)

    def select_board(self, index: int, *, manual: bool = False) -> None:
        index = index % 4
        if index == self._active_board:
            self._elapsed_ms = 0
            self.carousel_dots.set_state(self._active_board, 0.0)
            return
        self._active_board = index
        self._elapsed_ms = 0
        self.hero_stack.setCurrentIndex(index)
        self._sync_tiles_visibility()
        self._update_carousel_caption()
        self.carousel_dots.set_state(self._active_board, 0.0)

        if not self._reduce_motion and self.isVisible():
            cur = self.hero_stack.currentWidget()
            if cur is not None:
                eff = cur.graphicsEffect()
                if not isinstance(eff, QGraphicsOpacityEffect):
                    eff = QGraphicsOpacityEffect(cur)
                    cur.setGraphicsEffect(eff)
                if self._swap_anim is not None:
                    self._swap_anim.stop()
                eff.setOpacity(0.55)
                anim = QPropertyAnimation(eff, b'opacity', self)
                anim.setDuration(220)
                anim.setStartValue(0.55)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.finished.connect(lambda w=cur: w.setGraphicsEffect(None))
                self._swap_anim = anim
                anim.start()

    def toggle_autoplay(self) -> None:
        self._auto_play = not self._auto_play
        self.play_pause_btn.setIcon(icon('pause' if self._auto_play else 'play', '#255543', 13))
        if self._auto_play and self._pinned:
            self.pin_btn.setChecked(False)
        self._update_carousel_caption()
        self._sync_cycle_timer()

    def set_pinned(self, pinned: bool) -> None:
        self._pinned = bool(pinned)
        self._update_carousel_caption()
        self._sync_cycle_timer()

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self.hero_card.set_reduce_motion(self._reduce_motion)
        for t in self.tiles.values():
            t.set_reduce_motion(self._reduce_motion)
        self.temp_arc.set_reduce_motion(self._reduce_motion)
        self.hero_adc_gauge.set_reduce_motion(self._reduce_motion)
        self.tile_adc_gauge.set_reduce_motion(self._reduce_motion)
        self.plant_hero_temp.set_reduce_motion(self._reduce_motion)
        self.plant_hero_soil.set_reduce_motion(self._reduce_motion)
        self.device_schematic.set_reduce_motion(self._reduce_motion)
        self.alarm_ring.set_reduce_motion(self._reduce_motion)
        if self._reduce_motion and self._swap_anim is not None:
            self._swap_anim.stop()
        self._update_carousel_caption()
        self._sync_cycle_timer()

    def set_telemetry_active(self, *, online: bool, has_fault: bool = False,
                             pump_started: bool = False, alarm_ringing: bool = False) -> None:
        self._online = bool(online)
        self._has_fault = bool(has_fault)
        if not self._pinned and self._online and not self._has_fault:
            if pump_started and self._active_board != 1:
                self.select_board(1, manual=False)
            elif alarm_ringing and self._active_board != 3:
                self.select_board(3, manual=False)
        self._update_carousel_caption()
        self._sync_cycle_timer()

    def _update_carousel_caption(self) -> None:
        idx_str = f'{self._active_board + 1}/4'
        if self._pinned:
            text = f'已固定 · {self.BOARD_NAMES[self._active_board]} ({idx_str})'
        elif self._reduce_motion:
            text = f'静态模式 · {self.BOARD_NAMES[self._active_board]} ({idx_str})'
        elif not self._auto_play:
            text = f'轮播已暂停 · {idx_str}'
        elif not self._online:
            text = f'等待数据 · {self.BOARD_NAMES[self._active_board]} ({idx_str})'
        elif self._has_fault:
            text = f'异常聚焦 · {idx_str}'
        else:
            text = f'看板轮播中 · {idx_str}'
        self.carousel_label.setText(text)

    def _sync_cycle_timer(self) -> None:
        should_run = (
            self._auto_play
            and not self._pinned
            and not self._reduce_motion
            and self._online
            and not self._has_fault
            and not self._hovered
            and self.isVisible()
            and not self.window().isMinimized()
        )
        if should_run and not self._cycle_timer.isActive():
            self._cycle_timer.start()
        elif not should_run and self._cycle_timer.isActive():
            self._cycle_timer.stop()

    def _on_cycle_tick(self) -> None:
        self._elapsed_ms += 100
        if self._elapsed_ms >= self.CYCLE_MS:
            self.select_board((self._active_board + 1) % 4, manual=False)
        else:
            self.carousel_dots.set_state(self._active_board, self._elapsed_ms / self.CYCLE_MS)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._sync_cycle_timer()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._sync_cycle_timer()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_cycle_timer()

    def set_stage_visible(self, visible: bool) -> None:
        self.device_schematic.setProperty('stage_hosted', bool(visible))
        self.alarm_ring.setProperty('stage_hosted', bool(visible))
        self.device_schematic._sync_timer()
        self.alarm_ring._sync_timer()
        if not visible:
            self._cycle_timer.stop()
        else:
            self._sync_cycle_timer()

    def hideEvent(self, event) -> None:
        self._cycle_timer.stop()
        self.device_schematic._sync_timer()
        self.alarm_ring._sync_timer()
        super().hideEvent(event)
