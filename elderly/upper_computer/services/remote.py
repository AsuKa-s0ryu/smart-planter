"""One in-flight physical key, matched context+draft, no automatic action retry."""
from dataclasses import dataclass
import threading
import time

from protocol.control import Context, encode_command

ACK_TIMEOUT = 1.5
CONTEXT_TTL = 2.5


@dataclass(frozen=True)
class Pending:
    seq: int
    key: int
    sent_at: float


class RemoteSession:
    def __init__(self):
        self._lock = threading.RLock()
        self.enabled = self.supported = self.connected = self.live = False
        self.demo = self.wrong_product = False
        self.fresh_until = float('-inf')
        self.context = None
        self.context_at = float('-inf')
        self.pending = self.queued = None
        self.next_query = 0.0
        self._seq = 0
        self.message = '连接真实设备后，可启用蓝牙按键'
        self.last_result = None

    def _gate(self, now):
        return self.connected and self.live and not self.demo and not self.wrong_product and now <= self.fresh_until

    def _clear(self, message):
        if self.pending and self.pending.key:
            self.last_result = dict(key=self.pending.key, status='unknown', message='执行结果未知；不会自动重发')
        self.pending = self.queued = self.context = None
        self.supported = False
        self.context_at = float('-inf')
        self.next_query = 0
        self.message = message

    def transport_reset(self, message='连接已改变，请重新启用蓝牙按键'):
        with self._lock:
            self.enabled = self.connected = self.live = False
            self.fresh_until = float('-inf')
            self._clear(message)

    def update_gate(self, *, connected, demo, live, received_mono, wrong_product=False, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            self.connected, self.demo, self.live, self.wrong_product = connected, demo, live, wrong_product
            self.fresh_until = float('-inf') if received_mono is None else received_mono + 3
            if self.enabled and not self._gate(now):
                self.enabled = False
                self._clear('实时数据不可用，蓝牙按键已关闭；连接恢复后请重新启用')

    def set_enabled(self, enabled, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            if enabled and not self._gate(now):
                self.message = '请先连接真实老年人版设备，并等待连续实时数据'
                return False
            self.enabled = enabled
            self._clear('正在确认设备是否支持蓝牙按键' if enabled else '蓝牙按键已关闭')
            return True

    def _ready(self, now):
        return bool(self.enabled and self._gate(now) and self.supported and self.context is not None
                    and now-self.context_at <= CONTEXT_TTL and not self.pending and not self.queued)

    def enqueue_key(self, key, context: Context, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            if key not in range(1, 7) or not self._ready(now) or context != self.context:
                return False
            # Long holds are meaningful only on home/detail, short S4 only in menus.
            if (context.state >= 2 and key > 4) or (context.state < 2 and key == 4):
                return False
            self.queued = (key, context)
            return True

    def next_write(self, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            if not self.enabled:
                return None
            if not self._gate(now):
                self.enabled = False
                self._clear('实时状态已过期，蓝牙按键已关闭')
                return None
            if self.pending:
                if now-self.pending.sent_at >= ACK_TIMEOUT:
                    action = bool(self.pending.key)
                    self._clear('按键回执超时，执行结果未知；不会重发' if action else '未收到遥控能力回执；请烧录 V1.0.5 HEX')
                    self.next_query = now+1
                return None
            if self.queued:
                key, context = self.queued
                self.queued = None
                if not self.supported or self.context != context or now-self.context_at > CONTEXT_TTL:
                    self._clear('按键上下文已过期，请等待设备新状态')
                    return None
            elif now >= self.next_query:
                key, context = 0, Context(0)
            else:
                return None
            self.pending = Pending(self._seq, key, now)
            self._seq = (self._seq+1) & 255
            return encode_command(self.pending.seq, key, context)

    def write_next(self, writer, now=None):
        with self._lock:
            outgoing = self.next_write(now)
            if outgoing is not None and writer(outgoing) != len(outgoing):
                self.transport_reset('写入未完成，执行结果未知；蓝牙按键已关闭')
                raise OSError(self.message)
            return outgoing

    def receive_ack(self, ack, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            p = self.pending
            if not self.enabled or not self._gate(now) or not p or ack.seq != p.seq or ack.key != p.key or now-p.sent_at >= ACK_TIMEOUT:
                return False
            self.pending = None
            self.next_query = now+1
            if ack.result:
                message = {1: '设备界面或编辑数值已改变，按键未执行', 2: '正在使用实体按键，远程按键未执行',
                           3: '设备拒绝重复序号；请核对当前状态'}[ack.result]
                self._clear(message)
                self.last_result = dict(key=ack.key, status='rejected', message=message)
                self.next_query = now+1
            else:
                self.supported = True
                self.context, self.context_at = ack.context, now
                self.message = '设备已确认按键；养护结果请看实时状态' if ack.key else '设备已就绪，可以使用下方按键'
                if ack.key:
                    self.last_result = dict(key=ack.key, status='accepted', message=self.message)
            return True

    def snapshot(self, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            return dict(enabled=self.enabled, supported=self.supported, ready=self._ready(now),
                        can_enable=self._gate(now), busy=bool(self.pending or self.queued),
                        context=self.context.as_dict() if self.context is not None else None,
                        message=self.message, last_result=self.last_result)
