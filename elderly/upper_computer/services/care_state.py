"""Explain controller observations with consistent paused/protection state & concrete fault causes (E-08, E-NEW-04)."""
from dataclasses import dataclass

from protocol.frame import SOURCE_NAMES, Parameters, Progress, Status


@dataclass(frozen=True)
class Alert:
    key: str
    title: str
    explanation: str
    action: str
    tone: str


@dataclass(frozen=True)
class CareState:
    key: str
    title: str
    explanation: str
    action: str
    tone: str
    details: tuple[str, ...]
    alerts: tuple[Alert, ...]
    phase: int
    paused: bool = False


TEMP_STATUS = {
    0: "温度检测进行中",
    1: "温度采样报告正常",
    2: "未检测到温度探头",
    3: "温度转换尚未完成",
    4: "温度数据CRC或范围检查异常",
}
SOIL_NAMES = {0: "暂不可用", 1: "干燥", 2: "正常", 3: "湿润"}


def _fmt_cooldown(seconds: int) -> str:
    return f"{seconds // 60}分{seconds % 60:02d}秒"


def interpret(
    sample: Status | None,
    *,
    online=True,
    parameters: Parameters | None = None,
    progress: Progress | None = None,
) -> CareState:
    if not online or sample is None:
        return CareState(
            "offline",
            "暂时无法获取设备数据，当前状态未知。",
            "请先确认设备与电脑的蓝牙连接。",
            "检查设备供电、HC-05配对和连接端口，等待数据恢复。",
            "offline", (), (), -1, paused=True,
        )
    s = sample
    alerts: list[Alert] = []
    if not s.temp_ok:
        explanation = TEMP_STATUS.get(s.temp_status, "温度状态未知")
        if s.meta & 8:
            explanation = "温度采样报告已超过有效时限（超过2.5秒未取得有效读数）"
        alerts.append(Alert("temp_fault", "温度暂不可用", explanation,
                            "检查温度探头及接线，等待有效读数恢复。", "fault"))
    if not s.soil_ok:
        explanation = (
            "土壤采样报告已超过有效时限（超过2.5秒未取得有效读数）"
            if s.meta & 16 else "土壤ADC读取无效，请检查探头连接"
        )
        alerts.append(Alert("soil_fault", "土壤检测暂不可用", explanation,
                            "检查土壤探头和ADC接线；通信正常也不代表探头已经校准。", "fault"))
    if s.temp_mode == 1:
        recovery = (
            f"达到设备解除条件（低温阈值＋{parameters.hysteresis_raw / 16:g}℃）后仍需持续确认。"
            if parameters else "达到设备解除条件后仍需持续确认。"
        )
        alerts.append(Alert("low", "温度过低，设备已暂停浇水。", recovery,
                            "留意植物周围温度，等待设备确认解除。", "cold"))
    if s.temp_mode == 2:
        alerts.append(Alert("high", "温度偏高，请留意植物周围环境。", "高温提醒不会单独触发额外浇水。",
                            "检查环境通风与热源，保持原有养护安排。", "hot"))
    if s.retry_lock:
        alerts.append(Alert("retry", "本轮补水次数已达到限制，请检查养护装置。", "这是补水次数限制，设备没有水位传感器。",
                            "检查水箱、水管与土壤探头；检查完成后长按设备S2键2秒。", "fault"))

    # E-08 & E-NEW-04: Preserve concrete explanations and key actions of ALL simultaneous alerts!
    details: list[str] = []
    for a in alerts:
        details.append(f"{a.title}（{a.explanation}）")
        if a.key == "retry":
            details.append("补水限制操作：检查水箱、水管与探头后长按设备S2键2秒。")
    if s.mute_left:
        details.append(f"声音已暂时关闭，保护仍在工作；剩余 {s.mute_left // 60}分{s.mute_left % 60:02d}秒。")
    if s.setup:
        details.append("设备正在本地设置，自动浇水暂时暂停。")
    if s.pump:
        details.append(f"正在补水 · {SOURCE_NAMES[s.source]} · 限时剩余 {s.pump_left / 100:.1f} 秒。")
    if s.cooldown:
        # E-08: Always show cooldown even during low-temp/fault/retry protection, noting clearly if paused!
        paused_note = "（保护暂停中，冷却结束不会直接浇水）" if (
            not s.temp_ok or not s.soil_ok or s.temp_mode == 1 or s.retry_lock or s.setup or not s.warm_ready
        ) else ""
        details.append(f"补水后等待吸收剩余 {_fmt_cooldown(s.cooldown)} · 本轮已补水 {s.attempts}/3 次{paused_note}。")
    if s.temp_pending:
        target = {0: "恢复正常", 1: "进入低温保护", 2: "进入高温提醒"}[s.temp_target]
        timing = ""
        if progress and progress.flags & 1 and progress.temp_remaining != 0xFFFF:
            timing = f"；设备报告尚需 {progress.temp_remaining / 100:g} 秒，仍以实际状态切换为准"
        details.append(f"正在确认温度变化：{target}{timing}。")

    # E-08: Distinguish paused/protected from active auto-care stages (never light green step while paused!).
    is_paused = bool(not s.temp_ok or not s.soil_ok or s.temp_mode == 1 or s.retry_lock or s.setup or not s.warm_ready)
    if is_paused and not s.pump:
        phase = -1
    elif s.pump:
        phase = 2
    elif s.cooldown:
        phase = 3
    elif s.dry_pending and not s.demand:
        phase = 1
    elif s.demand:
        phase = 4
    else:
        phase = 0

    common = dict(details=tuple(details), alerts=tuple(alerts), phase=phase, paused=is_paused and not s.pump)

    if not s.temp_ok or not s.soil_ok:
        fault_causes = "；".join(a.explanation for a in alerts if a.key in ("temp_fault", "soil_fault"))
        return CareState(
            "fault",
            "暂时无法正常检测温度或土壤，设备已启动保护。",
            fault_causes or "请查看下方同时存在的提醒。",
            "检查对应探头和接线，恢复后由设备重新确认。",
            "fault",
            **common,
        )
    if s.temp_mode == 1:
        a = next(a for a in alerts if a.key == "low")
        extra = f" 当前同时处于等待吸收（剩余 {_fmt_cooldown(s.cooldown)}），保护解除前不会开始浇水。" if s.cooldown else ""
        return CareState(a.key, a.title, a.explanation + extra, a.action, a.tone, **common)
    if s.retry_lock:
        a = next(a for a in alerts if a.key == "retry")
        return CareState(a.key, a.title, a.explanation, a.action, a.tone, **common)
    if s.setup:
        return CareState("setup", "设备正在设置，自动浇水暂时暂停。", "当前参数由设备上的按键修改。",
                         "请在设备上完成设置后退出。", "hot", **common)
    if not s.warm_ready:
        return CareState("warming", "正在检查温度，设备暂时不浇水。", "冷启动或故障恢复后，温度尚未满足设备就绪条件。",
                         "留意环境温度，等待设备继续检查。", "cold", **common)
    if s.pump:
        return CareState("watering", "正在为植物补水。", f"{SOURCE_NAMES[s.source]}，设备保留原有的限时和保护。",
                         "请保持水管固定；如需停止，请按设备S1键。", "normal", **common)
    if s.cooldown:
        retry_hint = f"（本轮已完成 {s.attempts}/3 次补水，尚未触发次数限制）" if s.attempts >= 3 else f"（本轮第 {s.attempts}/3 次补水后）"
        return CareState(
            "cooldown",
            "刚刚完成补水，正在等待土壤吸收。",
            f"设备报告等待剩余 {_fmt_cooldown(s.cooldown)}{retry_hint}。",
            "暂时无需再次补水，请耐心等待设备重新检查。",
            "normal",
            **common,
        )
    if s.temp_mode == 2:
        a = next(a for a in alerts if a.key == "high")
        return CareState(a.key, a.title, a.explanation, a.action, a.tone, **common)
    if s.temp_pending:
        return CareState("confirm", "正在确认温度变化。", "还没有完成本次保护状态确认。",
                         "留意植物周围环境，等待设备确认结果。", "hot", **common)
    if s.dry_pending and not s.demand:
        return CareState("dry", "土壤偏干，正在确认是否需要补水。", "设备正在核实持续干燥条件。",
                         "无需反复按键，设备确认后会按保护条件养护。", "normal", **common)
    return CareState("normal", "植物养护正常，正在自动照顾植物。", "设备温度和土壤检测有效，自动养护正在工作。",
                     "暂时无需操作，留意设备提醒。", "normal", **common)
