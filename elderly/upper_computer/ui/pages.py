"""CareBloom V4.0 Luminous Pastel Glass Pages — 1:1 V4-2 Care Rhythm + Trends + Reminders + Interactive Help."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from charts.widget import TrendCharts
from protocol.frame import SOURCE_NAMES
from services.care_state import TEMP_STATUS, interpret
from ui.assets import asset_icon, asset_pixmap
from ui.care_widgets import PhysicalKeyGuideWidget, RetryRoundGauge
from ui.components import HistoryList, Pager, TactileCeramicButton, button, glyph_icon, icon_pixmap, label, local_time
from ui.gauges import StepGlassCard, WarmDualTrendPreview, WarmGlassCard
from ui.spotlight_stage import HorizonSpotlightHome
from ui.theme import repolish

REMINDER_SOURCE_LABELS = {
    "device_status": "设备实时状态",
    "device_event": "设备事件帧",
    "communication": "蓝牙通信监测",
    "pc_clock": "电脑时间监测",
}


def _ico(name: str, size: int = 24, *, fallback_glyph: str = "", color: str = "#11A86E") -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    px = asset_pixmap(name, size)
    if px.isNull() and fallback_glyph:
        px = icon_pixmap(fallback_glyph, color=color, size=size)
    if not px.isNull():
        lbl.setPixmap(px)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _glyph_lbl(name: str, color: str = "#0FA968", size: int = 24) -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    lbl.setPixmap(icon_pixmap(name, color=color, size=size))
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class HomePage(HorizonSpotlightHome):
    pass


class CarePage(QWidget):
    """Daily Care Rhythm & Trend Page reproducing V4-2 1:1:
    1. Compact 5-Stage Luminous Rhythm Card (glowing cyan Step 3 + green checkmarks)
    2. Prominent '今日温润趋势' Card with '曲线 | 日记' switch (honest temperature & 土壤原始 ADC + gap band)
       plus optional collapsible engineering TrendCharts
    3. Inline '收到的浇水记录' Card with vibrant emerald/coral vertical bars & ✔ 记录完整 pills
    4. Always-visible 3-Crystal-Drop Guard + Today Monitoring Brief right below (zero hidden-timer breakage).
    """

    STEP_DEFS = (
        ("v4_stat_soil", "leaf", "#14B866", "1 检测植物", "读取温湿"),
        ("v4_nav_care", "watering", "#1EC0C8", "2 确认干燥", "持续 10 秒"),
        ("v4_nav_care", "watering", "#0DC8D8", "3 安全补水", "硬限时保护"),
        ("", "hot", "#1E9C8E", "4 等待吸收", "防过量浇水"),
        ("", "search_zoom", "#0FA978", "5 重新检查", "核实润泽"),
    )

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # ==================== 1. FIVE-STAGE AUTO-CARE RHYTHM CARD (Exact V4-2 Top!) ====================
        self.flow_card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        flow_box = QVBoxLayout(self.flow_card)
        flow_box.setContentsMargins(20, 14, 20, 16)
        flow_box.setSpacing(10)

        f_hdr = QHBoxLayout()
        f_hdr.setSpacing(9)
        f_hdr.addWidget(_glyph_lbl("list_doc", "#12A86E", 24))
        f_hdr.addWidget(label("今日养护五步节律", "heading"), 1)
        self.phase_pill = label("等待设备数据", "secondary")
        self.phase_pill.setWordWrap(False)
        self.phase_pill.setProperty("pill", True)
        self.phase_pill.setProperty("tone", "offline")
        f_hdr.addWidget(self.phase_pill)
        flow_box.addLayout(f_hdr)

        self.paused_banner = QFrame()
        self.paused_banner.setProperty("role", "pausedBanner")
        pb_l = QHBoxLayout(self.paused_banner)
        pb_l.setContentsMargins(14, 8, 14, 8)
        self.paused_banner_label = label("当前处于保护或暂停状态，自动浇水步骤未运行。")
        self.paused_banner_label.setStyleSheet("font-size: 14px; font-weight: 700; color: #8A440F;")
        pb_l.addWidget(self.paused_banner_label)
        self.paused_banner.hide()
        flow_box.addWidget(self.paused_banner)

        self.steps: list[StepGlassCard] = []
        self._step_checks: list[QLabel] = []
        self._arrows: list[QFrame] = []
        self.steps_layout = QGridLayout()
        self.steps_layout.setHorizontalSpacing(4)
        self.steps_layout.setVerticalSpacing(8)

        for idx, (asset_name, glyph_name, glyph_col, title_s, sub_s) in enumerate(self.STEP_DEFS):
            step = StepGlassCard(radius=18)
            step.setMinimumHeight(98)
            inner = QVBoxLayout(step)
            inner.setContentsMargins(10, 11, 10, 10)
            inner.setSpacing(5)
            if asset_name and idx in (0, 2):
                ico_w = _ico(asset_name, 34, fallback_glyph=glyph_name, color=glyph_col)
            else:
                ico_w = _glyph_lbl(glyph_name, glyph_col, 28)
            inner.addWidget(ico_w, 0, Qt.AlignmentFlag.AlignHCenter)

            title_row = QHBoxLayout()
            title_row.setSpacing(4)
            title_row.addStretch(1)
            t = label(title_s)
            t.setWordWrap(False)
            t.setStyleSheet("font-size: 15px; font-weight: 800; color: #0F2B23;")
            title_row.addWidget(t)
            chk = QLabel()
            chk.setFixedSize(16, 16)
            chk.setPixmap(icon_pixmap("check_outline", color="#12B86A", size=16))
            chk.hide()
            self._step_checks.append(chk)
            title_row.addWidget(chk, 0, Qt.AlignmentFlag.AlignVCenter)
            title_row.addStretch(1)
            inner.addLayout(title_row)

            s = label(sub_s, "caption")
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s.setStyleSheet("font-size: 12px; color: #4A6A62;")
            inner.addWidget(s)
            self.steps.append(step)

        for _ in range(4):
            line = QFrame()
            line.setFrameShape(QFrame.Shape.HLine)
            line.setFixedWidth(16)
            line.setFixedHeight(2)
            line.setStyleSheet("background: rgba(95, 195, 175, 145); border: none;")
            self._arrows.append(line)

        self._place_steps()
        flow_box.addLayout(self.steps_layout)

        self.phase = label("尚未获得设备当前阶段。", "caption")
        self.phase.hide()
        flow_box.addWidget(self.phase)
        layout.addWidget(self.flow_card)

        # ==================== 2. PROMINENT '今日温润趋势' CARD (Exact V4-2 Center!) ====================
        self.trend_card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        tr_box = QVBoxLayout(self.trend_card)
        tr_box.setContentsMargins(20, 14, 20, 14)
        tr_box.setSpacing(10)

        tr_hdr = QHBoxLayout()
        tr_hdr.setSpacing(9)
        tr_hdr.addWidget(_glyph_lbl("trend", "#10A86D", 24))
        tr_hdr.addWidget(label("今日温润趋势", "heading"), 1)

        # Collapsible full engineering TrendCharts toggle (pyqtgraph zoom/pan)
        self.toggle = button("展开趋势图", role="utilPill")
        self.toggle.setMinimumHeight(34)
        self.toggle.setIcon(glyph_icon("chevron_down", "#184639", 13))
        self.toggle.setIconSize(QSize(13, 13))
        self.toggle.setCheckable(True)
        self.toggle.toggled.connect(self._toggle_chart)
        tr_hdr.addWidget(self.toggle)

        # Exact V4-2 '曲线 | 日记' segmented switch pill
        seg_wrap = QFrame()
        seg_wrap.setProperty("role", "segWrap")
        seg_l = QHBoxLayout(seg_wrap)
        seg_l.setContentsMargins(3, 3, 3, 3)
        seg_l.setSpacing(2)
        self._tab_curve = TactileCeramicButton("曲线")
        self._tab_curve.setProperty("role", "segBtn")
        self._tab_curve.setCheckable(True)
        self._tab_curve.setChecked(True)
        self._tab_diary = TactileCeramicButton("日记")
        self._tab_diary.setProperty("role", "segBtn")
        self._tab_diary.setCheckable(True)
        seg_l.addWidget(self._tab_curve)
        seg_l.addWidget(self._tab_diary)
        tr_hdr.addWidget(seg_wrap)
        tr_box.addLayout(tr_hdr)

        self._trend_stack = QStackedWidget()
        self.trend_preview = WarmDualTrendPreview(tall=True)
        self._care_diary = HistoryList("当前区间尚无设备事件摘要。", inline_rows=False)
        self._trend_stack.addWidget(self.trend_preview)
        self._trend_stack.addWidget(self._care_diary)
        tr_box.addWidget(self._trend_stack)

        self._tab_curve.clicked.connect(lambda: self._switch_trend_tab(0))
        self._tab_diary.clicked.connect(lambda: self._switch_trend_tab(1))

        # Collapsible zoomable pyqtgraph engineering chart (kept 100% wired!)
        self.chart = TrendCharts(compact=False)
        self.chart.hide()
        tr_box.addWidget(self.chart)
        layout.addWidget(self.trend_card)

        # ==================== 3. INLINE WATERING DIARY CARD (Exact V4-2 Bottom!) ====================
        self.diary_card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        db = QVBoxLayout(self.diary_card)
        db.setContentsMargins(20, 14, 20, 14)
        db.setSpacing(9)

        d_hdr = QHBoxLayout()
        d_hdr.setSpacing(9)
        d_hdr.addWidget(_glyph_lbl("list_doc", "#12A86E", 23))
        self.history_heading = label("收到的浇水记录", "heading")
        d_hdr.addWidget(self.history_heading, 1)

        self.pager = Pager(compact=True)
        d_hdr.addWidget(self.pager)
        db.addLayout(d_hdr)

        self.watering = HistoryList(
            "选定区间内没有收到可显示的浇水记录。这不代表设备全天没有浇水。",
            inline_rows=True,
        )
        db.addWidget(self.watering)
        layout.addWidget(self.diary_card)

        # ==================== 4. ALWAYS-VISIBLE GUARD & BRIEF ROW (Zero hidden-timer issues!) ====================
        self._mid_grid = QGridLayout()
        self._mid_grid.setHorizontalSpacing(14)
        self._mid_grid.setVerticalSpacing(12)

        self.retry_gauge = RetryRoundGauge()
        self.round = self.retry_gauge.summary  # Backward-compatible alias

        self.stats_card = WarmGlassCard(clickable=False, radius=24, tint="bento_lavender")
        sb = QVBoxLayout(self.stats_card)
        sb.setContentsMargins(20, 16, 20, 16)
        sb.setSpacing(10)

        s_hdr = QHBoxLayout()
        s_hdr.addWidget(_ico("v4_stat_soil", 26, fallback_glyph="leaf"))
        s_hdr.addWidget(label("今日监测简报", "heading"), 1)
        s_hdr.addWidget(label("仅统计已监测时段", "caption"))
        sb.addLayout(s_hdr)

        tile_grid = QGridLayout()
        tile_grid.setHorizontalSpacing(10)
        tile_grid.setVerticalSpacing(10)
        self._stat_complete = self._make_stat_tile("v4_nav_care", "完整补水", "0 次", "#0E6B47")
        self._stat_starts = self._make_stat_tile("stat_watering", "开泵事件", "0 次", "#0D7B8A")
        self._stat_duration = self._make_stat_tile("stat_absorb", "已监测时长", "0分", "#0F2B23")
        self._stat_gaps = self._make_stat_tile("v4_act_connect", "通信中断", "0 次", "#0F2B23")
        tile_grid.addWidget(self._stat_complete[0], 0, 0)
        tile_grid.addWidget(self._stat_starts[0], 0, 1)
        tile_grid.addWidget(self._stat_duration[0], 1, 0)
        tile_grid.addWidget(self._stat_gaps[0], 1, 1)
        sb.addLayout(tile_grid, 1)

        self.count = label("今日尚无已确认的完整浇水记录。", "caption")
        self.count.hide()
        self.coverage = label("监测覆盖：尚无记录", "caption")
        sb.addWidget(self.coverage)

        self._place_mid_row()
        layout.addLayout(self._mid_grid)

    def _switch_trend_tab(self, idx: int) -> None:
        self._tab_curve.setChecked(idx == 0)
        self._tab_diary.setChecked(idx == 1)
        self._trend_stack.setCurrentIndex(idx)

    def _make_stat_tile(self, ico_name: str, title_text: str, value_text: str, val_color: str) -> tuple[QFrame, QLabel]:
        tile = QFrame()
        tile.setProperty("role", "softTile")
        hl = QHBoxLayout(tile)
        hl.setContentsMargins(14, 12, 12, 12)
        hl.setSpacing(10)
        hl.addWidget(_ico(ico_name, 32), 0, Qt.AlignmentFlag.AlignVCenter)
        v = QVBoxLayout()
        v.setSpacing(2)
        v.addWidget(label(title_text, "caption"))
        val = label(value_text, "metricNum")
        val.setWordWrap(False)
        val.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {val_color};")
        v.addWidget(val)
        hl.addLayout(v, 1)
        return tile, val

    def _place_steps(self) -> None:
        narrow = bool(self.width() and self.width() < 840)
        for s in self.steps:
            self.steps_layout.removeWidget(s)
        for a in self._arrows:
            self.steps_layout.removeWidget(a)
            a.setVisible(not narrow)
        for c in range(9):
            self.steps_layout.setColumnStretch(c, 0)
        if narrow:
            cols = 3
            for c in range(cols):
                self.steps_layout.setColumnStretch(c, 1)
            for i, step in enumerate(self.steps):
                self.steps_layout.addWidget(step, i // cols, i % cols)
        else:
            for i, step in enumerate(self.steps):
                col = i * 2
                self.steps_layout.addWidget(step, 0, col)
                self.steps_layout.setColumnStretch(col, 1)
                if i < 4:
                    self.steps_layout.addWidget(self._arrows[i], 0, col + 1, Qt.AlignmentFlag.AlignCenter)
                    self.steps_layout.setColumnStretch(col + 1, 0)

    def _place_mid_row(self) -> None:
        narrow = bool(self.width() and self.width() < 880)
        self._mid_grid.removeWidget(self.retry_gauge)
        self._mid_grid.removeWidget(self.stats_card)
        if narrow:
            self._mid_grid.addWidget(self.retry_gauge, 0, 0)
            self._mid_grid.addWidget(self.stats_card, 1, 0)
            self._mid_grid.setColumnStretch(0, 1)
            self._mid_grid.setColumnStretch(1, 0)
        else:
            self._mid_grid.addWidget(self.retry_gauge, 0, 0)
            self._mid_grid.addWidget(self.stats_card, 0, 1)
            self._mid_grid.setColumnStretch(0, 6)
            self._mid_grid.setColumnStretch(1, 5)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "steps_layout"):
            self._place_steps()
        if hasattr(self, "_mid_grid"):
            self._place_mid_row()

    def set_reduce_motion(self, enabled: bool) -> None:
        for card in (self.flow_card, self.trend_card, self.diary_card, self.retry_gauge, self.stats_card):
            card.set_reduce_motion(enabled)
        for step in self.steps:
            step.set_reduce_motion(enabled)

    def _toggle_chart(self, checked: bool) -> None:
        self.chart.setVisible(checked)
        self.toggle.setText("收起趋势图" if checked else "展开趋势图")
        self.toggle.setIcon(glyph_icon("chevron_up" if checked else "chevron_down", "#0D5C43" if checked else "#184639", 13))

    def set_history_preview(self, series, *, parameters=None, events=(), latest_today=None) -> None:
        if series is not None:
            self.trend_preview.show_series(series, parameters=parameters, events=events)
        else:
            self.trend_preview.clear()
        if latest_today:
            rows = [
                (f"{local_time(ev['utc'], date=False)} · {ev['title']}", "本地已记录设备事件", "", "normal", "已记录", "")
                for ev in latest_today[:6]
            ]
            self._care_diary.set_rows(rows)
        elif latest_today is not None:
            self._care_diary.set_rows([])

    def clear_history_preview(self) -> None:
        self.trend_preview.clear()
        self._care_diary.set_rows([])

    def set_snapshot(self, view, online: bool) -> None:
        s = view.status if view else None
        p = view.parameters if view else None
        state = interpret(
            s,
            online=online,
            parameters=p,
            progress=view.progress if view else None,
        )
        for i, step in enumerate(self.steps):
            is_cur = bool(online and (not state.paused) and i == state.phase)
            is_done = bool(online and (not state.paused) and state.phase > i)
            step.set_step_state(current=is_cur, done=is_done, paused=bool(online and state.paused))
            self._step_checks[i].setVisible(is_done)
        if online and state.paused:
            self.paused_banner_label.setText(f"自动养护已暂停（保护／设置中）：{state.title}")
            self.paused_banner.show()
            self.phase.setText(f"当前暂停原因：{state.explanation}")
            self.phase_pill.setText("保护暂停中")
            self.phase_pill.setProperty("tone", "fault" if state.tone == "fault" else "hot")
        elif online:
            self.paused_banner.hide()
            self.phase.setText("当前：" + state.title)
            if s and s.pump:
                self.phase_pill.setText(f"当前：正在安全补水 · 剩 {s.pump_left / 100:.1f}s")
                self.phase_pill.setProperty("tone", "aqua")
            else:
                self.phase_pill.setText("当前：" + state.title[:14])
                self.phase_pill.setProperty("tone", "normal")
        else:
            self.paused_banner.hide()
            self.phase.setText("当前设备状态未知，以上流程尚未确认。")
            self.phase_pill.setText("当前未知")
            self.phase_pill.setProperty("tone", "offline")
        repolish(self.phase_pill)

        if online and s:
            self.retry_gauge.set_round_state(
                online=True,
                attempts=s.attempts,
                retry_max=p.retry_max if p else 3,
                retry_lock=bool(s.retry_lock),
                cooldown=s.cooldown,
                gap_minutes=p.gap if p else 10,
                paused=state.paused,
            )
        else:
            self.retry_gauge.set_round_state(online=False)

    def set_today_stats(self, stats: dict) -> None:
        comp = stats.get("complete_watering", 0)
        starts = stats.get("starts_received", 0)
        incomp = stats.get("incomplete_watering", 0)
        secs = stats.get("today_monitored_seconds", 0)
        gaps = stats.get("today_gaps", 0)
        self._stat_complete[1].setText(f"{comp} 次")
        self._stat_starts[1].setText(f"{starts} 次")
        hrs = secs // 3600
        mins = (secs % 3600) // 60
        self._stat_duration[1].setText(f"{hrs}时 {mins:02d}分" if hrs > 0 else f"{mins}分 {secs % 60:02d}秒")
        self._stat_gaps[1].setText(f"{gaps} 次")
        self.count.setText(
            f"今日完整浇水 {comp} 次 · 开泵 {starts} 次 · 待确认 {incomp} 条 · 累计监测 {hrs}时{mins}分{secs % 60:02d}秒"
        )

    def reset_today_stats(self) -> None:
        self._stat_complete[1].setText("0 次")
        self._stat_starts[1].setText("0 次")
        self._stat_duration[1].setText("0分")
        self._stat_gaps[1].setText("0 次")
        self.count.setText("此来源今日尚无已确认的完整记录。")
        self.coverage.setText("监测覆盖：尚无记录")

    def set_watering(self, page) -> None:
        rows = []
        for row in page.rows:
            complete = bool(row["complete"]) and row.get("pulse_seconds") is not None
            src = SOURCE_NAMES.get(row["source"], "来源未知")
            title = f"{local_time(row['start_utc'] or row['end_utc'], date=False)} · {src}"
            body = f"时长 {row['duration']:g} 秒 · {row['reason']}" if complete else "记录不完整 · " + row["reason"]
            temp_txt = f"{row['temperature']:g}°C" if row["temperature"] is not None else "温度未知"
            adc_txt = f"ADC {row['adc']}" if row["adc"] is not None else "ADC未知"
            foot = f"{temp_txt}  |  {adc_txt}"
            tone = "hot" if (not complete or row.get("source") == 1) else "normal"
            badge = "记录完整" if complete else "待确认"
            ico = "v4_nav_care" if complete else "stat_inspect"
            rows.append((title, body, foot, tone, badge, ico))
        self.watering.set_rows(rows)


class RemindersPage(QWidget):
    """Gentle Semantic-Stripe Reminders Timeline in V4.0 luminous frosted glass."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self.card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        box = QVBoxLayout(self.card)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        hdr.addWidget(_ico("v4_nav_reminders", 30, fallback_glyph="bell_line"))
        hdr.addWidget(label("温和提醒时间轴", "heading"), 1)
        self.context = label("收到时间以电脑时间为准；失联后需重新确认状态。", "caption")
        hdr.addWidget(self.context)
        box.addLayout(hdr)

        self.rows = HistoryList("选定区间内还没有收到提醒记录，一切安稳。")
        box.addWidget(self.rows)

        self.pager = Pager()
        box.addWidget(self.pager)
        layout.addWidget(self.card)

    def set_reduce_motion(self, enabled: bool) -> None:
        self.card.set_reduce_motion(enabled)

    def set_reminders(self, page) -> None:
        rows = []
        for row in page.rows:
            key = row.get("key") or ""
            is_discrete = key in ("pc_clock", "event_loss", "restart")
            if is_discrete:
                state = "离散通知"
                tone = "offline"
                ico = "v4_act_connect"
            else:
                state = {
                    1: "留意通风" if key == "high" else ("需检查装置" if key in ("retry", "temp_fault", "soil_fault") else "持续存在"),
                    0: "已确认解除",
                    -1: "待重新确认",
                }.get(row["active"], "状态未知")
                if row["active"] == 0:
                    tone = "cleared"
                    ico = "stat_cold" if key == "low" else "step_recheck"
                elif key in ("temp_fault", "soil_fault", "retry"):
                    tone = "fault"
                    ico = "v4_nav_care" if key == "retry" else "stat_inspect"
                elif key == "low":
                    tone = "cold"
                    ico = "stat_cold"
                elif key == "high":
                    tone = "hot"
                    ico = "v4_stat_temp"
                else:
                    tone = "offline"
                    ico = "v4_act_connect"
            first_seen = row.get("first_seen_utc") or row.get("started_utc")
            last_conf = row.get("last_confirmed_utc") or row.get("updated_utc")
            cleared = row.get("cleared_utc") or row.get("ended_utc")
            src_label = REMINDER_SOURCE_LABELS.get(row.get("source") or "", "状态观察")
            gap_cnt = row.get("gap_count") or 0
            title = f"{local_time(first_seen)} · {row['title']}"
            body = row["explanation"] + (f" ｜ {row['action']}" if row["action"] else "")
            parts = [f"首次 {local_time(first_seen)}", f"最近确认 {local_time(last_conf)}"]
            if cleared and not is_discrete:
                parts.append(f"解除 {local_time(cleared)}")
            if gap_cnt > 0:
                parts.append(f"失联 {gap_cnt} 次")
            parts.append(src_label)
            rows.append((title, body, " · ".join(parts), tone, state, ico))
        self.rows.set_rows(rows)


class HelpPage(QWidget):
    """Help & Device Details page in CareBloom V4.0 luminous glass aesthetic."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self.key_guide = PhysicalKeyGuideWidget()
        layout.addWidget(self.key_guide)

        self._split = QGridLayout()
        self._split.setHorizontalSpacing(14)
        self._split.setVerticalSpacing(14)

        # Left: Collapsible Accordion FAQ
        self.faq_card = WarmGlassCard(clickable=False, radius=24, tint="glass_white")
        faq_box = QVBoxLayout(self.faq_card)
        faq_box.setContentsMargins(20, 18, 20, 18)
        faq_box.setSpacing(10)

        fq_hdr = QHBoxLayout()
        fq_hdr.setSpacing(10)
        fq_hdr.addWidget(_ico("v4_nav_help", 28, fallback_glyph="help_line"))
        fq_hdr.addWidget(label("常见养护问答", "heading"), 1)
        fq_hdr.addWidget(label("点击展开说明", "caption"))
        faq_box.addLayout(fq_hdr)

        sections = [
            (
                "先连接设备（沿用 HC-05 2400bps）",
                "沿用已配对的 HC-05，在连接窗口选择对应 SPP COM 口。新版 V1.0.5 两种晶振均使用 2400bps，无需重新配模块；旧版 11.0592MHz 遥测固件才用 9600bps。",
            ),
            (
                "为什么此时不自动浇水？",
                "可能正等待土壤吸收、确认持续干燥、冷启动检温，或处于低温保护、探头故障、次数限制与本地设置中。高温不会单独触发浇水；无水位传感器，次数限制不代表水箱缺水。",
            ),
            (
                "设备时间与断电参数说明",
                "老年人版不使用 DS1302 与 24C02，软件时钟上电从 12:00:00 起算；参数保存在设备 RAM 中，断电恢复默认。本地历史使用电脑收到时间，未连接时段不虚构补齐。",
            ),
        ]
        for idx, (q_title, q_text) in enumerate(sections):
            btn = TactileCeramicButton(q_title)
            btn.setCheckable(True)
            btn.setProperty("role", "faqToggle")
            btn.setIcon(glyph_icon("chevron_down" if idx == 0 else "chevron_right", "#0D5C43" if idx == 0 else "#3A5A52", 15))
            btn.setIconSize(QSize(15, 15))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            ans = label(q_text, "secondary")
            ans.setStyleSheet(
                "background: rgba(246, 254, 251, 215); border: 1px solid rgba(190, 232, 222, 210); border-radius: 14px; "
                "padding: 11px 14px; font-size: 14px; color: #2D4E45;"
            )
            ans.setVisible(idx == 0)
            btn.setChecked(idx == 0)
            btn.toggled.connect(
                lambda checked, b=btn, a=ans: (
                    a.setVisible(checked),
                    b.setIcon(glyph_icon("chevron_down" if checked else "chevron_right", "#0D5C43" if checked else "#3A5A52", 15)),
                )
            )
            faq_box.addWidget(btn)
            faq_box.addWidget(ans)
        faq_box.addStretch(1)

        # Right: Modular Device Parameters (2x2 tiles) + 3-Button Bottom Row
        self.param_card = WarmGlassCard(clickable=False, radius=24, tint="bento_aqua")
        p_box = QVBoxLayout(self.param_card)
        p_box.setContentsMargins(20, 18, 20, 18)
        p_box.setSpacing(12)

        p_hdr = QHBoxLayout()
        p_hdr.setSpacing(10)
        p_hdr.addWidget(_ico("stat_archive", 26))
        p_hdr.addWidget(label("当前设备参数 · 只读", "heading"), 1)

        self.export_type = QComboBox()
        for title_e, key in (("导出：原始采样", "samples"), ("导出：浇水记录", "watering"), ("导出：设备事件", "events"), ("导出：提醒记录", "reminders")):
            self.export_type.addItem(title_e, key)
        self.export_type.setAccessibleName("历史导出类型")
        self.export_type.setMinimumHeight(36)
        self.export_type.setMaximumWidth(168)
        p_hdr.addWidget(self.export_type)
        p_box.addLayout(p_hdr)

        p_grid = QGridLayout()
        p_grid.setHorizontalSpacing(10)
        p_grid.setVerticalSpacing(10)
        self._p_temp = self._make_param_tile("v4_stat_temp", "温控保护", "待读取参数")
        self._p_water = self._make_param_tile("v4_nav_care", "补水守护", "待读取参数")
        self._p_soil = self._make_param_tile("v4_stat_soil", "干湿阈值", "待读取参数")
        self._p_fw = self._make_param_tile("v4_act_connect", "存储与固件", "RAM断电恢复 · 待读取")
        p_grid.addWidget(self._p_temp[0], 0, 0)
        p_grid.addWidget(self._p_water[0], 0, 1)
        p_grid.addWidget(self._p_soil[0], 1, 0)
        p_grid.addWidget(self._p_fw[0], 1, 1)
        p_box.addLayout(p_grid)

        self.parameters = label("尚未读取当前设备参数。可使用左侧「蓝牙遥控」或设备实体按键调整。", "caption")
        self.profile = label("设备档案尚未选择。", "caption")
        p_box.addWidget(self.parameters)
        p_box.addWidget(self.profile)

        self.diagnostics = label("尚无诊断数据。", "caption")
        self.diagnostics.setStyleSheet(
            "background: rgba(255, 255, 255, 220); border: 1px solid rgba(190, 228, 222, 220); border-radius: 14px; "
            "padding: 10px 12px; font-size: 13px; color: #2D4E45;"
        )
        self.diagnostics.hide()
        p_box.addWidget(self.diagnostics)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.advanced = button("展开工程诊断", role="utilPill")
        self.advanced.setMinimumHeight(48)
        self.advanced.setIcon(glyph_icon("chevron_down", "#184639", 15))
        self.advanced.setIconSize(QSize(15, 15))
        self.advanced.setCheckable(True)
        self.advanced.toggled.connect(self._toggle_diagnostics)

        self.export_button = button("导出 CSV", primary=True)
        self.export_button.setMinimumHeight(50)
        self.export_button.setIcon(glyph_icon("download", "#FFFFFF", 17))
        self.export_button.setIconSize(QSize(17, 17))

        self.export_cancel = button("取消导出", role="utilPill")
        self.export_cancel.setMinimumHeight(48)
        self.export_cancel.hide()

        self.data_button = button("备份与诊断包", role="utilPill")
        self.data_button.setMinimumHeight(48)
        self.data_button.setIcon(asset_icon("stat_archive", 20))
        self.data_button.setIconSize(QSize(20, 20))

        btn_row.addWidget(self.advanced, 1)
        btn_row.addWidget(self.export_button, 1)
        btn_row.addWidget(self.export_cancel, 0)
        btn_row.addWidget(self.data_button, 1)
        p_box.addLayout(btn_row)

        self.export_status = label("导出范围与今日节律／提醒页相同，仅存本地绝不上传云端。", "caption")
        p_box.addWidget(self.export_status)

        self._place_split()
        layout.addLayout(self._split)

    def _make_param_tile(self, ico_name: str, title_txt: str, val_txt: str) -> tuple[QFrame, QLabel]:
        tile = QFrame()
        tile.setProperty("role", "paramTile")
        hl = QHBoxLayout(tile)
        hl.setContentsMargins(13, 11, 13, 11)
        hl.setSpacing(10)
        hl.addWidget(_ico(ico_name, 30), 0, Qt.AlignmentFlag.AlignVCenter)
        v = QVBoxLayout()
        v.setSpacing(2)
        t = label(title_txt)
        t.setStyleSheet("font-size: 15px; font-weight: 800; color: #0F2B23;")
        val = label(val_txt, "caption")
        val.setStyleSheet("font-size: 13px; color: #36574E;")
        v.addWidget(t)
        v.addWidget(val)
        hl.addLayout(v, 1)
        return tile, val

    def _place_split(self) -> None:
        narrow = bool(self.width() and self.width() < 880)
        self._split.removeWidget(self.faq_card)
        self._split.removeWidget(self.param_card)
        if narrow:
            self._split.addWidget(self.faq_card, 0, 0)
            self._split.addWidget(self.param_card, 1, 0)
            self._split.setColumnStretch(0, 1)
            self._split.setColumnStretch(1, 0)
        else:
            self._split.addWidget(self.faq_card, 0, 0)
            self._split.addWidget(self.param_card, 0, 1)
            self._split.setColumnStretch(0, 5)
            self._split.setColumnStretch(1, 6)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_split"):
            self._place_split()

    def set_reduce_motion(self, enabled: bool) -> None:
        for card in (self.key_guide, self.faq_card, self.param_card):
            card.set_reduce_motion(enabled)

    def _toggle_diagnostics(self, checked: bool) -> None:
        self.diagnostics.setVisible(checked)
        self.advanced.setText("收起工程诊断" if checked else "展开工程诊断")
        self.advanced.setIcon(glyph_icon("chevron_up" if checked else "chevron_down", "#0D5C43" if checked else "#184639", 15))

    def set_details(self, view, statistics, root, profile_name, profile_id, demo) -> None:
        s, p, progress = (view.status, view.parameters, view.progress) if view else (None, None, None)
        if p:
            dir_short = "高值干" if p.high_dry else "低值干"
            self._p_temp[1].setText(f"低 {p.low}℃ · 高 {p.high}℃ · 回差 {p.hysteresis_raw / 16:g}℃")
            self._p_water[1].setText(f"限 {p.seconds}秒 · 等 {p.gap}分 · 至多 {p.retry_max}次")
            self._p_soil[1].setText(f"干 {p.dry_limit} · 湿 {p.wet_limit} · {dir_short}")
            self._p_fw[1].setText(f"RAM断电恢复 · V{p.version_major}.{p.version_minor}.{p.version_patch}")
            prefix = "上次读取参数（当前设备状态未知）：" if not view.quality.live else "已生效参数："
            self.parameters.setText(
                f"{prefix}温确 {p.confirm_ticks / 100:g}s / 干确 {p.dry_confirm_ticks / 100:g}s / 新鲜度 {p.fresh_ticks / 100:g}s · 代次 {p.param_revision}"
            )
        else:
            self._p_temp[1].setText("待读取参数")
            self._p_water[1].setText("待读取参数")
            self._p_soil[1].setText("待读取参数")
            self._p_fw[1].setText("RAM断电恢复 · 待读取")
            self.parameters.setText("尚未读取与当前设备状态匹配的参数。可使用蓝牙按键或设备实体按键调整。")

        self.profile.setText(
            f"当前档案：{profile_name}（{'演示数据' if demo else '真实设备'} · 协议 0x21）｜ 本地ID：{profile_id}"
        )
        received = local_time(view.received_utc) if view and view.received_utc else "无"
        text = [
            f"最近有效状态收到：{received} ｜ 接收质量：{view.quality.label if view else '尚未连接'}",
            f"有效帧 {statistics.get('received', 0)} · CRC错 {statistics.get('crc_errors', 0)} · 丢帧估计 {statistics.get('sequence_gaps', 0)} · 跳变 {statistics.get('discontinuities', 0)}",
            f"Office误连帧 {statistics.get('office_frames', 0)} · 来源拒收 {statistics.get('source_errors', 0)} · 重复 {statistics.get('duplicates', 0)} · 字段错 {statistics.get('malformed', 0)}",
        ]
        if s:
            text += [
                f"温度驱动：{TEMP_STATUS.get(s.temp_status, '未知')}（temp_ok={int(s.temp_ok)} soil_ok={int(s.soil_ok)} warm={int(s.warm_ready)}）",
                f"原始温度 {s.temp_raw}/16℃ · 原始ADC {s.raw} · 软件时间 {s.software_time}",
                f"物理泵 {int(s.pump)} · 控泵 {(s.outputs >> 1) & 1} · 门槛 {(s.allowance >> 7) & 1} · 阻止掩码 0x{s.allowance & 127:02X}",
                f"uptime {s.uptime}×10ms · 丢失事件 {'≥' if s.lost_events == 65535 else ''}{s.lost_events} · 温模 {s.temp_mode}",
            ]
        if progress:
            text += [
                f"报告年龄：温 {progress.temp_report_age / 100:g}s / 土 {progress.soil_report_age / 100:g}s · 进度tick {progress.uptime}",
            ]
        text.append("DS1302／24C02：老年人版不使用；V1.0.5 支持蓝牙实体按键，参数存 RAM。")
        self.diagnostics.setText("\n".join(text))
