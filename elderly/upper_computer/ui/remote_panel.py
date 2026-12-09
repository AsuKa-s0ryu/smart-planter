"""CareBloom V3.2 tactile slide-out Bluetooth physical remote drawer — layered glass + P.p #07 spring toggle & #19 click ripple.

Preserves 100% of V2.1 RemoteSession safety gating, 6 physical key actions, menu/draft feedback,
and S2 long-press confirmation dialog, with plush ceramic 2x3 keycaps and monitor LCD mirror card.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from protocol.control import Context
from ui.assets import asset_icon, asset_pixmap
from ui.components import TactileCeramicButton, glyph_icon, icon_pixmap, label
from ui.gauges import WarmGlassCard
from ui.theme import repolish


class _CeramicToggleButton(QPushButton):
    """P.p #07 Spring Toggle Switch (subclass of QPushButton for 100% test compatibility).

    Features:
    - OutBack gentle spring slide on knob position (handles mid-flight interruption cleanly!).
    - Smooth RGB track color interpolation (warm stone <-> bamboo jade).
    - Tactile press knob stretch + layered porcelain specular sheen + subtle state glyph.
    - Instant snap when reduce_motion=True or hidden.
    """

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
        # Cleanly handles rapid mid-flight toggle reversal ("中途打断怎么办")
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
            track = self._lerp_color(QColor("#E4DFD4"), QColor("#B9D4BE"), t)
            border = self._lerp_color(QColor("#D5CFC3"), QColor("#9EC0A6"), t)
        else:
            track = self._lerp_color(QColor("#DBD4C6"), QColor("#348A58"), t)
            border = self._lerp_color(QColor("#C3BBAE"), QColor("#256A42"), t)

        track_rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        tr = (h - 2.0) / 2.0
        tgrad = QLinearGradient(0, 1.0, 0, h - 1.0)
        tgrad.setColorAt(0.0, track.darker(105))
        tgrad.setColorAt(0.45, track)
        tgrad.setColorAt(1.0, track.lighter(106))
        p.setPen(QPen(border, 1.2))
        p.setBrush(tgrad)
        p.drawRoundedRect(track_rect, tr, tr)

        # Subtle inner bottom rim highlight on track
        p.setPen(QPen(QColor(255, 255, 255, 78), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(track_rect.adjusted(1.2, 1.2, -1.2, -1.2), tr - 1.2, tr - 1.2)

        # Porcelain thumb with subtle press squish & smooth spring travel
        r = h * 0.39
        stretch = 4.2 if (self._pressed and enabled and not self._is_motion_reduced()) else 0.0
        travel_min = h * 0.5
        travel_max = w - h * 0.5
        kx = travel_min + (travel_max - travel_min) * self._knob_pos
        kx = max(r + 3.0, min(w - r - 3.0, kx))
        ky = h * 0.5

        knob_w = r * 2.0 + stretch
        knob_x = kx - knob_w * 0.5
        knob_x = max(3.0, min(w - knob_w - 3.0, knob_x))
        krect = QRectF(knob_x, ky - r, knob_w, r * 2.0)

        # Soft drop shadow under knob
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(52, 42, 30, 42))
        p.drawRoundedRect(krect.translated(0.0, 1.6), r, r)

        # Porcelain glaze knob fill
        kgrad = QLinearGradient(krect.left(), krect.top(), krect.left(), krect.bottom())
        kgrad.setColorAt(0.0, QColor("#FFFFFF"))
        kgrad.setColorAt(1.0, QColor("#F5F1E8"))
        p.setPen(QPen(QColor(95, 78, 56, 42), 1.0))
        p.setBrush(kgrad)
        p.drawRoundedRect(krect, r, r)

        # Crisp micro-cue inside knob (soft jade checkmark when ON, quiet ring when OFF)
        cx_k = krect.center().x()
        if t > 0.62:
            chk_pen = QPen(QColor(46, 122, 80, int(210 * min(1.0, (t - 0.55) / 0.45))), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(chk_pen)
            p.drawLine(QPointF(cx_k - 4.0, ky + 0.3), QPointF(cx_k - 1.1, ky + 3.2))
            p.drawLine(QPointF(cx_k - 1.1, ky + 3.2), QPointF(cx_k + 4.4, ky - 2.8))
        elif t < 0.38:
            p.setPen(QPen(QColor(156, 148, 134, int(175 * (1.0 - t / 0.45))), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx_k, ky), 3.3, 3.3)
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

        self._card = WarmGlassCard(clickable=False, radius=24, glass_level="drawer")
        outer.addWidget(self._card)
        box = QVBoxLayout(self._card)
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
        self.close_btn = TactileCeramicButton("×")
        self.close_btn.setProperty("role", "iconCircle")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setAccessibleName("收起蓝牙遥控浮板")
        self.close_btn.clicked.connect(self.close_requested.emit)
        hdr.addWidget(self.close_btn)
        box.addLayout(hdr)

        # 2. Floating Porcelain Safety Toggle Card (matches A2!)
        self._toggle_card = WarmGlassCard(clickable=False, radius=18, glass_level="chip")
        t_row = QHBoxLayout(self._toggle_card)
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
        box.addWidget(self._toggle_card)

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
        self._pump_pill.setStyleSheet("background: rgba(255, 253, 249, 240); border: 1px solid #D5E5D0; border-radius: 11px; min-height: 22px; padding: 1px 11px; font-size: 13px; font-weight: 700; color: #244735;")
        self._mute_pill = label("需连接 V1.0.5", "caption")
        self._mute_pill.setWordWrap(False)
        self._mute_pill.setProperty("pill", True)
        self._mute_pill.setStyleSheet("background: rgba(255, 253, 249, 240); border: 1px solid #D5E5D0; border-radius: 11px; min-height: 22px; padding: 1px 11px; font-size: 13px; font-weight: 700; color: #244735;")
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

        # 4. 2x3 Plush Ceramic Big Keycaps with click ripple (70px tall, exact A2!)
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
            b = TactileCeramicButton(text)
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
