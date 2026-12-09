"""CareBloom V4.0 Dense Asymmetric Pastel Bento HomePage — 1:1 visual replication of V4-1 with zero wasted voids.

Architecture (3-Tier Asymmetric Bento + Click-to-Focus Spotlight):
- Top Tier (Open-Air directly on 汤圆十里 aurora mesh):
    * Left (~72%): Bold Chinese conclusion headline + luminous mint status capsule + subtle focus dots,
      stacked tightly above interactive TimelineNodesBar (real recorded events/samples only; honest empty track when offline).
    * Right (~28%): 2 luminous square glass Quick-Action Bento Tiles ('实时连接' aqua + '蓝牙实体遥控' cream-lavender).
- Board 0 (Default Panoramic Dense Bento — exact V4-1!):
    * Middle Hero Row (3 asymmetric pastel-gradient Bento cards, ratio 37 : 33 : 30):
        1. Left Hero (#CFFFBD -> #B9DFFF): 3D Bloom Plant + sunlit garden beams + floating frosted '下一步' action strip.
        2. Center Hero (#FFEAE1 -> #B6FAFF): Glowing sunrise + 5x7 Luminous Emerald Dot-Matrix Temperature (Per-Dot Stagger Diff)
           + safety range subtitle + 15-dot comfort scale.
        3. Right Hero (#ACFFF1 -> #FFDCDC): '本轮补水守护' + 3 translucent crystal-aqua teardrop orbs + vibrant tide bar + soil note.
    * Bottom Dense Row (ratio 56 : 44, zero dead space):
        - Left: 4 crisp frosted white glass Condition Tiles (土壤状态 + sparkline | 温控保护 + equalizer | 养护节律 + dots | 今日监测 + sparkline).
        - Right: '今日温润曲线' glass card with '曲线 | 日记' segmented switch (STRICTLY '温度 (°C)' & '土壤原始 ADC', zero fake curves!).
- Boards 1, 2, 3 (Optional Click-to-Focus Expanded Detail Views inside board_stack, exception-first auto-lock to Board 0).
"""
from __future__ import annotations

from datetime import datetime, timezone
import math

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from services.care_state import SOIL_NAMES, TEMP_STATUS, interpret
from ui.assets import asset_pixmap
from ui.components import HistoryList, TactileCeramicButton, duration, glyph_icon, icon_pixmap, label, local_time
from ui.gauges import (
    DotMatrixTempWidget, MiniEqualizerBars, StepGlassCard, ThreeJadeDropsBar, TideProgressBar,
    TimelineNodesBar, WarmDualTrendPreview, WarmGlassCard, WarmSparklineWidget, WarmTempArcGauge,
)
from ui.plant_scene import BotanicalCareScene
from ui.theme import repolish


class _CarouselDots(QWidget):
    """Swimming Pill Pagination (P.p #20) — clickable compact pills to switch panoramic/focus boards."""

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
        self.setFixedSize(98, 16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(250)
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
        self._weights = [s + (e - s) * t for s, e in zip(self._start_weights, self._target_weights)]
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
        c_off = QColor(180, 212, 206, 175)
        c_on = QColor("#11B472")
        for i in range(self._count):
            wt = max(0.0, min(1.0, self._weights[i]))
            w = 13.0 + 18.0 * wt
            col = QColor(
                int(c_off.red() + (c_on.red() - c_off.red()) * wt),
                int(c_off.green() + (c_on.green() - c_off.green()) * wt),
                int(c_off.blue() + (c_on.blue() - c_off.blue()) * wt),
            )
            rect = QRectF(x, 4.0, w, 8.0)
            self._rects.append(rect)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(rect, 4.0, 4.0)
            x += w + 6.0
        p.end()


class _FiveMiniDots(QWidget):
    """V4-1 Bottom-Left Tile 3 crisp emerald progress dots."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(26)
        self._phase = -1
        self._paused = True

    def set_state(self, phase: int, paused: bool) -> None:
        self._phase = phase
        self._paused = bool(paused)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        n = 7
        w, h = float(self.width()), float(self.height())
        step = min(16.0, (w - 16.0) / max(1, n - 1))
        sx = (w - step * (n - 1)) * 0.5
        cy = h * 0.52
        # Map 5 care phases smoothly onto 7 crisp visual dots
        filled_n = 0 if (self._paused or self._phase < 0) else min(n, int(round((self._phase + 1) * (n / 5.0))))
        for i in range(n):
            cx = sx + i * step
            if self._paused or self._phase < 0:
                col = QColor("#C6DCD6")
            elif i < filled_n:
                col = QColor("#18C76A")
            else:
                col = QColor("#D5E6E1")
            p.setBrush(col)
            p.drawEllipse(QRectF(cx - 4.2, cy - 4.2, 8.4, 8.4))
        p.end()


def _icon_label(asset_name: str, size: int = 24, *, fallback_glyph: str = "", color: str = "#11A86E") -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    px = asset_pixmap(asset_name, size)
    if px.isNull() and fallback_glyph:
        px = icon_pixmap(fallback_glyph, color=color, size=size)
    if not px.isNull():
        lbl.setPixmap(px)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class HorizonSpotlightHome(QWidget):
    """CareBloom V4.0 Dense 3-Tier Asymmetric Pastel Bento HomePage (1:1 V4-1 match + interactive focus boards)."""

    remote_drawer_requested = Signal()
    connect_requested = Signal()

    BOARD_NAMES = ("全景总览", "温润体感", "养护节律", "补水守护")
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
        self._pinned = True  # Default serene panoramic Bento stays focused unless user toggles rotation
        self._paused_by_user = False
        self._locked_by_alert = True
        self._hovered_stage = False
        self._reduce_motion = False
        self._online = False
        self._trend_expanded = True

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # ==================== 1. TOP TIER: OPEN-AIR HEADLINE + TIMELINE + 2 QUICK TILES (Exact V4-1!) ====================
        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        top_left = QVBoxLayout()
        top_left.setContentsMargins(4, 2, 0, 0)
        top_left.setSpacing(6)

        hdr_line = QHBoxLayout()
        hdr_line.setSpacing(12)
        self.title = label("暂时无法获取设备数据，当前状态未知。", "stateTitle")
        self.title.setAccessibleName("当前养护结论")
        hdr_line.addWidget(self.title, 0)

        # Luminous pastel status capsule right next to headline (V4-1 exact!)
        self._hero_pill_frame = QFrame()
        self._hero_pill_frame.setProperty("role", "heroStatusPill")
        self._hero_pill_frame.setProperty("tone", "offline")
        hp_l = QHBoxLayout(self._hero_pill_frame)
        hp_l.setContentsMargins(11, 3, 14, 3)
        hp_l.setSpacing(6)
        self.status_icon = QLabel()
        self.status_icon.setFixedSize(18, 18)
        self.status_icon.setPixmap(icon_pixmap("leaf", "#10A86D", 18))
        self.status_badge = label("当前未知", "secondary")
        self.status_badge.setWordWrap(False)
        self.status_badge.setStyleSheet("font-size: 14px; font-weight: 700; color: #3D5A52;")
        hp_l.addWidget(self.status_icon)
        hp_l.addWidget(self.status_badge)
        hdr_line.addWidget(self._hero_pill_frame, 0, Qt.AlignmentFlag.AlignVCenter)
        hdr_line.addStretch(1)

        # Subtle compact Focus Switcher dots neatly tucked on far right of headline
        self._dots = _CarouselDots(4)
        self._dots.setToolTip("切换全景总览 / 单项放大聚焦")
        self._dots.dot_clicked.connect(self._on_card_clicked)
        hdr_line.addWidget(self._dots, 0, Qt.AlignmentFlag.AlignVCenter)
        top_left.addLayout(hdr_line)

        # Interactive Timeline Stems & Nodes Bar directly under headline!
        self.timeline = TimelineNodesBar()
        top_left.addWidget(self.timeline)
        top_row.addLayout(top_left, 75)

        # Top-Right 2 Square Luminous Glass Quick-Action Bento Tiles (Exact V4-1!)
        quick_row = QHBoxLayout()
        quick_row.setSpacing(12)

        self.quick_connect_tile = WarmGlassCard(clickable=True, radius=24, tint="bento_connect")
        self.quick_connect_tile.setMinimumSize(116, 118)
        self.quick_connect_tile.setMaximumHeight(134)
        self.quick_connect_tile.clicked.connect(self.connect_requested.emit)
        qc_l = QVBoxLayout(self.quick_connect_tile)
        qc_l.setContentsMargins(10, 12, 10, 12)
        qc_l.setSpacing(6)
        qc_l.addStretch(1)
        self._qc_ico = _icon_label("v4_act_connect", 44, fallback_glyph="wifi", color="#0FB8A2")
        qc_l.addWidget(self._qc_ico, 0, Qt.AlignmentFlag.AlignHCenter)
        self._qc_lbl = label("连接设备")
        self._qc_lbl.setWordWrap(False)
        self._qc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._qc_lbl.setStyleSheet("font-size: 15px; font-weight: 800; color: #0E332A;")
        qc_l.addWidget(self._qc_lbl)
        qc_l.addStretch(1)

        self.quick_bt_tile = WarmGlassCard(clickable=True, radius=24, tint="bento_bt")
        self.quick_bt_tile.setMinimumSize(116, 118)
        self.quick_bt_tile.setMaximumHeight(134)
        self.quick_bt_tile.clicked.connect(self.remote_drawer_requested.emit)
        qb_l = QVBoxLayout(self.quick_bt_tile)
        qb_l.setContentsMargins(10, 12, 10, 12)
        qb_l.setSpacing(6)
        qb_l.addStretch(1)
        qb_l.addWidget(_icon_label("v4_act_bluetooth", 44, fallback_glyph="bluetooth", color="#6C5CE7"), 0, Qt.AlignmentFlag.AlignHCenter)
        qb_lbl = label("蓝牙实体遥控")
        qb_lbl.setWordWrap(False)
        qb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qb_lbl.setStyleSheet("font-size: 15px; font-weight: 800; color: #1E2448;")
        qb_l.addWidget(qb_lbl)
        qb_l.addStretch(1)

        quick_row.addWidget(self.quick_connect_tile, 1)
        quick_row.addWidget(self.quick_bt_tile, 1)
        top_row.addLayout(quick_row, 25)
        root.addLayout(top_row, 0)

        # ==================== 2. MAIN BENTO & FOCUS STACK ====================
        self.board_stack = QStackedWidget()
        self.board_stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._fade_effect = QGraphicsOpacityEffect(self.board_stack)
        self._fade_effect.setOpacity(1.0)
        self.board_stack.setGraphicsEffect(self._fade_effect)
        self._fade_anim = QPropertyAnimation(self._fade_effect, b"opacity", self)
        self._fade_anim.setDuration(250)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutQuart)

        # Compatibility dummy animations/buttons so any external hook works seamlessly
        self._trend_opacity = QGraphicsOpacityEffect(self)
        self._trend_opacity.setOpacity(1.0)
        self._trend_anim = QPropertyAnimation(self._trend_opacity, b"opacity", self)
        self._trend_anim.setDuration(180)
        self.peek_toggle_btn = QPushButton("曲线")
        self.peek_toggle_btn.setCheckable(True)
        self.peek_toggle_btn.hide()

        self._preview_cards: list[WarmGlassCard] = []
        self._build_board_0_bento()
        self._build_board_1_climate()
        self._build_board_2_rhythm()
        self._build_board_3_guard()
        root.addWidget(self.board_stack, 1)

        # Subtle auxiliary explanation/details banner (shown ONLY on alerts/faults so normal view stays pure V4-1!)
        self.explanation = label("请先确认设备与电脑的蓝牙连接。", "secondary")
        self.explanation.hide()
        self.details = label("", "caption")
        self.details.hide()

        # Hidden synced temperature QLabel for strict test compatibility (`window.home.temperature.text()`)
        self.temperature = label("—", "temperature")
        self.temperature.hide()

        self._carousel_timer = QTimer(self)
        self._carousel_timer.setInterval(9500)
        self._carousel_timer.timeout.connect(self._auto_advance)

        self.set_active_board(0, animate=False)
        self.set_snapshot(None, False)

    # ---------- Board 0: V4-1 Panoramic Dense 3-Hero + 4-Tile + Chart Bento Grid! ----------
    def _build_board_0_bento(self) -> None:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)

        # ===== MIDDLE HERO ROW: 3 ASYMMETRIC LUMINOUS BENTO CARDS (ratio 37 : 33 : 30) =====
        self._hero_grid = QGridLayout()
        self._hero_grid.setHorizontalSpacing(14)
        self._hero_grid.setVerticalSpacing(12)

        # Hero 1 (Left): Lush 3D Plant in Sunlit Spring-Sky Gradient (#CFFFBD -> #B9DFFF) + Floating Action Strip!
        self.plant_card = WarmGlassCard(clickable=False, radius=28, glass_level="hero", tint="bento_mint")
        self.plant_card.setMinimumHeight(264)
        p_l = QVBoxLayout(self.plant_card)
        p_l.setContentsMargins(10, 8, 10, 14)
        p_l.setSpacing(4)
        self.plant_scene = BotanicalCareScene(hero_mode=True)
        p_l.addWidget(self.plant_scene, 1)

        self.action_box = QFrame()
        self.action_box.setProperty("role", "actionStripBox")
        ab_l = QHBoxLayout(self.action_box)
        ab_l.setContentsMargins(14, 9, 14, 9)
        ab_l.setSpacing(9)
        self._action_ico = QLabel()
        self._action_ico.setFixedSize(20, 20)
        self._action_ico.setPixmap(icon_pixmap("wind", "#11A86E", 20))
        ab_l.addWidget(self._action_ico)
        self.action = label("下一步：检查设备供电与蓝牙连接。", "actionStrip")
        self.action.setWordWrap(False)
        ab_l.addWidget(self.action, 1)
        p_l.addWidget(self.action_box)

        # Hero 2 (Center): Sunrise-Sky Gradient (#FFEAE1 -> #B6FAFF) + 5x7 Luminous Dot-Matrix Temp!
        self.temp_hero_card = WarmGlassCard(clickable=True, radius=28, glass_level="hero", tint="bento_sunrise")
        self.temp_hero_card.setMinimumHeight(264)
        self.temp_hero_card.setToolTip("点击放大查看温润环境体感详情")
        self.temp_hero_card.clicked.connect(lambda: self._on_card_clicked(1))
        t_l = QVBoxLayout(self.temp_hero_card)
        t_l.setContentsMargins(12, 12, 12, 12)
        self.dot_temp = DotMatrixTempWidget()
        t_l.addWidget(self.dot_temp, 1)

        # Hero 3 (Right): Crystal Aqua-Rose Gradient (#ACFFF1 -> #FFDCDC) + 3 Crystal Drops + Tide Bar!
        self.guard_hero_card = WarmGlassCard(clickable=True, radius=28, glass_level="hero", tint="bento_aqua")
        self.guard_hero_card.setMinimumHeight(264)
        self.guard_hero_card.setToolTip("点击放大查看本轮补水与吸收守护详情")
        self.guard_hero_card.clicked.connect(lambda: self._on_card_clicked(3))
        g_l = QVBoxLayout(self.guard_hero_card)
        g_l.setContentsMargins(16, 16, 16, 16)
        g_l.setSpacing(10)

        gh_row = QHBoxLayout()
        gh_row.setSpacing(8)
        gh_row.addWidget(_icon_label("v4_nav_care", 24, fallback_glyph="watering", color="#18B8C8"))
        gh_t = label("本轮补水守护", "heading")
        gh_t.setStyleSheet("font-size: 19px; font-weight: 800; color: #0F2E27;")
        gh_row.addWidget(gh_t, 1)
        g_l.addLayout(gh_row)

        self._hero_drops = ThreeJadeDropsBar(compact=True)
        g_l.addWidget(self._hero_drops, 1)

        self._hero_tide = TideProgressBar()
        self._hero_tide.setRange(0, 600)
        self._hero_tide.setValue(0)
        self._hero_tide.setFixedHeight(14)
        g_l.addWidget(self._hero_tide)

        soil_foot = QHBoxLayout()
        soil_foot.setSpacing(6)
        soil_foot.addStretch(1)
        soil_foot.addWidget(_icon_label("v4_stat_soil", 20, fallback_glyph="leaf", color="#14A86B"))
        self._hero_soil_foot = label("土壤未知 · 当前未连接")
        self._hero_soil_foot.setWordWrap(False)
        self._hero_soil_foot.setStyleSheet("font-size: 15px; font-weight: 700; color: #163B32;")
        soil_foot.addWidget(self._hero_soil_foot)
        soil_foot.addStretch(1)
        g_l.addLayout(soil_foot)

        self._place_hero_row()
        v.addLayout(self._hero_grid, 55)

        # ===== BOTTOM DENSE ROW: 4 CONDITION TILES (56%) + DUAL-CURVE/DIARY CARD (44%) =====
        self._bottom_grid = QGridLayout()
        self._bottom_grid.setHorizontalSpacing(14)
        self._bottom_grid.setVerticalSpacing(12)

        # Bottom-Left 4 Frosted White Glass Condition Tiles (exact V4-1!)
        self._cond_wrap = QWidget()
        self._cond_grid = QGridLayout(self._cond_wrap)
        self._cond_grid.setContentsMargins(0, 0, 0, 0)
        self._cond_grid.setHorizontalSpacing(11)
        self._cond_grid.setVerticalSpacing(10)

        # Tile 0: 土壤状态 + Real Sparkline
        c0 = WarmGlassCard(clickable=True, radius=24, tint="glass_white")
        c0.setMinimumHeight(184)
        c0.clicked.connect(lambda: self._on_card_clicked(1))
        c0_l = QVBoxLayout(c0)
        c0_l.setContentsMargins(14, 14, 14, 14)
        c0_l.setSpacing(6)
        r0 = QHBoxLayout()
        r0.addWidget(_icon_label("v4_stat_soil", 26, fallback_glyph="leaf", color="#14A86B"))
        r0.addStretch(1)
        self._t0_pill = label("未知", "caption")
        self._t0_pill.setWordWrap(False)
        self._t0_pill.setProperty("pill", True)
        self._t0_pill.setProperty("compactPill", True)
        self._t0_pill.setProperty("tone", "offline")
        r0.addWidget(self._t0_pill)
        c0_l.addLayout(r0)
        c0_l.addWidget(label("土壤状态", "caption"))
        self._t0_val = label("未知", "metricNum")
        self._t0_val.setWordWrap(False)
        c0_l.addWidget(self._t0_val)
        c0_l.addStretch(1)
        self.sparkline = WarmSparklineWidget(height=34)
        c0_l.addWidget(self.sparkline)

        # Tile 1: 温控保护 + Equalizer Bars
        c1 = WarmGlassCard(clickable=True, radius=24, tint="glass_white")
        c1.setMinimumHeight(184)
        c1.clicked.connect(lambda: self._on_card_clicked(1))
        c1_l = QVBoxLayout(c1)
        c1_l.setContentsMargins(14, 14, 14, 14)
        c1_l.setSpacing(6)
        r1 = QHBoxLayout()
        r1.addWidget(_icon_label("v4_stat_temp", 26, fallback_glyph="thermo_line", color="#11A86E"))
        r1.addStretch(1)
        self._t1_pill = label("未知", "caption")
        self._t1_pill.setWordWrap(False)
        self._t1_pill.setProperty("pill", True)
        self._t1_pill.setProperty("compactPill", True)
        self._t1_pill.setProperty("tone", "offline")
        r1.addWidget(self._t1_pill)
        c1_l.addLayout(r1)
        c1_l.addWidget(label("温控保护", "caption"))
        self._t1_val = label("未知", "metricNum")
        self._t1_val.setWordWrap(False)
        c1_l.addWidget(self._t1_val)
        c1_l.addStretch(1)
        self._eq_bars = MiniEqualizerBars()
        c1_l.addWidget(self._eq_bars)

        # Tile 2: 养护节律 + 7-Dot Progress
        c2 = WarmGlassCard(clickable=True, radius=24, tint="glass_white")
        c2.setMinimumHeight(184)
        c2.clicked.connect(lambda: self._on_card_clicked(2))
        c2_l = QVBoxLayout(c2)
        c2_l.setContentsMargins(14, 14, 14, 14)
        c2_l.setSpacing(6)
        r2 = QHBoxLayout()
        r2.addWidget(_icon_label("", 24, fallback_glyph="clock", color="#186D58"))
        r2.addStretch(1)
        self._t2_pill = label("未连接", "caption")
        self._t2_pill.setWordWrap(False)
        self._t2_pill.setProperty("pill", True)
        self._t2_pill.setProperty("compactPill", True)
        self._t2_pill.setProperty("tone", "offline")
        r2.addWidget(self._t2_pill)
        c2_l.addLayout(r2)
        c2_l.addWidget(label("养护节律", "caption"))
        self._t2_val = label("未连接", "metricNum")
        self._t2_val.setWordWrap(False)
        c2_l.addWidget(self._t2_val)
        c2_l.addStretch(1)
        self._c2_dots = _FiveMiniDots()
        c2_l.addWidget(self._c2_dots)

        # Tile 3: 今日监测 + Real Activity Sparkline
        c3 = WarmGlassCard(clickable=True, radius=24, tint="glass_white")
        c3.setMinimumHeight(184)
        c3.clicked.connect(lambda: self._on_card_clicked(3))
        c3_l = QVBoxLayout(c3)
        c3_l.setContentsMargins(14, 14, 14, 14)
        c3_l.setSpacing(6)
        r3 = QHBoxLayout()
        r3.addWidget(_icon_label("", 24, fallback_glyph="activity", color="#12A67E"))
        r3.addStretch(1)
        self._t3_pill = label("待记录", "caption")
        self._t3_pill.setWordWrap(False)
        self._t3_pill.setProperty("pill", True)
        self._t3_pill.setProperty("compactPill", True)
        self._t3_pill.setProperty("tone", "offline")
        r3.addWidget(self._t3_pill)
        c3_l.addLayout(r3)
        c3_l.addWidget(label("今日监测", "caption"))
        self._t3_val = label("0分", "metricNum")
        self._t3_val.setWordWrap(False)
        c3_l.addWidget(self._t3_val)
        c3_l.addStretch(1)
        self._mon_spark = WarmSparklineWidget(height=34)
        c3_l.addWidget(self._mon_spark)

        self._preview_cards = [c0, c1, c2, c3]
        self._place_cond_tiles()

        # Bottom-Right: '今日温润曲线' Card with '曲线 | 日记' Segmented Switch (Exact V4-1!)
        self.trend_card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        self.trend_card.setMinimumHeight(184)
        tc_l = QVBoxLayout(self.trend_card)
        tc_l.setContentsMargins(16, 13, 16, 12)
        tc_l.setSpacing(6)

        tc_hdr = QHBoxLayout()
        tc_hdr.setSpacing(8)
        tc_hdr.addWidget(_icon_label("", 22, fallback_glyph="trend", color="#11A86E"))
        tc_title = label("今日温润曲线", "heading")
        tc_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #0F2B23;")
        tc_hdr.addWidget(tc_title, 1)

        seg_wrap = QFrame()
        seg_wrap.setProperty("role", "segWrap")
        sw_l = QHBoxLayout(seg_wrap)
        sw_l.setContentsMargins(3, 3, 3, 3)
        sw_l.setSpacing(2)
        self._seg_chart_btn = TactileCeramicButton("曲线")
        self._seg_chart_btn.setProperty("role", "segBtn")
        self._seg_chart_btn.setCheckable(True)
        self._seg_chart_btn.setChecked(True)
        self._seg_diary_btn = TactileCeramicButton("日记")
        self._seg_diary_btn.setProperty("role", "segBtn")
        self._seg_diary_btn.setCheckable(True)
        self._seg_chart_btn.clicked.connect(lambda: self._switch_trend_tab(0))
        self._seg_diary_btn.clicked.connect(lambda: self._switch_trend_tab(1))
        sw_l.addWidget(self._seg_chart_btn)
        sw_l.addWidget(self._seg_diary_btn)
        tc_hdr.addWidget(seg_wrap)
        tc_l.addLayout(tc_hdr)

        self._trend_stack = QStackedWidget()
        self.home_chart = WarmDualTrendPreview(tall=False)
        self._home_diary = HistoryList("今天已监测期间尚未收到可确认的设备事件。", inline_rows=False)
        self._trend_stack.addWidget(self.home_chart)
        self._trend_stack.addWidget(self._home_diary)
        tc_l.addWidget(self._trend_stack, 1)

        self._place_bottom_row()
        v.addLayout(self._bottom_grid, 45)
        self.board_stack.addWidget(page)

    # ---------- Board 1: 温润体感聚焦 (Click-to-Focus Detail) ----------
    def _build_board_1_climate(self) -> None:
        card = WarmGlassCard(clickable=False, radius=28, tint="glass_white")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_icon_label("v4_stat_temp", 28))
        hdr.addWidget(label("温润环境体感 · 详情聚焦", "heading"))
        self.temp_pill = label("等待数据", "secondary")
        self.temp_pill.setWordWrap(False)
        self.temp_pill.setProperty("pill", True)
        self.temp_pill.setProperty("tone", "offline")
        hdr.addWidget(self.temp_pill)
        hdr.addStretch(1)
        back1 = TactileCeramicButton("返回全景总览")
        back1.setProperty("role", "utilPill")
        back1.clicked.connect(lambda: self.set_active_board(0, animate=True))
        hdr.addWidget(back1)
        layout.addLayout(hdr)

        body = QHBoxLayout()
        body.setSpacing(18)
        self.temp_arc = WarmTempArcGauge()
        body.addWidget(self.temp_arc, 5)
        self.mini_plant = BotanicalCareScene(compact=True)
        body.addWidget(self.mini_plant, 3, Qt.AlignmentFlag.AlignCenter)

        sbox = QVBoxLayout()
        sbox.setSpacing(10)
        sbox.addStretch(1)
        self.soil = label("土壤未知", "soil")
        sbox.addWidget(self.soil)
        self.soil_pill = label("当前未知", "secondary")
        self.soil_pill.setWordWrap(False)
        self.soil_pill.setProperty("pill", True)
        self.soil_pill.setProperty("tone", "offline")
        sbox.addWidget(self.soil_pill, 0, Qt.AlignmentFlag.AlignLeft)
        self.auto = label("自动养护状态：当前未知", "secondary")
        self.temp_note = label("等待有效设备数据", "caption")
        self.soil_note = label("自动确认后将按保护限时补水（非含水率百分比）", "caption")
        sbox.addWidget(self.auto)
        sbox.addWidget(self.temp_note)
        sbox.addWidget(self.soil_note)
        sbox.addStretch(1)
        body.addLayout(sbox, 4)
        layout.addLayout(body, 1)
        self.board_stack.addWidget(card)

    # ---------- Board 2: 五步节律聚焦 ----------
    def _build_board_2_rhythm(self) -> None:
        card = WarmGlassCard(clickable=False, radius=28, tint="glass_white")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_icon_label("v4_nav_care", 28))
        hdr.addWidget(label("自动养护五步节律 · 详情聚焦", "heading"))
        self._b2_phase_pill = label("当前状态未知", "secondary")
        self._b2_phase_pill.setWordWrap(False)
        self._b2_phase_pill.setProperty("pill", True)
        self._b2_phase_pill.setProperty("tone", "offline")
        hdr.addWidget(self._b2_phase_pill)
        hdr.addStretch(1)
        back2 = TactileCeramicButton("返回全景总览")
        back2.setProperty("role", "utilPill")
        back2.clicked.connect(lambda: self.set_active_board(0, animate=True))
        hdr.addWidget(back2)
        layout.addLayout(hdr)

        self._b2_paused_banner = QFrame()
        self._b2_paused_banner.setProperty("role", "pausedBanner")
        pb_l = QHBoxLayout(self._b2_paused_banner)
        pb_l.setContentsMargins(14, 8, 14, 8)
        self._b2_paused_lbl = label("当前处于保护或暂停状态，自动浇水步骤未运行。")
        self._b2_paused_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #8A2C2E;")
        pb_l.addWidget(self._b2_paused_lbl)
        self._b2_paused_banner.hide()
        layout.addWidget(self._b2_paused_banner)

        steps_row = QHBoxLayout()
        steps_row.setSpacing(6)
        self._b2_steps: list[StepGlassCard] = []
        self._b2_checks: list[QLabel] = []
        for idx, (ico, title_s, sub_s) in enumerate(self.STEP_DEFS):
            sc = StepGlassCard(radius=22)
            v = QVBoxLayout(sc)
            v.setContentsMargins(12, 16, 12, 16)
            v.setSpacing(10)
            v.addStretch(1)
            v.addWidget(_icon_label(ico, 56), 0, Qt.AlignmentFlag.AlignHCenter)
            trow = QHBoxLayout()
            trow.setSpacing(5)
            trow.addStretch(1)
            chk = QLabel()
            chk.setFixedSize(16, 16)
            chk.setPixmap(icon_pixmap("check_filled", "#10B070", 16))
            chk.hide()
            self._b2_checks.append(chk)
            trow.addWidget(chk)
            t = label(title_s)
            t.setWordWrap(False)
            t.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F2B23;")
            trow.addWidget(t)
            trow.addStretch(1)
            v.addLayout(trow)
            s = label(sub_s, "caption")
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.addWidget(s)
            v.addStretch(1)
            self._b2_steps.append(sc)
            steps_row.addWidget(sc, 1)
            if idx < len(self.STEP_DEFS) - 1:
                arr = QLabel("→")
                arr.setStyleSheet("color: #20B89E; font-size: 20px; font-weight: 700;")
                arr.setAlignment(Qt.AlignmentFlag.AlignCenter)
                steps_row.addWidget(arr, 0)
        layout.addLayout(steps_row, 1)

        self._b2_note = label("连接真实设备后同步展示当前自动养护阶段。", "secondary")
        layout.addWidget(self._b2_note)
        self.board_stack.addWidget(card)

    # ---------- Board 3: 补水守护聚焦 ----------
    def _build_board_3_guard(self) -> None:
        card = WarmGlassCard(clickable=False, radius=28, tint="bento_aqua")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_icon_label("v4_nav_care", 28))
        hdr.addWidget(label("本轮补水与吸收守护 · 详情聚焦", "heading"))
        self._b3_badge = label("当前未知", "secondary")
        self._b3_badge.setWordWrap(False)
        self._b3_badge.setProperty("pill", True)
        self._b3_badge.setProperty("tone", "offline")
        hdr.addWidget(self._b3_badge)
        hdr.addStretch(1)
        back3 = TactileCeramicButton("返回全景总览")
        back3.setProperty("role", "utilPill")
        back3.clicked.connect(lambda: self.set_active_board(0, animate=True))
        hdr.addWidget(back3)
        layout.addLayout(hdr)

        self._b3_drops = ThreeJadeDropsBar(compact=False)
        layout.addWidget(self._b3_drops)
        self._b3_cooldown_bar = TideProgressBar()
        self._b3_cooldown_bar.setRange(0, 600)
        self._b3_cooldown_bar.setValue(0)
        self._b3_cooldown_bar.setFixedHeight(16)
        layout.addWidget(self._b3_cooldown_bar)

        foot = QHBoxLayout()
        self._b3_summary = label("本轮补水次数：未知；吸收等待：未知", "secondary")
        foot.addWidget(self._b3_summary, 1)
        self._b3_today_pill = label("今日尚无记录", "secondary")
        self._b3_today_pill.setWordWrap(False)
        self._b3_today_pill.setProperty("pill", True)
        self._b3_today_pill.setProperty("tone", "offline")
        foot.addWidget(self._b3_today_pill)
        layout.addLayout(foot)
        layout.addStretch(1)
        self.board_stack.addWidget(card)

    def _switch_trend_tab(self, idx: int) -> None:
        self._seg_chart_btn.setChecked(idx == 0)
        self._seg_diary_btn.setChecked(idx == 1)
        self._trend_stack.setCurrentIndex(idx)

    def _place_hero_row(self) -> None:
        narrow = bool(self.width() and self.width() < 860)
        for w in (self.plant_card, self.temp_hero_card, self.guard_hero_card):
            self._hero_grid.removeWidget(w)
        for c in range(3):
            self._hero_grid.setColumnStretch(c, 0)
        if narrow:
            self._hero_grid.addWidget(self.plant_card, 0, 0)
            self._hero_grid.addWidget(self.temp_hero_card, 1, 0)
            self._hero_grid.addWidget(self.guard_hero_card, 2, 0)
            self._hero_grid.setColumnStretch(0, 1)
        else:
            self._hero_grid.addWidget(self.plant_card, 0, 0)
            self._hero_grid.addWidget(self.temp_hero_card, 0, 1)
            self._hero_grid.addWidget(self.guard_hero_card, 0, 2)
            self._hero_grid.setColumnStretch(0, 37)
            self._hero_grid.setColumnStretch(1, 33)
            self._hero_grid.setColumnStretch(2, 30)

    def _place_cond_tiles(self) -> None:
        cols = 2 if (self.width() and self.width() < 960) else 4
        for c in range(4):
            self._cond_grid.setColumnStretch(c, 1 if c < cols else 0)
        for i, card in enumerate(self._preview_cards):
            self._cond_grid.addWidget(card, i // cols, i % cols)

    def _place_bottom_row(self) -> None:
        narrow = bool(self.width() and self.width() < 920)
        self._bottom_grid.removeWidget(self._cond_wrap)
        self._bottom_grid.removeWidget(self.trend_card)
        if narrow:
            self._bottom_grid.addWidget(self._cond_wrap, 0, 0)
            self._bottom_grid.addWidget(self.trend_card, 1, 0)
            self._bottom_grid.setColumnStretch(0, 1)
            self._bottom_grid.setColumnStretch(1, 0)
        else:
            self._bottom_grid.addWidget(self._cond_wrap, 0, 0)
            self._bottom_grid.addWidget(self.trend_card, 0, 1)
            self._bottom_grid.setColumnStretch(0, 56)
            self._bottom_grid.setColumnStretch(1, 44)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "title"):
            self.title.setWordWrap(self.width() < 920)
        if hasattr(self, "_hero_grid"):
            self._place_hero_row()
        if hasattr(self, "_cond_grid"):
            self._place_cond_tiles()
        if hasattr(self, "_bottom_grid"):
            self._place_bottom_row()

    def set_target_stage_height(self, target_h: int) -> None:
        """Proportionally scale middle hero row & bottom row so the 3-tier Bento fills 1440x900 edge-to-edge."""
        hero_h = max(258, min(362, int(target_h * 0.67)))
        for card in (self.plant_card, self.temp_hero_card, self.guard_hero_card):
            if card.minimumHeight() != hero_h:
                card.setMinimumHeight(hero_h)
        bot_h = max(224, min(268, int(target_h * 0.52)))
        if self.trend_card.minimumHeight() != bot_h:
            self.trend_card.setMinimumHeight(bot_h)
        for tile in self._preview_cards:
            if tile.minimumHeight() != bot_h:
                tile.setMinimumHeight(bot_h)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self.plant_scene.set_reduce_motion(self._reduce_motion)
        self.mini_plant.set_reduce_motion(self._reduce_motion)
        self.dot_temp.set_reduce_motion(self._reduce_motion)
        self.temp_arc.set_reduce_motion(self._reduce_motion)
        self.timeline.set_reduce_motion(self._reduce_motion)
        self._dots.set_reduce_motion(self._reduce_motion)
        self._hero_tide.set_reduce_motion(self._reduce_motion)
        self._b3_cooldown_bar.set_reduce_motion(self._reduce_motion)
        for c in (self.plant_card, self.temp_hero_card, self.guard_hero_card, self.trend_card, self.quick_connect_tile, self.quick_bt_tile):
            c.set_reduce_motion(self._reduce_motion)
        for step in self._b2_steps:
            step.set_reduce_motion(self._reduce_motion)
        for card in self._preview_cards:
            card.set_reduce_motion(self._reduce_motion)
        self._sync_carousel_timer()

    def _on_card_clicked(self, index: int) -> None:
        self.set_active_board(index, animate=True)

    def set_active_board(self, index: int, *, animate: bool = True) -> None:
        index = max(0, min(3, int(index)))
        changed = index != self._active_board
        self._active_board = index
        self.board_stack.setCurrentIndex(index)
        self._dots.set_active(index, animate=animate and changed)
        if changed and animate and not self._reduce_motion and self.isVisible():
            self._fade_anim.stop()
            self._fade_effect.setOpacity(0.35)
            self._fade_anim.setStartValue(0.35)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()
        else:
            self._fade_effect.setOpacity(1.0)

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
        """Populate chart, truthful sparklines, monitoring duration & top timeline strictly from real recorded history."""
        if series is not None:
            self.home_chart.show_series(series, parameters=parameters, events=events)
            self.sparkline.set_values(list(series.temperature))
            self._mon_spark.set_values(list(series.adc))
        else:
            self.home_chart.clear()
            self.sparkline.clear()
            self._mon_spark.clear()

        if today_stats is not None:
            comp = today_stats.get("complete_watering", 0)
            secs = today_stats.get("today_monitored_seconds", 0)
            hrs = secs // 3600
            mins = (secs % 3600) // 60
            self._t3_val.setText(f"{hrs}时{mins:02d}分" if hrs > 0 else f"{mins}分")
            self._t3_pill.setText("已更新" if secs > 0 else "待记录")
            self._t3_pill.setProperty("tone", "aqua" if secs > 0 else "offline")
            repolish(self._t3_pill)
            self._b3_today_pill.setText(f"今日完整补水 {comp} 次 · 已监测 {hrs}时{mins:02d}分")
            self._b3_today_pill.setProperty("tone", "normal" if comp > 0 else "offline")
            repolish(self._b3_today_pill)

        # Build strictly chronological honest top timeline nodes from real recorded series & real events
        nodes: list[dict] = []
        node_ts: list[float] = []
        if series is not None and getattr(series, "x", None):
            valid = [(float(x), float(t)) for x, t in zip(series.x, series.temperature) if x is not None and t is not None and math.isfinite(x) and math.isfinite(t)]
            if valid:
                step = max(1, len(valid) // 6)
                picks = valid[::step][:6]
                if valid[-1] not in picks:
                    picks.append(valid[-1])
                for ts, tv in picks[:7]:
                    tstr = datetime.fromtimestamp(ts, timezone.utc).astimezone().strftime("%H:%M")
                    tone = "cold" if (parameters and tv < parameters.low) else ("hot" if (parameters and tv > parameters.high) else "normal")
                    nodes.append({"time": tstr, "label": f"{tstr} 温度 {tv:.1f}°C", "tone": tone, "featured": False})
                    node_ts.append(ts)
        if latest_today:
            diary_rows = []
            for idx, ev in enumerate(latest_today[:4]):
                ev_utc = float(ev["utc"])
                tstr = local_time(ev_utc, date=False)[:5]
                diary_rows.append((f"{local_time(ev_utc, date=False)} · {ev['title']}", "本地已记录设备事件", "", "normal", "已记录", ""))
                if idx == 0:
                    ev_node = {"time": tstr, "label": f"{tstr} {ev['title'][:14]}", "tone": "aqua", "featured": True}
                    if node_ts:
                        nearest = min(range(len(node_ts)), key=lambda i: abs(node_ts[i] - ev_utc))
                        nodes[nearest] = ev_node
                    else:
                        nodes.append(ev_node)
            self._home_diary.set_rows(diary_rows)
        elif latest_today is not None:
            self._home_diary.set_rows([])
        self.timeline.set_nodes(nodes)

    def clear_history_preview(self) -> None:
        self.home_chart.clear()
        self.sparkline.clear()
        self._mon_spark.clear()
        self.timeline.clear()
        self._home_diary.set_rows([])
        self._t3_val.setText("0分")
        self._t3_pill.setText("待记录")
        self._t3_pill.setProperty("tone", "offline")
        repolish(self._t3_pill)
        self._b3_today_pill.setText("今日尚无记录")
        self._b3_today_pill.setProperty("tone", "offline")
        repolish(self._b3_today_pill)

    def set_snapshot(self, view, online: bool) -> None:
        self._online = bool(online)
        s = view.status if view else None
        p = view.parameters if view else None
        state = interpret(s, online=online, parameters=p, progress=view.progress if view else None)

        # Update Quick Connect Tile text cleanly
        self._qc_lbl.setText("实时连接" if online else "连接设备")
        self.quick_connect_tile.set_tone("normal" if online else "offline")

        # Update Hero Action Strip & Hero 1/2 Pastel Gradients truthfully by state
        self.action_box.setProperty("tone", state.tone)
        repolish(self.action_box)
        self.action.setText("下一步：" + state.action)
        self.plant_card.set_tint("bento_coral" if state.tone == "fault" else "bento_mint")
        self.temp_hero_card.set_tint("bento_connect" if state.tone == "cold" else ("bento_coral" if state.tone == "fault" else "bento_sunrise"))
        self.guard_hero_card.set_tint("bento_coral" if (online and s and s.retry_lock) else "bento_aqua")
        self.guard_hero_card.set_border_beam(bool(online and s and s.pump and not self._reduce_motion), "#2ADBD0")

        badge_map = {
            "normal": ("养护安稳", "leaf", "#0FA968", "normal", "#0E5C3E"),
            "watering": ("正在润泽补水", "watering", "#0D98A8", "aqua", "#0B5E69"),
            "cooldown": ("等待土壤吸收", "clock", "#10A86D", "normal", "#0E5C3E"),
            "dry": ("正在确认偏干", "hot", "#D96A2B", "hot", "#9E4315"),
            "high": ("温度偏高提醒", "hot", "#D96A2B", "hot", "#9E4315"),
            "confirm": ("温度变化确认中", "clock", "#D96A2B", "hot", "#9E4315"),
            "low": ("低温已停水保护", "cold", "#1D72BD", "cold", "#164F84"),
            "warming": ("冷启动检查中", "cold", "#1D72BD", "cold", "#164F84"),
            "setup": ("本地设置暂停", "clock", "#D96A2B", "hot", "#9E4315"),
            "retry": ("已达本轮上限", "fault", "#D9444B", "fault", "#A62830"),
            "fault": ("传感器待检查", "fault", "#D9444B", "fault", "#A62830"),
            "offline": ("当前状态未知", "offline", "#5D766F", "offline", "#4D655E"),
        }
        b_txt, b_g, b_gc, b_tone, b_fg = badge_map.get(state.key, badge_map["offline"])
        self.status_icon.setPixmap(icon_pixmap(b_g, color=b_gc, size=18))
        self.status_badge.setText(b_txt)
        self.status_badge.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {b_fg};")
        self._hero_pill_frame.setProperty("tone", b_tone)
        repolish(self._hero_pill_frame)

        self.title.setText(state.title)
        self.explanation.setText(state.explanation)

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
            self.temperature.setText(temp_str)
            soil_short = {1: "偏干", 2: "适中", 3: "湿润"}.get(s.soil, "异常") if s.soil_ok else "异常"
            soil_word = {1: "土壤偏干", 2: "土壤适中", 3: "土壤湿润"}.get(s.soil, "暂不可用") if s.soil_ok else "暂不可用"
            self.soil.setText(soil_word)

            if s.temp_ok:
                t_pill_txt, t_pill_tone, arc_pill = (
                    ("低温", "cold", "低温保护") if s.temp_mode == 1 else
                    ("偏高", "hot", "温度偏高") if s.temp_mode == 2 else
                    ("安全", "aqua", "温度舒爽")
                )
                self.temp_note.setText(TEMP_STATUS.get(s.temp_status, "温度采样正常"))
                t_ratio = max(0.12, min(1.0, ((s.temp_c or 24.0) - (low_lim - 4.0)) / max(1.0, (high_lim + 4.0) - (low_lim - 4.0))))
                self._eq_bars.set_level(t_ratio, "normal" if s.temp_mode == 0 else t_pill_tone)
                self._t1_val.setText("正常" if s.temp_mode == 0 else ("低温停水" if s.temp_mode == 1 else "偏高提醒"))
            else:
                t_pill_txt, t_pill_tone, arc_pill = ("异常", "fault", "温度异常")
                self.temp_note.setText("温度采样无效，请检查探头")
                self._eq_bars.set_level(None, "fault")
                self._t1_val.setText("待检查")

            self.temp_pill.setText(arc_pill)
            self.temp_pill.setProperty("tone", t_pill_tone)
            repolish(self.temp_pill)
            self._t1_pill.setText(t_pill_txt)
            self._t1_pill.setProperty("tone", t_pill_tone)
            repolish(self._t1_pill)

            self.dot_temp.set_reading(
                s.temp_c if s.temp_ok else None,
                low_limit=low_lim,
                high_limit=high_lim,
                tone="normal" if (s.temp_ok and s.temp_mode == 0) else t_pill_tone,
                pill_text=arc_pill,
            )
            self.temp_arc.set_reading(
                s.temp_c if s.temp_ok else None,
                low_limit=low_lim,
                high_limit=high_lim,
                tone="normal" if (s.temp_ok and s.temp_mode == 0) else t_pill_tone,
                pill_text=arc_pill,
            )

            # Soil tile + Right Hero soil summary
            if s.soil_ok:
                s_pill, s_tone = (("偏干", "hot") if s.soil == 1 else ("稳定", "normal"))
                self._t0_val.setText(soil_short)
                self._t0_pill.setText(s_pill)
                self._t0_pill.setProperty("tone", s_tone)
                self.soil_pill.setText(soil_word)
                self.soil_pill.setProperty("tone", s_tone)
            else:
                self._t0_val.setText("异常")
                self._t0_pill.setText("待检")
                self._t0_pill.setProperty("tone", "fault")
                self.soil_pill.setText("检测异常")
                self.soil_pill.setProperty("tone", "fault")
            repolish(self._t0_pill)
            repolish(self.soil_pill)

            # Right Hero 3 Crystal Drops + Tide Bar
            gap_sec = max(1, (p.gap if p else 10) * 60)
            self._hero_drops.set_values(online=True, attempts=s.attempts, retry_max=retry_max, retry_lock=bool(s.retry_lock))
            self._hero_tide.setRange(0, gap_sec)
            if s.cooldown > 0:
                self._hero_tide.setValue(min(gap_sec, s.cooldown))
            else:
                self._hero_tide.setValue(int(gap_sec * min(1.0, s.attempts / max(1, retry_max))) if s.attempts > 0 else 0)
            wait_str = f"等 {duration(s.cooldown)}" if s.cooldown > 0 else ("达上限待检" if s.retry_lock else "无等待")
            self._hero_soil_foot.setText(f"{soil_word} · {wait_str}")

            # Rhythm Tile 2
            step_short = ("检测中", "确认干", "补水中", "待吸收", "复查中")
            self._t2_val.setText("已暂停" if state.paused else (step_short[state.phase] if 0 <= state.phase < 5 else "检测中"))
            self._t2_pill.setText("暂停中" if state.paused else "进行中")
            self._t2_pill.setProperty("tone", "hot" if state.paused else "hot")
            if not state.paused:
                self._t2_pill.setProperty("tone", "aqua" if s.pump else "hot")
            repolish(self._t2_pill)
            self._c2_dots.set_state(state.phase, state.paused)

            self.auto.setText("自动养护状态：" + ("正在补水" if s.pump else ("等待吸收" if s.cooldown else ("保护暂停" if state.paused else "自动检测中"))))
        else:
            self.temperature.setText("—")
            self.soil.setText("暂不可用")
            self.dot_temp.set_reading(None, low_limit=low_lim, high_limit=high_lim, tone="offline", pill_text="等待数据")
            self.temp_arc.set_reading(None, low_limit=low_lim, high_limit=high_lim, tone="offline", pill_text="等待数据")
            self._hero_drops.set_values(online=False, attempts=0, retry_max=3, retry_lock=False)
            self._hero_tide.setRange(0, 600)
            self._hero_tide.setValue(0)
            self._hero_soil_foot.setText("土壤未知 · 当前未连接")
            self._t0_val.setText("未知")
            self._t1_val.setText("未知")
            self._t2_val.setText("未连接")
            self._eq_bars.set_level(None, "offline")
            self._c2_dots.set_state(-1, True)
            for pill in (self.temp_pill, self.soil_pill, self._t0_pill, self._t1_pill, self._t2_pill):
                pill.setText("未知")
                pill.setProperty("tone", "offline")
                repolish(pill)
            self.auto.setText("自动养护状态：当前未知")

        # Sync Boards 2 & 3 detail views
        for i, step in enumerate(self._b2_steps):
            is_cur = bool(online and (not state.paused) and i == state.phase)
            is_done = bool(online and (not state.paused) and state.phase > i)
            step.set_step_state(current=is_cur, done=is_done, paused=bool(online and state.paused))
            self._b2_checks[i].setVisible(is_done)
        if online and state.paused:
            self._b2_paused_lbl.setText(f"自动养护已暂停（保护／设置中）：{state.title}")
            self._b2_paused_banner.show()
            self._b2_phase_pill.setText("保护暂停")
            self._b2_phase_pill.setProperty("tone", "fault" if state.tone == "fault" else "hot")
        elif online:
            self._b2_paused_banner.hide()
            self._b2_phase_pill.setText(f"当前：{state.title[:14]}")
            self._b2_phase_pill.setProperty("tone", "aqua" if state.key == "watering" else "normal")
        else:
            self._b2_paused_banner.hide()
            self._b2_phase_pill.setText("当前未知")
            self._b2_phase_pill.setProperty("tone", "offline")
        repolish(self._b2_phase_pill)

        if online and s:
            gap_sec = max(1, (p.gap if p else 10) * 60)
            self._b3_drops.set_values(online=True, attempts=s.attempts, retry_max=retry_max, retry_lock=bool(s.retry_lock))
            self._b3_cooldown_bar.setRange(0, gap_sec)
            self._b3_cooldown_bar.setValue(min(gap_sec, max(0, s.cooldown)))
            if s.retry_lock:
                self._b3_badge.setText("达上限 · 需按S2恢复")
                self._b3_badge.setProperty("tone", "fault")
                self._b3_summary.setText(f"已补水 {s.attempts}/{retry_max} 次，请检查装置后长按 S2 键 2 秒。")
            elif s.cooldown > 0:
                self._b3_badge.setText(f"{s.attempts}/{retry_max} · 吸收等待中")
                self._b3_badge.setProperty("tone", "aqua")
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

        # Exception-first focus lock: urgent state snaps to Board 0 panoramic overview
        urgent = (not online) or state.key in ("fault", "low", "retry", "setup", "offline")
        was_locked = self._locked_by_alert
        self._locked_by_alert = urgent
        if urgent and not was_locked:
            self.set_active_board(0, animate=False)
        self._sync_carousel_timer()
