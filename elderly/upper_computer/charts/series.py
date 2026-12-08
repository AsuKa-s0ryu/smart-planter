"""Bounded SQLite series aggregation with strict gap & non-live envelope suppression (E-NEW-07)."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Series:
    x: list[float]
    temperature: list[float]
    adc: list[float]
    tmin: list[float]
    tmax: list[float]
    amin: list[float]
    amax: list[float]
    samples: int
    gaps: int
    truncated: bool
    bucket_seconds: float
    notice: str


def query_series(db, start, end, *, maximum=2400):
    if end <= start:
        raise ValueError("结束时间必须晚于开始时间")
    budget = max(10, int(maximum) // 2)
    extent = db.execute("SELECT MIN(utc),MAX(utc) FROM samples WHERE utc>=? AND utc<=?", (start, end)).fetchone()
    origin = extent[0] if extent[0] is not None else start
    span = extent[1] - origin + 1 if extent[1] is not None else end - start
    width = max(1., span / budget)
    # Each group yields at most one envelope and one explicit gap, even when
    # every underlying sample is invalid. No per-row JSON is loaded by the GUI.
    sql = """SELECT MIN(id) first_id,segment,MIN(utc) a,MAX(utc) b,
        AVG(temperature) tv,MIN(temperature) tn,MAX(temperature) tx,
        AVG(adc) av,MIN(adc) an,MAX(adc) ax,COUNT(*) n,
        SUM(temp_ok=0) tb,SUM(soil_ok=0) ab,SUM(quality!='live') qb
        FROM samples WHERE utc>=? AND utc<=?
        GROUP BY segment,CAST((utc-?)/? AS INTEGER)
        ORDER BY first_id DESC LIMIT ?"""
    rows = [dict(row) for row in db.execute(sql, (start, end, origin, width, budget + 1))]
    truncated = len(rows) > budget
    rows = list(reversed(rows[:budget]))
    out = [[] for _ in range(7)]
    gaps = samples = 0
    last_segment = last_end = None
    for row in rows:
        segment_gap = last_segment is not None and (
            row["segment"] != last_segment or row["a"] - last_end > max(3, width * 1.5) or row["a"] < last_end
        )
        invalid_gap = row["tb"] or row["ab"] or row["qb"]
        if segment_gap or invalid_gap:
            gaps += 1
            for values in out:
                values.append(math.nan)
        out[0].append((row["a"] + row["b"]) / 2)
        # Mixed valid/invalid live buckets break the mean line while keeping valid live extrema;
        # non-live (backlog/syncing) buckets suppress BOTH mean and envelope so unverified frames never plot as live!
        out[1].append(float(row["tv"]) if not row["tb"] and not row["qb"] and row["tv"] is not None else math.nan)
        out[2].append(float(row["av"]) if not row["ab"] and not row["qb"] and row["av"] is not None else math.nan)
        for target, key in ((3, "tn"), (4, "tx"), (5, "an"), (6, "ax")):
            out[target].append(float(row[key]) if not row["qb"] and row[key] is not None else math.nan)
        samples += row["n"]
        last_segment, last_end = row["segment"], row["b"]
    notice = f"{samples:,}条采样；按约{width:g}秒分组，曲线为均值，细线保留组内有效最小／最大值；含缺失或无效的组不连线。"
    if truncated:
        notice += " 分段数量超过显示预算，仅显示最近部分；请缩短区间，CSV仍可导出原始记录。"
    return Series(*out, samples, gaps, truncated, width, notice)
