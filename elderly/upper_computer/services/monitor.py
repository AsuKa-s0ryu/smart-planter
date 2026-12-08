from dataclasses import dataclass
import time
import uuid

from protocol.frame import DeviceEvent, EVENT_NAMES, Parameters, Progress, Status
from services.care_state import interpret
from services.continuity import Continuity, Quality


@dataclass(frozen=True)
class View:
    status: Status | None
    parameters: Parameters | None
    progress: Progress | None
    quality: Quality
    received_mono: float | None
    received_utc: float | None
    segment: str


class Monitor:
    def __init__(self, store):
        self.store = store
        self.continuity = Continuity()
        self.segment = uuid.uuid4().hex
        self.status = self.parameters = self.progress = None
        self.received_mono = self.received_utc = None
        self._status_segment = None
        self._wall = self._mono = None
        self._water = self._source = self._event_seq = self._loss = None
        self._event_last = None
        self._active = {r[0] for r in store.db.execute("SELECT key FROM reminders WHERE active!=0 AND key IN ('temp_fault','soil_fault','low','high','retry')")}
        self.offline = False
        self._expired_broken = False

    def _break(self, reason, utc, *, clear=True):
        if self._water is not None:
            self.store.end_watering(self._water, reason=reason)
        self._water = self._source = self._event_seq = self._event_last = None
        self.segment = uuid.uuid4().hex
        self.continuity.reset()
        if clear:
            self.parameters = self.progress = None

    def disconnect(self, reason, *, utc=None, mono=None):
        utc = time.time() if utc is None else utc
        self._break(reason, utc)
        self.continuity.reset()
        self.offline = True
        self.store.unknown_reminders(utc)
        self.store.reminder("connection", "连接中断，当前状态未知", reason,
                            "检查设备供电、蓝牙配对与连接端口。", utc)
        self.store.flush()

    def ingest(self, packet, *, utc=None, mono=None, backlog=False, batch_id=None):
        utc = time.time() if utc is None else utc
        mono = time.monotonic() if mono is None else mono
        if packet.demo != self.store.demo:
            raise ValueError("数据来源不匹配")
        if packet.duplicate:
            return self.view(mono)
        self.poll(mono=mono, utc=utc)
        if self._mono is not None and mono - self._mono > 3 and not self._expired_broken:
            self._break("有效帧接收中断，不能确认跨间隙的启停", utc)
            self.store.unknown_reminders(utc)
        if self._wall is not None and abs((utc - self._wall) - (mono - self._mono)) > 2:
            self._break("电脑时钟调整，事件日历时间不连续", utc)
            self.store.reminder("pc_clock", "电脑时间发生调整", "历史保留收到时间，持续时间不会用墙钟差值伪造。",
                                "核对电脑时间；此段记录的日历顺序可能与接收顺序不同。", utc)
        self._wall, self._mono = utc, mono
        if packet.discontinuity:
            self._break("数据帧有缺口，记录不完整", utc)
        record = packet.record
        if hasattr(record, "lost_events"):
            loss = record.lost_events
            if self._loss is not None and loss != self._loss:
                self._break("设备报告事件丢失或计数重置", utc)
                self.store.reminder("event_loss", "部分设备事件未能保留", f"设备报告丢失计数：{loss}。",
                                    "查看不完整记录；当前单向链路不能保证事件必达。", utc)
            self._loss = loss
        if isinstance(record, Status):
            quality = self.continuity.observe(record.uptime, mono, backlog=backlog, discontinuity=packet.discontinuity)
            if quality.boundary:
                restarted = quality.restarted
                self._break(quality.label, utc)
                self._loss = record.lost_events
                if restarted:
                    self.store.reminder("restart", "检测到设备运行时间重新开始", "已分开保存重启前后的记录。",
                                        "设备RAM参数与软件时钟可能已恢复默认，请在设备上核对。", utc)
                quality = self.continuity.observe(record.uptime, mono, backlog=backlog, discontinuity=packet.discontinuity)
            if not quality.live and self.received_mono is not None and mono - self.received_mono > 3:
                self._break("有效状态接收间断", utc)
            self.status, self.received_utc, self.received_mono = record, utc, mono
            self._status_segment = self.segment
            self.offline = False
            self._expired_broken = False
            self.store.sample(record, seq=packet.seq, utc=utc, mono=mono, segment=self.segment, quality=quality.key)
            if quality.live:
                state = interpret(record, parameters=self.view(mono).parameters)
                current = {a.key for a in state.alerts}
                for a in state.alerts:
                    self.store.reminder(a.key, a.title, a.explanation, a.action, utc)
                for key in self._active - current:
                    old = self.store.db.execute("SELECT title FROM reminders WHERE key=? ORDER BY id DESC LIMIT 1", (key,)).fetchone()
                    self.store.reminder(key, old[0] if old else key, "已由新的有效设备状态确认解除", "继续留意设备提醒。", utc, active=0)
                self._active = current
                self.store.reminder("connection", "连接已恢复", "已收到连续有效Elderly数据", "", utc, active=0)
        elif isinstance(record, Parameters):
            self.parameters = record
            self.store.auxiliary(record, seq=packet.seq, utc=utc, mono=mono, segment=self.segment)
        elif isinstance(record, Progress):
            self.progress = record
            self.store.auxiliary(record, seq=packet.seq, utc=utc, mono=mono, segment=self.segment)
        elif isinstance(record, DeviceEvent):
            self._ingest_event(record, utc, mono)
        self.store.wire(packet, utc=utc, mono=mono, segment=self.segment,
                        quality=self.continuity.quality.key, batch_id=batch_id)
        return self.view(mono)

    def _ingest_event(self, e, utc, mono):
        signature = (e.event_seq, e.uptime, e.code_source, e.value)
        if signature == self._event_last:
            return
        if self._event_seq is not None and (e.event_seq - self._event_seq) & 65535 != 1:
            self._break("设备事件序号有缺口，不能确认完整启停", utc)
        if e.code == 22:
            self._break("收到设备启动事件", utc)
            self.continuity.reset()
        self._event_seq, self._event_last = e.event_seq, signature
        quality = self.continuity.quality.key
        event_id = self.store.event(e, utc=utc, mono=mono, segment=self.segment, quality=quality,
                                    title=EVENT_NAMES.get(e.code, "未知设备事件"))
        if e.code == 1:
            if self._water is not None:
                self._break("收到新的开泵事件，但前一结束事件缺失", utc, clear=False)
            context = self.status if (self.status is not None and self._status_segment == self.segment
                and self.received_mono is not None and 0 <= mono - self.received_mono <= 2.5
                and ((e.uptime - self.status.uptime) & 0xFFFFFFFF) <= 250) else None
            self._water = self.store.begin_watering(e, utc, self.segment, event_id, context,
                                                    self.received_utc if context else None)
            self._source = e.source
        elif e.is_stop:
            complete = self._water is not None and self._source == e.source and e.source in (1, 2)
            self.store.end_watering(self._water, e, utc=utc, event_id=event_id, complete=complete,
                                    reason=EVENT_NAMES.get(e.code, "停止原因未知") if complete else "启停证据缺失或来源不一致")
            self._water = self._source = None

    def poll(self, *, mono=None, utc=None):
        mono = time.monotonic() if mono is None else mono
        utc = time.time() if utc is None else utc
        reference = self.received_mono if self.received_mono is not None else self._mono
        if reference is not None and mono - reference > 3 and not self._expired_broken:
            self._break("超过3秒没有有效状态，记录不完整", utc)
            self.store.unknown_reminders(utc)
            self._expired_broken = True
        return self.view(mono)

    def view(self, mono=None):
        mono = time.monotonic() if mono is None else mono
        quality = self.continuity.quality
        if self.offline:
            quality = Quality("offline", "连接已断开，当前状态未知")
        elif self.received_mono is not None and mono - self.received_mono > 3:
            quality = Quality("expired", "超过3秒未收到当前有效状态，数据已过期")
        parameters = self.parameters
        if not self.status or not parameters or parameters.param_revision != self.status.param_revision or ((self.status.uptime - parameters.uptime) & 0xFFFFFFFF) > 1200:
            parameters = None
        progress = self.progress
        if progress and self.status:
            distance = (progress.uptime - self.status.uptime) & 0xFFFFFFFF
            near = min(distance, (-distance) & 0xFFFFFFFF) <= 200
            bits = int(self.status.temp_pending) | (int(self.status.dry_pending) << 1) | (int(self.status.demand) << 2)
            if not near or progress.param_revision != self.status.param_revision or progress.flags & 7 != bits:
                progress = None
        return View(self.status, parameters, progress, quality, self.received_mono, self.received_utc, self.segment)
