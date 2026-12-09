"""CareBloom V4.0 luminous glass widgets: 3-Crystal-Drop Guard with Tide Progress & Interactive S1-S4 Key Guide."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

from ui.assets import asset_icon, asset_pixmap
from ui.components import TactileCeramicButton, duration, label, panel
from ui.gauges import ThreeJadeDropsBar, TideProgressBar, WarmGlassCard
from ui.plant_scene import BotanicalCareScene
from ui.theme import repolish


class RetryRoundGauge(WarmGlassCard):
    """Visual 3-attempt watering round gauge (A3 exact 1:1) distinguishing '3/3 cooldown' from actual retry_lock."""

    def __init__(self, parent=None):
        super().__init__(parent, clickable=False, radius=24, tint="bento_aqua")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)
        ico = QLabel()
        ico.setFixedSize(28, 28)
        px = asset_pixmap("v4_nav_care", 28)
        if px.isNull():
            px = asset_pixmap("nav_care", 28)
        if not px.isNull():
            ico.setPixmap(px)
        top.addWidget(ico)
        self.heading = label("本轮补水与吸收守护", "heading")
        self.heading.setStyleSheet("font-size: 19px; font-weight: 800; color: #0F2B23;")
        top.addWidget(self.heading, 1)
        self.badge = label("状态未知", "secondary")
        self.badge.setWordWrap(False)
        self.badge.setProperty("pill", True)
        self.badge.setProperty("tone", "offline")
        top.addWidget(self.badge)
        layout.addLayout(top)

        self._dots = ThreeJadeDropsBar(compact=False)
        layout.addWidget(self._dots)

        self.cooldown_bar = TideProgressBar()
        self.cooldown_bar.setRange(0, 600)
        self.cooldown_bar.setValue(0)
        self.cooldown_bar.setFixedHeight(14)
        layout.addWidget(self.cooldown_bar)

        self.summary = label("本轮补水次数：未知；等待时间：未知", "secondary")
        self.summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.summary.setStyleSheet("font-size: 14px; font-weight: 700; color: #2D4E45;")
        layout.addWidget(self.summary)

    def set_reduce_motion(self, enabled: bool) -> None:
        super().set_reduce_motion(enabled)
        self.cooldown_bar.set_reduce_motion(enabled)

    def set_round_state(
        self,
        *,
        online: bool,
        attempts: int = 0,
        retry_max: int = 3,
        retry_lock: bool = False,
        cooldown: int = 0,
        gap_minutes: int = 10,
        paused: bool = False,
    ) -> None:
        self._dots.set_values(online=online, attempts=attempts, retry_max=retry_max, retry_lock=retry_lock)
        if not online:
            self.badge.setText("当前未知")
            self.badge.setProperty("tone", "offline")
            repolish(self.badge)
            self.summary.setText("本轮补水次数：未知；等待时间：未知")
            self.cooldown_bar.setRange(0, 600)
            self.cooldown_bar.setValue(0)
            return

        gap_sec = max(1, gap_minutes * 60)
        self.cooldown_bar.setRange(0, gap_sec)
        self.cooldown_bar.setValue(min(gap_sec, max(0, cooldown)))

        if retry_lock:
            self.badge.setText("已达本轮上限 · 需按S2确认")
            self.badge.setProperty("tone", "fault")
            self.summary.setText(
                f"本轮已补水 {attempts}/{retry_max} 次（含手动），触发次数限制。检查水箱水管与探头后，长按设备 S2 键 2 秒恢复（剩余等待：{duration(cooldown)}）。"
            )
        elif attempts >= retry_max and cooldown > 0:
            self.badge.setText(f"{attempts}/{retry_max} · 等待吸收结果")
            self.badge.setProperty("tone", "hot")
            self.summary.setText(
                f"本轮已完成 {attempts}/{retry_max} 次补水（含手动），等待土壤吸收 · 剩余 {duration(cooldown)}（尚未触发次数限制）"
            )
        elif cooldown > 0:
            self.badge.setText("保护暂停 · 冷却继续" if paused else f"{attempts}/{retry_max} · 吸收等待中")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            extra = "（保护暂停中）" if paused else "（尚未达上限）"
            self.summary.setText(f"等待土壤吸收 · 剩余 {duration(cooldown)} {extra}")
        else:
            self.badge.setText(f"已补水 {attempts}/{retry_max} 次")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            self.summary.setText(f"本轮补水次数：{attempts}/{retry_max}（含手动） · 当前无吸收倒计时")
        repolish(self.badge)


class PhysicalKeyGuideWidget(WarmGlassCard):
    """Interactive S1-S4 ceramic button guide on HelpPage matching A4 top card 1:1."""

    KEYS = [
        (
            "S1",
            "浇水 / 停止",
            "stat_watering",
            "日常短按：按保护限时补水，浇水中再按立即停泵 ｜ 设置中：切换下一项或增加数值",
        ),
        (
            "S2",
            "详情 / 长按恢复",
            "stat_inspect",
            "日常短按：查看土壤 ADC 与干湿详情；长按 2 秒：检查装置后恢复补水（保留剩余等待） ｜ 设置中：上一项或减少数值",
        ),
        (
            "S3",
            "静音 5 分钟",
            "stat_mute",
            "日常短按：暂时关闭蜂鸣器 5 分钟，全部保护继续工作 ｜ 设置中：进入编辑或确认保存（存 RAM，断电恢复默认）",
        ),
        (
            "S4",
            "长按进设置",
            "act_carousel",
            "日常长按 2 秒：进入设备本地参数设置，设置期间自动暂停浇水 ｜ 设置中：取消修改或退出恢复养护",
        ),
    ]

    def __init__(self, parent=None):
        super().__init__(parent, clickable=False, radius=24, tint="glass_white")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 5, 22, 6)
        outer.setSpacing(18)

        # Left sunlit celadon planter with clickable S1-S4 buttons right on the pot belly
        self.pot_diagram = BotanicalCareScene(pot_buttons=True)
        self.pot_diagram.key_clicked.connect(self.select_key)
        outer.addWidget(self.pot_diagram, 0)

        # Right interactive 4-keycap row + sleek frosted emerald explanation strip
        right = QVBoxLayout()
        right.setContentsMargins(0, 14, 0, 14)
        right.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        leaf_ico = QLabel()
        leaf_ico.setFixedSize(28, 28)
        lpx = asset_pixmap("v4_stat_soil", 28)
        if lpx.isNull():
            lpx = asset_pixmap("step_detect", 28)
        if not lpx.isNull():
            leaf_ico.setPixmap(lpx)
        hdr.addWidget(leaf_ico)
        title = label("花盆实体按键图解", "heading")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #0F2B23;")
        hdr.addWidget(title, 1)
        note_pill = label("仅操作图解 · 遥控请点左侧蓝牙", "caption")
        note_pill.setWordWrap(False)
        note_pill.setProperty("pill", True)
        note_pill.setProperty("tone", "aqua")
        hdr.addWidget(note_pill)
        right.addLayout(hdr)

        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(10)
        self._buttons: list[QPushButton] = []
        for idx, (code, short_name, ico_name, _desc) in enumerate(self.KEYS):
            btn = TactileCeramicButton(f"  {code}\n{short_name}")
            btn.setCheckable(True)
            btn.setMinimumHeight(92)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setAccessibleName(f"查看实体按键 {code} {short_name} 说明")
            btn.setProperty("role", "keycap")
            btn.setIcon(asset_icon(ico_name, 30))
            btn.setIconSize(QSize(30, 30))
            btn.clicked.connect(lambda checked=False, i=idx: self.select_key(i))
            self._buttons.append(btn)
        self._place_keys()
        right.addLayout(self._grid)

        self._detail_box, detail_inner = panel("keyDetail")
        self._detail_opacity = QGraphicsOpacityEffect(self._detail_box)
        self._detail_opacity.setOpacity(1.0)
        self._detail_box.setGraphicsEffect(self._detail_opacity)
        self._detail_anim = QPropertyAnimation(self._detail_opacity, b"opacity", self)
        self._detail_anim.setDuration(190)
        self._detail_anim.setEasingCurve(QEasingCurve.Type.OutQuart)
        detail_inner.setContentsMargins(18, 13, 18, 13)
        detail_inner.setSpacing(0)
        d_row = QHBoxLayout()
        d_row.setSpacing(14)
        self._detail_ico = QLabel()
        self._detail_ico.setFixedSize(44, 44)
        self._detail_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d_row.addWidget(self._detail_ico, 0, Qt.AlignmentFlag.AlignVCenter)

        vdiv = QFrame()
        vdiv.setFrameShape(QFrame.Shape.VLine)
        vdiv.setFixedHeight(38)
        vdiv.setStyleSheet("color: rgba(120, 200, 180, 160);")
        d_row.addWidget(vdiv)

        d_txt = QVBoxLayout()
        d_txt.setSpacing(4)
        self.detail_title = label("")
        self.detail_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #0F2B23;")
        self.detail_body = label("", "secondary")
        self.detail_body.setStyleSheet("font-size: 14px; color: #2D4E45;")
        d_txt.addWidget(self.detail_title)
        d_txt.addWidget(self.detail_body)
        d_row.addLayout(d_txt, 1)
        detail_inner.addLayout(d_row)
        right.addWidget(self._detail_box)

        outer.addLayout(right, 1)
        self._selected_idx = -1
        self.select_key(0)

    def set_reduce_motion(self, enabled: bool) -> None:
        super().set_reduce_motion(enabled)
        if enabled:
            self._detail_anim.stop()
            self._detail_opacity.setOpacity(1.0)
        for btn in self._buttons:
            if hasattr(btn, "set_reduce_motion"):
                btn.set_reduce_motion(enabled)

    def _place_keys(self) -> None:
        narrow = bool(self.width() and self.width() < 860)
        self.pot_diagram.setVisible(not narrow)
        cols = 2 if narrow else 4
        for c in range(4):
            self._grid.setColumnStretch(c, 1 if c < cols else 0)
        for i, btn in enumerate(self._buttons):
            self._grid.addWidget(btn, i // cols, i % cols)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_keys()

    def select_key(self, index: int) -> None:
        index = max(0, min(len(self.KEYS) - 1, index))
        changed = index != self._selected_idx and self._selected_idx >= 0
        self._selected_idx = index
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == index)
        self.pot_diagram.set_highlight_key(index)
        code, short_name, ico_name, desc = self.KEYS[index]
        px = asset_pixmap(ico_name, 40)
        if not px.isNull():
            self._detail_ico.setPixmap(px)
        self.detail_title.setText(f"实体键 {code} · {short_name}")
        self.detail_body.setText(desc)
        if changed and not self._reduce_motion and self.isVisible():
            self._detail_anim.stop()
            self._detail_opacity.setOpacity(0.45)
            self._detail_anim.setStartValue(0.45)
            self._detail_anim.setEndValue(1.0)
            self._detail_anim.start()
        else:
            self._detail_opacity.setOpacity(1.0)
