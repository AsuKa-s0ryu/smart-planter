"""Elderly protocol v1. Offsets are defined in docs/PROTOCOL.md."""
from dataclasses import asdict, dataclass
import struct

HEADER = b"\xa5\x5a"
VERSION = 0x21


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
    version_patch: int = 3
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
    **{32 + n: "本地参数已确认" for n in range(9)},
}

# type byte is included in every struct. The schemas keep encoder/decoder symmetric.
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
        if record.meta & 0xE0:
            raise ValueError("状态保留位非零")
        if record.temp_status > 4 or record.soil > 3 or record.temp_mode > 2 or record.temp_target > 2 or record.source > 3:
            raise ValueError("状态枚举越界")
        if record.hour > 23 or record.minute > 59 or record.second > 59:
            raise ValueError("软件时钟字段越界")
        if not record.pump and record.pump_left:
            raise ValueError("物理泵关闭时剩余限时应为0")
    if isinstance(record, Parameters):
        if record.capabilities != 0 or record.uart_profile not in (0, 1):
            raise ValueError("能力或构建档保留值不支持")
        if not (5 <= record.low <= 20 and 25 <= record.high <= 45 and 1 <= record.seconds <= 5 and 1 <= record.gap <= 120):
            raise ValueError("设备参数越界")
        if not (0 <= record.wet_limit < record.dry_limit <= 254 and record.high_dry in (0, 1)):
            raise ValueError("土壤参数越界")
        if not record.fresh_ticks or not record.confirm_ticks or not record.dry_confirm_ticks:
            raise ValueError("设备确认时限不能为零")
    if isinstance(record, Progress) and record.flags & 128:
        raise ValueError("进度保留位非零")
    return Packet(frame[4], record, bool(frame[5] & 128), bytes(frame))


@dataclass
class Statistics:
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
    def __init__(self, *, demo=False):
        self.demo = demo
        self.buffer = bytearray()
        self.stats = Statistics()
        self.last = None

    def reset(self):
        self.buffer.clear()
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
