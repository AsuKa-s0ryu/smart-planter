"""Office receiver, opt-in remote keys, read-only history queries and atomic CSV exporter."""
from __future__ import annotations

from dataclasses import asdict
import logging
from pathlib import Path
import threading
import time
import uuid

from PySide6.QtCore import QThread, Signal, QLockFile
import serial
from serial.tools import list_ports

from app.logging_setup import LOGGER_NAME
from charts.series import chart_series
from database.store import Store
from protocol.frame import StreamParser, encode
from services.monitor import Monitor
from services.remote import RemoteSession
from tools.simulator import demo_sample

logger = logging.getLogger(LOGGER_NAME)


def available_ports() -> list[tuple[str, str]]:
    return [(p.device, p.description) for p in list_ports.comports()]


def available_ports_detailed() -> list[dict]:
    return [
        {
            'device': p.device,
            'description': p.description or '',
            'hwid': p.hwid or '',
        }
        for p in list_ports.comports()
    ]


def _safe_close_serial(connection) -> None:
    if connection is None:
        return
    try:
        connection.close()
    except Exception as exc:
        logger.warning('Ignoring serial close error: %s', exc)


class Receiver(QThread):
    snapshot = Signal(object)
    state = Signal(str, str)
    failure = Signal(str)
    remote_update = Signal(object)

    def __init__(
        self,
        path: Path,
        demo: bool,
        port: str = '',
        baud: int = 2400,
        reconnect: bool = True,
        parent=None,
        serial_factory=None,
        worker_id: int = 0,
        profile_id: str = '',
        profile_name: str = '',
    ):
        super().__init__(parent)
        self.path, self.demo, self.port, self.baud = path, demo, port, baud
        self.simulated = demo and not port
        self.reconnect_enabled = reconnect
        self.serial_factory = serial_factory or serial.Serial
        self.worker_id = worker_id
        self.profile_id = profile_id
        self.profile_name = profile_name
        self.stop_event = threading.Event()
        self.remote = RemoteSession()

    def enqueue_remote_enabled(self, enabled: bool, binding_confirmed: bool = False) -> bool:
        """Thread-safe consent change; never writes to a transport on the caller thread."""
        return self.remote.set_enabled(enabled, binding_confirmed)

    def enqueue_key(self, key: int, expected_context: int) -> bool:
        return self.remote.enqueue_key(key, expected_context)

    def enqueue_clock_sync(self, hour: int, minute: int, target_epoch: float | None = None) -> bool:
        return self.remote.enqueue_clock_sync(hour, minute, target_epoch=target_epoch)

    def stop(self) -> None:
        self.remote.transport_reset('监测已停止；待发按键已清除')
        self.stop_event.set()
        self.requestInterruption()

    def run(self) -> None:
        store = None
        monitor = None
        connection = None
        lock = None
        parser = StreamParser(self.demo, control=True)
        index = 0
        last_emit = 0.0
        next_demo = 0.0
        transport_connected = False
        had_failure = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lock = QLockFile(str(self.path) + '.lock')
            # Zero stale timeout: rely on OS PID liveness so multi-hour monitoring never loses lock (C-05).
            lock.setStaleLockTime(0)
            if not lock.tryLock(0):
                raise RuntimeError('此数据源正由另一个监测窗口使用，请先停止该窗口的监测')
            store = Store(self.path, 'demo' if self.demo else 'device')
            if hasattr(store, 'auto_commit'):
                store.auto_commit = False
            if hasattr(store, 'profile_name') and self.profile_name:
                store.profile_name = self.profile_name
            monitor = Monitor(store, profile_id=self.profile_id)
            logger.info(
                'Receiver started (worker=%s demo=%s port=%s baud=%s db=%s)',
                self.worker_id, self.demo, self.port or 'builtin', self.baud, self.path,
            )
            while not self.stop_event.is_set():
                now = time.monotonic()
                raw = b''
                if self.simulated:
                    if now >= next_demo:
                        raw = encode(demo_sample(index))
                        index += 1
                        next_demo = now + 1
                    if not transport_connected:
                        transport_connected = True
                        self.state.emit('demo', '演示数据 · 与真实设备历史隔离')
                    self.stop_event.wait(0.03)
                else:
                    if connection is None:
                        self.state.emit('connecting', f'正在连接 {self.port} · {self.baud} bps')
                        try:
                            connection = self.serial_factory(
                                port=self.port, baudrate=self.baud,
                                timeout=0.1, write_timeout=0.1,
                                rtscts=False, dsrdtr=False,
                            )
                            # Flush stale OS/SPP driver buffers on fresh open/reconnect (O-03, O-NEW-04).
                            if hasattr(connection, 'reset_input_buffer'):
                                try:
                                    connection.reset_input_buffer()
                                except Exception:
                                    pass
                            # Existing monitoring remains zero-write unless explicitly enabled.
                            parser.reconnect()
                            transport_connected = True
                            self.state.emit('connected', f'{self.port} 已打开 · 等待有效数据')
                            logger.info('Serial port opened: %s @ %s', self.port, self.baud)
                        except (serial.SerialException, OSError, ValueError) as exc:
                            logger.warning('Serial open failed (%s): %s', self.port, exc)
                            self.state.emit('disconnected', f'{self.port} 连接失败：{exc}')
                            if not self.reconnect_enabled:
                                break
                            self.stop_event.wait(1)
                            continue
                    try:
                        waiting = getattr(connection, 'in_waiting', 0)
                        raw = connection.read(min(max(waiting, 1), 4096))
                    except (serial.SerialException, OSError) as exc:
                        logger.warning('Serial read failed (%s): %s', self.port, exc)
                        monitor.gap('串口已断开：' + str(exc))
                        store.flush()
                        _safe_close_serial(connection)
                        connection = None
                        transport_connected = False
                        parser.reconnect()
                        self.remote.transport_reset('串口断开；按键执行结果需确认，请重新启用远程按键')
                        self.remote_update.emit(self.remote.snapshot())
                        self.state.emit('disconnected', f'{self.port} 断开；等待重连')
                        if not self.reconnect_enabled:
                            break
                        self.stop_event.wait(1)
                        continue

                rejected_before = parser.stats.rejected_source
                packets = parser.feed(raw)
                if parser.stats.rejected_source != rejected_before:
                    self.remote.transport_reset('检测到演示/真实设备来源不符，已禁用远程按键')
                wrong_prod = parser.pop_wrong_product_count()
                if wrong_prod:
                    monitor.note_wrong_product()
                    self.remote.transport_reset('检测到非办公版设备，已禁用远程按键')
                if packets:
                    batch_id = uuid.uuid4().hex[:10] if len(packets) > 1 else ''
                    # Multiple frames arriving in a single read() burst indicate serial backlog (O-02).
                    is_burst_backlog = len(packets) > 1
                    for packet in packets:
                        if packet.discontinuity or packet.same_seq_changed:
                            self.remote.transport_reset('检测到设备重启或数据间断，请重新启用远程按键')
                        monitor.ingest(packet, backlog=is_burst_backlog, batch_id=batch_id)
                        if monitor.quality.live:
                            self.remote.observe_telemetry(packet.sample)
                    store.flush()

                stale = monitor.tick()
                store.flush()
                self.remote.update_gate(
                    connected=transport_connected, demo=self.demo, live=monitor.quality.live,
                    fresh=not stale, wrong_product=monitor.wrong_product_active, now=now,
                )
                for ack in parser.pop_control_acks():
                    self.remote.receive_ack(ack, now)
                if connection is not None and not self.demo and not self.stop_event.is_set():
                    # This is the sole serial write site; keys are never retried.
                    try:
                        self.remote.write_next(lambda data: connection.write(data), now)
                    except (serial.SerialException, OSError) as exc:
                        self.remote.transport_reset('串口写入失败，按键执行结果未知；不会重发')
                        monitor.gap('串口已断开：' + str(exc))
                        store.flush()
                        _safe_close_serial(connection)
                        connection = None
                        transport_connected = False
                        parser.reconnect()
                        self.state.emit('disconnected', f'{self.port} 写入失败；等待重连')
                        if not self.reconnect_enabled:
                            break
                remote_state = self.remote.snapshot(now)
                if now - last_emit >= 0.2 or wrong_prod or packets:
                    self.remote_update.emit(remote_state)
                    self.snapshot.emit({
                        'worker_id': self.worker_id,
                        'sample': monitor.last_live_sample if monitor.last_live_sample is not None else monitor.last,
                        'stale': stale,
                        'received_at': monitor.last_received,
                        'last_monotonic': monitor.last_monotonic,
                        'quality_code': monitor.quality.code,
                        'quality_label': monitor.quality.label,
                        'quality_live': monitor.quality.live,
                        'wrong_product': monitor.wrong_product_active,
                        'statistics': asdict(parser.stats),
                        'demo': self.demo,
                        'transport_connected': transport_connected,
                        'remote': remote_state,
                    })
                    last_emit = now
        except Exception as exc:
            had_failure = True
            logger.exception('Receiver fatal error: %s', exc)
            self.failure.emit(f'接收或本地保存失败：{exc}')
        finally:
            self.remote.transport_reset('监测已停止；远程按键已禁用')
            self.remote_update.emit(self.remote.snapshot())
            _safe_close_serial(connection)
            if monitor is not None:
                try:
                    monitor.finish_session(clean=not had_failure, reason='监测会话结束，跨断线的浇水记录不完整')
                except Exception as exc:
                    logger.warning('Session close error: %s', exc)
                    self.failure.emit('会话结束记录保存失败：' + str(exc))
            if store is not None:
                try:
                    store.close()
                except Exception as exc:
                    logger.warning('Store close error: %s', exc)
            if lock is not None and lock.isLocked():
                lock.unlock()
            logger.info('Receiver stopped (worker=%s)', self.worker_id)
            self.state.emit('stopped', '监测已停止')


class HistoryQuery(QThread):
    result = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        path: Path,
        demo: bool,
        start: float,
        end: float,
        export: str = '',
        parent=None,
        generation: int = 0,
        kind: str = 'trend',
        export_kind: str = 'samples',
        water_limit: int = 200,
        water_before_id: int | None = None,
        events_limit: int = 200,
        profile_name: str = '',
    ):
        super().__init__(parent)
        self.path, self.demo = path, demo
        self.start_at, self.end_at = start, end
        self.export = export
        self.generation = generation
        self.kind = kind
        self.export_kind = export_kind
        self.water_limit = water_limit
        self.water_before_id = water_before_id
        self.events_limit = events_limit
        self.profile_name = profile_name
        self.cancel_event = threading.Event()
        self._store_lock = threading.Lock()
        self._active_store: Store | None = None

    def cancel(self) -> None:
        self.cancel_event.set()
        self.requestInterruption()
        with self._store_lock:
            if self._active_store is not None:
                self._active_store.interrupt()

    def run(self) -> None:
        store = None
        try:
            # Independent read-only connection: zero schema writes, zero WAL contention (O-09).
            store = Store(
                self.path,
                'demo' if self.demo else 'device',
                read_only=True,
                profile_name=self.profile_name,
            )
            with self._store_lock:
                self._active_store = store
            if self.cancel_event.is_set():
                return
            if self.export:
                count = store.export_csv(
                    self.export,
                    self.start_at,
                    self.end_at,
                    kind=self.export_kind,
                    cancel_event=self.cancel_event,
                    profile_name=self.profile_name,
                )
                result = {
                    'export': self.export,
                    'export_kind': self.export_kind,
                    'count': count,
                    'generation': self.generation,
                }
            else:
                sample_total = store.sample_count(self.start_at, self.end_at)
                if sample_total > 100000:
                    # Long-range (>100k rows) background SQL aggregation so 1M+ intervals remain responsive (O-12).
                    rows = []
                    series = store.history_series_aggregated(self.start_at, self.end_at, target_buckets=1200)
                else:
                    rows = store.history(self.start_at, self.end_at)
                    # Compute bounded chart series OFF the GUI thread (O-12).
                    series = chart_series(rows, maximum=3000)
                    series['aggregated'] = False
                    series['row_count'] = len(rows)
                if self.cancel_event.is_set():
                    return
                events, events_total, events_has_more = store.events_page(
                    self.start_at, self.end_at, limit=self.events_limit
                )
                water, water_total, water_has_more = store.watering_page(
                    self.start_at, self.end_at, limit=self.water_limit, before_id=self.water_before_id
                )
                result = {
                    'rows': rows,
                    'series': series,
                    'sample_total': sample_total,
                    'events': events,
                    'events_total': events_total,
                    'events_has_more': events_has_more,
                    'watering': water,
                    'watering_total': water_total,
                    'watering_has_more': water_has_more,
                    'generation': self.generation,
                    'kind': self.kind,
                    'start': self.start_at,
                    'end': self.end_at,
                }
            if self.cancel_event.is_set():
                return
            result['path'] = str(self.path)
            result['demo'] = self.demo
            self.result.emit(result)
        except InterruptedError:
            # Explicit cancellation — silent clean exit.
            return
        except Exception as exc:
            if not self.cancel_event.is_set():
                self.failed.emit(str(exc))
        finally:
            with self._store_lock:
                self._active_store = None
            if store is not None:
                try:
                    store.close()
                except Exception:
                    pass
