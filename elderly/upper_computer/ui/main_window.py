"""CareBloom main window: clean lifecycle, scenario_gen isolation, fault banner recovery & accessibility (E-05, E-09..E-13, C-04..C-06)."""
from datetime import datetime
import logging
from pathlib import Path
import time
import uuid

from PySide6.QtCore import QDateTime, QLockFile, QSize, QTimer, Qt, Slot
from PySide6.QtWidgets import (
    QComboBox, QDateTimeEdit, QFileDialog, QGridLayout, QHBoxLayout,
    QLabel, QMainWindow, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from app.paths import Profiles, database_path
from communication.history import HistoryJob
from communication.worker import Receiver
from database.store import Page, Store
from services.continuity import Quality
from services.monitor import View
from services.remote import RemoteSession
from tools.simulator import SCENARIOS
from ui.components import app_icon, button, icon_pixmap, label, local_time
from ui.connection import ConnectionDialog
from ui.dialogs import DataManagementDialog
from ui.pages import CarePage, HelpPage, HomePage, RemindersPage
from ui.remote_panel import RemotePanel
from ui.theme import STYLESHEET

LOGGER = logging.getLogger("smart_planter.elderly.ui")
APP_BASE_TITLE = "安心养护｜CareBloom — Elderly Plant Care"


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
        # C-04: Never silently create a real device profile when launching in pure Demo mode!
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

        self.setWindowTitle(APP_BASE_TITLE + (" · 演示模式" if demo else ""))
        self.setWindowIcon(app_icon())
        self.setMinimumSize(640, 380)
        self.resize(1366, 768)
        self.setStyleSheet(STYLESHEET)

        shell = QWidget()
        shell.setObjectName("shell")
        self._shell_layout = QVBoxLayout(shell)
        layout = self._shell_layout
        layout.setContentsMargins(24, 18, 24, 16)
        layout.setSpacing(14)
        self.setCentralWidget(shell)

        self.header_layout = QGridLayout()
        self.header_layout.setHorizontalSpacing(14)
        self.header_layout.setVerticalSpacing(8)

        self.brand_widget = QWidget()
        brand_row = QHBoxLayout(self.brand_widget)
        brand_row.setContentsMargins(0, 0, 0, 0)
        brand_row.setSpacing(12)
        brand_icon = QLabel()
        brand_icon.setFixedSize(46, 46)
        brand_icon.setPixmap(icon_pixmap("leaf", color="#356349", size=46))
        brand_row.addWidget(brand_icon, 0, Qt.AlignVCenter)
        brand = QVBoxLayout()
        brand.setSpacing(1)
        b_title = label("安心养护", "brand")
        b_title.setWordWrap(False)
        b_sub = label("CareBloom · 智能花盆老年人版", "secondary")
        b_sub.setWordWrap(False)
        brand.addWidget(b_title)
        brand.addWidget(b_sub)
        brand_row.addLayout(brand, 1)

        self.connection_text = label("尚未连接设备", "secondary")
        self.header_actions = QWidget()
        act_row = QHBoxLayout(self.header_actions)
        act_row.setContentsMargins(0, 0, 0, 0)
        act_row.setSpacing(10)
        self.reduce_motion = False
        self.motion_button = button("柔和动效")
        self.motion_button.setCheckable(True)
        self.motion_button.setAccessibleName("切换柔和动效或静止显示")
        self.motion_button.toggled.connect(self.set_reduce_motion)
        self.demo_button = button("返回真实设备" if demo else "体验演示")
        self.demo_button.clicked.connect(self._toggle_source)
        self.connect_button = button("开始演示" if demo else "连接设备", primary=True)
        self.connect_button.clicked.connect(self._connect_clicked)
        act_row.addWidget(self.motion_button)
        act_row.addWidget(self.demo_button)
        act_row.addWidget(self.connect_button)
        layout.addLayout(self.header_layout)

        self.demo_bar = QWidget()
        demo_layout = QHBoxLayout(self.demo_bar)
        demo_layout.setContentsMargins(0, 0, 0, 0)
        demo_badge = label("演示数据 · 非真实设备", "demo")
        demo_badge.setMinimumWidth(260)
        demo_layout.addWidget(demo_badge)
        self.scene_combo = QComboBox()
        for key, name in SCENARIOS.items():
            self.scene_combo.addItem(name, key)
        self.scene_combo.setCurrentIndex(max(0, self.scene_combo.findData(scenario)))
        self.scene_combo.setAccessibleName("演示预置场景")
        self.scene_combo.currentIndexChanged.connect(self._scene_changed)
        demo_layout.addWidget(self.scene_combo, 1)
        self.demo_bar.setVisible(demo)
        layout.addWidget(self.demo_bar)

        self.nav_layout = QGridLayout()
        self.nav_layout.setSpacing(12)
        self._nav_titles = ("安心首页", "今日养护", "提醒记录", "使用帮助")
        self.nav_buttons = []
        for i, text in enumerate(self._nav_titles):
            nav = button(text)
            nav.setCheckable(True)
            nav.setAccessibleName(f"切换到{text}页面")
            nav.clicked.connect(lambda checked=False, index=i: self.navigate(index))
            self.nav_buttons.append(nav)
        layout.addLayout(self.nav_layout)

        self.banner = label("", "demo")
        self.banner.hide()
        layout.addWidget(self.banner)
        if self.profiles.recovery_notice:
            self.banner.setText(self.profiles.recovery_notice)
            self.banner.show()

        self.filter_bar = QWidget()
        filters = QGridLayout(self.filter_bar)
        filters.setContentsMargins(0, 0, 0, 0)
        filters.addWidget(label("记录区间"), 0, 0)
        self.range_combo = QComboBox()
        self.range_combo.setAccessibleName("历史记录时间区间")
        for text, hours in (("今天", 0), ("近1小时", 1), ("近6小时", 6), ("近24小时", 24), ("自定义", -1)):
            self.range_combo.addItem(text, hours)
        self.range_combo.currentIndexChanged.connect(self._range_changed)
        filters.addWidget(self.range_combo, 0, 1, 1, 2)
        self.start_edit, self.end_edit = QDateTimeEdit(), QDateTimeEdit()
        self.start_edit.setAccessibleName("开始时间")
        self.end_edit.setAccessibleName("结束时间")
        for edit in (self.start_edit, self.end_edit):
            edit.setDisplayFormat("yyyy-MM-dd HH:mm")
            edit.setCalendarPopup(True)
            edit.hide()
        filters.addWidget(self.start_edit, 1, 0, 1, 2)
        filters.addWidget(self.end_edit, 1, 2, 1, 2)
        self.query_button = button("查询 / 刷新")
        self.query_button.clicked.connect(self._reset_query)
        filters.addWidget(self.query_button, 0, 3)
        filters.setColumnStretch(1, 1)
        filters.setColumnStretch(2, 1)
        self.filter_bar.hide()
        layout.addWidget(self.filter_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        canvas = QWidget()
        canvas.setObjectName("canvas")
        content = QVBoxLayout(canvas)
        content.setContentsMargins(0, 0, 8, 8)
        self.pages = CurrentStack()
        self.pages.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.home, self.care_page, self.reminders_page, self.help_page = HomePage(), CarePage(), RemindersPage(), HelpPage()
        self.remote_panel = RemotePanel()
        self.remote_panel.enable_requested.connect(self._remote_enable)
        self.remote_panel.key_requested.connect(self._remote_key)
        self.care_page.layout().insertWidget(0, self.remote_panel)
        self.remote_shortcut = button('蓝牙按键与设置 →')
        self.remote_shortcut.clicked.connect(lambda: self.navigate(1))
        self.home.layout().insertWidget(1, self.remote_shortcut)
        for page in (self.home, self.care_page, self.reminders_page, self.help_page):
            self.pages.addWidget(page)
        content.addWidget(self.pages)
        content.addStretch(1)
        self.scroll.setWidget(canvas)
        layout.addWidget(self.scroll, 1)

        self.footer = label("本地保存 · 今日养护中可使用蓝牙按键 · 设备保护持续有效", "secondary")
        layout.addWidget(self.footer)

        self.help_page.export_button.clicked.connect(self._export)
        self.help_page.export_cancel.clicked.connect(self._cancel_export)
        self.help_page.data_button.clicked.connect(self._open_data_management)
        self.care_page.pager.previous.clicked.connect(lambda: self._turn_page("watering", False))
        self.care_page.pager.next.clicked.connect(lambda: self._turn_page("watering", True))
        self.reminders_page.pager.previous.clicked.connect(lambda: self._turn_page("reminders", False))
        self.reminders_page.pager.next.clicked.connect(lambda: self._turn_page("reminders", True))
        self.start_edit.setDateTime(QDateTime.currentDateTime().addSecs(-3600))
        self.end_edit.setDateTime(QDateTime.currentDateTime())

        # E-13: Explicit keyboard Tab order for predictable elder-friendly navigation.
        self.setTabOrder(self.demo_button, self.connect_button)
        self.setTabOrder(self.connect_button, self.scene_combo)
        self.setTabOrder(self.scene_combo, self.nav_buttons[0])
        for idx in range(len(self.nav_buttons) - 1):
            self.setTabOrder(self.nav_buttons[idx], self.nav_buttons[idx + 1])
        self.setTabOrder(self.nav_buttons[-1], self.range_combo)
        self.setTabOrder(self.range_combo, self.query_button)

        self._place_header()
        self._place_navigation()
        self.navigate(0)
        self.show_snapshot(None)
        self.connect_button.setFocus(Qt.OtherFocusReason)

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

    def _try_startup_crash_recovery(self):
        """E-01: Non-blocking startup recovery when reopening after an abrupt exit (only if writer lock is free)."""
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

    def _place_header(self):
        narrow = self.width() < 960
        compact_h = self.height() < 480
        if hasattr(self, "_shell_layout"):
            self._shell_layout.setContentsMargins(14 if compact_h else 24, 8 if compact_h else 18, 14 if compact_h else 24, 8 if compact_h else 16)
            self._shell_layout.setSpacing(6 if compact_h else 14)
        self.brand_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.header_actions.setSizePolicy(QSizePolicy.Expanding if narrow else QSizePolicy.Fixed, QSizePolicy.Fixed)
        for btn in (self.motion_button, self.demo_button, self.connect_button):
            btn.setMinimumHeight(40 if compact_h else 52)
        for nav in getattr(self, "nav_buttons", ()):
            nav.setMinimumHeight(40 if compact_h else 52)
        for w in (self.brand_widget, self.connection_text, self.header_actions):
            self.header_layout.removeWidget(w)
        self.brand_widget.setVisible(not compact_h)
        self.connection_text.setVisible(not compact_h)
        if compact_h:
            # Keep the source indicator, navigation and scrollable controls
            # usable in a 200% DPI work area; identity remains in window title.
            self.header_layout.addWidget(self.header_actions, 0, 0, 1, 2)
            self.header_layout.setColumnStretch(0, 1)
            self.header_layout.setColumnStretch(1, 1)
            self.header_layout.setColumnStretch(2, 0)
        elif narrow:
            self.header_layout.addWidget(self.brand_widget, 0, 0)
            self.header_layout.addWidget(self.connection_text, 0, 1, Qt.AlignRight | Qt.AlignVCenter)
            self.header_layout.addWidget(self.header_actions, 1, 0, 1, 2)
            self.header_layout.setColumnStretch(0, 1)
            self.header_layout.setColumnStretch(1, 1)
            self.header_layout.setColumnStretch(2, 0)
        else:
            self.header_layout.addWidget(self.brand_widget, 0, 0)
            self.header_layout.addWidget(self.connection_text, 0, 1, Qt.AlignCenter)
            self.header_layout.addWidget(self.header_actions, 0, 2, Qt.AlignRight | Qt.AlignVCenter)
            self.header_layout.setColumnStretch(0, 1)
            self.header_layout.setColumnStretch(1, 1)
            self.header_layout.setColumnStretch(2, 0)

    def _place_navigation(self):
        columns = 2 if self.width() < 1000 else 4
        for column in range(4):
            self.nav_layout.setColumnStretch(column, 1 if column < columns else 0)
        for i, nav in enumerate(self.nav_buttons):
            self.nav_layout.addWidget(nav, i // columns, i % columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "header_layout"):
            self._place_header()
        if hasattr(self, "nav_layout"):
            self._place_navigation()

    @Slot(bool)
    def set_reduce_motion(self, enabled: bool):
        self.reduce_motion = bool(enabled)
        self.motion_button.setText("静止显示" if self.reduce_motion else "柔和动效")
        self.home.set_reduce_motion(self.reduce_motion)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav_buttons):
            active = (i == index)
            nav.setChecked(active)
            # Non-color visual selection marker alongside dark border & fill (E-13)
            nav.setText(("● " + self._nav_titles[i]) if active else self._nav_titles[i])
        self.filter_bar.setVisible(index in (1, 2))
        self.scroll.verticalScrollBar().setValue(0)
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
        custom = self.range_combo.currentData() == -1
        self.start_edit.setVisible(custom)
        self.end_edit.setVisible(custom)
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
        self.remote.transport_reset('设备来源已切换，蓝牙按键已关闭')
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
        self.home.latest.setText("此来源尚未收到可确认的设备事件。")
        self.care_page.watering.set_rows([])
        self.reminders_page.rows.set_rows([])
        self.care_page.count.setText("此来源今日尚无已确认的完整记录。")
        self.care_page.coverage.setText("监测覆盖：尚无记录")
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
            self.demo_button.setText("返回真实设备" if self.demo else "体验演示")
            self.connect_button.setText("开始演示" if self.demo else "连接设备")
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
        self.connect_button.setText("断开连接")
        self.connect_button.setEnabled(True)
        self.demo_button.setEnabled(True)
        self.receiver.start()

    @Slot()
    def _scene_changed(self):
        self.scenario = self.scene_combo.currentData()
        if self.demo:
            # E-12: Increment scenario_gen so any in-flight signal from the previous scenario is dropped!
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
        self.connect_button.setText("开始演示" if self.demo else "连接设备")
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
        # E-09: Auto-clear transient communication/wrong-product banner once fresh live Elderly data arrives!
        if online and self._connection_fault_key is not None:
            self._connection_fault_key = None
            self.banner.hide()
        profile_name = "演示花盆" if self.demo else (self.profile["name"] if self.profile else "未命名花盆")
        self.home.set_snapshot(view, online)
        self.care_page.set_snapshot(view, online)
        self.help_page.set_details(view, self.statistics, self.root, profile_name, self.profile_id, self.demo)
        if view and (online or self._connection_fault_key is None):
            self.connection_text.setText(
                ("演示 · " if self.demo else "")
                + (view.quality.label if online or not view.quality.live else "数据已过期，当前状态未知")
            )
        self.pages.updateGeometry()
        self.remote_panel.set_state(self.remote.snapshot())

    def _remote_enable(self, enabled):
        self.remote.set_enabled(enabled)
        self.remote_panel.set_state(self.remote.snapshot())

    def _remote_key(self, key, context):
        self.remote.enqueue_key(key, context)
        self.remote_panel.set_state(self.remote.snapshot())

    def _tick(self):
        self.remote_panel.set_state(self.remote.snapshot())
        if self._closing:
            running = (self.receiver and self.receiver.isRunning()) or any(j.isRunning() for j in self.jobs)
            timed_out = self._close_started_mono is not None and (time.monotonic() - self._close_started_mono > 4.0)
            if not running or timed_out:
                if timed_out:
                    LOGGER.warning("Close safeguard elapsed with lingering background job; finalizing exit.")
                self.watchdog.stop()
                self.close()
            return
        # Independent GUI deadline: a blocked SQL/receiver thread cannot keep a
        # green conclusion alive by delaying its queued signal.
        if self.view and self.view.received_mono is not None and time.monotonic() - self.view.received_mono > 3:
            self.show_snapshot(self.view)
        # E-NEW-09: Only pause auto-refresh when the currently visible list is browsed past page 1!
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
                # Read-only safeguard (E-01): when offline, never show crash-stranded active=1 as confirmed!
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
            pager = page_widget.pager
            pager.previous.setEnabled(len(self._cursors[kind]) > 1)
            pager.next.setEnabled(page.has_more)
            pager.info.setText(
                f"第{len(self._cursors[kind])}页 · {len(page.rows)}条" + (" · 还有更多" if page.has_more else " · 已到末页")
            )
        if "series" in result:
            chart_events = result.get("chart_events", result["events"].rows)
            self.care_page.chart.show_series(
                result["series"],
                parameters=self.view.parameters if self.view else None,
                events=chart_events,
            )
            if "today_stats" in result:
                self.care_page.set_today_stats(result["today_stats"])
            else:
                self.care_page.count.setText(
                    f"本软件今日收到并可完整配对的浇水：{result['today_count']}次（接收日期统计）。"
                )
            first, last, count = result["coverage"]
            self.care_page.coverage.setText(
                f"此档案保存{count:,}条采样；最早{local_time(first)}，最近{local_time(last)}。期间仍可能有断线或缺失。"
            )
            if result.get("latest_today"):
                e = result["latest_today"][0]
                self.home.latest.setText(f"{local_time(e['utc'])} 收到：{e['title']}")
            else:
                self.home.latest.setText("今天已监测期间尚未收到可确认的设备事件。")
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
        # E-NEW-09: Validate time range BEFORE mutating cursor stack!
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
