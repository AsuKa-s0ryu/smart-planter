from __future__ import annotations

import time
from database.store import Store
from protocol.frame import Packet, Sample
from services.diagnostics import hardware_status


class Monitor:
    def __init__(self, store: Store):
        self.store = store
        self.session = store.start_session()
        self.last: Sample | None = None
        self.last_monotonic: float | None = None
        self.last_received: float | None = None
        self.continuous = False
        self.watering_id: int | None = None
        self.stale_reported = False
        self.faults: set[str] = set()

    def ingest(self, packet: Packet, at: float | None = None, monotonic: float | None = None) -> None:
        at = time.time() if at is None else at
        monotonic = time.monotonic() if monotonic is None else monotonic
        sample = packet.sample
        if sample.demo != (self.store.source == 'demo'):
            raise ValueError('拒绝将演示帧写入真实设备历史')
        if packet.discontinuity:
            self.gap('序号跳变：丢帧或设备重启/乱序', at)
        if self.last_monotonic is not None and monotonic - self.last_monotonic > 3:
            self.gap('超过3秒没有有效数据', at)
        if not self.continuous and self.last is not None:
            self.store.event(self.session, at, 'communication', '有效数据恢复')
        if sample.pump:
            if self.watering_id is None:
                known = self.continuous and self.last is not None and not self.last.pump
                self.watering_id = self.store.watering_start(self.session, at, sample, known)
                self.store.event(self.session, at, 'watering', ('自动' if sample.automatic else '手动') + '浇水已观察到')
        elif self.watering_id is not None:
            self.store.watering_end(self.watering_id, at, self.continuous)
            self.watering_id = None
            self.store.event(self.session, at, 'watering', '浇水结束已观察到；具体停止原因未知')
        faults = {f'{name}：{text}' for name, text, severity in hardware_status(sample) if severity == 'error'}
        for fault in sorted(faults - self.faults):
            self.store.event(self.session, at, 'fault', fault, 'error')
        for fault in sorted(self.faults - faults):
            self.store.event(self.session, at, 'recovery', '状态恢复：' + fault)
        self.faults = faults
        self.store.append_sample(sample, self.session, at, 'continuous' if self.continuous else 'new_segment')
        self.last, self.last_monotonic, self.last_received = sample, monotonic, at
        self.continuous = True
        self.stale_reported = False

    def gap(self, reason: str, at: float | None = None) -> None:
        at = time.time() if at is None else at
        if self.watering_id is not None:
            self.store.watering_end(self.watering_id, None, False, reason + '，结束时间未知')
            self.watering_id = None
        if self.continuous or not self.stale_reported:
            self.store.event(self.session, at, 'communication', reason, 'warn')
        self.continuous = False
        self.stale_reported = True

    def expired(self, monotonic: float | None = None) -> bool:
        now = time.monotonic() if monotonic is None else monotonic
        return self.last_monotonic is None or now - self.last_monotonic > 3 or not self.continuous

    def tick(self) -> bool:
        if self.last_monotonic is not None and self.expired() and not self.stale_reported:
            self.gap('数据已过期：超过3秒没有有效帧')
        return self.expired()
