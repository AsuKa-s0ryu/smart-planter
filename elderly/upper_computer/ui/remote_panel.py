"""CareBloom V3.0 tactile slide-out Bluetooth physical remote drawer (A2 design).

Preserves 100% of V2.1 RemoteSession safety gating, 6 physical key actions, menu/draft feedback,
and S2 long-press confirmation dialog, while delivering sculpted warm-ceramic big keycaps (height >= 58px)
and a friendly locked-preview state before V1.0.5 firmware is flashed.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from protocol.control import Context
from ui.assets import asset_icon, asset_pixmap
from ui.components import label
from ui.theme import repolish


class _CeramicToggleButton(QPushButton):
    """Tactile pill switch button (subclass of QPushButton for 100% API & test compatibility)."""

    def __init__(self, parent=None):
        super().__init__("", parent)
        self.setCheckable(True)
        self.setFixedSize(64, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        checked = self.isChecked()
        enabled = self.isEnabled()

        if not enabled:
            track = QColor("#E4DFD4")
            border = QColor("#D2CCC0")
            knob = QColor("#FBF9F5")
        elif checked:
            track = QColor("#35865D")
            border = QColor("#256544")
            knob = QColor("#FFFDF9")
        else:
            track = QColor("#D9D3C5")
            border = QColor("#BEB7A6")
            knob = QColor("#FFFDF9")

        p.setPen(QPen(border, 1.2))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), (h - 2.0) / 2.0, (h - 2.0) / 2.0)

        r = h * 0.37
        kx = (w - h * 0.5) if checked else (h * 0.5)
        ky = h * 0.5
        p.setPen(QPen(QColor(80, 60, 40, 35), 1.0))
        p.setBrush(knob)
        p.drawEllipse(QRectF(kx - r, ky - r, r * 2, r * 2))
        p.end()


class RemotePanel(QWidget):
    enable_requested = Signal(bool)
    key_requested = Signal(int, object)
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(332)
        self.setMaximumWidth(372)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setProperty("role", "remoteDrawer")
        outer.addWidget(card)
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(12)

        # 1. Header with 3D Bluetooth Keycap Icon & Close Button (matches A2!)
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        bt_ico = QLabel()
        bt_ico.setFixedSize(36, 36)
        px = asset_pixmap("act_bluetooth", 36)
        if not px.isNull():
            bt_ico.setPixmap(px)
        hdr.addWidget(bt_ico)
        title = label("蓝牙实体遥控", "heading")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #1E3227;")
        hdr.addWidget(title, 1)
        self.close_btn = QPushButton("×")
        self.close_btn.setProperty("role", "iconCircle")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setAccessibleName("收起蓝牙遥控浮板")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(self.close_btn)
        box.addLayout(hdr)

        # 2. Friendly Safety Toggle Card (matches A2!)
        toggle_card = QFrame()
        toggle_card.setProperty("role", "panel")
        t_row = QHBoxLayout(toggle_card)
        t_row.setContentsMargins(14, 12, 14, 12)
        t_row.setSpacing(10)
        t_txt = QVBoxLayout()
        t_txt.setSpacing(2)
        self._enable_title = label("启用蓝牙按键")
        self._enable_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #1E3227;")
        t_sub = label("与花盆实体按键完全等效", "caption")
        t_txt.addWidget(self._enable_title)
        t_txt.addWidget(t_sub)
        t_row.addLayout(t_txt, 1)

        self.enable = _CeramicToggleButton()
        self.enable.setAccessibleName("启用或关闭蓝牙实体按键")
        self.enable.clicked.connect(self.enable_requested.emit)
        t_row.addWidget(self.enable, 0, Qt.AlignmentFlag.AlignVCenter)
        box.addWidget(toggle_card)

        # 3. Warm Jade-Glass Mini LCD Mirror Box (matches A2!)
        lcd = QFrame()
        lcd.setProperty("role", "remoteLcd")
        lcd_v = QVBoxLayout(lcd)
        lcd_v.setContentsMargins(14, 12, 14, 12)
        lcd_v.setSpacing(8)
        self.context_label = label("设备界面：尚未读取设备菜单")
        self.context_label.setStyleSheet("font-size: 15px; font-weight: 700; color: #1D3D2B;")
        lcd_v.addWidget(self.context_label)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        self._pump_pill = label("水泵未知", "caption")
        self._pump_pill.setProperty("pill", True)
        self._pump_pill.setProperty("tone", "offline")
        self._mute_pill = label("声音未知", "caption")
        self._mute_pill.setProperty("pill", True)
        self._mute_pill.setProperty("tone", "offline")
        pills.addWidget(self._pump_pill)
        pills.addWidget(self._mute_pill)
        pills.addStretch(1)
        lcd_v.addLayout(pills)
        box.addWidget(lcd)

        # Concise status/gate feedback
        self.status = label("连接真实设备后，可启用蓝牙按键", "secondary")
        self.status.setStyleSheet("font-size: 13px; color: #526458; padding: 0 2px;")
        box.addWidget(self.status)

        # 4. 2x3 Sculpted Warm Ceramic Big Keycaps (matches A2!)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        self.keys: dict[int, QPushButton] = {}
        key_specs = (
            (1, "S1 浇水 / 停止", "stat_watering", "jade"),
            (2, "S2 查看详情", "stat_inspect", ""),
            (3, "S3 静音 5 分钟", "stat_mute", ""),
            (5, "S4 长按\n进入设置", "act_carousel", ""),
            (6, "S2 长按\n检查恢复", "step_recheck", "amber"),
            (4, "S4 返回 / 退出", "act_connect", ""),
        )
        for i, (key, text, ico_name, accent) in enumerate(key_specs):
            b = QPushButton(text)
            b.setMinimumHeight(58)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("role", "remoteKey")
            if accent:
                b.setProperty("accent", accent)
            b.setIcon(asset_icon(ico_name, 22))
            b.setIconSize(QSize(22, 22))
            b.setAccessibleName(text.replace("\n", " "))
            b.clicked.connect(lambda checked=False, k=key: self._key(k))
            self.keys[key] = b
            grid.addWidget(b, i // 2, i % 2)
        box.addLayout(grid)

        box.addStretch(1)

        # 5. Minimal calm footer note (matches A2!)
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #E4DCCB;")
        box.addWidget(div)
        self.note = label("参数存设备 RAM，断电恢复默认 · 需 V1.0.5", "caption")
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(self.note)

        self._state = {}
        self.set_state({})

    def set_state(self, state):
        self._state = state
        enabled = bool(state.get("enabled"))
        self.enable.setChecked(enabled)
        self.enable.setEnabled(enabled or bool(state.get("can_enable")))
        self._enable_title.setText("已启用蓝牙按键" if enabled else "启用蓝牙按键")
        self.status.setText(state.get("message", "连接真实设备后，可启用蓝牙按键"))

        ctx = state.get("context")
        menu = bool(ctx and ctx["state"] >= 2)
        editing = bool(ctx and ctx["editing"])
        ready = bool(state.get("ready"))

        if ctx:
            self.context_label.setText(
                ("设备正在编辑：" if editing else "设备界面：")
                + ctx["title"]
                + (f" · 编辑值 {ctx['value']}" if editing else "")
            )
            self._pump_pill.setText("正在补水" if ctx.get("pump") else "水泵待机")
            self._pump_pill.setProperty("tone", "aqua" if ctx.get("pump") else "normal")
            self._mute_pill.setText("临时静音中" if ctx.get("mute") else "声音开启")
            self._mute_pill.setProperty("tone", "hot" if ctx.get("mute") else "normal")
        else:
            self.context_label.setText("设备界面：等待实时回执")
            self._pump_pill.setText("水泵待机")
            self._pump_pill.setProperty("tone", "offline")
            self._mute_pill.setText("需连接 V1.0.5")
            self._mute_pill.setProperty("tone", "offline")
        repolish(self._pump_pill)
        repolish(self._mute_pill)

        texts = {
            1: "S1 增加数值" if editing else "S1 下一项" if menu else ("S1 停止浇水" if ctx and ctx["pump"] else "S1 浇水 / 停止"),
            2: "S2 减少数值" if editing else "S2 上一项" if menu else "S2 查看详情",
            3: "S3 确认保存" if editing else "S3 进入编辑" if menu else "S3 静音 5 分钟",
            4: "S4 取消编辑" if editing else "S4 退出设置",
            5: "S4 长按\n进入设置",
            6: "S2 长按\n检查恢复",
        }
        for key, b in self.keys.items():
            b.setText(texts[key])
            b.setAccessibleName(texts[key].replace("\n", " "))
            b.setEnabled(ready and (key <= 4 if menu else key != 4))

    def _key(self, key):
        ctx = self._state.get("context")
        if not self._state.get("ready") or not ctx:
            return
        if key == 6:
            answer = QMessageBox.question(
                self,
                "检查后恢复补水",
                "已检查水箱、水管和土壤探头，准备重新允许补水？\n尚未结束的等待时间会继续保留。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.key_requested.emit(key, Context(ctx["raw"], ctx["value"]))
