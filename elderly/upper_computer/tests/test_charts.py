import math

from charts.series import query_series
from database.store import Store
from protocol.frame import Status


def test_history_envelope_is_bounded_and_invalid_stays_missing(tmp_path):
    store = Store(tmp_path / "db.sqlite3", "a")
    for i in range(100_000):
        store.sample(Status(health=0, uptime=(i * 100) & 0xFFFFFFFF), seq=i & 255,
                     utc=1000 + i, mono=i, segment="a", quality="live")
    store.flush()
    series = query_series(store.db, 1000, 101000, maximum=1200)
    assert len(series.x) <= 1200
    assert all(math.isnan(v) for v in series.temperature)
    assert all(math.isnan(v) for v in series.adc)
    assert series.samples == 100_000
    store.close()


def test_segments_and_quality_break_lines_without_zero_fill(tmp_path):
    store = Store(tmp_path / "db.sqlite3", "a")
    for i, segment in enumerate(["a", "a", "b", "b"]):
        store.sample(Status(uptime=i * 100), seq=i, utc=1000 + i, mono=i, segment=segment, quality="live")
    series = query_series(store.db, 999, 1005, maximum=100)
    assert any(math.isnan(t) for t in series.temperature)
    assert series.gaps >= 1
    assert min(t for t in series.temperature if not math.isnan(t)) == 25
    store.close()


def test_mixed_bucket_breaks_mean_line_but_retains_valid_extrema(tmp_path):
    store = Store(tmp_path / "db.sqlite3", "a")
    for i, sample in enumerate([Status(temp_raw=160), Status(health=0), Status(temp_raw=480)]):
        store.sample(sample, seq=i, utc=100 + i, mono=i, segment="s", quality="live")
    store.sample(Status(), seq=3, utc=1000, mono=900, segment="s", quality="live")
    series = query_series(store.db, 0, 1001, maximum=20)
    index = series.tmin.index(10)
    assert math.isnan(series.temperature[index])
    assert 10 in series.tmin and 30 in series.tmax
    store.close()
