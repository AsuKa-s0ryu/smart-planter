from __future__ import annotations

import json
import math


def chart_series(rows: list[dict], maximum: int = 3000) -> dict[str, list]:
    """Preserve bucket extrema of both units; never bridge a communication gap."""
    selected = set()
    width = max(1, math.ceil(len(rows) / max(1, maximum // 5)))
    for start in range(0, len(rows), width):
        indexes = list(range(start, min(start + width, len(rows))))
        selected.update((indexes[0], indexes[-1]))
        for field in ('temperature', 'adc_raw'):
            valid = [i for i in indexes if rows[i][field] is not None]
            if valid:
                selected.update((min(valid, key=lambda i: rows[i][field]), max(valid, key=lambda i: rows[i][field])))
        # A bad sample/segment break remains a break after downsampling.
        selected.update(i for i in indexes if rows[i]['continuity'] != 'continuous' or
                        rows[i]['temperature'] is None or rows[i]['adc_raw'] is None)
    data = {key: [] for key in ('time', 'temperature', 'adc', 'dry', 'wet')}
    previous = None
    previous_index = None
    for index in sorted(selected):
        row = rows[index]
        config = json.loads(row['payload_json'])
        if previous is not None and (row['continuity'] != 'continuous' or
                                     any(rows[i]['received_at'] - rows[i - 1]['received_at'] > 3 for i in range(previous_index + 1, index + 1))):
            data['time'].append(row['received_at'])
            for key in ('temperature', 'adc', 'dry', 'wet'):
                data[key].append(float('nan'))
        data['time'].append(row['received_at'])
        data['temperature'].append(row['temperature'] if row['temperature'] is not None else float('nan'))
        data['adc'].append(row['adc_raw'] if row['adc_raw'] is not None else float('nan'))
        data['dry'].append(config['dry_limit'] if config['high_dry'] else 255 - config['dry_limit'])
        data['wet'].append(config['wet_limit'] if config['high_dry'] else 255 - config['wet_limit'])
        previous, previous_index = row, index
    return data
