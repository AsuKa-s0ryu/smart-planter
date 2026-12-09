"""Elderly protocol 0x21 codec for V1.0.3/V1.0.4/V1.0.5 and optional key ACKs."""
from dataclasses import asdict, dataclass
import struct

HEADER = b"\xa5\x5a"
VERSION = 0x21
VALID_STOP_CODES = frozenset({0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 23})
VALID_EVENT_CODES = frozenset(range(1, 24)) | frozenset(range(32, 41))
# Exact setting menu min/max bounds matching planter_elderly_v10.c:320-328 (codes 32..40).
PARAM_COMMIT_BOUNDS = {
    32: (5, 20),    # 低温阈值 ℃
    33: (25, 45),   # 高温阈值 ℃
    34: (1, 5),     # 单次浇水上限 秒
    35: (1, 120),   # 补水后等待 分钟
    36: (1, 254),   # 干燥阈值
    37: (0, 253),   # 湿润阈值
    38: (0, 1),     # ADC 方向
    39: (0, 23),    # 软件时钟 时
    40: (0, 59),    # 软件时钟 分
}
PARAM_COMMIT_NAMES = {
    32: "本地确认低温阈值",
    33: "本地确认高温阈值",
    34: "本地确认单次浇水时长",
    35: "本地确认补水等待时间",
    36: "本地确认干燥阈值",
    37: "本地确认湿润阈值",
    38: "本地确认土壤ADC方向",
    39: "本地确认软件时钟（时）",
    40: "本地确认软件时钟（分）",
}


def crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ (0x07 if crc & 0x80 else 0)) & 0xFF
    return crc


@dataclass(frozen=True)
class Status:
    health: int = 7
    outputs: int = 0
    temp_status: int = 1
    temp_raw: int = 400
    raw: int = 150
    soil: int = 2
    temp_mode: int = 0
    temp_target: int = 0
    source: int = 0
    stop_code: int = 0
    attempts: int = 0
    allowance: int = 128
    pump_left: int = 0
    cooldown: int = 0
    uptime: int = 0
    lost_events: int = 0
    param_revision: int = 0
    hour: int = 12
    minute: int = 0
    second: int = 0
    mute_left: int = 0
    pulse_seconds: int = 5
    meta: int = 0

    @property
    def temp_ok(self):
        return bool(self.health & 1)

    @property
    def soil_ok(self):
        return bool(self.health & 2)

    @property
    def warm_ready(self):
        return bool(self.health & 4)

    @property
    def temp_pending(self):
        return bool(self.health & 8)

    @property
    def dry_pending(self):
        return bool(self.health & 16)

    @property
    def demand(self):
        return bool(self.health & 32)

    @property
    def retry_lock(self):
        return bool(self.health & 64)

    @property
    def setup(self):
        return bool(self.health & 128)

    @property
    def pump(self):
        return bool(self.outputs & 1)

    @property
    def temp_c(self):
        return self.temp_raw / 16 if self.temp_ok and -880 <= self.temp_raw <= 2000 else None

    @property
    def adc(self):
        return self.raw if self.soil_ok else None

    @property
    def software_time(self):
        return f"{self.hour:02}:{self.minute:02}:{self.second:02}"


@dataclass(frozen=True)
class Parameters:
    param_revision: int = 0
    low: int = 12
    high: int = 32
    seconds: int = 5
    gap: int = 10
    dry_limit: int = 180
    wet_limit: int = 130
    high_dry: int = 1
    fresh_ticks: int = 250
    confirm_ticks: int = 3000
    dry_confirm_ticks: int = 1000
    retry_max: int = 3
    seconds_max: int = 5
    hysteresis_raw: int = 32
    version_major: int = 1
    version_minor: int = 0
    version_patch: int = 4
    uart_profile: int = 0
    capabilities: int = 0
    uptime: int = 0

    @property
    def raw_thresholds(self):
        return (self.dry_limit, self.wet_limit) if self.high_dry else (255 - self.dry_limit, 255 - self.wet_limit)


@dataclass(frozen=True)
class Progress:
    flags: int = 24
    param_revision: int = 0
    uptime: int = 0
    temp_report_age: int = 0
    soil_report_age: int = 0
    temp_elapsed: int = 0xFFFF
    temp_remaining: int = 0xFFFF
    dry_elapsed: int = 0xFFFF
    dry_remaining: int = 0xFFFF


@dataclass(frozen=True)
class DeviceEvent:
    code_source: int = 22
    value: int = 3
    event_seq: int = 0
    uptime: int = 0
    lost_events: int = 0

    @property
    def code(self):
        return self.code_source & 63

    @property
    def source(self):
        return self.code_source >> 6

    @property
    def is_stop(self):
        return 2 <= self.code <= 13 or self.code == 23


SOURCE_NAMES = {0: "未运行", 1: "手动浇水", 2: "自动浇水", 3: "来源未知"}
EVENT_NAMES = {
    1: "开始补水", 2: "达到中断限时，停止补水", 3: "达到本次时限，停止补水",
    4: "按下S1停止补水", 5: "土壤达到湿润阈值，停止补水", 6: "温度读取无效，停止补水",
    7: "土壤读取无效，停止补水", 8: "温度数据过期，停止补水", 9: "土壤数据过期，停止补水",
    10: "低温保护停止补水", 11: "温度尚未就绪，停止补水", 12: "进入设置，停止补水",
    13: "参数重新检查，停止补水", 14: "本地手动补水请求未被允许", 15: "已在设备上长按S2确认检查",
    16: "设备已临时静音", 17: "进入本地设置", 18: "退出本地设置", 19: "温度保护模式变化",
    20: "传感器有效性变化", 21: "本轮补水限制变化", 22: "设备启动就绪", 23: "停止补水，原因未知",
    **PARAM_COMMIT_NAMES,
}

SCHEMAS = {
    1: (Status, "BBBhBBBBBBBBHHIHBBBBHBB"),
    2: (Parameters, "BBBBBBBBHHHBBBBBBBBI"),
    3: (DeviceEvent, "BBHIH"),
    4: (Progress, "BBIHHHHHH"),
}
STRUCTS = {kind: struct.Struct("<B" + fmt) for kind, (_, fmt) in SCHEMAS.items()}
LENGTHS = {kind: fmt.size for kind, fmt in STRUCTS.items()}
assert LENGTHS == {1: 32, 2: 27, 3: 11, 4: 19}


@dataclass(frozen=True)
class Packet:
    seq: int
    record: Status | Parameters | Progress | DeviceEvent
    demo: bool
    raw: bytes
    discontinuity: bool = False
    duplicate: bool = False


def encode(record, seq: int, *, demo=False) -> bytes:
    kind = next(k for k, (cls, _) in SCHEMAS.items() if isinstance(record, cls))
    payload = STRUCTS[kind].pack(kind | (128 if demo else 0), *asdict(record).values())
    body = bytes((VERSION, len(payload), seq & 255)) + payload
    return HEADER + body + bytes((crc8(body),))


def _validate_status(r: Status) -> None:
    if r.meta & 0xE0:
        raise ValueError("状态保留位非零")
    if r.temp_status > 4 or r.soil > 3 or r.temp_mode > 2 or r.temp_target > 2 or r.source > 3:
        raise ValueError("状态枚举越界")
    if r.hour > 23 or r.minute > 59 or r.second > 59:
        raise ValueError("软件时钟字段越界")
    if r.pulse_seconds > 5:
        raise ValueError("单次浇水时长字段越界")
    if r.cooldown > 7200 or r.mute_left > 300:
        raise ValueError("冷却或静音剩余时间越界")
    if r.attempts > 3:
        raise ValueError("本轮补水次数越界")
    if r.temp_ok and (r.temp_status != 1 or not (-880 <= r.temp_raw <= 2000)):
        raise ValueError("温度有效标志与状态/数值范围冲突")
    if r.soil_ok and r.soil not in (1, 2, 3):
        raise ValueError("土壤有效标志与干湿枚举冲突")
    if not r.soil_ok and r.soil != 0:
        raise ValueError("土壤无效时状态应为0")
    if r.temp_pending and (not r.temp_ok or r.temp_target == r.temp_mode):
        raise ValueError("温度确认标志与当前/目标模式冲突")
    if bool(r.outputs & 16) != (r.mute_left != 0):
        raise ValueError("静音输出位与静音剩余时间不一致")
    if bool(r.meta & 2) != (r.lost_events == 65535):
        raise ValueError("事件丢失饱和标志与丢失计数不一致")
    # Note: physical pump (outputs&1) vs logical pump (outputs&2) transient mismatch IS allowed!
    if r.pump:
        if r.source not in (1, 2, 3) or r.stop_code != 0:
            raise ValueError("物理泵运行时的来源或停止码不一致")
        if not (1 <= r.pulse_seconds <= 5) or r.pump_left > r.pulse_seconds * 100:
            raise ValueError("物理泵运行时的限时或脉冲上限越界")
    else:
        if r.pump_left != 0:
            raise ValueError("物理泵关闭时剩余限时应为0")
        if r.source != 0 or r.stop_code not in VALID_STOP_CODES:
            raise ValueError("物理泵关闭时的来源或停止码越界")


def _validate_parameters(r: Parameters) -> None:
    if r.capabilities != 0 or r.uart_profile not in (0, 1, 2) or (r.uart_profile == 2 and r.version_patch not in (5, 6)):
        raise ValueError("能力或构建档保留值不支持")
    if not (5 <= r.low <= 20 and 25 <= r.high <= 45 and 1 <= r.seconds <= 5 and 1 <= r.gap <= 120):
        raise ValueError("设备参数越界")
    if not (0 <= r.wet_limit < r.dry_limit <= 254 and r.high_dry in (0, 1)):
        raise ValueError("土壤参数越界")
    if not r.fresh_ticks or not r.confirm_ticks or not r.dry_confirm_ticks:
        raise ValueError("设备确认时限不能为零")
    expected_max = 3 if r.version_patch == 6 else 5
    if r.retry_max != 3 or r.seconds_max != expected_max or r.seconds > r.seconds_max or r.hysteresis_raw != 32:
        raise ValueError("设备安全保护常量字段越界")
    if r.version_major != 1 or r.version_minor != 0 or r.version_patch not in (3, 4, 5, 6):
        raise ValueError("不支持的Elderly固件版本号")


def _validate_event(r: DeviceEvent) -> None:
    code = r.code
    source = r.source
    if code not in VALID_EVENT_CODES:
        raise ValueError("事件保留码或未知事件码")
    if code == 1 or r.is_stop:
        if source not in (1, 2, 3):
            raise ValueError("水泵启停事件缺少有效来源")
    else:
        if source != 0:
            raise ValueError("非水泵事件来源字段应为0")
    if code == 1 and not (1 <= r.value <= 5):
        raise ValueError("开泵事件时长越界")
    elif code == 2 and r.value != 0:
        raise ValueError("中断限时停泵事件值应为0")
    elif code == 6 and r.value > 4:
        raise ValueError("温度异常停泵事件状态码越界")
    elif code == 14 and (r.value & 128):
        raise ValueError("手动拒绝事件屏蔽掩码保留位非零")
    elif code == 22 and r.value != 3:
        raise ValueError("启动就绪事件值异常")
    elif code in PARAM_COMMIT_BOUNDS:
        lo, hi = PARAM_COMMIT_BOUNDS[code]
        if not (lo <= r.value <= hi):
            raise ValueError("本地参数提交事件值越界")


def _validate_progress(r: Progress) -> None:
    if r.flags & 128:
        raise ValueError("进度保留位非零")
    temp_pending = bool(r.flags & 1)
    dry_pending = bool(r.flags & 2)
    temp_ok = bool(r.flags & 8)
    soil_ok = bool(r.flags & 16)
    if not temp_ok and temp_pending:
        raise ValueError("温度无效时不能处于温度确认中")
    if not soil_ok and (r.flags & 6):
        raise ValueError("土壤无效时不能处于干燥确认或需求状态")
    if bool(r.flags & 32) != (r.temp_report_age > 250):
        raise ValueError("温度过期标志与报告年龄不一致")
    if bool(r.flags & 64) != (r.soil_report_age > 250):
        raise ValueError("土壤过期标志与报告年龄不一致")
    # Note: pending=1 with remaining==0 IS valid (waiting for next valid sample tick)!
    if temp_pending:
        if r.temp_elapsed > 3000 or r.temp_remaining > 3000 or r.temp_elapsed + r.temp_remaining != 3000:
            raise ValueError("温度确认已用与剩余时间不一致")
    else:
        if r.temp_elapsed != 0xFFFF or r.temp_remaining != 0xFFFF:
            raise ValueError("无温度确认时计时字段应为0xFFFF")
    if dry_pending:
        if r.dry_elapsed > 1000 or r.dry_remaining > 1000 or r.dry_elapsed + r.dry_remaining != 1000:
            raise ValueError("干燥确认已用与剩余时间不一致")
    else:
        if r.dry_elapsed != 0xFFFF or r.dry_remaining != 0xFFFF:
            raise ValueError("无干燥确认时计时字段应为0xFFFF")


def decode(frame: bytes) -> Packet:
    if len(frame) < 7 or frame[:2] != HEADER or frame[2] != VERSION or frame[3] + 6 != len(frame):
        raise ValueError("不是Elderly完整协议帧")
    if crc8(frame[2:-1]) != frame[-1]:
        raise ValueError("CRC校验失败")
    kind = frame[5] & 127
    if kind not in SCHEMAS or frame[3] != LENGTHS[kind]:
        raise ValueError("未知帧类型或字段长度")
    cls = SCHEMAS[kind][0]
    values = STRUCTS[kind].unpack(frame[5:-1])[1:]
    record = cls(*values)
    if isinstance(record, Status):
        _validate_status(record)
    elif isinstance(record, Parameters):
        _validate_parameters(record)
    elif isinstance(record, DeviceEvent):
        _validate_event(record)
    elif isinstance(record, Progress):
        _validate_progress(record)
    return Packet(frame[4], record, bool(frame[5] & 128), bytes(frame))


@dataclass
class Statistics:
    control_acks: int = 0
    control_errors: int = 0
    received: int = 0
    crc_errors: int = 0
    bad_lengths: int = 0
    malformed: int = 0
    office_frames: int = 0
    unknown_products: int = 0
    source_errors: int = 0
    sequence_gaps: int = 0
    discontinuities: int = 0
    duplicates: int = 0
    discarded_bytes: int = 0


class StreamParser:
    def __init__(self, *, demo=False, control=False):
        self.demo = demo
        self.control = control
        self.control_acks = []
        self.buffer = bytearray()
        self.stats = Statistics()
        self.last = None

    def reset(self):
        self.buffer.clear()
        self.control_acks.clear()
        self.last = None

    def feed(self, data: bytes) -> list[Packet]:
        packets = []
        for offset in range(0, len(data), 4096):
            self.buffer.extend(data[offset:offset + 4096])
            packets.extend(self._drain())
        return packets

    def _drain(self):
        packets = []
        while True:
            start = self.buffer.find(HEADER)
            ack_at = self.buffer.find(b'\xd7') if self.control else -1
            if ack_at >= 0 and (start < 0 or ack_at < start):
                self.stats.discarded_bytes += ack_at
                del self.buffer[:ack_at]
                if len(self.buffer) < 7:
                    break
                from protocol.control import decode_ack
                try:
                    ack = decode_ack(bytes(self.buffer[:7]))
                except ValueError:
                    self.stats.control_errors += 1
                    del self.buffer[0]
                else:
                    del self.buffer[:7]
                    self.stats.control_acks += 1
                    if len(self.control_acks) < 64:
                        self.control_acks.append(ack)
                continue
            if start < 0:
                keep = 1 if self.buffer[-1:] == HEADER[:1] else 0
                self.stats.discarded_bytes += len(self.buffer) - keep
                if keep:
                    self.buffer[:] = HEADER[:1]
                else:
                    self.buffer.clear()
                break
            if start:
                self.stats.discarded_bytes += start
                del self.buffer[:start]
            if len(self.buffer) < 5:
                break
            product, length = self.buffer[2:4]
            if length > 36 or length < 1:
                self.stats.bad_lengths += 1
                del self.buffer[0]
                continue
            total = length + 6
            if len(self.buffer) < total:
                break
            raw = bytes(self.buffer[:total])
            if crc8(raw[2:-1]) != raw[-1]:
                self.stats.crc_errors += 1
                del self.buffer[0]
                continue
            del self.buffer[:total]
            if product != VERSION:
                if product == 0x11 and length == 36:
                    self.stats.office_frames += 1
                else:
                    self.stats.unknown_products += 1
                continue
            try:
                packet = decode(raw)
            except ValueError:
                self.stats.malformed += 1
                continue
            if packet.demo != self.demo:
                self.stats.source_errors += 1
                continue
            discontinuity = duplicate = False
            if self.last:
                delta = (packet.seq - self.last.seq) & 255
                duplicate = delta == 0 and raw == self.last.raw
                if duplicate:
                    self.stats.duplicates += 1
                elif delta != 1:
                    discontinuity = True
                    self.stats.discontinuities += 1
                    if 1 < delta < 128:
                        self.stats.sequence_gaps += delta - 1
            packet = Packet(packet.seq, packet.record, packet.demo, raw, discontinuity, duplicate)
            self.last = packet
            self.stats.received += 1
            packets.append(packet)
        return packets
