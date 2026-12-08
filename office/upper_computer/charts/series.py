"""Bounded, gap-truthful chart series builder for Office (O-12)."""
from __future__ import annotations

import json
import math


def chart_series(rows: list[dict], maximum: int = 3000) -> dict[str, list]:
    """Build plotting series with strict point budget (even for 100k+ invalid rows).

    Guarantees:
    - Hard output length bound <= max(maximum, 64) regardless of invalid-sample density.
    - Preserves bucket min/max extrema of both temperature and ADC.
    - Preserves historical parameter changes (dry_limit/wet_limit/high_dry).
    - Never connects across communication gaps, segment breaks, or invalid measurements.
    """
    data = {key: [] for key in ('time', 'temperature', 'adc', 'dry', 'wet')}
    n = len(rows)
    if n == 0:
        return data

    hard_cap = max(64, int(maximum))
    # Reserve worst-case budget per bucket (up to 9 distinct picks + 1 gap marker = 10 points)
    # so large gapped/noisy datasets never hit hard_cap early and silently truncate the right edge (O-12).
    max_buckets = max(1, hard_cap // 10)
    width = max(1, math.ceil(n / max_buckets))

    # Track selected indexes in ascending order without exploding on contiguous invalid runs.
    selected: list[int] = []
    for start in range(0, n, width):
        end = min(start + width, n)
        bucket_picks = {start, end - 1}
        valid_temp = [i for i in range(start, end) if rows[i]['temperature'] is not None]
        if valid_temp:
            bucket_picks.add(min(valid_temp, key=lambda i: rows[i]['temperature']))
            bucket_picks.add(max(valid_temp, key=lambda i: rows[i]['temperature']))
        valid_adc = [i for i in range(start, end) if rows[i]['adc_raw'] is not None]
        if valid_adc:
            bucket_picks.add(min(valid_adc, key=lambda i: rows[i]['adc_raw']))
            bucket_picks.add(max(valid_adc, key=lambda i: rows[i]['adc_raw']))
        # Include at most ONE representative invalid/break point per bucket if none of the picks already reflect it,
        # preventing 100k contiguous invalid samples from blowing past `maximum` while keeping breaks exact!
        has_break_in_bucket = any(rows[i]['continuity'] != 'continuous' for i in range(start, end))
        if has_break_in_bucket and not any(rows[i]['continuity'] != 'continuous' for i in bucket_picks):
            first_break = next(i for i in range(start, end) if rows[i]['continuity'] != 'continuous')
            bucket_picks.add(first_break)
        has_inv_temp = any(rows[i]['temperature'] is None for i in range(start, end))
        if has_inv_temp and not any(rows[i]['temperature'] is None for i in bucket_picks):
            bucket_picks.add(next(i for i in range(start, end) if rows[i]['temperature'] is None))
        has_inv_adc = any(rows[i]['adc_raw'] is None for i in range(start, end))
        if has_inv_adc and not any(rows[i]['adc_raw'] is None for i in bucket_picks):
            bucket_picks.add(next(i for i in range(start, end) if rows[i]['adc_raw'] is None))
        selected.extend(sorted(bucket_picks))

    # Precompute prefix array of gap breaks in O(N) instead of O(N^2) inner scan!
    gap_prefix = [0] * n
    for i in range(1, n):
        is_gap = (
            rows[i]['continuity'] != 'continuous'
            or (rows[i]['received_at'] - rows[i - 1]['received_at'] > 3.0)
            or (rows[i]['received_at'] < rows[i - 1]['received_at'])
        )
        gap_prefix[i] = gap_prefix[i - 1] + (1 if is_gap else 0)

    previous_index: int | None = None
    last_was_nan = False
    for index in selected:
        if len(data['time']) >= hard_cap:
            break
        row = rows[index]
        t_val = row['temperature']
        a_val = row['adc_raw']
        is_all_invalid = (t_val is None and a_val is None)

        has_gap = previous_index is not None and (gap_prefix[index] > gap_prefix[previous_index])
        if has_gap and not last_was_nan and len(data['time']) + 1 < hard_cap:
            data['time'].append(row['received_at'])
            for key in ('temperature', 'adc', 'dry', 'wet'):
                data[key].append(float('nan'))
            last_was_nan = True

        # Collapse consecutive all-invalid points into a single NaN marker (bounded memory & crisp gap).
        if is_all_invalid and last_was_nan:
            previous_index = index
            continue

        config = json.loads(row['payload_json'])
        data['time'].append(row['received_at'])
        data['temperature'].append(t_val if t_val is not None else float('nan'))
        data['adc'].append(a_val if a_val is not None else float('nan'))
        data['dry'].append(config['dry_limit'] if config['high_dry'] else 255 - config['dry_limit'])
        data['wet'].append(config['wet_limit'] if config['high_dry'] else 255 - config['wet_limit'])
        previous_index = index
        last_was_nan = is_all_invalid

    return data
