"""Accelerated DEMO ingestion/storage pressure; explicitly not a real-time soak."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import random
import sys
import time
import tracemalloc
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from charts.series import query_series
from database.store import Store
from protocol.frame import Parameters, Progress, Status, StreamParser, encode
from services.monitor import Monitor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=20000)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / ("pressure_" + uuid.uuid4().hex[:10] + ".sqlite3")
    store = Store(path, "pressure-demo", demo=True)
    monitor, stream = Monitor(store), StreamParser(demo=True)
    rng, seq = random.Random(524), 0
    anchor = time.time() - args.samples
    start = time.perf_counter()
    tracemalloc.start()
    for i in range(args.samples):
        tick = i * 100
        records = [Status(uptime=tick, temp_raw=400 + i % 8), Progress(uptime=tick)]
        if i % 10 == 0:
            records.insert(0, Parameters(uptime=tick))
        wire = b""
        for record in records:
            wire += encode(record, seq, demo=True)
            seq = (seq + 1) & 255
        # Random half/sticky boundaries, preserving one simulated second per group.
        cut = rng.randrange(len(wire) + 1)
        for fragment in (wire[:cut], wire[cut:]):
            for packet in stream.feed(fragment):
                monitor.ingest(packet, mono=float(i), utc=anchor + i, batch_id=str(i))
        if i % 100 == 99:
            store.flush()
        if (i + 1) % 5000 == 0:
            print(f"DEMO pressure {i + 1}/{args.samples}", flush=True)
    store.flush()
    samples = store.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
    frames = store.db.execute("SELECT COUNT(*) FROM wire_frames").fetchone()[0]
    assert samples == args.samples and frames == args.samples * 2 + (args.samples + 9) // 10
    assert not stream.stats.crc_errors and not stream.stats.sequence_gaps
    query_start = time.perf_counter()
    series = query_series(store.db, anchor, anchor + args.samples, maximum=2400)
    query_seconds = time.perf_counter() - query_start
    assert len(series.x) <= 2400
    export = args.output / "pressure_export.csv"
    exported = store.export_csv(export)
    assert exported == args.samples
    plan = [tuple(row) for row in store.db.execute("EXPLAIN QUERY PLAN SELECT id FROM samples WHERE utc>=? AND utc<=? ORDER BY id DESC LIMIT 101", (anchor, anchor + args.samples))]
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    store.close()
    reopened = Store(path, "pressure-demo", demo=True, read_only=True)
    assert reopened.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0] == args.samples
    reopened.close()
    report = {"passed": True, "source": "DEMO generated safe normal states", "accelerated": True,
              "simulated_seconds": args.samples, "real_elapsed_seconds": time.perf_counter() - start,
              "samples": samples, "frames": frames, "parser_statistics": asdict(stream.stats),
              "plot_points": len(series.x), "plot_query_seconds_with_tracemalloc": query_seconds,
              "python_tracemalloc_peak_bytes": peak, "database_bytes_after_close": path.stat().st_size,
              "csv_rows": exported, "csv_bytes": export.stat().st_size, "query_plan": plan,
              "hardware_verified": False, "note": "Not a multi-hour wall-clock or real Bluetooth soak test."}
    (args.output / "PRESSURE_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
