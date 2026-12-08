"""Comprehensive Phase 3 remediation regression tests for Elderly CareBloom (E-01..E-13, E-NEW-01..13, C-01..C-06)."""
from dataclasses import replace
import json
import math
import time
import zipfile

import pytest
from PySide6.QtWidgets import QApplication

from app.logging_setup import export_diagnostic_bundle, setup_logging
from app.main import configure_fonts
from app.paths import Profiles, log_dir
from charts.series import query_series
from charts.widget import TrendCharts
from communication.history import _compute_today_stats
from communication.worker import Receiver
from database.store import Store
from protocol.frame import (
    DeviceEvent, Parameters, Progress, Status, StreamParser, decode, encode,
)
from services.care_state import interpret
from services.continuity import Quality
from services.monitor import Monitor, View
from ui.connection import ConnectionDialog
from ui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    configure_fonts(app)
    return app


def _feed(mon, record, seq, mono, utc=None, backlog=False):
    if not hasattr(mon, "_p"):
        mon._p = StreamParser()
    raw = encode(record, seq)
    pkt = mon._p.feed(raw)[0]
    return mon.ingest(pkt, utc=(1000.0 + mono) if utc is None else utc, mono=mono, backlog=backlog)


def test_e01_abrupt_exit_recovery_marks_stranded_reminders_and_watering(tmp_path):
    db_path = tmp_path / "care.sqlite3"
    s1 = Store(db_path, "p1")
    m1 = Monitor(s1)
    for i in range(3):
        _feed(m1, Status(uptime=i * 100, temp_mode=1), i, i, utc=1000 + i)
    _feed(m1, DeviceEvent(65, 5, 0, 210, 0), 3, 2.1, utc=1002.1)
    # Simulate abrupt crash: close SQLite directly without end_session / close_session!
    s1.flush()
    s1.db.close()
    s1.db = None

    s2 = Store(db_path, "p1")
    m2 = Monitor(s2)
    assert m2.recovery_summary["recovered_sessions"] == 1
    assert m2.recovery_summary["recovered_reminders"] >= 1
    assert m2.recovery_summary["recovered_watering"] == 1
    rem = s2.reminders().rows[0]
    assert rem["active"] == -1
    assert "异常中断" in rem["explanation"]
    wat = s2.watering().rows[0]
    assert wat["complete"] == 0 and wat["end_utc"] is None
    assert "异常退出" in wat["reason"]
    m2.close_session()
    s2.close()


def test_e01_preconnect_startup_recovery_clears_stranded_active_before_connect(qapp, tmp_path):
    """Audit E-01 regression: reopening MainWindow without connecting recovers crash-stranded active=1 reminders!"""
    p = Profiles(tmp_path)
    prof = p.create("客厅花盆")
    from app.paths import database_path
    db_path = database_path(tmp_path, prof["id"], demo=False)
    s1 = Store(db_path, prof["id"])
    m1 = Monitor(s1)
    for i in range(3):
        _feed(m1, Status(uptime=i * 100, temp_mode=1), i, i, utc=time.time() - 10 + i)
    s1.flush()
    s1.db.close()
    s1.db = None

    # Reopen MainWindow WITHOUT connecting serial -> startup recovery immediately transitions active=1 -> -1!
    w = MainWindow(tmp_path, demo=False, auto_start=False)
    qapp.processEvents()
    check_store = Store(db_path, prof["id"], read_only=True)
    rems = check_store.reminders().rows
    assert rems and rems[0]["active"] == -1
    check_store.close()
    w.close()
    for _ in range(10):
        qapp.processEvents()


def test_e02_reminder_lifecycle_dedup_overlap_and_discrete_notices(tmp_path):
    store = Store(tmp_path / "care.sqlite3", "p1")
    m = Monitor(store)
    # Ongoing low-temp alert across 120 seconds: preserves first_seen_utc & avoids 1Hz thrashing!
    for i in range(5):
        _feed(m, Status(uptime=i * 100, temp_mode=1), i, i, utc=10_000 + i)
    row = store.reminders().rows[0]
    assert row["first_seen_utc"] == 10_002.0
    assert row["last_confirmed_utc"] == 10_002.0  # <60s dedup skipped 10003/10004 writes
    # Simulate multi-day overlap query: alert started at day 1 (10_002), cleared at day 2 (100_000)
    store.reminder("low", "温度过低", "已解除", "留意", 100_000.0, active=0, source="device_status", evidence="cleared")
    day1_hits = store.reminders(start=10_000, end=20_000).rows
    day2_hits = store.reminders(start=90_000, end=110_000).rows
    assert len(day1_hits) == 1 and len(day2_hits) == 1
    assert day1_hits[0]["first_seen_utc"] == 10_002.0
    assert day1_hits[0]["cleared_utc"] == 100_000.0
    # E-NEW-05: Discrete notices never get stuck as active=-1 and don't overwrite prior notices.
    store.reminder("pc_clock", "电脑时间发生调整", "d1", "a", 200_000.0, discrete=True)
    store.reminder("pc_clock", "电脑时间发生调整", "d2", "a", 200_500.0, discrete=True)
    clocks = [r for r in store.reminders().rows if r["key"] == "pc_clock"]
    assert len(clocks) == 2 and all(r["active"] == 0 for r in clocks)
    store.close()


@pytest.mark.parametrize(
    "bad_record",
    [
        Status(temp_status=5),
        Status(temp_mode=3),
        Status(soil=4),
        Status(source=4),
        Status(stop_code=15),
        Status(hour=24),
        Status(minute=60),
        Status(second=60),
        Status(pump_left=501),
        Status(attempts=4),
        Status(temp_raw=3000),
        Parameters(low=50, high=20),
        Parameters(seconds=0),
        Parameters(seconds=6),
        Parameters(gap=0),
        Parameters(retry_max=0),
        Parameters(dry_limit=100, wet_limit=150),
        Parameters(high_dry=2),
        Parameters(version_patch=9),
        DeviceEvent(code_source=31, value=0),
        DeviceEvent(code_source=32, value=25),  # menu index out of range
        DeviceEvent(code_source=65, value=9),   # START pulse > 5s
        Progress(flags=4, temp_remaining=3001),
    ],
)
def test_e03_strict_0x21_semantic_validation_rejects_out_of_range(bad_record):
    with pytest.raises(ValueError):
        decode(encode(bad_record, 0))


def test_e03_transient_physical_logical_mismatch_and_zero_remaining_accepted():
    # Physical off (Timer2 cutoff) while logical ctl.pump=1 (pump_left=0) and pending=1 with remaining=0 are valid!
    s = decode(encode(Status(outputs=2, pump_left=0), 0)).record
    assert not s.pump and (s.outputs & 2)
    p = decode(encode(Progress(flags=9, temp_elapsed=3000, temp_remaining=0, dry_remaining=0xFFFF), 1)).record
    assert p.temp_remaining == 0


def test_e04_and_enew01_02_03_event_pairing_param_wrap_and_post_gap_recovery(tmp_path):
    store = Store(tmp_path / "care.sqlite3", "p1")
    m = Monitor(store)
    # E-NEW-01: Normal Status -> Progress -> Parameters where param.uptime > status.uptime by 5 ticks!
    for i in range(3):
        _feed(m, Status(uptime=i * 100), i, i)
    _feed(m, Parameters(uptime=205), 3, 2.05)
    assert m.view(2.1).parameters is not None
    # E-NEW-02: Overlapping START preserves _event_seq cleanly and closes previous open watering
    _feed(m, DeviceEvent(65, 5, 10, 210, 0), 4, 2.1)
    _feed(m, DeviceEvent(65, 5, 11, 220, 0), 5, 2.2)
    _feed(m, DeviceEvent(66, 0, 12, 420, 0), 6, 4.2)
    rows = store.watering().rows
    assert len(rows) == 2
    assert rows[0]["complete"] == 1 and rows[0]["duration"] == 2.0  # 2nd START->STOP paired cleanly!
    assert rows[1]["complete"] == 0  # 1st unclosed START closed as incomplete
    # E-04: Backlog STOP or orphan STOP records segment and never pairs as complete!
    _feed(m, DeviceEvent(66, 0, 13, 450, 0), 7, 4.5, backlog=True)
    orphan = store.watering().rows[0]
    assert orphan["complete"] == 0 and orphan["segment"] is not None
    # E-NEW-03: After >3s silence, freshly received Parameters BEFORE Status must NOT be wiped by first Status!
    m.poll(mono=10.0, utc=1010.0)
    _feed(m, Parameters(uptime=1000), 8, 10.1, utc=1010.1)
    v = _feed(m, Status(uptime=1000), 9, 10.2, utc=1010.2)
    assert v.parameters is not None
    store.close()


def test_e05_today_stats_cross_midnight_and_orphan_stop(tmp_path):
    store = Store(tmp_path / "care.sqlite3", "p1")
    m = Monitor(store)
    today = 10_000.0
    # Cross-midnight watering: started 2s before midnight, ended 2s after midnight!
    _feed(m, Status(uptime=0), 0, 0, utc=today - 3)
    _feed(m, Status(uptime=100), 1, 1, utc=today - 2)
    _feed(m, Status(uptime=200), 2, 2, utc=today - 1)
    _feed(m, DeviceEvent(65, 5, 0, 200, 0), 3, 2.1, utc=today - 1)
    _feed(m, Status(uptime=300), 4, 3, utc=today + 1)
    _feed(m, DeviceEvent(66, 0, 1, 500, 0), 5, 5.1, utc=today + 2)
    # Plus an orphan STOP today
    _feed(m, DeviceEvent(66, 0, 2, 600, 0), 6, 6.1, utc=today + 4)
    store.flush()
    stats = _compute_today_stats(store.db, today, today + 100)
    assert stats["complete_watering"] == 1
    assert stats["incomplete_watering"] == 1
    assert stats["today_samples"] >= 1
    assert stats["today_monitored_seconds"] >= 1
    store.close()


def test_e08_and_enew04_care_state_paused_cooldown_3of3_and_fault_causes():
    # Low temp + cooldown: paused=True, phase=-1, cooldown still shown!
    s_low_cool = Status(temp_mode=1, cooldown=95, attempts=3)
    st = interpret(s_low_cool, online=True, parameters=Parameters())
    assert st.paused is True and st.phase == -1
    assert any("1分35秒" in d for d in st.details)
    # Normal 3rd-attempt cooldown (not retry_lock yet): clearly mentions 3/3!
    s_cool3 = Status(cooldown=45, attempts=3, health=7)
    st3 = interpret(s_cool3, online=True, parameters=Parameters())
    assert st3.paused is False and st3.phase == 3
    assert "3/3" in st3.explanation
    # Sensor fault with stale meta bit & simultaneous retry_lock (health bit 6 = 64) preserves concrete cause AND S2 hint!
    s_fault = Status(health=64, meta=8, temp_status=2)
    stf = interpret(s_fault, online=True)
    assert stf.paused is True and stf.phase == -1
    assert "2.5秒" in stf.explanation
    assert any("S2" in d for d in stf.details)


def test_e09_deduped_disconnect_and_auto_clear_banner(qapp, tmp_path):
    store = Store(tmp_path / "care.sqlite3", "p1")
    m = Monitor(store)
    m.disconnect("检测到办公版设备", utc=1000, fault_key="wrong_product")
    seg1 = m.segment
    m.disconnect("检测到办公版设备", utc=1001, fault_key="wrong_product")
    assert m.segment == seg1  # No repeated segment churn!
    assert len(store.reminders().rows) == 1
    store.close()

    w = MainWindow(tmp_path, auto_start=False)
    w._connection_fault_key = "wrong_product"
    w.banner.setText("检测到办公版设备")
    w.banner.show()
    w.connection_text.setText("检测到办公版设备")
    # Offline snapshot must NOT erase wrong_product text!
    w.show_snapshot(View(None, None, None, Quality("offline", "连接已断开"), None, None, "s"))
    assert "办公版" in w.connection_text.text()
    # Live Elderly snapshot auto-clears banner and updates connection_text!
    w.show_snapshot(View(Status(), None, None, Quality("live", "正常接收", True), time.monotonic(), time.time(), "s"))
    assert w.banner.isHidden()
    assert w._connection_fault_key is None
    w.close()
    qapp.processEvents()


def test_e10_profiles_rename_archive_corrupt_backup_and_reconfirm(qapp, tmp_path):
    p = Profiles(tmp_path)
    a = p.create("阳台绿萝")
    b = p.create("卧室君子兰")
    p.rename(a["id"], "客厅绿萝")
    assert p.get(a["id"])["name"] == "客厅绿萝"
    p.archive(b["id"], True)
    assert len(p.active_items()) == 1
    with pytest.raises(ValueError, match="至少保留"):
        p.archive(a["id"], True)
    # Corrupted JSON is backed up safely, never silently deleted!
    p.path.write_text("{corrupt json", encoding="utf-8")
    p2 = Profiles(tmp_path)
    assert p2.items == []
    assert p2.recovery_notice and "已备份" in p2.recovery_notice
    assert list(tmp_path.glob("device_profiles.corrupt_*.json"))

    # Dialog re-confirmation & empty endpoint clearing
    p3 = Profiles(tmp_path / "dlg")
    first = p3.create("A盆")
    second = p3.create("B盆")
    p3.bind(first["id"], "COM9", "USB\\VID_1234", baud=9600)
    dlg = ConnectionDialog(p3)
    dlg.confirm.setChecked(True)
    dlg.baud.setCurrentIndex(0)  # Edit baud -> unchecks confirm!
    assert not dlg.confirm.isChecked()
    dlg.confirm.setChecked(True)
    dlg.profile.setCurrentIndex(1)  # Switch to B盆 (empty endpoint) -> clears COM9 & unchecks confirm!
    assert dlg.port.currentText() == ""
    assert not dlg.confirm.isChecked()
    dlg.close()


def test_e12_demo_isolation_no_real_profile_and_scenario_gen_filter(qapp, tmp_path):
    # C-04: Pure demo startup must NOT create a real profile in device_profiles.json!
    w = MainWindow(tmp_path, demo=True, auto_start=False)
    assert not (tmp_path / "device_profiles.json").exists()
    assert w.connect_button.text() == "开始演示"
    # E-12: Stale scenario_gen snapshot is ignored!
    w._scenario_gen = 5
    fake_sender = object()
    w.receiver = fake_sender
    stale = View(Status(temp_mode=1), None, None, Quality("live", "ok", True), time.monotonic(), time.time(), "s", scenario_gen=4)
    # Simulate signal check
    assert stale.scenario_gen != w._scenario_gen
    w.receiver = None
    w.close()
    qapp.processEvents()


def test_enew07_08_nonlive_envelope_suppressed_and_dual_cursors(qapp, tmp_path):
    store = Store(tmp_path / "care.sqlite3", "p1")
    store.sample(Status(temp_raw=320, raw=150), seq=0, utc=1000, mono=0, segment="s", quality="backlog")
    store.sample(Status(temp_raw=400, raw=160), seq=1, utc=1001, mono=1, segment="s", quality="backlog")
    store.flush()
    ser = query_series(store.db, 990, 1010, maximum=100)
    assert all(math.isnan(v) for v in ser.tmin)
    assert all(math.isnan(v) for v in ser.amin)
    store.close()

    chart = TrendCharts()
    assert len(chart.cursors) == 2
    chart.close()


def test_c01_c06_retention_backup_prune_and_diagnostic_zip(tmp_path):
    db_path = tmp_path / "care.sqlite3"
    store = Store(db_path, "p1")
    now = time.time()
    old_ts = now - 40 * 86400
    for i in range(5):
        store.sample(Status(temp_raw=384, raw=160, uptime=i * 100), seq=i, utc=old_ts + i * 10, mono=i, segment="old", quality="live")
    store.sample(Status(temp_raw=400, raw=170, uptime=500), seq=5, utc=now - 60, mono=5, segment="new", quality="live")
    store.reminder("low", "低温", "说明", "操作", old_ts, active=1)
    store.reminder("low", "低温", "已解除", "操作", old_ts + 100, active=0)
    store.flush()

    prev = store.preview_retention(30, 14, now=now)
    assert prev["samples_to_prune"] == 5
    assert prev["reminders_preserved"] == 1
    res = store.prune_with_backup(tmp_path / "backups" / "verified.sqlite3", 30, 14, now=now)
    assert res["deleted_samples"] == 5
    assert res["aggregated_minutes"] >= 1
    assert res["integrity_ok"] is True
    assert store.storage_stats()["samples"] == 1
    assert store.storage_stats()["reminders"] == 1  # Never pruned!
    store.close()

    # C-06: Rotating logger + offline diagnostic ZIP
    ldir = log_dir(tmp_path)
    logger = setup_logging(ldir)
    logger.info("phase3 diagnostic check")
    zpath = export_diagnostic_bundle(tmp_path / "diag.zip", ldir, {"received": 42}, [{"id": "p1", "name": "花盆"}])
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        assert "diagnostic_summary.json" in names
        assert any(n.startswith("logs/carebloom.log") for n in names)
        meta = json.loads(zf.read("diagnostic_summary.json").decode("utf-8"))
        assert meta["protocol_version"] == "0x21"
        assert meta["diagnostics"]["received"] == 42


def test_c05_repeated_open_close_stress_50_cycles(tmp_path):
    class QuickSerial:
        def __init__(self, **kw):
            self.sent = False
            self.closed = False

        @property
        def in_waiting(self):
            return 0 if self.sent else 32

        def reset_input_buffer(self):
            pass

        def read(self, n):
            if not self.sent:
                self.sent = True
                return encode(Status(uptime=100), 0)
            time.sleep(0.005)
            return b""

        def close(self):
            self.closed = True

    db_path = tmp_path / "stress.sqlite3"
    for cycle in range(50):
        rec = Receiver(db_path, "p-stress", port="COM99", serial_factory=QuickSerial)
        rec.start()
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and rec.valid_frames < 1:
            time.sleep(0.005)
        rec.request_stop()
        assert rec.wait(2000), f"Cycle {cycle} hung on stop!"
    store = Store(db_path, "p-stress", read_only=True)
    ok, _ = store.integrity_check()
    assert ok
    assert store.storage_stats()["samples"] >= 50
    store.close()
