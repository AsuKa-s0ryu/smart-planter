"""Office V3.0 Sunlit Botanical Studio MainWindow.

Implements the A1-A4 visual blueprint (slim porcelain-mint rail, floating control capsule,
4-board Hero Spotlight Carousel, collapsible bottom trend/events drawer, embedded right
Bluetooth physical-key drawer, and sunlit A3/A4 sub-pages) while preserving 100% of all
V2.1 backend capabilities, data-honesty guarantees, and automated test contracts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
import math
from pathlib import Path
import time

from PySide6.QtCore import QDateTime, QEasingCurve, QPropertyAnimation, QSize, QTimer, Qt, Slot
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFrame, QGraphicsOpacityEffect,
    QGridLayout, QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

from app.logging_setup import LOGGER_NAME
from app.paths import DeviceProfiles, database_path, exports_dir, resolve_data_dir
from charts.widget import TrendCharts
from communication.worker import HistoryQuery, Receiver, available_ports
from services.continuity import STALE_SECONDS
from services.diagnostics import (
    ALARM, EEPROM, RTC, SOIL, alarm_detail, hardware_status, local_ui_detail, temp_detail,
)
from ui.assets import asset_icon, asset_pixmap
from ui.components import fill_table, label, severity, table
from ui.dialogs import DataManagementDialog, ProfileManagerDialog
from ui.gauges import FreshnessPill, MiniSparklineWidget
from ui.remote_panel import RemoteKeyDialog
from ui.spotlight_stage import GlassCard, SpotlightStage
from ui.theme import STYLESHEET, icon

logger = logging.getLogger(LOGGER_NAME)


def clock_text(at: float | None, date: bool = False) -> str:
    if at is None:
        return '未知'
    return datetime.fromtimestamp(at).strftime('%m-%d %H:%M:%S' if date else '%H:%M:%S')


def remaining(seconds: float) -> str:
    return f'{int(seconds) // 60:02d}:{int(seconds) % 60:02d}'


@dataclass
class _MetricProxy:
    """Binds MainWindow.metrics[0..3] directly to the live SpotlightStage preview tile labels."""
    value: QLabel
    detail: QLabel


class MainWindow(QMainWindow):
    def __init__(self, demo: bool = False, auto_start_demo: bool = True):
        super().__init__()
        self.demo = demo
        self.closing = False
        self._close_started_mono: float | None = None
        self.failure_reason: str | None = None
        self.last_link_error: str | None = None
        self.user_stopped = False
        self.receiver: Receiver | None = None
        self._worker_gen = 0
        self.remote_dialog: RemoteKeyDialog | None = None
        self._remote_state: dict = {}
        self._remote_view_state: dict = {}
        self._remote_intent = False
        self._remote_notice = ''
        self._remote_busy_latch = False
        self._remote_result_before_command = None
        self.query: HistoryQuery | None = None
        self._query_gen = 0
        self.pending_query: str | None = None
        self.export_query: HistoryQuery | None = None
        self._export_gen = 0
        self.latest: dict | None = None
        self.last_valid_mono: float | None = None
        self.transport = 'stopped'
        self.overview_minutes = 30
        self.reset_charts = True
        self._water_cursors: list[int | None] = [None]
        self._water_has_more = False
        self._water_total = 0
        self.reduce_motion = False
        self._last_frame_count = 0
        self._prev_pump_on = False
        self._prev_alarm_ringing = False
        self._drawer_expanded = False
        self._page_anim: QPropertyAnimation | None = None
        self._recent_temp_delta: str = '今日波动 —'
        self._recent_event_count: int = 0

        self.data_root, self.data_dir_notice = resolve_data_dir()
        self.profiles = DeviceProfiles(self.data_root)

        self.setWindowTitle('Office · 智能花盆监测台')
        brand_ic = asset_icon('brand_leaf', 32)
        self.setWindowIcon(brand_ic if not brand_ic.isNull() else icon('leaf', '#1c9c6b', 32))
        self.resize(1440, 880)
        self.setMinimumSize(1120, 690)
        self.setStyleSheet(STYLESHEET)

        central = QWidget()
        central.setObjectName('workspace')
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.build_sidebar(root)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(16, 12, 16, 10)
        right_layout.setSpacing(10)
        root.addWidget(right, 1)

        self.build_connection(right_layout)

        # Compact status banner (sleek single-row pill strip; warns clearly on demo/stale/error)
        self.banner = label('尚未连接设备。选择端口后连接，或使用独立演示模式。', 'banner')
        self.banner.setWordWrap(True)
        right_layout.addWidget(self.banner)

        # Workspace body: [Left Pages Stack] + [Optional Right Slide-out Bluetooth Drawer]
        body_row = QHBoxLayout()
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(14)

        pages_col = QVBoxLayout()
        pages_col.setContentsMargins(0, 0, 0, 0)
        pages_col.setSpacing(8)

        # Compact page heading (shown on sub-pages 1..4; hidden on Overview so Hero Stage breathes!)
        self.page_header_widget = QWidget()
        heading = QHBoxLayout(self.page_header_widget)
        heading.setContentsMargins(2, 0, 2, 0)
        heading.setSpacing(10)
        self.page_icon_lbl = QLabel()
        self.page_icon_lbl.setFixedSize(26, 26)
        heading.addWidget(self.page_icon_lbl)
        self.title = label('监测总览', 'title')
        heading.addWidget(self.title)
        self.page_subtitle = label('', 'muted')
        heading.addWidget(self.page_subtitle)
        heading.addStretch()
        self.source_note = label('真实设备 · Office', 'muted')
        heading.addWidget(self.source_note)
        self.page_header_widget.setVisible(False)
        pages_col.addWidget(self.page_header_widget)

        self.pages = QStackedWidget()
        pages_col.addWidget(self.pages, 1)
        body_row.addLayout(pages_col, 1)

        # Embedded Right Slide-Out Drawer Container for Bluetooth Physical Keys (Image A2)
        self.remote_drawer_frame = QFrame()
        self.remote_drawer_frame.setObjectName('drawerPanel')
        self.remote_drawer_frame.setFixedWidth(346)
        self.remote_drawer_layout = QVBoxLayout(self.remote_drawer_frame)
        self.remote_drawer_layout.setContentsMargins(0, 0, 0, 0)
        self.remote_drawer_layout.setSpacing(0)
        self.remote_drawer_frame.setVisible(False)
        body_row.addWidget(self.remote_drawer_frame)

        right_layout.addLayout(body_row, 1)

        # Clean permanent status footer preserving connection_footer contract
        self.connection_footer = label('本地 SQLite · 默认只读遥测 · V2.1 / Office 协议 0x11', 'railFooter')
        self.statusBar().addPermanentWidget(self.connection_footer)

        self.build_overview()
        self.build_trends()
        self.build_watering()
        self.build_parameters()
        self.build_diagnostics()
        self.scan_ports()

        self.source.blockSignals(True)
        self.source.setCurrentIndex(1 if demo else 0)
        self.source.blockSignals(False)
        self.source_changed()

        # O-01: Independent GUI monotonic watchdog timer (250ms).
        self.watchdog_timer = QTimer(self)
        self.watchdog_timer.timeout.connect(self._gui_watchdog_tick)
        self.watchdog_timer.start(250)

        self.history_timer = QTimer(self)
        self.history_timer.timeout.connect(self.periodic_history)
        self.history_timer.start(3000)
        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self.scan_ports)
        self.scan_timer.start(5000)
        if demo and auto_start_demo:
            QTimer.singleShot(150, self.toggle_connection)

    def current_db_path(self) -> Path:
        if self.demo:
            return database_path(True, root=self.data_root)
        if self.profiles.file.exists():
            return self.profiles.db_path(demo=False)
        return database_path(False, root=self.data_root)

    def current_profile(self) -> dict:
        return self.profiles.get()

    # ------------------------------------------------------------------
    # Left Slim Porcelain-Mint Rail (78px, Image A1-A4)
    # ------------------------------------------------------------------
    def build_sidebar(self, root):
        sidebar = QFrame()
        sidebar.setObjectName('sidebar')
        sidebar.setFixedWidth(78)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(8, 14, 8, 12)
        layout.setSpacing(6)

        logo = QLabel()
        logo.setObjectName('brandLogo')
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(52, 52)
        logo.setStyleSheet(
            'background: qradialgradient(cx:0.5, cy:0.5, radius:0.55, '
            'stop:0 rgba(255,255,255,220), stop:0.75 rgba(232,247,238,140), stop:1 rgba(235,244,238,0)); '
            'border-radius: 26px;'
        )
        leaf_pm = asset_pixmap('brand_leaf', 46, dpr=2)
        if not leaf_pm.isNull():
            logo.setPixmap(leaf_pm)
        else:
            logo.setPixmap(icon('leaf', '#1ca870', 30).pixmap(30, 30))
        logo.setToolTip('Office · 植语监测')
        layout.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(4)

        self.nav: list[QToolButton] = []
        nav_items = [
            ('总览', 'overview', '监测总览'),
            ('趋势', 'trend', '数据趋势'),
            ('浇水', 'water', '浇水记录'),
            ('参数', 'params', '设备参数'),
            ('诊断', 'diagnostics', '设备诊断'),
        ]
        self._nav_glyphs = [g for _, g, _ in nav_items]
        self._nav_titles = [full for _, _, full in nav_items]
        for index, (short_name, glyph, full_name) in enumerate(nav_items):
            btn = QToolButton()
            btn.setObjectName('nav')
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setText(short_name)
            btn.setToolTip(full_name)
            btn.setIconSize(QSize(21, 21))
            btn.setIcon(icon(glyph, '#ffffff' if index == 0 else '#466357', 21))
            btn.setCheckable(True)
            btn.setChecked(index == 0)
            btn.setFixedSize(60, 56)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, page=index: self.navigate(page))
            layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            self.nav.append(btn)

        layout.addStretch()

        # Subtle divider before bottom utility icons (matches A1-A4 slim rail)
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet('background:#d6e7dd; border:0; margin:2px 6px;')
        layout.addWidget(sep)

        def _util_btn(text: str, glyph: str, tip: str, checkable: bool = False) -> QToolButton:
            b = QToolButton()
            b.setObjectName('railUtil')
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setText(text)
            b.setToolTip(tip)
            b.setIconSize(QSize(19, 19))
            b.setIcon(icon(glyph, '#3c6253', 19))
            b.setCheckable(checkable)
            b.setFixedSize(62, 48)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            return b

        self.rail_remote_btn = _util_btn('蓝牙按键', 'bluetooth', '打开 / 收起 Office 蓝牙实体按键面板')
        self.rail_remote_btn.clicked.connect(self.toggle_remote_drawer)
        layout.addWidget(self.rail_remote_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.profile_btn = _util_btn('设备档案', 'profile', '管理实体花盆设备档案与端口归属')
        self.profile_btn.clicked.connect(self.open_profile_manager)
        layout.addWidget(self.profile_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.storage_btn = _util_btn('归档', 'archive', '长期数据留存、备份与离线诊断包 (.zip)')
        self.storage_btn.clicked.connect(self.open_data_management)
        layout.addWidget(self.storage_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.reduce_motion_btn = _util_btn('动效', 'sparkle', '切换减弱动效 / 静态模式（开启后停用全部装饰动效）', checkable=True)
        self.reduce_motion_btn.toggled.connect(self.set_reduce_motion)
        layout.addWidget(self.reduce_motion_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        root.addWidget(sidebar)

    # ------------------------------------------------------------------
    # Top Floating Control Capsule (Image A1-A4)
    # ------------------------------------------------------------------
    def build_connection(self, parent):
        bar = QFrame()
        bar.setObjectName('connection')
        bar.setFixedHeight(54)
        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 8, 14, 8)
        row.setSpacing(8)

        brand_title = label('Office · 植语监测', 'brand')
        row.addWidget(brand_title)

        vdiv = QFrame()
        vdiv.setFixedSize(1, 18)
        vdiv.setStyleSheet('background:#dcebe2; border:0;')
        row.addWidget(vdiv)

        self.profile_badge = label('默认办公设备', 'profileChip')
        row.addWidget(self.profile_badge)

        row.addStretch()

        # Segmented source + port + baud capsule
        seg = QFrame()
        seg.setObjectName('segmentedCapsule')
        seg_row = QHBoxLayout(seg)
        seg_row.setContentsMargins(6, 3, 6, 3)
        seg_row.setSpacing(6)

        self.source = QComboBox()
        self.source.addItems(['真实设备', '内置演示', '串口演示'])
        self.source.setAccessibleName('数据来源')
        self.source.setFixedWidth(94)
        self.source.currentIndexChanged.connect(self.source_changed)
        seg_row.addWidget(self.source)

        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setMinimumWidth(120)
        self.port.setMaximumWidth(175)
        self.port.setAccessibleName('串口端口，可手动输入COM名称')
        seg_row.addWidget(self.port)

        self.baud = QComboBox()
        self.baud.addItems(['2400', '9600', '4800', '19200', '38400', '115200'])
        self.baud.setFixedWidth(74)
        self.baud.setAccessibleName('串口波特率')
        self.baud.setToolTip('12MHz 遥测固件使用 2400；11.0592MHz 使用 9600；HC-05 须同步配置')
        seg_row.addWidget(self.baud)

        self.scan_button = QPushButton('扫描')
        self.scan_button.setObjectName('subtleBtn')
        self.scan_button.setIcon(icon('scan', '#225944', 13))
        self.scan_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scan_button.clicked.connect(lambda: self.scan_ports(force=True))
        seg_row.addWidget(self.scan_button)

        self.reconnect = QCheckBox('自动重连')
        self.reconnect.setChecked(True)
        seg_row.addWidget(self.reconnect)
        row.addWidget(seg)

        # Primary Emerald CTA Pill (cta.gallery style)
        self.connect_button = QPushButton('连接设备')
        self.connect_button.setObjectName('primary')
        self.connect_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.connect_button.clicked.connect(self.toggle_connection)
        row.addWidget(self.connect_button)

        # Quick Bluetooth Keys Trigger Pill
        self.remote_button = QPushButton('蓝牙按键')
        self.remote_button.setIcon(icon('bluetooth', '#1c9c6b', 15))
        self.remote_button.setAccessibleName('打开 Office 蓝牙实体按键面板')
        self.remote_button.setToolTip('默认只读；核对实体设备与档案后可手动启用。')
        self.remote_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remote_button.clicked.connect(self.open_remote_keys)
        row.addWidget(self.remote_button)

        self.freshness_pill = FreshnessPill()
        row.addWidget(self.freshness_pill)

        # Kept in sync for diagnostics & test_threads_ui.py assertions
        self.connection_label = label('未连接', 'muted')
        self.connection_label.setVisible(False)
        row.addWidget(self.connection_label)

        parent.addWidget(bar)

    # ------------------------------------------------------------------
    # Remote Physical Keys (Preserves 100% V2.1 Safety & Embedded Drawer A2)
    # ------------------------------------------------------------------
    def _remote_profile_confirmed(self) -> bool:
        worker = self.receiver
        if worker is None or not self.profiles.file.exists():
            return False
        profile = self.current_profile()
        endpoint = str(profile.get('endpoint') or '').strip()
        return bool(
            profile.get('confirmed') and not profile.get('archived') and endpoint
            and profile.get('id') == getattr(worker, 'profile_id', None)
            and endpoint.casefold() == str(getattr(worker, 'port', '')).strip().casefold()
            and profile.get('baud') == getattr(worker, 'baud', None)
        )

    def _remote_source_valid(self) -> bool:
        state = self.latest or {}
        mono = self.last_valid_mono
        return bool(
            self.receiver is not None and not self.closing and not self.user_stopped
            and self.transport == 'connected' and not self.failure_reason
            and not self.demo and self.source.currentIndex() == 0
            and not getattr(self.receiver, 'demo', True) and not state.get('demo', True)
            and state.get('sample') is not None and not state.get('stale', True)
            and state.get('quality_live', False) and not state.get('wrong_product')
            and mono is not None and 0 <= time.monotonic() - mono <= STALE_SECONDS
        )

    def _disarm_remote(self, reason: str) -> None:
        self._remote_intent = False
        self._remote_busy_latch = False
        self._remote_notice = reason
        self._remote_state.update(enabled=False, bound=False, ready=False, busy=False, context=None)
        if self.receiver is not None:
            self.receiver.enqueue_remote_enabled(False)
        if hasattr(self, 'remote_button'):
            self._refresh_remote_ui()

    def _accept_remote_state(self, payload: dict) -> None:
        if self._remote_busy_latch and (
            payload.get('busy') or payload.get('last_result') != self._remote_result_before_command
        ):
            self._remote_busy_latch = False
        self._remote_state = dict(payload)

    @Slot(object)
    def on_remote_update(self, payload, worker=None, generation=None) -> None:
        if self.receiver is None or self.closing or not isinstance(payload, dict):
            return
        sender = self.sender()
        if worker is None and sender is not None:
            worker = sender
            generation = getattr(sender, 'worker_id', None)
        if worker is not None and worker is not self.receiver:
            return
        if generation is not None and generation != self._worker_gen:
            return
        self._accept_remote_state(payload)
        self._refresh_remote_ui()

    def _refresh_remote_ui(self) -> dict:
        valid = self._remote_source_valid()
        profile_confirmed = self._remote_profile_confirmed()
        if self._remote_intent and not (valid and profile_confirmed):
            self._disarm_remote('实时连接或设备档案已失效，蓝牙按键已禁用，请重新核对后启用。')
            return self._remote_view_state
        state = dict(self._remote_state)
        enabled = bool(self._remote_intent and state.get('enabled'))
        state.update(
            enabled=enabled, bound=bool(state.get('bound') and profile_confirmed),
            live=valid, fresh=valid, source='demo' if self.demo else 'device',
            product='wrong_product' if (self.latest or {}).get('wrong_product') else 'office',
            profile_confirmed=profile_confirmed,
            ready=bool(enabled and valid and profile_confirmed and state.get('ready')
                       and state.get('context_fresh', False) and not self._remote_busy_latch),
            busy=bool(enabled and (state.get('busy') or self._remote_busy_latch)),
        )
        if not enabled:
            state['context'] = None
        if not profile_confirmed and valid:
            state['message'] = '请先停止监测，在「设备档案管理」中核对归属、端口和波特率并勾选确认，再重新连接。'
        elif self._remote_notice:
            state['message'] = self._remote_notice
        self._remote_view_state = state
        if self.remote_dialog is not None:
            self.remote_dialog.set_state(state)
        self.remote_button.setToolTip(
            '蓝牙按键已手动启用；关闭按键面板即恢复只读。' if enabled else '默认只读；打开面板核对设备后手动启用。'
        )
        self.connection_footer.setText(
            ('本地 SQLite · 蓝牙按键已启用' if enabled else '本地 SQLite · 默认只读遥测')
            + ' · V2.1 / Office 协议 0x11'
        )
        return state

    def _ensure_remote_dialog(self) -> RemoteKeyDialog:
        if self.remote_dialog is None:
            self.remote_dialog = RemoteKeyDialog(self)
            self.remote_dialog.enabled_changed.connect(self._remote_enable_changed)
            self.remote_dialog.key_pressed.connect(self._remote_key_pressed)
            self.remote_dialog.sync_clock_requested.connect(self._remote_sync_clock)
            self.remote_dialog.finished.connect(self._remote_dialog_closed)
        return self.remote_dialog

    @Slot()
    def toggle_remote_drawer(self):
        if self.remote_dialog is not None and self.remote_dialog.isVisible():
            self.remote_dialog.close()
        else:
            self.open_remote_keys()

    @Slot()
    def open_remote_keys(self):
        dlg = self._ensure_remote_dialog()
        self._refresh_remote_ui()
        # Desktop visible mode -> dock smoothly as right slide-out drawer matching Image A2!
        # Headless unit-test mode (MainWindow not shown) -> standalone modeless QDialog.
        if self.isVisible():
            if not dlg._embedded:
                dlg.setWindowFlags(Qt.WindowType.Widget)
                dlg.set_embedded_mode(True)
                self.remote_drawer_layout.addWidget(dlg)
            self.remote_drawer_frame.setVisible(True)
            dlg.show()
        else:
            if dlg._embedded:
                self.remote_drawer_layout.removeWidget(dlg)
                self.remote_drawer_frame.setVisible(False)
                dlg.setParent(self, Qt.WindowType.Dialog)
                dlg.set_embedded_mode(False)
            dlg.show()
            dlg.raise_()
            dlg.activateWindow()

    def _remote_dialog_closed(self, _result):
        if self.remote_drawer_frame.isVisible():
            self.remote_drawer_frame.setVisible(False)
        self._disarm_remote('按键面板已关闭，连接恢复默认只读；监测继续运行。')

    def _remote_enable_changed(self, enabled: bool):
        if not enabled:
            self._disarm_remote('远程按键未启用（只读监测）。')
            return
        if not self._remote_source_valid() or not self._remote_profile_confirmed():
            self._disarm_remote('请先停止监测，在「设备档案管理」中核对并确认当前实体设备归属，再重新连接。')
            self.set_banner(self._remote_notice, True)
            return
        accepted = self.receiver.enqueue_remote_enabled(True, binding_confirmed=True)
        self._remote_intent = bool(accepted)
        self._remote_notice = '' if accepted else '设备未接受启用请求，请等待真实 Office 实时数据。'
        if accepted:
            self._remote_state.update(enabled=True, bound=True, ready=False, busy=True,
                                      supported=False, context=None)
        self._refresh_remote_ui()

    def _remote_can_command(self) -> bool:
        state = self._refresh_remote_ui()
        return bool(state.get('enabled') and state.get('supported') and state.get('ready')
                    and state.get('bound') and not state.get('busy'))

    def _remote_command_enqueued(self, accepted: bool) -> None:
        self._remote_busy_latch = bool(accepted)
        self._remote_result_before_command = self._remote_state.get('last_result')
        self._remote_notice = '' if accepted else '设备未接受本次操作；请等待新回执后再操作，不会自动重发。'
        self._refresh_remote_ui()

    def _remote_key_pressed(self, key: int):
        if not self._remote_can_command():
            return
        context = self._remote_state.get('context') or {}
        raw = context.get('raw')
        if not isinstance(raw, int) or isinstance(raw, bool):
            return
        self._remote_command_enqueued(self.receiver.enqueue_key(key, raw))

    def _remote_sync_clock(self):
        if not self._remote_can_command() or (self._remote_state.get('context') or {}).get('state') != 0:
            return
        target_epoch = time.time()
        now = datetime.fromtimestamp(target_epoch)
        self._remote_command_enqueued(
            self.receiver.enqueue_clock_sync(now.hour, now.minute, target_epoch=target_epoch)
        )

    # ------------------------------------------------------------------
    # Page 0: Overview (Spotlight Carousel + Collapsible Bottom Trend Drawer)
    # ------------------------------------------------------------------
    def build_overview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 4-Board Living Spotlight Stage (A1 & A2)
        self.spotlight = SpotlightStage(self)
        layout.addWidget(self.spotlight, 1)

        # Direct attribute aliases so ALL existing tests & motion checks work seamlessly!
        self.adc_gauge = self.spotlight.hero_adc_gauge
        self.alarm_ring = self.spotlight.alarm_ring
        self.pump_bar = self.spotlight.hero_pump_bar
        self.device_schematic = self.spotlight.device_schematic
        self.metrics = [
            _MetricProxy(self.spotlight.tiles[0].value_lbl, self.spotlight.tiles[0].sub_lbl),
            _MetricProxy(self.spotlight.tiles[1].value_lbl, self.spotlight.tiles[1].sub_lbl),
            _MetricProxy(self.spotlight.tiles[2].value_lbl, self.spotlight.tiles[2].sub_lbl),
            _MetricProxy(self.spotlight.tiles[3].value_lbl, self.spotlight.tiles[3].sub_lbl),
        ]
        self.state_values = {
            '本次浇水剩余': self.spotlight.pump_chip_left,
            '冷却倒计时': self.spotlight.pump_chip_cool,
            '本轮 AUTO 次数': self.spotlight.pump_chip_count,
            'RTC 时钟': self.spotlight.clock_chip_rtc,
            '24C02 配置': self.spotlight.clock_chip_nv,
            '闹钟阶段': self.spotlight.hero_alarm_phase,
            '本地与静音': self.spotlight.clock_chip_mute,
            '数据质量': self.spotlight.temp_chip_sample,
            '最近有效数据': self.spotlight.temp_chip_delta,
        }
        self.state_values['链路状态'] = self.state_values['数据质量']

        # BOTTOM COLLAPSIBLE PEEK BAR (Collapsed by default, matches Image A1!)
        self.peek_bar = QFrame()
        self.peek_bar.setObjectName('peekBar')
        self.peek_bar.setFixedHeight(52)
        pk = QHBoxLayout(self.peek_bar)
        pk.setContentsMargins(16, 8, 14, 8)
        pk.setSpacing(14)

        self.mini_sparkline = MiniSparklineWidget()
        pk.addWidget(self.mini_sparkline)

        psep = QFrame()
        psep.setFixedSize(1, 20)
        psep.setStyleSheet('background:#dceae1; border:0;')
        pk.addWidget(psep)

        self.peek_summary = QLabel('近30分钟趋势 · 等待有效采样记录')
        self.peek_summary.setStyleSheet('font-size:13px; font-weight:600; color:#234638; background:transparent;')
        pk.addWidget(self.peek_summary, 1)

        self.expand_drawer_btn = QPushButton('展开看板')
        self.expand_drawer_btn.setObjectName('subtleBtn')
        self.expand_drawer_btn.setIcon(icon('chevron_up', '#1b5d44', 14))
        self.expand_drawer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.expand_drawer_btn.clicked.connect(lambda: self.set_overview_drawer(True))
        pk.addWidget(self.expand_drawer_btn)
        layout.addWidget(self.peek_bar)

        # BOTTOM EXPANDED TREND + RECENT EVENTS DRAWER (Matches Image A2!)
        self.drawer_panel = GlassCard(self, clickable=False, radius=20)
        dl = QVBoxLayout(self.drawer_panel)
        dl.setContentsMargins(16, 12, 16, 12)
        dl.setSpacing(8)

        dhdr = QHBoxLayout()
        dhdr.setSpacing(10)
        tr_ic = QLabel()
        tr_ic.setPixmap(icon('trend', '#1c9c6b', 18).pixmap(18, 18))
        dhdr.addWidget(tr_ic)
        self.overview_chart_title = label('近30分钟趋势 · 温度与土壤 ADC 实时曲线', 'section')
        dhdr.addWidget(self.overview_chart_title)
        dhdr.addStretch()

        self.range_combo = QComboBox()
        self.range_combo.addItems(['最近30分钟', '最近1小时', '最近6小时'])
        self.range_combo.currentIndexChanged.connect(self.overview_range_changed)
        dhdr.addWidget(self.range_combo)

        self.collapse_drawer_btn = QPushButton('收起')
        self.collapse_drawer_btn.setObjectName('subtleBtn')
        self.collapse_drawer_btn.setIcon(icon('chevron_down', '#1b5d44', 14))
        self.collapse_drawer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_drawer_btn.clicked.connect(lambda: self.set_overview_drawer(False))
        dhdr.addWidget(self.collapse_drawer_btn)
        dl.addLayout(dhdr)

        # Inner tabs inside expanded drawer: Real-time Curves | Latest Events | Recent Watering
        self.recent_tabs = QTabWidget()
        self.overview_chart = TrendCharts()
        self.events_table = table(['电脑时间', '事件', '说明'])
        self.recent_water_table = table(['类型', '开始观测', '结束观测', '记录状态'])
        self.recent_tabs.addTab(self.overview_chart, '双轴实时曲线')
        self.recent_tabs.addTab(self.events_table, '最新事件')
        self.recent_tabs.addTab(self.recent_water_table, '最近浇水')
        self.drawer_panel.setMinimumHeight(290)
        self.drawer_panel.setMaximumHeight(350)
        dl.addWidget(self.recent_tabs, 1)

        self.drawer_panel.setVisible(False)
        layout.addWidget(self.drawer_panel)
        self.pages.addWidget(page)

    def set_overview_drawer(self, expanded: bool) -> None:
        self._drawer_expanded = bool(expanded)
        self.peek_bar.setVisible(not self._drawer_expanded)
        self.drawer_panel.setVisible(self._drawer_expanded)

    @Slot(bool)
    def set_reduce_motion(self, enabled: bool):
        self.reduce_motion = bool(enabled)
        if hasattr(self, 'reduce_motion_btn'):
            self.reduce_motion_btn.setToolTip(
                '减弱动效已开启（静态模式）' if self.reduce_motion else '切换减弱动效 / 静态模式'
            )
        if hasattr(self, 'spotlight'):
            self.spotlight.set_reduce_motion(self.reduce_motion)
        if hasattr(self, 'freshness_pill'):
            self.freshness_pill.set_reduce_motion(self.reduce_motion)
        if self.reduce_motion and self._page_anim is not None:
            self._page_anim.stop()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.title.setText(self._nav_titles[index])
        self.page_header_widget.setVisible(index != 0)
        sub_notes = [
            '',
            '双轴历史曲线 · 电脑接收时间 · 缺失段诚实断开',
            '电脑观测浇水区间 · 分页浏览',
            '只读遥测快照 · 参数可通过设备 LCD 或蓝牙按键修改',
            '硬件模块健康 · 参数快照 · 通信完整性统计',
        ]
        self.page_subtitle.setText(sub_notes[index])
        self.page_icon_lbl.setPixmap(icon(self._nav_glyphs[index], '#1c9c6b', 22).pixmap(22, 22))
        for i, button in enumerate(self.nav):
            button.setChecked(i == index)
            button.setIcon(icon(self._nav_glyphs[i], '#ffffff' if i == index else '#466357', 21))
        self.nav[index].setFocus(Qt.FocusReason.OtherFocusReason)
        self.spotlight.set_stage_visible(index == 0)

        if not self.reduce_motion and self.isVisible():
            current = self.pages.currentWidget()
            if current is not None:
                effect = current.graphicsEffect()
                if not isinstance(effect, QGraphicsOpacityEffect):
                    effect = QGraphicsOpacityEffect(current)
                    current.setGraphicsEffect(effect)
                if self._page_anim is not None:
                    self._page_anim.stop()
                effect.setOpacity(0.84)
                anim = QPropertyAnimation(effect, b'opacity', self)
                anim.setDuration(150)
                anim.setStartValue(0.84)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.finished.connect(lambda w=current: w.setGraphicsEffect(None))
                self._page_anim = anim
                anim.start()
        if index in (1, 2):
            now = QDateTime.currentDateTime()
            if self.to_time.dateTime() < now.addSecs(-5):
                span = max(60, self.from_time.dateTime().secsTo(self.to_time.dateTime()))
                self.to_time.setDateTime(now)
                self.from_time.setDateTime(now.addSecs(-span))
            self._water_cursors = [None]
            self.query_trends()

    @Slot()
    def scan_ports(self, force: bool = False):
        if self.receiver is not None:
            return
        if not force and (self.port.hasFocus() or (self.port.lineEdit() and self.port.lineEdit().hasFocus()) or self.port.view().isVisible()):
            return
        current = self.port.currentText()
        try:
            ports = available_ports()
        except (OSError, RuntimeError):
            return
        self.port.blockSignals(True)
        self.port.clear()
        for device, description in ports:
            self.port.addItem(f'{device} · {description}', device)
        if current:
            self.port.setCurrentText(current)
        if self.port.lineEdit() is not None:
            self.port.lineEdit().setCursorPosition(0)
        self.port.blockSignals(False)

    def _cancel_active_query(self):
        self.pending_query = None
        if self.query is not None:
            self.query.cancel()

    def _refresh_profile_badge(self):
        if self.demo:
            self.profile_badge.setText('演示环境 · 独立历史库')
        else:
            p = self.current_profile()
            ep = p.get('endpoint') or '未绑端口'
            self.profile_badge.setText(f"{p['name']} · {ep}")

    @Slot()
    def source_changed(self):
        if not hasattr(self, 'pages') or self.receiver is not None:
            return
        self._disarm_remote('数据来源或设备档案已改变，请重新核对后启用。')
        self.demo = self.source.currentIndex() != 0
        builtin = self.source.currentIndex() == 1
        self.port.setEnabled(not builtin)
        self.baud.setEnabled(not builtin)
        self.scan_button.setEnabled(not builtin)
        self.reconnect.setEnabled(not builtin)
        self.connect_button.setText('开始演示' if builtin else '连接演示串口' if self.demo else '连接设备')
        self.source_note.setText('演示数据 · 独立历史库' if self.demo else '真实设备 · Office')
        self._refresh_profile_badge()
        self._cancel_active_query()
        self._query_gen += 1
        self._water_cursors = [None]
        self.latest = None
        self.last_valid_mono = None
        self.reset_charts = True
        self.failure_reason = self.last_link_error = None
        self._recent_temp_delta = '今日波动 —'
        self._recent_event_count = 0
        self.mini_sparkline.set_values([])
        self.render_snapshot()
        default_msg = (
            '演示模式：数据由模拟器生成，与真实设备历史分开保存。'
            if self.demo else
            '尚未连接设备。12MHz 遥测使用 2400bps，11.0592MHz 使用 9600bps，HC-05 须同步配置。'
        )
        if self.data_dir_notice and not self.demo:
            default_msg = self.data_dir_notice
        elif self.profiles.recovery_notice and not self.demo:
            default_msg = self.profiles.recovery_notice
        self.set_banner(default_msg, self.demo or bool(self.profiles.recovery_notice))
        self.statusBar().showMessage('本地数据库：' + str(self.current_db_path()))
        if hasattr(self, 'history_chart'):
            now = time.time()
            self.overview_chart.update_data([], [], now - self.overview_minutes * 60, now, True)
            self.history_chart.update_data(
                [], [],
                self.from_time.dateTime().toSecsSinceEpoch(),
                self.to_time.dateTime().toSecsSinceEpoch(),
                True,
            )
            for widget in (self.events_table, self.recent_water_table, self.water_table):
                fill_table(widget, [])
            self.query_note.setText('正在加载所选来源的历史；没有沿用上一来源数据。')
            self.water_range.setText('正在加载所选来源的浇水记录。')
            if self.pages.currentIndex() in (1, 2):
                self.start_query('trend')
            else:
                self.refresh_history()

    def set_banner(self, text, warning=False):
        self.banner.setText(text)
        self.banner.setProperty('warning', warning)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)

    @Slot()
    def toggle_connection(self):
        if self.receiver is not None:
            self.user_stopped = True
            self._disarm_remote('监测正在停止，蓝牙按键已禁用。')
            self.receiver.stop()
            self.connect_button.setEnabled(False)
            self.connect_button.setText('正在断开…')
            return
        builtin = self.source.currentIndex() == 1
        port = '' if builtin else self.port.currentText().split(' · ', 1)[0].strip()
        if not builtin and not port:
            self.set_banner('未选择COM端口。请扫描或手动输入端口名。', True)
            return
        self.latest = None
        self.last_valid_mono = None
        self.failure_reason = self.last_link_error = None
        self.user_stopped = False
        self._disarm_remote('新连接默认只读，请核对设备后手动启用。')
        self._worker_gen += 1
        worker_id = self._worker_gen
        profile = self.current_profile()
        if not builtin:
            if not profile.get('confirmed'):
                self.set_banner(
                    f"提示：端口 {port} 尚未在「设备档案」中勾选确认归属，历史将写入档案「{profile['name']}」。",
                    True,
                )
            elif profile.get('endpoint') and profile['endpoint'] != port:
                self.set_banner(
                    f"注意：所选端口 {port} 与档案「{profile['name']}」已确认端口（{profile['endpoint']}）不同，请核对是否为同一实体花盆。",
                    True,
                )
        db_file = self.current_db_path()
        self.receiver = Receiver(
            db_file, self.demo, port, int(self.baud.currentText()),
            self.reconnect.isChecked(), self,
        )
        self.receiver.worker_id = worker_id
        self.receiver.profile_id = '' if self.demo else profile['id']
        self.receiver.profile_name = '演示数据' if self.demo else profile['name']
        self.receiver.snapshot.connect(self.on_snapshot)
        self.receiver.state.connect(self.on_state)
        self.receiver.failure.connect(self.on_failure)
        self.receiver.remote_update.connect(self.on_remote_update)
        self.receiver.finished.connect(self.receiver_finished)
        for control in (self.source, self.port, self.baud, self.scan_button, self.reconnect, self.profile_btn):
            control.setEnabled(False)
        self.connect_button.setText('停止监测')
        self.receiver.start()

    @Slot(str, str)
    def on_state(self, state, message):
        sender = self.sender()
        if sender is not None and self.receiver is not None and sender is not self.receiver:
            return
        self.transport = state
        if state == 'disconnected':
            self.last_link_error = message
        elif state == 'connected':
            self.last_link_error = None
            if not self.failure_reason:
                self.set_banner(message, False)
        elif state == 'stopped' and not self.user_stopped and self.last_link_error and not self.failure_reason:
            self.failure_reason = self.last_link_error
        label_text = {
            'connecting': '正在连接', 'connected': '串口已打开',
            'disconnected': '等待重连', 'demo': '演示运行中', 'stopped': '已停止',
        }.get(state, state)
        self.connection_label.setText(label_text)
        if hasattr(self, 'diagnostic_values'):
            self.diagnostic_values['连接状态'].setText(label_text)
        if state in ('disconnected', 'stopped'):
            self._disarm_remote('链路已断开或停止，蓝牙按键已禁用。')
            self.last_valid_mono = None
            if self.latest:
                self.latest['stale'] = True
                self.latest['quality_live'] = False
                self.latest['quality_code'] = 'offline'
                self.latest['quality_label'] = '链路已断开' if state == 'disconnected' else '监测已停止'
            self.render_snapshot()
        self.statusBar().showMessage(message + '    |    ' + str(self.current_db_path()))
        if state in ('connecting', 'disconnected'):
            self.set_banner(message, True)
        if self.failure_reason:
            self.show_terminal_failure()

    @Slot(str)
    def on_failure(self, message):
        sender = self.sender()
        if sender is not None and sender is not self.receiver:
            return
        self._disarm_remote('监测发生故障，蓝牙按键已禁用。')
        self.failure_reason = message
        self.last_valid_mono = None
        if self.latest:
            self.latest['stale'] = True
        self.show_terminal_failure()

    def show_terminal_failure(self):
        message = str(self.failure_reason) + '。请检查端口、波特率和本地数据目录后重新连接。'
        self.connection_label.setText('故障停止')
        self.set_banner(message, True)
        self.statusBar().showMessage(message)
        if hasattr(self, 'diagnostic_values'):
            self.diagnostic_values['连接状态'].setText('故障停止 · ' + str(self.failure_reason))

    @Slot()
    def receiver_finished(self):
        sender = self.sender()
        if sender is not None and sender is not self.receiver:
            return
        self._disarm_remote('监测已停止，蓝牙按键已禁用。')
        worker = self.receiver
        self.receiver = None
        self.connect_button.setEnabled(True)
        self.source.setEnabled(True)
        self.profile_btn.setEnabled(True)
        builtin = self.source.currentIndex() == 1
        self.port.setEnabled(not builtin)
        self.baud.setEnabled(not builtin)
        self.scan_button.setEnabled(not builtin)
        self.reconnect.setEnabled(not builtin)
        self.connect_button.setText('开始演示' if builtin else '连接演示串口' if self.demo else '连接设备')
        self.last_valid_mono = None
        if self.latest:
            self.latest['stale'] = True
            self.latest['quality_live'] = False
        self.render_snapshot()
        if self.failure_reason:
            self.show_terminal_failure()
        else:
            self.set_banner('监测已停止。已有历史可在对应来源下查询；实时指标已失效。', self.demo)
        self.refresh_history()
        if worker is not None:
            worker.deleteLater()

    @Slot()
    def _gui_watchdog_tick(self):
        if not self.latest or self.latest.get('stale', True):
            return
        mono = self.last_valid_mono
        if mono is None:
            return
        if time.monotonic() - mono > STALE_SECONDS:
            self.latest['stale'] = True
            self.latest['quality_live'] = False
            self.latest['quality_code'] = 'stale'
            self.latest['quality_label'] = 'GUI独立超时：超过3秒未收到新有效数据'
            self.render_snapshot()

    @Slot(object)
    def on_snapshot(self, payload):
        sender = self.sender()
        if sender is not None and sender is not self.receiver:
            return
        if payload.get('demo') != self.demo:
            return
        if 'worker_id' in payload and payload['worker_id'] != self._worker_gen:
            return
        self.latest = dict(payload)
        if not self.latest.get('stale', True) and self.latest.get('quality_live', True) and self.latest.get('sample') is not None:
            self.last_valid_mono = self.latest.get('last_monotonic')
            if self.last_valid_mono is None:
                self.last_valid_mono = time.monotonic()
        elif self.latest.get('stale', True) or not self.latest.get('quality_live', True):
            if self.latest.get('quality_code') in ('offline', 'stale', 'wrong_product'):
                self.last_valid_mono = None
        if isinstance(payload.get('remote'), dict) and self.receiver is not None:
            self._accept_remote_state(payload['remote'])
        self.render_snapshot()

    def _parse_rtc_hms(self, device_time: str | None) -> tuple[int | None, int | None, int]:
        if not device_time or len(device_time) < 16:
            return None, None, 0
        try:
            hh = int(device_time[11:13])
            mm = int(device_time[14:16])
            ss = int(device_time[17:19]) if len(device_time) >= 19 else 0
            if 0 <= hh < 24 and 0 <= mm < 60 and 0 <= ss < 60:
                return hh, mm, ss
        except ValueError:
            pass
        return None, None, 0

    def render_snapshot(self):
        if not hasattr(self, 'metrics') or not hasattr(self, 'diagnostic_values'):
            return
        state = self.latest or {}
        sample = state.get('sample')
        stale = bool(state.get('stale', True))
        quality_code = state.get('quality_code', 'live' if (sample is not None and not stale) else 'offline')
        quality_label = state.get('quality_label', '')
        quality_live = bool(state.get('quality_live', not stale))
        wrong_product = bool(state.get('wrong_product', False))

        if not stale and self.last_valid_mono is not None and (time.monotonic() - self.last_valid_mono) > STALE_SECONDS:
            stale = True
            quality_live = False
            quality_code = 'stale'
            quality_label = 'GUI独立超时：超过3秒未收到新有效数据'

        active = sample is not None and not stale and quality_live and not wrong_product
        self._refresh_remote_ui()

        span_text = ['近30分钟', '近1小时', '近6小时'][self.range_combo.currentIndex()] if hasattr(self, 'range_combo') else '近30分钟'
        if hasattr(self, 'overview_chart_title'):
            self.overview_chart_title.setText(
                f'{span_text}趋势 · 实时监测中' if active else f'{span_text}趋势 · 仅历史记录（当前非实时）'
            )

        stats = state.get('statistics', {})
        frames_now = int(stats.get('frames', 0))
        received_new = active and frames_now > self._last_frame_count
        self._last_frame_count = frames_now

        sp = self.spotlight
        if active:
            has_sensor_fault = (not sample.temp_valid) or (not sample.adc_valid)
            pump_just_started = sample.pump and not self._prev_pump_on
            alarm_just_rang = (sample.alarm_phase == 1) and not self._prev_alarm_ringing
            self._prev_pump_on = bool(sample.pump)
            self._prev_alarm_ringing = (sample.alarm_phase == 1)
            sp.set_telemetry_active(
                online=True,
                has_fault=has_sensor_fault,
                pump_started=pump_just_started,
                alarm_ringing=alarm_just_rang,
            )

            # ---- Board 0 & Tile 0: Temperature ----
            temp_val_str = '—' if sample.temperature is None else f'{sample.temperature:.1f} °C'
            self.metrics[0].value.setText(temp_val_str)
            t_det = temp_detail(sample)
            self.metrics[0].detail.setText(f'实时温度 · {t_det}')
            sp.temp_arc.set_temperature(sample.temperature)
            if sample.temperature is None:
                sp.hero_temp_pill.setText('DS18B20 · 传感器异常')
                severity(sp.hero_temp_pill, 'error')
                sp.temp_chip_env.setText('温度无效')
                sp.tile_temp_pill.setText('温度异常')
                severity(sp.tile_temp_pill, 'error')
            else:
                env_word = '偏凉' if sample.temperature < 15.0 else ('偏热' if sample.temperature > 29.0 else '舒适')
                sp.hero_temp_pill.setText(f'DS18B20 · {env_word}')
                severity(sp.hero_temp_pill, 'ok' if env_word == '舒适' else 'warn')
                sp.temp_chip_env.setText('环境适宜' if env_word == '舒适' else f'环境{env_word}')
                sp.tile_temp_pill.setText('环境适宜' if env_word == '舒适' else f'环境{env_word}')
                severity(sp.tile_temp_pill, 'ok' if env_word == '舒适' else 'warn')
            sp.temp_chip_delta.setText(self._recent_temp_delta)
            sp.temp_chip_sample.setText('演示实时' if self.demo else '正常采样')

            # ---- Board 1 & Tile 1: Soil ADC & Watering ----
            soil_word = SOIL[sample.soil]
            is_dry = sample.adc_valid and sample.soil == 1
            adc_val_str = f'{sample.adc_raw} ADC' if sample.adc_valid else '—'
            self.metrics[1].value.setText(adc_val_str)
            self.metrics[1].detail.setText(f'土壤 ADC · {soil_word}')
            sp.hero_soil_val.setText(adc_val_str)
            sp.hero_soil_pill.setText(f'ADC0832 · {soil_word}')
            severity(sp.hero_soil_pill, 'error' if not sample.adc_valid else ('warn' if is_dry else 'ok'))
            if sample.pump:
                sp.hero_soil_action_pill.setText(
                    f"{'正在自动浇水' if sample.automatic else '正在手动浇水'} · 剩 {sample.pump_left / 100:.1f}s"
                )
            else:
                sp.hero_soil_action_pill.setText(f'土壤{soil_word} · 原始刻度（未标定含水率）')
            sp.soil_chip_state.setText(f'墒情{soil_word}')
            sp.soil_chip_pump.setText('自动浇水中' if (sample.pump and sample.automatic) else ('手动浇水中' if sample.pump else '水泵待机'))
            sp.soil_chip_dir.setText('高值干燥' if sample.high_dry else '低值干燥')

            sp.hero_adc_gauge.set_reading(
                sample.adc_raw if sample.adc_valid else None,
                sample.dry_limit, sample.wet_limit, sample.high_dry,
            )
            sp.tile_adc_gauge.set_reading(
                sample.adc_raw if sample.adc_valid else None,
                sample.dry_limit, sample.wet_limit, sample.high_dry,
            )

            # Update both Hero Botanical Plants (B1 healthy / B2 watering / B3 dry)
            sp.plant_hero_temp.set_plant_state(online=True, pump=sample.pump, is_dry=is_dry)
            sp.plant_hero_soil.set_plant_state(online=True, pump=sample.pump, is_dry=is_dry)

            # ---- Board 2 & Tile 2: Pump & AUTO/DESK Mode ----
            mode_str = 'AUTO' if sample.mode else 'DESK'
            pump_word = '运行中' if sample.pump else '待机'
            self.metrics[2].value.setText(f'{mode_str} · {pump_word}')
            self.metrics[2].detail.setText(
                (('自动浇水' if sample.automatic else '手动浇水') + f' · 剩 {sample.pump_left / 100:.1f}s')
                if sample.pump else f'本轮 {sample.auto_count} 次 · 冷却 {remaining(sample.cooldown)}'
            )
            sp.tiles[2].set_tile_icon('stat_pump' if sample.pump else ('stat_auto' if sample.mode else 'stat_desk'))
            sp.tile_pump_pill.setText(
                f"剩 {sample.pump_left / 100:.1f}s · 本轮 {sample.auto_count} 次"
                if sample.pump else f"本轮 {sample.auto_count} 次 · 冷却 {remaining(sample.cooldown)}"
            )
            sp.hero_mode_val.setText(f'{mode_str} · {pump_word}')
            sp.hero_mode_sub.setText('自动养护模式 · 本地规则保护' if sample.mode else '办公桌面模式 · 按键手动控制')
            sp.hero_mode_icon.setPixmap(asset_pixmap('stat_pump' if sample.pump else ('stat_auto' if sample.mode else 'stat_desk'), 48, dpr=2))
            sp.hero_pump_pill.setText('泵运行中' if sample.pump else '本地控制 · 就绪')
            severity(sp.hero_pump_pill, 'aqua' if sample.pump else 'ok')

            pump_max = max(1, sample.seconds * 100)
            self.pump_bar.setRange(0, pump_max)
            self.pump_bar.setValue(min(pump_max, sample.pump_left) if sample.pump else 0)
            sp.hero_pump_detail.setText(
                f'本次剩余 {sample.pump_left / 100:.2f}s  ·  冷却 {remaining(sample.cooldown)}  ·  本轮 AUTO {sample.auto_count} 次'
            )
            sp.pump_chip_left.setText(f'浇水剩余 {sample.pump_left / 100:.1f}s')
            sp.pump_chip_cool.setText(f'冷却 {remaining(sample.cooldown)}')
            sp.pump_chip_count.setText(f'本轮 {sample.auto_count} 次')

            hw_list = hardware_status(sample)
            hw_map = {n: lvl for n, _t, lvl in hw_list}
            self.device_schematic.set_telemetry(
                online=True,
                pump=sample.pump,
                pump_left_s=sample.pump_left / 100.0,
                automatic=sample.automatic,
                temp_ok=sample.temp_valid,
                temp_text='无效' if sample.temperature is None else f'{sample.temperature:.1f}°C',
                soil_ok=bool(sample.adc_valid),
                soil_text=f'{sample.adc_raw} ADC' if sample.adc_valid else '无效',
                rtc_level=hw_map.get('DS1302', 'muted'),
                nv_level=hw_map.get('24C02', 'muted'),
                mode_label=mode_str,
                received_new_frame=received_new,
            )

            # ---- Board 3 & Tile 3: DS1302 Clock & Local Alarm ----
            hh, mm, ss = self._parse_rtc_hms(sample.device_time)
            clock_hm = f'{hh:02d}:{mm:02d}' if hh is not None else '—:—'
            clock_hms = f'{hh:02d}:{mm:02d}:{ss:02d}' if hh is not None else 'RTC 无效'
            self.metrics[3].value.setText(clock_hm)
            self.metrics[3].detail.setText('DS1302 · 走时正常' if hh is not None else f'DS1302 · {RTC[sample.rtc_status]}')
            alarm_tag = (
                f'响铃中 · 剩 {sample.phase_left}s' if sample.alarm_phase == 1 else
                f'闹钟 {sample.alarm_hour:02d}:{sample.alarm_minute:02d} 开' if sample.alarm_on else '闹钟关闭'
            )
            sp.tile_alarm_pill.setText(alarm_tag)
            severity(sp.tile_alarm_pill, 'warn' if (sample.alarm_on or sample.alarm_phase == 1) else 'ok')
            sp.hero_clock_val.setText(clock_hms)
            sp.hero_clock_pill.setText(f'DS1302 · {RTC[sample.rtc_status]}')
            severity(sp.hero_clock_pill, hw_map.get('DS1302', 'ok'))
            sp.hero_alarm_sched.setText(f'闹钟 {sample.alarm_hour:02d}:{sample.alarm_minute:02d}' + (' · 已开启' if sample.alarm_on else ' · 已关闭'))
            sp.hero_alarm_phase.setText(alarm_detail(sample))
            sp.clock_chip_rtc.setText(f'RTC {RTC[sample.rtc_status]}')
            sp.clock_chip_nv.setText(f'24C02 {EEPROM[sample.nv_status]}')
            sp.clock_chip_mute.setText(local_ui_detail(sample))
            sp.clock_dial.set_clock(
                hour=hh, minute=mm, second=ss,
                alarm_on=bool(sample.alarm_on),
                alarm_hour=sample.alarm_hour,
                alarm_minute=sample.alarm_minute,
                ringing=(sample.alarm_phase == 1),
            )
            self.alarm_ring.set_state(
                online=True,
                alarm_on=bool(sample.alarm_on),
                phase=sample.alarm_phase,
                alarm_round=sample.alarm_round,
                phase_left=sample.phase_left,
                mute=sample.mute,
            )

            # Top Freshness Pill & Bottom Peek Summary
            self.freshness_pill.set_status('live', '演示在线' if self.demo else '实时在线', live=True)
            ev_txt = f' · 最新事件 {self._recent_event_count} 条' if self._recent_event_count else ''
            self.peek_summary.setText(
                f'{span_text}趋势 · {temp_val_str} · 土壤{soil_word}{ev_txt}'
            )

            # ---- Parameters (Page 3) + Diagnostics Parameter Mirror (Page 4) ----
            parameters = [
                f'{sample.seconds} 秒',
                f'{sample.gap} 分钟',
                f'{sample.dry_limit} ADC（归一化干燥度）',
                f'{sample.wet_limit} ADC（归一化干燥度）',
                '高ADC代表干燥' if sample.high_dry else '低ADC代表干燥',
                '启用' if sample.alarm_on else '关闭',
                f'{sample.alarm_hour:02d}:{sample.alarm_minute:02d}',
                alarm_detail(sample),
                local_ui_detail(sample),
                sample.device_time or '不可用 · 历史使用电脑接收时间',
            ]
            for widget, text in zip(self.parameter_values.values(), parameters):
                widget.setText(text)
            self._update_diag_param_mirror(
                f'{sample.seconds} 秒 · {sample.gap} 分钟',
                f'干 {sample.dry_limit} · 湿 {sample.wet_limit} · {"高值干" if sample.high_dry else "低值干"}',
                ('已开启' if sample.alarm_on else '已关闭') + f' · {sample.alarm_hour:02d}:{sample.alarm_minute:02d}',
                local_ui_detail(sample),
            )

            # ---- Hardware 5-Chip Cards (Page 4, Image A4) ----
            hw_readouts = {
                'DS18B20': temp_val_str,
                'ADC0832 · CH0': adc_val_str,
                'DS1302': clock_hms,
                '24C02': '已加载' if sample.nv_status in (0, 1) else '异常',
            }
            ok_cnt = 1  # HC-05 online
            for name, text, level in hw_list:
                self.hardware_values[name].setText(text)
                severity(self.hardware_values[name], level)
                if name in self.hardware_readouts:
                    self.hardware_readouts[name].setText(hw_readouts.get(name, '—'))
                if level == 'ok':
                    ok_cnt += 1
            self.hc05_badge.setText('演示在线' if self.demo else '在线')
            severity(self.hc05_badge, 'ok')
            self.hc05_value.setText('内置模拟' if self.demo else f'{self.baud.currentText()} bps')
            self.diag_overall_pill.setText(f'整体正常 · {ok_cnt}/5' if ok_cnt == 5 else f'需关注 · {ok_cnt}/5正常')
            severity(self.diag_overall_pill, 'ok' if ok_cnt == 5 else 'warn')

            if not self.failure_reason:
                self.set_banner(
                    '演示模式运行中 · 模拟数据与真实设备历史隔离。' if self.demo else
                    ('设备数据实时接收中 · 蓝牙按键已手动启用，控制仍由板上按键路径执行。'
                     if self._remote_intent and self._remote_state.get('enabled') else
                     '设备数据实时接收中 · 默认只读监测，可在「蓝牙按键」中核对并启用。'),
                    self.demo,
                )
        else:
            # Exception-first & Strict Data Honesty: halt all animations & show honest '—'!
            self._prev_pump_on = False
            self._prev_alarm_ringing = False
            if self._page_anim is not None:
                self._page_anim.stop()
            sp.set_telemetry_active(online=False, has_fault=bool(wrong_product or self.failure_reason))
            sp.temp_arc.set_temperature(None)
            sp.hero_adc_gauge.set_reading(None)
            sp.tile_adc_gauge.set_reading(None)
            sp.plant_hero_temp.set_plant_state(online=False)
            sp.plant_hero_soil.set_plant_state(online=False)
            sp.clock_dial.set_clock(hour=None, minute=None)
            self.alarm_ring.set_state(online=False)
            self.pump_bar.setValue(0)
            self.device_schematic.set_telemetry(online=False)

            pill_code = 'wrong_product' if wrong_product else (
                'fault' if self.failure_reason else
                quality_code if quality_code in ('stale', 'backlog', 'syncing') else 'offline'
            )
            pill_text = (
                '老年人版设备' if wrong_product else
                '故障停止' if self.failure_reason else
                '积压同步中' if quality_code in ('backlog', 'syncing') else
                '数据已过期' if sample is not None else '未连接'
            )
            self.freshness_pill.set_status(pill_code, pill_text, live=False)
            expired_detail = (
                '产品不匹配（老年人版设备）' if wrong_product else
                '串口积压同步中' if quality_code in ('backlog', 'syncing') else
                '数据已过期' if sample is not None else '等待有效设备数据'
            )
            for metric in self.metrics:
                metric.value.setText('—')
                metric.detail.setText(expired_detail)

            sp.hero_temp_pill.setText(f'DS18B20 · {pill_text}')
            severity(sp.hero_temp_pill, 'error' if pill_code in ('wrong_product', 'fault', 'stale') else 'warn')
            sp.temp_chip_env.setText(pill_text)
            sp.temp_chip_delta.setText(self._recent_temp_delta)
            sp.temp_chip_sample.setText(expired_detail)
            sp.tile_temp_pill.setText(pill_text)
            severity(sp.tile_temp_pill, 'warn')

            sp.hero_soil_val.setText('—')
            sp.hero_soil_pill.setText(f'ADC0832 · {pill_text}')
            severity(sp.hero_soil_pill, 'warn')
            sp.hero_soil_action_pill.setText(expired_detail)
            sp.soil_chip_state.setText('墒情 —')
            sp.soil_chip_pump.setText('水泵 —')
            sp.soil_chip_dir.setText('极性 —')

            sp.hero_mode_val.setText('—')
            sp.hero_mode_sub.setText(expired_detail)
            sp.hero_pump_pill.setText(f'本地控制 · {pill_text}')
            severity(sp.hero_pump_pill, 'warn')
            sp.hero_pump_detail.setText('剩余 —  ·  冷却 —  ·  本轮 — 次')
            sp.tile_pump_pill.setText(pill_text)
            sp.pump_chip_left.setText('浇水剩余 —')
            sp.pump_chip_cool.setText('冷却 —')
            sp.pump_chip_count.setText('本轮 — 次')

            sp.hero_clock_val.setText('—:—')
            sp.hero_clock_pill.setText(f'DS1302 · {pill_text}')
            severity(sp.hero_clock_pill, 'warn')
            sp.hero_alarm_sched.setText('闹钟 —')
            sp.hero_alarm_phase.setText(expired_detail)
            sp.tile_alarm_pill.setText(pill_text)
            severity(sp.tile_alarm_pill, 'warn')
            sp.clock_chip_rtc.setText('RTC —')
            sp.clock_chip_nv.setText('24C02 —')
            sp.clock_chip_mute.setText('声音 —')

            self.peek_summary.setText(
                f'{span_text}趋势 · {pill_text}（历史已保留，当前无实时流）'
            )

            for value in self.parameter_values.values():
                value.setText('— · 当前无有效快照')
            self._update_diag_param_mirror('—', '—', '—', '—')
            for name, value in self.hardware_values.items():
                value.setText(
                    '检测到老年人版设备，未更新办公版状态' if wrong_product else
                    '数据已过期或积压同步中' if sample else '尚无有效快照'
                )
                severity(value, 'warn')
                if name in self.hardware_readouts:
                    self.hardware_readouts[name].setText('—')
            self.hc05_badge.setText(pill_text)
            severity(self.hc05_badge, 'error' if pill_code in ('wrong_product', 'fault', 'stale') else 'warn')
            self.hc05_value.setText('—')
            self.diag_overall_pill.setText(f'{pill_text} · 0/5')
            severity(self.diag_overall_pill, 'warn')

            if wrong_product:
                self.set_banner('当前连接的是老年人版设备，请使用安心养护上位机。', True)
            elif quality_code in ('backlog', 'syncing'):
                self.set_banner('串口存在积压数据正在同步：积压帧仅作为历史保存，待连续实时帧恢复后刷新当前指标。', True)
            elif sample is not None:
                self.set_banner('数据已过期：超过3秒无有效帧或链路已停止。图表保留历史，当前指标已失效。', True)

        self.diagnostic_values['连接状态'].setText(self.connection_label.text())
        for name, key in [
            ('有效帧', 'frames'), ('CRC错误', 'crc_errors'), ('帧头错误', 'header_errors'),
            ('字段错误', 'field_errors'), ('噪声字节', 'noise_bytes'), ('估计丢帧', 'lost_frames'),
            ('序号跳变', 'discontinuities'), ('重复帧', 'duplicates'),
            ('拒绝来源帧', 'rejected_source'), ('产品不匹配帧', 'wrong_product'),
        ]:
            if name in self.diagnostic_values:
                val = stats.get(key, 0)
                self.diagnostic_values[name].setText(f'{val:,}' if key == 'frames' and val >= 1000 else str(val))
        if '设备计数值 (ticks)' in self.diagnostic_values:
            self.diagnostic_values['设备计数值 (ticks)'].setText(str(sample.ticks) if active else '—')
        self.diagnostic_values['最后有效接收'].setText(clock_text(state.get('received_at'), True))
        if self.failure_reason:
            self.show_terminal_failure()

    def _update_diag_param_mirror(self, water: str, soil: str, alarm: str, ui_mute: str) -> None:
        if not hasattr(self, 'diag_param_mirror'):
            return
        for key, text in zip(('water', 'soil', 'alarm', 'mute'), (water, soil, alarm, ui_mute)):
            self.diag_param_mirror[key].setText(text)

    # ------------------------------------------------------------------
    # History Queries & Exports (100% Backend Unchanged)
    # ------------------------------------------------------------------
    @Slot()
    def overview_range_changed(self):
        self.overview_minutes = [30, 60, 360][self.range_combo.currentIndex()]
        self.reset_charts = True
        self.refresh_history()

    def periodic_history(self):
        if self.receiver is not None:
            self.refresh_history()

    @Slot()
    def refresh_history(self):
        self.start_query('overview')

    def set_trend_range(self, seconds):
        now = QDateTime.currentDateTime()
        self.to_time.setDateTime(now)
        self.from_time.setDateTime(now.addSecs(-seconds))
        self._water_cursors = [None]
        for btn, span in self._trend_shortcut_btns:
            btn.setChecked(span == seconds)
        self.query_trends()

    @Slot()
    def query_trends(self):
        self.start_query('trend')

    def _water_prev_page(self):
        if len(self._water_cursors) > 1:
            self._water_cursors.pop()
            self.start_query('trend')

    def _water_next_page(self):
        if self._water_has_more and self.water_table.rowCount() > 0:
            last_id = self.water_table.item(self.water_table.rowCount() - 1, 0).data(256)
            if last_id is not None:
                self._water_cursors.append(int(last_id))
                self.start_query('trend')

    def start_query(self, kind):
        if self.closing or not hasattr(self, 'from_time'):
            return
        if self.query is not None:
            if kind == 'trend' or self.pending_query is None:
                self.pending_query = kind
            return
        if kind == 'overview':
            end = time.time()
            start = end - self.overview_minutes * 60
            before_id = None
        else:
            start = self.from_time.dateTime().toSecsSinceEpoch()
            end = self.to_time.dateTime().toSecsSinceEpoch()
            before_id = self._water_cursors[-1] if self._water_cursors else None
        if end <= start:
            self.query_note.setText('开始时间必须早于结束时间。')
            return
        self._query_gen += 1
        gen = self._query_gen
        profile = self.current_profile()
        self.query = HistoryQuery(
            self.current_db_path(),
            self.demo,
            start,
            end,
            parent=self,
            generation=gen,
            kind=kind,
            water_limit=200,
            water_before_id=before_id,
            events_limit=500,
            profile_name='演示数据' if self.demo else profile['name'],
        )
        self.query.result.connect(self.on_history)
        self.query.failed.connect(lambda msg, g=gen: self.history_failed(msg, g))
        self.query.finished.connect(self.history_finished)
        self.query.start()

    @Slot(object)
    def on_history(self, result):
        if result.get('demo') != self.demo or result.get('generation') != self._query_gen:
            return
        kind = result.get('kind', 'overview')
        start, end = result['start'], result['end']
        rows = result['rows']
        series = result.get('series')
        sample_total = result.get('sample_total', len(rows))
        events = result['events']
        events_total = result.get('events_total', len(events))
        events_more = result.get('events_has_more', False)
        water = result['watering']
        water_total = result.get('watering_total', len(water))
        water_more = result.get('watering_has_more', False)
        names = {'communication': '通信', 'watering': '浇水', 'fault': '故障', 'recovery': '恢复'}
        status_map = {'observed': '观测区间完整', 'incomplete': '不完整', 'open': '浇水进行中'}

        if kind == 'overview':
            self.overview_chart.update_data(rows, events, start, end, self.reset_charts, precomputed_series=series)
            self.reset_charts = False
            # Feed REAL recorded temperature values ONLY into the bottom peek mini-sparkline & delta pill!
            t_vals = []
            if rows:
                t_vals = [r['temperature'] for r in rows if r.get('temperature') is not None]
            elif series and series.get('temperature'):
                t_vals = [v for v in series['temperature'] if v is not None and not math.isnan(v)]
            self.mini_sparkline.set_values(t_vals)
            if len(t_vals) >= 2:
                spread = (max(t_vals) - min(t_vals)) / 2.0
                self._recent_temp_delta = f'区间波动 ±{spread:.1f}°C'
            else:
                self._recent_temp_delta = '区间波动 —'
            self.spotlight.temp_chip_delta.setText(self._recent_temp_delta)
            self._recent_event_count = len(events)

            fill_table(self.events_table, [[clock_text(e['at']), names.get(e['kind'], e['kind']), e['message']] for e in events[:25]])
            fill_table(self.recent_water_table, [[
                w['kind'], clock_text(w['start_observed_at']), clock_text(w['end_observed_at']),
                status_map.get(w.get('status') or ('observed' if w.get('complete') else 'incomplete'),
                               w.get('status') or '不完整'),
            ] for w in water[:20]])
        else:
            self.history_chart.update_data(rows, events, start, end, True, precomputed_series=series)
            agg_note = '（超10万条已启用后台分桶聚合，保留极值）' if (series and series.get('aggregated')) else ''
            ev_note = f'事件共 {events_total:,} 条' + ('（当前仅显示最新 500 条）' if events_more else '')
            self.query_note.setText(f'{sample_total:,} 条采样{agg_note} · 电脑接收时间 · {ev_note}，图中标注最近50个事件')
            self._water_total = water_total
            self._water_has_more = water_more
            page_no = len(self._water_cursors)
            trunc = ' · 存在更多记录，可翻页查看' if water_more else ''
            self.water_range.setText(
                f'查询区间：{clock_text(start, True)} 至 {clock_text(end, True)} · 本页 {len(water)} 条 / 共 {water_total:,} 条（第 {page_no} 页）{trunc}'
            )
            self.water_prev_btn.setEnabled(page_no > 1)
            self.water_next_btn.setEnabled(water_more)
            fill_table(self.water_table, [[
                w['kind'],
                clock_text(w['start_observed_at'], True),
                clock_text(w['end_observed_at'], True),
                '未知' if w['observed_seconds'] is None else f"{w['observed_seconds']:.2f}",
                '—' if w['temperature'] is None else f"{w['temperature']:.2f}",
                '—' if w['adc_raw'] is None else str(w['adc_raw']),
                status_map.get(w.get('status') or ('observed' if w.get('complete') else 'incomplete'),
                               w.get('status') or '不完整'),
                w['notes'],
            ] for w in water])
            for row_idx, w in enumerate(water):
                item = self.water_table.item(row_idx, 0)
                if item is not None:
                    item.setData(256, w['id'])

    def history_failed(self, message, generation=None):
        if generation is not None and generation != self._query_gen:
            return
        self.query_note.setText('查询失败：' + message)
        self.statusBar().showMessage('历史查询失败：' + message)

    @Slot()
    def history_finished(self):
        query, self.query = self.query, None
        if query is not None:
            query.deleteLater()
        if self.pending_query and not self.closing:
            kind, self.pending_query = self.pending_query, None
            self.start_query(kind)

    @Slot()
    def export_csv(self):
        if self.export_query is not None:
            return
        start, end = self.from_time.dateTime().toSecsSinceEpoch(), self.to_time.dateTime().toSecsSinceEpoch()
        if end <= start:
            self.query_note.setText('开始时间必须早于结束时间。')
            return
        export_kind = self.export_kind_combo.currentData() if hasattr(self, 'export_kind_combo') else 'samples'
        default_dir = exports_dir(self.data_root)
        try:
            default_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            default_dir = Path.home()
        prefix = 'office_demo' if self.demo else 'office_device'
        filename, _ = QFileDialog.getSaveFileName(
            self, '导出 CSV 数据', str(default_dir / f'{prefix}_{export_kind}.csv'), 'CSV 文件 (*.csv)',
        )
        if not filename:
            return
        self._export_gen += 1
        gen = self._export_gen
        profile = self.current_profile()
        self.export_query = HistoryQuery(
            self.current_db_path(), self.demo, start, end,
            export=filename, parent=self, generation=gen,
            export_kind=export_kind,
            profile_name='演示数据' if self.demo else profile['name'],
        )
        self.export_query.result.connect(self.export_done)
        self.export_query.failed.connect(lambda msg, g=gen: self.export_failed(msg, g))
        self.export_query.finished.connect(self.export_finished)
        self.export_button.setEnabled(False)
        self.cancel_export_button.setEnabled(True)
        self.export_query.start()

    @Slot()
    def cancel_export(self):
        if self.export_query is not None:
            self.export_query.cancel()
            self.statusBar().showMessage('正在取消导出…')

    @Slot(object)
    def export_done(self, result):
        if result.get('generation') != self._export_gen:
            return
        self.statusBar().showMessage(f"已原子导出 {result['count']} 条记录：{result['export']}")

    def export_failed(self, message, generation=None):
        if generation is not None and generation != self._export_gen:
            return
        self.query_note.setText('导出失败（原目标文件保持完整）：' + message)
        self.statusBar().showMessage('导出失败：' + message)

    @Slot()
    def export_finished(self):
        query, self.export_query = self.export_query, None
        if query is not None:
            query.deleteLater()
        self.export_button.setEnabled(True)
        self.cancel_export_button.setEnabled(False)

    @Slot()
    def open_profile_manager(self):
        if self.receiver is not None:
            self.set_banner('请先停止当前监测，再切换或修改设备档案。', True)
            return
        self._disarm_remote('设备档案正在核对，蓝牙按键已禁用。')
        port = self.port.currentText().split(' · ', 1)[0].strip()
        dlg = ProfileManagerDialog(self.profiles, port, int(self.baud.currentText()), self)
        if dlg.exec():
            p = self.profiles.get(dlg.selected_profile_id)
            self.port.setCurrentText(p.get('endpoint') or '')
            idx = self.baud.findText(str(p.get('baud', 2400)))
            if idx >= 0:
                self.baud.setCurrentIndex(idx)
            self.source_changed()

    @Slot()
    def open_data_management(self):
        snap = {
            'source': 'demo' if self.demo else 'device',
            'transport': self.transport,
            'connection_label': self.connection_label.text(),
            'failure_reason': self.failure_reason,
            'statistics': (self.latest or {}).get('statistics', {}),
        }
        dlg = DataManagementDialog(
            self.current_db_path(),
            'demo' if self.demo else 'device',
            self.data_root,
            self.receiver is not None,
            snap,
            self.profiles.list_profiles(include_archived=True),
            self,
        )
        dlg.exec()
        self.refresh_history()

    def hideEvent(self, event):
        if hasattr(self, 'spotlight'):
            self.spotlight.set_stage_visible(False)
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, 'spotlight') and hasattr(self, 'pages'):
            self.spotlight.set_stage_visible(self.pages.currentIndex() == 0)

    def closeEvent(self, event):
        self.closing = True
        self._disarm_remote('窗口正在关闭，蓝牙按键已禁用。')
        if self.remote_dialog is not None:
            self.remote_dialog.hide()
        self.user_stopped = True
        self.pending_query = None
        self.watchdog_timer.stop()
        self.history_timer.stop()
        self.scan_timer.stop()
        if self.receiver is not None:
            self.receiver.stop()
        if self.query is not None:
            self.query.cancel()
        if self.export_query is not None:
            self.export_query.cancel()
        workers = [w for w in (self.receiver, self.query, self.export_query) if w is not None]
        if any(w.isRunning() for w in workers):
            if self._close_started_mono is None:
                self._close_started_mono = time.monotonic()
                self.statusBar().showMessage('正在安全保存并关闭后台线程…')
            if time.monotonic() - self._close_started_mono < 6.0:
                event.ignore()
                QTimer.singleShot(100, self.close)
                return
            logger.warning('Closing window after 6s wait for blocked worker (no forced terminate).')
        event.accept()

    # ------------------------------------------------------------------
    # Page 1: Data Trends (Image A3 Sunlit Visualization Layout)
    # ------------------------------------------------------------------
    def build_trends(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        ribbon = GlassCard(page, clickable=False, radius=16)
        controls = QHBoxLayout(ribbon)
        controls.setContentsMargins(14, 9, 14, 9)
        controls.setSpacing(8)

        self._trend_shortcut_btns: list[tuple[QPushButton, int]] = []
        for idx, (title, seconds) in enumerate([('30分', 1800), ('1小时', 3600), ('6小时', 21600), ('24小时', 86400)]):
            btn = QPushButton(title)
            btn.setObjectName('subtleBtn')
            btn.setCheckable(True)
            btn.setChecked(idx == 1)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, span=seconds: self.set_trend_range(span))
            controls.addWidget(btn)
            self._trend_shortcut_btns.append((btn, seconds))

        self.from_time = QDateTimeEdit(QDateTime.currentDateTime().addSecs(-3600))
        self.to_time = QDateTimeEdit(QDateTime.currentDateTime())
        for field in (self.from_time, self.to_time):
            field.setCalendarPopup(True)
            field.setDisplayFormat('yyyy-MM-dd HH:mm')
            field.setMinimumWidth(148)
        controls.addWidget(label('从', 'muted'))
        controls.addWidget(self.from_time)
        controls.addWidget(label('至', 'muted'))
        controls.addWidget(self.to_time)

        query_btn = QPushButton('查询')
        query_btn.setObjectName('primary')
        query_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        query_btn.clicked.connect(self.query_trends)
        controls.addWidget(query_btn)

        controls.addStretch()

        self.export_kind_combo = QComboBox()
        self.export_kind_combo.addItem('原始采样', 'samples')
        self.export_kind_combo.addItem('浇水记录', 'watering')
        self.export_kind_combo.addItem('异常事件', 'events')
        self.export_kind_combo.addItem('通信记录', 'comm_logs')
        controls.addWidget(self.export_kind_combo)

        self.export_button = QPushButton('导出 CSV')
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_button.clicked.connect(self.export_csv)
        controls.addWidget(self.export_button)

        self.cancel_export_button = QPushButton('取消')
        self.cancel_export_button.setObjectName('subtleBtn')
        self.cancel_export_button.setEnabled(False)
        self.cancel_export_button.clicked.connect(self.cancel_export)
        controls.addWidget(self.cancel_export_button)
        layout.addWidget(ribbon)

        chart_card = GlassCard(page, clickable=False, radius=20)
        cc = QVBoxLayout(chart_card)
        cc.setContentsMargins(16, 14, 16, 14)
        self.history_chart = TrendCharts()
        cc.addWidget(self.history_chart, 1)
        layout.addWidget(chart_card, 1)

        self.query_note = label('按电脑接收时间查询；设备时间单独保留。', 'muted')
        layout.addWidget(self.query_note)
        self.pages.addWidget(page)

    # ------------------------------------------------------------------
    # Page 2: Watering Records (Image A3 Spacious Table Card)
    # ------------------------------------------------------------------
    def build_watering(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        card = GlassCard(page, clickable=False, radius=20)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        w_ic = QLabel()
        w_ic.setPixmap(asset_pixmap('nav_watering', 26, dpr=2))
        bar.addWidget(w_ic)
        self.water_range = label('显示当前趋势查询区间的浇水记录', 'section')
        bar.addWidget(self.water_range, 1)

        self.water_prev_btn = QPushButton('‹ 上一页')
        self.water_prev_btn.setObjectName('subtleBtn')
        self.water_prev_btn.setEnabled(False)
        self.water_prev_btn.clicked.connect(self._water_prev_page)
        self.water_next_btn = QPushButton('下一页 ›')
        self.water_next_btn.setObjectName('subtleBtn')
        self.water_next_btn.setEnabled(False)
        self.water_next_btn.clicked.connect(self._water_next_page)
        bar.addWidget(self.water_prev_btn)
        bar.addWidget(self.water_next_btn)
        cl.addLayout(bar)

        self.water_table = table(['类型', '开始观测', '结束观测', '观测持续(s)', '温度(°C)', 'ADC', '完整性', '备注'])
        cl.addWidget(self.water_table, 1)

        note = label('1 秒快照观测区间；断线或时间跳变期间的记录标记为不完整，不伪造未观测启停时间。', 'muted')
        cl.addWidget(note)
        layout.addWidget(card, 1)
        self.pages.addWidget(page)

    # ------------------------------------------------------------------
    # Page 3: Device Parameters (2x2 Sculpted Porcelain Cards + 3D Icons)
    # ------------------------------------------------------------------
    def build_parameters(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        ro_badge = label('只读遥测快照 · 参数可通过设备 LCD 或已启用的「蓝牙按键」修改', 'muted')
        ro_badge.setProperty('pill', True)
        hdr.addWidget(ro_badge)
        hdr.addStretch()
        layout.addLayout(hdr)

        self.parameter_values = {}
        groups = [
            ('浇水与冷却控制', 'stat_pump', ['浇水时长', '浇水间隔']),
            ('土壤 ADC0832 阈值与极性', 'stat_soil', ['干燥阈值', '湿润阈值', 'ADC方向']),
            ('Office 本地闹钟（DS1302）', 'stat_alarm', ['闹钟开关', '闹钟时间', '闹钟当前状态']),
            ('本地界面与时钟快照', 'stat_sound_on', ['本地界面与静音', '设备RTC时间']),
        ]
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(14)
        cards_grid.setVerticalSpacing(14)
        for idx, (g_title, ic_name, keys) in enumerate(groups):
            card = GlassCard(page, clickable=False, radius=20)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(20, 18, 20, 18)
            cl.setSpacing(12)
            gh = QHBoxLayout()
            gh.setSpacing(10)
            ic_lbl = QLabel()
            ic_lbl.setFixedSize(36, 36)
            ic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ic_lbl.setStyleSheet('background:#eff8f3; border:1px solid #d9ece1; border-radius:11px;')
            ic_lbl.setPixmap(asset_pixmap(ic_name, 26, dpr=2))
            gh.addWidget(ic_lbl)
            gh.addWidget(label(g_title, 'section'))
            gh.addStretch()
            cl.addLayout(gh)

            inner = QGridLayout()
            inner.setVerticalSpacing(11)
            inner.setHorizontalSpacing(16)
            for row_i, name in enumerate(keys):
                inner.addWidget(label(name, 'muted'), row_i, 0)
                value = label('—')
                value.setStyleSheet('font-size:14px; font-weight:600; color:#123326;')
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                value.setWordWrap(True)
                inner.addWidget(value, row_i, 1)
                self.parameter_values[name] = value
            inner.setColumnStretch(1, 1)
            cl.addLayout(inner)
            cl.addStretch()
            cards_grid.addWidget(card, idx // 2, idx % 2)
        layout.addLayout(cards_grid, 1)

        note = label(
            'Office 支持 24C02 EEPROM 参数掉电保存与 DS1302 时钟；默认只读监测，参数修改均经设备原生按键路径执行。',
            'muted',
        )
        layout.addWidget(note)
        self.pages.addWidget(page)

    # ------------------------------------------------------------------
    # Page 4: Hardware Diagnostics (Image A4 5-Chip Row + Split Cards!)
    # ------------------------------------------------------------------
    def build_diagnostics(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # TOP: 5 Hardware Module Health Cards (Exact Image A4 Top Strip!)
        hw_wrap = GlassCard(page, clickable=False, radius=20)
        hw_v = QVBoxLayout(hw_wrap)
        hw_v.setContentsMargins(18, 14, 18, 16)
        hw_v.setSpacing(12)

        hw_hdr = QHBoxLayout()
        hw_hdr.addWidget(label('硬件模块健康状态', 'section'))
        hw_hdr.addStretch()
        self.diag_overall_pill = label('未连接 · 0/5', 'muted')
        self.diag_overall_pill.setProperty('pill', True)
        hw_hdr.addWidget(self.diag_overall_pill)
        hw_v.addLayout(hw_hdr)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(12)
        self.hardware_values: dict[str, QLabel] = {}
        self.hardware_readouts: dict[str, QLabel] = {}

        chip_specs = [
            ('DS18B20', 'DS18B20', 'chip_ds18b20'),
            ('ADC0832 · CH0', 'ADC0832', 'chip_adc0832'),
            ('DS1302', 'DS1302', 'chip_ds1302'),
            ('24C02', '24C02', 'chip_24c02'),
            ('HC-05', 'HC-05', 'chip_hc05'),
        ]
        for key, display_name, ic_name in chip_specs:
            tile = QFrame()
            tile.setObjectName('subTile')
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(13, 11, 13, 11)
            tl.setSpacing(8)

            top = QHBoxLayout()
            top.setSpacing(8)
            ic_lbl = QLabel()
            ic_lbl.setFixedSize(44, 44)
            ic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ic_lbl.setPixmap(asset_pixmap(ic_name, 42, dpr=2))
            top.addWidget(ic_lbl)

            rcol = QVBoxLayout()
            rcol.setSpacing(3)
            name_lbl = label(display_name, 'section')
            badge = label('尚无数据', 'muted')
            badge.setProperty('pill', True)
            badge.setWordWrap(True)
            rcol.addWidget(name_lbl)
            rcol.addWidget(badge, 0, Qt.AlignmentFlag.AlignLeft)
            top.addLayout(rcol, 1)
            tl.addLayout(top)

            readout = QLabel('—')
            readout.setStyleSheet('font-family:"Segoe UI","Microsoft YaHei UI"; font-size:19px; font-weight:700; color:#113024; background:transparent;')
            tl.addWidget(readout)

            if key == 'HC-05':
                self.hc05_badge = badge
                self.hc05_value = readout
            else:
                self.hardware_values[key] = badge
                self.hardware_readouts[key] = readout
            chips_row.addWidget(tile, 1)

        hw_v.addLayout(chips_row)
        layout.addWidget(hw_wrap)

        # BOTTOM SPLIT (Exact Image A4 Bottom Split: Left Parameter Snapshot | Right Comm Integrity)
        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        # Left: Device Parameter Snapshot Mirror (2x2 Mini-Tiles)
        p_card = GlassCard(page, clickable=False, radius=20)
        pl = QVBoxLayout(p_card)
        pl.setContentsMargins(18, 16, 18, 16)
        pl.setSpacing(12)
        ph = QHBoxLayout()
        ph.addWidget(label('设备参数快照 · 只读', 'section'))
        ph.addStretch()
        bt_hint = label('可通过蓝牙按键修改', 'muted')
        bt_hint.setProperty('pill', True)
        ph.addWidget(bt_hint)
        pl.addLayout(ph)

        pgrid = QGridLayout()
        pgrid.setSpacing(10)
        self.diag_param_mirror: dict[str, QLabel] = {}
        mirror_specs = [
            ('water', '浇水时长 / 冷却', 'stat_pump'),
            ('soil', '干湿阈值与极性', 'stat_soil'),
            ('alarm', '本地闹钟', 'stat_alarm'),
            ('mute', '界面与静音', 'stat_sound_on'),
        ]
        for idx, (m_key, m_title, m_ic) in enumerate(mirror_specs):
            mt = QFrame()
            mt.setObjectName('subTile')
            ml = QHBoxLayout(mt)
            ml.setContentsMargins(12, 11, 12, 11)
            ml.setSpacing(10)
            mic = QLabel()
            mic.setPixmap(asset_pixmap(m_ic, 30, dpr=2))
            ml.addWidget(mic)
            mc = QVBoxLayout()
            mc.setSpacing(3)
            mc.addStretch()
            mc.addWidget(label(m_title, 'muted'))
            mval = QLabel('—')
            mval.setStyleSheet('font-size:14px; font-weight:700; color:#133226; background:transparent;')
            mval.setWordWrap(True)
            mc.addWidget(mval)
            mc.addStretch()
            ml.addLayout(mc, 1)
            self.diag_param_mirror[m_key] = mval
            pgrid.addWidget(mt, idx // 2, idx % 2)
        pl.addLayout(pgrid, 1)
        bottom.addWidget(p_card, 10)

        # Right: Communication Integrity 3x2 Hero Grid + Compact Detail Counters (Image A4)
        c_card = GlassCard(page, clickable=False, radius=20)
        cl = QVBoxLayout(c_card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(10)

        ch = QHBoxLayout()
        ch.addWidget(label('通信完整性统计', 'section'))
        ch.addStretch()
        btn_diag = QPushButton('导出诊断包 .zip')
        btn_diag.setObjectName('subtleBtn')
        btn_diag.setIcon(icon('archive', '#1d5d44', 14))
        btn_diag.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_diag.clicked.connect(self.open_data_management)
        ch.addWidget(btn_diag)
        cl.addLayout(ch)

        self.diagnostic_values: dict[str, QLabel] = {}
        hero_diag = [
            '有效帧', 'CRC错误', '估计丢帧',
            '噪声字节', '设备计数值 (ticks)', '最后有效接收',
        ]
        hgrid = QGridLayout()
        hgrid.setHorizontalSpacing(12)
        hgrid.setVerticalSpacing(10)
        for idx, name in enumerate(hero_diag):
            box = QFrame()
            box.setObjectName('subTile')
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 9, 12, 9)
            bl.setSpacing(2)
            bl.addWidget(label(name, 'muted'))
            val = QLabel('—')
            val.setStyleSheet(
                'font-family:"Segoe UI","Microsoft YaHei UI"; font-size:20px; font-weight:700; '
                f'color:{"#158458" if name == "有效帧" else "#133226"}; background:transparent;'
            )
            bl.addWidget(val)
            self.diagnostic_values[name] = val
            hgrid.addWidget(box, idx // 3, idx % 3)
        cl.addLayout(hgrid)

        # Compact secondary diagnostics row (preserves all remaining 7 diagnostic_values keys!)
        sub_grid = QGridLayout()
        sub_grid.setHorizontalSpacing(14)
        sub_grid.setVerticalSpacing(4)
        extra_diag = ['连接状态', '帧头错误', '字段错误', '序号跳变', '重复帧', '拒绝来源帧', '产品不匹配帧']
        for idx, name in enumerate(extra_diag):
            r, c = idx // 4, (idx % 4) * 2
            sub_grid.addWidget(label(name, 'metricDetail'), r, c)
            val = label('—')
            val.setStyleSheet('font-size:12px; font-weight:600; color:#2b4f40;')
            sub_grid.addWidget(val, r, c + 1)
            self.diagnostic_values[name] = val
        cl.addLayout(sub_grid)
        cl.addStretch()
        bottom.addWidget(c_card, 11)

        layout.addLayout(bottom, 1)
        self.pages.addWidget(page)
