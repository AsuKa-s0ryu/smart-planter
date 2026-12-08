from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHBoxLayout, QInputDialog, QLineEdit, QMessageBox, QVBoxLayout,
                               QScrollArea, QSizePolicy, QWidget)
from PySide6.QtGui import QColor, QPalette

from communication.worker import scan_ports
from ui.components import button, label


class ConnectionDialog(QDialog):
    def __init__(self, profiles, parent=None):
        super().__init__(parent)
        self.setWindowTitle("连接安心养护设备")
        self.setMinimumSize(600, 360)
        self.profiles = profiles
        profiles.refresh()
        self.ports = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        layout.addWidget(label("连接设备", "heading"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(80)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 12, 0)
        body.setSpacing(14)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        body.addWidget(label("请先在Windows中配对HC-05，再选择对应SPP串口。此窗口不会向设备发送控制命令。"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.profile = QComboBox()
        self.profile.setAccessibleName("设备档案")
        for p in profiles.items:
            self.profile.addItem(p["name"], p["id"])
        add_profile = button("新建设备档案")
        add_profile.clicked.connect(self._add_profile)
        profile_row = QHBoxLayout()
        profile_row.addWidget(self.profile, 1)
        profile_row.addWidget(add_profile)
        form.addRow("设备档案", profile_row)
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setAccessibleName("蓝牙SPP COM端口")
        scan = button("重新扫描")
        scan.clicked.connect(self.scan)
        ports_row = QHBoxLayout()
        ports_row.addWidget(self.port, 1)
        ports_row.addWidget(scan)
        form.addRow("连接端口", ports_row)
        self.baud = QComboBox()
        self.baud.setAccessibleName("串口波特率")
        for value in (2400, 9600, 4800, 19200, 38400, 57600, 115200):
            self.baud.addItem(str(value), value)
        form.addRow("串口波特率", self.baud)
        self.identity = QLineEdit()
        self.identity.setAccessibleName("蓝牙身份（可选）")
        self.identity.setPlaceholderText("可填写已核对的蓝牙身份；未知时留空")
        identity_palette = self.identity.palette()
        identity_palette.setColor(QPalette.PlaceholderText, QColor("#56675A"))
        self.identity.setPalette(identity_palette)
        form.addRow("蓝牙身份（可选）", self.identity)
        for combo in (self.profile, self.port, self.baud):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)
            combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        body.addLayout(form)
        body.addWidget(label("12MHz遥测请选择2400；11.0592MHz请选择9600。模块UART速率也须匹配。COM号并不是永久设备身份。", "secondary"))
        self.confirm = QCheckBox("我已确认此端口对应所选的实体花盆。")
        body.addWidget(self.confirm)
        body.addStretch(1)
        buttons = QHBoxLayout()
        cancel, connect = button("取消"), button("连接并接收", primary=True)
        cancel.clicked.connect(self.reject)
        connect.clicked.connect(self._accept)
        buttons.addWidget(cancel)
        buttons.addWidget(connect)
        layout.addLayout(buttons)
        self.profile.currentIndexChanged.connect(self._profile_changed)
        self.scan()
        self._profile_changed()
        available = self.screen().availableGeometry()
        self.resize(min(760, available.width() - 40), min(540, available.height() - 64))

    def _add_profile(self):
        name, ok = QInputDialog.getText(self, "新建设备档案", "给这块实体花盆起一个名称：")
        if ok:
            try:
                item = self.profiles.create(name)
                self.profile.addItem(item["name"], item["id"])
                self.profile.setCurrentIndex(self.profile.count() - 1)
            except ValueError as error:
                QMessageBox.warning(self, "设备名称", str(error))

    def scan(self):
        old = self.port.currentText()
        self.ports = scan_ports()
        self.port.clear()
        for port in self.ports:
            self.port.addItem(port["port"] + " · " + port["description"], port["port"])
        if old:
            self.port.setEditText(old)

    def _profile_changed(self):
        if not self.profile.count():
            return
        p = next(p for p in self.profiles.items if p["id"] == self.profile.currentData())
        if p["endpoint"]:
            self.port.setEditText(p["endpoint"])
        self.baud.setCurrentIndex(max(0, self.baud.findData(p["baud"])))
        self.identity.setText(p["bluetooth_identity"])
        self.confirm.setChecked(False)

    def _accept(self):
        text = self.port.currentText().split(" · ", 1)[0].strip()
        if not text or not self.confirm.isChecked():
            QMessageBox.warning(self, "请确认设备", "请选择连接端口，并确认它对应所选实体花盆。")
            return
        self.selected = (self.profile.currentData(), text, int(self.baud.currentData()), self.identity.text().strip())
        description = next((p["description"] for p in self.ports if p["port"] == text), "手动填写端口")
        try:
            self.profiles.bind(self.selected[0], text, self.selected[3], baud=self.selected[2], description=description)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "无法更新设备档案", str(error))
            return
        self.accept()
