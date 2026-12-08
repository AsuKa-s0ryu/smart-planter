"""Thread-safe, opt-in physical-key session. No retries of a key, including on timeout.

Only next_write() yields bytes; the Receiver calls it in its serial worker. A
query ACK certifies this compact companion protocol, not firmware identity or
physical actuation. Reconnect/reboot/source changes discard authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
import threading
import time
import math

from protocol.control import Ack, Context, encode_command

ACK_TIMEOUT = 1.5
CONTEXT_TTL = 2.5
QUERY_INTERVAL = 1.0


@dataclass(frozen=True)
class Pending:
    seq: int
    key: int
    expected_context: int
    sent_at: float


class ClockSync:
    """Verified S4/S1/S2/S3 navigation, limited to clock HH:MM (seconds reset by MCU)."""
    def __init__(self, hour: int, minute: int, target_epoch: float | None = None, started_mono: float = 0):
        self.hour, self.minute = hour, minute
        self.status = 'running'
        self.message = '正在通过设备菜单设置时、分'
        self.expected: tuple[int | tuple[int, ...], int | None, int | None] | None = None
        self.flags: int | None = None
        self.editing_clock = False
        self.saving = False
        self.target_epoch = target_epoch
        self.started_mono = started_mono

    def abort(self, message: str):
        if self.status in ('running', 'keys_complete'):
            self.status, self.message = 'aborted', message

    def check_time(self, now: float, wall: float) -> bool:
        if self.target_epoch is not None and self.status in ('running', 'keys_complete'):
            if abs((wall - self.target_epoch) - (now - self.started_mono)) > 2:
                self.abort('电脑系统时间发生跳变；请重新点击校时')
            elif int(wall // 60) != int(self.target_epoch // 60):
                self.abort('电脑分钟已变化；本次校时停止，请重新点击校时')
        return self.status in ('running', 'keys_complete')

    @staticmethod
    def direction(current: int, target: int, modulus: int) -> int:
        return 1 if (target - current) % modulus <= (current - target) % modulus else 2

    def action(self, context: Context) -> int | None:
        if self.status != 'running':
            return None
        if context.pump:
            self.abort('观察到水泵运行，校时已中止')
            return None
        self.flags = context.raw & 7
        state = context.state
        hour = minute = None
        if state == 0:
            # The original firmware retains the previously selected menu item.
            key, state = 4, tuple(range(1, 11))
        elif state == 21:
            key, state = 4, 0
        elif state in (11, 12) and self.editing_clock:
            hour, minute = context.value1, context.value2
            target, current, modulus = (self.hour, hour, 24) if state == 11 else (self.minute, minute, 60)
            if current == target:
                key = 3
                state = 12 if state == 11 else 1
                if state == 1:
                    hour = minute = None
            else:
                key = self.direction(current, target, modulus)
                delta = 1 if key == 1 else -1
                if state == 11:
                    hour = (hour + delta) % 24
                else:
                    minute = (minute + delta) % 60
        elif 1 <= state <= 10:
            item = state - 1
            if item == 0:
                key, state = 3, 11
                self.editing_clock = True
            else:
                key = self.direction(item, 0, 10)
                state = ((item + (1 if key == 1 else -1)) % 10) + 1
        else:
            key, state = 4, (context.menu_item or 0) + 1
        self.expected = (state, hour, minute)
        return key

    def accepted(self, context: Context):
        if self.expected is None or context.pump or context.raw & 7 != self.flags:
            self.abort('设备状态发生变化，校时已中止')
            return
        state, hour, minute = self.expected
        state_matches = context.state in state if isinstance(state, tuple) else context.state == state
        if not state_matches or (hour is not None and context.value1 != hour) or (minute is not None and context.value2 != minute):
            self.abort('菜单或编辑值与预期不符，校时已中止')
            return
        if state == 1 and hour is None and minute is None and self.saving:
            self.status = 'keys_complete'
            self.message = '设备已确认保存按键；等待实时遥测确认时、分'
        self.expected = None

    def as_dict(self):
        return dict(status=self.status, message=self.message, hour=self.hour, minute=self.minute)


class RemoteSession:
    def __init__(self):
        self._lock = threading.RLock()
        self.enabled = self.bound = self.supported = False
        self.connected = self.demo = self.live = self.fresh = self.wrong_product = False
        self.context: Context | None = None
        self.context_at = float('-inf')
        self.pending: Pending | None = None
        self.queued: tuple[int, int] | None = None
        self._next_seq = 0
        self.next_query = 0.0
        self.message = '远程按键未启用（只读监测）'
        self.last_result: dict | None = None
        self.clock: ClockSync | None = None
        self.telemetry_pump = False

    @property
    def _gate(self):
        return self.connected and not self.demo and self.live and self.fresh and not self.wrong_product

    def _abort_clock(self, reason):
        if self.clock:
            self.clock.abort(reason)

    def _clear(self, reason: str, unknown: bool = False):
        if self.pending and self.pending.key:
            self.last_result = dict(status='unknown' if unknown else 'cancelled', key=self.pending.key,
                                    seq=self.pending.seq, message=reason)
        self.pending = self.queued = None
        self.supported = False
        self.context = None
        self.context_at = float('-inf')
        self.next_query = 0
        self._abort_clock(reason)
        self.message = reason

    def set_enabled(self, enabled: bool, binding_confirmed: bool = False) -> bool:
        with self._lock:
            if not enabled:
                self.enabled = self.bound = False
                self._clear('远程按键未启用（只读监测）', unknown=True)
                return True
            if not binding_confirmed or not self._gate:
                self.message = '请先确认设备绑定，并等待真实办公版实时数据'
                return False
            self._clear('正在查询设备远程按键能力')
            self.enabled = self.bound = True
            return True

    def transport_reset(self, reason='链路已重置，请重新确认并启用远程按键'):
        with self._lock:
            self.enabled = self.bound = False
            self.connected = self.live = self.fresh = False
            self._clear(reason, unknown=True)

    def update_gate(self, *, connected: bool, demo: bool, live: bool, fresh: bool,
                    wrong_product: bool, now: float | None = None):
        with self._lock:
            previous_gate = self._gate
            self.connected, self.demo, self.live, self.fresh, self.wrong_product = connected, demo, live, fresh, wrong_product
            if demo or wrong_product or (previous_gate and not connected):
                self.enabled = self.bound = False
                self._clear('设备来源、产品或连接已改变，请重新确认远程按键', unknown=True)
            elif previous_gate and not self._gate:
                self._clear('实时数据不可用；已清除待发按键，等待重新查询', unknown=True)

    def _ready(self, now: float) -> bool:
        return bool(self.enabled and self.bound and self._gate and self.supported and self.context
                    and now - self.context_at <= CONTEXT_TTL and not self.pending and not self.queued)

    def enqueue_key(self, key: int, expected_context: int, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if key not in (1, 2, 3, 4) or not self._ready(now) or (self.clock and self.clock.status == 'running'):
                return False
            if expected_context != self.context.raw:
                self.message = '设备界面已改变，请等待新状态后重试'
                return False
            self.queued = (key, expected_context)
            return True

    def enqueue_clock_sync(self, hour: int, minute: int, now: float | None = None,
                           target_epoch: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if not 0 <= hour < 24 or not 0 <= minute < 60 or not self._ready(now) or self.context.pump or self.telemetry_pump:
                return False
            if self.clock and self.clock.status == 'running':
                return False
            if target_epoch is not None:
                try:
                    target = time.localtime(target_epoch)
                    if not math.isfinite(target_epoch) or (hour, minute) != (target.tm_hour, target.tm_min):
                        return False
                except (TypeError, ValueError, OverflowError, OSError):
                    return False
            self.clock = ClockSync(hour, minute, target_epoch, now)
            return True

    def next_write(self, now: float | None = None) -> bytes | None:
        now = time.monotonic() if now is None else now
        with self._lock:
            if not self.enabled or not self.bound or not self._gate:
                return None
            if self.clock:
                self.clock.check_time(now, time.time())
            if self.pending:
                if now - self.pending.sent_at < ACK_TIMEOUT:
                    return None
                reason = '按键确认超时，执行结果未知；不会重发，正在重新查询' if self.pending.key else '设备未响应远程能力查询，控制保持禁用'
                self._clear(reason, unknown=True)
                self.next_query = now + QUERY_INTERVAL
                return None
            if self.context and now - self.context_at > CONTEXT_TTL:
                self._clear('设备界面状态已过期，正在重新查询')
            if self.clock and self.clock.status == 'running' and not self.queued:
                if not self._ready(now):
                    self._abort_clock('设备状态不再新鲜，校时已中止')
                else:
                    self.clock.saving = self.clock.editing_clock and self.context.state == 12 and self.context.value2 == self.clock.minute
                    key = self.clock.action(self.context)
                    if key is not None:
                        self.queued = (key, self.context.raw)
            if self.queued:
                key, expected = self.queued
                self.queued = None
                # Revalidate immediately before yielding bytes to the worker.
                if not self.supported or not self.context or expected != self.context.raw or now - self.context_at > CONTEXT_TTL:
                    self._abort_clock('待发按键状态已失效，校时已中止')
                    return None
            elif now >= self.next_query:
                key, expected = 0, 0
            else:
                return None
            seq = self._next_seq
            self._next_seq = (seq + 1) & 255
            self.pending = Pending(seq, key, expected, now)
            return encode_command(seq, key, expected)

    def receive_ack(self, ack: Ack, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            pending = self.pending
            if (not self.enabled or not self._gate or pending is None or ack.seq != pending.seq
                    or ack.key != pending.key or now - pending.sent_at >= ACK_TIMEOUT):
                return False
            self.pending = None
            self.next_query = now + QUERY_INTERVAL
            if ack.result:
                messages = {1: '设备界面已改变，按键未执行', 2: '本地按键或设备忙，远程按键未执行', 3: '设备报告重复序号，执行结果需重新确认'}
                self.last_result = dict(status='rejected', key=ack.key, seq=ack.seq, result=ack.result, message=messages[ack.result])
                self._clear(messages[ack.result])
                return True
            self.supported = True
            self.context, self.context_at = ack.context, now
            if ack.key:
                self.last_result = dict(status='accepted', key=ack.key, seq=ack.seq, result=0,
                                        message='设备已确认按键路径；实际运行状态以实时遥测为准')
                self.message = self.last_result['message']
                if self.clock and self.clock.status == 'running':
                    self.clock.accepted(ack.context)
                    self.clock.check_time(now, time.time())
            else:
                self.message = '设备已响应远程按键查询'
            return True

    def write_next(self, writer, now: float | None = None) -> bytes | None:
        """Atomically gate and write on the worker; a consent change cannot slip between them."""
        with self._lock:
            outgoing = self.next_write(now)
            if outgoing is not None:
                if writer(outgoing) != len(outgoing):
                    raise OSError('远程按键写入不完整，执行结果未知')
            return outgoing

    def observe_telemetry(self, sample):
        with self._lock:
            self.telemetry_pump = sample.pump
            if not self.clock:
                return
            self.clock.check_time(time.monotonic(), time.time())
            if sample.pump:
                self._abort_clock('实时遥测显示水泵运行，校时已中止')
            elif self.clock.status == 'keys_complete' and sample.device_time:
                if sample.device_time[11:16] == f'{self.clock.hour:02d}:{self.clock.minute:02d}':
                    self.clock.status = 'confirmed'
                    self.clock.message = '实时遥测已确认设备时、分'

    def snapshot(self, now: float | None = None) -> dict:
        now = time.monotonic() if now is None else now
        with self._lock:
            macro_busy = bool(self.clock and self.clock.status == 'running')
            return dict(enabled=self.enabled, supported=self.supported, ready=self._ready(now) and not macro_busy,
                        busy=bool(self.pending or self.queued or macro_busy), bound=self.bound,
                        live=self.live, fresh=self.fresh, product='wrong_product' if self.wrong_product else 'office',
                        source='demo' if self.demo else 'device', message=self.message,
                        context=self.context.as_dict() if self.context else None,
                        context_fresh=bool(self.context and now - self.context_at <= CONTEXT_TTL),
                        last_result=dict(self.last_result) if self.last_result else None,
                        clock_sync=self.clock.as_dict() if self.clock else dict(status='idle'))
