"""Modeless Office S1–S4 remote, rendered only from the worker's confirmed state.

The dialog emits user intent and never simulates a device state or writes a port.
``set_state`` accepts a complete controller snapshot; omitted fields fail closed.
"""
from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ui.theme import STYLESHEET


MENU_LABELS = (
    '设置时钟', '设置闹钟', '闹钟开关', '浇水时长', '浇水冷却间隔',
    '干燥阈值', '湿润阈值', 'ADC 干燥方向', '测试闹钟', '系统诊断',
)
_MAIN_KEYS = ('浇水 / 停泵', 'DESK / AUTO', '声音开关', '菜单')


class _FocusedButton(QPushButton):
    """Enter activates only this focused button, never a dialog default."""

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.hasFocus() and self.isEnabled() and not event.isAutoRepeat():
                self.click()
            event.accept()
            return
        super().keyPressEvent(event)


class RemoteKeyDialog(QDialog):
    """Office physical-key remote. All commands require a current ACK context.

    Signals carry S1–S4 numbers (1–4); their meaning remains in the firmware.
    ``enabled_changed(True)`` represents the explicit device check and consent
    expressed by the checkbox, and still requires controller-side validation.
    """

    enabled_changed = Signal(bool)
    key_pressed = Signal(int)
    sync_clock_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._state: dict = {}
        self._dispatch_pending = False
        self.setWindowTitle('Office · 蓝牙实体按键')
        self.setObjectName('remoteDialog')
        self.setModal(False)
        self.resize(540, 550)
        self.setMinimumSize(400, 340)
        self.setStyleSheet(STYLESHEET + '''
            QDialog#remoteDialog { background:#f5f4ee; }
            QLabel#remoteTitle { font-size:19px; font-weight:700; }
            QLabel#remoteContext { font-size:15px; font-weight:700; }
            QLabel#remoteDraft { font-size:18px; font-weight:600; }
            QPushButton[remoteKey="true"] { text-align:left; padding:9px 12px; min-height:28px; }
        ''')

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)
        title = QLabel('蓝牙实体按键')
        title.setObjectName('remoteTitle')
        root.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName('workspace')
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 5, 0)
        body.setSpacing(10)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self.status_label = self._label('', 'banner')
        self.status_label.setAccessibleName('蓝牙按键连接与能力状态')
        body.addWidget(self.status_label)

        self.enable_check = QCheckBox('已核对当前实体设备，启用蓝牙按键')
        self.enable_check.setObjectName('remoteEnable')
        self.enable_check.setAccessibleDescription(
            '默认只读。请先核对实体花盆与当前设备档案，再手动启用。主界面 S1 可能启动水泵。'
        )
        self.enable_check.clicked.connect(self._enable_clicked)
        body.addWidget(self.enable_check)

        self.pump_note = self._label('主界面 S1 在 DESK 可能启动水泵，在 AUTO 仅停泵；实际输出以遥测为准。', 'muted')
        body.addWidget(self.pump_note)
        self.disarm_note = self._label(
            '关闭面板/取消启用不会停止当前水泵或 AUTO；停泵请回主界面按 S1。'
            '固件限时保护继续生效。', 'muted'
        )
        body.addWidget(self.disarm_note)

        panel = QFrame()
        panel.setObjectName('panel')
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(13, 11, 13, 11)
        panel_layout.setSpacing(5)
        self.context_label = self._label('等待设备回执', 'remoteContext')
        self.context_detail = self._label('当前界面与编辑草稿由设备确认后显示。', 'muted')
        self.draft_label = self._label('—', 'remoteDraft')
        self.device_label = self._label('模式 —  ·  声音 —  ·  物理水泵 —', 'muted')
        for widget in (self.context_label, self.context_detail, self.draft_label, self.device_label):
            panel_layout.addWidget(widget)
        body.addWidget(panel)

        grid = QGridLayout()
        grid.setSpacing(8)
        self.key_buttons: dict[int, QPushButton] = {}
        for number, label in enumerate(_MAIN_KEYS, 1):
            button = self._button(f'S{number}  {label}')
            button.setObjectName(f'remoteS{number}')
            button.setProperty('remoteKey', True)
            button.setAccessibleName(f'S{number} {label}')
            button.clicked.connect(lambda _checked=False, key=number: self._key_clicked(key))
            self.key_buttons[number] = button
            grid.addWidget(button, (number - 1) // 2, (number - 1) % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        body.addLayout(grid)

        self.sync_button = self._button('校准时分到电脑')
        self.sync_button.setObjectName('remoteClockSync')
        self.sync_button.clicked.connect(self._sync_clicked)
        body.addWidget(self.sync_button)
        self.clock_note = self._label(
            '通过原有按键流程校准时、分；保存时秒归零，保留日历，不提供日期编辑。', 'muted'
        )
        body.addWidget(self.clock_note)
        self.result_label = self._label('尚无按键回执。', 'muted')
        self.result_label.setAccessibleName('最近设备回执与时钟校准进度')
        body.addWidget(self.result_label)
        body.addWidget(self._label('实体按键优先。忙碌时停止接受下一次操作；断线或数据过期立即禁用。', 'muted'))
        body.addStretch(1)

        footer = QHBoxLayout()
        footer.addStretch()
        self.close_button = self._button('关闭')
        self.close_button.clicked.connect(self.close)
        footer.addWidget(self.close_button)
        root.addLayout(footer)
        self.setTabOrder(self.enable_check, self.key_buttons[1])
        for first, second in zip(self.key_buttons.values(), list(self.key_buttons.values())[1:]):
            self.setTabOrder(first, second)
        self.setTabOrder(self.key_buttons[4], self.sync_button)
        self.setTabOrder(self.sync_button, self.close_button)
        self.set_state({})

    @staticmethod
    def _label(text: str, name: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        label.setMinimumWidth(0)
        return label

    @staticmethod
    def _button(text: str) -> QPushButton:
        button = _FocusedButton(text)
        # QDialog's implicit Enter default must never start a pump.
        button.setAutoDefault(False)
        button.setDefault(False)
        button.setMinimumWidth(0)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return button

    def set_state(self, state: dict) -> None:
        """Render a complete worker snapshot without emitting user commands."""
        self._state = dict(state) if isinstance(state, Mapping) else {}
        self._dispatch_pending = False
        previous = self.enable_check.blockSignals(True)
        self.enable_check.setChecked(bool(self._state.get('enabled', False)))
        self.enable_check.blockSignals(previous)
        context = self._state.get('context')
        self._render_context(context if isinstance(context, Mapping) else {})
        self._render_gate()
        self._render_result()

    def _context_state(self) -> int | None:
        context = self._state.get('context')
        if not isinstance(context, Mapping):
            return None
        value = context.get('state')
        return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 21 else None

    def _source_allowed(self) -> bool:
        state = self._state
        if not state.get('live') or not state.get('fresh'):
            return False
        if state.get('demo') or state.get('wrong_product') or state.get('stale'):
            return False
        if state.get('source') != 'device':
            return False
        product = state.get('product')
        if str(product).lower() not in ('office', 'o', '1'):
            return False
        return True

    def _commands_allowed(self) -> bool:
        state = self._state
        return bool(
            state.get('enabled') and state.get('supported') and state.get('ready')
            and not state.get('busy') and not self._dispatch_pending
            and state.get('bound') and state.get('context_fresh')
            and state.get('profile_confirmed') is not False
            and self._source_allowed() and self._context_state() is not None
        )

    def _render_gate(self) -> None:
        state = self._state
        allowed = self._commands_allowed()
        for button in self.key_buttons.values():
            button.setEnabled(allowed)
        self.sync_button.setEnabled(allowed and self._context_state() == 0)
        self.sync_button.setToolTip('请先用 S4 返回主界面，再校准时分。' if self._context_state() != 0 else '')
        # Consent may initiate the capability query. The controller validates the
        # real source and binding again before any bytes can leave the worker.
        self.enable_check.setEnabled(
            self._source_allowed() and state.get('profile_confirmed') is not False
            and (bool(state.get('enabled')) or (not state.get('busy') and not self._dispatch_pending))
        )
        if not self._source_allowed():
            message = '当前连接不可操作：请连接已核对档案的 Office 实体设备，并等待实时数据。'
        elif state.get('profile_confirmed') is False:
            message = '请先在「设备档案管理」中确认当前实体设备归属与连接信息。'
        elif not state.get('enabled'):
            message = '只读连接 · 核对实体设备后，手动勾选启用。'
        elif not state.get('supported'):
            message = '需要烧录 Office V0.2.7 蓝牙按键固件；能力确认前按键不可用。'
        elif state.get('busy') or self._dispatch_pending:
            message = '正在等待设备回执，请勿重复操作。'
        elif not state.get('ready') or self._context_state() is None:
            message = '等待设备能力与当前界面回执，按键暂不可用。'
        else:
            message = '蓝牙按键就绪 · 当前界面已由设备回执确认。'
        detail = state.get('message')
        if detail and str(detail) not in message:
            message += '\n' + str(detail)
        self.status_label.setText(message)
        self.status_label.setProperty('warning', not allowed)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _render_context(self, context: Mapping) -> None:
        state = self._context_state()
        labels = _MAIN_KEYS
        draft = '—'
        title = '等待设备回执'
        detail = '当前界面与编辑草稿由设备确认后显示。'
        if state == 0:
            title, detail = '主界面', 'S1 浇水 / 停泵仅按固件当前模式生效；闹钟响铃时任意键先消警。'
        elif state is not None and 1 <= state <= 10:
            item = state - 1
            title = f'菜单 · {MENU_LABELS[item]}'
            detail = f'第 {item + 1} / 10 项 · S1 下一项，S2 上一项。'
            labels = ('下一项', '上一项', '启动测试' if item == 8 else '进入诊断' if item == 9 else '确认 / 编辑', '返回主界面')
        elif state is not None and 11 <= state <= 14:
            item, phase = (state - 11) // 2, (state - 11) % 2
            title = f'{MENU_LABELS[item]} · 编辑{"小时" if phase == 0 else "分钟"}'
            detail = '草稿未保存 · S4 取消；仅在分钟阶段按 S3 提交时、分。'
            draft = f'{self._two(context.get("hour"))}:{self._two(context.get("minute"))}  ·  {"小时" if phase == 0 else "分钟"}待确认'
            labels = ('增加 +', '减少 −', '下一步：分钟' if phase == 0 else '保存时分', '取消编辑')
        elif state is not None and 15 <= state <= 20:
            item = state - 13
            title = f'{MENU_LABELS[item]} · 编辑'
            detail = '设备编辑草稿 · S3 确认保存，S4 取消。'
            draft = self._setting_value(item, context.get('value'))
            labels = ('增加 +', '减少 −', '确认保存', '取消编辑')
        elif state == 21:
            title, detail = '系统诊断', '诊断页为只读；S1–S3 无操作，S4 返回主界面。'
            labels = ('无操作', '无操作', '无操作', '返回主界面')
        self.context_label.setText(title)
        self.context_detail.setText(detail)
        self.draft_label.setText(draft)
        self.draft_label.setVisible(draft != '—')
        mode = context.get('mode')
        mode_label = {0: 'DESK', 1: 'AUTO'}.get(mode, '—')
        mute = context.get('mute')
        mute_label = {0: '开启', 1: '静音'}.get(mute, '—')
        pump = context.get('pump')
        pump_label = {0: '停止', 1: '运行'}.get(pump, '—')
        self.device_label.setText(f'模式 {mode_label}  ·  声音 {mute_label}  ·  物理水泵 {pump_label}')
        for number, label in enumerate(labels, 1):
            self.key_buttons[number].setText(f'S{number}  {label}')
            self.key_buttons[number].setAccessibleName(f'S{number} {label}')
            self.key_buttons[number].setToolTip('等价于设备实体按键 S' + str(number) + '；以设备回执为准。')
        if state == 0:
            self.key_buttons[1].setToolTip(
                'DESK：泵停时可手动启动，泵运行时停止。AUTO：仅能停止当前水泵，不能手动启动。'
                '闹钟响铃时本次按键仅消警；接受回执不代表物理输出已改变，请查看实时遥测。'
            )

    @staticmethod
    def _two(value) -> str:
        return f'{value:02d}' if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 59 else '—'

    @staticmethod
    def _setting_value(item: int, value) -> str:
        if not isinstance(value, int) or isinstance(value, bool):
            return '草稿 —'
        if item == 2:
            return '草稿：闹钟开启' if value else '草稿：闹钟关闭'
        if item == 7:
            return '草稿：ADC 高值为干燥' if value else '草稿：ADC 低值为干燥'
        unit = 's' if item == 3 else 'min' if item == 4 else 'ADC'
        return f'草稿 {value} {unit}'

    def _render_result(self) -> None:
        result = self._state.get('last_result')
        clock = self._state.get('clock_sync')
        lines = []
        for value in (result, clock):
            if isinstance(value, Mapping):
                value = value.get('message') or {
                    'idle': '', 'pending': '等待设备回执。',
                    'running': '正在通过按键流程校准时分。',
                    'complete': '设备已确认完成。', 'completed': '设备已确认完成。',
                    'failed': '操作未完成，请查看连接状态。',
                    'cancelled': '操作已取消。',
                }.get(value.get('status'), '')
            if value:
                lines.append(str(value))
        self.result_label.setText('\n'.join(lines) if lines else '尚无按键回执。')

    def _enable_clicked(self, enabled: bool) -> None:
        if not enabled:
            self._state['enabled'] = False
            self._render_gate()
        self.enabled_changed.emit(enabled)

    def _key_clicked(self, key: int) -> None:
        if self._commands_allowed():
            self._dispatch_pending = True
            self._render_gate()
            self.key_pressed.emit(key)

    def _sync_clicked(self) -> None:
        if self._commands_allowed() and self._context_state() == 0:
            self._dispatch_pending = True
            self._render_gate()
            self.sync_clock_requested.emit()
