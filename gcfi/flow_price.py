"""Historical associations between comparable ETF flows and total returns."""
from datetime import date
import json
from math import isfinite
from statistics import StatisticsError, correlation, mean, median, stdev

from gcfi.market_calendar import NYSE_HOLIDAYS, closed_at
from gcfi.patterns import wilson
from gcfi.video_evidence import observed_flows

HORIZONS = (1, 3, 5, 10, 20, 60)
MIN_INFERENCE = 20


def finite(value):
    return type(value) in (int, float) and isfinite(value)


def gain(points, beginning, end):
    a, b = points.get(beginning), points.get(end)
    return b / a - 1 if finite(a) and finite(b) and a > 0 and b > 0 else None


def session_dates(benchmark, as_of):
    if not benchmark:
        return []
    first = date.fromisoformat(min(benchmark))
    end = date.fromisoformat(as_of)
    # For older years, the benchmark's validated trading dates are the available calendar.
    dates = {day for day in benchmark if day <= as_of and date.fromisoformat(day).year not in NYSE_HOLIDAYS}
    for offset in range((end - first).days + 1):
        day = date.fromordinal(first.toordinal() + offset)
        if day.year in NYSE_HOLIDAYS and closed_at(day, 'nyse'):
            dates.add(day.isoformat())
    return sorted(dates)


def observations(days, flows, prices):
    output = []
    for i, day in enumerate(days):
        flow = flows.get(day)
        previous = output[-1] if output else None
        prior = previous['flow'] if previous else None
        valid = finite(flow)
        movement = gain(prices, days[i-1], day) if i else None
        category = 0
        if valid and movement is not None and flow and movement:
            category = {(True, True):1, (False, False):2, (True, False):3, (False, True):4}[flow > 0, movement > 0]
        window = [row['flow'] for row in output[-20:]]
        complete = len(window) == 20 and all(finite(value) for value in window)
        baseline = median(abs(value) for value in window) if complete else None
        deviation = stdev(window) if complete else None
        sign = (flow > 0) - (flow < 0) if valid else 0
        streak = (previous['streak'] or 0) if previous else 0
        run = (streak if streak*sign > 0 else 0) + sign
        output.append({'date':day, 'flow':flow if valid else None, 'return':movement, 'quadrant':category,
                       'streak':run if valid else None, 'change':flow-prior if valid and finite(prior) else None,
                       'reversal':flow*prior < 0 if valid and finite(prior) else None,
                       'multiple':abs(flow)/baseline if valid and baseline else None,
                       'z':(flow-mean(window))/deviation if valid and deviation else None})
    return output


def correlations(rows):
    results = []
    for lag in range(-5, 6):
        pairs = [(row['flow'], rows[i+lag]['return']) for i, row in enumerate(rows)
                 if 0 <= i+lag < len(rows) and finite(row['flow']) and finite(rows[i+lag]['return'])]
        value = None
        if len(pairs) >= MIN_INFERENCE:
            try:
                value = correlation(*zip(*pairs))
            except StatisticsError:
                pass
        results.append({'lag':lag,'n':len(pairs),'r':value})
    return results


def outcome(sample):
    winning = sum(value > 0 for value in sample)
    return {'n':len(sample), 'up':winning/len(sample) if sample else None,
            'down':sum(value < 0 for value in sample)/len(sample) if sample else None,
            'mean':mean(sample) if sample else None, 'median':median(sample) if sample else None,
            'up_ci95':wilson(winning,len(sample)) if len(sample) >= MIN_INFERENCE else None}


def analogues(days, rows, prices, benchmark):
    studies = {}
    for quadrant in (3, 4):
        groups = []
        for horizon in HORIZONS:
            sample, ordinary = [], []
            last_exit = ordinary_exit = -1
            for i in range(len(days)-1-horizon):
                if not rows[i]['quadrant']:
                    continue
                entry, exit = i+1, i+1+horizon
                # Missing observations inside a holding window break coverage for both series.
                window = days[entry:exit+1]
                if any(day not in prices or day not in benchmark for day in window):
                    continue
                ret = gain(prices, days[entry], days[exit])
                index_ret = gain(benchmark, days[entry], days[exit])
                if ret is None or index_ret is None:
                    continue
                if rows[i]['quadrant'] == quadrant and entry > last_exit:
                    sample.append({'event':days[i], 'entry':days[entry], 'exit':days[exit],
                                   'return':ret,'benchmark':index_ret})
                    last_exit = exit
                if rows[i]['quadrant'] in (1, 2) and entry > ordinary_exit:
                    ordinary.append(ret)
                    ordinary_exit = exit
            result = outcome([item['return'] for item in sample])
            groups.append({'days':horizon, **result, 'aligned':outcome(ordinary),
                           'benchmark_excess':mean(item['return']-item['benchmark'] for item in sample) if sample else None,
                           'period':[sample[0]['event'],sample[-1]['exit']] if sample else None,
                           'examples':sample[-4:]})
        studies[str(quadrant)] = groups
    return studies


def export(output, etfs, returns, profiles, as_of):
    benchmark = returns.get('SPY',{}).get('points',{})
    days = session_dates(benchmark, as_of) if as_of else []
    series = {}
    for ticker, item in returns.items():
        if ticker not in etfs['labels']:
            continue
        flow = observed_flows(ticker,etfs,profiles.get(ticker,{}))
        prices = item['points']
        rows = observations(days,flow,prices)
        joined = [row for row in rows if row['flow'] is not None and row['return'] is not None]
        if not joined:
            continue
        label = etfs['labels'][ticker]
        series[ticker] = {'name_ja':label.get('ja'), 'name_en':label['name'], 'source':item['source'],
                          'latest':joined[-1]['date'], 'matched':len(joined), 'points':joined[-90:],
                          'lead_lag':correlations(rows), 'analogues':analogues(days,rows,prices,benchmark)}
    editions = sorted({row['date'] for item in series.values() for row in item['points']})[-25:]
    document = {'schema':'gcfi-flow-price-v1','as_of':as_of,'dates':editions,'series':series,
                'benchmark':'SPY', 'benchmark_source':returns.get('SPY',{}).get('source'),
                'interval_min_n':MIN_INFERENCE,
                'method':'estimated net subscriptions and same-session total return; next trading session close entry; no cost or publication-time claim'}
    (output/'flow-price.json').write_text(json.dumps(document,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    print(f'Flow–return coverage: {len(series)} funds, {sum(item["matched"] for item in series.values())} matched sessions',flush=True)
