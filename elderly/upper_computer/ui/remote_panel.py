"""CareBloom large-label Bluetooth physical keys and device menu context."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget, QMessageBox

from protocol.control import Context
from ui.components import button, label, panel


class RemotePanel(QWidget):
    enable_requested = Signal(bool)
    key_requested = Signal(int, object)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        card, box = panel()
        layout.addWidget(card)
        box.addWidget(label('蓝牙按键与设备设置', 'heading'))
        box.addWidget(label('与花盆上的按键作用相同。设备会继续检查温度、等待时间和补水次数。', 'secondary'))
        self.enable = button('启用蓝牙按键')
        self.enable.setCheckable(True)
        self.enable.clicked.connect(self.enable_requested.emit)
        box.addWidget(self.enable)
        self.status = label('连接真实设备后，可启用蓝牙按键')
        self.context_label = label('尚未读取设备菜单', 'secondary')
        box.addWidget(self.status)
        box.addWidget(self.context_label)
        grid = QGridLayout()
        grid.setSpacing(12)
        self.keys = {}
        for i, (key, text) in enumerate(((1, 'S1  浇水／停止'), (2, 'S2  查看详情'),
                                         (3, 'S3  静音5分钟'), (5, 'S4 长按  进入设置'),
                                         (6, 'S2 长按  检查后恢复'), (4, 'S4  返回／退出'))):
            b = button(text, primary=key == 1)
            b.clicked.connect(lambda checked=False, k=key: self._key(k))
            self.keys[key] = b
            grid.addWidget(b, i//2, i%2)
        box.addLayout(grid)
        self.note = label('设置和时钟仅保存在设备RAM，断电恢复默认；旧版固件可继续监测，需烧录 V1.0.5 才能遥控。', 'secondary')
        box.addWidget(self.note)
        self._state = {}
        self.set_state({})

    def set_state(self, state):
        self._state = state
        enabled = bool(state.get('enabled'))
        self.enable.setChecked(enabled)
        self.enable.setText('关闭蓝牙按键' if enabled else '启用蓝牙按键')
        self.enable.setEnabled(enabled or bool(state.get('can_enable')))
        self.status.setText(state.get('message', '连接真实设备后，可启用蓝牙按键'))
        ctx = state.get('context')
        menu = bool(ctx and ctx['state'] >= 2)
        editing = bool(ctx and ctx['editing'])
        ready = bool(state.get('ready'))
        self.context_label.setText(
            ('设备正在编辑：' if editing else '设备当前界面：') + ctx['title']
            + (f" · 当前编辑值 {ctx['value']}" if editing else '')
            + (' · 临时静音中' if ctx['mute'] else '')
            if ctx else '尚未读取设备菜单'
        )
        texts = {1: 'S1  增加数值' if editing else 'S1  下一项' if menu else ('S1  停止浇水' if ctx and ctx['pump'] else 'S1  浇水／停止'),
                 2: 'S2  减少数值' if editing else 'S2  上一项' if menu else 'S2  查看详情',
                 3: 'S3  确认保存' if editing else 'S3  进入编辑' if menu else 'S3  静音5分钟',
                 4: 'S4  取消编辑' if editing else 'S4  退出设置',
                 5: 'S4 长按  进入设置', 6: 'S2 长按  检查后恢复'}
        for key, b in self.keys.items():
            b.setText(texts[key])
            b.setAccessibleName(texts[key])
            b.setEnabled(ready and (key <= 4 if menu else key != 4))

    def _key(self, key):
        ctx = self._state.get('context')
        if not self._state.get('ready') or not ctx:
            return
        if key == 6:
            answer = QMessageBox.question(self, '检查后恢复补水',
                                          '已检查水箱、水管和土壤探头，准备重新允许补水？\n尚未结束的等待时间会继续保留。',
                                          QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        self.key_requested.emit(key, Context(ctx['raw'], ctx['value']))
