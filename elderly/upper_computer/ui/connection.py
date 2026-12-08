"""CareBloom device connection and profile management dialog (E-10, E-13)."""
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLineEdit, QMessageBox, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from communication.worker import scan_ports
from ui.components import button, label


class ConnectionDialog(QDialog):
    def __init__(self, profiles, parent=None):
        super().__init__(parent)
        self.setWindowTitle("连接安心养护设备")
        self.setMinimumSize(540, 320)
        self.profiles = profiles
        profiles.refresh()
        self.ports = []
        self._loading_profile = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(label("连接设备", "heading"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(80)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(0, 0, 12, 0)
        body.setSpacing(12)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        if profiles.recovery_notice:
            notice = label("提示：" + profiles.recovery_notice, "demo")
            body.addWidget(notice)

        body.addWidget(label("请先在Windows中配对HC-05，再选择对应SPP串口。此窗口不会向设备发送控制命令。"))

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        self.profile = QComboBox()
        self.profile.setAccessibleName("设备档案")
        self._populate_profiles()

        add_profile = button("新建")
        add_profile.setAccessibleName("新建设备档案")
        add_profile.clicked.connect(self._add_profile)
        rename_profile = button("重命名")
        rename_profile.setAccessibleName("重命名设备档案")
        rename_profile.clicked.connect(self._rename_profile)
        archive_profile = button("归档")
        archive_profile.setAccessibleName("归档设备档案")
        archive_profile.clicked.connect(self._archive_profile)

        profile_row = QHBoxLayout()
        profile_row.setSpacing(8)
        profile_row.addWidget(self.profile, 1)
        profile_row.addWidget(add_profile)
        profile_row.addWidget(rename_profile)
        profile_row.addWidget(archive_profile)
        form.addRow("设备档案", profile_row)

        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setAccessibleName("蓝牙SPP COM端口")
        scan = button("重新扫描")
        scan.clicked.connect(self.scan)
        ports_row = QHBoxLayout()
        ports_row.setSpacing(8)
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

        self.hwid_info = label("系统端口硬件标识：尚未选择已检测到的端口。", "secondary")
        body.addWidget(self.hwid_info)
        self.identity_warning = label("", "demo")
        self.identity_warning.hide()
        body.addWidget(self.identity_warning)

        body.addWidget(label("新版 V1.0.5 两种晶振均选择2400，沿用已调好的 Office 蓝牙。旧版11.0592MHz遥测才用9600。COM号并不是永久设备身份。", "secondary"))
        self.confirm = QCheckBox("我已确认此端口对应所选的实体花盆。")
        self.confirm.setAccessibleName("确认端口对应实体花盆")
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
        # E-10: ANY edit to port, baud, or bluetooth identity requires re-checking confirmation!
        self.port.currentTextChanged.connect(self._on_connection_field_edited)
        self.baud.currentIndexChanged.connect(self._on_connection_field_edited)
        self.identity.textChanged.connect(self._on_connection_field_edited)

        self.scan()
        self._profile_changed()
        if self.screen():
            available = self.screen().availableGeometry()
            self.resize(min(760, available.width() - 40), min(580, available.height() - 64))

    def _populate_profiles(self, select_id=None):
        self.profile.blockSignals(True)
        self.profile.clear()
        active = self.profiles.active_items()
        if not active:
            item = self.profiles.create("我的花盆")
            active = [item]
        for p in active:
            self.profile.addItem(p["name"], p["id"])
        if select_id is not None:
            idx = self.profile.findData(select_id)
            if idx >= 0:
                self.profile.setCurrentIndex(idx)
        self.profile.blockSignals(False)

    def _add_profile(self):
        name, ok = QInputDialog.getText(self, "新建设备档案", "给这块实体花盆起一个名称：")
        if ok:
            try:
                item = self.profiles.create(name)
                self._populate_profiles(select_id=item["id"])
                self._profile_changed()
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "设备名称", str(error))

    def _rename_profile(self):
        pid = self.profile.currentData()
        if not pid:
            return
        current_name = self.profile.currentText()
        name, ok = QInputDialog.getText(self, "重命名设备档案", "输入新的花盆名称：", text=current_name)
        if ok:
            try:
                self.profiles.rename(pid, name)
                self._populate_profiles(select_id=pid)
                self._profile_changed()
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "无法重命名", str(error))

    def _archive_profile(self):
        pid = self.profile.currentData()
        if not pid:
            return
        reply = QMessageBox.question(
            self, "归档设备档案",
            f"确认将「{self.profile.currentText()}」归档？\n归档后不再显示在常用连接列表中，但历史数据库文件不会被删除。",
        )
        if reply != QMessageBox.Yes:
            return
        try:
            self.profiles.archive(pid, True)
            self._populate_profiles()
            self._profile_changed()
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "无法归档", str(error))

    def scan(self):
        old = self.port.currentText()
        self.ports = scan_ports()
        self.port.blockSignals(True)
        self.port.clear()
        for port in self.ports:
            self.port.addItem(port["port"] + " · " + port["description"], port["port"])
        if old:
            self.port.setEditText(old)
        self.port.blockSignals(False)
        self._update_hwid_hint()

    def _profile_changed(self):
        if not self.profile.count():
            return
        pid = self.profile.currentData()
        p = next((item for item in self.profiles.items if item["id"] == pid), None)
        if p is None:
            return
        self._loading_profile = True
        try:
            # E-10: Always reset port text when switching to a profile with an empty endpoint!
            if p["endpoint"]:
                matched = next(
                    (port["port"] + " · " + port["description"] for port in self.ports if port["port"] == p["endpoint"]),
                    p["endpoint"],
                )
                self.port.setEditText(matched)
            else:
                self.port.setEditText("")
            self.baud.setCurrentIndex(max(0, self.baud.findData(p["baud"])))
            self.identity.setText(p["bluetooth_identity"])
            self.confirm.setChecked(False)
        finally:
            self._loading_profile = False
        self._update_hwid_hint()

    def _on_connection_field_edited(self, *_args):
        if not self._loading_profile:
            self.confirm.setChecked(False)
        self._update_hwid_hint()

    def _update_hwid_hint(self):
        port_name = self.port.currentText().split(" · ", 1)[0].strip()
        detected = next((p for p in self.ports if p["port"] == port_name), None)
        if detected and detected.get("identity"):
            self.hwid_info.setText(f"检测到端口硬件标识：{detected['identity']}")
        elif port_name:
            self.hwid_info.setText(f"当前端口 {port_name} 未在系统列表中检出，或为手动填写端口。")
        else:
            self.hwid_info.setText("系统端口硬件标识：尚未选择端口。")

        saved_id = self.identity.text().strip()
        if detected and detected.get("identity") and saved_id:
            if saved_id.lower() not in detected["identity"].lower() and detected["identity"].lower() not in saved_id.lower():
                self.identity_warning.setText(
                    f"注意：所选端口硬件标识（{detected['identity']}）与档案已填写蓝牙身份（{saved_id}）不一致，请仔细核对后再勾选确认！"
                )
                self.identity_warning.show()
                return
        self.identity_warning.hide()

    def _accept(self):
        text = self.port.currentText().split(" · ", 1)[0].strip()
        if not text or not self.confirm.isChecked():
            QMessageBox.warning(self, "请确认设备", "请选择连接端口，并确认它对应所选实体花盆。")
            return
        self.selected = (self.profile.currentData(), text, int(self.baud.currentData()), self.identity.text().strip())
        description = next((p["description"] for p in self.ports if p["port"] == text), "手动填写端口")
        try:
            self.profiles.bind(self.selected[0], text, self.selected[3], baud=self.selected[2], description=description)
        except (OSError, KeyError, ValueError) as error:
            QMessageBox.warning(self, "无法更新设备档案", str(error))
            return
        self.accept()
