"""Elderly CareBloom SQLite persistence: session lifecycle, crash recovery, reminder lifecycle, retention & backup (E-01, E-02, E-04, E-11, C-01)."""
from dataclasses import asdict, dataclass
import csv
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import uuid


@dataclass(frozen=True)
class Page:
    rows: list[dict]
    has_more: bool
    cursor: int | None
    anchor: int


def _ensure_column(db: sqlite3.Connection, table: str, column: str, definition: str) -> bool:
    cols = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
    if column not in cols:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        return True
    return False


class Store:
    def __init__(self, path, profile_id, *, demo=False, read_only=False):
        self.path, self.profile_id, self.demo = Path(path), profile_id, demo
        self.read_only = read_only
        self.session = uuid.uuid4().hex
        self.db = None
        if not read_only:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = (
            sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
            if read_only else sqlite3.connect(self.path, timeout=3)
        )
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=3000")
            if read_only:
                conn.execute("PRAGMA query_only=ON")
            expected = {
                "product": "2", "protocol": "1", "profile_id": profile_id,
                "source": "demo" if demo else "device",
            }
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            existing = dict(conn.execute("SELECT key,value FROM meta")) if "meta" in tables else {}
            if (tables and not existing) or (
                existing and (
                    any(existing.get(k) != v for k, v in expected.items())
                    or existing.get("schema") not in {"1", "2", "3"}
                )
            ):
                raise ValueError("数据库来源、产品、格式或设备档案不匹配，已拒绝混用")
            if read_only and (not existing or existing.get("schema") not in {"2", "3"}):
                raise ValueError("历史库需要由正常启动的写入服务进行格式升级")
            if not read_only:
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=FULL")
                self._init_and_migrate(conn)
                if not existing:
                    conn.executemany("INSERT INTO meta VALUES(?,?)", expected.items())
                conn.commit()
            self.db = conn
        except Exception:
            try:
                conn.close()
            finally:
                self.db = None
            raise

    def _init_and_migrate(self, conn: sqlite3.Connection):
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(
                id TEXT PRIMARY KEY, started_utc REAL NOT NULL, ended_utc REAL,
                status TEXT NOT NULL DEFAULT 'active', recovered_utc REAL);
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
            CREATE TABLE IF NOT EXISTS minute_aggregates(
                minute_epoch INTEGER PRIMARY KEY, source TEXT NOT NULL,
                sample_count INTEGER NOT NULL, valid_temp_count INTEGER NOT NULL,
                temp_avg REAL, temp_min REAL, temp_max REAL,
                valid_adc_count INTEGER NOT NULL, adc_avg REAL, adc_min INTEGER, adc_max INTEGER,
                invalid_count INTEGER NOT NULL);
        """)
        _ensure_column(conn, "watering", "pulse_seconds", "INTEGER")
        # E-02 reminder lifecycle columns.
        added_first = _ensure_column(conn, "reminders", "first_seen_utc", "REAL")
        _ensure_column(conn, "reminders", "last_confirmed_utc", "REAL")
        _ensure_column(conn, "reminders", "cleared_utc", "REAL")
        _ensure_column(conn, "reminders", "source", "TEXT NOT NULL DEFAULT 'device_status'")
        _ensure_column(conn, "reminders", "gap_count", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "reminders", "first_evidence", "TEXT")
        _ensure_column(conn, "reminders", "clear_evidence", "TEXT")
        if added_first:
            conn.execute(
                "UPDATE reminders SET first_seen_utc=started_utc, last_confirmed_utc=updated_utc, "
                "cleared_utc=ended_utc WHERE first_seen_utc IS NULL"
            )
        conn.execute("CREATE INDEX IF NOT EXISTS reminder_first ON reminders(first_seen_utc,id)")
        conn.execute("CREATE INDEX IF NOT EXISTS watering_end ON watering(end_utc,id)")
        conn.execute("INSERT INTO meta(key,value) VALUES('schema','3') ON CONFLICT(key) DO UPDATE SET value='3'")

    def start_session(self, utc=None):
        """Register monitoring session start and recover any unclosed state from previous abrupt exit (E-01)."""
        if self.read_only or self.db is None:
            return {"recovered_sessions": 0, "recovered_reminders": 0, "recovered_watering": 0}
        now = time.time() if utc is None else utc
        summary = self.recover_abrupt_exit(now)
        self.db.execute(
            "INSERT OR REPLACE INTO sessions(id, started_utc, ended_utc, status) VALUES(?,?,NULL,'active')",
            (self.session, now),
        )
        self.flush()
        return summary

    def recover_abrupt_exit(self, utc=None):
        """Called ONLY by write-lock holder: mark prior crash-stranded active reminders unknown & open watering incomplete."""
        if self.read_only or self.db is None:
            return {"recovered_sessions": 0, "recovered_reminders": 0, "recovered_watering": 0}
        now = time.time() if utc is None else utc
        cur_s = self.db.execute(
            "UPDATE sessions SET status='recovered', ended_utc=COALESCE(ended_utc, ?), recovered_utc=? "
            "WHERE status='active' AND id!=?",
            (now, now, self.session),
        )
        # Crash-stranded active=1 reminders become active=-1 (unknown / pending re-confirmation).
        cur_r = self.db.execute(
            "UPDATE reminders SET active=-1, gap_count=gap_count+1, "
            "explanation=explanation || '（上次监测异常中断，当前状态待重新确认）' "
            "WHERE active=1 AND session!=?",
            (self.session,),
        )
        # Crash-stranded open watering (start exists, no end_event, complete=0) never fabricates end_utc!
        cur_w = self.db.execute(
            "UPDATE watering SET reason='上次监测异常退出，缺少结束事件（记录不完整）' "
            "WHERE complete=0 AND end_event IS NULL AND start_event IS NOT NULL AND session!=? "
            "AND reason='尚未收到确认的结束事件'",
            (self.session,),
        )
        return {
            "recovered_sessions": cur_s.rowcount,
            "recovered_reminders": cur_r.rowcount,
            "recovered_watering": cur_w.rowcount,
        }

    def end_session(self, clean=True, utc=None):
        if self.read_only or self.db is None:
            return
        now = time.time() if utc is None else utc
        self.db.execute(
            "UPDATE sessions SET ended_utc=?, status=? WHERE id=?",
            (now, "clean_end" if clean else "abrupt_end", self.session),
        )
        self.flush()

    def flush(self):
        if not self.read_only and self.db is not None:
            self.db.commit()

    def close(self):
        if self.db is None:
            return
        try:
            self.flush()
        finally:
            try:
                self.db.close()
            finally:
                self.db = None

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

    def end_watering(self, water_id, e=None, *, utc=None, event_id=None, complete=False, reason="记录不完整", segment=None):
        if water_id is None:
            self.db.execute("""INSERT INTO watering(session,segment,end_utc,end_tick,complete,source,stop_code,reason,end_event)
                VALUES(?,?,?,?,0,?,?,?,?)""", (self.session, segment, utc, e.uptime if e else None,
                    e.source if e else 3, e.code if e else None, reason, event_id))
            return
        row = self.db.execute("SELECT start_tick,pulse_seconds FROM watering WHERE id=?", (water_id,)).fetchone()
        duration = ((e.uptime - row[0]) & 0xFFFFFFFF) / 100 if complete and e else None
        if duration is not None and (not row[1] or not 1 <= row[1] <= 5 or duration > row[1] + .01):
            complete, duration, reason = False, None, "设备事件间隔超出单次上限，不能可靠配对"
        self.db.execute("UPDATE watering SET end_utc=?,end_tick=?,duration=?,complete=?,stop_code=?,reason=?,end_event=? WHERE id=?",
                        (utc if e else None, e.uptime if e else None, duration, int(complete), e.code if e else None, reason, event_id, water_id))

    def reminder(
        self,
        key,
        title,
        explanation,
        action,
        utc,
        *,
        active=1,
        source="device_status",
        evidence="",
        discrete=False,
    ):
        """Lifecycle-aware reminder store (E-02, E-NEW-05): preserves first_seen_utc, avoids 1Hz redundant writes."""
        if discrete:
            # Discrete communication/system notices (pc_clock, event_loss, restart) are recorded once per occurrence
            # without overwriting earlier occurrences or staying stuck forever as active=-1!
            self.db.execute(
                "INSERT INTO reminders(session,key,title,explanation,action,started_utc,updated_utc,ended_utc,"
                "active,first_seen_utc,last_confirmed_utc,cleared_utc,source,gap_count,first_evidence,clear_evidence) "
                "VALUES(?,?,?,?,?,?,?,?,0,?,?,?,?,0,?,?)",
                (self.session, key, title, explanation, action, utc, utc, utc, utc, utc, utc, source, evidence, evidence),
            )
            return
        old = self.db.execute(
            "SELECT id, title, explanation, action, active, last_confirmed_utc, updated_utc "
            "FROM reminders WHERE key=? AND active!=0 ORDER BY id DESC LIMIT 1",
            (key,),
        ).fetchone()
        if old:
            # E-02: Avoid redundant 1Hz SQLite writes if identical ongoing alert was confirmed <60s ago!
            if (
                active == 1
                and old["active"] == 1
                and old["title"] == title
                and old["explanation"] == explanation
                and old["action"] == action
                and old["last_confirmed_utc"] is not None
                and abs(utc - old["last_confirmed_utc"]) < 60.0
            ):
                return
            cleared_utc = utc if active == 0 else None
            clear_ev = evidence if active == 0 else None
            self.db.execute(
                "UPDATE reminders SET title=?,explanation=?,action=?,updated_utc=?,last_confirmed_utc=?,"
                "ended_utc=?,cleared_utc=?,active=?,source=?,clear_evidence=COALESCE(?,clear_evidence) WHERE id=?",
                (title, explanation, action, utc, utc, cleared_utc, cleared_utc, active, source, clear_ev, old["id"]),
            )
        elif active != 0:
            self.db.execute(
                "INSERT INTO reminders(session,key,title,explanation,action,started_utc,updated_utc,ended_utc,"
                "active,first_seen_utc,last_confirmed_utc,cleared_utc,source,gap_count,first_evidence) "
                "VALUES(?,?,?,?,?,?,?,NULL,?,?,?,NULL,?,0,?)",
                (self.session, key, title, explanation, action, utc, utc, active, utc, utc, source, evidence),
            )

    def unknown_reminders(self, utc):
        self.db.execute(
            "UPDATE reminders SET active=-1, updated_utc=?, gap_count=gap_count+1 WHERE active=1",
            (utc,),
        )

    def _has_column(self, table: str, column: str) -> bool:
        return column in {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}

    def _page(self, table, *, limit=100, before=None, anchor=None, start=None, end=None):
        if table not in {"samples", "events", "watering", "reminders"}:
            raise ValueError("无效历史类型")
        limit = max(1, min(int(limit), 1000))
        anchor = anchor if anchor is not None else self.db.execute(f"SELECT COALESCE(MAX(id),0) FROM {table}").fetchone()[0]
        where, args = ["id<=?"], [anchor]
        if before is not None:
            where.append("id<?")
            args.append(before)
        if table == "reminders":
            # E-02: Overlap query so multi-day / cross-midnight reminders are found on start date AND active dates!
            has_first = self._has_column("reminders", "first_seen_utc")
            s_expr = "COALESCE(first_seen_utc, started_utc)" if has_first else "started_utc"
            e_expr = "COALESCE(cleared_utc, ended_utc, last_confirmed_utc, updated_utc)" if has_first else "COALESCE(ended_utc, updated_utc)"
            if start is not None:
                where.append(f"{e_expr}>=?")
                args.append(start)
            if end is not None:
                where.append(f"{s_expr}<=?")
                args.append(end)
        elif table == "watering":
            # Support cross-midnight watering (started before start, ended inside [start, end]) and orphan stops!
            if start is not None:
                where.append("COALESCE(end_utc, start_utc)>=?")
                args.append(start)
            if end is not None:
                where.append("COALESCE(start_utc, end_utc)<=?")
                args.append(end)
        else:
            for value, operator in ((start, ">="), (end, "<=")):
                if value is not None:
                    where.append(f"utc{operator}?")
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
        clauses, args = [], []
        if table == "reminders":
            has_first = self._has_column("reminders", "first_seen_utc")
            s_expr = "COALESCE(first_seen_utc, started_utc)" if has_first else "started_utc"
            e_expr = "COALESCE(cleared_utc, ended_utc, last_confirmed_utc, updated_utc)" if has_first else "COALESCE(ended_utc, updated_utc)"
            if start is not None:
                clauses.append(f"{e_expr}>=?"); args.append(start)
            if end is not None:
                clauses.append(f"{s_expr}<=?"); args.append(end)
        elif table == "watering":
            if start is not None:
                clauses.append("COALESCE(end_utc, start_utc)>=?"); args.append(start)
            if end is not None:
                clauses.append("COALESCE(start_utc, end_utc)<=?"); args.append(end)
        else:
            for value, op in ((start, ">="), (end, "<=")):
                if value is not None:
                    clauses.append(f"utc{op}?"); args.append(value)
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

    # ---- C-01: Long-term retention, minute aggregation, online backup & integrity check ----
    def integrity_check(self) -> tuple[bool, list[str]]:
        if self.db is None:
            return True, ["ok"]
        rows = [r[0] for r in self.db.execute("PRAGMA integrity_check").fetchall()]
        return rows == ["ok"], rows

    def storage_stats(self) -> dict:
        size_bytes = self.path.stat().st_size if self.path.exists() else 0
        counts = {"size_bytes": size_bytes}
        for tbl in ("samples", "wire_frames", "watering", "reminders", "events", "minute_aggregates"):
            try:
                counts[tbl] = int(self.db.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            except sqlite3.OperationalError:
                counts[tbl] = 0
        return counts

    def build_minute_aggregates(self, before_utc: float | None = None) -> int:
        assert not self.read_only
        cutoff = time.time() if before_utc is None else before_utc
        rows = self.db.execute(
            """
            SELECT
                CAST(utc / 60 AS INTEGER) * 60 AS m_epoch,
                source,
                COUNT(*) AS cnt,
                SUM(CASE WHEN temp_ok=1 THEN 1 ELSE 0 END) AS vt,
                AVG(CASE WHEN temp_ok=1 THEN temperature END) AS t_avg,
                MIN(CASE WHEN temp_ok=1 THEN temperature END) AS t_min,
                MAX(CASE WHEN temp_ok=1 THEN temperature END) AS t_max,
                SUM(CASE WHEN soil_ok=1 THEN 1 ELSE 0 END) AS va,
                AVG(CASE WHEN soil_ok=1 THEN adc END) AS a_avg,
                MIN(CASE WHEN soil_ok=1 THEN adc END) AS a_min,
                MAX(CASE WHEN soil_ok=1 THEN adc END) AS a_max,
                SUM(CASE WHEN temp_ok=0 OR soil_ok=0 THEN 1 ELSE 0 END) AS inv
            FROM samples WHERE utc < ? GROUP BY m_epoch
            """,
            (cutoff,),
        ).fetchall()
        for r in rows:
            self.db.execute(
                """
                INSERT OR REPLACE INTO minute_aggregates(
                    minute_epoch, source, sample_count, valid_temp_count,
                    temp_avg, temp_min, temp_max, valid_adc_count, adc_avg, adc_min, adc_max, invalid_count
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (r["m_epoch"], r["source"], r["cnt"], r["vt"], r["t_avg"], r["t_min"], r["t_max"],
                 r["va"], r["a_avg"], r["a_min"], r["a_max"], r["inv"]),
            )
        self.flush()
        return len(rows)

    def preview_retention(self, sample_days: int | None, frame_days: int | None, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        res = {"samples_to_prune": 0, "wire_frames_to_prune": 0, "watering_preserved": 0, "reminders_preserved": 0}
        if sample_days and sample_days > 0:
            res["samples_to_prune"] = int(self.db.execute("SELECT COUNT(*) FROM samples WHERE utc < ?", (now - sample_days * 86400,)).fetchone()[0])
        if frame_days and frame_days > 0:
            res["wire_frames_to_prune"] = int(self.db.execute("SELECT COUNT(*) FROM wire_frames WHERE utc < ?", (now - frame_days * 86400,)).fetchone()[0])
        res["watering_preserved"] = int(self.db.execute("SELECT COUNT(*) FROM watering").fetchone()[0])
        res["reminders_preserved"] = int(self.db.execute("SELECT COUNT(*) FROM reminders").fetchone()[0])
        return res

    def backup_to(self, destination: str | Path) -> Path:
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".bak.tmp")
        try:
            self.flush()
            target = sqlite3.connect(tmp)
            try:
                self.db.backup(target)
                check = [r[0] for r in target.execute("PRAGMA integrity_check").fetchall()]
                if check != ["ok"]:
                    raise RuntimeError(f"备份完整性校验失败：{check}")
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

    def prune_with_backup(self, backup_path: str | Path, sample_days: int | None, frame_days: int | None, now: float | None = None) -> dict:
        assert not self.read_only
        now = time.time() if now is None else now
        verified = self.backup_to(backup_path)
        agg = deleted_s = deleted_w = 0
        if sample_days and sample_days > 0:
            cutoff = now - sample_days * 86400
            agg = self.build_minute_aggregates(before_utc=cutoff)
            deleted_s = self.db.execute("DELETE FROM samples WHERE utc < ?", (cutoff,)).rowcount
        if frame_days and frame_days > 0:
            cutoff = now - frame_days * 86400
            deleted_w = self.db.execute("DELETE FROM wire_frames WHERE utc < ?", (cutoff,)).rowcount
        self.flush()
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        ok, details = self.integrity_check()
        if not ok:
            raise RuntimeError(f"清理后完整性校验失败：{details}")
        return {
            "backup": str(verified),
            "aggregated_minutes": agg,
            "deleted_samples": deleted_s,
            "deleted_wire_frames": deleted_w,
            "integrity_ok": ok,
        }
