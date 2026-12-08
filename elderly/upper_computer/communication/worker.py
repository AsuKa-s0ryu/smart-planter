"""Background serial/demo receiver for CareBloom with clean session lifecycle & instant scenario switching (E-01, E-09, E-11, E-12, E-NEW-06, C-05)."""
from dataclasses import asdict
import logging
import threading
import time

from PySide6.QtCore import QLockFile, QThread, Signal
import serial
from serial.tools import list_ports

from database.store import Store
from protocol.frame import Status, StreamParser
from services.monitor import Monitor
from services.remote import RemoteSession

LOGGER = logging.getLogger("smart_planter.elderly.worker")


def scan_ports():
    return [{"port": p.device, "description": p.description, "identity": p.hwid} for p in list_ports.comports()]


class Receiver(QThread):
    snapshot = Signal(object)
    connection = Signal(str, str)
    statistics = Signal(object)
    failure = Signal(str)
    saved = Signal()

    def __init__(
        self,
        path,
        profile_id,
        *,
        port="",
        baud=2400,
        demo=False,
        scenario="normal",
        scenario_gen=0,
        serial_factory=None,
        remote=None,
    ):
        super().__init__()
        self.path, self.profile_id = path, profile_id
        self.port, self.baud, self.demo = port, baud, demo
        self.serial_factory = serial_factory or serial.Serial
        self.stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._scenario_lock = threading.Lock()
        self._scenario = scenario
        self._scenario_gen = int(scenario_gen)
        self.valid_frames = 0
        self._batch_number = 0
        self.remote = remote if remote is not None else RemoteSession()
        self._remote_segment = None

    def request_stop(self):
        self.remote.transport_reset('监测已停止，蓝牙按键已关闭')
        self.stop_event.set()
        self._wake_event.set()

    def set_scenario(self, name, gen=None):
        with self._scenario_lock:
            self._scenario = name
            self._scenario_gen = (self._scenario_gen + 1) if gen is None else int(gen)
        self._wake_event.set()

    def _selected_scenario(self):
        with self._scenario_lock:
            return self._scenario, self._scenario_gen

    def run(self):
        lock = None
        locked = False
        store = None
        monitor = None
        had_failure = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lock = QLockFile(str(self.path) + ".writer.lock")
            # E-11 / C-05: Use OS PID stale detection (0) rather than arbitrary 30s timeout during long runs.
            lock.setStaleLockTime(0)
            if not lock.tryLock(0):
                self.failure.emit("此设备历史正在由另一个CareBloom窗口写入，请先关闭那个窗口。")
                return
            locked = True
            store = Store(self.path, self.profile_id, demo=self.demo)
            monitor = Monitor(store)
            if monitor.recovery_summary.get("recovered_sessions"):
                LOGGER.warning("Recovered prior abrupt CareBloom session: %s", monitor.recovery_summary)
            parser = StreamParser(demo=self.demo, control=True)
            if self.demo and not self.port:
                self._demo_loop(monitor, parser)
            else:
                self._serial_loop(monitor, parser)
        except Exception as error:
            had_failure = True
            LOGGER.exception("Receiver run failed")
            self.failure.emit(f"接收或本地保存失败：{error}")
        finally:
            self.remote.transport_reset()
            if monitor is not None:
                try:
                    monitor.close_session("监测已停止", clean=not had_failure)
                except Exception as error:
                    LOGGER.exception("Closing monitor session failed")
                    self.failure.emit(f"关闭历史文件失败：{error}")
            elif store is not None:
                try:
                    store.end_session(clean=False)
                except Exception:
                    pass
            if store is not None:
                try:
                    store.close()
                except Exception as error:
                    LOGGER.exception("Closing SQLite store failed")
                    self.failure.emit(f"关闭历史文件失败：{error}")
            if locked and lock is not None:
                try:
                    lock.unlock()
                except Exception:
                    pass

    def _process(self, data, monitor, parser, *, scenario_gen=0):
        mono, utc = time.monotonic(), time.time()
        self._batch_number += 1
        monitor.poll(mono=mono, utc=utc)
        old_office = parser.stats.office_frames
        old_source = parser.stats.source_errors
        packets = parser.feed(data)
        statuses = [p.record for p in packets if isinstance(p.record, Status) and not p.duplicate]
        backlog = len(statuses) > 1 and ((statuses[-1].uptime - statuses[0].uptime) & 0xFFFFFFFF) >= 50
        for packet in packets:
            monitor.ingest(packet, utc=utc, mono=mono, backlog=backlog, batch_id=str(self._batch_number))
        self.valid_frames = parser.stats.received
        if parser.stats.office_frames != old_office:
            monitor.disconnect(
                "检测到办公版设备，请使用Office上位机。",
                utc=utc, mono=mono, fault_key="wrong_product",
            )
            self.connection.emit("wrong_product", "检测到办公版设备，请使用Office上位机。")
        elif parser.stats.source_errors != old_source:
            monitor.disconnect(
                "接收到与当前真实／演示来源不符的数据，已拒收。",
                utc=utc, mono=mono, fault_key="source_error",
            )
            self.connection.emit("source_error", "数据来源不符，已拒收")
        if self._remote_segment is not None and self._remote_segment != monitor.segment:
            self.remote.transport_reset('设备数据连续性已改变，请重新启用蓝牙按键')
        self._remote_segment = monitor.segment
        self._update_remote_gate(monitor, mono)
        for ack in parser.control_acks:
            self.remote.receive_ack(ack, mono)
        parser.control_acks.clear()
        monitor.store.flush()
        self.statistics.emit(asdict(parser.stats))
        self.snapshot.emit(monitor.view(mono, scenario_gen=scenario_gen))
        if packets:
            self.saved.emit()

    def _update_remote_gate(self, monitor, mono=None):
        view = monitor.view(mono)
        self.remote.update_gate(connected=not self.stop_event.is_set() and not monitor.offline,
                                demo=self.demo, live=view.quality.live,
                                received_mono=view.received_mono, now=mono)

    def _serial_loop(self, monitor, parser):
        while not self.stop_event.is_set():
            connection = None
            try:
                self.connection.emit("opening", "正在打开串口")
                connection = self.serial_factory(
                    port=self.port, baudrate=self.baud, bytesize=8,
                    parity="N", stopbits=1, timeout=.1, write_timeout=.1,
                )
                connection.reset_input_buffer()
                self.remote.transport_reset()
                parser.reset()
                monitor.continuity.reset()
                self.connection.emit("waiting", "端口已打开，等待有效Elderly数据")
                last_expired = False
                while not self.stop_event.is_set():
                    data = connection.read(min(max(connection.in_waiting, 1), 4096))
                    if data:
                        self._process(data, monitor, parser)
                        last_expired = False
                    elif (
                        monitor.received_mono is not None
                        and monitor.continuity.expired(time.monotonic())
                        and not last_expired
                    ):
                        # E-NEW-06: Only mark expired after we actually received at least one valid Status frame.
                        self.snapshot.emit(monitor.poll())
                        monitor.store.flush()
                        last_expired = True
                    self._update_remote_gate(monitor)
                    self.remote.write_next(lambda outgoing: connection.write(outgoing))
            except (serial.SerialException, OSError) as error:
                self.remote.transport_reset('蓝牙连接已中断，操作结果需重新确认')
                LOGGER.warning("Serial link interrupted (%s): %s", self.port, error)
                monitor.disconnect(f"串口已中断：{error}", fault_key="reconnecting")
                parser.reset()
                self.snapshot.emit(monitor.poll())
                self.connection.emit("reconnecting", "蓝牙连接中断，正在重试；当前状态未知")
            finally:
                self.remote.transport_reset()
                if connection is not None:
                    try:
                        connection.close()
                    except Exception:
                        LOGGER.warning("Closing serial handle raised error during recovery", exc_info=True)
            self.stop_event.wait(1)

    def _demo_loop(self, monitor, parser):
        from tools.simulator import Simulator
        selected, gen = self._selected_scenario()
        simulator = Simulator(selected)
        self.connection.emit("demo", "演示数据 · 非真实设备")
        while not self.stop_event.is_set():
            current, current_gen = self._selected_scenario()
            if current != selected or current_gen != gen:
                monitor.disconnect("演示场景已切换", fault_key=f"scene:{current}:{current_gen}")
                monitor.continuity.reset()
                monitor.status = monitor.parameters = monitor.progress = None
                monitor.received_mono = monitor.received_utc = None
                monitor.offline = False
                monitor._disconnect_key = None
                monitor._expired_broken = False
                parser.reset()
                selected, gen = current, current_gen
                simulator = Simulator(selected)
                self.connection.emit("demo", "演示数据 · 非真实设备")
            data = simulator.next_batch()
            if data:
                # Re-check generation right before emitting so switched-away scenarios never overwrite UI (E-12).
                _, latest_gen = self._selected_scenario()
                if latest_gen == gen:
                    self._process(data, monitor, parser, scenario_gen=gen)
            else:
                _, latest_gen = self._selected_scenario()
                if latest_gen == gen:
                    self.snapshot.emit(monitor.view(scenario_gen=gen))
            self._wake_event.clear()
            self._wake_event.wait(1.0)
