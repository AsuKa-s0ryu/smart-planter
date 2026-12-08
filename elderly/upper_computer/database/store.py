from dataclasses import asdict, dataclass
import csv
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import uuid


@dataclass(frozen=True)
class Page:
    rows: list[dict]
    has_more: bool
    cursor: int | None
    anchor: int


class Store:
    def __init__(self, path, profile_id, *, demo=False, read_only=False):
        self.path, self.profile_id, self.demo = Path(path), profile_id, demo
        self.read_only = read_only
        self.session = uuid.uuid4().hex
        if not read_only:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=3) if read_only else sqlite3.connect(self.path, timeout=3)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        expected = {"product": "2", "protocol": "1", "profile_id": profile_id,
                    "source": "demo" if demo else "device"}
        tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        existing = dict(self.db.execute("SELECT key,value FROM meta")) if "meta" in tables else {}
        if (tables and not existing) or (existing and (any(existing.get(k) != v for k, v in expected.items()) or existing.get("schema") not in {"1", "2"})):
            self.db.close()
            raise ValueError("数据库来源、产品、格式或设备档案不匹配，已拒绝混用")
        if read_only and (not existing or existing.get("schema") != "2"):
            self.db.close()
            raise ValueError("历史库需要由正常启动的写入服务进行格式升级")
        if not read_only:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS samples(
                    id INTEGER PRIMARY KEY, session TEXT, segment TEXT, utc REAL, mono REAL,
                    product INTEGER, source TEXT, profile_id TEXT, seq INTEGER, uptime INTEGER,
                    quality TEXT, temperature REAL, adc INTEGER, temp_raw INTEGER, adc_raw INTEGER,
                    temp_ok INTEGER, soil_ok INTEGER, soil INTEGER, temp_mode INTEGER, pump INTEGER,
                    watering_source INTEGER, cooldown INTEGER, attempts INTEGER, retry_lock INTEGER,
                    payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS sample_time ON samples(utc,id);
                CREATE INDEX IF NOT EXISTS sample_segment ON samples(segment,id);
                CREATE TABLE IF NOT EXISTS events(
                    id INTEGER PRIMARY KEY, session TEXT, segment TEXT, utc REAL, mono REAL,
                    event_seq INTEGER, uptime INTEGER, code INTEGER, source INTEGER, value INTEGER,
                    lost INTEGER, quality TEXT, title TEXT);
                CREATE INDEX IF NOT EXISTS event_time ON events(utc,id);
                CREATE TABLE IF NOT EXISTS watering(
                    id INTEGER PRIMARY KEY, session TEXT, segment TEXT, start_utc REAL, end_utc REAL,
                    start_tick INTEGER, end_tick INTEGER, duration REAL, complete INTEGER,
                    source INTEGER, stop_code INTEGER, reason TEXT, temperature REAL, adc INTEGER,
                    context_utc REAL, start_event INTEGER, end_event INTEGER, pulse_seconds INTEGER);
                CREATE INDEX IF NOT EXISTS watering_time ON watering(start_utc,id);
                CREATE TABLE IF NOT EXISTS reminders(
                    id INTEGER PRIMARY KEY, session TEXT, key TEXT, title TEXT, explanation TEXT,
                    action TEXT, started_utc REAL, updated_utc REAL, ended_utc REAL, active INTEGER);
                CREATE INDEX IF NOT EXISTS reminder_time ON reminders(updated_utc,id);
                CREATE INDEX IF NOT EXISTS reminder_active ON reminders(key,active);
                CREATE TABLE IF NOT EXISTS auxiliary(
                    id INTEGER PRIMARY KEY,session TEXT,segment TEXT,utc REAL,mono REAL,
                    seq INTEGER,kind TEXT,uptime INTEGER,payload TEXT);
                CREATE INDEX IF NOT EXISTS auxiliary_time ON auxiliary(utc,id);
                CREATE TABLE IF NOT EXISTS wire_frames(
                    id INTEGER PRIMARY KEY,session TEXT,segment TEXT,utc REAL,mono REAL,batch_id TEXT,
                    seq INTEGER,uptime INTEGER,kind TEXT,raw BLOB,quality TEXT);
                CREATE INDEX IF NOT EXISTS wire_time ON wire_frames(utc,id);
            """)
            columns = {r[1] for r in self.db.execute("PRAGMA table_info(watering)")}
            if "pulse_seconds" not in columns:
                self.db.execute("ALTER TABLE watering ADD COLUMN pulse_seconds INTEGER")
            self.db.execute("INSERT INTO meta(key,value) VALUES('schema','2') ON CONFLICT(key) DO UPDATE SET value='2'")
        if not existing:
            if read_only:
                self.db.close()
                raise ValueError("数据库缺少来源与档案信息")
            self.db.executemany("INSERT INTO meta VALUES(?,?)", expected.items())
            self.flush()
        elif not read_only:
            self.flush()

    def flush(self):
        if not self.read_only:
            self.db.commit()

    def close(self):
        self.flush()
        self.db.close()

    def sample(self, s, *, seq, utc, mono, segment, quality):
        self.db.execute("""INSERT INTO samples(session,segment,utc,mono,product,source,profile_id,seq,uptime,
            quality,temperature,adc,temp_raw,adc_raw,temp_ok,soil_ok,soil,temp_mode,pump,watering_source,
            cooldown,attempts,retry_lock,payload) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (self.session, segment, utc, mono, 2, "demo" if self.demo else "device", self.profile_id,
             seq, s.uptime, quality, s.temp_c, s.adc, s.temp_raw, s.raw, int(s.temp_ok), int(s.soil_ok),
             s.soil, s.temp_mode, int(s.pump), s.source, s.cooldown, s.attempts, int(s.retry_lock),
             json.dumps(asdict(s), separators=(",", ":"))))

    def event(self, e, *, utc, mono, segment, quality, title):
        cursor = self.db.execute("""INSERT INTO events(session,segment,utc,mono,event_seq,uptime,code,source,
            value,lost,quality,title) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (self.session, segment, utc, mono, e.event_seq, e.uptime, e.code, e.source, e.value, e.lost_events, quality, title))
        return cursor.lastrowid

    def auxiliary(self, record, *, seq, utc, mono, segment):
        self.db.execute("INSERT INTO auxiliary(session,segment,utc,mono,seq,kind,uptime,payload) VALUES(?,?,?,?,?,?,?,?)",
                        (self.session, segment, utc, mono, seq, type(record).__name__, record.uptime,
                         json.dumps(asdict(record), separators=(",", ":"))))

    def wire(self, packet, *, utc, mono, segment, quality, batch_id):
        self.db.execute("INSERT INTO wire_frames(session,segment,utc,mono,batch_id,seq,uptime,kind,raw,quality) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (self.session, segment, utc, mono, batch_id, packet.seq, packet.record.uptime,
                         type(packet.record).__name__, packet.raw, quality))

    def begin_watering(self, e, utc, segment, event_id, sample=None, context_utc=None):
        cursor = self.db.execute("""INSERT INTO watering(session,segment,start_utc,start_tick,complete,source,
            temperature,adc,context_utc,start_event,reason,pulse_seconds) VALUES(?,?,?,?,0,?,?,?,?,?,?,?)""",
            (self.session, segment, utc, e.uptime, e.source, sample.temp_c if sample else None,
             sample.adc if sample else None, context_utc, event_id, "尚未收到确认的结束事件", e.value))
        return cursor.lastrowid

    def end_watering(self, water_id, e=None, *, utc=None, event_id=None, complete=False, reason="记录不完整"):
        if water_id is None:
            self.db.execute("""INSERT INTO watering(session,end_utc,end_tick,complete,source,stop_code,reason,end_event)
                VALUES(?,?,?,0,?,?,?,?)""", (self.session, utc, e.uptime if e else None,
                    e.source if e else 3, e.code if e else None, reason, event_id))
            return
        row = self.db.execute("SELECT start_tick,pulse_seconds FROM watering WHERE id=?", (water_id,)).fetchone()
        duration = ((e.uptime - row[0]) & 0xFFFFFFFF) / 100 if complete and e else None
        if duration is not None and (not row[1] or not 1 <= row[1] <= 5 or duration > row[1] + .01):
            complete, duration, reason = False, None, "设备事件间隔超出单次上限，不能可靠配对"
        self.db.execute("UPDATE watering SET end_utc=?,end_tick=?,duration=?,complete=?,stop_code=?,reason=?,end_event=? WHERE id=?",
                        (utc if e else None, e.uptime if e else None, duration, int(complete), e.code if e else None, reason, event_id, water_id))

    def reminder(self, key, title, explanation, action, utc, *, active=1):
        old = self.db.execute("SELECT id FROM reminders WHERE key=? AND active!=0 ORDER BY id DESC LIMIT 1", (key,)).fetchone()
        if old:
            self.db.execute("UPDATE reminders SET title=?,explanation=?,action=?,updated_utc=?,ended_utc=?,active=? WHERE id=?",
                            (title, explanation, action, utc, utc if active == 0 else None, active, old[0]))
        elif active != 0:
            self.db.execute("INSERT INTO reminders(session,key,title,explanation,action,started_utc,updated_utc,active) VALUES(?,?,?,?,?,?,?,?)",
                            (self.session, key, title, explanation, action, utc, utc, active))

    def unknown_reminders(self, utc):
        self.db.execute("UPDATE reminders SET active=-1,updated_utc=? WHERE active=1", (utc,))

    def _page(self, table, *, limit=100, before=None, anchor=None, start=None, end=None):
        if table not in {"samples", "events", "watering", "reminders"}:
            raise ValueError("无效历史类型")
        limit = max(1, min(int(limit), 1000))
        anchor = anchor if anchor is not None else self.db.execute(f"SELECT COALESCE(MAX(id),0) FROM {table}").fetchone()[0]
        where, args = ["id<=?"], [anchor]
        if before is not None:
            where.append("id<?")
            args.append(before)
        time_col = {"samples": "utc", "events": "utc", "watering": "COALESCE(start_utc,end_utc)", "reminders": "updated_utc"}[table]
        for value, operator in ((start, ">="), (end, "<=")):
            if value is not None:
                where.append(f"{time_col}{operator}?")
                args.append(value)
        rows = [dict(r) for r in self.db.execute(f"SELECT * FROM {table} WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT ?", (*args, limit + 1))]
        more, rows = len(rows) > limit, rows[:limit]
        return Page(rows, more, rows[-1]["id"] if rows else None, anchor)

    def history(self, **kwargs):
        return self._page("samples", **kwargs)

    def events(self, **kwargs):
        return self._page("events", **kwargs)

    def watering(self, **kwargs):
        return self._page("watering", **kwargs)

    def reminders(self, **kwargs):
        return self._page("reminders", **kwargs)

    def export_csv(self, destination, *, table="samples", start=None, end=None, cancelled=None):
        if table not in {"samples", "events", "watering", "reminders"}:
            raise ValueError("无效导出类型")
        col = {"samples": "utc", "events": "utc", "watering": "COALESCE(start_utc,end_utc)", "reminders": "updated_utc"}[table]
        clauses, args = [], []
        for value, op in ((start, ">="), (end, "<=")):
            if value is not None:
                clauses.append(f"{col}{op}?")
                args.append(value)
        sql = f"SELECT * FROM {table}" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY id"
        cursor = self.db.execute(sql, args)
        count = 0
        destination = Path(destination)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8-sig", delete=False,
                                             dir=destination.parent, prefix=".carebloom-", suffix=".part") as output:
                temporary = Path(output.name)
                writer = csv.writer(output)
                prefix = [] if table == "samples" else ["product", "data_source", "profile_id"]
                writer.writerow(prefix + [d[0] for d in cursor.description])
                while rows := cursor.fetchmany(1000):
                    for row in rows:
                        if cancelled and cancelled():
                            raise InterruptedError("已取消导出，原文件保留")
                        writer.writerow(([2, "demo" if self.demo else "device", self.profile_id] if prefix else []) + list(row))
                    count += len(rows)
                output.flush()
                os.fsync(output.fileno())
            if cancelled and cancelled():
                raise InterruptedError("已取消导出，原文件保留")
            temporary.replace(destination)
        finally:
            if temporary and temporary.exists():
                temporary.unlink()
        return count
