"""Compact V0.2.7 companion frames; unchanged Office 0x11 telemetry remains authoritative.

CRC-8/SMBUS covers bytes after the C6/D6 marker and before the CRC. Eight-bit
sequences and context checks cannot authenticate a device or distinguish a very
late same-key ACK after sequence wrap; this is a local Bluetooth companion link.
"""
from __future__ import annotations

from dataclasses import dataclass
from protocol.frame import crc8

COMMAND_MARKER = 0xc6
ACK_MARKER = 0xd6
ACK_SIZE = 7
MENU_LABELS = ('设备时钟', '闹钟时间', '闹钟开关', '浇水秒数', '自动间隔',
               '干燥阈值', '湿润阈值', '干燥极性', '立即闹钟', '硬件诊断')


@dataclass(frozen=True)
class Context:
    raw: int
    value1: int = 0
    value2: int = 0

    def __post_init__(self):
        if not 0 <= self.raw <= 175 or not 0 <= self.value1 <= 255 or not 0 <= self.value2 <= 255:
            raise ValueError('invalid remote context')
        if self.is_time_editor:
            if self.value1 >= 24 or self.value2 >= 60:
                raise ValueError('invalid editor hour/minute')
        elif self.value2 != 0:
            raise ValueError('unexpected remote value2')

    @property
    def state(self) -> int:
        return self.raw >> 3

    @property
    def mode(self) -> int:
        return (self.raw >> 2) & 1

    @property
    def mute(self) -> bool:
        return bool(self.raw & 2)

    @property
    def pump(self) -> bool:
        return bool(self.raw & 1)

    @property
    def is_time_editor(self) -> bool:
        return 11 <= self.state <= 14

    @property
    def menu_item(self) -> int | None:
        if 1 <= self.state <= 10:
            return self.state - 1
        if self.is_time_editor:
            return (self.state - 11) // 2
        if 15 <= self.state <= 20:
            return self.state - 13
        return None

    @property
    def phase(self) -> int | None:
        return (self.state - 11) % 2 if self.is_time_editor else None

    def as_dict(self) -> dict:
        item = self.menu_item
        label = MENU_LABELS[item] if item is not None else None
        title = '主界面' if self.state == 0 else '硬件诊断' if self.state == 21 else label
        return dict(raw=self.raw, state=self.state, title=title, menu_item=item,
                    menu_label=label, phase=self.phase,
                    hour=self.value1 if self.is_time_editor else None,
                    minute=self.value2 if self.is_time_editor else None,
                    value=self.value1 if 15 <= self.state <= 20 else None,
                    mode=self.mode, mute=self.mute, pump=self.pump)


@dataclass(frozen=True)
class Ack:
    seq: int
    key: int
    result: int
    context: Context


def encode_command(seq: int, key: int, expected_context: int = 0) -> bytes:
    if not 0 <= seq <= 255 or not 0 <= key <= 4:
        raise ValueError('invalid remote sequence/key')
    Context(expected_context)
    body = bytes((seq, key, expected_context))
    return bytes((COMMAND_MARKER,)) + body + bytes((crc8(body),))


def decode_ack(raw: bytes) -> Ack:
    if len(raw) != ACK_SIZE or raw[0] != ACK_MARKER or crc8(raw[1:-1]) != raw[-1]:
        raise ValueError('invalid remote ACK framing/CRC')
    key, result = raw[2] & 7, raw[2] >> 3
    if key > 4 or result > 3 or (key == 0 and result != 0):
        raise ValueError('invalid remote ACK key/result')
    context = Context(raw[3], raw[4], raw[5])
    state, value = context.state, context.value1
    if not context.is_time_editor:
        limits = {15: (0, 1), 16: (1, 5), 17: (1, 120), 18: (1, 255), 19: (0, 254), 20: (0, 1)}
        low, high = limits.get(state, (0, 255))
        if not low <= value <= high:
            raise ValueError('invalid remote editor draft')
    return Ack(raw[1], key, result, context)
