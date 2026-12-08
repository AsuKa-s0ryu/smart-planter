from dataclasses import asdict
import threading
import time

from PySide6.QtCore import QLockFile, QThread, Signal
import serial
from serial.tools import list_ports

from database.store import Store
from protocol.frame import Status, StreamParser
from services.monitor import Monitor


def scan_ports():
    return [{"port": p.device, "description": p.description, "identity": p.hwid} for p in list_ports.comports()]


class Receiver(QThread):
    snapshot = Signal(object)
    connection = Signal(str, str)
    statistics = Signal(object)
    failure = Signal(str)
    saved = Signal()

    def __init__(self, path, profile_id, *, port="", baud=2400, demo=False, scenario="normal", serial_factory=None):
        super().__init__()
        self.path, self.profile_id = path, profile_id
        self.port, self.baud, self.demo = port, baud, demo
        self.serial_factory = serial_factory or serial.Serial
        self.stop_event = threading.Event()
        self._scenario_lock = threading.Lock()
        self._scenario = scenario
        self.valid_frames = 0
        self._batch_number = 0

    def request_stop(self):
        self.stop_event.set()

    def set_scenario(self, name):
        with self._scenario_lock:
            self._scenario = name

    def _selected_scenario(self):
        with self._scenario_lock:
            return self._scenario

    def run(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self.path) + ".writer.lock")
        lock.setStaleLockTime(30000)
        if not lock.tryLock(0):
            self.failure.emit("此设备历史正在由另一个CareBloom窗口写入，请先关闭那个窗口。")
            return
        store = None
        try:
            store = Store(self.path, self.profile_id, demo=self.demo)
            monitor = Monitor(store)
            parser = StreamParser(demo=self.demo)
            if self.demo and not self.port:
                self._demo_loop(monitor, parser)
            else:
                self._serial_loop(monitor, parser)
        except Exception as error:
            self.failure.emit(f"接收或本地保存失败：{error}")
        finally:
            if store:
                try:
                    monitor.disconnect("监测已停止")
                    store.close()
                except Exception as error:
                    self.failure.emit(f"关闭历史文件失败：{error}")
            lock.unlock()

    def _process(self, data, monitor, parser):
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
            monitor.disconnect("检测到办公版设备，请使用Office上位机。", utc=utc, mono=mono)
            self.connection.emit("wrong_product", "检测到办公版设备，请使用Office上位机。")
        elif parser.stats.source_errors != old_source:
            monitor.disconnect("接收到与当前真实／演示来源不符的数据，已拒收。", utc=utc, mono=mono)
            self.connection.emit("source_error", "数据来源不符，已拒收")
        monitor.store.flush()
        self.statistics.emit(asdict(parser.stats))
        self.snapshot.emit(monitor.view(mono))
        if packets:
            self.saved.emit()

    def _serial_loop(self, monitor, parser):
        while not self.stop_event.is_set():
            connection = None
            try:
                self.connection.emit("opening", "正在打开串口")
                connection = self.serial_factory(port=self.port, baudrate=self.baud, bytesize=8,
                                                  parity="N", stopbits=1, timeout=.1, write_timeout=.1)
                connection.reset_input_buffer()
                parser.reset()
                monitor.continuity.reset()
                self.connection.emit("waiting", "端口已打开，等待有效Elderly数据")
                last_expired = False
                while not self.stop_event.is_set():
                    data = connection.read(min(max(connection.in_waiting, 1), 4096))
                    if data:
                        self._process(data, monitor, parser)
                        last_expired = False
                    elif monitor.continuity.expired(time.monotonic()) and not last_expired:
                        self.snapshot.emit(monitor.poll())
                        monitor.store.flush()
                        last_expired = True
            except (serial.SerialException, OSError) as error:
                monitor.disconnect(f"串口已中断：{error}")
                parser.reset()
                self.snapshot.emit(monitor.poll())
                self.connection.emit("reconnecting", "蓝牙连接中断，正在重试；当前状态未知")
            finally:
                if connection:
                    connection.close()
            self.stop_event.wait(1)

    def _demo_loop(self, monitor, parser):
        from tools.simulator import Simulator
        selected = self._selected_scenario()
        simulator = Simulator(selected)
        self.connection.emit("demo", "演示数据 · 非真实设备")
        while not self.stop_event.is_set():
            current = self._selected_scenario()
            if current != selected:
                monitor.disconnect("演示场景已切换")
                monitor = Monitor(monitor.store)
                parser.reset()
                selected, simulator = current, Simulator(current)
                self.connection.emit("demo", "演示数据 · 非真实设备")
            data = simulator.next_batch()
            if data:
                self._process(data, monitor, parser)
            else:
                self.snapshot.emit(monitor.view())
            self.stop_event.wait(1)
