from dataclasses import replace

from protocol.frame import DeviceEvent, Parameters, Status, decode, encode
from services.care_state import interpret
from services.continuity import Continuity
from services.monitor import Monitor
from database.store import Store


def test_care_state_uses_controller_and_preserves_simultaneous_alerts():
    base = Status()
    assert interpret(replace(base, health=base.health | 8, temp_target=1, temp_raw=172)).key == "confirm"
    assert interpret(replace(base, temp_mode=1, temp_raw=13 * 16)).key == "low"
    hot_pump = replace(base, temp_mode=2, outputs=3, source=2, pump_left=200)
    state = interpret(hot_pump)
    assert state.key == "watering"
    assert any("温度偏高" in text for text in state.details)
    assert interpret(replace(base, attempts=3, cooldown=500)).key == "cooldown"
    faults = interpret(replace(base, health=64, temp_mode=1))
    assert len(faults.details) >= 4
    assert interpret(base, online=False).key == "offline"
    assert "未知" in interpret(base, online=False).title


def test_continuity_requires_real_arrival_progress_and_timeout():
    c = Continuity()
    for tick, mono in [(100, 0), (200, 1), (300, 2)]:
        quality = c.observe(tick, mono)
    assert quality.live
    assert c.expired(5.01)
    assert c.observe(400, 5.1).key != "live"
    assert c.observe(500, 5.11, backlog=True).key == "backlog"
    assert not c.observe(600, 5.12, backlog=True).live


def test_uptime_wrap_is_not_restart_but_reset_is():
    c = Continuity()
    c.observe(0xFFFFFF38, 0)
    c.observe(0xFFFFFF9C, 1)
    assert c.observe(0, 2).live
    assert c.observe(100, 3).live
    quality = c.observe(1, 4)
    assert quality.restarted
    assert not quality.live


def make_monitor(tmp_path):
    return Monitor(Store(tmp_path / "test.sqlite3", "device-a", demo=False))


def feed(monitor, record, seq, wall, mono):
    return monitor.ingest(decode(encode(record, seq)), utc=wall, mono=mono)


def test_wall_clock_reversal_does_not_create_negative_duration(tmp_path):
    m = make_monitor(tmp_path)
    feed(m, Status(uptime=100), 0, 1000, 0)
    feed(m, DeviceEvent(1 | 64, 5, 0, 150, 0), 1, 1001, 0.5)
    feed(m, DeviceEvent(4 | 64, 0, 1, 250, 0), 2, 902, 1.5)
    row = m.store.watering().rows[0]
    assert row["duration"] is None or row["duration"] >= 0
    assert not row["complete"]
    assert m.store.reminders().rows
    m.store.close()


def test_device_event_pair_exact_duration_and_disconnect_not_fabricated(tmp_path):
    m = make_monitor(tmp_path)
    feed(m, Status(uptime=100), 0, 1000, 0)
    feed(m, DeviceEvent(1 | 128, 5, 0, 150, 0), 1, 1000.5, 0.5)
    feed(m, DeviceEvent(5 | 128, 120, 1, 275, 0), 2, 1001.8, 1.8)
    row = m.store.watering().rows[0]
    assert row["duration"] == 1.25
    assert row["complete"]
    assert row["source"] == 2
    feed(m, DeviceEvent(1 | 64, 5, 2, 300, 0), 3, 1002, 2)
    m.disconnect("蓝牙中断", utc=1003, mono=3)
    row = m.store.watering().rows[0]
    assert row["end_tick"] is None
    assert row["duration"] is None
    assert not row["complete"]
    assert m.view(3).quality.key == "offline"
    m.store.close()


def test_event_loss_and_reboot_do_not_pair_across_unknown_intervals(tmp_path):
    m = make_monitor(tmp_path)
    feed(m, Status(uptime=1000), 254, 1000, 0)
    feed(m, DeviceEvent(1 | 128, 5, 10, 1010, 0), 255, 1000.1, 0.1)
    feed(m, Status(uptime=100), 0, 1001, 1)
    feed(m, DeviceEvent(3 | 128, 1, 11, 110, 0), 1, 1001.1, 1.1)
    assert all(not row["complete"] for row in m.store.watering().rows)
    assert all(row["duration"] is None for row in m.store.watering().rows)
    m.store.close()


def test_parameters_are_scoped_to_segment_revision_and_not_old_cache(tmp_path):
    m = make_monitor(tmp_path)
    feed(m, Parameters(uptime=20), 0, 1000, 0)
    feed(m, Status(uptime=100), 1, 1001, 1)
    assert m.view(1).parameters is not None
    feed(m, Status(uptime=200, param_revision=1), 2, 1002, 2)
    assert m.view(2).parameters is None
    feed(m, Status(uptime=0), 3, 1003, 3)
    assert m.view(3).parameters is None
    m.store.close()
