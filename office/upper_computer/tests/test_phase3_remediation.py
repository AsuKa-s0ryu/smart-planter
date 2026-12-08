"""Comprehensive Phase 3 remediation regression tests for Office (O-01..O-14, O-NEW-01..O-NEW-15, C-01..C-06)."""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path
import threading
import time
import zipfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
import pytest
import serial

from app.logging_setup import export_diagnostic_bundle, setup_logging
from app.paths import DeviceProfiles, resolve_data_dir
from charts.series import chart_series
from charts.widget import TrendCharts
from communication.worker import HistoryQuery, Receiver
from database.store import Store
from protocol.frame import (
    DEMO_FLAG, ELDERLY_VERSION, Packet, Sample, StreamParser, crc8, encode,
)
from services.diagnostics import alarm_detail, hardware_status, local_ui_detail
from services.monitor import Monitor
from ui.main_window import MainWindow


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def until(app, predicate, seconds=6):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    assert predicate(), 'Qt condition timed out'


def close_window(app, window):
    window.close()
    until(app, lambda: all(w is None or not w.isRunning() for w in (window.receiver, window.query, window.export_query)))
    window.close()
    app.processEvents()


def make_elderly_frame(kind: int = 1, length: int = 32, seq: int = 0, demo: bool = False) -> bytes:
    """Build an authentic Elderly 0x21 wire frame: [A5 5A 21 len seq kind|demo payload... crc8]."""
    payload_rest = bytes(length - 1)
    body = bytes([ELDERLY_VERSION, length, seq, kind | (0x80 if demo else 0)]) + payload_rest
    return b'\xa5\x5a' + body + bytes([crc8(body)])


# ---- O-01: Independent GUI monotonic expiry ----
def test_o01_gui_independent_watchdog_expires_when_worker_blocked(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    window = MainWindow(demo=False)
    until(app, lambda: window.query is None)
    now_mono = time.monotonic()
    window.on_snapshot({
        'sample': Sample(temp_raw=384, adc_raw=120, mode=1, flags=1, pump_left=150, ticks=500),
        'stale': False,
        'received_at': time.time(),
        'last_monotonic': now_mono - 3.5,  # Simulate worker completely blocked for 3.5s
        'quality_code': 'live',
        'quality_label': '实时',
        'quality_live': True,
        'statistics': {'frames': 5},
        'demo': False,
    })
    # Independent GUI watchdog / render must expire metrics even though payload said stale=False!
    window._gui_watchdog_tick()
    assert all(m.value.text() == '—' for m in window.metrics)
    assert '历史' in window.overview_chart_title.text()
    assert '过期' in window.banner.text()

    # Recovery with fresh monotonic timestamp restores live display.
    window.on_snapshot({
        'sample': Sample(temp_raw=400, adc_raw=110, mode=1, flags=0, pump_left=0, ticks=900),
        'stale': False,
        'received_at': time.time(),
        'last_monotonic': time.monotonic(),
        'quality_code': 'live',
        'quality_label': '有效数据实时接收中',
        'quality_live': True,
        'statistics': {'frames': 6},
        'demo': False,
    })
    assert window.metrics[0].value.text() == '25.0 °C'
    assert '实时监测中' in window.overview_chart_title.text()
    close_window(app, window)


# ---- O-02 & O-03: Backlog, tick wraparound, reboot aliasing, same-seq changed vs duplicate ----
def test_o02_o03_backlog_tick_wrap_reboot_and_duplicate_semantics(tmp_path):
    # 1. Parser: duplicate identical payload does NOT increment frames (O-NEW-03);
    # same seq with DIFFERENT payload triggers discontinuity (O-03).
    parser = StreamParser()
    f0 = encode(Sample(seq=10, ticks=100, temp_raw=400))
    f0_dup = encode(Sample(seq=10, ticks=100, temp_raw=400))
    f0_changed = encode(Sample(seq=10, ticks=100, temp_raw=416))
    pkts = parser.feed(f0 + f0_dup + f0_changed)
    assert len(pkts) == 2
    assert parser.stats.frames == 2
    assert parser.stats.duplicates == 1
    assert pkts[1].discontinuity and pkts[1].same_seq_changed

    # 2. Normal 16-bit tick wraparound (~655.36s) is NOT a false reboot.
    store = Store(tmp_path / 'cont.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample(seq=1, ticks=65500)), at=1000.0, monotonic=10.0)
    monitor.ingest(Packet(Sample(seq=2, ticks=64)), at=1001.0, monotonic=11.0)
    assert monitor.continuous and monitor.quality.code == 'live'

    # 3. Short MCU reboot aliasing seq+1 (255 -> 0) IS caught via impossible tick jump!
    monitor.ingest(Packet(Sample(seq=255, ticks=20100, flags=1, pump_left=200)), at=1002.0, monotonic=12.0)
    monitor.ingest(Packet(Sample(seq=0, ticks=100, flags=0, pump_left=0)), at=1003.0, monotonic=13.0)
    w = store.watering()[0]
    assert w['complete'] == 0 and w['status'] == 'incomplete'

    # 4. Backlog burst saved as historical with quality='backlog', does NOT refresh live freshness,
    #    and requires continuous real-time confirmation frames to return to live.
    prev_live_mono = monitor.last_monotonic
    monitor.ingest(Packet(Sample(seq=1, ticks=200)), at=1004.0, monotonic=14.0, backlog=True, batch_id='b1')
    monitor.ingest(Packet(Sample(seq=2, ticks=300)), at=1004.01, monotonic=14.01, backlog=True, batch_id='b1')
    assert monitor.quality.code == 'backlog' and not monitor.quality.live
    assert monitor.last_monotonic == prev_live_mono
    rows = store.history(0, 2000)
    assert rows[-1]['quality'] == 'backlog' and rows[-1]['batch_id'] == 'b1'
    # First non-backlog frame enters syncing; second confirms live!
    monitor.ingest(Packet(Sample(seq=3, ticks=400)), at=1005.0, monotonic=15.0, backlog=False)
    assert monitor.quality.code == 'syncing' and not monitor.quality.live
    monitor.ingest(Packet(Sample(seq=4, ticks=500)), at=1006.0, monotonic=16.0, backlog=False)
    assert monitor.quality.code == 'live' and monitor.quality.live
    store.close()


# ---- O-04: Wrong product (Elderly 0x21) identification & recovery ----
def test_o04_wrong_product_elderly_detection_and_recovery(app, tmp_path, monkeypatch):
    parser = StreamParser(demo=False)
    e1 = make_elderly_frame(1, 32, seq=0)
    e2 = make_elderly_frame(2, 27, seq=1)
    e3 = make_elderly_frame(3, 11, seq=2)
    e4 = make_elderly_frame(4, 19, seq=3)
    pkts = parser.feed(e1 + e2 + e3 + e4)
    assert pkts == []
    assert parser.stats.wrong_product == 4
    assert parser.stats.crc_errors == 0
    assert parser.stats.header_errors == 0

    # Also test against ACTUAL linked 8052 Elderly V1.0.4 machine-code UART capture bytes!
    repo_root = Path(__file__).resolve().parents[3]
    wire_fixture = repo_root / 'elderly' / 'upper_computer' / 'tests' / 'fixtures' / 'MCU_WIRE_V104.json'
    if wire_fixture.exists():
        wire_data = json.loads(wire_fixture.read_text(encoding='utf-8'))
        for tag in ('11M0592', '12MHz'):
            real_wire = bytes.fromhex(wire_data['builds'][tag]['wire_hex'])
            p_real = StreamParser(demo=False)
            out = p_real.feed(real_wire)
            assert out == []
            assert p_real.stats.wrong_product >= 8
            assert p_real.stats.crc_errors == 0
            assert p_real.stats.header_errors == 0

    # UI displays dedicated Chinese prompt and clears on valid Office recovery.
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    window = MainWindow(demo=False)
    until(app, lambda: window.query is None)
    window.on_snapshot({
        'sample': None, 'stale': True, 'received_at': None, 'last_monotonic': None,
        'quality_code': 'wrong_product', 'quality_label': '产品不匹配', 'quality_live': False,
        'wrong_product': True, 'statistics': {'wrong_product': 4}, 'demo': False,
    })
    assert '老年人版设备' in window.banner.text() and '安心养护' in window.banner.text()
    assert window.diagnostic_values['产品不匹配帧'].text() == '4'

    window.on_snapshot({
        'sample': Sample(temp_raw=400, ticks=100), 'stale': False,
        'received_at': time.time(), 'last_monotonic': time.monotonic(),
        'quality_code': 'live', 'quality_label': '有效数据实时接收中', 'quality_live': True,
        'wrong_product': False, 'statistics': {'frames': 1, 'wrong_product': 4}, 'demo': False,
    })
    assert '老年人版设备' not in window.banner.text()
    assert window.metrics[0].value.text() == '25.0 °C'
    close_window(app, window)


# ---- O-07 & O-NEW-08: Monotonic watering duration under Windows clock jump & cycle switch ----
def test_o07_wall_clock_backward_jump_and_cycle_switch(tmp_path):
    store = Store(tmp_path / 'clock.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample(seq=0, ticks=100)), at=1000.0, monotonic=10.0)
    monitor.ingest(Packet(Sample(seq=1, ticks=200, flags=3, pump_left=200)), at=1001.0, monotonic=11.0)
    # Windows NTP jumps wall clock BACKWARDS by 100s while monotonic advances +2s!
    monitor.ingest(Packet(Sample(seq=2, ticks=400, flags=0, pump_left=0)), at=903.0, monotonic=13.0)
    w = store.watering()[0]
    assert w['observed_seconds'] == pytest.approx(2.0)
    assert w['observed_seconds'] >= 0
    assert w['time_quality'] == 'wall_jump'

    # Back-to-back pump mode switch (manual -> auto while pump stays True) splits cycle (O-NEW-08).
    monitor.ingest(Packet(Sample(seq=3, ticks=500, flags=1, pump_left=100)), at=904.0, monotonic=14.0)
    monitor.ingest(Packet(Sample(seq=4, ticks=600, flags=3, pump_left=400)), at=905.0, monotonic=15.0)
    monitor.ingest(Packet(Sample(seq=5, ticks=700, flags=0, pump_left=0)), at=906.0, monotonic=16.0)
    records = store.watering()
    assert len(records) == 3
    assert records[1]['status'] == 'incomplete'  # First pulse closed incomplete at boundary
    store.close()


# ---- O-08 & O-11: Device profiles, JSON corruption recovery, legacy migration, unwritable dir ----
def test_o08_o11_profiles_legacy_migration_and_unwritable_guard(tmp_path, monkeypatch):
    profiles = DeviceProfiles(tmp_path)
    p2 = profiles.create('工位B虎皮兰', 'COM9', 9600, 'HC-05-B')
    profiles.rename(p2['id'], '窗台B虎皮兰')
    profiles.bind(p2['id'], 'COM10', 2400, 'HC-05-B2', confirmed=True)
    assert profiles.get(p2['id'])['name'] == '窗台B虎皮兰'
    assert profiles.get(p2['id'])['confirmed'] is True

    # Safe legacy migration keeps original untouched AND creates backup copy.
    legacy_path = tmp_path / 'office_device.sqlite3'
    s = Store(legacy_path, 'device')
    sess = s.start_session()
    s.append_sample(Sample(seq=1, ticks=100), sess, 500.0, 'continuous')
    s.close()
    assert profiles.has_legacy_unmigrated_db()
    dest, backup = profiles.migrate_legacy_db(p2['id'])
    assert legacy_path.exists() and dest.exists() and backup.exists()
    assert not profiles.has_legacy_unmigrated_db()

    # Corrupt JSON recovery backs up corrupt file without crashing.
    profiles.file.write_text('{bad json', encoding='utf-8')
    recovered = DeviceProfiles(tmp_path)
    assert recovered.recovery_notice and '损坏' in recovered.recovery_notice
    assert len(recovered.list_profiles()) >= 1

    # O-11: Unwritable explicit dir raises Chinese PermissionError.
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path / 'blocked'))
    monkeypatch.setattr('app.paths._is_dir_writable', lambda p: False)
    with pytest.raises(PermissionError, match='不可写'):
        resolve_data_dir()


# ---- O-09 & O-NEW-07 & O-10: Read-only Store, pagination, null-start visibility, atomic CSV ----
def test_o09_o10_readonly_pagination_and_atomic_csv(tmp_path):
    db_file = tmp_path / 'nonexistent.sqlite3'
    ro_empty = Store(db_file, 'device', read_only=True)
    assert not db_file.exists()  # Read-only NEVER creates empty DB file!
    assert ro_empty.history(0, 1000) == []
    ro_empty.close()

    real_db = tmp_path / 'paged.sqlite3'
    store = Store(real_db, 'device', auto_commit=False)
    sess = store.start_session()
    # Insert 250 watering rows + 1 open row with unknown start in an old session (O-NEW-07).
    for i in range(250):
        wid = store.watering_start(sess, 1000.0 + i * 10, Sample(flags=1, pump_left=100), known_start=True)
        store.watering_end(wid, 1002.0 + i * 10, True, observed_mono_seconds=2.0)
    # Connect mid-watering at t=5000 (start_observed_at IS NULL, first_seen_at=5000).
    open_id = store.watering_start(sess, 5000.0, Sample(flags=1, pump_left=100), known_start=False)
    store.append_sample(Sample(seq=1, ticks=100), sess, 5000.0, 'continuous')
    store.event(sess, 5000.0, 'communication', '测试通信事件')
    store.flush()
    store.close()

    ro = Store(real_db, 'device', read_only=True)
    # Active null-start watering must be visible in short recent query [4900, 5100] (O-NEW-07)!
    recent_w, _, _ = ro.watering_page(4900.0, 5100.0, limit=50)
    assert any(r['id'] == open_id for r in recent_w)

    # Stable keyset pagination across 251 records without silent truncation (O-09).
    p1, total, more1 = ro.watering_page(0, 10000, limit=100)
    assert total == 251 and len(p1) == 100 and more1 is True
    p2, _, more2 = ro.watering_page(0, 10000, limit=100, before_id=p1[-1]['id'])
    assert len(p2) == 100 and more2 is True
    assert not ({r['id'] for r in p1} & {r['id'] for r in p2})
    p3, _, more3 = ro.watering_page(0, 10000, limit=100, before_id=p2[-1]['id'])
    assert len(p3) == 51 and more3 is False

    # Atomic CSV export (O-10): failure/cancellation preserves previous target file!
    dest = tmp_path / 'existing.csv'
    dest.write_text('KEEP_ME', encoding='utf-8')
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(InterruptedError):
        ro.export_csv(dest, 0, 10000, kind='samples', cancel_event=cancel)
    assert dest.read_text(encoding='utf-8') == 'KEEP_ME'
    assert not list(tmp_path.glob('*.tmp'))

    # Export all 4 independent kinds cleanly with product/profile/UTC columns.
    for kind in ('samples', 'watering', 'events', 'comm_logs'):
        out = tmp_path / f'out_{kind}.csv'
        cnt = ro.export_csv(out, 0, 10000, kind=kind, profile_name='测试工位')
        assert cnt >= 1
        with out.open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        assert rows[0]['product'] == 'office' and rows[0]['profile'] == '测试工位'
    ro.close()


# ---- O-12 & O-NEW-01/05: Hard chart budget for 100k invalid rows, Y-unlock, gap hover ----
def test_o12_chart_budget_invalid_storm_y_unlock_and_gap_hover(app):
    # 100,000 all-invalid rows MUST stay strictly within budget (<= 3000) and run fast.
    payload_str = json.dumps({'dry_limit': 120, 'wet_limit': 80, 'high_dry': 1})
    bad_rows = [
        {'received_at': 1000.0 + i, 'temperature': None, 'adc_raw': None,
         'continuity': 'continuous', 'payload_json': payload_str, 'pump': 0}
        for i in range(100000)
    ]
    series = chart_series(bad_rows, maximum=3000)
    assert len(series['time']) <= 3000

    # TrendCharts unlocks Y-axis when valid data outside [15, 35] arrives (O-NEW-01).
    widget = TrendCharts()
    widget.update_data([], [], 1000.0, 2000.0, reset=True)
    cold_rows = [
        {'received_at': 1000.0, 'temperature': 5.0, 'adc_raw': 90, 'continuity': 'continuous', 'payload_json': payload_str, 'pump': 0},
        {'received_at': 1500.0, 'temperature': 42.0, 'adc_raw': 180, 'continuity': 'new_segment', 'payload_json': payload_str, 'pump': 0},
    ]
    widget.update_data(cold_rows, [], 1000.0, 1500.0, reset=True)
    assert bool(widget.temperature.getPlotItem().vb.autoRangeEnabled()[1]) is True

    # Hover inside 500s gap reports "无有效采样" instead of snapping across gap.
    widget.resize(800, 400)
    widget.show()
    app.processEvents()
    mid_scene = widget.temperature.getPlotItem().vb.mapViewToScene(QPointF(1250.0, 20.0))
    widget.hover_on(widget.temperature, (mid_scene,))
    assert '无有效采样' in widget.hint.text()
    widget.close()


# ---- O-14 & O-NEW-10: Complete telemetry fields & out-of-range temp label ----
def test_o14_and_temp_range_diagnostics():
    s = Sample(temp_status=1, temp_raw=3000, flags=0x0F, alarm_on=1, alarm_phase=1, alarm_round=2, phase_left=95)
    hw = dict((k, (v, sev)) for k, v, sev in hardware_status(s))
    assert hw['DS18B20'][1] == 'error' and '超出有效范围' in hw['DS18B20'][0]
    assert '01:35' in alarm_detail(s) and '已静音' in alarm_detail(s)
    assert '本地菜单' in local_ui_detail(s) and '蜂鸣器静音' in local_ui_detail(s)


# ---- C-01: Retention preview, backup, minute rollup, prune & failure safety ----
def test_c01_retention_backup_rollup_and_prune(tmp_path):
    db_file = tmp_path / 'ret.sqlite3'
    store = Store(db_file, 'device', auto_commit=False)
    sess = store.start_session()
    now = time.time()
    old_t = now - 40 * 86400
    for i in range(120):
        store.append_sample(Sample(seq=i % 256, ticks=i * 100, temp_raw=400 + (i % 10)), sess, old_t + i, 'continuous', raw_frame=b'\xaa' * 42)
    store.append_sample(Sample(seq=200, ticks=50000), sess, now - 10, 'continuous', raw_frame=b'\xbb' * 42)
    wid = store.watering_start(sess, old_t + 10, Sample(flags=1, pump_left=100), known_start=True)
    store.watering_end(wid, old_t + 15, True, observed_mono_seconds=5.0)
    store.event(sess, old_t + 10, 'watering', '旧浇水事件')
    store.flush()

    prev = store.preview_retention(sample_days=30, frame_days=7, now=now)
    assert prev['samples_to_prune'] == 120 and prev['raw_frames_to_prune'] == 120
    assert prev['watering_preserved'] == 1 and prev['events_preserved'] >= 1

    res = store.prune_with_backup(tmp_path / 'backups' / 'bak.sqlite3', sample_days=30, frame_days=7, now=now)
    assert res['integrity_ok'] is True
    assert res['deleted_samples'] == 120 and res['aggregated_minutes'] >= 2
    assert Path(res['backup']).exists()
    # Recent sample, watering, and events MUST remain intact!
    stats = store.storage_stats()
    assert stats['samples'] == 1 and stats['watering'] == 1 and stats['events'] >= 1
    assert stats['minute_aggregates'] >= 2
    store.close()


# ---- C-05 & O-NEW-02: Serial close error doesn't kill reconnect or leak lock ----
def test_c05_serial_close_exception_preserves_reconnect_and_unlock(app, tmp_path):
    attempts = []

    class FlakyCloseSerial:
        def __init__(self, **kwargs):
            attempts.append(kwargs)
            self.n = 0
            self.flushed = False
        def reset_input_buffer(self):
            self.flushed = True
        @property
        def in_waiting(self):
            return 42
        def read(self, size):
            self.n += 1
            if len(attempts) == 1 and self.n == 1:
                return encode(Sample(seq=1, ticks=100))
            if len(attempts) == 1:
                raise serial.SerialException('拔出模拟')
            if self.n == 1:
                return encode(Sample(seq=2, ticks=200))
            time.sleep(0.02)
            return b''
        def close(self):
            raise OSError('关闭句柄异常模拟')

    db_path = tmp_path / 'flaky.sqlite3'
    w = Receiver(db_path, False, 'COM-FLAKY', reconnect=True, serial_factory=FlakyCloseSerial)
    snaps = []
    w.snapshot.connect(snaps.append)
    w.start()
    until(app, lambda: len(attempts) >= 2 and any(s['statistics']['frames'] >= 2 for s in snaps))
    w.stop()
    until(app, lambda: not w.isRunning())
    # Verify lock was cleanly released so a second Receiver can acquire immediately!
    w2 = Receiver(db_path, False, 'COM-FLAKY', reconnect=False, serial_factory=FlakyCloseSerial)
    errs = []
    w2.failure.connect(errs.append)
    w2.start()
    time.sleep(0.15)
    w2.stop()
    until(app, lambda: not w2.isRunning())
    assert not any('另一个监测窗口' in e for e in errs)


# ---- C-06: Rotating logging & offline diagnostic bundle export ----
def test_c06_logging_and_diagnostic_bundle(tmp_path):
    ldir = tmp_path / 'logs'
    log = setup_logging(ldir)
    log.info('test diagnostic entry')
    dest = tmp_path / 'diag.zip'
    out = export_diagnostic_bundle(dest, ldir, {'frames': 42}, [{'id': 'p1', 'name': '测试'}])
    assert out.exists()
    with zipfile.ZipFile(out, 'r') as zf:
        names = zf.namelist()
        assert 'diagnostic_summary.json' in names
        summary = json.loads(zf.read('diagnostic_summary.json').decode('utf-8'))
        assert summary['product'] == 'office' and summary['diagnostics']['frames'] == 42


# ---- O-13 & O-NEW-06: Stale query rejection, overview table isolation, export error separation ----
def test_o13_generation_isolation_and_overview_table_protection(app, tmp_path, monkeypatch):
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path))
    window = MainWindow(demo=False)
    until(app, lambda: window.query is None)
    # Seed overview event table, then deliver a trend-kind result and confirm overview events stay intact!
    from ui.components import fill_table
    fill_table(window.events_table, [['12:00:00', '通信', '总览保留事件']])
    window._query_gen += 1
    gen = window._query_gen
    window.on_history({
        'demo': False, 'generation': gen, 'kind': 'trend', 'start': 0.0, 'end': 100.0,
        'rows': [], 'series': {'time': [], 'temperature': [], 'adc': [], 'dry': [], 'wet': [], 'aggregated': False},
        'sample_total': 0, 'events': [{'at': 50.0, 'kind': 'fault', 'message': '趋势页事件'}],
        'events_total': 1, 'events_has_more': False, 'watering': [], 'watering_total': 0, 'watering_has_more': False,
    })
    assert window.events_table.item(0, 2).text() == '总览保留事件'
    # Stale generation is ignored completely.
    window.on_history({
        'demo': False, 'generation': gen - 1, 'kind': 'overview', 'start': 0.0, 'end': 100.0,
        'rows': [], 'series': {'time': [], 'temperature': [], 'adc': [], 'dry': [], 'wet': [], 'aggregated': False},
        'sample_total': 0, 'events': [{'at': 60.0, 'kind': 'fault', 'message': '陈旧代次'}],
        'events_total': 1, 'events_has_more': False, 'watering': [], 'watering_total': 0, 'watering_has_more': False,
    })
    assert window.events_table.item(0, 2).text() == '总览保留事件'
    # Export error uses '导出失败', never '查询失败' (O-NEW-13).
    window._export_gen += 1
    window.export_failed('磁盘只读', window._export_gen)
    assert '导出失败' in window.query_note.text() and '查询失败' not in window.query_note.text()
    close_window(app, window)


# ---- O-12 (100k+ SQL aggregation) & C-05 (50x open/close lifecycle) ----
def test_o12_large_scale_sql_aggregation_and_c05_50x_open_close(app, tmp_path, monkeypatch):
    # 110,000 samples aggregated in SQLite via background bucketed aggregation (< 3000 plotted points, fast).
    db_file = tmp_path / 'big.sqlite3'
    store = Store(db_file, 'device', auto_commit=False)
    sess = store.start_session()
    pjson = json.dumps({'dry_limit': 120, 'wet_limit': 80, 'high_dry': 1}, separators=(',', ':'))
    rows_data = [
        ('device', sess, 1000000.0 + i, None, 22.0 + (i % 7) * 0.5, 1, 352, 1, 100 + (i % 50), 1,
         2, 1, 0, 0, 0, 0, 0, 0, 3, 0, i % 256, 1, 'continuous', pjson, 'live', '', float(i), i % 65536, 'normal')
        for i in range(110000)
    ]
    store.db.executemany(
        'INSERT INTO samples(source,session_id,received_at,device_time,temperature,temp_valid,'
        'temp_raw,temp_status,adc_raw,adc_valid,soil,mode,pump,automatic,auto_count,pump_left,'
        'cooldown,alarm_phase,rtc_status,nv_status,seq,valid,continuity,payload_json,'
        'quality,batch_id,mono,ticks,time_quality) VALUES(' + ','.join('?' for _ in range(29)) + ')',
        rows_data,
    )
    store.db.commit()
    store.close()

    ro = Store(db_file, 'device', read_only=True)
    agg = ro.history_series_aggregated(1000000.0, 1110000.0, target_buckets=1000)
    assert agg['aggregated'] is True and agg['row_count'] == 110000
    assert 500 <= len(agg['time']) <= 2500
    ro.close()

    # C-05: 50 consecutive MainWindow open/close cycles cleanly release timers & query threads.
    monkeypatch.setenv('OFFICE_DATA_DIR', str(tmp_path / 'cycles'))
    for _ in range(50):
        w = MainWindow(demo=False, auto_start_demo=False)
        app.processEvents()
        close_window(app, w)
        w.deleteLater()
    app.processEvents()


def test_phase4_audit_regressions_chart_truncation_legacy_ro_and_cross_product_db(tmp_path):
    """Verify Phase 4 independent audit fixes: O-12 right-edge, O-09 legacy v1 RO DB, C-04 product check."""
    import sqlite3 as _sq

    # 1. O-12: 50k noisy/gapped mixed rows must stay <= maximum AND keep rightmost (newest) timestamps!
    payload = json.dumps({'dry_limit': 120, 'wet_limit': 80, 'high_dry': 1})
    mixed_rows = [
        {
            'received_at': 10_000.0 + i,
            'temperature': None if (i % 7 == 0) else (20.0 + (i % 15)),
            'adc_raw': None if (i % 11 == 0) else (100 + (i % 80)),
            'continuity': 'new_segment' if (i % 50 == 0) else 'continuous',
            'payload_json': payload,
        }
        for i in range(50_000)
    ]
    s_mix = chart_series(mixed_rows, maximum=3000)
    assert len(s_mix['time']) <= 3000
    assert max(s_mix['time']) >= 59_000.0

    # 2. O-09: Unmigrated legacy v1 read-only DB without w.status works without OperationalError.
    legacy_path = tmp_path / 'legacy_v1.sqlite3'
    lc = _sq.connect(legacy_path)
    lc.executescript("""
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO meta VALUES('source', 'device');
        CREATE TABLE sessions(id TEXT PRIMARY KEY, source TEXT NOT NULL, started_at REAL NOT NULL);
        INSERT INTO sessions VALUES('s1', 'device', 1000.0);
        CREATE TABLE watering(id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, kind TEXT NOT NULL,
            start_observed_at REAL, end_observed_at REAL, observed_seconds REAL, temperature REAL,
            adc_raw INTEGER, complete INTEGER NOT NULL DEFAULT 0, end_reason TEXT, actual_seconds REAL, notes TEXT NOT NULL);
        INSERT INTO watering VALUES(1, 's1', '手动', 1010.0, NULL, NULL, 24.0, 140, 0, NULL, NULL, '未完');
    """)
    lc.commit()
    lc.close()
    ro_legacy = Store(legacy_path, 'device', read_only=True)
    w_rows, w_tot, _ = ro_legacy.watering_page(1000.0, 2000.0)
    assert w_tot == 1 and len(w_rows) == 1
    ro_legacy.close()

    # 3. C-04: Elderly product='2' DB is rejected on BOTH read-only and read-write open!
    elderly_db = tmp_path / 'elderly_product.sqlite3'
    ec = _sq.connect(elderly_db)
    ec.executescript(
        "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);"
        "INSERT INTO meta VALUES('product','2'),('source','device');"
    )
    ec.commit()
    ec.close()
    with pytest.raises(ValueError, match='非办公版'):
        Store(elderly_db, 'device', read_only=True)
    with pytest.raises(ValueError, match='非办公版'):
        Store(elderly_db, 'device', read_only=False)
