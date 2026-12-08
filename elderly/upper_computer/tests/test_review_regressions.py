import pytest
from protocol.frame import DeviceEvent, Parameters, Progress, Status, StreamParser, decode, encode
from services.continuity import Continuity
from services.monitor import Monitor
from database.store import Store


def send(m, record, seq, mono):
    if not hasattr(m, "_test_parser"):
        m._test_parser = StreamParser()
    return m.ingest(m._test_parser.feed(encode(record, seq))[0], utc=1000 + mono, mono=mono)


def test_compressed_source_seconds_never_become_live():
    c = Continuity()
    for i in range(10):
        assert not c.observe(i * 100, i * .3).live


def test_explicit_boot_breaks_watering_even_while_initially_syncing(tmp_path):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    send(m, DeviceEvent(65, 5, 0, 10, 0), 0, 0)
    send(m, DeviceEvent(22, 3, 1, 0, 0), 1, .1)
    send(m, DeviceEvent(68, 0, 2, 30, 0), 2, .2)
    assert all(not r["complete"] for r in m.store.watering().rows)
    m.store.close()


def test_no_status_or_any_frame_for_5_seconds_breaks_event_pair(tmp_path):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    send(m, DeviceEvent(65, 5, 0, 10, 0), 0, 0)
    send(m, DeviceEvent(66, 0, 1, 510, 0), 1, 5)
    assert all(not r["complete"] for r in m.store.watering().rows)
    m.store.close()


def test_non_status_sequence_gap_revokes_live_quality(tmp_path):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    for i in range(3):
        send(m, Status(uptime=i * 100), i, i)
    assert m.view(2).quality.live
    send(m, DeviceEvent(16, 1, 0, 220, 0), 5, 2.2)
    assert not m.view(2.2).quality.live
    assert not send(m, Status(uptime=300), 6, 3).quality.live
    m.store.close()


def test_locking_pulse_duration_is_enforced(tmp_path):
    for seconds, duration in [(5, 5.5), (1, 5)]:
        m = Monitor(Store(tmp_path / f"db{seconds}.sqlite3", "a"))
        send(m, DeviceEvent(65, seconds, 0, 0, 0), 0, 0)
        # Keep source status/arrival continuous so duration alone is tested.
        for i in range(1, 6):
            send(m, Status(uptime=i * 100), i, i)
        send(m, DeviceEvent(66, 0, 1, int(duration * 100), 0), 6, 5.6)
        assert not m.store.watering().rows[0]["complete"]
        m.store.close()


def test_silence_marks_existing_reminders_unknown(tmp_path):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    for i in range(3):
        send(m, Status(uptime=i * 100, temp_mode=1), i, i)
    assert m.store.reminders().rows[0]["active"] == 1
    m.poll(mono=6, utc=1006)
    assert m.store.reminders().rows[0]["active"] == -1
    assert not m.view(6).quality.live
    m.store.close()


@pytest.mark.parametrize("record", [Status(meta=128), Parameters(capabilities=128), Progress(flags=128)])
def test_reserved_bits_are_rejected(record):
    with pytest.raises(ValueError, match="保留|能力"):
        decode(encode(record, 0))


def test_measurement_context_never_crosses_segment(tmp_path):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    send(m, Status(temp_raw=480, raw=230, uptime=300), 0, 0)
    m.disconnect("换连接", utc=1000.2, mono=.2)
    send(m, DeviceEvent(65, 5, 0, 350, 0), 1, .5)
    row = m.store.watering().rows[0]
    assert row["temperature"] is None and row["adc"] is None
    m.store.close()


def test_schema1_upgrade_preserves_samples_and_adds_pulse_column(tmp_path):
    path = tmp_path / "db.sqlite3"
    store = Store(path, "a")
    store.sample(Status(), seq=0, utc=1000, mono=0, segment="s", quality="live")
    store.db.execute("ALTER TABLE watering DROP COLUMN pulse_seconds")
    store.db.execute("UPDATE meta SET value='1' WHERE key='schema'")
    store.close()
    store = Store(path, "a")
    assert len(store.history().rows) == 1
    assert "pulse_seconds" in {r[1] for r in store.db.execute("PRAGMA table_info(watering)")}
    store.close()


@pytest.mark.parametrize("tick,backlog", [(100200, False), (300, True)])
def test_source_time_anomaly_clears_interval_and_parameter_evidence(tmp_path, tick, backlog):
    m = Monitor(Store(tmp_path / "db.sqlite3", "a"))
    for i in range(3):
        send(m, Status(uptime=i * 100), i, i)
    send(m, Parameters(uptime=200), 3, 2.1)
    send(m, DeviceEvent(65, 5, 0, 210, 0), 4, 2.2)
    old_segment = m.segment
    m.ingest(decode(encode(Status(uptime=tick), 5)), mono=3, utc=1003, backlog=backlog)
    assert m.segment != old_segment
    assert m.view(3).parameters is None
    assert m._water is None
    assert not m.store.watering().rows[0]["complete"]
    m.store.close()
