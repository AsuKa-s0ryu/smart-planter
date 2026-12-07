from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import threading
import time

from PySide6.QtCore import QThread, Signal, QLockFile
import serial
from serial.tools import list_ports

from database.store import Store
from protocol.frame import StreamParser, encode
from services.monitor import Monitor
from tools.simulator import demo_sample


def available_ports() -> list[tuple[str, str]]:
    return [(p.device, p.description) for p in list_ports.comports()]


class Receiver(QThread):
    snapshot = Signal(object)
    state = Signal(str, str)
    failure = Signal(str)

    def __init__(self, path: Path, demo: bool, port: str = '', baud: int = 2400,
                 reconnect: bool = True, parent=None, serial_factory=None):
        super().__init__(parent)
        self.path, self.demo, self.port, self.baud = path, demo, port, baud
        self.simulated = demo and not port
        self.reconnect_enabled = reconnect
        self.serial_factory = serial_factory or serial.Serial
        self.stop_event = threading.Event()

    def stop(self) -> None:
        self.stop_event.set()
        self.requestInterruption()

    def run(self) -> None:
        store = None
        monitor = None
        connection = None
        lock = None
        parser = StreamParser(self.demo)
        index = 0
        last_emit = 0.0
        next_demo = 0.0
        transport_connected = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            lock = QLockFile(str(self.path) + '.lock')
            lock.setStaleLockTime(30000)
            if not lock.tryLock(0):
                raise RuntimeError('此数据源正由另一个监测窗口使用，请先停止该窗口的监测')
            store = Store(self.path, 'demo' if self.demo else 'device')
            monitor = Monitor(store)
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
                            connection = self.serial_factory(port=self.port, baudrate=self.baud,
                                                             timeout=0.1, write_timeout=0.1,
                                                             rtscts=False, dsrdtr=False)
                            # No writes, including no remote configuration or pump commands.
                            parser.reconnect()
                            transport_connected = True
                            self.state.emit('connected', f'{self.port} 已打开 · 等待有效数据')
                        except (serial.SerialException, OSError, ValueError) as exc:
                            self.state.emit('disconnected', f'{self.port} 连接失败：{exc}')
                            if not self.reconnect_enabled:
                                break
                            self.stop_event.wait(1)
                            continue
                    try:
                        raw = connection.read(min(max(connection.in_waiting, 1), 4096))
                    except (serial.SerialException, OSError) as exc:
                        monitor.gap('串口已断开：' + str(exc))
                        connection.close()
                        connection = None
                        transport_connected = False
                        parser.reconnect()
                        self.state.emit('disconnected', f'{self.port} 断开；等待重连')
                        if not self.reconnect_enabled:
                            break
                        self.stop_event.wait(1)
                for packet in parser.feed(raw):
                    monitor.ingest(packet)
                stale = monitor.tick()
                if now - last_emit >= 0.2:
                    self.snapshot.emit({'sample': monitor.last, 'stale': stale,
                                        'received_at': monitor.last_received,
                                        'statistics': asdict(parser.stats), 'demo': self.demo,
                                        'transport_connected': transport_connected})
                    last_emit = now
        except Exception as exc:
            self.failure.emit(f'接收或本地保存失败：{exc}')
        finally:
            if connection is not None:
                connection.close()
            if monitor is not None:
                try:
                    monitor.gap('监测会话结束，跨断线的浇水记录不完整')
                except Exception as exc:
                    self.failure.emit('会话结束记录保存失败：' + str(exc))
            if store is not None:
                store.close()
            if lock is not None and lock.isLocked():
                lock.unlock()
            self.state.emit('stopped', '监测已停止')


class HistoryQuery(QThread):
    result = Signal(object)
    failed = Signal(str)

    def __init__(self, path: Path, demo: bool, start: float, end: float, export: str = '', parent=None):
        super().__init__(parent)
        self.path, self.demo, self.start_at, self.end_at, self.export = path, demo, start, end, export

    def run(self) -> None:
        store = None
        try:
            store = Store(self.path, 'demo' if self.demo else 'device')
            if self.export:
                result = {'export': self.export, 'count': store.export_csv(self.export, self.start_at, self.end_at)}
            else:
                result = {'rows': store.history(self.start_at, self.end_at),
                          'events': store.events(self.start_at, self.end_at),
                          'watering': store.watering(self.start_at, self.end_at)}
            result['path'] = str(self.path)
            result['demo'] = self.demo
            self.result.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if store:
                store.close()
