"""Descriptive Taiwan price/flow alignment, with no executable-price inference."""
from datetime import datetime, time
from zoneinfo import ZoneInfo

from scipy.stats import pearsonr, spearmanr

from gcfi.backtest import HORIZONS, MIN_TEST, positive, timestamp

TAIPEI = ZoneInfo('Asia/Taipei')


def association(pairs):
    if len(pairs) < MIN_TEST:
        return {'n': len(pairs), 'pearson': None, 'spearman': None}
    flow, ret = zip(*pairs, strict=True)
    if len(set(flow)) < 2 or len(set(ret)) < 2:
        return {'n': len(pairs), 'pearson': None, 'spearman': None}
    return {'n': len(pairs), 'pearson': float(pearsonr(flow, ret).statistic),
            'spearman': float(spearmanr(flow, ret).statistic)}


def research_reference(tape, code):
    days = sorted(tape)
    rows = [tape[day]['rows'].get(code) for day in days]
    simultaneous = []
    ahead = {horizon: [] for horizon in HORIZONS}
    available = 0
    for i, row in enumerate(rows):
        if not row or row[3] is None or not positive(row[2]):
            continue
        flow = row[3] / row[2]
        available += 1
        if i and rows[i-1] and positive(row[1]) and positive(rows[i-1][1]):
            simultaneous.append((flow, row[1]/rows[i-1][1] - 1))
        ready = timestamp(row[4])
        # Advance after actual GCFI observation. A late backfill cannot be
        # used at an earlier session and skipped market days stay missing.
        if i + 1 >= len(days):
            continue
        entry_day = datetime.fromisoformat(days[i+1]).date()
        entry_time = datetime.combine(entry_day, time(9), TAIPEI)
        if ready >= entry_time or not rows[i+1] or not positive(rows[i+1][0]):
            continue
        local_open = rows[i+1][0]
        for horizon, pairs in ahead.items():
            end = i + horizon
            if end >= len(rows) or not rows[end] or not positive(rows[end][1]):
                continue
            if any(point is None for point in rows[i+1:end+1]):
                continue
            if pairs and i + 1 <= pairs[-1][2]:
                continue
            pairs.append((flow, rows[end][1]/local_open - 1, end))
    cross = association(simultaneous)
    points = [{'flow': flow, 'return': change} for flow, change in simultaneous[-120:]]
    leads = [{'horizon': h, **association([(flow, change)
                                          for flow, change, _ in ahead[h]])} for h in HORIZONS]
    # Reference results describe observations. The public executable gate
    # still requires separate auction/execution, costs and synchronized FX.
    return {'currency': 'TWD', 'clock': 'first_observed', 'trade_status': 'NO TRADE',
            'flow_observations': available, 'same_day': cross, 'lead': leads, 'points': points}
