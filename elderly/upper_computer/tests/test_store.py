import csv
from dataclasses import replace

import pytest

from database.store import Store
from protocol.frame import Status


def test_reopen_schema_identity_nulls_and_csv(tmp_path):
    path = tmp_path / "db.sqlite3"
    db = Store(path, "a", demo=False)
    db.sample(replace(Status(), health=0), seq=1, utc=1000, mono=1, segment="s", quality="syncing")
    db.flush()
    db.close()
    db = Store(path, "a", demo=False)
    rows = db.history().rows
    assert len(rows) == 1
    assert rows[0]["temperature"] is None
    assert rows[0]["adc"] is None
    assert rows[0]["temp_raw"] == 400
    output = tmp_path / "history.csv"
    assert db.export_csv(output) == 1
    with output.open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["profile_id"] == "a"
    assert row["product"] == "2"
    assert row["temperature"] == ""
    assert row["temp_raw"] == "400"
    db.close()
    with pytest.raises(ValueError, match="来源|档案"):
        Store(path, "a", demo=True)
    with pytest.raises(ValueError, match="来源|档案"):
        Store(path, "b", demo=False)


def test_keyset_pagination_stable_with_concurrent_new_records(tmp_path):
    db = Store(tmp_path / "db.sqlite3", "a", demo=False)
    for i in range(1001):
        db.sample(Status(uptime=i * 100), seq=i & 255, utc=1000 + i, mono=i, segment="s", quality="live")
    db.flush()
    page = db.history(limit=100)
    assert page.has_more
    ids = [r["id"] for r in page.rows]
    anchor = page.anchor
    db.sample(Status(uptime=100200), seq=1, utc=3000, mono=1002, segment="s", quality="live")
    while page.has_more:
        page = db.history(limit=100, before=page.cursor, anchor=anchor)
        ids += [r["id"] for r in page.rows]
    assert len(ids) == len(set(ids)) == 1001
    db.close()


def test_timeline_updates_do_not_duplicate_every_second(tmp_path):
    db = Store(tmp_path / "db.sqlite3", "a", demo=False)
    for i in range(10):
        db.reminder("low", "低温保护", "设备已暂停浇水", "请留意环境", 1000 + i, active=1)
    assert len(db.reminders().rows) == 1
    db.reminder("low", "低温保护", "已解除", "", 1020, active=0)
    row = db.reminders().rows[0]
    assert row["active"] == 0 and row["ended_utc"] == 1020
    db.reminder("low", "低温保护", "再次进入", "", 1030, active=1)
    assert len(db.reminders().rows) == 2
    db.close()


def test_failed_csv_export_preserves_previously_saved_file(tmp_path, monkeypatch):
    db = Store(tmp_path / "db.sqlite3", "a")
    db.sample(Status(), seq=0, utc=1000, mono=0, segment="s", quality="live")
    target = tmp_path / "history.csv"
    target.write_text("previous export", encoding="utf-8")
    original = csv.writer
    class FailingWriter:
        def __init__(self, stream):
            self.writer = original(stream)
            self.n = 0
        def writerow(self, row):
            self.n += 1
            if self.n == 2:
                raise OSError("disk unavailable")
            self.writer.writerow(row)
    monkeypatch.setattr(csv, "writer", FailingWriter)
    with pytest.raises(OSError):
        db.export_csv(target)
    assert target.read_text(encoding="utf-8") == "previous export"
    assert not list(tmp_path.glob("*.part"))
    db.close()
