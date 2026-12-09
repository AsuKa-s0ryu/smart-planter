"""CareBloom V4.0 Luminous Frosted-Glass Slide-out Bluetooth Physical Remote Drawer — exact 1:1 V4-2 match.

Preserves 100% of V2.1 RemoteSession safety gating, 6 physical key actions, menu/draft feedback,
and S2 long-press confirmation dialog, with V4-2's luminous #00D97E spring toggle, aqua-mint LCD mirror,
and mint/coral translucent ceramic 2x3 keycaps.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from protocol.control import Context
from ui.assets import asset_pixmap
from ui.components import TactileCeramicButton, glyph_icon, icon_pixmap, label
from ui.gauges import WarmGlassCard


class _CeramicToggleButton(QPushButton):
    """V4-2 Luminous Spring Toggle Switch (#00D97E -> #20C4A6, subclass of QPushButton for 100% test compatibility)."""

    def __init__(self, parent=None):
        super().__init__("", parent)
        self.setCheckable(True)
        self.setFixedSize(68, 36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reduce_motion = False
        self._knob_pos = 0.0
        self._pressed = False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(250)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(1.15)
        self._anim.setEasingCurve(curve)
        self._anim.valueChanged.connect(self._on_anim)
        self.toggled.connect(self._on_toggled)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.stop()
            self._knob_pos = 1.0 if self.isChecked() else 0.0
            self.update()

    def _is_motion_reduced(self) -> bool:
        if self._reduce_motion:
            return True
        win = self.window()
        return bool(win is not None and getattr(win, "reduce_motion", False))

    def _on_anim(self, val) -> None:
        self._knob_pos = float(val)
        self.update()

    def _on_toggled(self, checked: bool) -> None:
        target = 1.0 if checked else 0.0
        if self._is_motion_reduced() or not self.isVisible():
            self._anim.stop()
            self._knob_pos = target
            self.update()
            return
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(target)
        self._anim.start()

    def mousePressEvent(self, event) -> None:
        if self.isEnabled() and event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def hideEvent(self, event) -> None:
        self._anim.stop()
        self._knob_pos = 1.0 if self.isChecked() else 0.0
        self._pressed = False
        super().hideEvent(event)

    @staticmethod
    def _lerp_color(c0: QColor, c1: QColor, t: float) -> QColor:
        t = max(0.0, min(1.0, t))
        return QColor(
            int(c0.red() + (c1.red() - c0.red()) * t),
            int(c0.green() + (c1.green() - c0.green()) * t),
            int(c0.blue() + (c1.blue() - c0.blue()) * t),
        )

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        enabled = self.isEnabled()
        t = max(0.0, min(1.0, self._knob_pos))

        if not enabled:
            c_left = self._lerp_color(QColor("#D8E5E3"), QColor("#9DE5CB"), t)
            c_right = self._lerp_color(QColor("#D0DFE0"), QColor("#90E0DC"), t)
            border = QColor(255, 255, 255, 215)
        else:
            c_left = self._lerp_color(QColor("#CBDAD8"), QColor("#0ED976"), t)
            c_right = self._lerp_color(QColor("#C2D4D6"), QColor("#1EC8BA"), t)
            border = QColor(255, 255, 255, 235)

        track_rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        tr = (h - 2.0) / 2.0
        tgrad = QLinearGradient(0.0, 0.0, w, 0.0)
        tgrad.setColorAt(0.0, c_left)
        tgrad.setColorAt(1.0, c_right)
        p.setPen(QPen(border, 1.3))
        p.setBrush(tgrad)
        p.drawRoundedRect(track_rect, tr, tr)

        # Crisp white checkmark inside left half of vibrant emerald track when ON (exact V4-2!)
        if t > 0.55:
            chk_a = int(235 * min(1.0, (t - 0.50) / 0.50))
            p.setPen(QPen(QColor(255, 255, 255, chk_a), 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QPointF(15.0, h * 0.50), QPointF(19.5, h * 0.50 + 4.2))
            p.drawLine(QPointF(19.5, h * 0.50 + 4.2), QPointF(26.5, h * 0.50 - 4.2))

        r = h * 0.39
        stretch = 4.0 if (self._pressed and enabled and not self._is_motion_reduced()) else 0.0
        travel_min = h * 0.5
        travel_max = w - h * 0.5
        kx = travel_min + (travel_max - travel_min) * self._knob_pos
        kx = max(r + 3.0, min(w - r - 3.0, kx))
        ky = h * 0.5

        knob_w = r * 2.0 + stretch
        knob_x = max(3.0, min(w - knob_w - 3.0, kx - knob_w * 0.5))
        krect = QRectF(knob_x, ky - r, knob_w, r * 2.0)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(24, 92, 82, 42))
        p.drawRoundedRect(krect.translated(0.0, 1.6), r, r)

        kgrad = QLinearGradient(krect.left(), krect.top(), krect.left(), krect.bottom())
        kgrad.setColorAt(0.0, QColor("#FFFFFF"))
        kgrad.setColorAt(1.0, QColor("#F0FAF8"))
        p.setPen(QPen(QColor(255, 255, 255, 235), 1.0))
        p.setBrush(kgrad)
        p.drawRoundedRect(krect, r, r)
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

        self._card = WarmGlassCard(clickable=False, radius=26, glass_level="drawer", tint="bento_drawer")
        outer.addWidget(self._card)
        box = QVBoxLayout(self._card)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(13)

        # 1. Header with 44px V4 VisionOS Glass Bluetooth Icon + Close Circle (exact V4-2!)
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        bt_ico = QLabel()
        bt_ico.setFixedSize(44, 44)
        px = asset_pixmap("v4_act_bluetooth", 44)
        if px.isNull():
            px = asset_pixmap("act_bluetooth", 44)
        bt_ico.setPixmap(px)
        hdr.addWidget(bt_ico)
        title = label("蓝牙实体遥控", "heading")
        title.setStyleSheet("font-size: 21px; font-weight: 800; color: #0F2B23;")
        hdr.addWidget(title, 1)
        self.close_btn = TactileCeramicButton("×")
        self.close_btn.setProperty("role", "iconCircle")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setAccessibleName("收起蓝牙遥控浮板")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(self.close_btn)
        box.addLayout(hdr)

        # 2. Floating Frosted Safety Toggle Card (exact V4-2!)
        self._toggle_card = WarmGlassCard(clickable=False, radius=18, glass_level="chip", tint="glass_white")
        t_row = QHBoxLayout(self._toggle_card)
        t_row.setContentsMargins(16, 13, 14, 14)
        t_row.setSpacing(10)
        t_txt = QVBoxLayout()
        t_txt.setSpacing(2)
        self._enable_title = label("启用蓝牙按键")
        self._enable_title.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F2B23;")
        t_sub = label("与花盆实体按键完全等效", "caption")
        t_txt.addWidget(self._enable_title)
        t_txt.addWidget(t_sub)
        t_row.addLayout(t_txt, 1)

        self.enable = _CeramicToggleButton()
        self.enable.setAccessibleName("启用或关闭蓝牙实体按键")
        self.enable.clicked.connect(self.enable_requested.emit)
        t_row.addWidget(self.enable, 0, Qt.AlignmentFlag.AlignVCenter)
        box.addWidget(self._toggle_card)

        # 3. Translucent Aqua-Mint LCD Mirror Box with Monitor Glyph + 2 Frosted White Pills (exact V4-2!)
        lcd = QFrame()
        lcd.setProperty("role", "remoteLcd")
        lcd_v = QVBoxLayout(lcd)
        lcd_v.setContentsMargins(14, 13, 14, 13)
        lcd_v.setSpacing(10)

        lcd_top = QHBoxLayout()
        lcd_top.setSpacing(9)
        mon_ico = QLabel()
        mon_ico.setFixedSize(24, 24)
        mon_ico.setPixmap(icon_pixmap("monitor", color="#0F8E62", size=24))
        lcd_top.addWidget(mon_ico, 0, Qt.AlignmentFlag.AlignVCenter)
        self.context_label = label("设备界面：等待实时回执")
        self.context_label.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F352A;")
        lcd_top.addWidget(self.context_label, 1)
        lcd_v.addLayout(lcd_top)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        self._pump_pill = label("水泵待机", "caption")
        self._pump_pill.setWordWrap(False)
        self._pump_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pump_pill.setStyleSheet(
            "background: rgba(255, 255, 255, 228); border: 1.2px solid #FFFFFF; border-radius: 13px; "
            "min-height: 26px; padding: 2px 12px; font-size: 13px; font-weight: 700; color: #0F382D;"
        )
        self._mute_pill = label("需连接 V1.0.5", "caption")
        self._mute_pill.setWordWrap(False)
        self._mute_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mute_pill.setStyleSheet(
            "background: rgba(255, 255, 255, 228); border: 1.2px solid #FFFFFF; border-radius: 13px; "
            "min-height: 26px; padding: 2px 12px; font-size: 13px; font-weight: 700; color: #0F382D;"
        )
        pills.addWidget(self._pump_pill, 1)
        pills.addWidget(self._mute_pill, 1)
        lcd_v.addLayout(pills)
        box.addWidget(lcd)

        self.status = label("连接真实设备后，可启用蓝牙按键", "caption")
        self.status.setStyleSheet("font-size: 13px; color: #4A665F; padding: 0 2px;")
        box.addWidget(self.status)

        # 4. 2x3 Luminous Ceramic Glass Keycaps (exact V4-2 color hierarchy!)
        grid = QGridLayout()
        grid.setHorizontalSpacing(11)
        grid.setVerticalSpacing(11)
        self.keys: dict[int, QPushButton] = {}
        key_specs = (
            (1, "S1\n浇水 / 停止", "watering", "#11A86E", "jade"),
            (2, "S2\n查看详情", "list_doc", "#1D4A3E", ""),
            (3, "S3\n静音 5 分钟", "volume_on", "#1D4A3E", ""),
            (5, "S4\n长按进入设置", "gear", "#1D4A3E", ""),
            (6, "S2\n长按检查恢复", "search_zoom", "#C84B3B", "amber"),
            (4, "S4\n返回 / 退出", "back_arrow", "#1D4A3E", ""),
        )
        for i, (key, text, glyph_name, g_col, accent) in enumerate(key_specs):
            b = TactileCeramicButton(text)
            b.setMinimumHeight(74)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("role", "remoteKey")
            if accent:
                b.setProperty("accent", accent)
            b.setIcon(glyph_icon(glyph_name, g_col, 24))
            b.setIconSize(QSize(24, 24))
            b.setAccessibleName(text.replace("\n", " "))
            b.clicked.connect(lambda checked=False, k=key: self._key(k))
            self.keys[key] = b
            grid.addWidget(b, i // 2, i % 2)
        box.addLayout(grid)

        box.addStretch(1)

        # 5. Clean V4-2 frosted footer capsule
        foot = QFrame()
        foot.setStyleSheet(
            "QFrame { background: rgba(255, 255, 255, 178); border: 1.2px solid rgba(255, 255, 255, 230); border-radius: 14px; }"
        )
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(10, 7, 10, 7)
        fl.setSpacing(6)
        f_ico = QLabel()
        f_ico.setFixedSize(16, 16)
        f_ico.setPixmap(icon_pixmap("info_circle", "#43645B", 16))
        fl.addWidget(f_ico)
        self.note = label("参数存设备 RAM，断电恢复默认 · 需 V1.0.5", "caption")
        self.note.setStyleSheet("font-size: 12px; color: #3A5750; font-weight: 600;")
        fl.addWidget(self.note, 1)
        box.addWidget(foot)

        self._state = {}
        self.set_state({})

    def set_reduce_motion(self, enabled: bool) -> None:
        self._card.set_reduce_motion(enabled)
        self._toggle_card.set_reduce_motion(enabled)
        self.enable.set_reduce_motion(enabled)
        self.close_btn.set_reduce_motion(enabled)
        for b in self.keys.values():
            if hasattr(b, "set_reduce_motion"):
                b.set_reduce_motion(enabled)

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
            1: "S1\n增加数值" if editing else "S1\n下一项" if menu else ("S1\n停止浇水" if ctx and ctx["pump"] else "S1\n浇水 / 停止"),
            2: "S2\n减少数值" if editing else "S2\n上一项" if menu else "S2\n查看详情",
            3: "S3\n确认保存" if editing else "S3\n进入编辑" if menu else "S3\n静音 5 分钟",
            4: "S4\n取消编辑" if editing else "S4\n退出设置",
            5: "S4\n长按进入设置",
            6: "S2\n长按检查恢复",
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
