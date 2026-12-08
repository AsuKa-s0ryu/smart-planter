"""Office protocol 0x11 codec, stream parser, duplicate/reboot checks, and Elderly 0x21 recognition (O-03, O-04, O-14)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import struct

SYNC = b'\xa5\x5a'
VERSION = 0x11  # Product Office=1, protocol=1.
ELDERLY_VERSION = 0x21  # Product Elderly=2, protocol=1.
# Real Elderly 0x21 wire format (elderly/firmware/telemetry/telemetry.h & elderly/upper_computer/protocol/frame.py):
# [0..1]=A5 5A, [2]=0x21, [3]=length (32/27/11/19), [4]=seq, [5]=kind|(demo<<7) (1/2/3/4), ..., [-1]=CRC8(raw[2:-1])
ELDERLY_LEN_TO_KIND = {32: 1, 27: 2, 11: 3, 19: 4}  # Status(32), Params(27), Event(11), Progress(19)
PAYLOAD = struct.Struct('<BhBBBB7B3BHH10BHBH')
FRAME_SIZE = PAYLOAD.size + 6
DEMO_FLAG = 0x80


def crc8(data: bytes) -> int:
    crc = 0
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ (0x07 if crc & 0x80 else 0)) & 0xff
    return crc


def bcd(value: int) -> int:
    return (value // 10 << 4) | value % 10


def unbcd(value: int) -> int:
    if value & 15 > 9 or value >> 4 > 9:
        raise ValueError('invalid BCD')
    return (value >> 4) * 10 + (value & 15)


@dataclass(frozen=True)
class Sample:
    seq: int = 0
    temp_status: int = 1
    temp_raw: int = 400
    adc_valid: int = 1
    adc_raw: int = 100
    soil: int = 2
    rtc_status: int = 3
    rtc: tuple[int, ...] = (0, 0, 0x12, 1, 1, 1, 0x26)
    mode: int = 0
    flags: int = 0
    auto_count: int = 0
    pump_left: int = 0
    cooldown: int = 0
    seconds: int = 1
    gap: int = 30
    dry_limit: int = 120
    wet_limit: int = 80
    high_dry: int = 1
    alarm_on: int = 0
    alarm_hour: int = 17
    alarm_minute: int = 30
    alarm_phase: int = 0
    alarm_round: int = 0
    phase_left: int = 0
    nv_status: int = 0
    ticks: int = 0

    @property
    def temp_valid(self) -> bool:
        return self.temp_status == 1 and -880 <= self.temp_raw <= 2000

    @property
    def temperature(self) -> float | None:
        return self.temp_raw / 16 if self.temp_valid else None

    @property
    def pump(self) -> bool:
        return bool(self.flags & 1)

    @property
    def automatic(self) -> bool:
        return bool(self.flags & 2)

    @property
    def mute(self) -> bool:
        return bool(self.flags & 4)

    @property
    def menu_active(self) -> bool:
        return bool(self.flags & 8)

    @property
    def demo(self) -> bool:
        return bool(self.flags & DEMO_FLAG)

    @property
    def device_time(self) -> str | None:
        if self.rtc_status != 3:
            return None
        try:
            sec, minute, hour, day, month, weekday, year = map(unbcd, self.rtc)
            if not 1 <= weekday <= 7:
                return None
            return datetime(2000 + year, month, day, hour, minute, sec).isoformat()
        except ValueError:
            return None

    def values(self) -> tuple:
        return (self.temp_status, self.temp_raw, self.adc_valid, self.adc_raw, self.soil,
                self.rtc_status, *self.rtc, self.mode, self.flags, self.auto_count,
                self.pump_left, self.cooldown, self.seconds, self.gap, self.dry_limit,
                self.wet_limit, self.high_dry, self.alarm_on, self.alarm_hour,
                self.alarm_minute, self.alarm_phase, self.alarm_round,
                self.phase_left, self.nv_status, self.ticks)

    def validate(self) -> None:
        if not (0 <= self.temp_status <= 4 and 0 <= self.soil <= 3 and
                0 <= self.rtc_status <= 4 and 0 <= self.nv_status <= 3 and
                0 <= self.alarm_phase <= 2 and 0 <= self.alarm_round <= 4 and
                self.alarm_hour < 24 and self.alarm_minute < 60 and
                1 <= self.seconds <= 5 and 1 <= self.gap <= 120 and
                self.dry_limit > self.wet_limit and self.pump_left <= 500 and
                self.cooldown <= 7200 and self.phase_left <= 300 and
                not self.flags & ~0x8f and len(self.rtc) == 7 and
                all(v in (0, 1) for v in (self.adc_valid, self.mode, self.high_dry, self.alarm_on))):
            raise ValueError('Office frame field outside valid range')
        if not self.pump and self.pump_left != 0:
            raise ValueError('Office frame pump_left nonzero while pump is stopped')


def encode(sample: Sample) -> bytes:
    sample.validate()
    body = bytes((VERSION, PAYLOAD.size, sample.seq)) + PAYLOAD.pack(*sample.values())
    return SYNC + body + bytes((crc8(body),))


def decode(frame: bytes) -> Sample:
    if (len(frame) != FRAME_SIZE or frame[:2] != SYNC or
            frame[2:4] != bytes((VERSION, PAYLOAD.size)) or crc8(frame[2:-1]) != frame[-1]):
        raise ValueError('invalid Office frame header, length or CRC')
    v = PAYLOAD.unpack(frame[5:-1])
    sample = Sample(frame[4], *v[:6], tuple(v[6:13]), *v[13:])
    sample.validate()
    return sample


def _is_valid_elderly_frame(raw: bytes) -> bool:
    """Validate actual Elderly 0x21 wire frame structure, length, kind, and CRC-8/SMBUS (O-04)."""
    if len(raw) < 17 or raw[:2] != SYNC or raw[2] != ELDERLY_VERSION:
        return False
    length = raw[3]
    expected_kind = ELDERLY_LEN_TO_KIND.get(length)
    if expected_kind is None or len(raw) != length + 6:
        return False
    if (raw[5] & 0x7F) != expected_kind:
        return False
    return crc8(raw[2:-1]) == raw[-1]


@dataclass
class Statistics:
    frames: int = 0
    crc_errors: int = 0
    header_errors: int = 0
    field_errors: int = 0
    noise_bytes: int = 0
    lost_frames: int = 0
    duplicates: int = 0
    discontinuities: int = 0
    rejected_source: int = 0
    wrong_product: int = 0


@dataclass(frozen=True)
class Packet:
    sample: Sample
    missing: int = 0
    discontinuity: bool = False
    same_seq_changed: bool = False
    raw_frame: bytes = b''


class StreamParser:
    def __init__(self, demo: bool = False, control: bool = False):
        self.buffer = bytearray()
        self.stats = Statistics()
        self.last_seq: int | None = None
        self.last_payload: bytes | None = None
        self.demo = demo
        self.wrong_product_events: int = 0
        self.control = control
        self.control_acks: list = []
        self.control_errors = 0

    def reconnect(self) -> None:
        self.buffer.clear()
        self.last_seq = None
        self.last_payload = None
        self.control_acks.clear()

    def pop_control_acks(self) -> list:
        acks, self.control_acks = self.control_acks, []
        return acks

    def pop_wrong_product_count(self) -> int:
        count = self.wrong_product_events
        self.wrong_product_events = 0
        return count

    def feed(self, data: bytes) -> list[Packet]:
        self.buffer.extend(data)
        packets = []
        while len(self.buffer) >= 2:
            index = self.buffer.find(SYNC)
            # D6 exists only at frame boundaries: a complete telemetry frame is
            # consumed below before markers within its payload are considered.
            control_index = self.buffer.find(b'\xd6') if self.control else -1
            if control_index >= 0 and (index < 0 or control_index < index):
                if control_index:
                    self.stats.noise_bytes += control_index
                    del self.buffer[:control_index]
                if len(self.buffer) < 7:
                    break
                from protocol.control import decode_ack
                candidate = bytes(self.buffer[:7])
                try:
                    ack = decode_ack(candidate)
                except ValueError:
                    self.control_errors += 1
                    # A truncated ACK must not swallow the next telemetry sync.
                    resync = candidate.find(SYNC, 1)
                    if resync < 0:
                        next_ack = candidate.find(b'\xd6', 1)
                        resync = next_ack if next_ack >= 0 else (6 if candidate[-1] == SYNC[0] else 7)
                    del self.buffer[:resync]
                else:
                    del self.buffer[:7]
                    if len(self.control_acks) < 64:
                        self.control_acks.append(ack)
                continue
            if index < 0:
                keep = int(self.buffer[-1] == SYNC[0] or (self.control and self.buffer[-1] == 0xd6))
                self.stats.noise_bytes += len(self.buffer) - keep
                self.buffer[:] = self.buffer[-1:] if keep else b''
                break
            if index:
                self.stats.noise_bytes += index
                del self.buffer[:index]
            if len(self.buffer) < 4:
                break
            # O-04: Detect actual Elderly 0x21 frames without mislabeling them as CRC/header errors.
            if self.buffer[2] == ELDERLY_VERSION:
                el_len = self.buffer[3]
                expected_kind = ELDERLY_LEN_TO_KIND.get(el_len)
                if expected_kind is not None:
                    total_len = el_len + 6
                    if len(self.buffer) < total_len:
                        break
                    candidate = bytes(self.buffer[:total_len])
                    if _is_valid_elderly_frame(candidate):
                        del self.buffer[:total_len]
                        self.stats.wrong_product += 1
                        self.wrong_product_events += 1
                        continue
            if self.buffer[2:4] != bytes((VERSION, PAYLOAD.size)):
                self.stats.header_errors += 1
                del self.buffer[0]
                continue
            if len(self.buffer) < FRAME_SIZE:
                break
            raw = bytes(self.buffer[:FRAME_SIZE])
            if crc8(raw[2:-1]) != raw[-1]:
                self.stats.crc_errors += 1
                del self.buffer[0]
                continue
            del self.buffer[:FRAME_SIZE]
            try:
                sample = decode(raw)
            except ValueError:
                self.stats.field_errors += 1
                continue
            if sample.demo != self.demo:
                self.stats.rejected_source += 1
                continue
            payload_bytes = raw[5:-1]
            delta = 1 if self.last_seq is None else (sample.seq - self.last_seq) & 0xff
            if delta == 0:
                if self.last_payload == payload_bytes:
                    # True duplicate frame: never inflate stats.frames or refresh freshness (O-03, O-NEW-03).
                    self.stats.duplicates += 1
                    continue
                # Same seq with DIFFERENT content/ticks -> probable reboot/out-of-order anomaly (O-03)!
                self.stats.frames += 1
                self.stats.discontinuities += 1
                self.last_seq = sample.seq
                self.last_payload = payload_bytes
                packets.append(Packet(sample, 0, True, True, raw))
                continue
            self.stats.frames += 1
            missing = delta - 1 if 1 < delta < 128 else 0
            discontinuity = delta != 1
            self.stats.lost_frames += missing
            self.stats.discontinuities += int(discontinuity)
            self.last_seq = sample.seq
            self.last_payload = payload_bytes
            packets.append(Packet(sample, missing, discontinuity, False, raw))
        return packets
