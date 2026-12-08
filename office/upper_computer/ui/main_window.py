"""Office MainWindow: Phase 1 technical remediation (O-01..O-14, O-NEW-06/09/11/13/14, C-01..C-06)."""
from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
import time

from PySide6.QtCore import QDateTime, QEasingCurve, QPropertyAnimation, QTimer, Qt, Slot
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFrame, QGraphicsOpacityEffect,
    QGridLayout, QHBoxLayout, QLabel, QMainWindow, QProgressBar, QPushButton,
    QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from app.logging_setup import LOGGER_NAME
from app.paths import DeviceProfiles, database_path, exports_dir, resolve_data_dir
from communication.worker import HistoryQuery, Receiver, available_ports
from services.continuity import STALE_SECONDS
from services.diagnostics import (
    ALARM, EEPROM, RTC, SOIL, alarm_detail, hardware_status, local_ui_detail, temp_detail,
)
from charts.widget import TrendCharts
from ui.components import Metric, fill_table, label, panel, severity, table
from ui.device_schematic import DeviceSchematicWidget
from ui.dialogs import DataManagementDialog, ProfileManagerDialog
from ui.gauges import AdcThresholdGauge, AlarmRingWidget, FreshnessPill
from ui.remote_panel import RemoteKeyDialog
from ui.theme import STYLESHEET, icon

logger = logging.getLogger(LOGGER_NAME)


def clock_text(at: float | None, date: bool = False) -> str:
    if at is None:
        return '未知'
    return datetime.fromtimestamp(at).strftime('%m-%d %H:%M:%S' if date else '%H:%M:%S')


def remaining(seconds: float) -> str:
    return f'{int(seconds) // 60:02d}:{int(seconds) % 60:02d}'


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
        self._page_anim: QPropertyAnimation | None = None

        self.data_root, self.data_dir_notice = resolve_data_dir()
        self.profiles = DeviceProfiles(self.data_root)

        self.setWindowTitle('Office · 智能花盆监测台')
        self.setWindowIcon(icon('leaf', '#204e3d', 32))
        self.resize(1440, 900)
        self.setMinimumSize(1120, 700)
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
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        root.addWidget(right, 1)
        self.build_connection(right_layout)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(22, 16, 22, 14)
        layout.setSpacing(10)

        heading = QHBoxLayout()
        self.title = label('监测总览', 'title')
        heading.addWidget(self.title)
        heading.addStretch()
        self.profile_badge = label('', 'muted')
        heading.addWidget(self.profile_badge)
        self.source_note = label('真实设备 · Office', 'muted')
        heading.addWidget(self.source_note)
        layout.addLayout(heading)

        self.banner = label('尚未连接设备。选择端口后连接，或使用独立演示模式。', 'banner')
        self.banner.setWordWrap(True)
        layout.addWidget(self.banner)

        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        right_layout.addWidget(content, 1)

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

        # O-01: Independent GUI monotonic watchdog timer (250ms). Does NOT rely on Receiver emitting stale.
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
        # Preserve legacy default path if no profile file was explicitly created and legacy file exists,
        # OR use the active profile's isolated database path once profiles exist.
        if self.profiles.file.exists():
            return self.profiles.db_path(demo=False)
        return database_path(False, root=self.data_root)

    def current_profile(self) -> dict:
        return self.profiles.get()

    def build_sidebar(self, root):
        sidebar = QFrame()
        sidebar.setObjectName('sidebar')
        sidebar.setFixedWidth(200)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 16)
        layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(icon('leaf', '#a8d5b8', 32).pixmap(32, 32))
        brand_row.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        brand_col.addWidget(label('Office', 'brand'))
        brand_col.addWidget(label('智能花盆监测台', 'brandSub'))
        brand_row.addLayout(brand_col, 1)
        layout.addLayout(brand_row)
        layout.addSpacing(20)

        self.nav = []
        names = ['监测总览', '数据趋势', '浇水记录', '设备参数', '设备诊断']
        for index, (name, glyph) in enumerate(zip(names, ['overview', 'trend', 'water', 'params', 'diagnostics'])):
            button = QPushButton(name)
            button.setIcon(icon(glyph, '#173d32' if index == 0 else '#bdd4c6'))
            button.setObjectName('nav')
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, page=index: self.navigate(page))
            layout.addWidget(button)
            self.nav.append(button)
        layout.addStretch()

        rail_card = QFrame()
        rail_card.setObjectName('railCard')
        rc = QVBoxLayout(rail_card)
        rc.setContentsMargins(10, 10, 10, 10)
        rc.setSpacing(6)
        self.profile_btn = QPushButton('设备档案管理')
        self.profile_btn.setObjectName('railToggle')
        self.profile_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.profile_btn.clicked.connect(self.open_profile_manager)
        rc.addWidget(self.profile_btn)

        self.storage_btn = QPushButton('数据归档与诊断包')
        self.storage_btn.setObjectName('railToggle')
        self.storage_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.storage_btn.clicked.connect(self.open_data_management)
        rc.addWidget(self.storage_btn)

        self.reduce_motion_btn = QPushButton('减弱动效：关闭')
        self.reduce_motion_btn.setObjectName('railToggle')
        self.reduce_motion_btn.setCheckable(True)
        self.reduce_motion_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reduce_motion_btn.toggled.connect(self.set_reduce_motion)
        rc.addWidget(self.reduce_motion_btn)
        layout.addWidget(rail_card)

        layout.addSpacing(6)
        self.connection_footer = label('本地 SQLite · 默认只读遥测\nV2.1 / Office 协议 0x11', 'brandSub')
        self.connection_footer.setWordWrap(True)
        layout.addWidget(self.connection_footer)
        root.addWidget(sidebar)

    def build_connection(self, parent):
        bar = QFrame()
        bar.setObjectName('connection')
        row = QHBoxLayout(bar)
        row.setContentsMargins(20, 9, 20, 9)
        row.setSpacing(8)
        self.source = QComboBox()
        self.source.addItems(['真实设备', '内置演示', '串口演示'])
        self.source.setAccessibleName('数据来源')
        self.source.currentIndexChanged.connect(self.source_changed)
        row.addWidget(self.source)
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setMinimumWidth(155)
        self.port.setMaximumWidth(205)
        self.port.setAccessibleName('串口端口，可手动输入COM名称')
        row.addWidget(self.port)
        self.baud = QComboBox()
        self.baud.addItems(['2400', '9600', '4800', '19200', '38400', '115200'])
        self.baud.setAccessibleName('串口波特率')
        self.baud.setToolTip('12MHz遥测固件使用2400；11.0592MHz使用9600；HC-05需同步配置')
        row.addWidget(self.baud)
        self.scan_button = QPushButton('扫描')
        self.scan_button.clicked.connect(lambda: self.scan_ports(force=True))
        row.addWidget(self.scan_button)
        self.reconnect = QCheckBox('自动重连')
        self.reconnect.setChecked(True)
        row.addWidget(self.reconnect)
        self.connect_button = QPushButton('连接设备')
        self.connect_button.setObjectName('primary')
        self.connect_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.connect_button.clicked.connect(self.toggle_connection)
        row.addWidget(self.connect_button)
        self.remote_button = QPushButton('蓝牙按键')
        self.remote_button.setAccessibleName('打开 Office 蓝牙实体按键面板')
        self.remote_button.setToolTip('默认只读；核对实体设备与档案后可手动启用。')
        self.remote_button.clicked.connect(self.open_remote_keys)
        row.addWidget(self.remote_button)
        row.addStretch()
        self.freshness_pill = FreshnessPill()
        row.addWidget(self.freshness_pill)
        self.connection_label = label('未连接', 'muted')
        row.addWidget(self.connection_label)
        parent.addWidget(bar)

    def _remote_profile_confirmed(self) -> bool:
        """Reuse the saved, human-confirmed profile; a dialog cannot bind history."""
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
        self.remote_button.setToolTip('蓝牙按键已手动启用；关闭按键面板即恢复只读。' if enabled else '默认只读；打开面板核对设备后手动启用。')
        self.connection_footer.setText(
            ('本地 SQLite · 蓝牙按键已启用' if enabled else '本地 SQLite · 默认只读遥测')
            + '\nV2.1 / Office 协议 0x11'
        )
        return state

    @Slot()
    def open_remote_keys(self):
        if self.remote_dialog is None:
            self.remote_dialog = RemoteKeyDialog(self)
            self.remote_dialog.enabled_changed.connect(self._remote_enable_changed)
            self.remote_dialog.key_pressed.connect(self._remote_key_pressed)
            self.remote_dialog.sync_clock_requested.connect(self._remote_sync_clock)
            self.remote_dialog.finished.connect(self._remote_dialog_closed)
        self._refresh_remote_ui()
        self.remote_dialog.show()
        self.remote_dialog.raise_()
        self.remote_dialog.activateWindow()

    def _remote_dialog_closed(self, _result):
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
        if not accepted:
            self._remote_notice = '设备未接受本次操作；请等待新回执后再操作，不会自动重发。'
        else:
            self._remote_notice = ''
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

    def build_overview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Asymmetric Engineering Hero Metric Strip (preserving self.metrics[0..3] API!)
        metrics = QHBoxLayout()
        metrics.setSpacing(10)

        m_temp = Metric('实时温度', 'DS18B20 · °C')
        m_soil = Metric('土壤原始 ADC', 'ADC0832 · 0–255 原始刻度')
        self.adc_gauge = AdcThresholdGauge()
        m_soil.layout().addWidget(self.adc_gauge)

        m_mode = Metric('工作模式与闹钟', 'DESK / AUTO · Office 专属')
        mode_bottom = QHBoxLayout()
        mode_bottom.setSpacing(8)
        mode_text_col = QVBoxLayout()
        mode_text_col.setSpacing(2)
        # Re-parent value/detail next to AlarmRingWidget inside m_mode cleanly!
        m_mode.layout().removeWidget(m_mode.value)
        m_mode.layout().removeWidget(m_mode.detail)
        mode_text_col.addWidget(m_mode.value)
        mode_text_col.addWidget(m_mode.detail)
        mode_bottom.addLayout(mode_text_col, 1)
        self.alarm_ring = AlarmRingWidget()
        mode_bottom.addWidget(self.alarm_ring, 0, Qt.AlignmentFlag.AlignVCenter)
        m_mode.layout().addLayout(mode_bottom)

        m_pump = Metric('水泵输出状态', '本地控制 · 只读观测')
        self.pump_bar = QProgressBar()
        self.pump_bar.setObjectName('pumpBar')
        self.pump_bar.setRange(0, 100)
        self.pump_bar.setValue(0)
        self.pump_bar.setTextVisible(False)
        m_pump.layout().addWidget(self.pump_bar)

        self.metrics = [m_temp, m_soil, m_mode, m_pump]
        metrics.addWidget(m_temp, 10)
        metrics.addWidget(m_soil, 13)
        metrics.addWidget(m_mode, 13)
        metrics.addWidget(m_pump, 10)
        layout.addLayout(metrics)

        middle = QHBoxLayout()
        middle.setSpacing(10)
        plot_frame, plot_layout = panel()
        plot_header = QHBoxLayout()
        self.overview_chart_title = label('环境变化（实时历史）', 'section')
        plot_header.addWidget(self.overview_chart_title)
        plot_header.addStretch()
        self.range_combo = QComboBox()
        self.range_combo.addItems(['最近30分钟', '最近1小时', '最近6小时'])
        self.range_combo.currentIndexChanged.connect(self.overview_range_changed)
        plot_header.addWidget(self.range_combo)
        plot_layout.addLayout(plot_header)
        self.overview_chart = TrendCharts()
        plot_layout.addWidget(self.overview_chart, 1)
        middle.addWidget(plot_frame, 16)

        # Right Column: Original Dynamic Device Schematic + Compact Hardware State Matrix
        right_col = QFrame()
        right_col.setObjectName('panel')
        right_col.setMinimumWidth(310)
        right_col.setMaximumWidth(395)
        state_layout = QVBoxLayout(right_col)
        state_layout.setContentsMargins(14, 12, 14, 12)
        state_layout.setSpacing(8)
        sch_hdr = QHBoxLayout()
        sch_hdr.addWidget(label('设备实时拓扑与状态', 'section'))
        sch_hdr.addStretch()
        self.schematic_badge = label('离线', 'muted')
        self.schematic_badge.setProperty('pill', True)
        sch_hdr.addWidget(self.schematic_badge)
        state_layout.addLayout(sch_hdr)

        self.device_schematic = DeviceSchematicWidget()
        state_layout.addWidget(self.device_schematic)

        # Compact 2-column state grid so 1366x768 fits schematic + all 9 fields with ZERO overlap!
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self.state_values = {}
        compact_pairs = [
            ('本次浇水剩余', '冷却倒计时'),
            ('本轮 AUTO 次数', 'RTC 时钟'),
            ('24C02 配置', '本地与静音'),
            ('最近有效数据', '数据质量'),
            ('闹钟阶段', None),
        ]
        for row_i, (left_k, right_k) in enumerate(compact_pairs):
            if right_k is not None:
                l_lbl = label(left_k, 'metricDetail')
                l_val = label('—')
                l_val.setStyleSheet('font-size:12px; font-weight:600;')
                l_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(l_lbl, row_i, 0)
                grid.addWidget(l_val, row_i, 1)
                self.state_values[left_k] = l_val

                r_lbl = label(right_k, 'metricDetail')
                r_val = label('—')
                r_val.setStyleSheet('font-size:12px; font-weight:600;')
                r_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(r_lbl, row_i, 2)
                grid.addWidget(r_val, row_i, 3)
                self.state_values[right_k] = r_val
            else:
                l_lbl = label(left_k, 'metricDetail')
                l_val = label('—')
                l_val.setStyleSheet('font-size:12px; font-weight:600;')
                l_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(l_lbl, row_i, 0)
                grid.addWidget(l_val, row_i, 1, 1, 3)
                self.state_values[left_k] = l_val
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self.state_values['链路状态'] = self.state_values['数据质量']
        state_layout.addLayout(grid)
        state_layout.addStretch()
        middle.addWidget(right_col, 9)
        layout.addLayout(middle, 1)

        self.recent_tabs = QTabWidget()
        self.events_table = table(['电脑时间', '事件', '说明'])
        self.recent_water_table = table(['类型', '开始观测', '结束观测', '记录状态'])
        self.recent_tabs.addTab(self.events_table, '最新事件')
        self.recent_tabs.addTab(self.recent_water_table, '最近浇水')
        self.recent_tabs.setMaximumHeight(138)
        layout.addWidget(self.recent_tabs)
        self.pages.addWidget(page)

    @Slot(bool)
    def set_reduce_motion(self, enabled: bool):
        self.reduce_motion = bool(enabled)
        if hasattr(self, 'reduce_motion_btn'):
            self.reduce_motion_btn.setText('减弱动效：已开启' if self.reduce_motion else '减弱动效：关闭')
        for widget in (
            getattr(self, 'device_schematic', None),
            getattr(self, 'adc_gauge', None),
            getattr(self, 'alarm_ring', None),
            getattr(self, 'freshness_pill', None),
        ):
            if widget is not None:
                widget.set_reduce_motion(self.reduce_motion)
        if self.reduce_motion and self._page_anim is not None:
            self._page_anim.stop()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.title.setText(self.nav[index].text())
        for i, button in enumerate(self.nav):
            button.setChecked(i == index)
            button.setIcon(icon(['overview', 'trend', 'water', 'params', 'diagnostics'][i],
                                '#173d32' if i == index else '#bdd4c6'))
        self.nav[index].setFocus(Qt.FocusReason.OtherFocusReason)
        if not self.reduce_motion and self.isVisible():
            current = self.pages.currentWidget()
            if current is not None:
                effect = current.graphicsEffect()
                if not isinstance(effect, QGraphicsOpacityEffect):
                    effect = QGraphicsOpacityEffect(current)
                    current.setGraphicsEffect(effect)
                if self._page_anim is not None:
                    self._page_anim.stop()
                effect.setOpacity(0.82)
                anim = QPropertyAnimation(effect, b'opacity', self)
                anim.setDuration(150)
                anim.setStartValue(0.82)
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
        # O-NEW-11: Do not overwrite port input while user is actively typing or browsing dropdown!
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
        self.port.blockSignals(False)

    def _cancel_active_query(self):
        self.pending_query = None
        if self.query is not None:
            self.query.cancel()

    def _refresh_profile_badge(self):
        if self.demo:
            self.profile_badge.setText('演示环境 · ')
        else:
            p = self.current_profile()
            self.profile_badge.setText(f"档案：{p['name']}  |  ")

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
        self.render_snapshot()
        default_msg = (
            '演示模式：数据由模拟器生成，与真实设备历史分开保存。'
            if self.demo else
            '尚未连接设备。12MHz遥测使用2400bps，11.0592MHz使用9600bps，HC-05须同步配置。'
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
        # Preserve exact 6-positional-arg call for monkeypatch test compatibility.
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
        """O-01: Independent GUI monotonic freshness guard. Expires live UI after >3s even if worker blocks."""
        if not self.latest:
            return
        if self.latest.get('stale', True):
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
        # Track monotonic arrival time independently on GUI thread for O-01 watchdog.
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

        # O-01: Double-check independent monotonic expiry right at render time too.
        if not stale and self.last_valid_mono is not None and (time.monotonic() - self.last_valid_mono) > STALE_SECONDS:
            stale = True
            quality_live = False
            quality_code = 'stale'
            quality_label = 'GUI独立超时：超过3秒未收到新有效数据'

        active = sample is not None and not stale and quality_live and not wrong_product
        self._refresh_remote_ui()

        if hasattr(self, 'overview_chart_title'):
            self.overview_chart_title.setText(
                '环境变化（实时监测中）' if active else '环境变化（仅历史记录 · 当前非实时）'
            )

        stats = state.get('statistics', {})
        frames_now = int(stats.get('frames', 0))
        received_new = active and frames_now > self._last_frame_count
        self._last_frame_count = frames_now

        if active:
            self.metrics[0].value.setText('—' if sample.temperature is None else f'{sample.temperature:.1f} °C')
            self.metrics[0].detail.setText(temp_detail(sample))
            self.metrics[1].value.setText(f'{sample.adc_raw} ADC' if sample.adc_valid else '—')
            self.metrics[1].detail.setText(SOIL[sample.soil] + ' · 未标定含水率')
            self.metrics[2].value.setText('AUTO' if sample.mode else 'DESK')
            self.metrics[2].detail.setText(f'自动养护 · 本轮 {sample.auto_count} 次' if sample.mode else '桌面模式 · 本地操作')
            self.metrics[3].value.setText('运行中' if sample.pump else '已停止')
            self.metrics[3].detail.setText(
                (('自动浇水' if sample.automatic else '手动浇水') + f' · 剩 {sample.pump_left / 100:.1f}s')
                if sample.pump else '仅显示设备状态'
            )
            # Update dynamic telemetry-bound gauges & schematic
            self.adc_gauge.set_reading(
                sample.adc_raw if sample.adc_valid else None,
                sample.dry_limit, sample.wet_limit, sample.high_dry,
            )
            self.alarm_ring.set_state(
                online=True,
                alarm_on=bool(sample.alarm_on),
                phase=sample.alarm_phase,
                alarm_round=sample.alarm_round,
                phase_left=sample.phase_left,
                mute=sample.mute,
            )
            pump_max = max(1, sample.seconds * 100)
            self.pump_bar.setRange(0, pump_max)
            self.pump_bar.setValue(min(pump_max, sample.pump_left) if sample.pump else 0)
            hw_map = {n: lvl for n, _t, lvl in hardware_status(sample)}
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
                mode_label='AUTO' if sample.mode else 'DESK',
                received_new_frame=received_new,
            )
            self.freshness_pill.set_status('live', '演示实时' if self.demo else '实时接收中', live=True)
            self.schematic_badge.setText('泵运行中' if sample.pump else '实时监测')
            severity(self.schematic_badge, 'ok')
            fields = [
                f'{sample.pump_left / 100:.2f} 秒',
                remaining(sample.cooldown),
                str(sample.auto_count),
                RTC[sample.rtc_status],
                EEPROM[sample.nv_status],
                alarm_detail(sample),
                local_ui_detail(sample),
                '演示数据（实时）' if self.demo else (quality_label or '有效数据接收中'),
                clock_text(state.get('received_at')),
            ]
            for name, text in zip(
                ['本次浇水剩余', '冷却倒计时', '本轮 AUTO 次数', 'RTC 时钟', '24C02 配置',
                 '闹钟阶段', '本地与静音', '数据质量', '最近有效数据'],
                fields,
            ):
                self.state_values[name].setText(text)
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
            for name, text, level in hardware_status(sample):
                self.hardware_values[name].setText(text)
                severity(self.hardware_values[name], level)
            if not self.failure_reason:
                self.set_banner(
                    '演示模式运行中 · 模拟数据与真实设备历史隔离。' if self.demo else
                    ('设备数据实时接收中 · 蓝牙按键已手动启用，控制仍由板上按键路径执行。'
                     if self._remote_intent and self._remote_state.get('enabled') else
                     '设备数据实时接收中 · 默认只读监测，可在「蓝牙按键」中核对并启用。'),
                    self.demo,
                )
        else:
            # Exception-first: immediately halt all dynamic telemetry widgets!
            if self._page_anim is not None:
                self._page_anim.stop()
            self.adc_gauge.set_reading(None)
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
            self.schematic_badge.setText(pill_text)
            severity(self.schematic_badge, 'error' if pill_code in ('wrong_product', 'fault', 'stale') else 'warn')
            expired_detail = (
                '产品不匹配（老年人版设备）' if wrong_product else
                '串口积压同步中' if quality_code in ('backlog', 'syncing') else
                '数据已过期' if sample is not None else '等待有效设备数据'
            )
            for metric in self.metrics:
                metric.value.setText('—')
                metric.detail.setText(expired_detail)
            for key in ['本次浇水剩余', '冷却倒计时', '本轮 AUTO 次数', 'RTC 时钟',
                        '24C02 配置', '闹钟阶段', '本地与静音']:
                self.state_values[key].setText('—')
            self.state_values['数据质量'].setText(
                '产品不匹配' if wrong_product else
                quality_label or ('数据过期' if sample else '未取得有效帧')
            )
            self.state_values['最近有效数据'].setText(clock_text(state.get('received_at')))
            for value in self.parameter_values.values():
                value.setText('— · 当前无有效快照')
            for value in self.hardware_values.values():
                value.setText(
                    '检测到老年人版设备，未更新办公版状态' if wrong_product else
                    '数据已过期或积压同步中，无法判断当前状态' if sample else '尚无有效快照'
                )
                severity(value, 'warn')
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
                self.diagnostic_values[name].setText(str(stats.get(key, 0)))
        if '设备计数值 (ticks)' in self.diagnostic_values:
            self.diagnostic_values['设备计数值 (ticks)'].setText(str(sample.ticks) if active else '—')
        self.diagnostic_values['最后有效接收'].setText(clock_text(state.get('received_at'), True))
        if self.failure_reason:
            self.show_terminal_failure()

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
        # O-13: Reject stale results from previous generation or previous source.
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
            # O-NEW-06: Only overview queries update overview's recent tabs!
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
        # O-11: Default save directory is under writable data_root, NEVER EXE install dir!
        default_dir = exports_dir(self.data_root)
        try:
            default_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            default_dir = Path.home()
        prefix = 'office_demo' if self.demo else 'office_device'
        filename, _ = QFileDialog.getSaveFileName(
            self,
            '导出 CSV 数据',
            str(default_dir / f'{prefix}_{export_kind}.csv'),
            'CSV 文件 (*.csv)',
        )
        if not filename:
            return
        self._export_gen += 1
        gen = self._export_gen
        profile = self.current_profile()
        self.export_query = HistoryQuery(
            self.current_db_path(),
            self.demo,
            start,
            end,
            export=filename,
            parent=self,
            generation=gen,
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
        # O-NEW-13: Separate export error from history query error.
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
            # O-08: Always reset COM field when switching to a profile with an empty endpoint!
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

    def build_trends(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        controls = QHBoxLayout()
        self.from_time = QDateTimeEdit(QDateTime.currentDateTime().addSecs(-3600))
        self.to_time = QDateTimeEdit(QDateTime.currentDateTime())
        for field in (self.from_time, self.to_time):
            field.setCalendarPopup(True)
            field.setDisplayFormat('yyyy-MM-dd HH:mm')
            field.setMinimumWidth(182)
        controls.addWidget(label('从'))
        controls.addWidget(self.from_time)
        controls.addWidget(label('至'))
        controls.addWidget(self.to_time)
        query = QPushButton('查询历史')
        query.clicked.connect(self.query_trends)
        controls.addWidget(query)
        self.export_kind_combo = QComboBox()
        self.export_kind_combo.addItem('原始采样', 'samples')
        self.export_kind_combo.addItem('浇水记录', 'watering')
        self.export_kind_combo.addItem('异常事件', 'events')
        self.export_kind_combo.addItem('通信记录', 'comm_logs')
        controls.addWidget(self.export_kind_combo)
        self.export_button = QPushButton('导出 CSV')
        self.export_button.clicked.connect(self.export_csv)
        controls.addWidget(self.export_button)
        self.cancel_export_button = QPushButton('取消导出')
        self.cancel_export_button.setEnabled(False)
        self.cancel_export_button.clicked.connect(self.cancel_export)
        controls.addWidget(self.cancel_export_button)
        controls.addStretch()
        layout.addLayout(controls)
        shortcuts = QHBoxLayout()
        for title, seconds in [('30分钟', 1800), ('1小时', 3600), ('6小时', 21600), ('24小时', 86400)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, span=seconds: self.set_trend_range(span))
            shortcuts.addWidget(button)
        shortcuts.addStretch()
        shortcuts.addWidget(label('竖虚线：浇水 / 故障 / 通信事件', 'muted'))
        layout.addLayout(shortcuts)
        frame, content = panel()
        self.history_chart = TrendCharts()
        content.addWidget(self.history_chart)
        layout.addWidget(frame, 1)
        self.query_note = label('按电脑接收时间查询；设备时间单独保留。', 'muted')
        layout.addWidget(self.query_note)
        self.pages.addWidget(page)

    def build_watering(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        note = label('以下为电脑观察到的浇水事件。1秒快照不能还原精确启停时间；断线或时间跳变期间的事件标记为不完整。', 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        bar = QHBoxLayout()
        self.water_range = label('显示当前趋势查询区间的记录', 'muted')
        bar.addWidget(self.water_range, 1)
        self.water_prev_btn = QPushButton('上一页')
        self.water_prev_btn.setEnabled(False)
        self.water_prev_btn.clicked.connect(self._water_prev_page)
        self.water_next_btn = QPushButton('下一页')
        self.water_next_btn.setEnabled(False)
        self.water_next_btn.clicked.connect(self._water_next_page)
        bar.addWidget(self.water_prev_btn)
        bar.addWidget(self.water_next_btn)
        layout.addLayout(bar)
        self.water_table = table(['类型', '开始观测', '结束观测', '观测持续(s)', '温度(°C)', 'ADC', '完整性', '备注'])
        layout.addWidget(self.water_table, 1)
        self.pages.addWidget(page)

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

        # Ordered keys MUST match parameters list order in render_snapshot()!
        self.parameter_values = {}
        groups = [
            ('浇水与冷却控制', ['浇水时长', '浇水间隔']),
            ('土壤 ADC0832 阈值与极性', ['干燥阈值', '湿润阈值', 'ADC方向']),
            ('Office 专属本地闹钟（DS1302）', ['闹钟开关', '闹钟时间', '闹钟当前状态']),
            ('本地界面与时钟快照', ['本地界面与静音', '设备RTC时间']),
        ]
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(12)
        for idx, (g_title, keys) in enumerate(groups):
            card = QFrame()
            card.setObjectName('paramCard')
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 14, 16, 14)
            cl.setSpacing(10)
            cl.addWidget(label(g_title, 'section'))
            inner = QGridLayout()
            inner.setVerticalSpacing(10)
            inner.setHorizontalSpacing(14)
            for row_i, name in enumerate(keys):
                inner.addWidget(label(name, 'muted'), row_i, 0)
                value = label('—')
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                value.setWordWrap(True)
                inner.addWidget(value, row_i, 1)
                self.parameter_values[name] = value
            inner.setColumnStretch(1, 1)
            cl.addLayout(inner)
            cl.addStretch()
            cards_grid.addWidget(card, idx // 2, idx % 2)
        layout.addLayout(cards_grid)

        note = label(
            '说明：Office 支持 24C02 EEPROM 参数掉电保存与 DS1302 时钟。上位机仅单向读取遥测帧，绝不向串口写入任何控制或参数命令。',
            'muted',
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        self.pages.addWidget(page)

    def build_diagnostics(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(12)
        frame, hardware = panel('板载硬件健康诊断')
        self.hardware_values = {}
        for name, sub in [
            ('DS18B20', '单总线温度传感器'),
            ('ADC0832 · CH0', '8 位土壤模拟采集'),
            ('DS1302', '实时时钟芯片（Office 专属）'),
            ('24C02', 'EEPROM 参数持久存储（Office 专属）'),
        ]:
            tile = QFrame()
            tile.setObjectName('subTile')
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(12, 9, 12, 9)
            tl.setSpacing(3)
            top = QHBoxLayout()
            top.addWidget(label(name, 'section'))
            top.addStretch()
            top.addWidget(label(sub, 'muted'))
            tl.addLayout(top)
            value = label('尚无有效数据')
            value.setWordWrap(True)
            tl.addWidget(value)
            self.hardware_values[name] = value
            hardware.addWidget(tile)
        hardware.addStretch()
        row.addWidget(frame, 1)

        frame, communication = panel('通信帧与数据完整性统计')
        grid = QGridLayout()
        grid.setVerticalSpacing(9)
        self.diagnostic_values = {}
        diag_names = [
            '连接状态', '有效帧', 'CRC错误', '帧头错误', '字段错误', '噪声字节',
            '估计丢帧', '序号跳变', '重复帧', '拒绝来源帧', '产品不匹配帧',
            '设备计数值 (ticks)', '最后有效接收',
        ]
        for index, name in enumerate(diag_names):
            grid.addWidget(label(name, 'muted'), index, 0)
            value = label('—')
            value.setWordWrap(True)
            grid.addWidget(value, index, 1)
            self.diagnostic_values[name] = value
        communication.addLayout(grid)
        communication.addStretch()
        btn_diag = QPushButton('打开数据归档与离线诊断包 (.zip)')
        btn_diag.setObjectName('subtleBtn')
        btn_diag.clicked.connect(self.open_data_management)
        communication.addWidget(btn_diag)
        row.addWidget(frame, 1)
        layout.addLayout(row, 1)
        note = label(
            '12MHz 遥测配置为 2400bps，11.0592MHz 为 9600bps；HC-05 模块须离板同步配置。烧录时隔离蓝牙 TX。'
            'RTC 初始化与默认 EEPROM 配置不等同于器件故障。',
            'muted',
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.pages.addWidget(page)
