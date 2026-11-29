"""Time-ordered discovery of explainable rules using ETFIQ's calculated indices."""
from dataclasses import dataclass
from itertools import product
from math import isfinite
from statistics import mean, median

from scipy.stats import binomtest

from gcfi.names import fund_label
from gcfi.patterns import flow_z, independent, wilson

FUNDS = ('SPY', 'SOXX', 'XLF', 'XLE', 'IWM', 'EWJ', 'EWT', 'INDA', 'GLD', 'TLT', 'HYG', 'IBIT')
LAG = 2
HORIZON = 5
MIN_TRAIN = 12
MIN_TEST = 30
ALPHA = .05
PROTOCOL = 'fixed-families-v2'
PEERS = {'SOXX': ('SMH', 'SOXL'), 'XLF': ('KBE', 'KRE'), 'XLE': ('XOP', 'VDE'),
         'SPY': ('VOO', 'IVV'), 'IWM': ('VTWO', 'IWO'), 'GLD': ('IAU', 'GLDM'),
         'TLT': ('VGLT', 'EDV'), 'IBIT': ('FBTC', 'BITB'), 'EWJ': ('DXJ', 'FLJP'),
         'EWT': ('FLTW',), 'INDA': ('INDY', 'FLIN'), 'HYG': ('JNK', 'SHYG')}
FAMILIES = (
    ('rebound', '急落と流入後の反発', 1, -.03, -.05),
    ('trend', '上昇と流入の継続', 1, .01, .03),
    ('divergence', '価格鈍化と流入の乖離', 1, .0, -.02),
    ('outflow', '下落と流出の継続', -1, -.01, -.03),
    ('rally_outflow', '上昇時の流出と反落', -1, .01, .03),
    ('rate', '純資産比の流入と上昇', 1, .01, .03),
    ('acceleration', '流入率の加速と上昇', 1, .0, .01),
    ('streak', '連続流入と上昇', 1, .0, .01),
    ('rate_gap', '資金流入率と価格の乖離', 1, .0, -.02),
    ('peer_inflow', '同一テーマの複数ETF同時流入', 1, .0, .01),
)
EXTENDED = {
    'rate': ('流入率（％）', (.20, .50, 1.0)),
    'acceleration': ('前収録日からの流入率変化（pp）', (.15, .35, .70)),
    'streak': ('連続流入日数', (2., 3., 4.)),
    'rate_gap': ('流入率と5日価格変化の標準化差（σ）', (.5, 1., 1.5)),
    'peer_inflow': ('同日の流入確認数（対象ETFを含む）', (2., 3., 4.)),
}
UP_PRICE = {'trend', 'rally_outflow', 'rate', 'acceleration', 'streak', 'peer_inflow'}


@dataclass(frozen=True)
class Event:
    signal: str
    entry: str
    exit: str
    flow_z: float
    momentum: float
    asset_return: float
    rate: float | None = None
    acceleration: float | None = None
    streak: float | None = None
    rate_gap: float | None = None
    peer_inflow: float | None = None


def opportunities(profile, index, rates=None, peer_counts=None):
    flow = dict(profile['daily'])
    rates = rates or {}
    peer_counts = peer_counts or {}
    values = index['points']
    days = sorted(values)
    events = []
    momentum_path = {days[i]: values[days[i]]/values[days[i-5]]-1 for i in range(5,len(days))}
    signed_streak = 0
    for i in range(len(days)-LAG-HORIZON):
        today = flow.get(days[i])
        signed_streak = signed_streak+1 if today is not None and today > 0 else 0
        if i < 20:
            continue
        z = flow_z(flow, days[i-20:i+1])
        if z is None or not isfinite(z):
            continue
        entry, exit_day = days[i+LAG], days[i+LAG+HORIZON]
        current, previous = rates.get(days[i]), rates.get(days[i-1])
        rate_z = flow_z(rates, days[i-20:i+1])
        mom_z = flow_z(momentum_path, days[i-20:i+1])
        gap = rate_z-mom_z if rate_z is not None and mom_z is not None else None
        events.append(Event(days[i], entry, exit_day, z, momentum_path[days[i]],
                            values[exit_day]/values[entry]-1, current,
                            current-previous if current is not None and previous is not None else None,
                            signed_streak if today is not None else None, gap,
                            peer_counts.get(days[i])))
    return events


def price_hit(event, kind, threshold):
    return event.momentum >= threshold if kind in UP_PRICE else event.momentum <= threshold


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


def peer_signs(etfs):
    profiles = etfs.get('profiles', {})
    eligible = {key for ticker, peers in PEERS.items() for key in (ticker, *peers)}
    flows = {ticker: dict(profiles[ticker]['daily']) if profiles.get(ticker, {}).get('daily_single_session')
             else {} for ticker in eligible}
    for edition in etfs['sessions']:
        for ticker in eligible:
            row = edition['funds'].get(ticker)
            if row:
                if row[2] == 'ok' and row[0] is not None:
                    flows[ticker][edition['date']] = row[0]
                else:
                    flows[ticker].pop(edition['date'], None)
    result = {ticker: {} for ticker in PEERS}
    for ticker, peers in PEERS.items():
        for day, amount in flows[ticker].items():
            known = [flows[peer][day] for peer in peers if day in flows[peer]]
            if known:
                result[ticker][day] = 1+sum(value > 0 for value in known) if amount > 0 else 0
    return result


def hit(event, kind, direction, threshold):
    value = getattr(event, kind if kind in EXTENDED else 'flow_z')
    return value is not None and direction*value >= threshold


def evaluate(profiles, returns, rates=None, peers=None):
    rates = rates or {}
    peers = peers or {}
    inputs = {ticker: opportunities(profiles[ticker], returns[ticker], rates.get(ticker), peers.get(ticker))
              for ticker in FUNDS if ticker in profiles and ticker in returns}
    results = []
    for ticker, (kind, name, direction, first, second) in product(FUNDS, FAMILIES):
        row = {'ticker': ticker, 'family': kind, 'name': name, 'direction': direction, 'status': '研究中',
               'source': returns.get(ticker, {}).get('source'), 'source_as_of': returns.get(ticker, {}).get('as_of'),
               'threshold': None, 'training': None, 'evaluation': None, 'price_only': None, 'adjusted_p': None}
        results.append(row)
        if ticker not in profiles or ticker not in returns:
            row['reason'] = '利用条件を満たす系列の重なりが不足'
            continue
        metric, levels = EXTENDED.get(kind, ('日次推定純設定（σ）', (.5, 1., 1.5)))
        field = kind if kind in EXTENDED else 'flow_z'
        comparable = [row for row in inputs[ticker] if getattr(row, field) is not None]
        row['coverage'] = len(comparable)
        train, test = split_events(comparable)
        if not train:
            row['reason'] = '20日窓を満たす重なりが40日未満'
            continue
        variants = []
        for p, z in product((first, second), levels):
            signs = [r for r in train if price_hit(r, kind, p) and hit(r, kind, direction, z)]
            measured = sample(signs, direction)
            if measured['n'] >= MIN_TRAIN:
                variants.append((p, z, measured))
        if not variants:
            row['reason'] = '選択用期間の非重複標本が12件未満'
            continue
        p, z, metrics = max(variants, key=lambda pair: (pair[2]['expectancy'], pair[2]['n']))
        row['threshold'] = {'momentum_5': p, 'price_operator': '≥' if kind in UP_PRICE else '≤',
                            'flow_value': z*direction, 'flow_metric': metric,
                            'flow_operator': '≥' if direction > 0 else '≤'}
        row['training'] = metrics
        control = [r for r in test if price_hit(r, kind, p)]
        row['price_only'] = sample(control, direction)
        evaluation = row['evaluation'] = sample([r for r in control if hit(r, kind, direction, z)], direction)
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


def research_markdown(research, report, labels=None):
    def name(code):
        return fund_label(code,labels)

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
        rows.append(f"| {name(row['ticker'])} | {row['name']} | {row['status']} | {period} | "
                    f"{result.get('occurrences', '—')} / {result.get('n', '—')} | "
                    f"{pct(result.get('win_rate'))} | {interval} | {pct(result.get('average_asset_return'))} | "
                    f"{pct(result.get('expectancy'))} | {pct(result.get('increment_vs_price'))} | {adjusted} |")
    rows.extend(('', '## 選択した閾値と失敗例', ''))
    for row in research['candidates']:
        threshold = row['threshold']
        if threshold:
            result = row['evaluation']
            failures = '、'.join(f"{event['signal']}（{event['return']:+.2%}）" for event in result['failures'])
            rows.append(f"- {name(row['ticker'])}・{row['name']}。5日価格変化 "
                        f"{threshold['price_operator']} {threshold['momentum_5']:+.1%}、{threshold['flow_metric']} "
                        f"{threshold['flow_operator']} {threshold['flow_value']:+.2f}。"
                        f"{row['reason']}。失敗例 {failures or '評価標本なし'}。"
                        f"[ETFIQ {name(row['ticker'])}・{row['source_as_of']}]({row['source']})")
    rows.extend(('', '方向調整後期待値は上昇仮説で原資産リターン、下落仮説でその符号を反転した平均。'
                 '価格条件との差は同じ独立期間の価格条件単独との差で、取引可能な収益には該当しない。'
                 '試験は登録条件全体にHolm補正を適用。', '',
                 f'## {name("SOXX")}の長期開示コホート', ''))
    long = research.get('soxx_long') or {}
    tested = long.get('evaluation') or {}
    rows.extend((f"月次フロー {long.get('months', 0)}か月（{'〜'.join(long.get('flow_months') or ()) or '欠測'}）、"
                 f"独立の提出日 {long.get('filing_days', 0)}、後半コホートの非重複標本 {tested.get('n', 0)}件、"
                 f"20収録日後の平均 {pct(tested.get('mean'))}。報告後の最初の収録日から計算した。"
                 '日次の上昇＋推定流入ルールとは異なる条件と保有期間で、標本を合算しない。'
                 '[ETFIQ SOXX・N-PORT集計](https://etfiq.com/funds/soxx)', '',
                 '日次SOXXの上昇＋流入条件は既定の閾値を固定し、GCFIの初回観測以後も登録対象にする。'
                 '前向き結果は約定を伴わない参考研究。', '',
                 '流入率は公表日次値または前収録日の検証済み純資産総額を使用し、欠測を補完しない。'
                  '同時流入は同一日に有効な日次値がある個別ファンドだけを数える。複数取引日にまたがる値を除く。', '',
                 '## 資料', '',
                 f"ETFIQ推定フローの対象日 {report['as_of']}。[ETFIQ Flows]({report['source']}) · "
                 f"[利用条件]({report['license']})", ''))
    coverage = research.get('flow_rate_coverage', {})
    if coverage:
        rows.extend(('## 日次流入率の利用可能範囲', ''))
        for symbol, values in coverage.items():
            if values['n']:
                rows.append(f"- {symbol} {values['n']}収録日（{'〜'.join(values['period'])}）。"
                            f"うち前収録日の純資産からの算出 {values['derived']}日。"
                            f"[ETFIQ {symbol}]({values['source']})")
    return '\n'.join(rows)
