from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from charts.widget import TrendCharts
from protocol.frame import SOURCE_NAMES
from services.care_state import SOIL_NAMES, TEMP_STATUS, interpret
from ui.components import HistoryList, Pager, button, duration, icon_pixmap, label, local_time, panel
from ui.theme import repolish


class HomePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        self.status_panel, status_layout = panel("status")
        header = QHBoxLayout()
        header.setSpacing(18)
        self.status_icon = QLabel()
        self.status_icon.setFixedSize(56, 56)
        self.title = label("暂时无法获取设备数据，当前状态未知。", "stateTitle")
        self.title.setAccessibleName("当前养护结论")
        header.addWidget(self.status_icon, 0, Qt.AlignTop)
        header.addWidget(self.title, 1)
        status_layout.addLayout(header)
        self.explanation = label()
        self.action = label()
        self.action.setStyleSheet("font-weight:600;")
        self.details = label()
        status_layout.addWidget(self.explanation)
        status_layout.addWidget(self.action)
        status_layout.addWidget(self.details)
        layout.addWidget(self.status_panel)
        self.readings, readings_layout = panel()
        grid = QGridLayout()
        grid.setHorizontalSpacing(36)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.addWidget(label("当前温度"), 0, 0)
        grid.addWidget(label("土壤状态"), 0, 1)
        self.temperature = label("—", "temperature")
        self.soil = label("暂不可用", "soil")
        grid.addWidget(self.temperature, 1, 0)
        grid.addWidget(self.soil, 1, 1)
        self.temp_note, self.soil_note = label("等待有效设备数据", "secondary"), label("以设备真实干湿状态为准", "secondary")
        grid.addWidget(self.temp_note, 2, 0)
        grid.addWidget(self.soil_note, 2, 1)
        self.auto = label("自动养护状态：当前未知")
        readings_layout.addLayout(grid)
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

    def set_snapshot(self, view, online):
        s = view.status if view else None
        state = interpret(s, online=online, parameters=view.parameters if view else None,
                          progress=view.progress if view else None)
        self.status_panel.setProperty("tone", state.tone)
        repolish(self.status_panel)
        self.status_icon.setPixmap(icon_pixmap("watering" if state.key == "watering" else "clock" if state.key == "cooldown" else
                                              state.tone if state.tone in ("cold", "hot", "fault", "offline") else "normal", size=56))
        self.title.setText(state.title)
        self.explanation.setText(state.explanation)
        self.action.setText("下一步：" + state.action)
        additional = [text for text in state.details if text != state.title]
        self.details.setText("\n".join(additional))
        self.details.setVisible(bool(additional))
        if online and s:
            self.temperature.setText(f"{s.temp_c:.1f} ℃" if s.temp_c is not None else "—")
            self.soil.setText(SOIL_NAMES[s.soil] if s.soil_ok else "暂不可用")
            self.temp_note.setText(TEMP_STATUS[s.temp_status] if s.temp_ok else "设备控制器判定温度无效")
            self.soil_note.setText("原始值与阈值可在设备详情查看；不是含水率百分比。")
            self.auto.setText("自动养护状态：" + ("正在补水" if s.pump else "等待土壤吸收" if s.cooldown else
                             "本地设置中" if s.setup else "保护暂停" if not s.temp_ok or not s.soil_ok or not s.warm_ready or s.temp_mode == 1 or s.retry_lock else
                             "确认持续干燥" if s.dry_pending and not s.demand else "自动检查植物状态"))
        else:
            self.temperature.setText("—")
            self.soil.setText("暂不可用")
            self.temp_note.setText(f"上次收到：{s.temp_c:.1f}℃（历史值）" if s and s.temp_c is not None else "等待有效设备数据")
            self.soil_note.setText("当前状态未知，请检查设备连接。")
            self.auto.setText("自动养护状态：当前未知")


class CarePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        layout.addWidget(label("今日养护", "heading"))
        layout.addWidget(label("以下为本软件已监测期间收到的记录，未连接时段可能缺失。"))
        self.steps = []
        steps_layout = QGridLayout()
        steps_layout.setSpacing(10)
        for i, text in enumerate(("检测植物", "确认干燥", "补水", "等待吸收", "重新检查")):
            step, inner = panel("step")
            inner.setContentsMargins(12, 14, 12, 14)
            inner.addWidget(label(f"{i + 1}  {text}"))
            steps_layout.addWidget(step, 0, i)
            steps_layout.setColumnStretch(i, 1)
            self.steps.append(step)
        layout.addLayout(steps_layout)
        self.phase = label("尚未获得设备当前阶段。")
        self.count = label("本软件今日尚无已确认的完整浇水记录。")
        self.round = label("本轮补水次数：未知；等待时间：未知")
        layout.addWidget(self.phase)
        layout.addWidget(self.count)
        layout.addWidget(self.round)
        self.coverage = label("监测覆盖：尚无记录", "secondary")
        layout.addWidget(self.coverage)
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

    def _toggle_chart(self, checked):
        self.chart.setVisible(checked)
        self.toggle.setText("收起温度与土壤趋势" if checked else "展开温度与土壤趋势")

    def set_snapshot(self, view, online):
        s = view.status if view else None
        state = interpret(s, online=online)
        for i, step in enumerate(self.steps):
            step.setProperty("current", online and i == state.phase)
            repolish(step)
        self.phase.setText("当前：" + state.title if online else "当前设备状态未知，以上流程尚未确认。")
        self.round.setText(f"本轮补水次数：{s.attempts}（含手动）　等待剩余：{duration(s.cooldown)}" if online and s else "本轮补水次数：未知；等待时间：未知")

    def set_watering(self, page):
        rows = []
        for row in page.rows:
            complete = bool(row["complete"]) and row.get("pulse_seconds") is not None
            title = f"{local_time(row['start_utc'] or row['end_utc'])} 收到 · {SOURCE_NAMES.get(row['source'], '来源未知')}"
            body = f"实际设备时长：{row['duration']:g}秒；{row['reason']}" if complete else "记录不完整／尚待确认；" + row["reason"]
            context = "最近一次有效采样："
            context += f"{row['temperature']:g}℃" if row["temperature"] is not None else "温度未知"
            context += f"，原始ADC {row['adc']}" if row["adc"] is not None else "，ADC未知"
            foot = f"设备tick：{row['start_tick'] if row['start_tick'] is not None else '未知'} → {row['end_tick'] if row['end_tick'] is not None else '未知'}（10ms）；{context}。"
            rows.append((title, body, foot))
        self.watering.set_rows(rows)


class RemindersPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(label("提醒记录", "heading"))
        self.context = label("提醒来自设备事件或有效状态的变化。收到时间使用电脑时间；失联后当前状态需重新确认。")
        layout.addWidget(self.context)
        self.rows = HistoryList("选定区间内还没有收到提醒记录。")
        self.pager = Pager()
        layout.addWidget(self.rows)
        layout.addWidget(self.pager)

    def set_reminders(self, page):
        rows = []
        for row in page.rows:
            state = {1: "最近有效数据确认存在", 0: "已由有效数据确认解除", -1: "当前状态未知，等待复核"}[row["active"]]
            title = f"{local_time(row['started_utc'])} · {row['title']}"
            body = row["explanation"] + ("\n建议：" + row["action"] if row["action"] else "")
            foot = f"{state}；最近更新 {local_time(row['updated_utc'])}；来源：上位机状态观察／通信记录"
            rows.append((title, body, foot))
        self.rows.set_rows(rows)


class HelpPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        layout.addWidget(label("使用帮助与设备详情", "heading"))
        sections = [
            ("先连接设备", "确认HC-05经典蓝牙已与Windows配对，在连接窗口选择对应SPP COM口与速率。打开端口后还需等待有效Elderly数据。12MHz遥测使用2400bps；11.0592MHz使用9600bps。HC-05模块自身的UART速率也必须匹配，电脑选速率不能代替模块配置。"),
            ("四个实体按键", "S1：开始手动浇水或停止当前浇水，遵守保护。\nS2短按：土壤详情；长按2秒：检查水箱、水管和探头后确认恢复，不取消等待。\nS3：临时静音5分钟，保护和灯光仍然工作。\nS4长按2秒：进入设置，设置期间暂停浇水。\n设置菜单中：S1下一项／增加，S2上一项／减少，S3编辑／确认，S4取消／退出。"),
            ("为什么不浇水", "可能正在等待土壤吸收、确认持续干燥、检查温度，或处于低温、传感器、次数限制与设置保护。以首页的实际原因及设备LCD为准。高温本身不会额外触发浇水。没有水位传感器，次数限制不能证明水箱缺水。"),
            ("设备时间与断电", "设备的软件时钟上电从12:00:00开始，不是准确日历；Elderly不使用DS1302和24C02。参数只在RAM，断电后恢复默认值。历史使用电脑收到时间，设备tick单独保存；未连接时段不会自动补齐。"),
        ]
        for title, text in sections:
            layout.addWidget(label(title, "heading"))
            layout.addWidget(label(text))
        layout.addWidget(label("当前设备参数（只读）", "heading"))
        self.parameters = label("尚未读取当前设备参数。所有参数修改请使用设备LCD与实体按键。")
        layout.addWidget(self.parameters)
        self.profile = label("设备档案尚未选择。", "secondary")
        layout.addWidget(self.profile)
        self.advanced = button("展开工程诊断")
        self.advanced.setCheckable(True)
        self.diagnostics = label("尚无诊断数据。", "secondary")
        self.diagnostics.hide()
        self.advanced.toggled.connect(self._toggle_diagnostics)
        layout.addWidget(self.advanced)
        layout.addWidget(self.diagnostics)
        layout.addWidget(label("导出本地历史", "heading"))
        layout.addWidget(label("导出当前选择区间的数据，保留来源、档案、原始值与有效性。不会上传到云端。"))
        exports = QHBoxLayout()
        self.export_type = QComboBox()
        for title, key in (("原始采样", "samples"), ("浇水记录", "watering"), ("设备事件", "events"), ("提醒记录", "reminders")):
            self.export_type.addItem(title, key)
        self.export_type.setAccessibleName("历史导出类型")
        self.export_button = button("导出CSV", primary=True)
        self.export_cancel = button("取消导出")
        self.export_cancel.hide()
        exports.addWidget(self.export_type, 1)
        exports.addWidget(self.export_button)
        exports.addWidget(self.export_cancel)
        layout.addLayout(exports)
        self.export_status = label("导出范围与今日养护／提醒页的记录区间相同。", "secondary")
        layout.addWidget(self.export_status)

    def _toggle_diagnostics(self, checked):
        self.diagnostics.setVisible(checked)
        self.advanced.setText("收起工程诊断" if checked else "展开工程诊断")

    def set_details(self, view, statistics, root, profile_name, profile_id, demo):
        s, p, progress = (view.status, view.parameters, view.progress) if view else (None, None, None)
        if p:
            direction = "原始ADC越大越干" if p.high_dry else "原始ADC越小越干，使用255－原始ADC作比较"
            self.parameters.setText(f"低温阈值 {p.low}℃；高温阈值 {p.high}℃；温度回差 {p.hysteresis_raw / 16:g}℃\n"
                f"单次浇水上限 {p.seconds}秒；停泵后等待 {p.gap}分钟；本轮最多 {p.retry_max}次（含手动）\n"
                f"干燥阈值 {p.dry_limit}；湿润阈值 {p.wet_limit}（归一化干燥度ADC）；{direction}\n"
                f"温度确认 {p.confirm_ticks / 100:g}秒；连续干燥确认 {p.dry_confirm_ticks / 100:g}秒；采样新鲜度 {p.fresh_ticks / 100:g}秒\n"
                f"固件 {p.version_major}.{p.version_minor}.{p.version_patch} Telemetry；参数代次 {p.param_revision}；参数快照tick {p.uptime}\n"
                "只读显示；重启恢复默认，请使用设备按键修改。")
            if not view.quality.live:
                self.parameters.setText("以下为上次读取的参数，当前设备状态未知。\n" + self.parameters.text())
        else:
            self.parameters.setText("尚未读取与当前设备状态匹配的参数；不以默认数值冒充实测。\n所有参数修改请使用设备LCD与实体按键。")
        self.profile.setText(f"来源：{'演示数据' if demo else '真实设备入口'}；产品2／协议1\n设备名称：{profile_name}\n"
                             f"本地档案ID：{profile_id}（不是硬件唯一ID）\n数据目录：{root}")
        received = local_time(view.received_utc) if view and view.received_utc else "无"
        text = [f"最近有效状态收到时间：{received}", f"接收质量：{view.quality.label if view else '尚未连接'}",
                f"有效帧 {statistics.get('received', 0)}；CRC错误 {statistics.get('crc_errors', 0)}；丢帧估计 {statistics.get('sequence_gaps', 0)}；序号跳变 {statistics.get('discontinuities', 0)}",
                f"Office帧 {statistics.get('office_frames', 0)}；来源拒收 {statistics.get('source_errors', 0)}；重复帧 {statistics.get('duplicates', 0)}；字段错误 {statistics.get('malformed', 0)}"]
        if s:
            text += [f"温度驱动：{TEMP_STATUS[s.temp_status]}；temp_ok={int(s.temp_ok)}、soil_ok={int(s.soil_ok)}、warm_ready={int(s.warm_ready)}",
                     f"原始温度 {s.temp_raw}/16℃；原始ADC {s.raw}；软件时间 {s.software_time}（辅助参考）",
                     f"物理泵 {int(s.pump)}；控制器泵 {(s.outputs >> 1) & 1}；允许门槛 {(s.allowance >> 7) & 1}；阻止掩码0x{s.allowance & 127:02X}",
                     f"uptime {s.uptime}×10ms；事件丢失 {'至少' if s.lost_events == 65535 else ''}{s.lost_events}；当前温度模式 {s.temp_mode}、确认 {int(s.temp_pending)}、目标 {s.temp_target}"]
        if progress:
            text += [f"最近控制采样报告年龄：温度 {progress.temp_report_age / 100:g}秒、土壤 {progress.soil_report_age / 100:g}秒。失败报告也会更新年龄，年龄小不代表测量有效。",
                     f"进度快照tick {progress.uptime}；温度确认剩余 {'未进行' if progress.temp_remaining == 65535 else str(progress.temp_remaining / 100) + '秒'}；干燥确认剩余 {'未进行' if progress.dry_remaining == 65535 else str(progress.dry_remaining / 100) + '秒'}"]
        text.append("DS1302／24C02：此固件不使用；电脑不发送水泵或参数控制命令。")
        self.diagnostics.setText("\n".join(text))
