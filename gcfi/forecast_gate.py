"""Audit inputs required for a future point-in-time ETF forecast."""
from datetime import date, datetime, time, timezone


def timestamp_with_offset(raw):
    stamp = datetime.fromisoformat(raw)
    if stamp.utcoffset() is None:
        raise ValueError('Timestamps must carry an offset')
    return stamp


def first_observation(edition, ticker, cutoff):
    acquired = datetime.fromisoformat(edition['first_seen'])
    if acquired.tzinfo is None or cutoff.tzinfo is None:
        raise ValueError('Point-in-time comparison needs an explicit timezone')
    if acquired > cutoff:
        return None
    initial = edition.get('first_values', {})
    row = initial[ticker] if ticker in initial else edition['funds'].get(ticker)
    return row if row and row[2] == 'ok' else None


def forecast_coverage(editions):
    # Historic public pages do not identify the initial dissemination time.
    # The first capture is still useful for measuring archival lag.
    delays = [(datetime.fromisoformat(row['first_seen']).date() - date.fromisoformat(row['date'])).days
              for row in editions]
    captured = sum(
        first_observation(edition, ticker, datetime.combine(date.fromisoformat(edition['date']), time.max, timezone.utc)) is not None
        for edition, delay in zip(editions, delays) if delay == 0
        for ticker in edition['funds'].keys() | edition.get('first_values', {}).keys()
    )
    return {'same_utc_day_initial_flows': captured, 'status': 'NO TRADE', 'observed_dates': len(delays),
            'same_utc_day_captures': sum(delay == 0 for delay in delays),
            'initial_publication_verified_dates': sum(bool(row.get('initial_publication_at')) for row in editions),
            'reason': '初回公表時刻と約定可能価格の照合が未成立'}
