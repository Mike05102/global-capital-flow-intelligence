"""Time-ordered discovery of explainable rules using ETFIQ's calculated indices."""
from dataclasses import dataclass
from itertools import product
from math import isfinite
from statistics import mean, median

from scipy.stats import binomtest

from gcfi.patterns import flow_z, independent, wilson

FUNDS = ('SPY', 'SOXX', 'XLF', 'XLE', 'IWM', 'EWJ', 'EWT', 'INDA', 'GLD', 'TLT', 'HYG', 'IBIT')
LAG = 2
HORIZON = 5
MIN_TRAIN = 12
MIN_TEST = 30
ALPHA = .05
PROTOCOL = 'fixed-families-v1'
FAMILIES = (
    ('rebound', '急落と流入後の反発', 1, -.03, -.05),
    ('trend', '上昇と流入の継続', 1, .01, .03),
    ('divergence', '価格鈍化と流入の乖離', 1, .0, -.02),
    ('outflow', '下落と流出の継続', -1, -.01, -.03),
    ('rally_outflow', '上昇時の流出と反落', -1, .01, .03),
)


@dataclass(frozen=True)
class Event:
    signal: str
    entry: str
    exit: str
    flow_z: float
    momentum: float
    asset_return: float


def opportunities(profile, index):
    flow = dict(profile['daily'])
    values = index['points']
    days = sorted(values)
    events = []
    for i in range(20, len(days)-LAG-HORIZON):
        z = flow_z(flow, days[i-20:i+1])
        if z is None or not isfinite(z):
            continue
        entry, exit_day = days[i+LAG], days[i+LAG+HORIZON]
        events.append(Event(days[i], entry, exit_day, z, values[days[i]]/values[days[i-5]]-1,
                            values[exit_day]/values[entry]-1))
    return events


def price_hit(event, kind, threshold):
    return event.momentum >= threshold if kind in {'trend', 'rally_outflow'} else event.momentum <= threshold


def split_events(events):
    if len(events) < 40:
        return [], []
    boundary = events[int(.55*len(events))].signal
    return ([event for event in events if event.exit < boundary],
            [event for event in events if event.signal >= boundary])


def sample(events, direction):
    picks = independent([{'signal': r.signal, 'entry': r.entry, 'exit': r.exit, 'return': direction*r.asset_return}
                         for r in events])
    returns = [row['return'] for row in picks]
    wins = sum(ret > 0 for ret in returns)
    count = len(returns)
    return {'occurrences': len(events), 'n': count, 'win_rate': wins/count if count else None,
            'win_interval': wilson(wins, count), 'expectancy': mean(returns) if count else None,
            'median': median(returns) if count else None,
            'average_asset_return': direction*mean(returns) if count else None,
            'period': [picks[0]['signal'], picks[-1]['exit']] if picks else None,
            'failures': sorted((row for row in picks if row['return'] <= 0), key=lambda item: item['return'])[:3],
            'p': float(binomtest(wins, count, .5, alternative='greater').pvalue) if count >= MIN_TEST else 1.}


def evaluate(profiles, returns):
    results = []
    for ticker, (kind, name, direction, first, second) in product(FUNDS, FAMILIES):
        row = {'ticker': ticker, 'family': kind, 'name': name, 'direction': direction, 'status': '研究中',
               'source': returns.get(ticker, {}).get('source'), 'source_as_of': returns.get(ticker, {}).get('as_of'),
               'threshold': None, 'training': None, 'evaluation': None, 'price_only': None, 'adjusted_p': None}
        results.append(row)
        if ticker not in profiles or ticker not in returns:
            row['reason'] = '利用条件を満たす系列の重なりが不足'
            continue
        train, test = split_events(opportunities(profiles[ticker], returns[ticker]))
        if not train:
            row['reason'] = '20日窓を満たす重なりが40日未満'
            continue
        variants = []
        for p, z in product((first, second), (.5, 1., 1.5)):
            signs = [r for r in train if price_hit(r, kind, p) and direction*r.flow_z >= z]
            measured = sample(signs, direction)
            if measured['n'] >= MIN_TRAIN:
                variants.append((p, z, measured))
        if not variants:
            row['reason'] = '選択用期間の非重複標本が12件未満'
            continue
        p, z, metrics = max(variants, key=lambda pair: (pair[2]['expectancy'], pair[2]['n']))
        row['threshold'] = {'momentum_5': p, 'price_operator': '≥' if kind in {'trend', 'rally_outflow'} else '≤',
                            'flow_z': z*direction, 'flow_operator': '≥' if direction > 0 else '≤'}
        row['training'] = metrics
        control = [r for r in test if price_hit(r, kind, p)]
        row['price_only'] = sample(control, direction)
        evaluation = row['evaluation'] = sample([r for r in control if direction*r.flow_z >= z], direction)
        control_mean = row['price_only']['expectancy']
        evaluation['increment_vs_price'] = (evaluation['expectancy'] - control_mean
                                             if evaluation['expectancy'] is not None and control_mean is not None else None)
        if evaluation['n'] < MIN_TEST:
            row['reason'] = '独立期間の非重複標本が30件未満'
            if evaluation['expectancy'] is not None and evaluation['expectancy'] <= 0:
                row['reason'] += '。方向調整後平均が非正のため再検証の優先度を下げる'
        elif evaluation['expectancy'] <= 0 or (evaluation['increment_vs_price'] is not None
                                               and evaluation['increment_vs_price'] <= 0):
            row.update(status='棄却', reason='独立期間の方向調整後平均が非正か、価格条件を上回らない')
        else:
            row['reason'] = '初回公表時刻・約定・費用・為替の前向き確認が必要'
    # Include every registered hypothesis, even when observations do not support a test.
    running_p = 0.
    for i, row in enumerate(sorted(results, key=lambda r: (r['evaluation'] or {}).get('p', 1.))):
        calc = row['evaluation'] or {}
        running_p = max(running_p, min(1., (len(results)-i)*calc.get('p', 1.)))
        if calc.get('n', 0) >= MIN_TEST:
            row['adjusted_p'] = running_p
            if row['status'] == '研究中' and running_p > ALPHA:
                row['reason'] = 'Holm補正後の有意水準を満たさない'
    return {'protocol': PROTOCOL, 'allowed_sources': 'ETFIQ 算出総収益指数と推定純設定', 'accepted': 0,
            'alpha': ALPHA, 'minimum_train': MIN_TRAIN, 'minimum_evaluation': MIN_TEST,
            'lag': LAG, 'horizon': HORIZON, 'candidates': results}


def research_markdown(research, report):
    rows = ['# GCFI 投資パターン研究', '', f"フロー最新対象日 {report['as_of']}。判定 **NO TRADE**。",
            '', '## 調査結果', '',
            f"登録 {len(research['candidates'])} 条件。採用 {research['accepted']} 条件。"
            '時間順の前半55％で各条件の候補閾値を比較し、結果の期間が分割時点をまたぐ標本を除いた。'
            '後半45％で閾値を固定し、保有期間の重複を除いた。初回公表時刻、約定、費用、為替の不足により参考研究として扱う。',
            '', '| ETF | 条件 | 状態 | 独立期間 | 発生 / 評価標本 | 方向一致率 | 95％区間 | 平均原資産 | 方向調整後期待値 | 価格条件との差 | Holm p |',
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    def pct(value):
        return '—' if value is None else f'{value:+.2%}'
    for row in research['candidates']:
        result = row['evaluation'] or {}
        period = '〜'.join(result.get('period') or ()) or '—'
        interval = '〜'.join(pct(x) for x in result.get('win_interval') or ()) or '—'
        adjusted = '—' if row['adjusted_p'] is None else f"{row['adjusted_p']:.3f}"
        rows.append(f"| {row['ticker']} | {row['name']} | {row['status']} | {period} | "
                    f"{result.get('occurrences', '—')} / {result.get('n', '—')} | "
                    f"{pct(result.get('win_rate'))} | {interval} | {pct(result.get('average_asset_return'))} | "
                    f"{pct(result.get('expectancy'))} | {pct(result.get('increment_vs_price'))} | {adjusted} |")
    rows.extend(('', '## 選択した閾値と失敗例', ''))
    for row in research['candidates']:
        threshold = row['threshold']
        if threshold:
            result = row['evaluation']
            failures = '、'.join(f"{event['signal']}（{event['return']:+.2%}）" for event in result['failures'])
            rows.append(f"- {row['ticker']}・{row['name']}。5日価格変化 "
                        f"{threshold['price_operator']} {threshold['momentum_5']:+.1%}、資金フロー "
                        f"{threshold['flow_operator']} {threshold['flow_z']:+.1f}σ。"
                        f"{row['reason']}。失敗例 {failures or '評価標本なし'}。"
                        f"[ETFIQ {row['ticker']}・{row['source_as_of']}]({row['source']})")
    rows.extend(('', '方向調整後期待値は上昇仮説で原資産リターン、下落仮説でその符号を反転した平均。'
                 '価格条件との差は同じ独立期間の価格条件単独との差で、取引可能な収益には該当しない。'
                 '試験は登録条件全体にHolm補正を適用。', '',
                 '## 資料', '',
                 f"ETFIQ推定フローの対象日 {report['as_of']}。[ETFIQ Flows]({report['source']}) · "
                 f"[利用条件]({report['license']})", ''))
    return '\n'.join(rows)
