"""Office SQLite persistence: read-only queries, WAL batching, pagination, atomic CSV, retention & backup (O-07..O-10, O-12, C-01)."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import csv
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
import uuid

from protocol.frame import Sample

SCHEMA_V3 = '''
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
 id TEXT PRIMARY KEY, source TEXT NOT NULL, started_at REAL NOT NULL,
 ended_at REAL, clean_end INTEGER NOT NULL DEFAULT 0, profile_id TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS samples(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, session_id TEXT NOT NULL,
 received_at REAL NOT NULL, device_time TEXT, temperature REAL, temp_valid INTEGER NOT NULL,
 temp_raw INTEGER NOT NULL, temp_status INTEGER NOT NULL, adc_raw INTEGER, adc_valid INTEGER NOT NULL,
 soil INTEGER NOT NULL, mode INTEGER NOT NULL, pump INTEGER NOT NULL, automatic INTEGER NOT NULL,
 auto_count INTEGER NOT NULL, pump_left INTEGER NOT NULL, cooldown INTEGER NOT NULL,
 alarm_phase INTEGER NOT NULL, rtc_status INTEGER NOT NULL, nv_status INTEGER NOT NULL,
 seq INTEGER NOT NULL, valid INTEGER NOT NULL, continuity TEXT NOT NULL, payload_json TEXT NOT NULL,
 quality TEXT NOT NULL DEFAULT 'live', batch_id TEXT NOT NULL DEFAULT '',
 mono REAL, ticks INTEGER NOT NULL DEFAULT 0, time_quality TEXT NOT NULL DEFAULT 'normal');
CREATE INDEX IF NOT EXISTS samples_time ON samples(received_at, id);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, at REAL NOT NULL, kind TEXT NOT NULL,
 severity TEXT NOT NULL, message TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_time ON events(at, id);
CREATE TABLE IF NOT EXISTS watering(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, kind TEXT NOT NULL,
 start_observed_at REAL, end_observed_at REAL, observed_seconds REAL,
 temperature REAL, adc_raw INTEGER, complete INTEGER NOT NULL DEFAULT 0,
 end_reason TEXT, actual_seconds REAL, notes TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'open',
 first_seen_at REAL, updated_at REAL, observed_mono_seconds REAL,
 time_quality TEXT NOT NULL DEFAULT 'normal');
CREATE INDEX IF NOT EXISTS watering_seen ON watering(first_seen_at, id);
CREATE INDEX IF NOT EXISTS watering_start ON watering(start_observed_at, id);
CREATE TABLE IF NOT EXISTS raw_frames(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, received_at REAL NOT NULL,
 seq INTEGER NOT NULL, quality TEXT NOT NULL, frame_hex TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS raw_frames_time ON raw_frames(received_at, id);
CREATE TABLE IF NOT EXISTS minute_aggregates(
 minute_epoch INTEGER PRIMARY KEY, source TEXT NOT NULL,
 sample_count INTEGER NOT NULL, valid_temp_count INTEGER NOT NULL,
 temp_avg REAL, temp_min REAL, temp_max REAL,
 valid_adc_count INTEGER NOT NULL, adc_avg REAL, adc_min INTEGER, adc_max INTEGER,
 invalid_count INTEGER NOT NULL, param_changes INTEGER NOT NULL DEFAULT 0,
 dry_limit INTEGER NOT NULL, wet_limit INTEGER NOT NULL, high_dry INTEGER NOT NULL);
'''


def utc_text(at: float | None) -> str:
    return '' if at is None else datetime.fromtimestamp(at, timezone.utc).isoformat(timespec='milliseconds')


def _ensure_column(db: sqlite3.Connection, table: str, column: str, definition: str) -> bool:
    cols = {row[1] for row in db.execute(f'PRAGMA table_info({table})')}
    if column not in cols:
        db.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
        return True
    return False


class Store:
    def __init__(
        self,
        path: str | Path,
        source: str,
        read_only: bool = False,
        auto_commit: bool = True,
        profile_name: str = '',
    ):
        if source not in ('device', 'demo'):
            raise ValueError('unknown data source')
        self.path = Path(path)
        self.source = source
        self.read_only = read_only
        self.auto_commit = auto_commit
        self.profile_name = profile_name
        self._dirty = 0
        self.db: sqlite3.Connection | None = None

        if read_only:
            if not self.path.exists():
                # Read-only view on an uncreated DB: never create an empty file on read (O-09).
                self.db = None
                return
            uri = self.path.resolve().as_uri() + '?mode=ro'
            self.db = sqlite3.connect(uri, uri=True, timeout=3, check_same_thread=False)
            try:
                self.db.row_factory = sqlite3.Row
                self.db.execute('PRAGMA query_only=ON')
                self.db.execute('PRAGMA busy_timeout=3000')
                stored = self._read_meta_source()
                if stored and stored != source:
                    raise ValueError('demo and real device data must use separate databases')
                self._validate_product_identity()
            except Exception:
                self.db.close()
                self.db = None
                raise
            return

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=3, check_same_thread=False)
        try:
            self.db.row_factory = sqlite3.Row
            self.db.execute('PRAGMA journal_mode=WAL')
            self.db.execute('PRAGMA synchronous=NORMAL')
            self.db.execute('PRAGMA busy_timeout=3000')
            # C-04: Verify product identity BEFORE running any Office DDL/migrations!
            self._validate_product_identity()
            self._init_and_migrate()
            stored = self._read_meta_source()
            if stored and stored != source:
                raise ValueError('demo and real device data must use separate databases')
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('source',?)", (source,))
            self.db.execute("INSERT OR IGNORE INTO meta VALUES('product','office')")
            if profile_name:
                self.db.execute("INSERT OR REPLACE INTO meta VALUES('profile_name',?)", (profile_name,))
            self.db.commit()
        except Exception:
            try:
                self.db.close()
            finally:
                self.db = None
            raise

    def _read_meta_source(self) -> str | None:
        assert self.db is not None
        try:
            row = self.db.execute("SELECT value FROM meta WHERE key='source'").fetchone()
            return row[0] if row else None
        except sqlite3.OperationalError:
            return None

    def _validate_product_identity(self) -> None:
        """Reject non-Office (e.g. Elderly product='2') databases before any read or DDL migration (C-04)."""
        assert self.db is not None
        tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'meta' in tables:
            row = self.db.execute("SELECT value FROM meta WHERE key='product'").fetchone()
            if row and row[0] != 'office':
                raise ValueError(f'检测到非办公版数据库（product={row[0]}），已拒绝混用')
        if 'reminders' in tables or 'wire_frames' in tables:
            raise ValueError('检测到老年人版 CareBloom 数据库结构，已拒绝由办公版打开')

    def _init_and_migrate(self) -> None:
        assert self.db is not None
        # Create base tables/indexes without touching user_version until migrations complete (O-NEW-12).
        self.db.executescript(SCHEMA_V3)
        # Migrate legacy v1/v2 columns cleanly before stamping user_version=3.
        _ensure_column(self.db, 'sessions', 'ended_at', 'REAL')
        _ensure_column(self.db, 'sessions', 'clean_end', 'INTEGER NOT NULL DEFAULT 0')
        _ensure_column(self.db, 'sessions', 'profile_id', "TEXT NOT NULL DEFAULT ''")

        _ensure_column(self.db, 'samples', 'quality', "TEXT NOT NULL DEFAULT 'live'")
        _ensure_column(self.db, 'samples', 'batch_id', "TEXT NOT NULL DEFAULT ''")
        _ensure_column(self.db, 'samples', 'mono', 'REAL')
        _ensure_column(self.db, 'samples', 'ticks', 'INTEGER NOT NULL DEFAULT 0')
        _ensure_column(self.db, 'samples', 'time_quality', "TEXT NOT NULL DEFAULT 'normal'")

        added_status = _ensure_column(self.db, 'watering', 'status', "TEXT NOT NULL DEFAULT 'open'")
        if added_status:
            self.db.execute(
                "UPDATE watering SET status=CASE WHEN complete=1 THEN 'observed' ELSE 'incomplete' END "
                "WHERE end_observed_at IS NOT NULL OR notes LIKE '%结束时间未知%' OR notes LIKE '%上次程序退出%'"
            )
        added_seen = _ensure_column(self.db, 'watering', 'first_seen_at', 'REAL')
        _ensure_column(self.db, 'watering', 'updated_at', 'REAL')
        _ensure_column(self.db, 'watering', 'observed_mono_seconds', 'REAL')
        _ensure_column(self.db, 'watering', 'time_quality', "TEXT NOT NULL DEFAULT 'normal'")
        if added_seen:
            self.db.execute(
                'UPDATE watering SET first_seen_at=COALESCE(start_observed_at, end_observed_at), '
                'updated_at=COALESCE(end_observed_at, start_observed_at) WHERE first_seen_at IS NULL'
            )
        self.db.execute('CREATE INDEX IF NOT EXISTS watering_seen ON watering(first_seen_at, id)')
        self.db.execute('PRAGMA user_version=3')

    def _maybe_commit(self) -> None:
        if self.db is None or self.read_only:
            return
        self._dirty += 1
        if self.auto_commit or self._dirty >= 64:
            self.db.commit()
            self._dirty = 0

    def flush(self) -> None:
        if self.db is not None and not self.read_only and self._dirty:
            self.db.commit()
            self._dirty = 0

    def interrupt(self) -> None:
        if self.db is not None:
            try:
                self.db.interrupt()
            except sqlite3.Error:
                pass

    def start_session(self, profile_id: str = '') -> str:
        assert self.db is not None and not self.read_only
        # Interrupted application: close any previously open watering conservatively without inventing an end time.
        now = time.time()
        self.db.execute(
            "UPDATE watering SET status='incomplete', updated_at=?, "
            "notes=notes || '；上次程序退出，结束时间未知' WHERE status='open'",
            (now,),
        )
        self.db.execute(
            'UPDATE sessions SET ended_at=? WHERE ended_at IS NULL AND clean_end=0',
            (now,),
        )
        session = uuid.uuid4().hex
        self.db.execute(
            'INSERT INTO sessions(id, source, started_at, ended_at, clean_end, profile_id) VALUES(?,?,?,NULL,0,?)',
            (session, self.source, now, profile_id),
        )
        self.db.commit()
        self._dirty = 0
        return session

    def end_session(self, session: str, clean: bool = True) -> None:
        if self.db is None or self.read_only:
            return
        self.db.execute(
            'UPDATE sessions SET ended_at=?, clean_end=? WHERE id=?',
            (time.time(), int(clean), session),
        )
        self.db.commit()
        self._dirty = 0

    def append_sample(
        self,
        sample: Sample,
        session: str,
        at: float,
        continuity: str,
        quality: str = 'live',
        batch_id: str = '',
        mono: float | None = None,
        time_quality: str = 'normal',
        raw_frame: bytes = b'',
    ) -> None:
        assert self.db is not None and not self.read_only
        if sample.demo != (self.source == 'demo'):
            raise ValueError('frame source mismatch')
        valid_flag = 1 if (quality in ('live', 'continuity_anomaly') and (sample.temp_valid or sample.adc_valid)) else 0
        values = (
            self.source, session, at, sample.device_time, sample.temperature, int(sample.temp_valid),
            sample.temp_raw, sample.temp_status, sample.adc_raw if sample.adc_valid else None,
            sample.adc_valid, sample.soil, sample.mode, int(sample.pump), int(sample.automatic),
            sample.auto_count, sample.pump_left, sample.cooldown, sample.alarm_phase,
            sample.rtc_status, sample.nv_status, sample.seq, valid_flag, continuity,
            json.dumps(asdict(sample), separators=(',', ':')),
            quality, batch_id, mono, sample.ticks, time_quality,
        )
        self.db.execute(
            'INSERT INTO samples(source,session_id,received_at,device_time,temperature,temp_valid,'
            'temp_raw,temp_status,adc_raw,adc_valid,soil,mode,pump,automatic,auto_count,pump_left,'
            'cooldown,alarm_phase,rtc_status,nv_status,seq,valid,continuity,payload_json,'
            'quality,batch_id,mono,ticks,time_quality) VALUES(' + ','.join('?' for _ in values) + ')',
            values,
        )
        if raw_frame:
            self.db.execute(
                'INSERT INTO raw_frames(session_id, received_at, seq, quality, frame_hex) VALUES(?,?,?,?,?)',
                (session, at, sample.seq, quality, raw_frame.hex()),
            )
        self._maybe_commit()

    def event(self, session: str, at: float, kind: str, message: str, severity: str = 'info') -> None:
        assert self.db is not None and not self.read_only
        self.db.execute(
            'INSERT INTO events(session_id, at, kind, severity, message) VALUES(?,?,?,?,?)',
            (session, at, kind, severity, message),
        )
        self._maybe_commit()

    def watering_start(
        self,
        session: str,
        at: float,
        sample: Sample,
        known_start: bool,
        time_quality: str = 'normal',
    ) -> int:
        assert self.db is not None and not self.read_only
        note = '1秒快照的电脑观测区间，实际启停与持续时间未知'
        if not known_start:
            note += '；接入时已在浇水，开始时间未知'
        cursor = self.db.execute(
            'INSERT INTO watering(session_id,kind,start_observed_at,temperature,adc_raw,notes,'
            'status,first_seen_at,updated_at,time_quality) VALUES(?,?,?,?,?,?,?, ?,?,?)',
            (
                session, '自动' if sample.automatic else '手动', at if known_start else None,
                sample.temperature, sample.adc_raw if sample.adc_valid else None, note,
                'open', at, at, time_quality,
            ),
        )
        self._maybe_commit()
        return int(cursor.lastrowid)

    def watering_touch(self, record: int, at: float) -> None:
        if self.db is None or self.read_only:
            return
        self.db.execute('UPDATE watering SET updated_at=? WHERE id=?', (at, record))
        self._maybe_commit()

    def watering_end(
        self,
        record: int,
        at: float | None,
        complete: bool,
        note: str = '',
        observed_mono_seconds: float | None = None,
        time_quality: str = 'normal',
    ) -> None:
        assert self.db is not None and not self.read_only
        row = self.db.execute('SELECT start_observed_at FROM watering WHERE id=?', (record,)).fetchone()
        start = row[0] if row else None
        if observed_mono_seconds is not None:
            observed = max(0.0, float(observed_mono_seconds)) if (at is not None and start is not None) else None
        elif at is not None and start is not None:
            wall_diff = at - start
            observed = wall_diff if wall_diff >= 0 else None
            if wall_diff < 0:
                complete = False
                note = (note + '；' if note else '') + '电脑墙钟回退，观测持续时间不可用'
                time_quality = 'wall_jump'
        else:
            observed = None
        known = complete and start is not None and observed is not None and time_quality != 'backlog'
        self.db.execute(
            'UPDATE watering SET end_observed_at=?, observed_seconds=?, observed_mono_seconds=?, '
            'complete=?, status=?, updated_at=?, time_quality=?, notes=notes||? WHERE id=?',
            (
                at, observed, observed_mono_seconds, int(known),
                'observed' if known else 'incomplete',
                at if at is not None else time.time(),
                time_quality, '；' + note if note else '', record,
            ),
        )
        self._maybe_commit()

    def _has_column(self, table: str, column: str) -> bool:
        if self.db is None:
            return False
        return column in {row[1] for row in self.db.execute(f'PRAGMA table_info({table})')}

    def history(self, start: float, end: float, limit: int = 100000) -> list[dict]:
        if self.db is None:
            return []
        rows = self.db.execute(
            'SELECT * FROM samples WHERE received_at BETWEEN ? AND ? ORDER BY received_at,id LIMIT ?',
            (start, end, limit + 1),
        ).fetchall()
        if len(rows) > limit:
            raise ValueError('区间超过10万条，请缩短查询时间范围')
        return [dict(r) for r in rows]

    def sample_count(self, start: float, end: float) -> int:
        if self.db is None:
            return 0
        row = self.db.execute(
            'SELECT COUNT(*) FROM samples WHERE received_at BETWEEN ? AND ?',
            (start, end),
        ).fetchone()
        return int(row[0]) if row else 0

    def history_series_aggregated(self, start: float, end: float, target_buckets: int = 1200) -> dict:
        """Background SQL bucketed aggregation supporting 100k..1M+ rows without loading all rows into RAM (O-12)."""
        empty = {'time': [], 'temperature': [], 'adc': [], 'dry': [], 'wet': [], 'aggregated': True, 'row_count': 0}
        if self.db is None or end <= start:
            return empty
        count = self.sample_count(start, end)
        if count == 0:
            return empty
        span = max(1.0, end - start)
        bucket_sec = max(1.0, span / max(1, target_buckets))
        has_quality = self._has_column('samples', 'quality')
        q_ok = "quality='live'" if has_quality else '1=1'
        q_brk = "continuity != 'continuous' OR quality != 'live'" if has_quality else "continuity != 'continuous'"
        sql = f'''
            SELECT
                CAST((received_at - ?) / ? AS INTEGER) AS b,
                MIN(received_at) AS t_min,
                MAX(received_at) AS t_max,
                AVG(received_at) AS t_avg,
                MIN(CASE WHEN temp_valid=1 AND {q_ok} THEN temperature END) AS temp_min,
                MAX(CASE WHEN temp_valid=1 AND {q_ok} THEN temperature END) AS temp_max,
                AVG(CASE WHEN temp_valid=1 AND {q_ok} THEN temperature END) AS temp_avg,
                MIN(CASE WHEN adc_valid=1 AND {q_ok} THEN adc_raw END) AS adc_min,
                MAX(CASE WHEN adc_valid=1 AND {q_ok} THEN adc_raw END) AS adc_max,
                AVG(CASE WHEN adc_valid=1 AND {q_ok} THEN adc_raw END) AS adc_avg,
                COUNT(*) AS cnt,
                SUM(CASE WHEN {q_brk} THEN 1 ELSE 0 END) AS breaks,
                MAX(id) AS last_id
            FROM samples
            WHERE received_at BETWEEN ? AND ?
            GROUP BY b
            ORDER BY b
        '''
        buckets = self.db.execute(sql, (start, bucket_sec, start, end)).fetchall()
        # Fetch threshold configs for bucket representative rows.
        last_ids = [r['last_id'] for r in buckets if r['last_id'] is not None]
        cfg_map: dict[int, tuple[int, int]] = {}
        for i in range(0, len(last_ids), 500):
            chunk = last_ids[i:i + 500]
            qmarks = ','.join('?' for _ in chunk)
            for rid, pjson in self.db.execute(f'SELECT id, payload_json FROM samples WHERE id IN ({qmarks})', chunk):
                cfg = json.loads(pjson)
                dry = cfg['dry_limit'] if cfg['high_dry'] else 255 - cfg['dry_limit']
                wet = cfg['wet_limit'] if cfg['high_dry'] else 255 - cfg['wet_limit']
                cfg_map[rid] = (dry, wet)

        data = {'time': [], 'temperature': [], 'adc': [], 'dry': [], 'wet': [],
                'aggregated': True, 'row_count': count, 'bucket_seconds': bucket_sec}
        prev_t_max = None
        for r in buckets:
            t_min, t_max, t_avg = r['t_min'], r['t_max'], r['t_avg']
            gap_break = prev_t_max is not None and (t_min - prev_t_max > max(3.5, bucket_sec * 1.5) or r['breaks'] > 0)
            if gap_break:
                data['time'].append(t_min)
                for k in ('temperature', 'adc', 'dry', 'wet'):
                    data[k].append(float('nan'))
            dry, wet = cfg_map.get(r['last_id'], (float('nan'), float('nan')))
            # Emit min & max extrema within bucket to preserve spikes/drops!
            points = []
            if r['temp_min'] is not None or r['adc_min'] is not None:
                if r['temp_min'] != r['temp_max'] or r['adc_min'] != r['adc_max']:
                    points.append((t_min, r['temp_min'], r['adc_min']))
                    points.append((t_max, r['temp_max'], r['adc_max']))
                else:
                    points.append((t_avg, r['temp_avg'], r['adc_avg']))
            else:
                points.append((t_avg, None, None))
            for ts, tv, av in points:
                data['time'].append(ts)
                data['temperature'].append(float(tv) if tv is not None else float('nan'))
                data['adc'].append(float(av) if av is not None else float('nan'))
                data['dry'].append(dry)
                data['wet'].append(wet)
            prev_t_max = t_max
        return data

    def events(self, start: float, end: float, limit: int = 500) -> list[dict]:
        rows, _, _ = self.events_page(start, end, limit=limit)
        return rows

    def events_page(
        self,
        start: float,
        end: float,
        limit: int = 500,
        before_id: int | None = None,
    ) -> tuple[list[dict], int, bool]:
        if self.db is None:
            return [], 0, False
        total = int(self.db.execute(
            'SELECT COUNT(*) FROM events WHERE at BETWEEN ? AND ?', (start, end)
        ).fetchone()[0])
        if before_id is not None:
            rows = self.db.execute(
                'SELECT * FROM events WHERE at BETWEEN ? AND ? AND id < ? ORDER BY id DESC LIMIT ?',
                (start, end, before_id, limit + 1),
            ).fetchall()
        else:
            rows = self.db.execute(
                'SELECT * FROM events WHERE at BETWEEN ? AND ? ORDER BY id DESC LIMIT ?',
                (start, end, limit + 1),
            ).fetchall()
        has_more = len(rows) > limit
        return [dict(r) for r in rows[:limit]], total, has_more

    def watering(self, start: float = 0, end: float = 1e20, limit: int = 1000) -> list[dict]:
        rows, _, _ = self.watering_page(start, end, limit=limit)
        return rows

    def watering_page(
        self,
        start: float = 0,
        end: float = 1e20,
        limit: int = 200,
        before_id: int | None = None,
    ) -> tuple[list[dict], int, bool]:
        """Stable keyset-paginated watering query with explicit total & truncation flag (O-09, O-NEW-07)."""
        if self.db is None:
            return [], 0, False
        has_seen = self._has_column('watering', 'first_seen_at')
        has_status = self._has_column('watering', 'status')
        anchor_expr = (
            'COALESCE(w.start_observed_at, w.first_seen_at, w.end_observed_at, s.started_at)'
            if has_seen else
            'COALESCE(w.start_observed_at, w.end_observed_at, s.started_at)'
        )
        open_expr = "w.status='open'" if has_status else '(w.complete=0 AND w.end_observed_at IS NULL)'
        now = time.time()
        where = (
            f'({anchor_expr} BETWEEN ? AND ? '
            f'OR w.end_observed_at BETWEEN ? AND ? '
            f'OR (COALESCE(w.start_observed_at, {anchor_expr}) < ? '
            f'AND (w.end_observed_at >= ? OR ({open_expr} AND ? <= ?))))'
        )
        params = [start, end, start, end, start, start, start, now]
        total = int(self.db.execute(
            f'SELECT COUNT(*) FROM watering w JOIN sessions s ON s.id=w.session_id WHERE {where}',
            params,
        ).fetchone()[0])
        query_params = list(params)
        keyset = ''
        if before_id is not None:
            keyset = ' AND w.id < ?'
            query_params.append(before_id)
        query_params.append(limit + 1)
        rows = self.db.execute(
            f'SELECT w.* FROM watering w JOIN sessions s ON s.id=w.session_id '
            f'WHERE {where}{keyset} ORDER BY w.id DESC LIMIT ?',
            query_params,
        ).fetchall()
        has_more = len(rows) > limit
        return [dict(r) for r in rows[:limit]], total, has_more

    def export_csv(
        self,
        destination: str | Path,
        start: float,
        end: float,
        kind: str = 'samples',
        cancel_event: threading.Event | None = None,
        profile_name: str = '',
    ) -> int:
        """Atomic streaming CSV export via same-directory temp file + flush + fsync + os.replace (O-10)."""
        if kind not in ('samples', 'watering', 'events', 'comm_logs'):
            raise ValueError(f'不支持的导出类型：{kind}')
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.parent / f'.{dest.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp'
        profile_label = profile_name or self.profile_name or ('演示数据' if self.source == 'demo' else '默认设备')
        count = 0
        try:
            if self.db is None:
                rows_iter = iter(())
                columns = ['product', 'profile', 'source']
                time_cols: set[str] = set()
            elif kind == 'samples':
                cursor = self.db.execute(
                    'SELECT * FROM samples WHERE received_at BETWEEN ? AND ? ORDER BY received_at,id',
                    (start, end),
                )
                columns = [c[0] for c in cursor.description]
                rows_iter = cursor
                time_cols = {'received_at'}
            elif kind == 'watering':
                rows, _, _ = self.watering_page(start, end, limit=1_000_000)
                columns = list(rows[0].keys()) if rows else [
                    'id', 'session_id', 'kind', 'start_observed_at', 'end_observed_at',
                    'observed_seconds', 'observed_mono_seconds', 'temperature', 'adc_raw',
                    'complete', 'status', 'time_quality', 'notes',
                ]
                rows_iter = iter(rows)
                time_cols = {'start_observed_at', 'end_observed_at', 'first_seen_at', 'updated_at'}
            elif kind == 'events':
                cursor = self.db.execute(
                    'SELECT * FROM events WHERE at BETWEEN ? AND ? ORDER BY at,id',
                    (start, end),
                )
                columns = [c[0] for c in cursor.description]
                rows_iter = cursor
                time_cols = {'at'}
            else:  # comm_logs
                cursor = self.db.execute(
                    "SELECT * FROM events WHERE kind='communication' AND at BETWEEN ? AND ? ORDER BY at,id",
                    (start, end),
                )
                columns = [c[0] for c in cursor.description]
                rows_iter = cursor
                time_cols = {'at'}

            header = ['product', 'profile']
            if 'source' not in columns:
                header.append('source')
            header.extend(f'{c}_utc' if c in time_cols else c for c in columns)
            time_indexes = {idx for idx, c in enumerate(columns) if c in time_cols}

            with tmp.open('w', encoding='utf-8-sig', newline='') as handle:
                writer = csv.writer(handle)
                writer.writerow(header)
                for row in rows_iter:
                    if cancel_event is not None and cancel_event.is_set():
                        raise InterruptedError('导出已取消')
                    vals = [row[c] for c in columns]
                    for idx in time_indexes:
                        vals[idx] = utc_text(vals[idx])
                    prefix = ['office', profile_label]
                    if 'source' not in columns:
                        prefix.append(self.source)
                    writer.writerow(prefix + vals)
                    count += 1
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, dest)
            return count
        except Exception:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise

    def integrity_check(self) -> tuple[bool, list[str]]:
        if self.db is None:
            return True, ['ok (database not yet created)']
        rows = [r[0] for r in self.db.execute('PRAGMA integrity_check').fetchall()]
        return rows == ['ok'], rows

    def storage_stats(self) -> dict:
        size_bytes = self.path.stat().st_size if self.path.exists() else 0
        if self.db is None:
            return {'size_bytes': size_bytes, 'samples': 0, 'raw_frames': 0, 'watering': 0, 'events': 0, 'minute_aggregates': 0}
        counts = {}
        for tbl in ('samples', 'raw_frames', 'watering', 'events', 'minute_aggregates'):
            try:
                counts[tbl] = int(self.db.execute(f'SELECT COUNT(*) FROM {tbl}').fetchone()[0])
            except sqlite3.OperationalError:
                counts[tbl] = 0
        counts['size_bytes'] = size_bytes
        return counts

    def build_minute_aggregates(self, before_utc: float | None = None) -> int:
        """Roll up raw samples into permanent minute-level summaries preserving min/max/avg/param changes (C-01)."""
        assert self.db is not None and not self.read_only
        cutoff = time.time() if before_utc is None else before_utc
        rows = self.db.execute(
            '''
            SELECT
                CAST(received_at / 60 AS INTEGER) * 60 AS m_epoch,
                source,
                COUNT(*) AS cnt,
                SUM(CASE WHEN temp_valid=1 THEN 1 ELSE 0 END) AS vt,
                AVG(CASE WHEN temp_valid=1 THEN temperature END) AS t_avg,
                MIN(CASE WHEN temp_valid=1 THEN temperature END) AS t_min,
                MAX(CASE WHEN temp_valid=1 THEN temperature END) AS t_max,
                SUM(CASE WHEN adc_valid=1 THEN 1 ELSE 0 END) AS va,
                AVG(CASE WHEN adc_valid=1 THEN adc_raw END) AS a_avg,
                MIN(CASE WHEN adc_valid=1 THEN adc_raw END) AS a_min,
                MAX(CASE WHEN adc_valid=1 THEN adc_raw END) AS a_max,
                SUM(CASE WHEN temp_valid=0 OR adc_valid=0 THEN 1 ELSE 0 END) AS inv,
                MAX(0, COUNT(DISTINCT json_extract(payload_json, '$.dry_limit') || ':' || json_extract(payload_json, '$.wet_limit') || ':' || json_extract(payload_json, '$.high_dry')) - 1) AS pchanges,
                MAX(id) AS last_id
            FROM samples
            WHERE received_at < ?
            GROUP BY m_epoch
            ''',
            (cutoff,),
        ).fetchall()
        inserted = 0
        for r in rows:
            pjson = self.db.execute('SELECT payload_json FROM samples WHERE id=?', (r['last_id'],)).fetchone()[0]
            cfg = json.loads(pjson)
            self.db.execute(
                '''
                INSERT OR REPLACE INTO minute_aggregates(
                    minute_epoch, source, sample_count, valid_temp_count,
                    temp_avg, temp_min, temp_max, valid_adc_count, adc_avg, adc_min, adc_max,
                    invalid_count, param_changes, dry_limit, wet_limit, high_dry
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ''',
                (
                    r['m_epoch'], r['source'], r['cnt'], r['vt'],
                    r['t_avg'], r['t_min'], r['t_max'],
                    r['va'], r['a_avg'], r['a_min'], r['a_max'],
                    r['inv'], int(r['pchanges'] or 0), cfg['dry_limit'], cfg['wet_limit'], cfg['high_dry'],
                ),
            )
            inserted += 1
        self.db.commit()
        self._dirty = 0
        return inserted

    def preview_retention(self, sample_days: int | None, frame_days: int | None, now: float | None = None) -> dict:
        """Preview exact row counts affected before any user-confirmed retention prune (C-01)."""
        now = time.time() if now is None else now
        res = {'samples_to_prune': 0, 'raw_frames_to_prune': 0, 'watering_preserved': 0, 'events_preserved': 0}
        if self.db is None:
            return res
        if sample_days is not None and sample_days > 0:
            cutoff = now - sample_days * 86400
            res['samples_to_prune'] = int(self.db.execute(
                'SELECT COUNT(*) FROM samples WHERE received_at < ?', (cutoff,)
            ).fetchone()[0])
        if frame_days is not None and frame_days > 0:
            cutoff = now - frame_days * 86400
            res['raw_frames_to_prune'] = int(self.db.execute(
                'SELECT COUNT(*) FROM raw_frames WHERE received_at < ?', (cutoff,)
            ).fetchone()[0])
        res['watering_preserved'] = int(self.db.execute('SELECT COUNT(*) FROM watering').fetchone()[0])
        res['events_preserved'] = int(self.db.execute('SELECT COUNT(*) FROM events').fetchone()[0])
        return res

    def backup_to(self, destination: str | Path) -> Path:
        """Create a consistent SQLite online backup + integrity check (C-01)."""
        assert self.db is not None
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + '.bak.tmp')
        try:
            self.flush()
            target = sqlite3.connect(tmp)
            try:
                self.db.backup(target)
                check = [r[0] for r in target.execute('PRAGMA integrity_check').fetchall()]
                if check != ['ok']:
                    raise RuntimeError(f'备份完整性校验失败：{check}')
            finally:
                target.close()
            os.replace(tmp, dest)
            return dest
        except Exception:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise

    def prune_with_backup(
        self,
        backup_path: str | Path,
        sample_days: int | None,
        frame_days: int | None,
        now: float | None = None,
    ) -> dict:
        """Backup + verify + roll up minute aggregates + prune old raw rows (NEVER deletes watering/events) (C-01)."""
        assert self.db is not None and not self.read_only
        now = time.time() if now is None else now
        # Mandatory verified backup BEFORE any deletion!
        verified_backup = self.backup_to(backup_path)
        deleted_samples = 0
        deleted_frames = 0
        agg_minutes = 0
        if sample_days is not None and sample_days > 0:
            cutoff = now - sample_days * 86400
            agg_minutes = self.build_minute_aggregates(before_utc=cutoff)
            cur = self.db.execute('DELETE FROM samples WHERE received_at < ?', (cutoff,))
            deleted_samples = cur.rowcount
        if frame_days is not None and frame_days > 0:
            cutoff = now - frame_days * 86400
            cur = self.db.execute('DELETE FROM raw_frames WHERE received_at < ?', (cutoff,))
            deleted_frames = cur.rowcount
        self.db.commit()
        self._dirty = 0
        self.db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        ok, details = self.integrity_check()
        if not ok:
            raise RuntimeError(f'归档清理后数据库完整性检查失败：{details}')
        return {
            'backup': str(verified_backup),
            'aggregated_minutes': agg_minutes,
            'deleted_samples': deleted_samples,
            'deleted_raw_frames': deleted_frames,
            'integrity_ok': ok,
        }

    def close(self) -> None:
        if self.db is None:
            return
        try:
            self.flush()
        finally:
            try:
                self.db.close()
            finally:
                self.db = None
