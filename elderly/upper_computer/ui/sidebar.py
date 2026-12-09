"""CareBloom V4.0 Floating Glass Island Collapsible Sidebar — synthesizing top Douyin sidebar craft.

Combines:
- @Sue的AI知识库 (6,286 likes): Floating Island detached glass container (26px radius) + Collapsible Icon Rail (224px <-> 74px).
- @费纸张 (7,375 & 3,736 likes): Consistent inner padding, tighter intra-group vs wider inter-group rhythm,
  and two-stage collapse (hide text first, then smooth OutQuart rail width shrink — zero text wrapping or jumping!).
- @CoverAI (6,158 likes): Clear functional grouping ('日常养护' / '设备操控') + pinned top brand & bottom live status/toggles.
- @阿帅实验室 (4,544 likes): OutBack spring Sliding Active Indicator (#CFFFBD -> #ACFFF1 glow capsule + #00C853 left bar).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QAbstractAnimation, QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from ui.assets import asset_icon, asset_pixmap
from ui.components import TactileCeramicButton, glyph_icon, icon_pixmap, label


class _SidebarLiveStatusPill(QPushButton):
    """Bottom pinned sidebar live connection capsule (expanded pill <-> collapsed glowing green orb, exact V4-1 & V4-2!)."""

    PALETTE = {
        "normal": ("#CFFFBD", "#ACFFF1", "#00CC66", "#0D3D2B"),
        "cold": ("#D8EFFF", "#B9DFFF", "#2180D4", "#12426E"),
        "hot": ("#FFFFD0", "#FFEAE1", "#F28B30", "#7D3E0A"),
        "fault": ("#FFD0D0", "#FFC5CE", "#E5484D", "#8A1F28"),
        "demo": ("#CFFFBD", "#B6FAFF", "#00C875", "#0C3D2E"),
        "offline": ("#E8F4F0", "#DDF0FA", "#6E8E84", "#21463B"),
    }

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self._tone = "offline"
        self._live = False
        self._compact = False
        self._reduce_motion = False
        self._phase = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(44)
        self._timer = QTimer(self)
        self._timer.setInterval(75)
        self._timer.timeout.connect(self._step)

    def set_compact(self, compact: bool) -> None:
        self._compact = bool(compact)
        self.setFixedSize(46, 46) if self._compact else (self.setMinimumSize(140, 44), self.setMaximumSize(16777215, 46))
        self.update()

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self._sync_timer()
        self.update()

    def set_status(self, tone: str, text: str, live: bool = False) -> None:
        self._tone = tone if tone in self.PALETTE else "offline"
        self._live = bool(live)
        self.setText(text)
        self._sync_timer()
        self.update()

    def _sync_timer(self) -> None:
        win = self.window()
        visible = self.isVisible() and (win is None or not win.isMinimized())
        should_run = self._live and not self._reduce_motion and visible
        if should_run and not self._timer.isActive():
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()
            self._phase = 0.0

    def _step(self) -> None:
        self._phase = (self._phase + 0.14) % (2.0 * math.pi)
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg0, bg1, dot, fg = self.PALETTE.get(self._tone, self.PALETTE["offline"])
        w, h = float(self.width()), float(self.height())

        if self._compact:
            # V4-2 collapsed rail: luminous glowing green orb centered at bottom!
            cx, cy = w * 0.5, h * 0.5
            pulse = (math.sin(self._phase) + 1.0) * 0.5 if (self._live and not self._reduce_motion) else 0.35
            halo = QRadialGradient(QPointF(cx, cy), 17.0 + pulse * 4.0)
            dc = QColor(dot)
            halo.setColorAt(0.0, QColor(dc.red(), dc.green(), dc.blue(), 145))
            halo.setColorAt(1.0, QColor(dc.red(), dc.green(), dc.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), 17.0 + pulse * 4.0, 17.0 + pulse * 4.0)
            p.setBrush(QColor(dot))
            p.setPen(QPen(QColor("#FFFFFF"), 1.6))
            p.drawEllipse(QPointF(cx, cy), 6.2, 6.2)
            p.end()
            return

        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.5)
        r = rect.height() * 0.5
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(bg0))
        grad.setColorAt(1.0, QColor(bg1))
        if self.underMouse():
            grad.setColorAt(0.0, QColor(bg0).darker(104))
            grad.setColorAt(1.0, QColor(bg1).darker(104))
        p.setPen(QPen(QColor(255, 255, 255, 235), 1.3))
        p.setBrush(grad)
        p.drawRoundedRect(rect, r, r)

        # Left breathing live indicator orb
        cx, cy = 17.0, rect.center().y()
        if self._live and not self._reduce_motion:
            pulse = (math.sin(self._phase) + 1.0) * 0.5
            ring = QColor(dot)
            ring.setAlpha(int(135 * (1.0 - pulse * 0.65)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            rad = 4.2 + pulse * 4.2
            p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(dot))
        p.drawEllipse(QPointF(cx, cy), 4.0, 4.0)

        # Signal bars on far right (exact V4-1!)
        bar_col = QColor(dot)
        bar_base = rect.right() - 26.0
        for idx, bh in enumerate((6.0, 9.5, 13.0, 16.0)):
            bx = bar_base + idx * 4.8
            by = rect.center().y() + 8.0 - bh
            c = bar_col if (self._live or idx == 0) else QColor(145, 168, 160, 110)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(bx, by, 3.0, bh), 1.5, 1.5)

        p.setPen(QColor(fg))
        f = QFont("Microsoft YaHei UI", 10)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(28.0, rect.top(), w - 58.0, rect.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class FloatingIslandSidebar(QFrame):
    """Detached frosted-glass Floating Island Sidebar with spring Sliding Indicator & 2-stage collapse."""

    navigate_requested = Signal(int)
    collapsed_changed = Signal(bool)

    EXPANDED_W = 224
    COLLAPSED_W = 74

    def __init__(self, *, demo: bool = False, parent=None):
        super().__init__(parent)
        self._collapsed = False
        self._reduce_motion = False
        self._active_index = 0
        self._unread_count = 0

        # Sliding Active Indicator state (vertical spring glide across the 4 nav buttons!)
        self._ind_y = 0.0
        self._ind_h = 48.0
        self._ind_ready = False
        self._ind_anim = QVariantAnimation(self)
        self._ind_anim.setDuration(290)
        curve = QEasingCurve(QEasingCurve.Type.OutBack)
        curve.setOvershoot(1.12)
        self._ind_anim.setEasingCurve(curve)
        self._ind_anim.valueChanged.connect(self._on_ind_anim)

        # Smooth width collapse/expand animation
        self._w_anim = QVariantAnimation(self)
        self._w_anim.setDuration(220)
        self._w_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        self._w_anim.valueChanged.connect(self._on_w_anim)
        self._w_anim.finished.connect(self._on_w_finished)

        self.setFixedWidth(self.EXPANDED_W)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(14, 16, 14, 16)
        self._root.setSpacing(6)

        # ==================== 1. PINNED TOP BRAND + COLLAPSE BUTTON ====================
        self._top_row = QHBoxLayout()
        self._top_row.setSpacing(8)

        self._brand_col = QVBoxLayout()
        self._brand_col.setSpacing(2)
        self._brand_ico = QLabel()
        self._brand_ico.setFixedSize(46, 46)
        b_px = asset_pixmap("v4_nav_home", 46)
        if b_px.isNull():
            b_px = asset_pixmap("nav_home", 46)
        self._brand_ico.setPixmap(b_px)
        self._brand_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._brand_title = label("安心养护", "brand")
        self._brand_title.setWordWrap(False)
        self._brand_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brand_sub = label("CareBloom", "brandSub")
        self._brand_sub.setWordWrap(False)
        self._brand_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._brand_wrap = QWidget()
        bw_l = QVBoxLayout(self._brand_wrap)
        bw_l.setContentsMargins(0, 0, 0, 4)
        bw_l.setSpacing(2)
        bw_l.addWidget(self._brand_ico, 0, Qt.AlignmentFlag.AlignHCenter)
        bw_l.addWidget(self._brand_title, 0, Qt.AlignmentFlag.AlignHCenter)
        bw_l.addWidget(self._brand_sub, 0, Qt.AlignmentFlag.AlignHCenter)

        self.collapse_btn = TactileCeramicButton("")
        self.collapse_btn.setProperty("role", "iconCircle")
        self.collapse_btn.setIcon(glyph_icon("chevrons_left", "#204A3D", 15))
        self.collapse_btn.setIconSize(QSize(15, 15))
        self.collapse_btn.setToolTip("收起或展开左侧导航栏")
        self.collapse_btn.setAccessibleName("收起或展开侧边栏")
        self.collapse_btn.clicked.connect(lambda: self.set_collapsed(not self._collapsed))

        self._top_row.addWidget(self._brand_wrap, 1)
        self._top_row.addWidget(self.collapse_btn, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        self._root.addLayout(self._top_row)
        self._root.addSpacing(8)

        # ==================== 2. GROUP 1: 日常养护 (Exact V4-1!) ====================
        self._grp1_row = QWidget()
        g1 = QHBoxLayout(self._grp1_row)
        g1.setContentsMargins(6, 0, 6, 4)
        g1.setSpacing(7)
        g1_ico = QLabel()
        g1_ico.setFixedSize(16, 16)
        g1_ico.setPixmap(icon_pixmap("leaf", "#10A86D", 16))
        g1_lbl = label("日常养护", "sectionGroup")
        g1_lbl.setWordWrap(False)
        g1.addWidget(g1_ico)
        g1.addWidget(g1_lbl, 1)
        self._root.addWidget(self._grp1_row)

        self._nav_titles = ("安心总览", "今日节律", "提醒记录", "使用帮助")
        self._nav_glyphs = ("home_line", "calendar_line", "bell_line", "help_line")
        self.nav_buttons: list[QPushButton] = []

        # Build the 3 Group-1 nav buttons: Home(0), Care(1), Reminders(2)
        for idx in (0, 1, 2):
            btn = self._make_nav_button(idx)
            self.nav_buttons.append(btn)
            self._root.addWidget(btn)

        # Coral unread badge neatly layered on the right of Reminders nav button (V4-1 exact!)
        self._rem_badge = QLabel("", self.nav_buttons[2])
        self._rem_badge.setFixedSize(22, 22)
        self._rem_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._rem_badge.setStyleSheet(
            "background: #F47A6A; color: #FFFFFF; border-radius: 11px; font-size: 12px; font-weight: 800; border: 1.5px solid #FFFFFF;"
        )
        self._rem_badge.hide()

        # Generous inter-group spacing + subtle divider (费纸张 & CoverAI rule: 组间距 > 组内距!)
        self._group_spacer = QFrame()
        self._group_spacer.setFrameShape(QFrame.Shape.HLine)
        self._group_spacer.setStyleSheet("color: rgba(160, 200, 190, 95); margin: 10px 8px;")
        self._root.addWidget(self._group_spacer)

        # ==================== 3. GROUP 2: 设备操控 (蓝牙遥控 + 使用帮助) ====================
        self._grp2_row = QWidget()
        g2 = QHBoxLayout(self._grp2_row)
        g2.setContentsMargins(6, 0, 6, 4)
        g2.setSpacing(7)
        g2_ico = QLabel()
        g2_ico.setFixedSize(16, 16)
        g2_ico.setPixmap(icon_pixmap("bluetooth", "#5C6BC0", 16))
        g2_lbl = label("设备操控", "sectionGroup")
        g2_lbl.setWordWrap(False)
        g2.addWidget(g2_ico)
        g2.addWidget(g2_lbl, 1)
        self._root.addWidget(self._grp2_row)

        self.remote_drawer_btn = TactileCeramicButton("蓝牙遥控")
        self.remote_drawer_btn.setProperty("role", "sideNav")
        self.remote_drawer_btn.setCheckable(True)
        self.remote_drawer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remote_drawer_btn.setIcon(glyph_icon("bluetooth", "#1A3D34", 20))
        self.remote_drawer_btn.setIconSize(QSize(20, 20))
        self.remote_drawer_btn.setToolTip("展开或收起右侧蓝牙实体按键遥控浮板")
        self.remote_drawer_btn.setAccessibleName("展开或收起右侧蓝牙实体按键遥控浮板")
        self._root.addWidget(self.remote_drawer_btn)

        # 4th nav button: Help (index 3)
        help_btn = self._make_nav_button(3)
        self.nav_buttons.append(help_btn)
        self._root.addWidget(help_btn)

        self._root.addStretch(1)

        # ==================== 4. PINNED BOTTOM STATUS & QUICK TOGGLES (Exact V4-1 & V4-2!) ====================
        self.connect_button = _SidebarLiveStatusPill("开始演示" if demo else "连接设备")
        self.connect_button.setToolTip("点击连接设备或断开当前连接")
        self._root.addWidget(self.connect_button, 0)

        self._bottom_pills = QWidget()
        bp_l = QHBoxLayout(self._bottom_pills)
        bp_l.setContentsMargins(0, 6, 0, 0)
        bp_l.setSpacing(8)

        self.motion_button = TactileCeramicButton("柔和动效")
        self.motion_button.setProperty("role", "sideUtil")
        self.motion_button.setCheckable(True)
        self.motion_button.setIcon(glyph_icon("sparkle", "#11A86E", 14))
        self.motion_button.setIconSize(QSize(14, 14))
        self.motion_button.setAccessibleName("切换柔和动效或静止显示")

        self.demo_button = TactileCeramicButton("返回真实" if demo else "演示模式")
        self.demo_button.setProperty("role", "sideUtil")
        self.demo_button.setIcon(glyph_icon("play", "#2275C2", 12))
        self.demo_button.setIconSize(QSize(12, 12))
        self.demo_button.setToolTip("切换体验演示或真实设备入口")

        bp_l.addWidget(self.motion_button, 1)
        bp_l.addWidget(self.demo_button, 1)
        self._root.addWidget(self._bottom_pills)

    def _make_nav_button(self, idx: int) -> TactileCeramicButton:
        title = self._nav_titles[idx]
        btn = TactileCeramicButton(title)
        btn.setProperty("role", "sideNav")
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setIcon(glyph_icon(self._nav_glyphs[idx], "#1C3F35", 20))
        btn.setIconSize(QSize(20, 20))
        btn.setToolTip(title)
        btn.setAccessibleName(f"切换到{title}页面")
        btn.clicked.connect(lambda checked=False, i=idx: self.navigate_requested.emit(i))
        return btn

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        self.connect_button.set_reduce_motion(enabled)
        if self._reduce_motion:
            self._ind_anim.stop()
            self._w_anim.stop()
            self._snap_indicator()
        for b in (*self.nav_buttons, self.remote_drawer_btn, self.motion_button, self.demo_button, self.collapse_btn):
            if hasattr(b, "set_reduce_motion"):
                b.set_reduce_motion(enabled)

    def set_unread_reminders(self, count: int) -> None:
        self._unread_count = max(0, int(count))
        self._position_badge()

    def _position_badge(self) -> None:
        btn = self.nav_buttons[2]
        if self._unread_count > 0:
            self._rem_badge.setText(str(min(99, self._unread_count)))
            if self._collapsed:
                self._rem_badge.move(max(2, btn.width() - 20), 4)
            else:
                self._rem_badge.move(max(2, btn.width() - 32), (btn.height() - self._rem_badge.height()) // 2)
            self._rem_badge.show()
            self._rem_badge.raise_()
        else:
            self._rem_badge.hide()

    def set_active_index(self, index: int, *, animate: bool = True) -> None:
        self._active_index = max(0, min(len(self.nav_buttons) - 1, int(index)))
        for i, btn in enumerate(self.nav_buttons):
            active = i == self._active_index
            btn.setChecked(active)
            btn.setIcon(glyph_icon(self._nav_glyphs[i], "#0C7F52" if active else "#22443A", 20))
            if self._collapsed:
                btn.setText("")
            else:
                btn.setText(("● " + self._nav_titles[i]) if active else self._nav_titles[i])
        self._move_indicator(animate=animate)

    def _target_indicator_geom(self) -> tuple[float, float]:
        btn = self.nav_buttons[self._active_index]
        pos = btn.mapTo(self, btn.rect().topLeft())
        return float(pos.y()), float(max(44, btn.height()))

    def _snap_indicator(self) -> None:
        self._ind_anim.stop()
        y, h = self._target_indicator_geom()
        self._ind_y, self._ind_h = y, h
        self._ind_ready = True
        self.update()

    def _move_indicator(self, *, animate: bool = True) -> None:
        y, h = self._target_indicator_geom()
        self._ind_h = h
        if not self._ind_ready or not animate or self._reduce_motion or not self.isVisible():
            self._ind_anim.stop()
            self._ind_y = y
            self._ind_ready = True
            self.update()
            return
        self._ind_anim.stop()
        self._ind_anim.setStartValue(self._ind_y)
        self._ind_anim.setEndValue(y)
        self._ind_anim.start()

    def _on_ind_anim(self, val) -> None:
        self._ind_y = float(val)
        self.update()

    def is_collapsed(self) -> bool:
        return self._collapsed

    def set_collapsed(self, collapsed: bool, *, animate: bool = True) -> None:
        collapsed = bool(collapsed)
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        self._ind_anim.stop()
        self.collapse_btn.setIcon(glyph_icon("chevrons_right" if collapsed else "chevrons_left", "#204A3D", 15))

        # Two-stage collapse (@费纸张): hide text immediately BEFORE width shrinks so ZERO text wraps!
        if collapsed:
            self._apply_text_visibility(False)
            self._root.setContentsMargins(12, 16, 12, 16)
        else:
            self._root.setContentsMargins(14, 16, 14, 16)

        target_w = self.COLLAPSED_W if collapsed else self.EXPANDED_W
        if not animate or self._reduce_motion or not self.isVisible():
            self._w_anim.stop()
            self.setFixedWidth(target_w)
            if not collapsed:
                self._apply_text_visibility(True)
            QTimer.singleShot(0, self._snap_indicator)
        else:
            self._w_anim.stop()
            self._w_anim.setStartValue(self.width())
            self._w_anim.setEndValue(target_w)
            self._w_anim.start()
        self.collapsed_changed.emit(collapsed)

    def _apply_text_visibility(self, expanded: bool) -> None:
        self._brand_wrap.setVisible(expanded)
        self._grp1_row.setVisible(expanded)
        self._grp2_row.setVisible(expanded)
        self._bottom_pills.setVisible(expanded)
        self.connect_button.set_compact(not expanded)
        if expanded:
            self._root.setAlignment(self.connect_button, Qt.AlignmentFlag(0))
            self._top_row.setAlignment(self.collapse_btn, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
            for i, btn in enumerate(self.nav_buttons):
                active = i == self._active_index
                btn.setText(("● " + self._nav_titles[i]) if active else self._nav_titles[i])
                btn.setStyleSheet("")
            self.remote_drawer_btn.setText("蓝牙遥控")
            self.remote_drawer_btn.setStyleSheet("")
        else:
            self._root.setAlignment(self.connect_button, Qt.AlignmentFlag.AlignHCenter)
            self._top_row.setAlignment(self.collapse_btn, Qt.AlignmentFlag.AlignHCenter)
            for btn in (*self.nav_buttons, self.remote_drawer_btn):
                btn.setText("")
                btn.setStyleSheet("text-align: center; padding: 0;")
        self._position_badge()

    def _on_w_anim(self, val) -> None:
        self.setFixedWidth(int(round(float(val))))
        self._snap_indicator()
        self._position_badge()

    def _on_w_finished(self) -> None:
        if not self._collapsed:
            self._apply_text_visibility(True)
        self._snap_indicator()
        self._position_badge()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._snap_indicator()
        self._position_badge()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._snap_indicator)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = 26.0
        rect = QRectF(3.0, 2.5, self.width() - 6.0, self.height() - 7.0)

        # Multi-pass pastel ambient float shadow (Floating Island)
        p.setPen(Qt.PenStyle.NoPen)
        for dy, exp, a in ((6.0, 1.5, 10), (3.5, 0.5, 14), (1.8, 0.0, 16)):
            p.setBrush(QColor(68, 118, 128, a))
            p.drawRoundedRect(rect.adjusted(-exp, dy, exp, dy), r, r)

        # Frosted white translucent glass island body (letting 汤圆十里 aurora peek gently through!)
        bg = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        bg.setColorAt(0.0, QColor(255, 255, 255, 224))
        bg.setColorAt(0.55, QColor(252, 255, 254, 212))
        bg.setColorAt(1.0, QColor(255, 250, 252, 218))
        p.setBrush(bg)
        p.setPen(QPen(QColor(255, 255, 255, 245), 1.6))
        p.drawRoundedRect(rect, r, r)

        # Top-left bright specular glass rim
        inset = rect.adjusted(1.3, 1.3, -1.3, -1.3)
        rim = QLinearGradient(inset.left(), inset.top(), inset.right() * 0.7, inset.bottom() * 0.4)
        rim.setColorAt(0.0, QColor(255, 255, 255, 250))
        rim.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rim, 1.4))
        p.drawRoundedRect(inset, r - 1.3, r - 1.3)

        # Spring Sliding Active Indicator behind the selected nav button (V4-1 / V4-2 exact!)
        if self._ind_anim.state() != QAbstractAnimation.State.Running and self.nav_buttons:
            self._ind_y, self._ind_h = self._target_indicator_geom()
            self._ind_ready = True
        if self._ind_ready:
            ind_pad = 12.0 if self._collapsed else 14.0
            ind_rect = QRectF(ind_pad, self._ind_y, self.width() - ind_pad * 2.0, self._ind_h)
            # Soft mint-aqua glow under active capsule
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(110, 240, 200, 48))
            p.drawRoundedRect(ind_rect.adjusted(-2.0, 1.5, 2.0, 3.0), 17.0, 17.0)

            igrad = QLinearGradient(ind_rect.left(), ind_rect.top(), ind_rect.right(), ind_rect.bottom())
            igrad.setColorAt(0.0, QColor("#CFFFBD"))
            igrad.setColorAt(0.58, QColor("#B4FCE1"))
            igrad.setColorAt(1.0, QColor("#ACFFF1"))
            p.setBrush(igrad)
            p.setPen(QPen(QColor(255, 255, 255, 235), 1.3))
            p.drawRoundedRect(ind_rect, 15.0, 15.0)

            # Crisp vibrant emerald left vertical indicator pill bar (exact V4-1 & V4-2!)
            bar_x = 5.5 if self._collapsed else 6.0
            bar_h = self._ind_h * 0.62
            bar_y = self._ind_y + (self._ind_h - bar_h) * 0.5
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#00CC66"))
            p.drawRoundedRect(QRectF(bar_x, bar_y, 4.5, bar_h), 2.25, 2.25)

        # Subtle highlight behind Bluetooth Remote button when drawer is open
        if self.remote_drawer_btn.isChecked() and self.remote_drawer_btn.isVisible():
            pos = self.remote_drawer_btn.mapTo(self, self.remote_drawer_btn.rect().topLeft())
            ind_pad = 12.0 if self._collapsed else 14.0
            rrect = QRectF(ind_pad, float(pos.y()), self.width() - ind_pad * 2.0, float(self.remote_drawer_btn.height()))
            rgrad = QLinearGradient(rrect.left(), rrect.top(), rrect.right(), rrect.bottom())
            rgrad.setColorAt(0.0, QColor(255, 255, 208, 190))
            rgrad.setColorAt(1.0, QColor(210, 205, 255, 205))
            p.setBrush(rgrad)
            p.setPen(QPen(QColor(255, 255, 255, 235), 1.2))
            p.drawRoundedRect(rrect, 15.0, 15.0)
        p.end()
