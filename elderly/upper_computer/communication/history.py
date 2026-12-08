"""Finite background history/CSV jobs, scoped by the requesting UI (E-05, E-NEW-08)."""
import threading
import time

from PySide6.QtCore import QThread, Signal

from charts.series import query_series
from database.store import Store

# Significant care/fault event codes for home summary and chart markers (excludes menu/key noise).
SIGNIFICANT_EVENT_CODES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 19, 20, 21, 23)


def _compute_today_stats(db, today: float, now: float) -> dict:
    """Compute honest, multi-dimensional today monitoring stats (E-05)."""
    complete_watering = int(
        db.execute(
            "SELECT COUNT(*) FROM watering WHERE complete=1 AND pulse_seconds BETWEEN 1 AND 5 "
            "AND COALESCE(end_utc, start_utc)>=? AND COALESCE(start_utc, end_utc)<=?",
            (today, now),
        ).fetchone()[0]
    )
    incomplete_watering = int(
        db.execute(
            "SELECT COUNT(*) FROM watering WHERE complete=0 "
            "AND COALESCE(end_utc, start_utc)>=? AND COALESCE(start_utc, end_utc)<=?",
            (today, now),
        ).fetchone()[0]
    )
    starts_received = int(
        db.execute(
            "SELECT COUNT(*) FROM events WHERE code=1 AND utc>=? AND utc<=?",
            (today, now),
        ).fetchone()[0]
    )
    seg_rows = db.execute(
        "SELECT segment, MIN(utc) AS a, MAX(utc) AS b, COUNT(*) AS n "
        "FROM samples WHERE utc>=? AND utc<=? AND quality='live' GROUP BY segment",
        (today, now),
    ).fetchall()
    monitored_seconds = 0.0
    today_samples = 0
    for row in seg_rows:
        today_samples += int(row["n"])
        span = float(row["b"] - row["a"]) if row["a"] is not None and row["b"] is not None else 0.0
        monitored_seconds += max(float(row["n"]), span) if span >= 0 else float(row["n"])
    today_gaps = max(0, len(seg_rows) - 1)
    return {
        "complete_watering": complete_watering,
        "starts_received": starts_received,
        "incomplete_watering": incomplete_watering,
        "today_samples": today_samples,
        "today_monitored_seconds": int(round(monitored_seconds)),
        "today_gaps": today_gaps,
    }


class HistoryJob(QThread):
    ready = Signal(object, object)
    failure = Signal(object, str)

    def __init__(
        self,
        path,
        profile_id,
        demo,
        scope,
        *,
        start,
        end,
        kind="all",
        before=None,
        anchor=None,
        destination=None,
        table="samples",
        today_start=None,
    ):
        super().__init__()
        self.path, self.profile_id, self.demo, self.scope = path, profile_id, demo, scope
        self.start_at, self.end_at, self.kind = start, end, kind
        self.before, self.anchor = before, anchor
        self.destination, self.table, self.today_start = destination, table, today_start
        self.stop_event = threading.Event()

    def request_stop(self):
        self.stop_event.set()

    def run(self):
        store = None
        try:
            if not self.path.exists():
                self.ready.emit(self.scope, {"export_empty": True} if self.destination else {"empty": True})
                return
            store = Store(self.path, self.profile_id, demo=self.demo, read_only=True)
            store.db.set_progress_handler(lambda: int(self.stop_event.is_set()), 1000)
            store.db.execute("BEGIN")
            if self.destination:
                result = {
                    "exported": store.export_csv(
                        self.destination,
                        table=self.table,
                        start=self.start_at,
                        end=self.end_at,
                        cancelled=self.stop_event.is_set,
                    ),
                    "destination": str(self.destination),
                }
            else:
                kwargs = dict(start=self.start_at, end=self.end_at)
                if self.kind in ("watering", "reminders"):
                    page = getattr(store, self.kind)(**kwargs, before=self.before, anchor=self.anchor)
                    try:
                        unclosed = [r[0] for r in store.db.execute("SELECT id FROM sessions WHERE status='active'").fetchall()]
                    except Exception:
                        unclosed = []
                    result = {self.kind: page, "page_only": True, "unclosed_sessions": unclosed}
                else:
                    codes_sql = ",".join(str(c) for c in SIGNIFICANT_EVENT_CODES)
                    chart_events = [
                        dict(r)
                        for r in store.db.execute(
                            f"SELECT * FROM events WHERE utc>=? AND utc<=? AND code IN ({codes_sql}) "
                            "ORDER BY id DESC LIMIT 100",
                            (self.start_at, self.end_at),
                        )
                    ]
                    result = {
                        "watering": store.watering(**kwargs),
                        "reminders": store.reminders(**kwargs),
                        "events": store.events(**kwargs, limit=100),
                        "chart_events": chart_events,
                        "series": query_series(store.db, self.start_at, self.end_at),
                    }
                    today = self.today_start if self.today_start is not None else self.start_at
                    now = time.time()
                    stats = _compute_today_stats(store.db, today, now)
                    result["today_stats"] = stats
                    result["today_count"] = stats["complete_watering"]
                    # Prioritize significant care/fault events over menu/key noise for HomePage latest event.
                    sig_today = [
                        dict(r)
                        for r in store.db.execute(
                            f"SELECT * FROM events WHERE utc>=? AND utc<=? AND code IN ({codes_sql}) "
                            "ORDER BY id DESC LIMIT 1",
                            (today, now),
                        )
                    ]
                    result["latest_today"] = sig_today or store.events(start=today, end=now, limit=1).rows
                    result["coverage"] = tuple(
                        store.db.execute("SELECT MIN(utc),MAX(utc),COUNT(*) FROM samples").fetchone()
                    )
                    try:
                        result["unclosed_sessions"] = [
                            r[0] for r in store.db.execute("SELECT id FROM sessions WHERE status='active'").fetchall()
                        ]
                    except Exception:
                        result["unclosed_sessions"] = []
            if not self.stop_event.is_set():
                self.ready.emit(self.scope, result)
        except Exception as error:
            if not self.stop_event.is_set():
                self.failure.emit(self.scope, f"历史查询或导出失败：{error}")
        finally:
            if store:
                store.close()
