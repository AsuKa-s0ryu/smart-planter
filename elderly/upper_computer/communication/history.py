"""Finite background history/CSV jobs, scoped by the requesting UI."""
import threading
import time

from PySide6.QtCore import QThread, Signal

from charts.series import query_series
from database.store import Store


class HistoryJob(QThread):
    ready = Signal(object, object)
    failure = Signal(object, str)

    def __init__(self, path, profile_id, demo, scope, *, start, end, kind="all", before=None, anchor=None,
                 destination=None, table="samples", today_start=None):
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
                result = {"exported": store.export_csv(self.destination, table=self.table, start=self.start_at, end=self.end_at,
                                                       cancelled=self.stop_event.is_set),
                          "destination": str(self.destination)}
            else:
                kwargs = dict(start=self.start_at, end=self.end_at)
                if self.kind in ("watering", "reminders"):
                    page = getattr(store, self.kind)(**kwargs, before=self.before, anchor=self.anchor)
                    result = {self.kind: page, "page_only": True}
                else:
                    result = {"watering": store.watering(**kwargs), "reminders": store.reminders(**kwargs),
                              "events": store.events(**kwargs, limit=20),
                              "series": query_series(store.db, self.start_at, self.end_at)}
                    today = self.today_start if self.today_start is not None else self.start_at
                    now = time.time()
                    result["today_count"] = store.db.execute("SELECT COUNT(*) FROM watering WHERE complete=1 AND pulse_seconds BETWEEN 1 AND 5 AND start_utc>=? AND start_utc<=?", (today, now)).fetchone()[0]
                    result["latest_today"] = store.events(start=today, end=now, limit=1).rows
                    result["coverage"] = tuple(store.db.execute("SELECT MIN(utc),MAX(utc),COUNT(*) FROM samples").fetchone())
            if not self.stop_event.is_set():
                self.ready.emit(self.scope, result)
        except Exception as error:
            if not self.stop_event.is_set():
                self.failure.emit(self.scope, f"历史查询或导出失败：{error}")
        finally:
            if store:
                store.close()
