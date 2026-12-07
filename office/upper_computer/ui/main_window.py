from __future__ import annotations

from datetime import datetime
from pathlib import Path
import time

from PySide6.QtCore import QDateTime, QTimer, Qt, Slot
from PySide6.QtWidgets import (QMainWindow, QWidget, QFrame, QLabel, QPushButton, QComboBox,
                              QCheckBox, QDateTimeEdit, QFileDialog, QGridLayout, QHBoxLayout,
                              QVBoxLayout, QStackedWidget, QTabWidget, QScrollArea, QSizePolicy)

from app.paths import database_path, application_dir
from communication.worker import Receiver, HistoryQuery, available_ports
from services.diagnostics import TEMPERATURE, SOIL, RTC, EEPROM, ALARM, hardware_status
from charts.widget import TrendCharts
from ui.components import label, panel, Metric, table, fill_table, severity
from ui.theme import STYLESHEET, icon


def clock_text(at: float | None, date: bool = False) -> str:
    if at is None:
        return '未知'
    return datetime.fromtimestamp(at).strftime('%m-%d %H:%M:%S' if date else '%H:%M:%S')


def remaining(seconds: float) -> str:
    return f'{int(seconds) // 60:02d}:{int(seconds) % 60:02d}'


class MainWindow(QMainWindow):
    def __init__(self, demo: bool = False):
        super().__init__()
        self.demo = demo
        self.closing = False
        self.failure_reason = None
        self.last_link_error = None
        self.user_stopped = False
        self.receiver = None
        self.query = None
        self.pending_query = None
        self.export_query = None
        self.latest = None
        self.transport = 'stopped'
        self.overview_minutes = 30
        self.reset_charts = True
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
        self.history_timer = QTimer(self)
        self.history_timer.timeout.connect(self.periodic_history)
        self.history_timer.start(3000)
        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self.scan_ports)
        self.scan_timer.start(5000)
        if demo:
            QTimer.singleShot(150, self.toggle_connection)

    def build_sidebar(self, root):
        sidebar = QFrame()
        sidebar.setObjectName('sidebar')
        sidebar.setFixedWidth(184)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 26, 16, 18)
        logo = QLabel()
        logo.setPixmap(icon('leaf', '#e0eddc', 38).pixmap(38, 38))
        layout.addWidget(logo)
        layout.addSpacing(6)
        layout.addWidget(label('Office', 'brand'))
        layout.addWidget(label('智能花盆监测台', 'brandSub'))
        layout.addSpacing(27)
        self.nav = []
        names = ['监测总览', '数据趋势', '浇水记录', '设备参数', '设备诊断']
        for index, (name, glyph) in enumerate(zip(names, ['overview', 'trend', 'water', 'params', 'diagnostics'])):
            button = QPushButton(name)
            button.setIcon(icon(glyph, '#204e3d' if index == 0 else '#c5dccd'))
            button.setObjectName('nav')
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.clicked.connect(lambda checked=False, page=index: self.navigate(page))
            layout.addWidget(button)
            self.nav.append(button)
        layout.addStretch()
        footer = label('本地历史 · 只读遥测\n上位机 1.0 / Office 协议 1', 'brandSub')
        footer.setWordWrap(True)
        layout.addWidget(footer)
        root.addWidget(sidebar)

    def build_connection(self, parent):
        bar = QFrame()
        bar.setObjectName('connection')
        row = QHBoxLayout(bar)
        row.setContentsMargins(22, 10, 22, 10)
        row.setSpacing(9)
        self.source = QComboBox()
        self.source.addItems(['真实设备', '内置演示', '串口演示'])
        self.source.setAccessibleName('数据来源')
        self.source.currentIndexChanged.connect(self.source_changed)
        row.addWidget(self.source)
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setMinimumWidth(160)
        self.port.setMaximumWidth(205)
        self.port.setAccessibleName('串口端口，可手动输入COM名称')
        row.addWidget(self.port)
        self.baud = QComboBox()
        self.baud.addItems(['2400', '9600', '4800', '19200', '38400', '115200'])
        self.baud.setAccessibleName('串口波特率')
        self.baud.setToolTip('12MHz遥测固件使用2400；HC-05需同步配置')
        row.addWidget(self.baud)
        scan = QPushButton('扫描')
        scan.clicked.connect(self.scan_ports)
        row.addWidget(scan)
        self.reconnect = QCheckBox('自动重连')
        self.reconnect.setChecked(True)
        row.addWidget(self.reconnect)
        self.connect_button = QPushButton('连接设备')
        self.connect_button.setObjectName('primary')
        self.connect_button.clicked.connect(self.toggle_connection)
        row.addWidget(self.connect_button)
        row.addStretch()
        self.connection_label = label('未连接', 'muted')
        row.addWidget(self.connection_label)
        parent.addWidget(bar)

    def build_overview(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        metrics = QHBoxLayout()
        self.metrics = [Metric('实时温度', 'DS18B20 · °C'), Metric('土壤状态', 'ADC0832 · 原始ADC'),
                        Metric('工作模式', 'DESK / AUTO'), Metric('水泵状态', '本地控制 · 仅监测')]
        for metric in self.metrics:
            metrics.addWidget(metric, 1)
        layout.addLayout(metrics)
        middle = QHBoxLayout()
        plot_frame, plot_layout = panel()
        plot_header = QHBoxLayout()
        plot_header.addWidget(label('环境变化', 'section'))
        plot_header.addStretch()
        self.range_combo = QComboBox()
        self.range_combo.addItems(['最近30分钟', '最近1小时', '最近6小时'])
        self.range_combo.currentIndexChanged.connect(self.overview_range_changed)
        plot_header.addWidget(self.range_combo)
        plot_layout.addLayout(plot_header)
        self.overview_chart = TrendCharts()
        plot_layout.addWidget(self.overview_chart, 1)
        middle.addWidget(plot_frame, 3)
        state_frame, state_layout = panel('设备状态')
        state_frame.setMinimumWidth(265)
        state_frame.setMaximumWidth(350)
        grid = QGridLayout()
        grid.setVerticalSpacing(13)
        self.state_values = {}
        for index, name in enumerate(['本次浇水剩余', '冷却倒计时', '本轮 AUTO 次数', 'RTC 时钟', '24C02 配置', '闹钟阶段', '链路状态', '最近有效数据']):
            grid.addWidget(label(name, 'muted'), index, 0)
            value = label('—')
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value.setWordWrap(True)
            grid.addWidget(value, index, 1)
            self.state_values[name] = value
        state_layout.addLayout(grid)
        state_layout.addStretch()
        middle.addWidget(state_frame, 1)
        layout.addLayout(middle, 1)
        self.recent_tabs = QTabWidget()
        self.events_table = table(['电脑时间', '事件', '说明'])
        self.recent_water_table = table(['类型', '开始观测', '结束观测', '记录状态'])
        self.recent_tabs.addTab(self.events_table, '最新事件')
        self.recent_tabs.addTab(self.recent_water_table, '最近浇水')
        self.recent_tabs.setMaximumHeight(145)
        layout.addWidget(self.recent_tabs)
        self.pages.addWidget(page)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.title.setText(self.nav[index].text())
        for i, button in enumerate(self.nav):
            button.setChecked(i == index)
            button.setIcon(icon(['overview', 'trend', 'water', 'params', 'diagnostics'][i], '#204e3d' if i == index else '#c5dccd'))
        if index == 1:
            self.query_trends()
        elif index == 2:
            self.start_query('trend')

    @Slot()
    def scan_ports(self):
        if self.receiver is not None:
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

    @Slot()
    def source_changed(self):
        if not hasattr(self, 'pages') or self.receiver is not None:
            return
        self.demo = self.source.currentIndex() != 0
        builtin = self.source.currentIndex() == 1
        self.port.setEnabled(not builtin)
        self.baud.setEnabled(not builtin)
        self.reconnect.setEnabled(not builtin)
        self.connect_button.setText('开始演示' if builtin else '连接演示串口' if self.demo else '连接设备')
        self.source_note.setText('演示数据 · 独立历史库' if self.demo else '真实设备 · Office')
        self.latest = None
        self.reset_charts = True
        self.failure_reason = self.last_link_error = None
        self.render_snapshot()
        self.set_banner('演示模式：数据由模拟器生成，与真实设备历史分开保存。' if self.demo else
                        '尚未连接设备。12MHz遥测使用2400bps，HC-05须同步配置。', self.demo)
        self.statusBar().showMessage('本地数据库：' + str(database_path(self.demo)))
        if hasattr(self, 'history_chart'):
            now = time.time()
            self.overview_chart.update_data([], [], now - self.overview_minutes * 60, now, True)
            self.history_chart.update_data([], [], self.from_time.dateTime().toSecsSinceEpoch(), self.to_time.dateTime().toSecsSinceEpoch(), True)
            for widget in (self.events_table, self.recent_water_table, self.water_table):
                fill_table(widget, [])
            self.query_note.setText('正在加载所选来源的历史；没有沿用上一来源数据。')
            self.water_range.setText('正在加载所选来源的浇水记录。')
            if self.pages.currentIndex() in (1, 2):
                self.start_query('trend')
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
        self.failure_reason = self.last_link_error = None
        self.user_stopped = False
        self.receiver = Receiver(database_path(self.demo), self.demo, port, int(self.baud.currentText()),
                                 self.reconnect.isChecked(), self)
        self.receiver.snapshot.connect(self.on_snapshot)
        self.receiver.state.connect(self.on_state)
        self.receiver.failure.connect(self.on_failure)
        self.receiver.finished.connect(self.receiver_finished)
        for control in (self.source, self.port, self.baud, self.reconnect):
            control.setEnabled(False)
        self.connect_button.setText('停止监测')
        self.receiver.start()

    @Slot(str, str)
    def on_state(self, state, message):
        self.transport = state
        if state == 'disconnected':
            self.last_link_error = message
        elif state == 'connected':
            self.last_link_error = None
        elif state == 'stopped' and not self.user_stopped and self.last_link_error and not self.failure_reason:
            self.failure_reason = self.last_link_error
        self.connection_label.setText({'connecting': '正在连接', 'connected': '串口已打开',
                                       'disconnected': '等待重连', 'demo': '演示运行中', 'stopped': '已停止'}.get(state, state))
        if state in ('disconnected', 'stopped') and self.latest:
            self.latest['stale'] = True
            self.render_snapshot()
        self.statusBar().showMessage(message + '    |    ' + str(database_path(self.demo)))
        if state in ('connecting', 'disconnected'):
            self.set_banner(message, True)
        if self.failure_reason:
            self.show_terminal_failure()

    @Slot(str)
    def on_failure(self, message):
        self.failure_reason = message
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
        worker = self.receiver
        self.receiver = None
        self.connect_button.setEnabled(True)
        self.source.setEnabled(True)
        builtin = self.source.currentIndex() == 1
        self.port.setEnabled(not builtin)
        self.baud.setEnabled(not builtin)
        self.reconnect.setEnabled(not builtin)
        self.connect_button.setText('开始演示' if builtin else '连接演示串口' if self.demo else '连接设备')
        if self.latest:
            self.latest['stale'] = True
        self.render_snapshot()
        if self.failure_reason:
            self.show_terminal_failure()
        else:
            self.set_banner('监测已停止。已有历史可在对应来源下查询；实时指标已失效。', self.demo)
        self.refresh_history()
        worker.deleteLater()

    @Slot(object)
    def on_snapshot(self, payload):
        if payload['demo'] != self.demo:
            return
        self.latest = payload
        self.render_snapshot()

    def render_snapshot(self):
        if not hasattr(self, 'metrics') or not hasattr(self, 'diagnostic_values'):
            return
        state = self.latest or {}
        sample = state.get('sample')
        stale = state.get('stale', True)
        active = sample is not None and not stale
        if active:
            self.metrics[0].value.setText('—' if sample.temperature is None else f'{sample.temperature:.1f} °C')
            self.metrics[0].detail.setText(TEMPERATURE[sample.temp_status])
            self.metrics[1].value.setText(f'{sample.adc_raw} ADC' if sample.adc_valid else '—')
            self.metrics[1].detail.setText(SOIL[sample.soil] + ' · 未标定含水率')
            self.metrics[2].value.setText('AUTO' if sample.mode else 'DESK')
            self.metrics[2].detail.setText('自动养护' if sample.mode else '桌面模式 · 本地操作')
            self.metrics[3].value.setText('运行中' if sample.pump else '已停止')
            self.metrics[3].detail.setText(('自动浇水' if sample.automatic else '手动浇水') if sample.pump else '仅显示设备状态')
            fields = [f'{sample.pump_left / 100:.2f} 秒', remaining(sample.cooldown), str(sample.auto_count),
                      RTC[sample.rtc_status], EEPROM[sample.nv_status], ALARM[sample.alarm_phase] + f' · 第{sample.alarm_round}轮',
                      '演示数据' if self.demo else '有效数据接收中', clock_text(state.get('received_at'))]
            for widget, text in zip(self.state_values.values(), fields):
                widget.setText(text)
            parameters = [f'{sample.seconds} 秒', f'{sample.gap} 分钟', f'{sample.dry_limit} ADC（归一化干燥度）',
                          f'{sample.wet_limit} ADC（归一化干燥度）', '高ADC代表干燥' if sample.high_dry else '低ADC代表干燥',
                          '启用' if sample.alarm_on else '关闭', f'{sample.alarm_hour:02d}:{sample.alarm_minute:02d}',
                          sample.device_time or '不可用 · 历史使用电脑接收时间']
            for widget, text in zip(self.parameter_values.values(), parameters):
                widget.setText(text)
            for name, text, level in hardware_status(sample):
                self.hardware_values[name].setText(text)
                severity(self.hardware_values[name], level)
            self.set_banner('演示模式运行中 · 模拟数据与真实设备历史隔离。' if self.demo else
                            '设备数据接收中 · 只读监测，控制由板上固件执行。', self.demo)
        else:
            for metric in self.metrics:
                metric.value.setText('—')
                metric.detail.setText('数据已过期' if sample is not None else '等待有效设备数据')
            for value in self.state_values.values():
                value.setText('—')
            self.state_values['链路状态'].setText('数据过期' if sample else '未取得有效帧')
            self.state_values['最近有效数据'].setText(clock_text(state.get('received_at')))
            for value in self.parameter_values.values():
                value.setText('— · 当前无有效快照')
            for value in self.hardware_values.values():
                value.setText('数据已过期，无法判断当前状态' if sample else '尚无有效快照')
                severity(value, 'warn')
            if sample is not None:
                self.set_banner('数据已过期：超过3秒无有效帧或链路已停止。图表保留历史，当前指标已失效。', True)
        stats = state.get('statistics', {})
        self.diagnostic_values['连接状态'].setText(self.connection_label.text())
        for name, key in [('有效帧', 'frames'), ('CRC错误', 'crc_errors'), ('帧头错误', 'header_errors'),
                          ('字段错误', 'field_errors'), ('估计丢帧', 'lost_frames'), ('序号跳变', 'discontinuities'),
                          ('重复帧', 'duplicates'), ('拒绝来源帧', 'rejected_source')]:
            self.diagnostic_values[name].setText(str(stats.get(key, 0)))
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
        self.query_trends()

    @Slot()
    def query_trends(self):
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
        else:
            start, end = self.from_time.dateTime().toSecsSinceEpoch(), self.to_time.dateTime().toSecsSinceEpoch()
        if end <= start:
            self.query_note.setText('开始时间必须早于结束时间。')
            return
        self.query_context = (kind, self.demo, start, end)
        self.query = HistoryQuery(database_path(self.demo), self.demo, start, end, parent=self)
        self.query.result.connect(self.on_history)
        self.query.failed.connect(self.history_failed)
        self.query.finished.connect(self.history_finished)
        self.query.start()

    @Slot(object)
    def on_history(self, result):
        kind, demo, start, end = self.query_context
        if result['demo'] != self.demo:
            return
        rows, events, water = result['rows'], result['events'], result['watering']
        if kind == 'overview':
            self.overview_chart.update_data(rows, events, start, end, self.reset_charts)
            self.reset_charts = False
        else:
            self.history_chart.update_data(rows, events, start, end, True)
            self.query_note.setText(f"{len(rows):,} 条采样 · 电脑接收时间 · 事件列表最多500条，图中标注最近50个事件")
            self.water_range.setText(f'查询区间：{clock_text(start, True)} 至 {clock_text(end, True)} · {len(water)} 条记录')
            fill_table(self.water_table, [[w['kind'], clock_text(w['start_observed_at'], True), clock_text(w['end_observed_at'], True),
                        '未知' if w['observed_seconds'] is None else f"{w['observed_seconds']:.2f}",
                        '—' if w['temperature'] is None else f"{w['temperature']:.2f}",
                        '—' if w['adc_raw'] is None else str(w['adc_raw']),
                        {'observed': '观测区间完整', 'incomplete': '不完整', 'open': '浇水进行中'}[w['status']], w['notes']] for w in water])
        names = {'communication': '通信', 'watering': '浇水', 'fault': '故障', 'recovery': '恢复'}
        fill_table(self.events_table, [[clock_text(e['at']), names.get(e['kind'], e['kind']), e['message']] for e in events[:25]])
        fill_table(self.recent_water_table, [[w['kind'], clock_text(w['start_observed_at']), clock_text(w['end_observed_at']),
                                             {'observed': '观测区间完整', 'incomplete': '不完整', 'open': '浇水进行中'}[w['status']]] for w in water[:20]])

    @Slot(str)
    def history_failed(self, message):
        self.query_note.setText('查询失败：' + message)
        self.statusBar().showMessage('历史查询失败：' + message)

    @Slot()
    def history_finished(self):
        query, self.query = self.query, None
        query.deleteLater()
        if self.pending_query:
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
        directory = application_dir() / 'exports'
        directory.mkdir(exist_ok=True)
        filename, _ = QFileDialog.getSaveFileName(self, '导出采样记录', str(directory / ('office_demo.csv' if self.demo else 'office_device.csv')), 'CSV 文件 (*.csv)')
        if not filename:
            return
        self.export_query = HistoryQuery(database_path(self.demo), self.demo, start, end, filename, self)
        self.export_query.result.connect(self.export_done)
        self.export_query.failed.connect(self.history_failed)
        self.export_query.finished.connect(self.export_finished)
        self.export_button.setEnabled(False)
        self.export_query.start()

    @Slot(object)
    def export_done(self, result):
        self.statusBar().showMessage(f"已导出 {result['count']} 条记录：{result['export']}")

    @Slot()
    def export_finished(self):
        query, self.export_query = self.export_query, None
        query.deleteLater()
        self.export_button.setEnabled(True)

    def closeEvent(self, event):
        self.closing = True
        self.user_stopped = True
        self.pending_query = None
        self.history_timer.stop()
        self.scan_timer.stop()
        if self.receiver is not None:
            self.receiver.stop()
        workers = [w for w in (self.receiver, self.query, self.export_query) if w is not None]
        if any(w.isRunning() for w in workers):
            event.ignore()
            QTimer.singleShot(150, self.close)
            return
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
        self.export_button = QPushButton('导出采样 CSV')
        self.export_button.clicked.connect(self.export_csv)
        controls.addWidget(self.export_button)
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
        note = label('以下为电脑观察到的浇水事件。1秒快照不能还原精确启停时间；断线期间的事件标记为不完整。', 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.water_range = label('显示当前趋势查询区间的记录', 'muted')
        layout.addWidget(self.water_range)
        self.water_table = table(['类型', '开始观测', '结束观测', '观测持续(s)', '温度(°C)', 'ADC', '完整性', '备注'])
        layout.addWidget(self.water_table, 1)
        self.pages.addWidget(page)

    def build_parameters(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        frame, content = panel('设备当前参数 · 只读')
        grid = QGridLayout()
        grid.setVerticalSpacing(19)
        self.parameter_values = {}
        for index, name in enumerate(['浇水时长', '浇水间隔', '干燥阈值', '湿润阈值', 'ADC方向', '闹钟开关', '闹钟时间', '设备RTC时间']):
            grid.addWidget(label(name, 'muted'), index, 0)
            value = label('—')
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(value, index, 1)
            self.parameter_values[name] = value
        content.addLayout(grid)
        note = label('参数修改请使用板上 LCD 与四个按键。上位机不发送设置、浇水或停止指令。', 'muted')
        note.setWordWrap(True)
        content.addWidget(note)
        layout.addWidget(frame)
        layout.addStretch()
        self.pages.addWidget(page)

    def build_diagnostics(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        frame, hardware = panel('硬件状态')
        self.hardware_values = {}
        for name in ['DS18B20', 'ADC0832 · CH0', 'DS1302', '24C02']:
            hardware.addWidget(label(name, 'section'))
            value = label('尚无有效数据')
            value.setWordWrap(True)
            hardware.addWidget(value)
            self.hardware_values[name] = value
            hardware.addSpacing(12)
        hardware.addStretch()
        row.addWidget(frame, 1)
        frame, communication = panel('通信与数据完整性')
        grid = QGridLayout()
        grid.setVerticalSpacing(17)
        self.diagnostic_values = {}
        for index, name in enumerate(['连接状态', '有效帧', 'CRC错误', '帧头错误', '字段错误', '估计丢帧', '序号跳变', '重复帧', '拒绝来源帧', '最后有效接收']):
            grid.addWidget(label(name, 'muted'), index, 0)
            value = label('—')
            value.setWordWrap(True)
            grid.addWidget(value, index, 1)
            self.diagnostic_values[name] = value
        communication.addLayout(grid)
        communication.addStretch()
        row.addWidget(frame, 1)
        layout.addLayout(row, 1)
        note = label('12MHz 遥测配置为2400bps；HC-05应同步配置。烧录时隔离蓝牙TX，JD1与蓝牙共用UART。RTC初始化与默认EEPROM配置不等同于器件故障。', 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.pages.addWidget(page)
