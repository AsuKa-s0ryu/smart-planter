"""CareBloom V2.0 four elder-friendly pages: Botanical Hero, 5-Stage Flow + 3-Retry Gauge, Timeline Cards, S1-S4 Guide."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from charts.widget import TrendCharts
from protocol.frame import SOURCE_NAMES
from services.care_state import SOIL_NAMES, TEMP_STATUS, interpret
from ui.care_widgets import PhysicalKeyGuideWidget, RetryRoundGauge
from ui.components import HistoryList, Pager, TONE_ICON_COLORS, button, duration, icon_pixmap, label, local_time, panel
from ui.plant_scene import BotanicalCareScene
from ui.theme import repolish

REMINDER_SOURCE_LABELS = {
    "device_status": "设备实时状态",
    "device_event": "设备事件帧",
    "communication": "蓝牙通信监测",
    "pc_clock": "电脑时间监测",
}


class HomePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)

        # Hero Care Panel: Responsive 2-column (BotanicalCareScene on left + Clear Conclusion & Next Step on right)
        self.status_panel, status_layout = panel("status")
        status_layout.setContentsMargins(22, 18, 22, 18)
        status_layout.setSpacing(12)

        self.hero_grid = QGridLayout()
        self.hero_grid.setHorizontalSpacing(22)
        self.hero_grid.setVerticalSpacing(14)

        self.plant_scene = BotanicalCareScene()
        self.hero_text_box = QWidget()
        hero_text_layout = QVBoxLayout(self.hero_text_box)
        hero_text_layout.setContentsMargins(0, 0, 0, 0)
        hero_text_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(14)
        self.status_icon = QLabel()
        self.status_icon.setFixedSize(48, 48)
        self.title = label("暂时无法获取设备数据，当前状态未知。", "stateTitle")
        self.title.setAccessibleName("当前养护结论")
        header.addWidget(self.status_icon, 0, Qt.AlignTop)
        header.addWidget(self.title, 1)
        hero_text_layout.addLayout(header)

        self.explanation = label()
        self.action = label("", "actionStrip")
        self.details = label()
        hero_text_layout.addWidget(self.explanation)
        hero_text_layout.addWidget(self.action)
        hero_text_layout.addWidget(self.details)
        hero_text_layout.addStretch(1)

        self._place_hero()
        status_layout.addLayout(self.hero_grid)
        layout.addWidget(self.status_panel)

        # Large Environmental Readings Card
        self.readings, readings_layout = panel()
        grid = QGridLayout()
        grid.setHorizontalSpacing(34)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        t_hdr = QHBoxLayout()
        t_hdr.addWidget(label("当前温度"))
        t_hdr.addStretch(1)
        self.temp_pill = label("等待数据", "secondary")
        self.temp_pill.setProperty("pill", True)
        t_hdr.addWidget(self.temp_pill)
        grid.addLayout(t_hdr, 0, 0)

        s_hdr = QHBoxLayout()
        s_hdr.addWidget(label("土壤状态"))
        s_hdr.addStretch(1)
        self.soil_pill = label("等待数据", "secondary")
        self.soil_pill.setProperty("pill", True)
        s_hdr.addWidget(self.soil_pill)
        grid.addLayout(s_hdr, 0, 1)

        self.temperature = label("—", "temperature")
        self.soil = label("暂不可用", "soil")
        grid.addWidget(self.temperature, 1, 0)
        grid.addWidget(self.soil, 1, 1)
        self.temp_note = label("等待有效设备数据", "secondary")
        self.soil_note = label("以设备真实干湿状态为准", "secondary")
        grid.addWidget(self.temp_note, 2, 0)
        grid.addWidget(self.soil_note, 2, 1)
        readings_layout.addLayout(grid)

        self.auto = label("自动养护状态：当前未知")
        self.auto.setStyleSheet("padding-top:6px; font-weight:600; color:#24392E;")
        readings_layout.addWidget(self.auto)
        layout.addWidget(self.readings)

        recent, recent_layout = panel()
        recent_layout.addWidget(label("最近收到的养护事件", "heading"))
        self.latest = label("本软件尚未收到可确认的设备事件。")
        self.latest_note = label("只记录软件已监测期间；没有连接的时段可能存在记录缺失。", "secondary")
        recent_layout.addWidget(self.latest)
        recent_layout.addWidget(self.latest_note)
        layout.addWidget(recent)
        self.set_snapshot(None, False)

    def _place_hero(self):
        narrow = bool(self.width() and self.width() < 800)
        self.hero_grid.removeWidget(self.plant_scene)
        self.hero_grid.removeWidget(self.hero_text_box)
        if narrow:
            self.hero_grid.addWidget(self.plant_scene, 0, 0, Qt.AlignHCenter)
            self.hero_grid.addWidget(self.hero_text_box, 1, 0)
            self.hero_grid.setColumnStretch(0, 1)
            self.hero_grid.setColumnStretch(1, 0)
        else:
            self.hero_grid.addWidget(self.plant_scene, 0, 0, Qt.AlignTop)
            self.hero_grid.addWidget(self.hero_text_box, 0, 1)
            self.hero_grid.setColumnStretch(0, 0)
            self.hero_grid.setColumnStretch(1, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "hero_grid"):
            self._place_hero()

    def set_reduce_motion(self, enabled: bool):
        self.plant_scene.set_reduce_motion(enabled)

    def set_snapshot(self, view, online):
        s = view.status if view else None
        p = view.parameters if view else None
        state = interpret(
            s,
            online=online,
            parameters=p,
            progress=view.progress if view else None,
        )
        self.status_panel.setProperty("tone", state.tone)
        repolish(self.status_panel)
        self.action.setProperty("tone", state.tone)
        repolish(self.action)

        icon_name = (
            "watering" if state.key == "watering" else
            "clock" if state.key == "cooldown" else
            state.tone if state.tone in ("cold", "hot", "fault", "offline") else "normal"
        )
        icon_color = TONE_ICON_COLORS.get(state.tone, "#356349")
        self.status_icon.setPixmap(icon_pixmap(icon_name, color=icon_color, size=48))
        self.title.setText(state.title)
        self.explanation.setText(state.explanation)
        self.action.setText("下一步：" + state.action)
        additional = [
            text for text in state.details
            if text != state.title
            and not text.startswith(state.title + "（")
            and not (state.key == "retry" and text.startswith("补水限制操作："))
        ]
        self.details.setText("\n".join(additional))
        self.details.setVisible(bool(additional))

        # Drive BotanicalCareScene strictly from real controller state!
        self.plant_scene.set_care_state(
            online=bool(online and s),
            state_key=state.key,
            tone=state.tone,
            paused=state.paused,
            pump=bool(s.pump) if (online and s) else False,
            pump_left_s=(s.pump_left / 100.0) if (online and s and s.pump) else 0.0,
            pump_max_s=float(s.pulse_seconds or (p.seconds if p else 5)) if (online and s) else 5.0,
            cooldown=int(s.cooldown) if (online and s) else 0,
            temp_mode=int(s.temp_mode) if (online and s) else 0,
        )

        if online and s:
            self.temperature.setText(f"{s.temp_c:.1f} ℃" if s.temp_c is not None else "—")
            self.soil.setText(SOIL_NAMES[s.soil] if s.soil_ok else "暂不可用")
            if s.temp_ok:
                t_pill_txt, t_pill_tone = (
                    ("低温保护", "cold") if s.temp_mode == 1 else
                    ("温度偏高", "hot") if s.temp_mode == 2 else
                    ("温度正常", "normal")
                )
                self.temp_note.setText(TEMP_STATUS.get(s.temp_status, "温度采样正常"))
            else:
                t_pill_txt, t_pill_tone = ("温度异常", "fault")
                self.temp_note.setText(
                    "温度采样超过2.5秒未更新（已过期）" if (s.meta & 8)
                    else TEMP_STATUS.get(s.temp_status, "设备控制器判定温度无效")
                )
            self.temp_pill.setText(t_pill_txt)
            self.temp_pill.setProperty("tone", t_pill_tone)
            repolish(self.temp_pill)

            if s.soil_ok:
                s_pill_txt, s_pill_tone = (
                    ("土壤偏干", "hot") if s.soil == 1 else
                    ("土壤湿润", "normal") if s.soil == 3 else
                    ("土壤适中", "normal")
                )
                self.soil_note.setText("原始值与阈值可在设备详情查看；不是含水率百分比。")
            else:
                s_pill_txt, s_pill_tone = ("检测异常", "fault")
                self.soil_note.setText(
                    "土壤采样超过2.5秒未更新（已过期）" if (s.meta & 16)
                    else "土壤ADC读取无效，请检查探头连接。"
                )
            self.soil_pill.setText(s_pill_txt)
            self.soil_pill.setProperty("tone", s_pill_tone)
            repolish(self.soil_pill)

            self.auto.setText(
                "自动养护状态：" + (
                    "正在补水" if s.pump else
                    "保护暂停（等待吸收倒计时继续中）" if state.paused and s.cooldown else
                    "等待土壤吸收" if s.cooldown else
                    "本地设置中" if s.setup else
                    "保护暂停" if state.paused else
                    "确认持续干燥" if s.dry_pending and not s.demand else
                    "自动检查植物状态"
                )
            )
        else:
            self.temperature.setText("—")
            self.soil.setText("暂不可用")
            for pill in (self.temp_pill, self.soil_pill):
                pill.setText("当前未知")
                pill.setProperty("tone", "offline")
                repolish(pill)
            last_ts = f"（{local_time(view.received_utc)}）" if view and view.received_utc else ""
            if s and s.temp_c is not None:
                self.temp_note.setText(f"上次收到：{s.temp_c:.1f}℃{last_ts}（历史值，当前未知）")
            elif view and view.received_utc:
                self.temp_note.setText(f"上次收到有效数据：{local_time(view.received_utc)}（当前状态未知）")
            else:
                self.temp_note.setText("等待有效设备数据")
            self.soil_note.setText("当前状态未知，请检查设备连接。")
            self.auto.setText("自动养护状态：当前未知")


class CarePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)

        # 5-Stage Auto-Care Flow Card with explicit Paused/Protection Banner (E-08)
        flow_card, flow_box = panel()
        flow_box.addWidget(label("自动养护五步流程", "heading"))
        self.paused_banner = QFrame()
        self.paused_banner.setProperty("role", "pausedBanner")
        pb_l = QVBoxLayout(self.paused_banner)
        pb_l.setContentsMargins(14, 10, 14, 10)
        self.paused_banner_label = label("当前处于保护或暂停状态，自动浇水步骤未运行。")
        self.paused_banner_label.setStyleSheet("font-weight:600; color:#7A440C;")
        pb_l.addWidget(self.paused_banner_label)
        self.paused_banner.hide()
        flow_box.addWidget(self.paused_banner)

        self.steps = []
        self.steps_layout = QGridLayout()
        self.steps_layout.setSpacing(10)
        step_defs = (
            ("1  检测植物", "读取温湿度"),
            ("2  确认干燥", "持续 10 秒"),
            ("3  安全补水", "硬限时保护"),
            ("4  等待吸收", "防过量浇水"),
            ("5  重新检查", "判断是否湿润"),
        )
        for title_s, sub_s in step_defs:
            step, inner = panel("step")
            inner.setContentsMargins(12, 12, 12, 12)
            inner.setSpacing(3)
            t = label(title_s)
            t.setStyleSheet("font-weight:700;")
            inner.addWidget(t)
            inner.addWidget(label(sub_s, "secondary"))
            self.steps.append(step)
        self._place_steps()
        flow_box.addLayout(self.steps_layout)
        self.phase = label("尚未获得设备当前阶段。")
        flow_box.addWidget(self.phase)
        layout.addWidget(flow_card)

        # Original 3-Retry Round Visual Gauge Card
        self.retry_gauge = RetryRoundGauge()
        self.round = self.retry_gauge.summary  # Backward-compatible attribute alias!
        layout.addWidget(self.retry_gauge)

        # Today Monitoring Stats Card
        stats_card, stats_box = panel()
        stats_box.addWidget(label("今日监测统计（仅统计本软件已监测时段）", "heading"))
        self.count = label("本软件今日尚无已确认的完整浇水记录。")
        self.coverage = label("监测覆盖：尚无记录", "secondary")
        stats_box.addWidget(self.count)
        stats_box.addWidget(self.coverage)
        layout.addWidget(stats_card)

        self.history_heading = label("收到的浇水记录", "heading")
        layout.addWidget(self.history_heading)
        self.watering = HistoryList("选定区间内没有收到可显示的浇水记录。这不代表设备全天没有浇水。")
        layout.addWidget(self.watering)
        self.pager = Pager()
        layout.addWidget(self.pager)

        self.toggle = button("展开温度与土壤趋势")
        self.toggle.setCheckable(True)
        self.chart = TrendCharts()
        self.chart.hide()
        self.toggle.toggled.connect(self._toggle_chart)
        layout.addWidget(self.toggle)
        layout.addWidget(self.chart)

    def _place_steps(self):
        cols = 3 if self.width() and self.width() < 760 else 5
        for c in range(5):
            self.steps_layout.setColumnStretch(c, 1 if c < cols else 0)
        for i, step in enumerate(self.steps):
            self.steps_layout.addWidget(step, i // cols, i % cols)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "steps_layout"):
            self._place_steps()

    def _toggle_chart(self, checked):
        self.chart.setVisible(checked)
        self.toggle.setText("收起温度与土壤趋势" if checked else "展开温度与土壤趋势")

    def set_snapshot(self, view, online):
        s = view.status if view else None
        p = view.parameters if view else None
        state = interpret(
            s,
            online=online,
            parameters=p,
            progress=view.progress if view else None,
        )
        for i, step in enumerate(self.steps):
            step.setProperty("current", online and (not state.paused) and i == state.phase)
            step.setProperty("paused", online and state.paused)
            repolish(step)
        if online and state.paused:
            self.paused_banner_label.setText(f"自动养护已暂停（保护／设置中）：{state.title}")
            self.paused_banner.show()
            self.phase.setText(f"当前暂停原因：{state.explanation}")
        else:
            self.paused_banner.hide()
            self.phase.setText("当前：" + state.title if online else "当前设备状态未知，以上流程尚未确认。")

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

    def set_today_stats(self, stats: dict):
        comp = stats.get("complete_watering", 0)
        starts = stats.get("starts_received", 0)
        incomp = stats.get("incomplete_watering", 0)
        secs = stats.get("today_monitored_seconds", 0)
        gaps = stats.get("today_gaps", 0)
        self.count.setText(
            f"今日已确认完整浇水：{comp} 次｜收到开泵事件：{starts} 次｜不完整／待确认记录：{incomp} 条\n"
            f"今日已监测累计约 {secs // 3600}小时{(secs % 3600) // 60}分{secs % 60:02d}秒｜通信中断／分段：{gaps} 次（未监测时段无法统计）"
        )

    def set_watering(self, page):
        rows = []
        for row in page.rows:
            complete = bool(row["complete"]) and row.get("pulse_seconds") is not None
            title = f"{local_time(row['start_utc'] or row['end_utc'])} 收到 · {SOURCE_NAMES.get(row['source'], '来源未知')}"
            body = f"实际设备时长：{row['duration']:g}秒；{row['reason']}" if complete else "记录不完整／尚待确认；" + row["reason"]
            context = "最近一次有效采样："
            context += f"{row['temperature']:g}℃" if row["temperature"] is not None else "温度未知"
            context += f"，原始ADC {row['adc']}" if row["adc"] is not None else "，ADC未知"
            foot = (
                f"设备tick：{row['start_tick'] if row['start_tick'] is not None else '未知'} → "
                f"{row['end_tick'] if row['end_tick'] is not None else '未知'}（10ms）；{context}。"
            )
            tone = "normal" if complete else "hot"
            rows.append((title, body, foot, tone))
        self.watering.set_rows(rows)


class RemindersPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(label("提醒记录", "heading"))
        self.context = label("提醒来自设备事件或有效状态的变化。收到时间使用电脑时间；失联后当前状态需重新确认。", "secondary")
        layout.addWidget(self.context)
        self.rows = HistoryList("选定区间内还没有收到提醒记录。")
        self.pager = Pager()
        layout.addWidget(self.rows)
        layout.addWidget(self.pager)

    def set_reminders(self, page):
        rows = []
        for row in page.rows:
            key = row.get("key") or ""
            is_discrete = key in ("pc_clock", "event_loss", "restart")
            if is_discrete:
                state = "离散通知（已记录）"
                tone = "offline"
            else:
                state = {1: "最近有效数据确认存在", 0: "已由有效数据确认解除", -1: "当前状态未知，等待复核"}.get(
                    row["active"], "状态未知"
                )
                if row["active"] == 0:
                    tone = "cleared"
                elif key in ("temp_fault", "soil_fault", "retry"):
                    tone = "fault"
                elif key == "low":
                    tone = "cold"
                elif key == "high":
                    tone = "hot"
                else:
                    tone = "offline"
            first_seen = row.get("first_seen_utc") or row.get("started_utc")
            last_conf = row.get("last_confirmed_utc") or row.get("updated_utc")
            cleared = row.get("cleared_utc") or row.get("ended_utc")
            src_label = REMINDER_SOURCE_LABELS.get(row.get("source") or "", "状态观察／通信记录")
            gap_cnt = row.get("gap_count") or 0
            title = f"{local_time(first_seen)} · {row['title']}"
            body = row["explanation"] + ("\n建议：" + row["action"] if row["action"] else "")
            parts = [state, f"首次发现 {local_time(first_seen)}", f"最近确认 {local_time(last_conf)}"]
            if cleared and not is_discrete:
                parts.append(f"确认解除 {local_time(cleared)}")
            if gap_cnt > 0:
                parts.append(f"期间经历 {gap_cnt} 次失联待复核")
            parts.append(f"来源：{src_label}")
            rows.append((title, body, "；".join(parts), tone))
        self.rows.set_rows(rows)


class HelpPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(label("使用帮助与设备详情", "heading"))

        # Original Interactive S1-S4 Hardware Button Guide
        self.key_guide = PhysicalKeyGuideWidget()
        layout.addWidget(self.key_guide)

        faq_card, faq_box = panel()
        sections = [
            ("先连接设备", "沿用已经配对和调好的 Office HC-05，在连接窗口选择对应SPP COM口。新版V1.0.5两种晶振均使用2400bps，无需重新配置模块。打开端口后还需等待有效Elderly数据；旧版11.0592MHz遥测固件才用9600bps。"),
            ("为什么不浇水", "可能正在等待土壤吸收、确认持续干燥、检查温度，或处于低温、传感器、次数限制与设置保护。以首页的实际原因及设备LCD为准。高温本身不会额外触发浇水。没有水位传感器，次数限制不能证明水箱缺水。"),
            ("设备时间与断电", "设备的软件时钟上电从12:00:00开始，不是准确日历；Elderly不使用DS1302和24C02。参数只在RAM，断电后恢复默认值。历史使用电脑收到时间，设备tick单独保存；未连接时段不会自动补齐。"),
        ]
        for title, text in sections:
            t_lbl = label(title, "heading")
            t_lbl.setStyleSheet("font-size:22px; font-weight:700;")
            faq_box.addWidget(t_lbl)
            faq_box.addWidget(label(text))
        layout.addWidget(faq_card)

        param_card, param_box = panel()
        param_box.addWidget(label("当前设备参数（只读）", "heading"))
        self.parameters = label("尚未读取当前设备参数。可在「今日养护」使用蓝牙按键进入设备设置。")
        param_box.addWidget(self.parameters)
        self.profile = label("设备档案尚未选择。", "secondary")
        param_box.addWidget(self.profile)
        self.advanced = button("展开工程诊断")
        self.advanced.setCheckable(True)
        self.diagnostics = label("尚无诊断数据。", "secondary")
        self.diagnostics.hide()
        self.advanced.toggled.connect(self._toggle_diagnostics)
        param_box.addWidget(self.advanced)
        param_box.addWidget(self.diagnostics)
        layout.addWidget(param_card)

        exp_card, exp_box = panel()
        exp_box.addWidget(label("本地历史导出与维护", "heading"))
        exp_box.addWidget(label("导出当前选择区间的数据，保留来源、档案、原始值与有效性。不会上传到云端。"))
        exports = QHBoxLayout()
        self.export_type = QComboBox()
        for title, key in (("原始采样", "samples"), ("浇水记录", "watering"), ("设备事件", "events"), ("提醒记录", "reminders")):
            self.export_type.addItem(title, key)
        self.export_type.setAccessibleName("历史导出类型")
        self.export_button = button("导出CSV", primary=True)
        self.export_cancel = button("取消导出")
        self.export_cancel.hide()
        self.data_button = button("数据备份、归档与诊断包")
        exports.addWidget(self.export_type, 1)
        exports.addWidget(self.export_button)
        exports.addWidget(self.export_cancel)
        exports.addWidget(self.data_button)
        exp_box.addLayout(exports)
        self.export_status = label("导出范围与今日养护／提醒页的记录区间相同。", "secondary")
        exp_box.addWidget(self.export_status)
        layout.addWidget(exp_card)

    def _toggle_diagnostics(self, checked):
        self.diagnostics.setVisible(checked)
        self.advanced.setText("收起工程诊断" if checked else "展开工程诊断")

    def set_details(self, view, statistics, root, profile_name, profile_id, demo):
        s, p, progress = (view.status, view.parameters, view.progress) if view else (None, None, None)
        if p:
            direction = "原始ADC越大越干" if p.high_dry else "原始ADC越小越干，使用255－原始ADC作比较"
            self.parameters.setText(
                f"低温阈值 {p.low}℃；高温阈值 {p.high}℃；温度回差 {p.hysteresis_raw / 16:g}℃\n"
                f"单次浇水上限 {p.seconds}秒；停泵后等待 {p.gap}分钟；本轮最多 {p.retry_max}次（含手动）\n"
                f"干燥阈值 {p.dry_limit}；湿润阈值 {p.wet_limit}（归一化干燥度ADC）；{direction}\n"
                f"温度确认 {p.confirm_ticks / 100:g}秒；连续干燥确认 {p.dry_confirm_ticks / 100:g}秒；采样新鲜度 {p.fresh_ticks / 100:g}秒\n"
                f"固件 {p.version_major}.{p.version_minor}.{p.version_patch} Telemetry；参数代次 {p.param_revision}；参数快照tick {p.uptime}\n"
                "此处显示已生效参数；可在今日养护使用蓝牙按键修改，重启恢复默认。"
            )
            if not view.quality.live:
                self.parameters.setText("以下为上次读取的参数，当前设备状态未知。\n" + self.parameters.text())
        else:
            self.parameters.setText("尚未读取与当前设备状态匹配的参数。\n可在今日养护使用蓝牙按键，或使用设备实体按键修改。")
        self.profile.setText(
            f"来源：{'演示数据' if demo else '真实设备入口'}；产品2／协议1\n设备名称：{profile_name}\n"
            f"本地档案ID：{profile_id}（不是硬件唯一ID）\n数据目录：{root}"
        )
        received = local_time(view.received_utc) if view and view.received_utc else "无"
        text = [
            f"最近有效状态收到时间：{received}",
            f"接收质量：{view.quality.label if view else '尚未连接'}",
            f"有效帧 {statistics.get('received', 0)}；CRC错误 {statistics.get('crc_errors', 0)}；丢帧估计 {statistics.get('sequence_gaps', 0)}；序号跳变 {statistics.get('discontinuities', 0)}",
            f"Office帧 {statistics.get('office_frames', 0)}；来源拒收 {statistics.get('source_errors', 0)}；重复帧 {statistics.get('duplicates', 0)}；字段错误 {statistics.get('malformed', 0)}",
        ]
        if s:
            text += [
                f"温度驱动：{TEMP_STATUS.get(s.temp_status, '未知')}；temp_ok={int(s.temp_ok)}、soil_ok={int(s.soil_ok)}、warm_ready={int(s.warm_ready)}",
                f"原始温度 {s.temp_raw}/16℃；原始ADC {s.raw}；软件时间 {s.software_time}（辅助参考）",
                f"物理泵 {int(s.pump)}；控制器泵 {(s.outputs >> 1) & 1}；允许门槛 {(s.allowance >> 7) & 1}；阻止掩码0x{s.allowance & 127:02X}",
                f"uptime {s.uptime}×10ms；事件丢失 {'至少' if s.lost_events == 65535 else ''}{s.lost_events}；当前温度模式 {s.temp_mode}、确认 {int(s.temp_pending)}、目标 {s.temp_target}",
            ]
        if progress:
            text += [
                f"最近控制采样报告年龄：温度 {progress.temp_report_age / 100:g}秒、土壤 {progress.soil_report_age / 100:g}秒。失败报告也会更新年龄，年龄小不代表测量有效。",
                f"进度快照tick {progress.uptime}；温度确认剩余 {'未进行' if progress.temp_remaining == 65535 else str(progress.temp_remaining / 100) + '秒'}；干燥确认剩余 {'未进行' if progress.dry_remaining == 65535 else str(progress.dry_remaining / 100) + '秒'}",
            ]
        text.append("DS1302／24C02：此固件不使用；V1.0.5支持蓝牙实体按键，参数与时钟保存在RAM。")
        self.diagnostics.setText("\n".join(text))
