from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import csv
import json
import sqlite3
import time
import uuid

from protocol.frame import Sample

SCHEMA = '''
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, source TEXT NOT NULL, started_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS samples(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, session_id TEXT NOT NULL,
 received_at REAL NOT NULL, device_time TEXT, temperature REAL, temp_valid INTEGER NOT NULL,
 temp_raw INTEGER NOT NULL, temp_status INTEGER NOT NULL, adc_raw INTEGER, adc_valid INTEGER NOT NULL,
 soil INTEGER NOT NULL, mode INTEGER NOT NULL, pump INTEGER NOT NULL, automatic INTEGER NOT NULL,
 auto_count INTEGER NOT NULL, pump_left INTEGER NOT NULL, cooldown INTEGER NOT NULL,
 alarm_phase INTEGER NOT NULL, rtc_status INTEGER NOT NULL, nv_status INTEGER NOT NULL,
 seq INTEGER NOT NULL, valid INTEGER NOT NULL, continuity TEXT NOT NULL, payload_json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS samples_time ON samples(received_at);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, at REAL NOT NULL, kind TEXT NOT NULL,
 severity TEXT NOT NULL, message TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_time ON events(at);
CREATE TABLE IF NOT EXISTS watering(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, kind TEXT NOT NULL,
 start_observed_at REAL, end_observed_at REAL, observed_seconds REAL,
 temperature REAL, adc_raw INTEGER, complete INTEGER NOT NULL DEFAULT 0,
 end_reason TEXT, actual_seconds REAL, notes TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'open');
PRAGMA user_version=2;
'''


def utc_text(at: float | None) -> str:
    return '' if at is None else datetime.fromtimestamp(at, timezone.utc).isoformat(timespec='milliseconds')


class Store:
    def __init__(self, path: str | Path, source: str):
        if source not in ('device', 'demo'):
            raise ValueError('unknown data source')
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.source = source
        self.db = sqlite3.connect(self.path, timeout=3)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA busy_timeout=3000')
        self.db.executescript(SCHEMA)
        if 'status' not in {row[1] for row in self.db.execute('PRAGMA table_info(watering)')}:
            self.db.execute("ALTER TABLE watering ADD COLUMN status TEXT NOT NULL DEFAULT 'open'")
            self.db.execute("UPDATE watering SET status=CASE WHEN complete=1 THEN 'observed' ELSE 'incomplete' END WHERE end_observed_at IS NOT NULL OR notes LIKE '%结束时间未知%' OR notes LIKE '%上次程序退出%'")
        stored = self.db.execute("SELECT value FROM meta WHERE key='source'").fetchone()
        if stored and stored[0] != source:
            self.db.close()
            raise ValueError('demo and real device data must use separate databases')
        self.db.execute("INSERT OR IGNORE INTO meta VALUES('source',?)", (source,))
        self.db.commit()

    def start_session(self) -> str:
        # Interrupted application: an open event has no observed end, never invent one.
        self.db.execute("UPDATE watering SET status='incomplete',notes=notes || '；上次程序退出，结束时间未知' WHERE status='open'")
        session = uuid.uuid4().hex
        self.db.execute('INSERT INTO sessions VALUES(?,?,?)', (session, self.source, time.time()))
        self.db.commit()
        return session

    def append_sample(self, sample: Sample, session: str, at: float, continuity: str) -> None:
        if sample.demo != (self.source == 'demo'):
            raise ValueError('frame source mismatch')
        values = (self.source, session, at, sample.device_time, sample.temperature, int(sample.temp_valid),
                  sample.temp_raw, sample.temp_status, sample.adc_raw if sample.adc_valid else None,
                  sample.adc_valid, sample.soil, sample.mode, int(sample.pump), int(sample.automatic),
                  sample.auto_count, sample.pump_left, sample.cooldown, sample.alarm_phase,
                  sample.rtc_status, sample.nv_status, sample.seq, 1, continuity,
                  json.dumps(asdict(sample), separators=(',', ':')))
        self.db.execute('INSERT INTO samples VALUES(NULL,' + ','.join('?' for _ in values) + ')', values)
        self.db.commit()

    def event(self, session: str, at: float, kind: str, message: str, severity: str = 'info') -> None:
        self.db.execute('INSERT INTO events VALUES(NULL,?,?,?,?,?)', (session, at, kind, severity, message))
        self.db.commit()

    def watering_start(self, session: str, at: float, sample: Sample, known_start: bool) -> int:
        note = '1秒快照的电脑观测区间，实际启停与持续时间未知'
        if not known_start:
            note += '；接入时已在浇水，开始时间未知'
        cursor = self.db.execute('INSERT INTO watering(session_id,kind,start_observed_at,temperature,adc_raw,notes) VALUES(?,?,?,?,?,?)',
                                 (session, '自动' if sample.automatic else '手动', at if known_start else None,
                                  sample.temperature, sample.adc_raw if sample.adc_valid else None, note))
        self.db.commit()
        return cursor.lastrowid

    def watering_end(self, record: int, at: float | None, complete: bool, note: str = '') -> None:
        row = self.db.execute('SELECT start_observed_at FROM watering WHERE id=?', (record,)).fetchone()
        start = row[0]
        observed = at - start if at is not None and start is not None else None
        known = complete and start is not None
        self.db.execute('UPDATE watering SET end_observed_at=?,observed_seconds=?,complete=?,status=?,notes=notes||? WHERE id=?',
                        (at, observed, int(known), 'observed' if known else 'incomplete', '；' + note if note else '', record))
        self.db.commit()

    def history(self, start: float, end: float, limit: int = 100000) -> list[dict]:
        # Refuse silently truncated queries; the UI can ask for a shorter range.
        rows = self.db.execute('SELECT * FROM samples WHERE received_at BETWEEN ? AND ? ORDER BY received_at,id LIMIT ?',
                               (start, end, limit + 1)).fetchall()
        if len(rows) > limit:
            raise ValueError('区间超过10万条，请缩短查询时间范围')
        return [dict(r) for r in rows]

    def events(self, start: float, end: float, limit: int = 500) -> list[dict]:
        return [dict(r) for r in self.db.execute('SELECT * FROM events WHERE at BETWEEN ? AND ? ORDER BY at DESC,id DESC LIMIT ?', (start, end, limit))]

    def watering(self, start: float = 0, end: float = 1e20) -> list[dict]:
        # A closed incomplete event has an unknown end, not an infinite duration.
        return [dict(r) for r in self.db.execute('''
            SELECT w.* FROM watering w JOIN sessions s ON s.id=w.session_id
            WHERE COALESCE(w.start_observed_at,w.end_observed_at,s.started_at) BETWEEN ? AND ?
               OR w.end_observed_at BETWEEN ? AND ?
               OR (w.start_observed_at<? AND
                   (w.end_observed_at>=? OR (w.status='open' AND ?<=?)))
            ORDER BY w.id DESC LIMIT 1000''', (start, end, start, end, start, start, start, time.time()))]

    def export_csv(self, destination: str | Path, start: float, end: float) -> int:
        cursor = self.db.execute('SELECT * FROM samples WHERE received_at BETWEEN ? AND ? ORDER BY received_at,id', (start, end))
        columns = [c[0] for c in cursor.description]
        count = 0
        with Path(destination).open('w', encoding='utf-8-sig', newline='') as output:
            writer = csv.writer(output)
            writer.writerow(['received_at_utc' if n == 'received_at' else n for n in columns])
            for row in cursor:
                values = list(row)
                values[columns.index('received_at')] = utc_text(row['received_at'])
                writer.writerow(values)
                count += 1
        return count

    def close(self) -> None:
        self.db.close()
