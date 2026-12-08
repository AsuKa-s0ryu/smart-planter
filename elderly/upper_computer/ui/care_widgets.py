"""CareBloom tactile elder-friendly visual widgets: 5-Stage Care Flow, 3-Retry Gauge, Interactive S1-S4 Guide."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)

from ui.components import duration, label, panel
from ui.theme import repolish


class RetryRoundGauge(QFrame):
    """Visual 3-attempt watering round gauge distinguishing '3/3 cooldown' from actual retry_lock."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.heading = label("本轮补水次数与吸收等待", "heading")
        self.heading.setStyleSheet("font-size:22px; font-weight:600;")
        top.addWidget(self.heading, 1)
        self.badge = label("状态未知", "secondary")
        self.badge.setProperty("pill", True)
        top.addWidget(self.badge)
        layout.addLayout(top)

        self._dots = _ThreeDropBar()
        layout.addWidget(self._dots)

        self.summary = label("本轮补水次数：未知；等待时间：未知")
        layout.addWidget(self.summary)

        self.cooldown_bar = QProgressBar()
        self.cooldown_bar.setObjectName("cooldownBar")
        self.cooldown_bar.setRange(0, 600)
        self.cooldown_bar.setValue(0)
        self.cooldown_bar.setTextVisible(False)
        self.cooldown_bar.setFixedHeight(10)
        layout.addWidget(self.cooldown_bar)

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
            self.badge.setText("保护暂停 · 冷却继续" if paused else f"第 {attempts}/{retry_max} 次 · 吸收中")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            extra = "（保护暂停中，冷却结束不会直接浇水）" if paused else ""
            self.summary.setText(f"本轮补水次数：{attempts}/{retry_max}（含手动）　等待吸收剩余：{duration(cooldown)}{extra}")
        else:
            self.badge.setText(f"已补水 {attempts}/{retry_max} 次")
            self.badge.setProperty("tone", "cold" if paused else "normal")
            self.summary.setText(f"本轮补水次数：{attempts}/{retry_max}（含手动）　当前无吸收倒计时")
        repolish(self.badge)


class _ThreeDropBar(QWidget):
    """Draws 3 large clear step circles (1/3, 2/3, 3/3) with connector lines."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(58)
        self._online = False
        self._attempts = 0
        self._retry_max = 3
        self._retry_lock = False

    def set_values(self, *, online: bool, attempts: int, retry_max: int, retry_lock: bool) -> None:
        self._online = online
        self._attempts = max(0, attempts)
        self._retry_max = max(1, min(6, retry_max))
        self._retry_lock = bool(retry_lock)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        n = self._retry_max
        pad = 36.0
        span = max(80.0, w - pad * 2)
        cy = 22.0
        centers = [pad + (span * i / max(1, n - 1)) if n > 1 else w / 2.0 for i in range(n)]

        # Connector lines
        for i in range(n - 1):
            filled = self._online and (i + 1 < self._attempts)
            col = '#A43E29' if (self._retry_lock and filled) else ('#356349' if filled else '#D4DACF')
            p.setPen(QPen(QColor(col), 3.0))
            p.drawLine(int(centers[i] + 18), int(cy), int(centers[i + 1] - 18), int(cy))

        f_num = QFont('Segoe UI', 12)
        f_num.setWeight(QFont.Weight.Bold)
        f_lbl = QFont('Microsoft YaHei UI', 9)
        for i, cx in enumerate(centers):
            active = self._online and (i < self._attempts)
            if not self._online:
                bg, bd, fg = '#ECEEE8', '#B8C0B6', '#5F6F63'
            elif active and self._retry_lock:
                bg, bd, fg = '#F8DDD6', '#A43E29', '#8C2C1A'
            elif active and self._attempts >= n:
                bg, bd, fg = '#FBEED7', '#B56E18', '#7C470B'
            elif active:
                bg, bd, fg = '#356349', '#254A36', '#FFFDF7'
            else:
                bg, bd, fg = '#FFFDF7', '#B8C6B5', '#4E6254'
            p.setPen(QPen(QColor(bd), 2.2))
            p.setBrush(QColor(bg))
            p.drawEllipse(QRectF(cx - 17, cy - 17, 34, 34))
            p.setFont(f_num)
            p.setPen(QColor(fg))
            p.drawText(QRectF(cx - 17, cy - 17, 34, 34), Qt.AlignmentFlag.AlignCenter, str(i + 1))
            p.setFont(f_lbl)
            p.setPen(QColor('#4D5F53'))
            p.drawText(QRectF(cx - 34, cy + 20, 68, 16), Qt.AlignmentFlag.AlignCenter, f'第{i + 1}次补水')
        p.end()


class PhysicalKeyGuideWidget(QFrame):
    """Interactive S1-S4 physical button diagram on HelpPage (educational only, NEVER sends commands)."""

    KEYS = [
        (
            "S1",
            "手动浇水 / 停止",
            "日常短按：立即开始一次手动浇水（最长按设备设定秒数，受全部保护约束）；正在浇水时按下可立刻停泵。\n设置菜单中：切换到下一参数项，或在编辑状态下增加数值。",
        ),
        (
            "S2",
            "详情 / 长按确认",
            "日常短按：在设备 LCD 上查看土壤原始 ADC 与干湿详情。\n日常长按 2 秒：检查水箱、水管和土壤探头后确认恢复补水（解除 3 次补水限制，但保留尚未结束的吸收等待）。\n设置菜单中：切换到上一参数项，或在编辑状态下减少数值。",
        ),
        (
            "S3",
            "临时静音 5 分钟",
            "日常短按：暂时关闭蜂鸣器声音 5 分钟，所有保护逻辑与指示灯仍继续正常工作。\n设置菜单中：进入参数编辑或确认保存当前修改（参数保存在 RAM 中，断电恢复默认）。",
        ),
        (
            "S4",
            "长按 2 秒进设置",
            "日常长按 2 秒：进入设备本地参数设置界面，设置期间自动暂停浇水以防误触发。\n设置菜单中：取消当前修改或退出设置界面恢复自动养护。",
        ),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        title = label("设备四个实体按键图解", "heading")
        title.setStyleSheet("font-size:24px; font-weight:600;")
        hdr.addWidget(title, 1)
        note_pill = label("操作图解 · 蓝牙按键请到「今日养护」", "secondary")
        note_pill.setWordWrap(True)
        note_pill.setProperty("pill", True)
        hdr.addWidget(note_pill)
        layout.addLayout(hdr)

        layout.addWidget(label("点击下方任意按键，查看该实体键在日常养护与设备设置中的具体作用：", "secondary"))

        self._grid = QGridLayout()
        self._grid.setSpacing(10)
        self._buttons: list[QPushButton] = []
        for idx, (code, short_name, _desc) in enumerate(self.KEYS):
            btn = QPushButton(f"{code}\n{short_name}")
            btn.setCheckable(True)
            btn.setMinimumHeight(68)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setAccessibleName(f"查看实体按键 {code} {short_name} 说明")
            btn.setProperty("role", "keycap")
            btn.clicked.connect(lambda checked=False, i=idx: self.select_key(i))
            self._buttons.append(btn)
        self._place_keys()
        layout.addLayout(self._grid)

        detail_box, detail_inner = panel("keyDetail")
        self.detail_title = label("")
        self.detail_title.setStyleSheet("font-size:21px; font-weight:700; color:#24392E;")
        self.detail_body = label("")
        detail_inner.addWidget(self.detail_title)
        detail_inner.addWidget(self.detail_body)
        layout.addWidget(detail_box)

        self.select_key(0)

    def _place_keys(self) -> None:
        cols = 2 if self.width() and self.width() < 760 else 4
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
        code, short_name, desc = self.KEYS[index]
        self.detail_title.setText(f"实体键 {code} · {short_name}")
        self.detail_body.setText(desc)
