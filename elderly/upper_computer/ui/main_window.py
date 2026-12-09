"""CareBloom V4.0 MainWindow: 汤圆十里 Luminous Pastel Aurora Shell, Floating Island Collapsible Sidebar, Dense Bento & Glass Bluetooth Drawer."""
from datetime import datetime
import logging
import math
from pathlib import Path
import time
import uuid

from PySide6.QtCore import QDateTime, QEasingCurve, QLockFile, QPointF, QPropertyAnimation, QRectF, QSize, QTimer, Qt, Slot
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import (
    QComboBox, QDateTimeEdit, QFileDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout,
    QLabel, QMainWindow, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from app.paths import Profiles, database_path
from communication.history import HistoryJob
from communication.worker import Receiver
from database.store import Page, Store
from services.care_state import interpret
from services.remote import RemoteSession
from tools.simulator import SCENARIOS
from ui.assets import asset_pixmap
from ui.components import TactileCeramicButton, app_icon, button, glyph_icon, icon_pixmap, label, local_time
from ui.connection import ConnectionDialog
from ui.dialogs import DataManagementDialog
from ui.pages import CarePage, HelpPage, HomePage, RemindersPage
from ui.remote_panel import RemotePanel
from ui.sidebar import FloatingIslandSidebar
from ui.theme import STYLESHEET, repolish

LOGGER = logging.getLogger("smart_planter.elderly.ui")
APP_BASE_TITLE = "安心养护｜CareBloom — Elderly Plant Care"


class _AuroraMeshShell(QWidget):
    """Luminous 4-quadrant diffused pastel aurora canvas adopting 汤圆十里's exact 8 pastel HEX palettes.

    Gently drifts in a serene ~22-second breathing loop when live/active, and halts to zero timers immediately
    under reduce_motion=True, hidden, or minimized states.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._reduce_motion = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._step)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self._sync_timer()
        self.update()

    def is_animating(self) -> bool:
        return self._timer.isActive()

    def _sync_timer(self) -> None:
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        should_run = (not self._reduce_motion) and visible
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _step(self) -> None:
        self._phase = (self._phase + 0.034) % (2.0 * math.pi)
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
        if w <= 1.0 or h <= 1.0:
            p.end()
            return

        # Luminous high-key pastel base canvas
        base = QLinearGradient(0.0, 0.0, w, h)
        base.setColorAt(0.0, QColor("#F8FFE8"))   # whisper of #FFFFD0 / #DDFFC2
        base.setColorAt(0.45, QColor("#F2FCFF"))  # whisper of #D8EFFF / #B6FAFF
        base.setColorAt(1.0, QColor("#FBF4FF"))   # whisper of #EEE1FF / #FFDCDC
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(base)
        p.drawRect(QRectF(0.0, 0.0, w, h))

        dx = math.sin(self._phase) * w * 0.025 if not self._reduce_motion else 0.0
        dy = math.cos(self._phase * 0.85) * h * 0.025 if not self._reduce_motion else 0.0
        span = max(w, h)

        # 汤圆十里 exact diffused pastel blooms (zero gray mud, zero neon eye-strain!)
        blooms = (
            # Top-Left: Buttercream Lemon & Fresh Lime (#FFFFD0 / #DDFFC2)
            (w * 0.09 + dx, h * 0.10 + dy, span * 0.46, QColor(255, 255, 208, 175)),
            (w * 0.24 - dx * 0.5, h * 0.22 + dy, span * 0.36, QColor(207, 255, 189, 130)),
            # Top-Center / Top-Right: Sky Mist & Mint Aqua (#D8EFFF / #B9DFFF / #B6FAFF)
            (w * 0.62 + dx * 0.7, h * 0.08 - dy * 0.5, span * 0.44, QColor(185, 223, 255, 155)),
            (w * 0.92 - dx, h * 0.14 + dy, span * 0.42, QColor(182, 250, 255, 145)),
            # Bottom-Left: Apricot Peach & Mint Glow (#FFEAE1 / #ACFFF1)
            (w * 0.12 - dx, h * 0.88 - dy, span * 0.42, QColor(255, 234, 225, 155)),
            (w * 0.42 + dx * 0.6, h * 0.86 + dy * 0.5, span * 0.38, QColor(172, 255, 241, 125)),
            # Bottom-Right: Lavender Lilac & Rose Blush (#D2CDFF / #FFDCDC / #FFC5CE)
            (w * 0.88 + dx * 0.6, h * 0.84 - dy, span * 0.48, QColor(210, 205, 255, 145)),
            (w * 0.96 - dx * 0.5, h * 0.56 + dy * 0.6, span * 0.36, QColor(255, 220, 220, 125)),
        )
        for cx, cy, rad, col in blooms:
            g = QRadialGradient(QPointF(cx, cy), rad)
            g.setColorAt(0.0, col)
            g.setColorAt(0.52, QColor(col.red(), col.green(), col.blue(), int(col.alpha() * 0.42)))
            g.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.end()


class CurrentStack(QWidget):
    """Only the visible page contributes to the scroll area's layout budget."""

    def __init__(self):
        super().__init__()
        self._pages = []
        self._index = -1
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def addWidget(self, page):
        page.setParent(self)
        page.hide()
        self._pages.append(page)
        if self._index < 0:
            self.setCurrentIndex(0)

    def currentWidget(self):
        return self._pages[self._index] if self._index >= 0 else None

    def currentIndex(self):
        return self._index

    def setCurrentIndex(self, index):
        if index == self._index:
            return
        old = self.currentWidget()
        if old:
            self._layout.removeWidget(old)
            old.hide()
        self._index = index
        current = self.currentWidget()
        self._layout.addWidget(current)
        current.show()
        self.updateGeometry()

    def sizeHint(self):
        return self.currentWidget().sizeHint() if self.currentWidget() else QSize(640, 380)

    def minimumSizeHint(self):
        return QSize(0, 0)

    def heightForWidth(self, width):
        current = self.currentWidget()
        return current.heightForWidth(width) if current and current.hasHeightForWidth() else self.sizeHint().height()


class MainWindow(QMainWindow):
    def __init__(self, data_dir, *, demo=False, scenario="normal", auto_start=True, demo_port=""):
        super().__init__()
        self.root = Path(data_dir)
        self.demo, self.scenario, self.demo_port = demo, scenario, demo_port
        self.profiles = Profiles(self.root)
        self.profile = None
        if not demo:
            self._ensure_real_profile()
        self.profile_id = "demo" if demo else self.profile["id"]
        self.scope = uuid.uuid4().hex
        self.query_epoch = 0
        self._scenario_gen = 0
        self.receiver = None
        self.remote = RemoteSession()
        self.jobs = set()
        self._pending_action = None
        self._closing = False
        self._close_started_mono = None
        self._last_history = 0
        self._dirty = True
        self._history_job = None
        self._export_job = None
        self.view = None
        self.statistics = {}
        self._connection_fault_key = None
        self._anchors = {"watering": None, "reminders": None}
        self._cursors = {"watering": [None], "reminders": [None]}
        self._last_pages = {}
        self._syncing_range = False
        self._user_toggled_sidebar = False
        self._last_remote_snap = None
        self.reduce_motion = False

        self.setWindowTitle(APP_BASE_TITLE + (" · 演示模式" if demo else ""))
        self.setWindowIcon(app_icon())
        self.setMinimumSize(640, 380)
        self.resize(1366, 768)
        self.setStyleSheet(STYLESHEET)

        self._shell = _AuroraMeshShell()
        self._shell.setObjectName("shell")
        self._outer_row = QHBoxLayout(self._shell)
        self._outer_row.setContentsMargins(12, 12, 14, 10)
        self._outer_row.setSpacing(14)
        self.setCentralWidget(self._shell)

        # ==================== 1. LEFT FLOATING ISLAND COLLAPSIBLE SIDEBAR (224px <-> 74px) ====================
        self.sidebar = FloatingIslandSidebar(demo=demo)
        self.sidebar.navigate_requested.connect(self.navigate)
        self.sidebar.collapsed_changed.connect(self._on_sidebar_collapsed_changed)
        self.sidebar.collapse_btn.clicked.connect(self._mark_sidebar_user_choice)
        self._outer_row.addWidget(self.sidebar, 0)

        # Standard aliases wired directly to FloatingIslandSidebar controls
        self.nav_buttons = self.sidebar.nav_buttons
        self.remote_drawer_btn = self.sidebar.remote_drawer_btn
        self.motion_button = self.sidebar.motion_button
        self.demo_button = self.sidebar.demo_button
        self.connect_button = self.sidebar.connect_button
        self.status_pill = self.connect_button

        self.remote_drawer_btn.toggled.connect(self._toggle_remote_drawer)
        self.motion_button.toggled.connect(self.set_reduce_motion)
        self.demo_button.clicked.connect(self._toggle_source)
        self.connect_button.clicked.connect(self._connect_clicked)

        # ==================== 2. RIGHT MAIN STAGE COLUMN (Compact V4-2 Header + Workspace + Drawer) ====================
        main_col = QVBoxLayout()
        main_col.setContentsMargins(0, 0, 0, 0)
        main_col.setSpacing(10)

        # Compact V4-2 Top Bar (zero duplicated brand or headline across expanded/collapsed & all 4 pages!)
        self._top_bar = QWidget()
        tb_row = QHBoxLayout(self._top_bar)
        tb_row.setContentsMargins(4, 2, 4, 2)
        tb_row.setSpacing(10)

        self._top_brand_wrap = QWidget()
        tb_bw = QHBoxLayout(self._top_brand_wrap)
        tb_bw.setContentsMargins(0, 0, 0, 0)
        tb_bw.setSpacing(9)
        tb_ico = QLabel()
        tb_ico.setFixedSize(36, 36)
        b_px = asset_pixmap("v4_nav_home", 36)
        if b_px.isNull():
            b_px = asset_pixmap("nav_home", 36)
        if not b_px.isNull():
            tb_ico.setPixmap(b_px)
        tb_bw.addWidget(tb_ico, 0, Qt.AlignmentFlag.AlignVCenter)

        tb_brand_col = QVBoxLayout()
        tb_brand_col.setSpacing(0)
        tb_bt = label("安心养护", "brand")
        tb_bt.setWordWrap(False)
        tb_bt.setStyleSheet("font-size: 18px; font-weight: 800; color: #0E2B23;")
        tb_bs = label("CareBloom", "brandSub")
        tb_bs.setWordWrap(False)
        tb_brand_col.addWidget(tb_bt)
        tb_brand_col.addWidget(tb_bs)
        tb_bw.addLayout(tb_brand_col)
        tb_row.addWidget(self._top_brand_wrap)

        self._top_div = QFrame()
        self._top_div.setFrameShape(QFrame.Shape.VLine)
        self._top_div.setFixedHeight(26)
        self._top_div.setStyleSheet("color: rgba(140, 185, 175, 150);")
        tb_row.addWidget(self._top_div)

        self._top_headline = label("暂时无法获取设备数据，当前状态未知。")
        self._top_headline.setWordWrap(False)
        self._top_headline.setStyleSheet("font-size: 22px; font-weight: 800; color: #0F2B23;")
        tb_row.addWidget(self._top_headline, 0, Qt.AlignmentFlag.AlignVCenter)

        self._top_pill_frame = QFrame()
        self._top_pill_frame.setProperty("role", "heroStatusPill")
        self._top_pill_frame.setProperty("tone", "offline")
        tp_l = QHBoxLayout(self._top_pill_frame)
        tp_l.setContentsMargins(10, 3, 13, 3)
        tp_l.setSpacing(6)
        self._top_pill_ico = QLabel()
        self._top_pill_ico.setFixedSize(16, 16)
        self._top_pill_ico.setPixmap(icon_pixmap("leaf", "#10A86D", 16))
        self._top_pill_lbl = label("当前未知", "secondary")
        self._top_pill_lbl.setWordWrap(False)
        self._top_pill_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #3D5A52;")
        tp_l.addWidget(self._top_pill_ico)
        tp_l.addWidget(self._top_pill_lbl)
        tb_row.addWidget(self._top_pill_frame, 0, Qt.AlignmentFlag.AlignVCenter)
        tb_row.addStretch(1)
        self._top_bar.hide()
        main_col.addWidget(self._top_bar)

        # Demo Mode Bar & Alert Banner
        self.demo_bar = QFrame()
        self.demo_bar.setStyleSheet(
            "QFrame { background: rgba(255, 250, 224, 215); border: 1.4px solid rgba(255, 255, 255, 235); border-radius: 16px; }"
        )
        demo_layout = QHBoxLayout(self.demo_bar)
        demo_layout.setContentsMargins(14, 5, 14, 5)
        demo_layout.setSpacing(10)
        demo_badge = label("演示数据 · 非真实设备（与真实档案完全隔离）", "demo")
        demo_badge.setStyleSheet("background: transparent; border: none; padding: 0; font-size: 13px; font-weight: 700; color: #8A440F;")
        demo_layout.addWidget(demo_badge)
        self.scene_combo = QComboBox()
        for key, name in SCENARIOS.items():
            self.scene_combo.addItem(name, key)
        self.scene_combo.setCurrentIndex(max(0, self.scene_combo.findData(scenario)))
        self.scene_combo.setAccessibleName("演示预置场景")
        self.scene_combo.setMinimumHeight(32)
        self.scene_combo.currentIndexChanged.connect(self._scene_changed)
        demo_layout.addWidget(self.scene_combo, 1)
        self.demo_bar.setVisible(demo)
        main_col.addWidget(self.demo_bar)

        self.banner = label("", "demo")
        self.banner.hide()
        main_col.addWidget(self.banner)
        if self.profiles.recovery_notice:
            self.banner.setText(self.profiles.recovery_notice)
            self.banner.show()

        # ==================== 3. WORKSPACE ROW: CENTER SCROLL + RIGHT FLOATING BLUETOOTH DRAWER ====================
        workspace_row = QHBoxLayout()
        workspace_row.setContentsMargins(0, 0, 0, 0)
        workspace_row.setSpacing(14)

        center_col = QVBoxLayout()
        center_col.setContentsMargins(0, 0, 0, 0)
        center_col.setSpacing(10)

        # Time-Range Filter Pill Bar (visible on Care/Reminders pages)
        self.filter_bar = QFrame()
        self.filter_bar.setProperty("role", "panel")
        f_outer = QVBoxLayout(self.filter_bar)
        f_outer.setContentsMargins(14, 7, 14, 7)
        f_outer.setSpacing(7)

        f_top = QHBoxLayout()
        f_top.setSpacing(8)
        self._range_specs = (("今天", 0), ("近1小时", 1), ("近6小时", 6), ("近24小时", 24), ("自定义", -1))
        self._range_chips: list[QPushButton] = []
        self.range_combo = QComboBox()
        self.range_combo.setAccessibleName("历史记录时间区间")
        for idx, (r_txt, hours) in enumerate(self._range_specs):
            self.range_combo.addItem(r_txt, hours)
            chip = TactileCeramicButton(r_txt)
            chip.setCheckable(True)
            chip.setProperty("role", "chipPill")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda checked=False, i=idx: self._chip_range_selected(i))
            self._range_chips.append(chip)
            f_top.addWidget(chip)
        self._range_chips[0].setChecked(True)
        self.range_combo.hide()
        self.range_combo.currentIndexChanged.connect(self._range_changed)

        f_top.addStretch(1)
        self.query_button = button("刷新记录", role="utilPill")
        self.query_button.setMinimumHeight(34)
        self.query_button.setIcon(glyph_icon("refresh", "#184639", 14))
        self.query_button.setIconSize(QSize(14, 14))
        self.query_button.clicked.connect(self._reset_query)
        f_top.addWidget(self.query_button)
        f_outer.addLayout(f_top)

        self._custom_time_row = QWidget()
        ct_l = QHBoxLayout(self._custom_time_row)
        ct_l.setContentsMargins(0, 0, 0, 0)
        ct_l.setSpacing(10)
        self.start_edit, self.end_edit = QDateTimeEdit(), QDateTimeEdit()
        self.start_edit.setAccessibleName("开始时间")
        self.end_edit.setAccessibleName("结束时间")
        for edit in (self.start_edit, self.end_edit):
            edit.setDisplayFormat("yyyy-MM-dd HH:mm")
            edit.setCalendarPopup(True)
        ct_l.addWidget(label("开始", "caption"))
        ct_l.addWidget(self.start_edit, 1)
        ct_l.addWidget(label("结束", "caption"))
        ct_l.addWidget(self.end_edit, 1)
        self._custom_time_row.hide()
        f_outer.addWidget(self._custom_time_row)
        self.filter_bar.hide()
        center_col.addWidget(self.filter_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        canvas = QWidget()
        canvas.setObjectName("canvas")
        content = QVBoxLayout(canvas)
        content.setContentsMargins(0, 0, 4, 4)
        content.setSpacing(0)

        self.pages = CurrentStack()
        self.pages.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.home, self.care_page, self.reminders_page, self.help_page = (
            HomePage(), CarePage(), RemindersPage(), HelpPage()
        )
        for page in (self.home, self.care_page, self.reminders_page, self.help_page):
            self.pages.addWidget(page)
        content.addWidget(self.pages)
        content.addStretch(1)
        self.scroll.setWidget(canvas)
        center_col.addWidget(self.scroll, 1)

        # Serene Minimal Footer
        foot_row = QHBoxLayout()
        foot_row.setContentsMargins(4, 0, 4, 0)
        foot_row.setSpacing(8)
        self.footer = label("本地离线保存 · 设备保护持续有效 · 左侧可随时展开蓝牙遥控与收起侧栏", "caption")
        self.connection_text = label("尚未连接设备", "caption")
        self.connection_text.setWordWrap(False)
        foot_row.addWidget(self.footer, 1)
        foot_row.addWidget(self.connection_text)
        center_col.addLayout(foot_row)

        workspace_row.addLayout(center_col, 1)

        # Right Floating Frosted Glass Bluetooth Remote Drawer (Exact V4-2!)
        self.remote_panel = RemotePanel()
        self._remote_opacity = QGraphicsOpacityEffect(self.remote_panel)
        self._remote_opacity.setOpacity(1.0)
        self.remote_panel.setGraphicsEffect(self._remote_opacity)
        self._remote_anim = QPropertyAnimation(self._remote_opacity, b"opacity", self)
        self._remote_anim.setDuration(210)
        self._remote_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self.remote_panel.enable_requested.connect(self._remote_enable)
        self.remote_panel.key_requested.connect(self._remote_key)
        self.remote_panel.close_requested.connect(lambda: self.remote_drawer_btn.setChecked(False))
        self.remote_panel.hide()
        workspace_row.addWidget(self.remote_panel, 0)

        # Backward-compatible shortcut button (`test_remote.py`)
        self.remote_shortcut = QPushButton("蓝牙按键与设置 →")
        self.remote_shortcut.setProperty("role", "utilPill")
        self.remote_shortcut.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remote_shortcut.clicked.connect(self._open_remote_on_care)
        self.remote_shortcut.hide()

        main_col.addLayout(workspace_row, 1)
        self._outer_row.addLayout(main_col, 1)

        # Signals
        self.home.connect_requested.connect(self._connect_clicked)
        self.home.remote_drawer_requested.connect(lambda: self.remote_drawer_btn.setChecked(not self.remote_drawer_btn.isChecked()))
        self.help_page.export_button.clicked.connect(self._export)
        self.help_page.export_cancel.clicked.connect(self._cancel_export)
        self.help_page.data_button.clicked.connect(self._open_data_management)
        self.care_page.pager.previous.clicked.connect(lambda: self._turn_page("watering", False))
        self.care_page.pager.next.clicked.connect(lambda: self._turn_page("watering", True))
        self.reminders_page.pager.previous.clicked.connect(lambda: self._turn_page("reminders", False))
        self.reminders_page.pager.next.clicked.connect(lambda: self._turn_page("reminders", True))
        self.start_edit.setDateTime(QDateTime.currentDateTime().addSecs(-3600))
        self.end_edit.setDateTime(QDateTime.currentDateTime())

        self.setTabOrder(self.nav_buttons[0], self.nav_buttons[1])
        self.setTabOrder(self.nav_buttons[1], self.nav_buttons[2])
        self.setTabOrder(self.nav_buttons[2], self.remote_drawer_btn)
        self.setTabOrder(self.remote_drawer_btn, self.nav_buttons[3])
        self.setTabOrder(self.nav_buttons[3], self.connect_button)
        self.setTabOrder(self.connect_button, self.motion_button)
        self.setTabOrder(self.motion_button, self.demo_button)

        self.navigate(0)
        self.show_snapshot(None)
        self.connect_button.setFocus(Qt.FocusReason.OtherFocusReason)

        self.watchdog = QTimer(self)
        self.watchdog.setInterval(250)
        self.watchdog.timeout.connect(self._tick)
        self.watchdog.start()
        if demo and auto_start:
            QTimer.singleShot(0, self._start_demo)
        else:
            if not demo:
                self._try_startup_crash_recovery()
            QTimer.singleShot(0, self._request_history)

    def _mark_sidebar_user_choice(self) -> None:
        self._user_toggled_sidebar = True

    def _on_sidebar_collapsed_changed(self, _collapsed: bool) -> None:
        self._sync_top_bar_visibility()
        self._sync_home_stage_height()
        self.pages.updateGeometry()

    def _sync_top_bar_visibility(self) -> None:
        on_home = self.pages.currentIndex() == 0
        collapsed = self.sidebar.is_collapsed()
        show_top = collapsed or (not on_home)
        self._top_brand_wrap.setVisible(collapsed)
        self._top_div.setVisible(collapsed and not on_home)
        self._top_headline.setVisible(not on_home)
        self._top_pill_frame.setVisible(not on_home)
        self._top_bar.setVisible(show_top and self.height() >= 480)

    def _sync_remote_panel(self, force: bool = False) -> None:
        snap = self.remote.snapshot()
        if force or snap != self._last_remote_snap:
            self._last_remote_snap = snap
            self.remote_panel.set_state(snap)

    def _toggle_remote_drawer(self, checked: bool) -> None:
        self._remote_anim.stop()
        self.remote_panel.setVisible(bool(checked))
        self._sync_remote_panel(force=True)
        self.sidebar.update()
        if checked and not self.reduce_motion and self.isVisible():
            self._remote_opacity.setOpacity(0.45)
            self._remote_anim.setStartValue(0.45)
            self._remote_anim.setEndValue(1.0)
            self._remote_anim.start()
        else:
            self._remote_opacity.setOpacity(1.0)
        self._sync_home_stage_height()
        self.pages.updateGeometry()

    def _open_remote_on_care(self) -> None:
        self.navigate(1)
        self.remote_drawer_btn.setChecked(True)

    def _chip_range_selected(self, index: int) -> None:
        if self._syncing_range:
            return
        self._syncing_range = True
        try:
            for i, chip in enumerate(self._range_chips):
                chip.setChecked(i == index)
            self.range_combo.setCurrentIndex(index)
        finally:
            self._syncing_range = False
        self._range_changed()

    def _sync_home_stage_height(self) -> None:
        if hasattr(self, "scroll") and hasattr(self, "home"):
            vh = self.scroll.viewport().height()
            if vh > 480:
                self.home.set_target_stage_height(int(vh * 0.60))
            else:
                self.home.set_target_stage_height(260)

    def _try_startup_crash_recovery(self):
        path = self.db_path
        if self.demo or not path.exists() or (self.receiver and self.receiver.isRunning()):
            return
        lock = QLockFile(str(path) + ".writer.lock")
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            return
        store = None
        try:
            store = Store(path, self.profile_id, demo=False, read_only=False)
            summary = store.recover_abrupt_exit()
            store.flush()
            if summary.get("recovered_sessions"):
                LOGGER.warning("Pre-connect startup recovery closed abrupt session: %s", summary)
        except Exception:
            LOGGER.warning("Pre-connect startup recovery skipped", exc_info=True)
        finally:
            if store is not None:
                store.close()
            if lock.isLocked():
                lock.unlock()

    def _ensure_real_profile(self):
        active = self.profiles.active_items()
        if not active:
            self.profile = self.profiles.create("我的花盆")
        elif self.profile is None or self.profile.get("archived"):
            self.profile = active[0]

    @property
    def db_path(self):
        return database_path(self.root, self.profile_id, demo=self.demo)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "sidebar") and not self._user_toggled_sidebar:
            if self.width() < 1020 and not self.sidebar.is_collapsed():
                self.sidebar.set_collapsed(True, animate=False)
            elif self.width() >= 1160 and self.sidebar.is_collapsed():
                self.sidebar.set_collapsed(False, animate=False)
        self._sync_top_bar_visibility()
        self._sync_home_stage_height()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_top_bar_visibility()
        self._sync_home_stage_height()

    @Slot(bool)
    def set_reduce_motion(self, enabled: bool):
        self.reduce_motion = bool(enabled)
        self.motion_button.setText("静止显示" if self.reduce_motion else "柔和动效")
        self._shell.set_reduce_motion(self.reduce_motion)
        self.sidebar.set_reduce_motion(self.reduce_motion)
        self.remote_panel.set_reduce_motion(self.reduce_motion)
        if self.reduce_motion:
            self._remote_anim.stop()
            self._remote_opacity.setOpacity(1.0)
        self.home.set_reduce_motion(self.reduce_motion)
        self.care_page.set_reduce_motion(self.reduce_motion)
        self.reminders_page.set_reduce_motion(self.reduce_motion)
        self.help_page.set_reduce_motion(self.reduce_motion)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.sidebar.set_active_index(index, animate=True)
        self.filter_bar.setVisible(index in (1, 2))
        self._sync_top_bar_visibility()
        self.scroll.verticalScrollBar().setValue(0)
        self._sync_home_stage_height()
        self.pages.updateGeometry()
        self._dirty = True

    def _range(self):
        now = time.time()
        hours = self.range_combo.currentData()
        if hours == -1:
            return self.start_edit.dateTime().toSecsSinceEpoch(), self.end_edit.dateTime().toSecsSinceEpoch()
        if hours == 0:
            return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp(), now
        return now - hours * 3600, now

    def _range_changed(self):
        idx = self.range_combo.currentIndex()
        if not self._syncing_range:
            self._syncing_range = True
            for i, chip in enumerate(self._range_chips):
                chip.setChecked(i == idx)
            self._syncing_range = False
        custom = self.range_combo.currentData() == -1
        self._custom_time_row.setVisible(custom)
        self._reset_query()

    def _reset_query(self):
        start, end = self._range()
        if end <= start:
            self.banner.setText("结束时间必须晚于开始时间。")
            self.banner.show()
            return
        self.query_epoch += 1
        self._anchors = {"watering": None, "reminders": None}
        self._cursors = {"watering": [None], "reminders": [None]}
        self._request_history()

    def _clear_source(self):
        self.remote.transport_reset("设备来源已切换，蓝牙按键已关闭")
        self.scope = uuid.uuid4().hex
        self.view = None
        self.statistics = {}
        self._connection_fault_key = None
        for job in list(self.jobs):
            job.request_stop()
        self._history_job = None
        self._export_job = None
        self.help_page.export_button.setEnabled(True)
        self.help_page.export_cancel.hide()
        self.help_page.export_status.setText("已切换来源；导出范围与记录区间相同，旧来源任务已取消。")
        self.care_page.chart.clear()
        self.care_page.clear_history_preview()
        self.home.clear_history_preview()
        self.care_page.watering.set_rows([])
        self.reminders_page.rows.set_rows([])
        self.sidebar.set_unread_reminders(0)
        self.care_page.reset_today_stats()
        self._last_pages.clear()
        self._anchors = {"watering": None, "reminders": None}
        self._cursors = {"watering": [None], "reminders": [None]}
        self.banner.hide()
        self.show_snapshot(None)

    def _after_stop(self, action):
        if self.receiver and self.receiver.isRunning():
            self._pending_action = action
            self.receiver.request_stop()
            self.connect_button.setEnabled(False)
            self.demo_button.setEnabled(False)
            self.connection_text.setText("正在停止接收并保存记录…")
        else:
            action()

    def _toggle_source(self):
        def change():
            self.demo = not self.demo
            if not self.demo:
                self._ensure_real_profile()
            self.profile_id = "demo" if self.demo else self.profile["id"]
            self._clear_source()
            self.demo_bar.setVisible(self.demo)
            self.demo_button.setText("返回真实" if self.demo else "演示模式")
            self.connect_button.set_status("offline", "开始演示" if self.demo else "连接设备", live=False)
            self.setWindowTitle(APP_BASE_TITLE + (" · 演示模式" if self.demo else ""))
            if self.demo:
                self._start_demo()
            else:
                self.connection_text.setText("真实设备入口 · 尚未连接")
                self._request_history()
        self._after_stop(change)

    def _connect_clicked(self):
        if self.receiver and self.receiver.isRunning():
            self._after_stop(self._stopped_by_user)
            return
        if self.demo:
            self._start_demo()
            return
        dialog = ConnectionDialog(self.profiles, self)
        if dialog.exec():
            profile_id, port, baud, _ = dialog.selected
            self.profile = next(p for p in self.profiles.items if p["id"] == profile_id)
            self.profile_id = profile_id
            self._clear_source()
            self._start_receiver(port=port, baud=baud)

    def _start_demo(self):
        if self.receiver and self.receiver.isRunning():
            return
        self._scenario_gen += 1
        self._start_receiver(
            port=self.demo_port,
            scenario=self.scene_combo.currentData(),
            scenario_gen=self._scenario_gen,
        )

    def _start_receiver(self, **kwargs):
        self._connection_fault_key = None
        self.receiver = Receiver(self.db_path, self.profile_id, demo=self.demo, remote=self.remote, **kwargs)
        self.receiver.snapshot.connect(self._snapshot_received)
        self.receiver.connection.connect(self._connection_received)
        self.receiver.statistics.connect(self._statistics_received)
        self.receiver.failure.connect(self._failure_received)
        self.receiver.saved.connect(self._saved)
        self.receiver.finished.connect(self._receiver_finished)
        self.connect_button.set_status("offline", "等待数据", live=False)
        self.connect_button.setEnabled(True)
        self.demo_button.setEnabled(True)
        self.receiver.start()

    @Slot()
    def _scene_changed(self):
        self.scenario = self.scene_combo.currentData()
        if self.demo:
            self._scenario_gen += 1
            self._clear_source()
            if self.receiver and self.receiver.isRunning():
                self.receiver.set_scenario(self.scenario, self._scenario_gen)

    @Slot(object)
    def _snapshot_received(self, view):
        if self.sender() is not self.receiver:
            return
        if self.demo and not self.demo_port and getattr(view, "scenario_gen", 0) != self._scenario_gen:
            return
        self.show_snapshot(view)

    @Slot(str, str)
    def _connection_received(self, key, text):
        if self.sender() is self.receiver:
            self.connection_text.setText(text)
            if key in ("wrong_product", "source_error", "reconnecting"):
                self._connection_fault_key = key
                self.banner.setText(text)
                self.banner.show()
                self.connect_button.set_status(
                    "fault" if key == "wrong_product" else "hot",
                    "误连拦截" if key == "wrong_product" else "重连中",
                    live=False,
                )
            elif key in ("waiting", "demo"):
                if self._connection_fault_key == "reconnecting":
                    self._connection_fault_key = None
                    self.banner.hide()

    @Slot(object)
    def _statistics_received(self, statistics):
        if self.sender() is self.receiver:
            self.statistics = statistics

    @Slot(str)
    def _failure_received(self, text):
        if self.sender() is self.receiver:
            self._connection_fault_key = "failure"
            self.banner.setText(text)
            self.banner.show()
            self.connection_text.setText("接收或保存失败，当前状态未知")
            self.show_snapshot(None)

    @Slot()
    def _saved(self):
        self._dirty = True

    @Slot()
    def _receiver_finished(self):
        sender = self.sender()
        if sender is not None:
            sender.deleteLater()
        if sender is not self.receiver:
            return
        self.receiver = None
        self.connect_button.setEnabled(True)
        self.demo_button.setEnabled(True)
        self.connect_button.set_status("offline", "开始演示" if self.demo else "连接设备", live=False)
        self.view = None
        self.show_snapshot(None)
        action, self._pending_action = self._pending_action, None
        if action and not self._closing:
            action()

    def _stopped_by_user(self):
        self._connection_fault_key = None
        self.connection_text.setText("已停止接收，当前状态未知")
        self.show_snapshot(None)
        self._request_history()

    def show_snapshot(self, view):
        self.view = view
        online = bool(
            view and view.quality.live and view.received_mono is not None
            and time.monotonic() - view.received_mono <= 3
        )
        if online and self._connection_fault_key is not None:
            self._connection_fault_key = None
            self.banner.hide()
        profile_name = "演示花盆" if self.demo else (self.profile["name"] if self.profile else "未命名花盆")
        self.home.set_snapshot(view, online)
        self.care_page.set_snapshot(view, online)
        self.help_page.set_details(view, self.statistics, self.root, profile_name, self.profile_id, self.demo)

        st = interpret(
            view.status if view else None,
            online=online,
            parameters=view.parameters if view else None,
            progress=view.progress if view else None,
        )
        # Sync compact V4-2 top header bar with live conclusion
        self._top_headline.setText(st.title)
        pill_map = {
            "normal": ("养护安稳", "leaf", "#0FA968", "normal", "#0E5C3E"),
            "cold": ("低温保护", "cold", "#1D72BD", "cold", "#164F84"),
            "hot": ("温和提醒", "hot", "#D96A2B", "hot", "#9E4315"),
            "fault": ("待检查", "fault", "#D9444B", "fault", "#A62830"),
            "offline": ("当前未知", "offline", "#5D766F", "offline", "#4D655E"),
        }
        p_txt, p_g, p_gc, p_tone, p_fg = pill_map.get(st.tone if online else "offline", pill_map["offline"])
        if online and st.key == "watering":
            p_txt, p_g, p_gc, p_tone, p_fg = ("正在补水", "watering", "#0D98A8", "aqua", "#0B5E69")
        self._top_pill_ico.setPixmap(icon_pixmap(p_g, color=p_gc, size=16))
        self._top_pill_lbl.setText(p_txt)
        self._top_pill_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {p_fg};")
        self._top_pill_frame.setProperty("tone", p_tone)
        repolish(self._top_pill_frame)

        # Sync bottom sidebar luminous live status pill
        if online and view and view.status:
            pill_lbl = (
                "实时安稳 · 信号良好" if st.tone == "normal" else
                "低温保护 · 已停水" if st.tone == "cold" else
                "温度偏高 · 请留意" if st.tone == "hot" else
                "设备待检查"
            )
            self.connect_button.set_status("demo" if (self.demo and st.tone == "normal") else st.tone, pill_lbl, live=True)
        elif self._connection_fault_key == "wrong_product":
            self.connect_button.set_status("fault", "误连拦截", live=False)
        elif self.receiver and self.receiver.isRunning():
            self.connect_button.set_status("offline", "等待数据", live=False)
        else:
            self.connect_button.set_status("offline", "开始演示" if self.demo else "连接设备", live=False)

        if view and (online or self._connection_fault_key is None):
            self.connection_text.setText(
                ("演示 · " if self.demo else "")
                + (view.quality.label if online or not view.quality.live else "数据已过期，当前状态未知")
            )
        self.pages.updateGeometry()
        self._sync_remote_panel()

    def _remote_enable(self, enabled):
        self.remote.set_enabled(enabled)
        self._sync_remote_panel(force=True)

    def _remote_key(self, key, context):
        self.remote.enqueue_key(key, context)
        self._sync_remote_panel(force=True)

    def _tick(self):
        self._sync_remote_panel()
        if self._closing:
            running = (self.receiver and self.receiver.isRunning()) or any(j.isRunning() for j in self.jobs)
            timed_out = self._close_started_mono is not None and (time.monotonic() - self._close_started_mono > 4.0)
            if not running or timed_out:
                if timed_out:
                    LOGGER.warning("Close safeguard elapsed with lingering background job; finalizing exit.")
                self.watchdog.stop()
                self.close()
            return
        if self.view and self.view.received_mono is not None and time.monotonic() - self.view.received_mono > 3:
            self.show_snapshot(self.view)
        current_idx = self.pages.currentIndex()
        browsing_old_page = (
            (current_idx == 1 and len(self._cursors["watering"]) > 1)
            or (current_idx == 2 and len(self._cursors["reminders"]) > 1)
        )
        if self._dirty and time.monotonic() - self._last_history >= 5 and not browsing_old_page:
            self._request_history()

    def _new_job(self, **kwargs):
        start, end = self._range()
        if end <= start:
            self.banner.setText("结束时间必须晚于开始时间。")
            self.banner.show()
            return None
        token = (self.scope, "export" if kwargs.get("destination") else self.query_epoch)
        job = HistoryJob(
            self.db_path, self.profile_id, self.demo, token, start=start, end=end,
            today_start=datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp(),
            **kwargs,
        )
        job.ready.connect(self._history_ready)
        job.failure.connect(self._history_failure)
        job.finished.connect(self._job_finished)
        self.jobs.add(job)
        job.start()
        return job

    def _request_history(self):
        if self._closing:
            return
        if self._history_job and self._history_job.isRunning():
            self._history_job.request_stop()
        self._dirty = False
        self._last_history = time.monotonic()
        self._history_job = self._new_job()

    @Slot(object, object)
    def _history_ready(self, scope, result):
        expected = (self.scope, "export" if "exported" in result or result.get("export_empty") else self.query_epoch)
        if scope != expected or self._closing:
            return
        if result.get("export_empty"):
            self.help_page.export_button.setEnabled(True)
            self.help_page.export_cancel.hide()
            self.help_page.export_status.setText("此档案尚无历史数据，未创建CSV文件。")
            return
        if "exported" in result:
            self.help_page.export_button.setEnabled(True)
            self.help_page.export_status.setText(f"已导出{result['exported']:,}条：{result['destination']}")
            return
        if result.get("empty"):
            return
        unclosed = set(result.get("unclosed_sessions") or ()) if not (self.receiver and self.receiver.isRunning()) else set()
        for kind, page_widget in (("watering", self.care_page), ("reminders", self.reminders_page)):
            if kind not in result:
                continue
            page = result[kind]
            if unclosed:
                sanitized = []
                for r in page.rows:
                    item = dict(r)
                    if kind == "reminders" and item.get("active") == 1 and item.get("session") in unclosed:
                        item["active"] = -1
                        if "异常中断" not in (item.get("explanation") or ""):
                            item["explanation"] = (item.get("explanation") or "") + "（上次监测未正常结束，当前状态待重新确认）"
                    elif kind == "watering" and not item.get("complete") and item.get("end_event") is None and item.get("session") in unclosed:
                        item["reason"] = "上次监测异常退出，缺少结束事件（记录不完整）"
                    sanitized.append(item)
                page = Page(sanitized, page.has_more, page.cursor, page.anchor)
            if not result.get("page_only"):
                self._anchors[kind] = page.anchor
                self._cursors[kind] = [None]
            self._last_pages[kind] = page
            (page_widget.set_watering if kind == "watering" else page_widget.set_reminders)(page)
            if kind == "reminders" and not result.get("page_only"):
                active_cnt = sum(1 for r in page.rows if r.get("active") == 1)
                self.sidebar.set_unread_reminders(active_cnt)
            pager = page_widget.pager
            pager.previous.setEnabled(len(self._cursors[kind]) > 1)
            pager.next.setEnabled(page.has_more)
            pager.info.setText(
                f"第{len(self._cursors[kind])}页 · {len(page.rows)}条" + (" · 还有更多" if page.has_more else " · 已到末页")
            )
        if "series" in result:
            chart_events = result.get("chart_events", result["events"].rows)
            params = self.view.parameters if self.view else None
            self.care_page.chart.show_series(result["series"], parameters=params, events=chart_events)
            self.care_page.set_history_preview(
                result["series"],
                parameters=params,
                events=chart_events,
                latest_today=result.get("latest_today", []),
            )
            self.home.set_history_preview(
                result["series"],
                parameters=params,
                events=chart_events,
                today_stats=result.get("today_stats"),
                latest_today=result.get("latest_today", []),
            )
            if "today_stats" in result:
                self.care_page.set_today_stats(result["today_stats"])
            else:
                self.care_page.count.setText(
                    f"本软件今日收到并可完整配对的浇水：{result['today_count']}次（接收日期统计）。"
                )
            first, last, count = result["coverage"]
            self.care_page.coverage.setText(
                f"此档案保存 {count:,} 条采样；最早 {local_time(first)}，最近 {local_time(last)}。"
            )
        self.pages.updateGeometry()

    @Slot(object, str)
    def _history_failure(self, scope, text):
        if scope in ((self.scope, self.query_epoch), (self.scope, "export")):
            self.banner.setText(text)
            self.banner.show()
            self.help_page.export_button.setEnabled(True)

    @Slot()
    def _job_finished(self):
        job = self.sender()
        self.jobs.discard(job)
        if job is self._history_job:
            self._history_job = None
        if job is self._export_job:
            self._export_job = None
            self.help_page.export_button.setEnabled(True)
            self.help_page.export_cancel.hide()
            if job.stop_event.is_set():
                self.help_page.export_status.setText("已取消导出；原有CSV文件保留。")
        job.deleteLater()

    def _turn_page(self, kind, forward):
        page = self._last_pages.get(kind)
        if not page:
            return
        start, end = self._range()
        if end <= start:
            self.banner.setText("结束时间必须晚于开始时间。")
            self.banner.show()
            return
        if forward:
            self._cursors[kind].append(page.cursor)
        elif len(self._cursors[kind]) > 1:
            self._cursors[kind].pop()
        self.query_epoch += 1
        if self._history_job and self._history_job.isRunning():
            self._history_job.request_stop()
        pager = self.care_page.pager if kind == "watering" else self.reminders_page.pager
        pager.next.setEnabled(False)
        pager.previous.setEnabled(False)
        self._history_job = self._new_job(kind=kind, before=self._cursors[kind][-1], anchor=self._anchors[kind])

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出本地历史", str(self.root / "CareBloom历史.csv"), "CSV (*.csv)")
        if path:
            self.help_page.export_button.setEnabled(False)
            self.help_page.export_cancel.show()
            self.help_page.export_status.setText("正在后台导出，请稍候。")
            self._export_job = self._new_job(destination=Path(path), table=self.help_page.export_type.currentData())
            if self._export_job is None:
                self.help_page.export_button.setEnabled(True)
                self.help_page.export_cancel.hide()

    def _cancel_export(self):
        if self._export_job:
            self._export_job.request_stop()
            self.help_page.export_status.setText("正在取消导出，原有CSV文件会保留。")

    def _open_data_management(self):
        profile_name = "演示花盆" if self.demo else (self.profile["name"] if self.profile else "未命名花盆")
        diag = {
            "source": "demo" if self.demo else "device",
            "profile_id": self.profile_id,
            "profile_name": profile_name,
            "statistics": dict(self.statistics),
            "quality": self.view.quality.key if self.view else "none",
            "connection_text": self.connection_text.text(),
        }
        dlg = DataManagementDialog(
            root=self.root,
            db_path=self.db_path,
            profile_id=self.profile_id,
            profile_name=profile_name,
            demo=self.demo,
            diagnostics_snapshot=diag,
            profiles_summary=[{"id": p["id"], "name": p["name"], "archived": p.get("archived", False)} for p in self.profiles.items],
            is_receiving_fn=lambda: bool(self.receiver and self.receiver.isRunning()),
            parent=self,
        )
        dlg.exec()
        self._dirty = True

    def closeEvent(self, event):
        running = (self.receiver and self.receiver.isRunning()) or any(j.isRunning() for j in self.jobs)
        timed_out = self._close_started_mono is not None and (time.monotonic() - self._close_started_mono > 4.0)
        if running and not timed_out:
            self._closing = True
            if self._close_started_mono is None:
                self._close_started_mono = time.monotonic()
            if self.receiver:
                self.receiver.request_stop()
            for job in list(self.jobs):
                job.request_stop()
            self.connection_text.setText("正在保存记录并退出…")
            event.ignore()
        else:
            self.watchdog.stop()
            event.accept()
