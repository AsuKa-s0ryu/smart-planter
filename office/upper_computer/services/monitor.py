"""Office telemetry monitor with continuity, backlog isolation, monotonic watering duration, and wall-clock protection (O-01..O-04, O-07, O-NEW-08)."""
from __future__ import annotations

import time
from database.store import Store
from protocol.frame import Packet, Sample
from services.continuity import ContinuityTracker, Quality, STALE_SECONDS
from services.diagnostics import hardware_status


class Monitor:
    def __init__(self, store: Store, profile_id: str = ''):
        self.store = store
        self.profile_id = profile_id
        self.session = store.start_session(profile_id=profile_id)
        self.continuity_tracker = ContinuityTracker()
        self.last: Sample | None = None
        self.last_live_sample: Sample | None = None
        self.last_monotonic: float | None = None
        self.last_received: float | None = None
        self.last_wall_monotonic_delta: float | None = None
        self.continuous = False
        self.watering_id: int | None = None
        self.watering_start_mono: float | None = None
        self.watering_automatic: bool | None = None
        self.watering_last_pump_left: int | None = None
        self.watering_last_auto_count: int | None = None
        self.watering_wall_jumped: bool = False
        self.stale_reported = False
        self.wrong_product_active = False
        self.faults: set[str] = set()
        self.quality: Quality = Quality('offline', '等待设备数据', False)

    def note_wrong_product(self, at: float | None = None) -> None:
        at = time.time() if at is None else at
        self.quality = Quality('wrong_product', '当前连接的是老年人版设备，请使用安心养护上位机。', False)
        if not self.wrong_product_active:
            self.wrong_product_active = True
            self.gap('检测到老年人版（0x21）设备帧，已拒绝写入办公版记录', at)

    def ingest(
        self,
        packet: Packet,
        at: float | None = None,
        monotonic: float | None = None,
        backlog: bool = False,
        batch_id: str = '',
    ) -> None:
        at = time.time() if at is None else at
        monotonic = time.monotonic() if monotonic is None else monotonic
        sample = packet.sample
        if sample.demo != (self.store.source == 'demo'):
            raise ValueError('拒绝将演示帧写入真实设备历史' if sample.demo else '拒绝将真实设备帧写入演示历史')

        if self.wrong_product_active:
            self.wrong_product_active = False
            self.store.event(self.session, at, 'communication', '已恢复接收办公版（0x11）有效设备帧')

        # Evaluate continuity, 16-bit tick wraparound, short-reboot aliasing, backlog, and wall jumps.
        prev_mono = self.last_monotonic
        prev_wall = self.last_received
        quality, anomaly_reasons = self.continuity_tracker.observe(
            ticks=sample.ticks,
            mono=monotonic,
            wall=at,
            parser_discontinuity=packet.discontinuity,
            same_seq_changed=packet.same_seq_changed,
            backlog=backlog,
        )
        self.quality = quality

        wall_jumped = False
        if prev_mono is not None and prev_wall is not None:
            if abs((at - prev_wall) - (monotonic - prev_mono)) > 5.0:
                wall_jumped = True
                self.watering_wall_jumped = True
                self.store.event(self.session, at, 'communication', '检测到电脑系统时间跳变，浇水持续改用单调时钟计算', 'warn')

        has_break = (
            packet.discontinuity
            or packet.same_seq_changed
            or (prev_mono is not None and monotonic - prev_mono > STALE_SECONDS)
            or any('设备计时间断' in r or '同帧序号' in r for r in anomaly_reasons)
        )
        if has_break:
            reason = anomaly_reasons[0] if anomaly_reasons else '序号跳变：丢帧或设备重启/乱序'
            self.gap(reason, at)

        is_backlog = quality.code == 'backlog'
        if is_backlog:
            # Close any open watering conservatively if backlog arrives (timing compressed).
            if self.watering_id is not None:
                self.store.watering_end(
                    self.watering_id, None, False,
                    '串口积压导致接收时间压缩，观测区间不完整',
                    time_quality='backlog',
                )
                self._clear_watering_state()

        if not self.continuous and self.last is not None and quality.live:
            self.store.event(self.session, at, 'communication', '有效数据恢复')

        # Watering state tracking with monotonic duration and back-to-back cycle detection (O-07, O-NEW-08).
        if not is_backlog:
            if sample.pump:
                cycle_changed = (
                    self.watering_id is not None
                    and (
                        (self.watering_automatic is not None and self.watering_automatic != sample.automatic)
                        or (self.watering_last_pump_left is not None and sample.pump_left > self.watering_last_pump_left)
                        or (self.watering_last_auto_count is not None and sample.auto_count != self.watering_last_auto_count and sample.automatic)
                    )
                )
                if cycle_changed and self.watering_id is not None:
                    self.store.watering_end(
                        self.watering_id, None, False,
                        '相邻1秒快照间水泵周期切换，准确边界未知',
                        time_quality='wall_jump' if self.watering_wall_jumped else 'normal',
                    )
                    self._clear_watering_state()
                if self.watering_id is None:
                    known = self.continuous and self.last is not None and not self.last.pump and not cycle_changed
                    self.watering_id = self.store.watering_start(
                        self.session, at, sample, known,
                        time_quality='wall_jump' if wall_jumped else 'normal',
                    )
                    self.watering_start_mono = monotonic if known else None
                    self.watering_automatic = sample.automatic
                    self.watering_last_pump_left = sample.pump_left
                    self.watering_last_auto_count = sample.auto_count
                    self.watering_wall_jumped = wall_jumped
                    self.store.event(self.session, at, 'watering', ('自动' if sample.automatic else '手动') + '浇水已观察到')
                else:
                    self.watering_last_pump_left = sample.pump_left
                    self.watering_last_auto_count = sample.auto_count
                    self.store.watering_touch(self.watering_id, at)
            elif self.watering_id is not None:
                mono_duration = (
                    max(0.0, monotonic - self.watering_start_mono)
                    if self.watering_start_mono is not None
                    else None
                )
                tq = 'wall_jump' if self.watering_wall_jumped else 'normal'
                note = '期间存在系统时间校时，观测持续按单调时钟计算' if self.watering_wall_jumped else ''
                self.store.watering_end(
                    self.watering_id, at, self.continuous, note,
                    observed_mono_seconds=mono_duration,
                    time_quality=tq,
                )
                self._clear_watering_state()
                self.store.event(self.session, at, 'watering', '浇水结束已观察到；具体停止原因未知')

        # Hardware fault transitions (only emit on live frames; record sample regardless).
        if not is_backlog:
            faults = {f'{name}：{text}' for name, text, severity in hardware_status(sample) if severity == 'error'}
            for fault in sorted(faults - self.faults):
                self.store.event(self.session, at, 'fault', fault, 'error')
            for fault in sorted(self.faults - faults):
                self.store.event(self.session, at, 'recovery', '状态恢复：' + fault)
            self.faults = faults

        seg_label = 'continuous' if (self.continuous and not has_break and not is_backlog) else 'new_segment'
        tq_sample = 'backlog' if is_backlog else ('wall_jump' if wall_jumped else 'normal')
        self.store.append_sample(
            sample, self.session, at, seg_label,
            quality=quality.code,
            batch_id=batch_id,
            mono=monotonic,
            time_quality=tq_sample,
            raw_frame=packet.raw_frame,
        )
        self.last = sample
        if quality.live:
            self.last_live_sample = sample
            self.last_monotonic = monotonic
            self.last_received = at
            self.continuous = True
            self.stale_reported = False
        else:
            # Backlog / syncing frames do NOT refresh last_monotonic / live freshness (O-02).
            self.continuous = False

    def _clear_watering_state(self) -> None:
        self.watering_id = None
        self.watering_start_mono = None
        self.watering_automatic = None
        self.watering_last_pump_left = None
        self.watering_last_auto_count = None
        self.watering_wall_jumped = False

    def gap(self, reason: str, at: float | None = None) -> None:
        at = time.time() if at is None else at
        if self.watering_id is not None:
            self.store.watering_end(
                self.watering_id, None, False, reason + '，结束时间未知',
                time_quality='wall_jump' if self.watering_wall_jumped else 'normal',
            )
            self._clear_watering_state()
        if self.continuous or not self.stale_reported:
            self.store.event(self.session, at, 'communication', reason, 'warn')
        self.continuous = False
        self.stale_reported = True

    def finish_session(self, clean: bool = True, reason: str = '监测会话正常结束') -> None:
        if self.watering_id is not None:
            self.gap(reason)
        else:
            self.continuous = False
            self.stale_reported = True
        self.store.end_session(self.session, clean=clean)

    def expired(self, monotonic: float | None = None) -> bool:
        now = time.monotonic() if monotonic is None else monotonic
        return self.last_monotonic is None or now - self.last_monotonic > STALE_SECONDS or not self.continuous

    def tick(self, monotonic: float | None = None) -> bool:
        now = time.monotonic() if monotonic is None else monotonic
        if self.last_monotonic is not None and self.expired(now) and not self.stale_reported:
            self.gap('数据已过期：超过3秒没有有效帧')
            self.quality = Quality('stale', '超过3秒未收到有效实时数据', False)
        return self.expired(now)
