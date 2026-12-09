"""CareBloom V3.1 tactile slide-out Bluetooth physical remote drawer — exact 1:1 A2 visual match.

Preserves 100% of V2.1 RemoteSession safety gating, 6 physical key actions, menu/draft feedback,
and S2 long-press confirmation dialog, with plush ceramic 2x3 keycaps and monitor LCD mirror card.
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
from ui.components import glyph_icon, icon_pixmap, label
from ui.gauges import WarmGlassCard
from ui.theme import repolish


class _CeramicToggleButton(QPushButton):
    """Plush pill toggle switch matching A2 (subclass of QPushButton for 100% test compatibility)."""

    def __init__(self, parent=None):
        super().__init__("", parent)
        self.setCheckable(True)
        self.setFixedSize(68, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        checked = self.isChecked()
        enabled = self.isEnabled()

        if not enabled:
            track = QColor("#E4DFD4")
            border = QColor("#D5CFC3")
            knob = QColor("#FFFDF9")
        elif checked:
            track = QColor("#378B59")
            border = QColor("#296C44")
            knob = QColor("#FFFDF9")
        else:
            track = QColor("#DCD5C7")
            border = QColor("#C4BCAE")
            knob = QColor("#FFFDF9")

        p.setPen(QPen(border, 1.2))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), (h - 2.0) / 2.0, (h - 2.0) / 2.0)

        r = h * 0.39
        kx = (w - h * 0.5) if checked else (h * 0.5)
        ky = h * 0.5
        p.setPen(QPen(QColor(80, 60, 40, 40), 1.0))
        p.setBrush(knob)
        p.drawEllipse(QRectF(kx - r, ky - r, r * 2, r * 2))
        p.end()


class RemotePanel(QWidget):
    enable_requested = Signal(bool)
    key_requested = Signal(int, object)
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(346)
        self.setMaximumWidth(382)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = WarmGlassCard(clickable=False, radius=24)
        outer.addWidget(card)
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(14)

        # 1. Header with 44px 3D Ceramic Bluetooth Keycap Icon & Close Circle (matches A2!)
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        bt_ico = QLabel()
        bt_ico.setFixedSize(44, 44)
        px = asset_pixmap("act_bluetooth", 44)
        if not px.isNull():
            bt_ico.setPixmap(px)
        hdr.addWidget(bt_ico)
        title = label("蓝牙实体遥控", "heading")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #1C3125;")
        hdr.addWidget(title, 1)
        self.close_btn = QPushButton("×")
        self.close_btn.setProperty("role", "iconCircle")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setAccessibleName("收起蓝牙遥控浮板")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(self.close_btn)
        box.addLayout(hdr)

        # 2. Floating Porcelain Safety Toggle Card (matches A2!)
        toggle_card = WarmGlassCard(clickable=False, radius=18)
        t_row = QHBoxLayout(toggle_card)
        t_row.setContentsMargins(16, 14, 16, 16)
        t_row.setSpacing(10)
        t_txt = QVBoxLayout()
        t_txt.setSpacing(3)
        self._enable_title = label("启用蓝牙按键")
        self._enable_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #1C3125;")
        t_sub = label("与花盆实体按键完全等效", "caption")
        t_txt.addWidget(self._enable_title)
        t_txt.addWidget(t_sub)
        t_row.addLayout(t_txt, 1)

        self.enable = _CeramicToggleButton()
        self.enable.setAccessibleName("启用或关闭蓝牙实体按键")
        self.enable.clicked.connect(self.enable_requested.emit)
        t_row.addWidget(self.enable, 0, Qt.AlignmentFlag.AlignVCenter)
        box.addWidget(toggle_card)

        # 3. Frosted Sage-Jade LCD Mirror Card with Monitor Glyph + 2 White Inner Pills (matches A2!)
        lcd = QFrame()
        lcd.setProperty("role", "remoteLcd")
        lcd_outer = QHBoxLayout(lcd)
        lcd_outer.setContentsMargins(14, 14, 14, 14)
        lcd_outer.setSpacing(12)
        mon_ico = QLabel()
        mon_ico.setFixedSize(30, 30)
        mon_ico.setPixmap(icon_pixmap("monitor", color="#2E7351", size=30))
        lcd_outer.addWidget(mon_ico, 0, Qt.AlignmentFlag.AlignVCenter)

        lcd_v = QVBoxLayout()
        lcd_v.setSpacing(8)
        self.context_label = label("设备界面：等待实时回执")
        self.context_label.setStyleSheet("font-size: 15px; font-weight: 700; color: #1C3C2A;")
        lcd_v.addWidget(self.context_label)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        self._pump_pill = label("水泵待机", "caption")
        self._pump_pill.setWordWrap(False)
        self._pump_pill.setProperty("pill", True)
        self._pump_pill.setStyleSheet("background: #FFFDF9; border: 1px solid #D5E5D0; border-radius: 11px; min-height: 22px; padding: 1px 11px; font-size: 13px; font-weight: 700; color: #244735;")
        self._mute_pill = label("需连接 V1.0.5", "caption")
        self._mute_pill.setWordWrap(False)
        self._mute_pill.setProperty("pill", True)
        self._mute_pill.setStyleSheet("background: #FFFDF9; border: 1px solid #D5E5D0; border-radius: 11px; min-height: 22px; padding: 1px 11px; font-size: 13px; font-weight: 700; color: #244735;")
        pills.addWidget(self._pump_pill)
        pills.addWidget(self._mute_pill)
        pills.addStretch(1)
        lcd_v.addLayout(pills)
        lcd_outer.addLayout(lcd_v, 1)
        box.addWidget(lcd)

        # Concise status feedback
        self.status = label("连接真实设备后，可启用蓝牙按键", "caption")
        self.status.setStyleSheet("font-size: 13px; color: #56685C; padding: 0 2px;")
        box.addWidget(self.status)

        # 4. 2x3 Plush Ceramic Big Keycaps (70px tall, exact A2!)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.keys: dict[int, QPushButton] = {}
        key_specs = (
            (1, "S1 浇水 / 停止", "nav_care", "jade"),
            (2, "S2 查看详情", "stat_inspect", ""),
            (3, "S3 静音 5 分钟", "stat_mute", ""),
            (5, "S4 长按\n进入设置", "act_carousel", ""),
            (6, "S2 长按\n检查恢复", "step_recheck", "amber"),
            (4, "S4 返回 / 退出", "act_connect", ""),
        )
        for i, (key, text, ico_name, accent) in enumerate(key_specs):
            b = QPushButton(text)
            b.setMinimumHeight(70)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("role", "remoteKey")
            if accent:
                b.setProperty("accent", accent)
            b.setIcon(asset_icon(ico_name, 26))
            b.setIconSize(QSize(26, 26))
            b.setAccessibleName(text.replace("\n", " "))
            b.clicked.connect(lambda checked=False, k=key: self._key(k))
            self.keys[key] = b
            grid.addWidget(b, i // 2, i % 2)
        box.addLayout(grid)

        box.addStretch(1)

        # 5. Clean divider & footer caption (matches A2!)
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #EAE0CE;")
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
            self._mute_pill.setText("临时静音中" if ctx.get("mute") else "声音开启")
        else:
            self.context_label.setText("设备界面：等待实时回执")
            self._pump_pill.setText("水泵待机")
            self._mute_pill.setText("需连接 V1.0.5")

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
