import json
import os
from dataclasses import asdict
import threading
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
import pytest
import serial

from communication.worker import Receiver
from database.store import Store
from protocol.frame import Sample, DEMO_FLAG, encode
from ui.main_window import MainWindow
from ui.components import fill_table


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def until(app, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    assert predicate(), 'Qt operation timed out'


def close_window(app, window):
    window.close()
    until(app, lambda: all(w is None or not w.isRunning() for w in (window.receiver, window.query, window.export_query)))
    window.close()
    app.processEvents()


def test_real_transport_reconnect_and_background_thread(app, tmp_path):
    calls = []
    main_thread = threading.get_ident()

    class FakeSerial:
        def __init__(self, **kwargs):
            assert threading.get_ident() != main_thread
            calls.append(kwargs)
            self.iteration = 0
        @property
        def in_waiting(self):
            return 100
        def read(self, n):
            self.iteration += 1
            if len(calls) == 1 and self.iteration > 1:
                raise serial.SerialException('模拟断线')
            if self.iteration == 1:
                return encode(Sample(seq=99 if len(calls) == 1 else 0))
            time.sleep(0.02)
            return b''
        def close(self):
            pass
        def write(self, _):
            raise AssertionError('monitor must never write commands')

    states, snapshots = [], []
    worker = Receiver(tmp_path / 'device.sqlite3', False, 'COM-FAKE', serial_factory=FakeSerial)
    worker.state.connect(lambda code, text: states.append(code))
    worker.snapshot.connect(snapshots.append)
    worker.start()
    until(app, lambda: len(calls) >= 2 and any(s['statistics']['frames'] >= 2 for s in snapshots))
    worker.stop()
    until(app, lambda: not worker.isRunning())
    assert states.count('connected') == 2 and 'disconnected' in states
    store = Store(tmp_path / 'device.sqlite3', 'device')
    assert [r['seq'] for r in store.history(0, time.time() + 1)] == [99, 0]
    store.close()


def test_source_switch_clears_visible_history_both_directions(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    window = MainWindow()
    until(app, lambda: window.query is None)
    for page in (1, 2):
        window.navigate(page)
        until(app, lambda: window.query is None)
        for target in (1, 0):
            old = Sample(flags=DEMO_FLAG if target == 0 else 0)
            row = {'received_at': time.time(), 'temperature': 25, 'adc_raw': 88,
                   'continuity': 'continuous', 'payload_json': json.dumps(asdict(old)), 'pump': 0}
            window.history_chart.update_data([row], [], time.time() - 60, time.time(), True)
            window.history_chart.hint.setText('上一来源悬停数据')
            fill_table(window.water_table, [['旧来源'] * 8])
            window.source.setCurrentIndex(target)
            assert window.history_chart.rows == [] and window.water_table.rowCount() == 0
            assert '上一来源' not in window.history_chart.hint.text()
            until(app, lambda: window.query is None)
            assert window.history_chart.rows == [] and window.water_table.rowCount() == 0
    close_window(app, window)


def test_terminal_connection_failure_remains_visible(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    import ui.main_window as module

    def fail(**kwargs):
        raise serial.SerialException('测试端口不可用')
    def factory(path, demo, port, baud, reconnect, parent):
        return Receiver(path, demo, port, baud, reconnect, parent, serial_factory=fail)
    monkeypatch.setattr(module, 'Receiver', factory)
    window = MainWindow()
    window.reconnect.setChecked(False)
    window.port.setCurrentText('COM-FAKE')
    window.toggle_connection()
    until(app, lambda: window.receiver is None)
    assert '测试端口不可用' in window.banner.text()
    assert window.connection_label.text() == '故障停止'
    assert '测试端口不可用' in window.diagnostic_values['连接状态'].text()
    close_window(app, window)


def test_database_failure_is_not_reported_as_saved(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    import communication.worker as module
    window = MainWindow()
    until(app, lambda: window.query is None)
    class BrokenStore:
        def __init__(self, *args):
            raise OSError('测试磁盘不可写')
    monkeypatch.setattr(module, 'Store', BrokenStore)
    window.source.setCurrentIndex(1)
    window.toggle_connection()
    until(app, lambda: window.receiver is None)
    assert '测试磁盘不可写' in window.banner.text()
    assert '已保存' not in window.banner.text()
    close_window(app, window)


def test_stale_and_sensor_invalid_render_as_missing(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    window = MainWindow()
    payload = {'sample': Sample(temp_status=4, adc_valid=0), 'stale': False,
               'received_at': time.time(), 'statistics': {}, 'demo': False}
    window.on_snapshot(payload)
    assert window.metrics[0].value.text() == '—' and window.metrics[1].value.text() == '—'
    payload = dict(payload, stale=True)
    window.on_snapshot(payload)
    assert all(m.value.text() == '—' for m in window.metrics)
    assert '过期' in window.banner.text()
    close_window(app, window)


def test_second_monitor_cannot_mutate_active_source(app, tmp_path):
    path = tmp_path / 'demo.sqlite3'
    first = Receiver(path, True)
    snapshots = []
    first.snapshot.connect(snapshots.append)
    first.start()
    until(app, lambda: any(s['statistics']['frames'] for s in snapshots))
    second = Receiver(path, True)
    errors = []
    second.failure.connect(errors.append)
    second.start()
    until(app, lambda: not second.isRunning())
    first.stop()
    until(app, lambda: not first.isRunning())
    assert errors and '另一个监测窗口' in errors[0]
    store = Store(path, 'demo')
    assert store.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0] == 1
    store.close()


def test_background_csv_export(app, tmp_path):
    from communication.worker import HistoryQuery
    path = tmp_path / 'live.sqlite3'
    store = Store(path, 'device')
    session = store.start_session()
    for i in range(3):
        store.append_sample(Sample(seq=i), session, 100 + i, 'continuous')
    store.close()
    query = HistoryQuery(path, False, 0, 200, str(tmp_path / 'out.csv'))
    results = []
    query.result.connect(results.append)
    query.start()
    until(app, lambda: not query.isRunning())
    assert results and results[0]['count'] == 3
    assert (tmp_path / 'out.csv').read_text(encoding='utf-8-sig').count('\n') == 4
