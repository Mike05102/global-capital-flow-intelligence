"""Licensed asset denominators and a distinct filing-date SOXX cohort."""
from bisect import bisect_right
from collections import defaultdict
from datetime import date
from pathlib import Path
import json
from statistics import mean

from gcfi.data import download
from gcfi.etf_source import ORIGIN, computed, finite
from gcfi.patterns import independent, wilson

SOXX_PAGE = f'{ORIGIN}/funds/soxx'
AUM_FLOOR = 2019


def parse_assets(doc, ticker, year):
    computed(doc)
    page = f'{ORIGIN}/funds/{ticker.lower()}'
    if (doc['cite']['page'] != page or doc['ticker'] != ticker or doc['year'] != year
            or doc['scope'] != 'fund'):
        raise ValueError('Net asset identity or scope disagrees')
    assets = {}
    for day, value, basis, *_ in doc['points']:
        if (date.fromisoformat(day).year != year or day > doc['asOf'] or day in assets):
            raise ValueError('Unexpected date or duplicate net asset observation')
        if basis == 'daily' and finite(value) is not None and value > 0:
            assets[day] = value
    return assets


def known_rates(etfs, returns, profiles, today):
    # Every coverage source is labeled and recent source-provided rates win.
    rates = defaultdict(dict)
    for report in etfs['sessions']:
        for ticker, row in report['funds'].items():
            if ticker in profiles and row[2] == 'ok' and finite(row[1]) is not None:
                rates[ticker][report['date']] = row[1]  # percentage points
    coverage = {}
    for ticker in ('SOXX', 'SPY', 'IWM', 'XLF', 'XLE'):
        if ticker not in returns or ticker not in profiles:
            continue
        flow = dict(profiles[ticker]['daily'])
        if not flow:
            continue
        days = sorted(returns[ticker]['points'])
        first_year = max(AUM_FLOOR, int(min(flow)[:4])-1)
        assets = {}
        for year in range(first_year, today.year+1):
            url = f'{ORIGIN}/data/flows/assets/{ticker.lower()}/{year}.json'
            try:
                # Mixed-basis provider documents stay in the ephemeral cache. Only
                # ETFIQ's calculated daily denominators enter the derived research.
                payload, _ = download(url, 24*3600 if year == today.year else 7*86400,
                                      cache=Path('.cache/etfiq-series'), timeout=10, max_attempts=1)
                x = parse_assets(json.loads(payload), ticker, year)
                assets.update({key: value for key, value in x.items() if key <= today.isoformat()})
            except (OSError, ValueError, KeyError) as error:
                print(f'ETFIQ historical daily assets {ticker} {year}: {error}')
        derived = 0
        for previous, current in zip(days, days[1:]):
            if current not in rates[ticker] and current in flow and previous in assets:
                rates[ticker][current] = 100*flow[current]/assets[previous]
                derived += 1
        dates = sorted(rates[ticker])
        coverage[ticker] = {'n': len(dates), 'period': [dates[0], dates[-1]] if dates else None,
                            'derived': derived, 'source': returns[ticker]['source']}
    return rates, coverage


def distinct_filings(monthly):
    first = {}
    for month, flow, filed, accession in sorted(monthly, key=lambda row: (row[2], row[3])):
        # Use each month at first filing only. Later revisions cannot update the old feature.
        first.setdefault(month, (flow, filed, accession))
    grouped = defaultdict(list)
    for month, (flow, filed, accession) in first.items():
        grouped[filed].append((month, flow, accession))
    return sorted((filed, *max(rows)) for filed, rows in grouped.items())


def filing_summary(picks):
    wins = sum(row['return'] > 0 for row in picks)
    n = len(picks)
    return {'n': n, 'win_rate': wins/n if n else None, 'interval': wilson(wins, n),
            'mean': mean(row['return'] for row in picks) if picks else None,
            'failures': [row for row in picks if row['return'] <= 0][:3],
            'period': [picks[0]['signal'], picks[-1]['exit']] if picks else None}


def soxx_long(profile, index):
    monthly = (profile or {}).get('monthly', [])
    filings = distinct_filings(monthly)
    result = {'source': SOXX_PAGE, 'months': len({row[0] for row in monthly}),
              'flow_months': ([min(row[0] for row in monthly), max(row[0] for row in monthly)] if monthly else None),
              'filing_days': len(filings), 'status': '研究中', 'evaluation': None, 'price_only': None,
              'separate_from_daily': True}
    if not index or not filings:
        return result
    tri = index['points']
    days = sorted(tri)
    events = []
    for filed, month, flow, accession in filings:
        i = bisect_right(days, filed)
        if i < 21 or i+20 >= len(days):
            continue
        entry, end = days[i], days[i+20]
        events.append({'signal': filed, 'month': month, 'accession': accession,
                       'entry': entry, 'exit': end, 'flow': flow,
                       'momentum': tri[days[i-1]]/tri[days[i-21]]-1, 'return': tri[end]/tri[entry]-1})
    if len(events) < 12:
        return result
    result['boundary'] = events[int(.55*len(events))]['signal']
    test = [row for row in events if row['signal'] >= result['boundary']]
    control = independent([row for row in test if row['momentum'] > 0])
    result['price_only'] = filing_summary(control)
    result['evaluation'] = filing_summary(independent([row for row in test if row['momentum'] > 0 and row['flow'] > 0]))
    return result
