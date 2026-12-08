"""Elderly C7/D7 physical keys, deliberately incompatible with Office C6/D6."""
from dataclasses import dataclass

from protocol.frame import crc8

MENU_LABELS = ('低温保护下限', '高温提醒上限', '单次浇水秒数', '停泵等待分钟',
               '干燥阈值', '湿润阈值', 'ADC方向', '软件时钟小时', '软件时钟分钟')
KEY_LABELS = {1: 'S1 浇水／停止', 2: 'S2 详情', 3: 'S3 静音', 4: 'S4 返回',
              5: 'S4 长按：进入设置', 6: 'S2 长按：检查后恢复'}


@dataclass(frozen=True)
class Context:
    raw: int
    value: int = 0

    def __post_init__(self):
        if not 0 <= self.raw < 160 or self.raw & 4 or not 0 <= self.value <= 255:
            raise ValueError('invalid Elderly remote context')
        if self.editing:
            low, high = ((5, 20), (25, 45), (1, 5), (1, 120), (1, 254),
                         (0, 253), (0, 1), (0, 23), (0, 59))[self.item]
            if not low <= self.value <= high:
                raise ValueError('invalid Elderly draft')
        elif self.value:
            raise ValueError('unexpected Elderly draft')

    @property
    def state(self):
        return self.raw >> 3

    @property
    def editing(self):
        return self.state >= 11

    @property
    def item(self):
        return self.state - (11 if self.editing else 2) if self.state >= 2 else None

    @property
    def pump(self):
        return bool(self.raw & 1)

    def as_dict(self):
        return dict(raw=self.raw, value=self.value, state=self.state, editing=self.editing,
                    item=self.item, pump=self.pump, mute=bool(self.raw & 2),
                    title=MENU_LABELS[self.item] if self.item is not None else ('土壤详情' if self.state else '自动养护首页'))


@dataclass(frozen=True)
class Ack:
    seq: int
    key: int
    result: int
    context: Context


def encode_command(seq: int, key: int, context: Context | None = None):
    if not 0 <= seq <= 255 or key not in range(7):
        raise ValueError('invalid Elderly sequence/key')
    context = context or Context(0)
    body = bytes((seq, key, context.raw, context.value))
    return b'\xc7' + body + bytes((crc8(body),))


def decode_ack(raw: bytes):
    if len(raw) != 7 or raw[0] != 0xd7 or raw[5] != 0x25 or crc8(raw[1:6]) != raw[6]:
        raise ValueError('invalid Elderly ACK framing/capability/CRC')
    key, result = raw[2] & 7, raw[2] >> 3
    if key > 6 or result > 3 or (not key and result):
        raise ValueError('invalid Elderly ACK result')
    return Ack(raw[1], key, result, Context(raw[3], raw[4]))
