from dataclasses import replace
import csv
import math

import pytest

from database.store import Store
from protocol.frame import Sample, Packet, DEMO_FLAG
from services.monitor import Monitor
from services.diagnostics import hardware_status
from charts.series import chart_series


def test_sqlite_persistence_nulls_clock_and_csv(tmp_path):
    path = tmp_path / 'device.sqlite3'
    store = Store(path, 'device')
    monitor = Monitor(store)
    sample = Sample(temp_status=2, adc_valid=0, rtc_status=0)
    monitor.ingest(Packet(sample), 100, 10)
    row = store.history(0, 200)[0]
    assert row['temperature'] is None and row['adc_raw'] is None
    assert row['device_time'] is None and row['received_at'] == 100
    destination = tmp_path / 'export.csv'
    assert store.export_csv(destination, 0, 200) == 1
    with destination.open(encoding='utf-8-sig', newline='') as source:
        exported = list(csv.DictReader(source))
    assert exported[0]['temperature'] == '' and exported[0]['source'] == 'device'
    assert exported[0]['received_at_utc'].endswith('+00:00')
    store.close()
    reopened = Store(path, 'device')
    assert len(reopened.history(0, 200)) == 1
    reopened.close()


def test_demo_separate_database_and_frame_guard(tmp_path):
    store = Store(tmp_path / 'demo.sqlite3', 'demo')
    monitor = Monitor(store)
    with pytest.raises(ValueError):
        monitor.ingest(Packet(Sample()), 100, 1)
    monitor.ingest(Packet(Sample(flags=DEMO_FLAG)), 100, 1)
    assert store.history(0, 200)[0]['source'] == 'demo'
    store.close()
    with pytest.raises(ValueError):
        Store(tmp_path / 'demo.sqlite3', 'device')


def test_watering_observation_not_fabricated_duration_or_reason(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample()), 100, 0)
    monitor.ingest(Packet(Sample(seq=1, flags=3, pump_left=100)), 101, 1)
    monitor.ingest(Packet(Sample(seq=2, auto_count=1, cooldown=1800)), 102, 2)
    record = store.watering()[0]
    assert record['kind'] == '自动' and record['complete'] == 1
    assert record['observed_seconds'] == 1
    assert record['actual_seconds'] is None and record['end_reason'] is None
    assert record['start_observed_at'] == 101 and record['end_observed_at'] == 102
    store.close()


@pytest.mark.parametrize('gap_kind', ['disconnect', 'sequence', 'timeout'])
def test_gaps_create_incomplete_events(gap_kind, tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample()), 100, 0)
    monitor.ingest(Packet(Sample(seq=1, flags=1, pump_left=100)), 101, 1)
    if gap_kind == 'disconnect':
        monitor.gap('蓝牙断开', 102)
        monitor.ingest(Packet(Sample(seq=2)), 103, 3)
    elif gap_kind == 'sequence':
        monitor.ingest(Packet(Sample(seq=3), missing=1, discontinuity=True), 103, 3)
    else:
        monitor.ingest(Packet(Sample(seq=2)), 105, 5)
    record = store.watering()[0]
    assert record['complete'] == 0 and record['end_observed_at'] is None
    assert record['status'] == 'incomplete'
    assert record['observed_seconds'] is None
    store.close()


def test_application_restart_marks_open_watering_incomplete(tmp_path):
    path = tmp_path / 'live.sqlite3'
    store = Store(path, 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample()), 100, 0)
    monitor.ingest(Packet(Sample(seq=1, flags=1)), 101, 1)
    assert store.watering()[0]['status'] == 'open'
    store.close()
    reopened = Store(path, 'device')
    reopened.start_session()
    record = reopened.watering()[0]
    assert record['status'] == 'incomplete' and record['end_observed_at'] is None
    reopened.close()


def test_incomplete_unknown_end_is_not_an_infinite_event(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample()), 100, 0)
    monitor.ingest(Packet(Sample(seq=1, flags=1)), 101, 1)
    monitor.gap('断线', 103)
    assert len(store.watering(100, 110)) == 1
    assert store.watering(200, 300) == []
    store.close()


def test_connect_during_watering_does_not_invent_start(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample(flags=1)), 100, 0)
    monitor.ingest(Packet(Sample(seq=1)), 101, 1)
    record = store.watering()[0]
    assert record['start_observed_at'] is None and record['complete'] == 0
    assert record['observed_seconds'] is None and record['end_observed_at'] == 101
    store.close()


def test_monotonic_staleness_and_recovery(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    assert monitor.expired(0)
    monitor.ingest(Packet(Sample()), 100, 10)
    assert not monitor.expired(13)
    assert monitor.expired(13.001)
    monitor.gap('过期', 104)
    assert monitor.expired(11)
    monitor.ingest(Packet(Sample(seq=1)), 105, 15)
    assert not monitor.expired(15)
    assert any(e['message'] == '有效数据恢复' for e in store.events(0, 200))
    store.close()


def test_defaults_are_warning_not_eeprom_failure():
    nv = hardware_status(Sample(nv_status=1))[-1]
    assert nv[2] == 'warn' and '默认配置' in nv[1]
    assert hardware_status(Sample(nv_status=2))[-1][2] == 'error'


def test_plot_history_units_threshold_direction_and_gaps(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    monitor = Monitor(store)
    monitor.ingest(Packet(Sample()), 100, 0)
    monitor.ingest(Packet(Sample(seq=1, high_dry=0, temp_status=4)), 101, 1)
    monitor.ingest(Packet(Sample(seq=2)), 106, 6)
    series = chart_series(store.history(0, 200))
    assert series['temperature'][0] == 25
    assert math.isnan(series['temperature'][1])
    assert series['adc'][0] == 100 and series['dry'][1] == 135 and series['wet'][1] == 175
    assert any(math.isnan(v) for v in series['adc'])
    store.close()


def test_history_limit_fails_explicitly(tmp_path):
    store = Store(tmp_path / 'live.sqlite3', 'device')
    session = store.start_session()
    for i in range(3):
        store.append_sample(Sample(seq=i), session, 100 + i, 'continuous')
    with pytest.raises(ValueError, match='缩短'):
        store.history(0, 200, limit=2)
    store.close()
