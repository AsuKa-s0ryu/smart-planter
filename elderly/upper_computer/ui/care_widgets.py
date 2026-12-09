"""CareBloom V3.0 tactile elder-friendly visual widgets: 3-Jade-Drop Gauge (A3) & S1-S4 Ceramic Key Guide (A4)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)

from ui.assets import asset_icon, asset_pixmap
from ui.components import duration, label, panel
from ui.gauges import ThreeJadeDropsBar, WarmGlassCard
from ui.theme import repolish


class RetryRoundGauge(WarmGlassCard):
    """Visual 3-attempt watering round gauge (A3 style) distinguishing '3/3 cooldown' from actual retry_lock."""

    def __init__(self, parent=None):
        super().__init__(parent, clickable=False, radius=20)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)
        ico = QLabel()
        ico.setFixedSize(26, 26)
        px = asset_pixmap("nav_care", 26)
        if not px.isNull():
            ico.setPixmap(px)
        top.addWidget(ico)
        self.heading = label("本轮补水与吸收守护", "heading")
        self.heading.setStyleSheet("font-size: 20px; font-weight: 700; color: #1E3227;")
        top.addWidget(self.heading, 1)
        self.badge = label("状态未知", "secondary")
        self.badge.setWordWrap(False)
        self.badge.setProperty("pill", True)
        self.badge.setProperty("tone", "offline")
        top.addWidget(self.badge)
        layout.addLayout(top)

        self._dots = ThreeJadeDropsBar(compact=False)
        layout.addWidget(self._dots)

        self.cooldown_bar = QProgressBar()
        self.cooldown_bar.setObjectName("cooldownBar")
        self.cooldown_bar.setRange(0, 600)
        self.cooldown_bar.setValue(0)
        self.cooldown_bar.setTextVisible(False)
        self.cooldown_bar.setFixedHeight(12)
        layout.addWidget(self.cooldown_bar)

        self.summary = label("本轮补水次数：未知；等待时间：未知", "secondary")
        self.summary.setStyleSheet("font-size: 15px; color: #3D5245;")
        layout.addWidget(self.summary)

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
                f"本轮已补水 {attempts}/{retry_max} 次（含手动），触发次数限制。请检查水箱、水管与土壤探头后，长按设备 S2 键 2 秒恢复（不取消剩余等待：{duration(cooldown)}）。"
            )
        elif attempts >= retry_max and cooldown > 0:
            self.badge.setText(f"{attempts}/{retry_max} · 等待吸收结果")
            self.badge.setProperty("tone", "hot")
            self.summary.setText(
                f"本轮已完成 {attempts}/{retry_max} 次补水（含手动），目前正在等待土壤吸收（剩余 {duration(cooldown)}），尚未触发次数限制。"
            )
        elif cooldown > 0:
            self.badge.setText("保护暂停 · 冷却继续" if paused else f"{attempts}/{retry_max} · 吸收等待中")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            extra = "（保护暂停中，冷却结束不会直接浇水）" if paused else ""
            self.summary.setText(f"本轮补水次数：{attempts}/{retry_max}（含手动）　等待吸收剩余：{duration(cooldown)}{extra}")
        else:
            self.badge.setText(f"已补水 {attempts}/{retry_max} 次")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            self.summary.setText(f"本轮补水次数：{attempts}/{retry_max}（含手动）　当前无吸收倒计时")
        repolish(self.badge)


class PhysicalKeyGuideWidget(WarmGlassCard):
    """Interactive S1-S4 ceramic button guide on HelpPage matching A4 mockup (educational only)."""

    KEYS = [
        (
            "S1",
            "浇水 / 停止",
            "stat_watering",
            "日常短按：立即开始一次手动浇水（最长按设备设定秒数，受全部保护约束）；正在浇水时按下可立刻停泵。\n设置菜单中：切换到下一参数项，或在编辑状态下增加数值。",
        ),
        (
            "S2",
            "详情 / 长按恢复",
            "stat_inspect",
            "日常短按：在设备 LCD 上查看土壤原始 ADC 与干湿详情。\n日常长按 2 秒：检查水箱、水管和土壤探头后确认恢复补水（解除 3 次补水限制，保留尚未结束的吸收等待）。\n设置菜单中：切换到上一参数项，或在编辑状态下减少数值。",
        ),
        (
            "S3",
            "静音 5 分钟",
            "stat_mute",
            "日常短按：暂时关闭蜂鸣器声音 5 分钟，所有保护逻辑与指示灯仍继续正常工作。\n设置菜单中：进入参数编辑或确认保存当前修改（参数保存在 RAM 中，断电恢复默认）。",
        ),
        (
            "S4",
            "长按进设置",
            "act_carousel",
            "日常长按 2 秒：进入设备本地参数设置界面，设置期间自动暂停浇水以防误触发。\n设置菜单中：取消当前修改或退出设置界面恢复自动养护。",
        ),
    ]

    def __init__(self, parent=None):
        super().__init__(parent, clickable=False, radius=22)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(18)

        # Left charming miniature celadon planter visual (matches A4!)
        self._art_box = QWidget()
        art_v = QVBoxLayout(self._art_box)
        art_v.setContentsMargins(0, 0, 0, 0)
        art_v.setSpacing(6)
        art_lbl = QLabel()
        art_lbl.setFixedSize(148, 148)
        art_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        px = asset_pixmap("plant_calm", 148)
        if not px.isNull():
            art_lbl.setPixmap(px)
        art_v.addWidget(art_lbl, 0, Qt.AlignmentFlag.AlignCenter)
        cap = label("S1 · S2 · S3 · S4", "caption")
        cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cap.setStyleSheet("font-size: 12px; font-weight: 700; color: #52685B; background: #EFE9DC; border-radius: 10px; padding: 3px 10px;")
        art_v.addWidget(cap, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(self._art_box, 0, Qt.AlignmentFlag.AlignVCenter)

        # Right interactive 4-keycap strip + explanation banner
        right = QVBoxLayout()
        right.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        leaf_ico = QLabel()
        leaf_ico.setFixedSize(24, 24)
        lpx = asset_pixmap("step_detect", 24)
        if not lpx.isNull():
            leaf_ico.setPixmap(lpx)
        hdr.addWidget(leaf_ico)
        title = label("花盆实体按键图解", "heading")
        title.setStyleSheet("font-size: 21px; font-weight: 700; color: #1E3227;")
        hdr.addWidget(title, 1)
        note_pill = label("仅操作图解 · 遥控请点顶栏蓝牙", "caption")
        note_pill.setWordWrap(False)
        note_pill.setProperty("pill", True)
        note_pill.setProperty("tone", "normal")
        hdr.addWidget(note_pill)
        right.addLayout(hdr)

        self._grid = QGridLayout()
        self._grid.setSpacing(10)
        self._buttons: list[QPushButton] = []
        for idx, (code, short_name, ico_name, _desc) in enumerate(self.KEYS):
            btn = QPushButton(f"{code}\n{short_name}")
            btn.setCheckable(True)
            btn.setMinimumHeight(74)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setAccessibleName(f"查看实体按键 {code} {short_name} 说明")
            btn.setProperty("role", "keycap")
            btn.setIcon(asset_icon(ico_name, 26))
            btn.setIconSize(QSize(26, 26))
            btn.clicked.connect(lambda checked=False, i=idx: self.select_key(i))
            self._buttons.append(btn)
        self._place_keys()
        right.addLayout(self._grid)

        detail_box, detail_inner = panel("keyDetail")
        detail_inner.setContentsMargins(16, 12, 16, 12)
        detail_inner.setSpacing(5)
        d_row = QHBoxLayout()
        d_row.setSpacing(12)
        self._detail_ico = QLabel()
        self._detail_ico.setFixedSize(36, 36)
        self._detail_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d_row.addWidget(self._detail_ico, 0, Qt.AlignmentFlag.AlignVCenter)
        d_txt = QVBoxLayout()
        d_txt.setSpacing(3)
        self.detail_title = label("")
        self.detail_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #1E3629;")
        self.detail_body = label("", "secondary")
        self.detail_body.setStyleSheet("font-size: 15px; color: #364B3E;")
        d_txt.addWidget(self.detail_title)
        d_txt.addWidget(self.detail_body)
        d_row.addLayout(d_txt, 1)
        detail_inner.addLayout(d_row)
        right.addWidget(detail_box)

        outer.addLayout(right, 1)
        self.select_key(0)

    def _place_keys(self) -> None:
        narrow = bool(self.width() and self.width() < 860)
        self._art_box.setVisible(not narrow)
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
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == index)
        code, short_name, ico_name, desc = self.KEYS[index]
        px = asset_pixmap(ico_name, 34)
        if not px.isNull():
            self._detail_ico.setPixmap(px)
        self.detail_title.setText(f"实体键 {code} · {short_name}")
        self.detail_body.setText(desc)
