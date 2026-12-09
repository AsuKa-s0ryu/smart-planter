"""CareBloom V3.2 Horizon Spotlight Carousel Stage — 1:1 A1 & A2 match + layered glass & fluid micro-interactions."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from services.care_state import SOIL_NAMES, TEMP_STATUS, interpret
from ui.assets import asset_pixmap
from ui.components import TactileCeramicButton, duration, glyph_icon, icon_pixmap, label, local_time
from ui.gauges import (
    StepGlassCard, ThreeJadeDropsBar, TideProgressBar, WarmDualTrendPreview, WarmGlassCard,
    WarmSparklineWidget, WarmTempArcGauge,
)
from ui.plant_scene import BotanicalCareScene
from ui.theme import repolish


class _CarouselDots(QWidget):
    """P.p #20 Swimming Pill Pagination — active Bamboo Jade capsule glides & morphs smoothly, clickable."""

    dot_clicked = Signal(int)

    def __init__(self, count: int = 4, parent=None):
        super().__init__(parent)
        self._count = count
        self._active = 0
        self._reduce_motion = False
        self._weights = [1.0 if i == 0 else 0.0 for i in range(count)]
        self._start_weights = list(self._weights)
        self._target_weights = list(self._weights)
        self._rects: list[QRectF] = []
        self.setFixedSize(122, 18)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._on_anim)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
            self._weights = list(self._target_weights)
            self.update()

    def set_active(self, idx: int, *, animate: bool = True) -> None:
        idx = max(0, min(self._count - 1, idx))
        self._active = idx
        self._target_weights = [1.0 if i == idx else 0.0 for i in range(self._count)]
        if not animate or self._reduce_motion or not self.isVisible():
            self._anim.stop()
            self._weights = list(self._target_weights)
            self.update()
            return
        self._start_weights = list(self._weights)
        self._anim.stop()
        self._anim.start()

    def _on_anim(self, val) -> None:
        t = float(val)
        self._weights = [
            s + (e - s) * t for s, e in zip(self._start_weights, self._target_weights)
        ]
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pt = event.position()
            for i, r in enumerate(self._rects):
                if r.adjusted(-3, -4, 3, 4).contains(pt):
                    self.dot_clicked.emit(i)
                    break
        super().mouseReleaseEvent(event)

    def hideEvent(self, event) -> None:
        self._anim.stop()
        self._weights = list(self._target_weights)
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = 2.0
        self._rects = []
        c_off = QColor("#E3DAC9")
        c_on = QColor("#2D7350")
        for i in range(self._count):
            wt = max(0.0, min(1.0, self._weights[i]))
            w = 17.0 + 22.0 * wt
            col = QColor(
                int(c_off.red() + (c_on.red() - c_off.red()) * wt),
                int(c_off.green() + (c_on.green() - c_off.green()) * wt),
                int(c_off.blue() + (c_on.blue() - c_off.blue()) * wt),
            )
            rect = QRectF(x, 4.5, w, 9.0)
            self._rects.append(rect)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(rect, 4.5, 4.5)
            if wt > 0.35:
                sheen = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.center().y())
                sheen.setColorAt(0.0, QColor(255, 255, 255, int(92 * wt)))
                sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(sheen)
                p.drawRoundedRect(rect.adjusted(1.0, 0.5, -1.0, -4.5), 2.5, 2.5)
            x += w + 7.0
        p.end()


class _FiveMiniDots(QWidget):
    """5-dot rhythm micro-indicator on Carousel Card 3 (matches A1/A2)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(74, 14)
        self._phase = -1
        self._paused = True

    def set_state(self, phase: int, paused: bool) -> None:
        self._phase = phase
        self._paused = bool(paused)
        self.update()

    def paintEvent(self, _event) -> None:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(5):
            if self._paused or self._phase < 0:
                col = QColor("#D5CFC3")
            elif i == self._phase:
                col = QColor("#2E7351")
            elif i < self._phase:
                col = QColor("#8BC09A")
            else:
                col = QColor("#E5DFD2")
            p.setBrush(col)
            p.drawEllipse(QRectF(2.0 + i * 14.0, 2.5, 9.0, 9.0))
        p.end()


def _icon_label(asset_name: str, size: int = 24) -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    px = asset_pixmap(asset_name, size)
    if not px.isNull():
        lbl.setPixmap(px)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class HorizonSpotlightHome(QWidget):
    """CareBloom V3.1 HomePage reproducing A1 & A2 1:1 with honest live/empty states."""

    remote_drawer_requested = Signal()

    BOARD_NAMES = ("此刻安康", "温润体感", "养护节律", "补水守护")
    STEP_DEFS = (
        ("step_detect", "1 检测植物", "读取温湿"),
        ("step_dry_confirm", "2 确认干燥", "持续 10 秒"),
        ("step_water", "3 安全补水", "硬限时保护"),
        ("step_absorb", "4 等待吸收", "防过量浇水"),
        ("step_recheck", "5 重新检查", "核实润泽"),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_board = 0
        self._pinned = False
        self._paused_by_user = False
        self._locked_by_alert = True
        self._hovered_stage = False
        self._reduce_motion = False
        self._online = False
        self._trend_expanded = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # ==================== 1. UPPER HORIZON SPOTLIGHT CARD (A1/A2 Hero) ====================
        self.status_panel = WarmGlassCard(clickable=False, radius=24, glass_level="hero")
        self.status_panel.setProperty("role", "status")
        self.status_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        stage_outer = QVBoxLayout(self.status_panel)
        stage_outer.setContentsMargins(4, 3, 4, 5)
        stage_outer.setSpacing(0)

        # Shared Carousel Control Bar widget — dynamically placed in Board 0 right-column (A1) OR full-top on Boards 1..3 (A2)!
        self._carousel_bar = WarmGlassCard(clickable=False, radius=22, glass_level="chip")
        self._carousel_bar.setFixedHeight(48)
        cb_row = QHBoxLayout(self._carousel_bar)
        cb_row.setContentsMargins(16, 4, 9, 5)
        cb_row.setSpacing(10)
        self._dots = _CarouselDots(4)
        self._dots.dot_clicked.connect(self._on_card_clicked)
        cb_row.addWidget(self._dots)
        self._carousel_lbl = label("养心看板轮播 · 1/4", "secondary")
        self._carousel_lbl.setWordWrap(False)
        self._carousel_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #4A5E51;")
        cb_row.addWidget(self._carousel_lbl)
        cb_row.addStretch(1)

        self.pause_carousel_btn = TactileCeramicButton("")
        self.pause_carousel_btn.setProperty("role", "iconCircle")
        self.pause_carousel_btn.setIcon(glyph_icon("pause", "#2A4336", 15))
        self.pause_carousel_btn.setIconSize(QSize(15, 15))
        self.pause_carousel_btn.setCheckable(True)
        self.pause_carousel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_carousel_btn.setToolTip("暂停或恢复看板轮播")
        self.pause_carousel_btn.setAccessibleName("暂停或恢复养心看板轮播")
        self.pause_carousel_btn.toggled.connect(self._toggle_pause_carousel)

        self.pin_carousel_btn = TactileCeramicButton("")
        self.pin_carousel_btn.setProperty("role", "iconCircle")
        self.pin_carousel_btn.setIcon(glyph_icon("pin", "#2A4336", 15))
        self.pin_carousel_btn.setIconSize(QSize(15, 15))
        self.pin_carousel_btn.setCheckable(True)
        self.pin_carousel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin_carousel_btn.setToolTip("钉选当前放大的看板")
        self.pin_carousel_btn.setAccessibleName("钉选当前看板")
        self.pin_carousel_btn.toggled.connect(self._toggle_pin_carousel)

        cb_row.addWidget(self.pause_carousel_btn)
        cb_row.addWidget(self.pin_carousel_btn)

        # Top carousel host for Boards 1..3 (hidden when Board 0 hosts carousel bar inside its right column!)
        self._top_bar_host = QWidget()
        self._top_bar_layout = QVBoxLayout(self._top_bar_host)
        self._top_bar_layout.setContentsMargins(18, 12, 18, 0)
        self._top_bar_layout.setSpacing(0)
        stage_outer.addWidget(self._top_bar_host)

        # Stacked Spotlight Boards with OutQuart fluid crossfade
        self.board_stack = QStackedWidget()
        self.board_stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._fade_effect = QGraphicsOpacityEffect(self.board_stack)
        self._fade_effect.setOpacity(1.0)
        self.board_stack.setGraphicsEffect(self._fade_effect)
        self._fade_anim = QPropertyAnimation(self._fade_effect, b"opacity", self)
        self._fade_anim.setDuration(260)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutQuart)

        self._build_board_0_wellness()
        self._build_board_1_climate()
        self._build_board_2_rhythm()
        self._build_board_3_guard()
        stage_outer.addWidget(self.board_stack, 1)
        root.addWidget(self.status_panel, 6)

        # ==================== 2. MIDDLE HORIZONTAL 4-CARD CAROUSEL STRIP (A1/A2) ====================
        self._strip_grid = QGridLayout()
        self._strip_grid.setHorizontalSpacing(14)
        self._strip_grid.setVerticalSpacing(10)
        self._preview_cards: list[WarmGlassCard] = []
        self._build_preview_strip()
        root.addLayout(self._strip_grid, 0)

        # ==================== 3. BOTTOM COLLAPSIBLE PEEK BAR & A2 DUAL TREND DRAWER ====================
        self.peek_card = WarmGlassCard(clickable=False, radius=20)
        peek_outer = QVBoxLayout(self.peek_card)
        peek_outer.setContentsMargins(20, 12, 18, 14)
        peek_outer.setSpacing(10)

        self._peek_bar_row = QWidget()
        peek_row = QHBoxLayout(self._peek_bar_row)
        peek_row.setContentsMargins(0, 0, 0, 0)
        peek_row.setSpacing(14)
        self.sparkline = WarmSparklineWidget()
        peek_row.addWidget(self.sparkline, 0, Qt.AlignmentFlag.AlignVCenter)

        div = QFrame()
        div.setFrameShape(QFrame.Shape.VLine)
        div.setStyleSheet("color: #E2DACB;")
        div.setFixedHeight(26)
        peek_row.addWidget(div)

        self.latest = label("尚未收到可确认的设备事件。", "secondary")
        self.latest.setStyleSheet("font-size: 16px; color: #2D4236; font-weight: 700;")
        peek_row.addWidget(self.latest, 1)

        self.peek_toggle_btn = TactileCeramicButton("展开趋势与日记")
        self.peek_toggle_btn.setProperty("role", "utilPill")
        self.peek_toggle_btn.setIcon(glyph_icon("chevron_up", "#2A4033", 15))
        self.peek_toggle_btn.setIconSize(QSize(15, 15))
        self.peek_toggle_btn.setCheckable(True)
        self.peek_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.peek_toggle_btn.setAccessibleName("展开或收起首页趋势与养护日记")
        self.peek_toggle_btn.toggled.connect(self._toggle_trend_drawer)
        peek_row.addWidget(self.peek_toggle_btn)
        peek_outer.addWidget(self._peek_bar_row)

        # Collapsible A2-exact unified dual-curve trend drawer with smooth OutQuart reveal!
        self.trend_drawer = QWidget()
        self._trend_opacity = QGraphicsOpacityEffect(self.trend_drawer)
        self._trend_opacity.setOpacity(1.0)
        self.trend_drawer.setGraphicsEffect(self._trend_opacity)
        self._trend_anim = QPropertyAnimation(self._trend_opacity, b"opacity", self)
        self._trend_anim.setDuration(220)
        self._trend_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        td_layout = QVBoxLayout(self.trend_drawer)
        td_layout.setContentsMargins(0, 2, 0, 0)
        td_layout.setSpacing(6)
        td_hdr = QHBoxLayout()
        td_hdr.setSpacing(10)
        td_hdr.addWidget(_icon_label("act_motion", 24))
        td_title = label("今日温润趋势", "heading")
        td_title.setWordWrap(False)
        td_title.setStyleSheet("font-size: 19px; font-weight: 700; color: #1C3125;")
        td_hdr.addWidget(td_title)
        td_pill = label("已记录时段", "caption")
        td_pill.setWordWrap(False)
        td_pill.setProperty("pill", True)
        td_pill.setProperty("compactPill", True)
        td_pill.setProperty("tone", "normal")
        td_hdr.addWidget(td_pill)
        td_hdr.addStretch(1)
        self.latest_note = label("未连接时段保持断开，不虚构曲线", "caption")
        self.latest_note.setWordWrap(False)
        td_hdr.addWidget(self.latest_note)
        td_layout.addLayout(td_hdr)

        self.home_chart = WarmDualTrendPreview()
        td_layout.addWidget(self.home_chart)
        self.trend_drawer.hide()
        peek_outer.addWidget(self.trend_drawer)
        root.addWidget(self.peek_card, 0)

        # Gentle 9-second elder-friendly auto-rotation timer
        self._carousel_timer = QTimer(self)
        self._carousel_timer.setInterval(9000)
        self._carousel_timer.timeout.connect(self._auto_advance)

        self.set_active_board(0, animate=False)
        self._place_preview_strip()
        self.set_snapshot(None, False)

    # ---------- Board 0: 此刻安康总览 (A1 Exact 1:1 Layout!) ----------
    def _build_board_0_wellness(self) -> None:
        w = QWidget()
        self.hero_grid = QGridLayout(w)
        self.hero_grid.setContentsMargins(0, 0, 24, 0)
        self.hero_grid.setHorizontalSpacing(22)
        self.hero_grid.setVerticalSpacing(12)

        # Left ~41% full-bleed morning sunlit celadon planter!
        self.plant_scene = BotanicalCareScene()

        # Right ~59% structured column: carousel pill -> status pill -> 36px headline -> subtitle -> 下一步 -> 3 tall stat pills
        self.hero_text_box = QWidget()
        ht = QVBoxLayout(self.hero_text_box)
        ht.setContentsMargins(0, 16, 0, 18)
        ht.setSpacing(13)

        self._b0_bar_host = QVBoxLayout()
        self._b0_bar_host.setContentsMargins(0, 0, 0, 4)
        ht.addLayout(self._b0_bar_host)

        # Unified A1 hero status capsule hosting check/state icon INSIDE the sage glass pill!
        badge_row = QHBoxLayout()
        badge_row.setSpacing(0)
        self._hero_pill_frame = QFrame()
        self._hero_pill_frame.setProperty("role", "heroStatusPill")
        self._hero_pill_frame.setProperty("tone", "offline")
        hp_row = QHBoxLayout(self._hero_pill_frame)
        hp_row.setContentsMargins(12, 4, 15, 4)
        hp_row.setSpacing(8)
        self.status_icon = QLabel()
        self.status_icon.setFixedSize(20, 20)
        self.status_icon.setPixmap(icon_pixmap("check_filled", color="#3A8E5F", size=20))
        self.status_badge = label("当前未知", "secondary")
        self.status_badge.setWordWrap(False)
        self.status_badge.setStyleSheet("font-size: 16px; font-weight: 700; color: #4E5E53;")
        hp_row.addWidget(self.status_icon, 0, Qt.AlignmentFlag.AlignVCenter)
        hp_row.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        badge_row.addWidget(self._hero_pill_frame)
        badge_row.addStretch(1)
        ht.addLayout(badge_row)

        self.title = label("暂时无法获取设备数据，当前状态未知。", "stateTitle")
        self.title.setAccessibleName("当前养护结论")
        ht.addWidget(self.title)

        self.explanation = label("请先确认设备与电脑的蓝牙连接。", "secondary")
        self.explanation.setStyleSheet("font-size: 18px; color: #526458;")
        ht.addWidget(self.explanation)

        # A1-exact olive-cream Next Step box with standalone rounded vertical green pill bar!
        self.action_box = QFrame()
        self.action_box.setProperty("role", "actionStripBox")
        ab_row = QHBoxLayout(self.action_box)
        ab_row.setContentsMargins(14, 12, 16, 12)
        ab_row.setSpacing(14)
        self._action_bar = QFrame()
        self._action_bar.setFixedSize(7, 30)
        self._action_bar.setStyleSheet("background: #2E7A52; border-radius: 3.5px;")
        ab_row.addWidget(self._action_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        self.action = label("下一步：检查设备供电与蓝牙连接。", "actionStrip")
        ab_row.addWidget(self.action, 1)
        ht.addWidget(self.action_box)

        self.details = label("", "secondary")
        self.details.setStyleSheet("font-size: 14px; color: #596A5E;")
        self.details.hide()
        ht.addWidget(self.details)

        # 3 Large Elevated Porcelain Stat Pills evenly distributed across right column (exact A1!)
        pills_row = QHBoxLayout()
        pills_row.setSpacing(12)
        self._b0_temp_chip, self._b0_temp_lbl = self._make_stat_chip("stat_temp", "—")
        self._b0_soil_chip, self._b0_soil_lbl = self._make_stat_chip("stat_soil", "土壤未知")
        self._b0_water_chip, self._b0_water_lbl = self._make_stat_chip("stat_watering", "本轮补水 —")
        pills_row.addWidget(self._b0_temp_chip, 1)
        pills_row.addWidget(self._b0_soil_chip, 1)
        pills_row.addWidget(self._b0_water_chip, 1)
        ht.addLayout(pills_row)
        ht.addStretch(1)

        self._place_hero()
        self.board_stack.addWidget(w)

    def _make_stat_chip(self, icon_name: str, initial_text: str) -> tuple[WarmGlassCard, QLabel]:
        chip = WarmGlassCard(clickable=False, radius=18, glass_level="chip")
        chip.setMinimumHeight(56)
        hl = QHBoxLayout(chip)
        hl.setContentsMargins(14, 8, 14, 10)
        hl.setSpacing(9)
        hl.addStretch(1)
        hl.addWidget(_icon_label(icon_name, 28))
        txt = label(initial_text)
        txt.setWordWrap(False)
        txt.setStyleSheet("font-size: 17px; font-weight: 700; color: #203428;")
        hl.addWidget(txt)
        hl.addStretch(1)
        return chip, txt

    # ---------- Board 1: 温润环境体感 (A2 Exact 1:1 Layout!) ----------
    def _build_board_1_climate(self) -> None:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 12, 24, 16)
        layout.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        hdr_title = label("温润环境体感", "heading")
        hdr_title.setStyleSheet("font-size: 26px; font-weight: 700; color: #1C3125;")
        hdr.addWidget(hdr_title)
        self.temp_pill = label("等待数据", "secondary")
        self.temp_pill.setWordWrap(False)
        self.temp_pill.setProperty("pill", True)
        self.temp_pill.setProperty("tone", "offline")
        hdr.addWidget(self.temp_pill)
        hdr.addStretch(1)
        layout.addLayout(hdr)

        body = QHBoxLayout()
        body.setSpacing(14)

        # Left: Big Sunrise Temperature Comfort Arc
        self.temp_arc = WarmTempArcGauge()
        body.addWidget(self.temp_arc, 5)

        # Center: Large Synchronized 3D Potted Plant
        self.mini_plant = BotanicalCareScene(compact=True)
        body.addWidget(self.mini_plant, 3, Qt.AlignmentFlag.AlignCenter)

        # Right: Oversized Chinese Soil State + Warm Confirm Pill + Calm Subtitle (exact A2!)
        soil_box = QVBoxLayout()
        soil_box.setSpacing(12)
        soil_box.addStretch(1)
        s_top = QHBoxLayout()
        s_top.setSpacing(10)
        s_top.addWidget(_icon_label("stat_soil", 46))
        self.soil = label("土壤未知", "soil")
        self.soil.setWordWrap(False)
        s_top.addWidget(self.soil)
        s_top.addStretch(1)
        soil_box.addLayout(s_top)

        self.soil_pill = label("当前未知", "secondary")
        self.soil_pill.setWordWrap(False)
        self.soil_pill.setProperty("pill", True)
        self.soil_pill.setProperty("heroPill", True)
        self.soil_pill.setProperty("tone", "offline")
        soil_box.addWidget(self.soil_pill, 0, Qt.AlignmentFlag.AlignLeft)

        self.auto = label("自动养护状态：当前未知", "secondary")
        self.auto.setStyleSheet("font-size: 15px; font-weight: 600; color: #364B3E;")
        self.temp_note = label("等待有效设备数据", "caption")
        self.soil_note = label("自动确认后将按保护限时补水（非含水率百分比）", "caption")
        soil_box.addWidget(self.auto)
        soil_box.addWidget(self.temp_note)
        soil_box.addWidget(self.soil_note)
        soil_box.addStretch(1)
        body.addLayout(soil_box, 4)

        # Hidden synced temperature QLabel for strict test compatibility (`window.home.temperature.text()`)
        self.temperature = label("—", "temperature")
        self.temperature.hide()

        layout.addLayout(body, 1)
        self.board_stack.addWidget(w)

    # ---------- Board 2: 自动养护节律 (5-Step Spotlight) ----------
    def _build_board_2_rhythm(self) -> None:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 12, 24, 16)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_icon_label("step_detect", 28))
        hdr.addWidget(label("自动养护五步节律", "heading"))
        hdr.addStretch(1)
        self._b2_phase_pill = label("当前状态未知", "secondary")
        self._b2_phase_pill.setWordWrap(False)
        self._b2_phase_pill.setProperty("pill", True)
        self._b2_phase_pill.setProperty("tone", "offline")
        hdr.addWidget(self._b2_phase_pill)
        layout.addLayout(hdr)

        self._b2_paused_banner = QFrame()
        self._b2_paused_banner.setProperty("role", "pausedBanner")
        pb_l = QHBoxLayout(self._b2_paused_banner)
        pb_l.setContentsMargins(14, 8, 14, 8)
        self._b2_paused_lbl = label("当前处于保护或暂停状态，自动浇水步骤未运行。")
        self._b2_paused_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #80480D;")
        pb_l.addWidget(self._b2_paused_lbl)
        self._b2_paused_banner.hide()
        layout.addWidget(self._b2_paused_banner)

        steps_row = QHBoxLayout()
        steps_row.setSpacing(6)
        self._b2_steps: list[StepGlassCard] = []
        self._b2_checks: list[QLabel] = []
        for idx, (ico, title_s, sub_s) in enumerate(self.STEP_DEFS):
            card = StepGlassCard(radius=20)
            v = QVBoxLayout(card)
            v.setContentsMargins(12, 16, 12, 16)
            v.setSpacing(10)
            v.addStretch(1)
            v.addWidget(_icon_label(ico, 58), 0, Qt.AlignmentFlag.AlignHCenter)
            trow = QHBoxLayout()
            trow.setSpacing(5)
            trow.addStretch(1)
            chk = QLabel()
            chk.setFixedSize(16, 16)
            chk.setPixmap(icon_pixmap("check_filled", color="#489E68", size=16))
            chk.hide()
            self._b2_checks.append(chk)
            trow.addWidget(chk, 0, Qt.AlignmentFlag.AlignVCenter)
            t = label(title_s)
            t.setWordWrap(False)
            t.setStyleSheet("font-size: 17px; font-weight: 700; color: #1C3125;")
            trow.addWidget(t)
            trow.addStretch(1)
            v.addLayout(trow)
            s = label(sub_s, "caption")
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.addWidget(s)
            v.addStretch(1)
            self._b2_steps.append(card)
            steps_row.addWidget(card, 1)
            if idx < len(self.STEP_DEFS) - 1:
                arr = QLabel("→")
                arr.setStyleSheet("color: #6EA580; font-size: 20px; font-weight: 700;")
                arr.setAlignment(Qt.AlignmentFlag.AlignCenter)
                steps_row.addWidget(arr, 0)
        layout.addLayout(steps_row, 1)

        self._b2_note = label("连接真实设备后同步展示当前自动养护阶段。", "secondary")
        layout.addWidget(self._b2_note)
        self.board_stack.addWidget(w)

    # ---------- Board 3: 本轮补水守护 (3-Drop Guard Spotlight) ----------
    def _build_board_3_guard(self) -> None:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 12, 24, 16)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_icon_label("nav_care", 28))
        hdr.addWidget(label("本轮补水与吸收守护", "heading"))
        hdr.addStretch(1)
        self._b3_badge = label("当前未知", "secondary")
        self._b3_badge.setWordWrap(False)
        self._b3_badge.setProperty("pill", True)
        self._b3_badge.setProperty("tone", "offline")
        hdr.addWidget(self._b3_badge)
        layout.addLayout(hdr)

        self._b3_drops = ThreeJadeDropsBar(compact=False)
        layout.addWidget(self._b3_drops)

        self._b3_cooldown_bar = TideProgressBar()
        self._b3_cooldown_bar.setRange(0, 600)
        self._b3_cooldown_bar.setValue(0)
        self._b3_cooldown_bar.setFixedHeight(13)
        layout.addWidget(self._b3_cooldown_bar)

        foot_row = QHBoxLayout()
        self._b3_summary = label("本轮补水次数：未知；吸收等待：未知", "secondary")
        foot_row.addWidget(self._b3_summary, 1)
        self._b3_today_pill = label("今日尚无记录", "secondary")
        self._b3_today_pill.setWordWrap(False)
        self._b3_today_pill.setProperty("pill", True)
        self._b3_today_pill.setProperty("tone", "offline")
        foot_row.addWidget(self._b3_today_pill)
        layout.addLayout(foot_row)
        layout.addStretch(1)

        self.board_stack.addWidget(w)

    # ---------- Middle Horizontal 4-Card Carousel Strip (A1/A2 exact plush cards!) ----------
    def _build_preview_strip(self) -> None:
        # Card 0: 此刻安康
        c0 = WarmGlassCard(clickable=True, radius=20)
        c0.setMinimumHeight(108)
        c0.clicked.connect(lambda: self._on_card_clicked(0))
        l0 = QHBoxLayout(c0)
        l0.setContentsMargins(13, 12, 12, 14)
        l0.setSpacing(10)
        l0.addWidget(_icon_label("nav_home", 46))
        v0 = QVBoxLayout()
        v0.setSpacing(4)
        t0_row = QHBoxLayout()
        t0_row.addWidget(label("此刻安康", "secondary"))
        t0_row.addStretch(1)
        self._c0_tag = label("当前放大", "caption")
        self._c0_tag.setWordWrap(False)
        self._c0_tag.setProperty("pill", True)
        self._c0_tag.setProperty("tone", "activeTag")
        t0_row.addWidget(self._c0_tag)
        v0.addLayout(t0_row)
        self._c0_val = label("状态未知")
        self._c0_val.setWordWrap(False)
        self._c0_val.setStyleSheet("font-size: 20px; font-weight: 700; color: #1C3226;")
        v0.addWidget(self._c0_val)
        l0.addLayout(v0, 1)

        # Card 1: 温润体感
        c1 = WarmGlassCard(clickable=True, radius=20)
        c1.setMinimumHeight(108)
        c1.clicked.connect(lambda: self._on_card_clicked(1))
        l1 = QHBoxLayout(c1)
        l1.setContentsMargins(13, 12, 12, 14)
        l1.setSpacing(10)
        l1.addWidget(_icon_label("stat_temp", 46))
        v1 = QVBoxLayout()
        v1.setSpacing(4)
        t1_row = QHBoxLayout()
        t1_row.addWidget(label("温润体感", "secondary"))
        t1_row.addStretch(1)
        self._c1_tag = label("当前放大", "caption")
        self._c1_tag.setWordWrap(False)
        self._c1_tag.setProperty("pill", True)
        self._c1_tag.setProperty("tone", "activeTag")
        self._c1_tag.hide()
        t1_row.addWidget(self._c1_tag)
        v1.addLayout(t1_row)
        val1_row = QHBoxLayout()
        val1_row.setSpacing(8)
        self._c1_val = label("—")
        self._c1_val.setWordWrap(False)
        self._c1_val.setStyleSheet("font-size: 20px; font-weight: 700; color: #1C3226;")
        self._c1_soil = label("未知", "caption")
        self._c1_soil.setWordWrap(False)
        self._c1_soil.setProperty("pill", True)
        self._c1_soil.setProperty("compactPill", True)
        self._c1_soil.setProperty("tone", "offline")
        val1_row.addWidget(self._c1_val)
        val1_row.addWidget(self._c1_soil)
        val1_row.addStretch(1)
        v1.addLayout(val1_row)
        l1.addLayout(v1, 1)

        # Card 2: 养护节律
        c2 = WarmGlassCard(clickable=True, radius=20)
        c2.setMinimumHeight(108)
        c2.clicked.connect(lambda: self._on_card_clicked(2))
        l2 = QHBoxLayout(c2)
        l2.setContentsMargins(13, 12, 12, 14)
        l2.setSpacing(10)
        l2.addWidget(_icon_label("step_detect", 46))
        v2 = QVBoxLayout()
        v2.setSpacing(4)
        t2_row = QHBoxLayout()
        t2_row.addWidget(label("养护节律", "secondary"))
        t2_row.addStretch(1)
        self._c2_tag = label("当前放大", "caption")
        self._c2_tag.setWordWrap(False)
        self._c2_tag.setProperty("pill", True)
        self._c2_tag.setProperty("tone", "activeTag")
        self._c2_tag.hide()
        t2_row.addWidget(self._c2_tag)
        v2.addLayout(t2_row)
        val2_row = QHBoxLayout()
        val2_row.setSpacing(8)
        self._c2_val = label("待连接")
        self._c2_val.setWordWrap(False)
        self._c2_val.setStyleSheet("font-size: 20px; font-weight: 700; color: #1C3226;")
        self._c2_dots = _FiveMiniDots()
        val2_row.addWidget(self._c2_val)
        val2_row.addWidget(self._c2_dots)
        val2_row.addStretch(1)
        v2.addLayout(val2_row)
        l2.addLayout(v2, 1)

        # Card 3: 补水守护
        c3 = WarmGlassCard(clickable=True, radius=20)
        c3.setMinimumHeight(108)
        c3.clicked.connect(lambda: self._on_card_clicked(3))
        l3 = QHBoxLayout(c3)
        l3.setContentsMargins(13, 12, 12, 14)
        l3.setSpacing(10)
        l3.addWidget(_icon_label("nav_care", 46))
        v3 = QVBoxLayout()
        v3.setSpacing(4)
        t3_row = QHBoxLayout()
        t3_row.addWidget(label("补水守护", "secondary"))
        t3_row.addStretch(1)
        self._c3_tag = label("当前放大", "caption")
        self._c3_tag.setWordWrap(False)
        self._c3_tag.setProperty("pill", True)
        self._c3_tag.setProperty("tone", "activeTag")
        self._c3_tag.hide()
        t3_row.addWidget(self._c3_tag)
        v3.addLayout(t3_row)
        val3_row = QHBoxLayout()
        val3_row.setSpacing(8)
        self._c3_val = label("本轮 —")
        self._c3_val.setWordWrap(False)
        self._c3_val.setStyleSheet("font-size: 19px; font-weight: 700; color: #1C3226;")
        self._c3_pill = label("未知", "caption")
        self._c3_pill.setWordWrap(False)
        self._c3_pill.setProperty("pill", True)
        self._c3_pill.setProperty("compactPill", True)
        self._c3_pill.setProperty("tone", "offline")
        val3_row.addWidget(self._c3_val)
        val3_row.addWidget(self._c3_pill)
        val3_row.addStretch(1)
        v3.addLayout(val3_row)
        l3.addLayout(v3, 1)

        self._preview_cards = [c0, c1, c2, c3]
        self._active_tags = [self._c0_tag, self._c1_tag, self._c2_tag, self._c3_tag]

    def _place_hero(self) -> None:
        narrow = bool(self.width() and self.width() < 820)
        self.hero_grid.removeWidget(self.plant_scene)
        self.hero_grid.removeWidget(self.hero_text_box)
        if narrow:
            self.hero_grid.setContentsMargins(16, 10, 16, 10)
            self.hero_grid.addWidget(self.plant_scene, 0, 0)
            self.hero_grid.addWidget(self.hero_text_box, 1, 0)
            self.hero_grid.setColumnStretch(0, 1)
            self.hero_grid.setColumnStretch(1, 0)
        else:
            self.hero_grid.setContentsMargins(0, 0, 26, 0)
            self.hero_grid.addWidget(self.plant_scene, 0, 0)
            self.hero_grid.addWidget(self.hero_text_box, 0, 1)
            self.hero_grid.setColumnStretch(0, 42)
            self.hero_grid.setColumnStretch(1, 58)

    def _place_preview_strip(self) -> None:
        cols = 2 if (self.width() and self.width() < 880) else 4
        for c in range(4):
            self._strip_grid.setColumnStretch(c, 1 if c < cols else 0)
        for i, card in enumerate(self._preview_cards):
            self._strip_grid.addWidget(card, i // cols, i % cols)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "hero_grid"):
            self._place_hero()
        if hasattr(self, "_strip_grid"):
            self._place_preview_strip()

    def set_target_stage_height(self, target_h: int) -> None:
        """Keep Spotlight Hero proportionally scaled to fill viewport cleanly like A1/A2 without dead space."""
        h = max(310, min(520, int(target_h)))
        if self._trend_expanded:
            h = min(h, 360)
        if self.status_panel.minimumHeight() != h:
            self.status_panel.setMinimumHeight(h)
            self.updateGeometry()

    def enterEvent(self, event) -> None:
        self._hovered_stage = True
        self._sync_carousel_timer()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered_stage = False
        self._sync_carousel_timer()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_carousel_timer()

    def hideEvent(self, event) -> None:
        self._carousel_timer.stop()
        super().hideEvent(event)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self.plant_scene.set_reduce_motion(self._reduce_motion)
        self.mini_plant.set_reduce_motion(self._reduce_motion)
        self.temp_arc.set_reduce_motion(self._reduce_motion)
        self.status_panel.set_reduce_motion(self._reduce_motion)
        self._carousel_bar.set_reduce_motion(self._reduce_motion)
        self._dots.set_reduce_motion(self._reduce_motion)
        self.peek_card.set_reduce_motion(self._reduce_motion)
        self._b3_cooldown_bar.set_reduce_motion(self._reduce_motion)
        for step in self._b2_steps:
            step.set_reduce_motion(self._reduce_motion)
        for card in self._preview_cards:
            card.set_reduce_motion(self._reduce_motion)
        for chip in (self._b0_temp_chip, self._b0_soil_chip, self._b0_water_chip):
            chip.set_reduce_motion(self._reduce_motion)
        if self._reduce_motion:
            self._trend_anim.stop()
            self._trend_opacity.setOpacity(1.0)
        self._sync_carousel_timer()

    def _toggle_pause_carousel(self, checked: bool) -> None:
        self._paused_by_user = bool(checked)
        self.pause_carousel_btn.setIcon(glyph_icon("play" if checked else "pause", "#FFFDF9" if checked else "#2A4336", 15))
        self._update_carousel_caption()
        self._sync_carousel_timer()

    def _toggle_pin_carousel(self, checked: bool) -> None:
        self._pinned = bool(checked)
        self.pin_carousel_btn.setIcon(glyph_icon("pin", "#FFFDF9" if checked else "#2A4336", 15))
        self._update_carousel_caption()
        self._sync_carousel_timer()

    def _toggle_trend_drawer(self, checked: bool) -> None:
        self._trend_expanded = bool(checked)
        self._trend_anim.stop()
        self.trend_drawer.setVisible(self._trend_expanded)
        if self._trend_expanded and not self._reduce_motion and self.isVisible():
            self._trend_opacity.setOpacity(0.35)
            self._trend_anim.setStartValue(0.35)
            self._trend_anim.setEndValue(1.0)
            self._trend_anim.start()
        else:
            self._trend_opacity.setOpacity(1.0)
        self.peek_toggle_btn.setText("收起" if self._trend_expanded else "展开趋势与日记")
        self.peek_toggle_btn.setIcon(
            glyph_icon("chevron_down" if self._trend_expanded else "chevron_up", "#1F573D" if self._trend_expanded else "#2A4033", 15)
        )
        # Slightly tighten preview card min height when trend drawer expands (matches A2!)
        card_h = 92 if self._trend_expanded else 108
        for c in self._preview_cards:
            c.setMinimumHeight(card_h)
        self.updateGeometry()

    def _on_card_clicked(self, index: int) -> None:
        self.set_active_board(index, animate=True)
        if self._carousel_timer.isActive():
            self._carousel_timer.start()

    def _mount_carousel_bar(self, index: int) -> None:
        """Mount carousel control bar on right column for Board 0 (A1) or top span for Boards 1..3 (A2)."""
        self._b0_bar_host.removeWidget(self._carousel_bar)
        self._top_bar_layout.removeWidget(self._carousel_bar)
        if index == 0:
            self._top_bar_host.hide()
            self._b0_bar_host.addWidget(self._carousel_bar)
        else:
            self._top_bar_host.show()
            self._top_bar_layout.addWidget(self._carousel_bar)
        self._carousel_bar.show()

    def set_active_board(self, index: int, *, animate: bool = True) -> None:
        index = max(0, min(3, int(index)))
        changed = index != self._active_board
        self._active_board = index
        self._mount_carousel_bar(index)
        self.board_stack.setCurrentIndex(index)
        self._dots.set_active(index, animate=animate and changed)
        beam_allowed = self._online and not self._locked_by_alert and not self._reduce_motion
        for i, card in enumerate(self._preview_cards):
            card.set_active(i == index)
            card.set_border_beam(i == index and beam_allowed, "#46B383")
            self._active_tags[i].setVisible(i == index)
        self._update_carousel_caption()
        if changed and animate and not self._reduce_motion and self.isVisible():
            self._fade_anim.stop()
            self._fade_effect.setOpacity(0.32)
            self._fade_anim.setStartValue(0.32)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()
        else:
            self._fade_effect.setOpacity(1.0)

    def _update_carousel_caption(self) -> None:
        idx = self._active_board + 1
        if self._locked_by_alert:
            prefix = "重点守护 · 已聚焦总览" if self._online else "待连接 · 默认总览"
        elif self._pinned:
            prefix = f"已钉选 · {self.BOARD_NAMES[self._active_board]}"
        elif self._paused_by_user or self._reduce_motion:
            prefix = "手动切换看板"
        else:
            prefix = "养心看板轮播"
        self._carousel_lbl.setText(f"{prefix} · {idx}/4")

    def _sync_carousel_timer(self) -> None:
        should_run = (
            self._online
            and not self._locked_by_alert
            and not self._pinned
            and not self._paused_by_user
            and not self._hovered_stage
            and not self._reduce_motion
            and self.isVisible()
            and not self.window().isMinimized()
        )
        if should_run and not self._carousel_timer.isActive():
            self._carousel_timer.start()
        elif not should_run and self._carousel_timer.isActive():
            self._carousel_timer.stop()

    def _auto_advance(self) -> None:
        self.set_active_board((self._active_board + 1) % 4, animate=True)

    def set_history_preview(self, series, *, parameters=None, events=(), today_stats=None, latest_today=None) -> None:
        """Update home collapsible dual-curve preview & truthful sparkline strictly from recorded history."""
        if series is not None:
            self.home_chart.show_series(series, parameters=parameters, events=events)
            self.sparkline.set_values(list(series.temperature))
        else:
            self.home_chart.clear()
            self.sparkline.clear()

        if today_stats is not None:
            comp = today_stats.get("complete_watering", 0)
            secs = today_stats.get("today_monitored_seconds", 0)
            self._b3_today_pill.setText(f"今日完整补水 {comp} 次 · 已监测 {secs // 3600}时{(secs % 3600) // 60}分")
            self._b3_today_pill.setProperty("tone", "normal" if comp > 0 else "offline")
            repolish(self._b3_today_pill)

        if latest_today:
            e = latest_today[0]
            self.latest.setText(f"今日养护 · {local_time(e['utc'], date=False)} · {e['title']}")
        elif latest_today is not None:
            self.latest.setText("今天已监测期间尚未收到可确认的设备事件。")

    def clear_history_preview(self) -> None:
        self.home_chart.clear()
        self.sparkline.clear()
        self.latest.setText("此来源尚未收到可确认的设备事件。")
        self._b3_today_pill.setText("今日尚无记录")
        self._b3_today_pill.setProperty("tone", "offline")
        repolish(self._b3_today_pill)

    def set_snapshot(self, view, online: bool) -> None:
        self._online = bool(online)
        s = view.status if view else None
        p = view.parameters if view else None
        state = interpret(
            s,
            online=online,
            parameters=p,
            progress=view.progress if view else None,
        )

        # Tone & glass styling on main spotlight card & action box
        self.status_panel.setProperty("tone", state.tone)
        self.status_panel.set_tone(state.tone)
        repolish(self.status_panel)
        self.action_box.setProperty("tone", state.tone)
        repolish(self.action_box)
        bar_col = {
            "normal": "#2E7A52", "cold": "#2A6699", "hot": "#D6822A",
            "fault": "#B8452E", "offline": "#78847B",
        }.get(state.tone, "#2E7A52")
        self._action_bar.setStyleSheet(f"background: {bar_col}; border-radius: 3.5px;")

        # Board 0: Wellness Hero Conclusion (unified A1 capsule with inner check/state glyph!)
        badge_map = {
            "normal": ("养护安稳", "check_filled", "#3B9160", "normal", "#1F5B3E"),
            "watering": ("正在润泽补水", "watering", "#258999", "aqua", "#1A6272"),
            "cooldown": ("等待土壤吸收", "clock", "#2D7A52", "normal", "#1F5B3E"),
            "dry": ("正在确认偏干", "hot", "#C97A22", "hot", "#8F4F0E"),
            "high": ("温度偏高提醒", "hot", "#C97A22", "hot", "#8F4F0E"),
            "confirm": ("温度变化确认中", "clock", "#C97A22", "hot", "#8F4F0E"),
            "low": ("低温已停水保护", "cold", "#266294", "cold", "#225582"),
            "warming": ("冷启动检查中", "cold", "#266294", "cold", "#225582"),
            "setup": ("本地设置暂停", "clock", "#C97A22", "hot", "#8F4F0E"),
            "retry": ("已达本轮上限", "fault", "#B8452E", "fault", "#AE3B26"),
            "fault": ("传感器待检查", "fault", "#B8452E", "fault", "#AE3B26"),
            "offline": ("当前状态未知", "offline", "#66766B", "offline", "#4E5E53"),
        }
        b_txt, b_glyph, b_gcol, b_tone, b_fg = badge_map.get(state.key, badge_map["offline"])
        self.status_icon.setPixmap(icon_pixmap(b_glyph, color=b_gcol, size=20))
        self.status_badge.setText(b_txt)
        self.status_badge.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {b_fg};")
        self._hero_pill_frame.setProperty("tone", b_tone)
        repolish(self._hero_pill_frame)

        self.title.setText(state.title)
        self.explanation.setText(state.explanation)
        self.action.setText("下一步：" + state.action)
        additional = [
            text for text in state.details
            if text != state.title
            and not text.startswith(state.title + "（")
            and not (state.key == "retry" and text.startswith("补水限制操作："))
        ]
        self.details.setText("\n".join(additional))
        self.details.setVisible(bool(additional))

        # Drive BOTH main & mini 3D BotanicalCareScene strictly from real controller state!
        scene_kw = dict(
            online=bool(online and s),
            state_key=state.key,
            tone=state.tone,
            paused=state.paused,
            pump=bool(s.pump) if (online and s) else False,
            pump_left_s=(s.pump_left / 100.0) if (online and s and s.pump) else 0.0,
            pump_max_s=float(s.pulse_seconds or (p.seconds if p else 5)) if (online and s) else 5.0,
            cooldown=int(s.cooldown) if (online and s) else 0,
            temp_mode=int(s.temp_mode) if (online and s) else 0,
        )
        self.plant_scene.set_care_state(**scene_kw)
        self.mini_plant.set_care_state(**scene_kw)

        low_lim = float(p.low) if p else 15.0
        high_lim = float(p.high) if p else 32.0
        retry_max = p.retry_max if p else 3

        if online and s:
            temp_str = f"{s.temp_c:.1f} ℃" if s.temp_c is not None else "—"
            soil_word = {1: "土壤偏干", 2: "土壤适中", 3: "土壤湿润"}.get(s.soil, "暂不可用") if s.soil_ok else "暂不可用"
            self.temperature.setText(temp_str)
            self.soil.setText(soil_word)

            if s.temp_ok:
                t_pill_txt, t_pill_tone = (
                    ("低温保护", "cold") if s.temp_mode == 1 else
                    ("温度偏高", "hot") if s.temp_mode == 2 else
                    ("实时检测正常", "normal")
                )
                arc_pill = "低温保护" if s.temp_mode == 1 else ("温度偏高" if s.temp_mode == 2 else "温度舒爽")
                self.temp_note.setText(TEMP_STATUS.get(s.temp_status, "温度采样正常"))
            else:
                t_pill_txt, t_pill_tone, arc_pill = ("温度异常", "fault", "温度异常")
                self.temp_note.setText(
                    "温度采样超过2.5秒未更新（已过期）" if (s.meta & 8)
                    else TEMP_STATUS.get(s.temp_status, "设备控制器判定温度无效")
                )
            self.temp_pill.setText(t_pill_txt)
            self.temp_pill.setProperty("tone", t_pill_tone)
            repolish(self.temp_pill)
            self.temp_arc.set_reading(
                s.temp_c if s.temp_ok else None,
                low_limit=low_lim,
                high_limit=high_lim,
                tone=t_pill_tone,
                pill_text=arc_pill,
            )

            if s.soil_ok:
                s_pill_txt, s_pill_tone = (
                    ("土壤偏干", "hot") if s.soil == 1 else
                    ("土壤湿润", "normal") if s.soil == 3 else
                    ("土壤适中", "normal")
                )
                if s.dry_pending and not s.demand and view.progress and view.progress.dry_remaining != 0xFFFF:
                    hero_soil_pill = f"持续确认中 · {view.progress.dry_remaining / 100:g}s"
                    hero_soil_tone = "hot"
                elif s.dry_pending and not s.demand:
                    hero_soil_pill, hero_soil_tone = ("持续确认中", "hot")
                else:
                    hero_soil_pill, hero_soil_tone = (s_pill_txt, s_pill_tone)
                self.soil_note.setText("自动确认后将按保护限时补水（非含水率百分比）")
            else:
                s_pill_txt, s_pill_tone = ("检测异常", "fault")
                hero_soil_pill, hero_soil_tone = ("检测异常", "fault")
                self.soil_note.setText(
                    "土壤采样超过2.5秒未更新（已过期）" if (s.meta & 16)
                    else "土壤ADC读取无效，请检查探头连接。"
                )
            self.soil_pill.setText(hero_soil_pill)
            self.soil_pill.setProperty("tone", hero_soil_tone)
            repolish(self.soil_pill)

            auto_desc = (
                "正在补水" if s.pump else
                "保护暂停（等待吸收继续）" if state.paused and s.cooldown else
                "等待土壤吸收" if s.cooldown else
                "本地设置中" if s.setup else
                "保护暂停" if state.paused else
                "确认持续干燥" if s.dry_pending and not s.demand else
                "自动检查植物状态"
            )
            self.auto.setText("自动养护状态：" + auto_desc)

            # Board 0 pills
            self._b0_temp_lbl.setText(f"{temp_str} · {arc_pill}" if s.temp_c is not None else arc_pill)
            self._b0_soil_lbl.setText(s_pill_txt)
            self._b0_water_lbl.setText(f"本轮补水 {s.attempts}/{retry_max}")

            # Preview strip summaries
            short_c0 = {
                "normal": "自动养护中", "watering": "正在补水", "cooldown": "等待吸收",
                "dry": "确认干燥", "high": "高温提醒", "confirm": "温度确认",
                "low": "低温停水", "retry": "达上限待检", "fault": "探头异常",
                "setup": "本地设置中", "warming": "检查温度中",
            }.get(state.key, "运行中")
            self._c0_val.setText(short_c0)
            self._c1_val.setText(temp_str)
            self._c1_soil.setText(s_pill_txt)
            self._c1_soil.setProperty("tone", s_pill_tone)
            repolish(self._c1_soil)

            step_short = ("检测植物", "确认干燥", "安全补水", "等待吸收", "重新检查")
            self._c2_val.setText("保护暂停" if state.paused else (step_short[state.phase] if 0 <= state.phase < 5 else "自动检测"))
            self._c2_dots.set_state(state.phase, state.paused)

            self._c3_val.setText(f"本轮 {s.attempts}/{retry_max} 次")
            if s.retry_lock:
                c3_txt, c3_tone = "需按S2", "fault"
            elif s.cooldown > 0:
                c3_txt, c3_tone = f"等 {duration(s.cooldown)}", "hot" if s.attempts >= retry_max else "aqua"
            else:
                c3_txt, c3_tone = "无等待", "normal"
            self._c3_pill.setText(c3_txt)
            self._c3_pill.setProperty("tone", c3_tone)
            repolish(self._c3_pill)
        else:
            self.temperature.setText("—")
            self.soil.setText("暂不可用")
            self.temp_arc.set_reading(None, low_limit=low_lim, high_limit=high_lim, tone="offline", pill_text="等待数据")
            for pill in (self.temp_pill, self.soil_pill, self._c1_soil, self._c3_pill):
                pill.setText("当前未知")
                pill.setProperty("tone", "offline")
                repolish(pill)
            last_ts = f"（{local_time(view.received_utc)}）" if view and view.received_utc else ""
            if s and s.temp_c is not None:
                self.temp_note.setText(f"上次收到：{s.temp_c:.1f}℃{last_ts}（历史值，当前未知）")
            elif view and view.received_utc:
                self.temp_note.setText(f"上次收到有效数据：{local_time(view.received_utc)}（当前状态未知）")
            else:
                self.temp_note.setText("等待有效设备数据")
            self.soil_note.setText("当前状态未知，请检查设备连接。")
            self.auto.setText("自动养护状态：当前未知")

            self._b0_temp_lbl.setText("温度未知")
            self._b0_soil_lbl.setText("土壤未知")
            self._b0_water_lbl.setText("本轮补水 —")
            self._c0_val.setText("状态未知")
            self._c1_val.setText("—")
            self._c2_val.setText("未连接")
            self._c2_dots.set_state(-1, True)
            self._c3_val.setText("本轮 —")

        # Board 2 (5-Stage Rhythm) sync
        for i, step in enumerate(self._b2_steps):
            is_cur = bool(online and (not state.paused) and i == state.phase)
            is_done = bool(online and (not state.paused) and state.phase > i)
            step.set_step_state(current=is_cur, done=is_done, paused=bool(online and state.paused))
            self._b2_checks[i].setVisible(is_done)
        if online and state.paused:
            self._b2_paused_lbl.setText(f"自动养护已暂停（保护／设置中）：{state.title}")
            self._b2_paused_banner.show()
            self._b2_phase_pill.setText("保护暂停")
            self._b2_phase_pill.setProperty("tone", "hot" if state.tone != "fault" else "fault")
            self._b2_note.setText(f"暂停原因：{state.explanation}")
        elif online:
            self._b2_paused_banner.hide()
            self._b2_phase_pill.setText(f"当前：{state.title[:14]}")
            self._b2_phase_pill.setProperty("tone", "aqua" if state.key == "watering" else "normal")
            self._b2_note.setText(state.explanation)
        else:
            self._b2_paused_banner.hide()
            self._b2_phase_pill.setText("当前未知")
            self._b2_phase_pill.setProperty("tone", "offline")
            self._b2_note.setText("当前设备状态未知，五步节律尚未确认。")
        repolish(self._b2_phase_pill)

        # Board 3 (3-Drop Guard) sync
        if online and s:
            gap_sec = max(1, (p.gap if p else 10) * 60)
            self._b3_drops.set_values(online=True, attempts=s.attempts, retry_max=retry_max, retry_lock=bool(s.retry_lock))
            self._b3_cooldown_bar.setRange(0, gap_sec)
            self._b3_cooldown_bar.setValue(min(gap_sec, max(0, s.cooldown)))
            if s.retry_lock:
                self._b3_badge.setText("达上限 · 需长按S2确认")
                self._b3_badge.setProperty("tone", "fault")
                self._b3_summary.setText(f"已补水 {s.attempts}/{retry_max} 次，请检查水箱、水管与探头后长按 S2 键 2 秒。")
            elif s.attempts >= retry_max and s.cooldown > 0:
                self._b3_badge.setText(f"{s.attempts}/{retry_max} · 等待吸收")
                self._b3_badge.setProperty("tone", "hot")
                self._b3_summary.setText(f"第 {s.attempts}/{retry_max} 次补水后等待吸收（剩 {duration(s.cooldown)}），尚未触发上限。")
            elif s.cooldown > 0:
                self._b3_badge.setText(f"{s.attempts}/{retry_max} · 吸收等待中")
                self._b3_badge.setProperty("tone", "cold" if state.paused else "aqua")
                self._b3_summary.setText(f"本轮已补水 {s.attempts}/{retry_max} 次 · 吸收等待剩余 {duration(s.cooldown)}")
            else:
                self._b3_badge.setText(f"本轮 {s.attempts}/{retry_max} 次")
                self._b3_badge.setProperty("tone", "normal")
                self._b3_summary.setText(f"本轮已补水 {s.attempts}/{retry_max} 次（含手动）· 当前无吸收倒计时")
        else:
            self._b3_drops.set_values(online=False, attempts=0, retry_max=3, retry_lock=False)
            self._b3_cooldown_bar.setRange(0, 600)
            self._b3_cooldown_bar.setValue(0)
            self._b3_badge.setText("当前未知")
            self._b3_badge.setProperty("tone", "offline")
            self._b3_summary.setText("本轮补水次数：未知；吸收等待：未知")
        repolish(self._b3_badge)

        # Exception-first carousel lock
        urgent = (not online) or state.key in ("fault", "low", "retry", "setup", "offline")
        was_locked = self._locked_by_alert
        self._locked_by_alert = urgent
        if urgent and not was_locked:
            self.set_active_board(0, animate=False)
        beam_allowed = self._online and not self._locked_by_alert and not self._reduce_motion
        for i, card in enumerate(self._preview_cards):
            card.set_border_beam(i == self._active_board and beam_allowed, "#46B383")
        self._update_carousel_caption()
        self._sync_carousel_timer()
