"""Fixed hypotheses researched on licensed ETFIQ calculated total returns."""
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from hashlib import sha256
from math import isfinite, sqrt
from pathlib import Path
from statistics import mean, stdev
from threading import Lock
import time
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

from scipy.stats import binomtest

from gcfi.data import download
from gcfi.etf_source import LICENSE, ORIGIN

HOLD = 5
LAG = 2
MIN_SAMPLE = 30
TICKERS = ('SPY', 'SOXX', 'XLE', 'XLF', 'IWM')
FORWARD_PROTOCOL = 'etfiq-tri-hold5-v1'
NEW_YORK = ZoneInfo('America/New_York')
RULES = (
    ('rebound', '急落後の反発', 'SOXX', None, 1, 'SOXXの5収録日前比が−5％以下、かつ同日の推定純設定がプラス'),
    ('inflow', '資金流入の先行', 'SPY', None, 1, 'SPYの推定純設定が直前20収録日の平均を1標準偏差以上上回る'),
    ('rotation', 'セクターのローテーション', 'XLE', 'XLF', 1, 'XLEの推定純設定が＋1σ以上、かつ同日のXLFが直前平均未満'),
    ('concentration', '個別株への資金集中', None, None, 1, 'ETFから個別株への推定配分が当日の上位に集中'),
    ('outflow', '資金流出の先行', 'IWM', None, -1, 'IWMの推定純設定が直前20収録日の平均を1標準偏差以上下回る'),
)
FORWARD_RULES = RULES + (
    ('soxx_joint', 'SOXXの上昇と流入', 'SOXX', None, 1, '価格5収録日比が＋1％以上、同日の推定純設定が＋0.5σ以上'),
)


def parse_index(doc, ticker, today):
    citation = doc['cite']
    if (citation['publisher'] != 'ETFIQ' or citation['class'] != 'mixed'
            or citation['license'] != LICENSE or 'tri' not in citation.get('etfiq_fields', [])):
        raise ValueError(f'No licence for the calculated TRI of {ticker}')
    if doc['ticker'] != ticker or citation['page'] != f'{ORIGIN}/funds/{ticker.lower()}':
        raise ValueError('ETF total return attribution mismatch')
    days, values = doc['dates'], doc['tri']
    if (len(days) != len(values) or len(days) < 30 or len(days) != len(set(days))
            or days != sorted(days) or date.fromisoformat(days[-1]) > today
            or any(type(v) not in (int, float) or not isfinite(v) or v <= 0 for v in values)):
        raise ValueError('Invalid calculated ETF total return series')
    # No vendor close or distribution amount survives normalization.
    depth = len(days) if ticker == 'SOXX' else 520
    return {'source': citation['page'], 'as_of': days[-1],
            'points': dict(zip(days[-depth:], values[-depth:]))}


def indices(today, tickers=TICKERS):
    result = {}
    for ticker in tickers:
        source = f'{ORIGIN}/data/series/{ticker.lower()}.json'
        try:
            body, _ = download(source, 6*3600, cache=Path('.cache/etfiq-series'), timeout=12, max_attempts=2)
            result[ticker] = parse_index(json.loads(body), ticker, today)
        except (OSError, ValueError, KeyError) as error:
            print(f'ETFIQ calculated TRI {ticker}: {error}')
    return result


def broader_indices(today, etfs, initial, target=510, budget=570):
    """Expand the licensed calculated series using a bounded and diversified set."""
    sessions=etfs['sessions'][-20:]
    buckets=defaultdict(list)
    for ticker,meta in etfs['labels'].items():
        if ticker in initial or not ticker.isascii() or not ticker.replace('-','').isalnum():
            continue
        rows=[session['funds'].get(ticker) for session in sessions]
        eligible=[abs(row[0]) for row in rows if row and row[2]=='ok' and row[0] is not None]
        if len(eligible)>=min(8,len(sessions)) and eligible:
            key=meta.get('asset') or '',meta.get('sector') or meta.get('country_ja') or ''
            buckets[key].append((sum(eligible),ticker))
    ordered=[sorted(rows,reverse=True) for _,rows in sorted(buckets.items())]
    candidates=[rows[i][1] for i in range(max(map(len,ordered),default=0)) for rows in ordered if i<len(rows)][:budget]
    acquired={}
    failed=0
    lock=Lock()
    last_start=0.
    deadline=time.monotonic()+235
    cache=Path('.cache/http/tri')
    ttl=86400*2

    def fetch(ticker):
        nonlocal last_start
        source=f'{ORIGIN}/data/series/{ticker.lower()}.json'
        cached=cache/sha256(source.encode()).hexdigest()
        if not cached.is_file() or time.time()-cached.stat().st_mtime>=ttl:
            with lock:
                time.sleep(max(0.,last_start+.23-time.monotonic()))
                last_start=time.monotonic()
        try:
            body,_=download(source,ttl,cache=cache,timeout=7,max_attempts=1,stale_on_error=86400*14)
            return ticker,parse_index(json.loads(body),ticker,today),False
        except (OSError,ValueError,KeyError) as error:
            return ticker,None,isinstance(error,HTTPError) and error.code==429

    with ThreadPoolExecutor(max_workers=4) as pool:
        for start in range(0,len(candidates),16):
            batch=list(pool.map(fetch,candidates[start:start+16]))
            acquired.update({ticker:data for ticker,data,_ in batch if data})
            failed+=sum(data is None for _,data,_ in batch)
            if len(acquired)+len(initial)>=target or any(limited for _,_,limited in batch) or time.monotonic()>=deadline:
                break
    print(f'Licensed ETF total-return expansion: {len(acquired)} added; {failed} unavailable',flush=True)
    return acquired


def flow_z(series, days):
    values = [series.get(day) for day in days]
    if len(values) != 21 or None in values:
        return None
    spread = stdev(values[:-1])
    return (values[-1] - mean(values[:-1])) / spread if spread else None


def selected(rule, current_flow, z, other_z, drawdown):
    if rule == 'soxx_joint':
        return drawdown is not None and drawdown >= .01 and z is not None and z >= .5
    if rule == 'rebound':
        return drawdown is not None and drawdown <= -.05 and current_flow is not None and current_flow > 0
    if rule == 'rotation':
        return z is not None and z >= 1 and other_z is not None and other_z < 0
    if rule == 'inflow':
        return z is not None and z >= 1
    return z is not None and z <= -1


def independent(events):
    result = []
    for event in events:
        if not result or event['entry'] > result[-1]['exit']:
            result.append(event)
    return result


def wilson(success, count):
    if not count:
        return None
    p = success / count
    z = 1.959963984540054
    denom = 1 + z*z/count
    center = (p + z*z/(2*count))/denom
    spread = z*sqrt(p*(1-p)/count + z*z/(4*count*count))/denom
    return [max(0., center-spread), min(1., center+spread)]


def pattern_report(profiles, returns):
    research = []
    for key, name, ticker, peer, direction, definition in RULES:
        item = {'key': key, 'name': name, 'ticker': ticker, 'peer': peer, 'direction': direction, 'rule': definition,
                'status': '研究中', 'sample': 0, 'occurrences': 0, 'win_rate': None, 'mean_return': None,
                'interval': None, 'period': None, 'failures': [], 'examples': [], 'adjusted_p': None}
        research.append(item)
        if ticker not in returns or ticker not in profiles or (peer and (peer not in returns or peer not in profiles)):
            item['limitation'] = ('同一証券の公表時点付き推定配分と、利用条件を満たす個別株リターンが不足'
                                  if ticker is None else '同一指標の流入履歴か総収益指数が不足')
            continue
        tri = returns[ticker]['points']
        relative = returns[peer]['points'] if peer else None
        flow = dict(profiles[ticker]['daily'])
        other = dict(profiles[peer]['daily']) if peer else {}
        days = sorted(tri.keys() if relative is None else tri.keys() & relative.keys())
        # Anchor divisions on aligned dates. The last 40% is held out. The
        # rule and lag are predefined, with no optimization on either split.
        signals = [i for i, day in enumerate(days[:-LAG-HOLD]) if i >= 20 and day in flow]
        if len(signals) < 50:
            item['limitation'] = '最低50収録日の重なりが必要'
            continue
        split = signals[int(len(signals)*.6)]
        opportunities = []
        control = []
        for i in signals:
            if i < split:
                continue
            day = days[i]
            entry, exit_day = days[i+LAG], days[i+LAG+HOLD]
            change = tri[exit_day]/tri[entry]-1
            if relative is not None:
                change -= relative[exit_day]/relative[entry]-1
            event = {'signal': day, 'entry': entry, 'exit': exit_day, 'return': change}
            control.append(event)
            if selected(key, flow[day], flow_z(flow, days[i-20:i+1]),
                        flow_z(other, days[i-20:i+1]) if peer else None,
                        tri[day]/tri[days[i-5]]-1):
                opportunities.append(event)
        sample = independent(opportunities)
        benchmark = independent(control)
        success = sum(direction*row['return'] > 0 for row in sample)
        baseline = mean(row['return'] for row in benchmark)
        item.update(period=[days[split], control[-1]['exit']], occurrences=len(opportunities), sample=len(sample),
                    win_rate=success/len(sample) if sample else None,
                    mean_return=mean(row['return'] for row in sample) if sample else None,
                    benchmark_return=baseline, interval=wilson(success, len(sample)), examples=sample[-3:],
                    failures=sorted((row for row in sample if direction*row['return'] <= 0),
                                    key=lambda row: direction*row['return'])[:2],
                    limitation='初回公表時刻の履歴がなく、取得遅れ・取引コスト・円転の実証がない参考検証',
                    source=returns[ticker]['source'], source_as_of=returns[ticker]['as_of'])
        if peer:
            item.update(peer_source=returns[peer]['source'], peer_as_of=returns[peer]['as_of'])
        item['p'] = binomtest(success, len(sample), .5, alternative='greater').pvalue if len(sample) >= MIN_SAMPLE else 1.
    running = 0.
    for i, item in enumerate(sorted(research, key=lambda r: r.get('p', 1.))):
        running = max(running, min(1., float(item.pop('p', 1.))*(len(research)-i)))
        if item['sample'] >= MIN_SAMPLE:
            item['adjusted_p'] = running
    return research


def forward_report(previous, tape, profiles, returns, checked):
    """Seal next-observation research at collection time without using a backfilled entry."""
    if previous and previous['protocol'] != FORWARD_PROTOCOL:
        raise ValueError('Unrecognized forward study protocol')
    cases = previous['cases'] if previous else []
    reviewed = dict(previous['reviewed_through']) if previous else {}
    result = {'protocol': FORWARD_PROTOCOL, 'started_at': previous['started_at'] if previous else checked,
              'checked_at': checked, 'observations_checked_at': tape['checked_at'],
              'reviewed_through': reviewed, 'cases': cases}
    if previous and datetime.fromisoformat(checked) < datetime.fromisoformat(previous['checked_at']):
        raise ValueError('Forward study clock moved backwards')
    definitions = {key: (ticker, peer) for key, _, ticker, peer, _, _ in FORWARD_RULES}
    for case in cases:
        if case['result'] is not None:
            continue
        ticker, peer = definitions[case['rule']]
        if ticker not in returns or (peer and peer not in returns):
            continue
        tri = returns[ticker]['points']
        control = returns[peer]['points'] if peer else None
        after_decision = datetime.fromisoformat(case['sealed_at']).astimezone(NEW_YORK).date().isoformat()
        days = sorted(tri.keys() if control is None else tri.keys() & control.keys())
        days = [day for day in days if day > after_decision]
        if len(days) <= HOLD:
            continue
        start, end = days[0], days[HOLD]
        change = tri[end]/tri[start]-1
        if control is not None:
            change -= control[end]/control[start]-1
        case['result'] = {'entry': start, 'exit': end, 'return': change, 'recorded_at': checked}
    if tape['feed'] not in {'fetched', 'not_modified', 'cache'} or not tape['observations']:
        return result
    edition = max(tape['observations'])
    first_version = tape['observations'][edition][0]
    for key, (ticker, peer) in definitions.items():
        if (ticker not in returns or ticker not in profiles
                or (peer and (peer not in returns or peer not in profiles))
                or edition <= reviewed.get(key, '')):
            continue
        # Only the first publication of the live endpoint can trigger a rule.
        first = first_version['funds'].get(ticker)
        first_peer = first_version['funds'].get(peer)
        if not first or first[2] != 'ok' or (peer and (not first_peer or first_peer[2] != 'ok')):
            continue
        tri = returns[ticker]['points']
        history = sorted(day for day in tri if day <= edition)
        if len(history) < 21 or history[-1] != edition:
            continue
        prior_case = next((case for case in reversed(cases) if case['rule'] == key), None)
        if prior_case and (prior_case['result'] is None or edition <= prior_case['result']['exit']):
            reviewed[key] = edition
            continue
        flow = dict(profiles[ticker]['daily'])
        flow[edition] = first[0]
        other = dict(profiles[peer]['daily']) if peer else {}
        if peer:
            other[edition] = first_peer[0]
        z = flow_z(flow, history[-21:])
        other_z = flow_z(other, history[-21:]) if peer else None
        if (key != 'rebound' and z is None) or (peer and other_z is None):
            continue
        reviewed[key] = edition
        drawdown = tri[edition]/tri[history[-6]]-1
        if selected(key, flow[edition], z, other_z, drawdown):
            cases.append({'rule': key, 'signal': edition, 'first_seen': first_version['observed_at'],
                          'sealed_at': checked, 'source': returns[ticker]['source'],
                          'source_as_of': returns[ticker]['as_of'],
                          'peer_source': returns[peer]['source'] if peer else None,
                          'features': {'flow_usd': flow[edition], 'flow_z': z,
                                       'peer_flow_z': other_z, 'total_return_5': drawdown},
                          'result': None})
    return result
