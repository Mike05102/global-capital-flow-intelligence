"""Time separated tests of joint ETF flow and price structure."""
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import fsum
from statistics import mean, median

from scipy.stats import binomtest

from gcfi.analysis import holm
from gcfi.names import equity_label, fund_label
from gcfi.patterns import flow_z, wilson
from gcfi.video_evidence import analogues, describe_analogues, observed_flows

SCHEMA = 'flow-structure-v1'
BENCHMARK = 'SPY'
CUTOFF = '2026-04-01'
SHOCK = 1.5
QUIET = .005
MIN_PAIRS = 30
HORIZON = 5
LAG = 2
PEERS = {'IHI':'XHE', 'SOXX':'SMH', 'SPY':'IVV', 'IVV':'SPY', 'IWM':'VTWO', 'XLV':'VHT',
         'XLF':'VFH', 'XLE':'VDE', 'EWJ':'DXJ', 'EWT':'FLTW', 'INDA':'FLIN', 'EWY':'FLKR'}
FUNDS = tuple(PEERS)
SOURCES = tuple(dict.fromkeys((*FUNDS, *PEERS.values())))
FAMILIES = (
    ('outflow_resilience', '流出でも下がらない', 1),
    ('inflow_resistance', '流入でも上がらない', -1),
    ('flow_leads_up', '静かな価格に流入が先行', 1),
    ('flow_leads_down', '静かな価格に流出が先行', -1),
    ('multi_in', '別運用会社の同方向流入', 1),
    ('multi_out', '別運用会社の同方向流出', -1),
    ('reversal_up', '流出から流入への急反転', 1),
    ('reversal_down', '流入から流出への急反転', -1),
)


@dataclass(frozen=True)
class Observation:
    day: str
    ticker: str
    entry: str
    exit: str
    regime: str
    reaction: float
    relative_reaction: float
    z: float
    previous_z: float | None
    peer_z: float | None
    relative_return: float
    raw_return: float
    flow_usd: float
    previous_flow_usd: float | None
    peer_flow_usd: float | None


def issuer(raw):
    if not raw:
        return None
    normalized = raw.strip().casefold()
    for group, aliases in (('state street', ('state street', 'spdr')),
                           ('blackrock', ('ishares', 'blackrock')),
                           ('invesco', ('invesco',)), ('vanguard', ('vanguard',)),
                           ('vaneck', ('vaneck',)), ('wisdomtree', ('wisdomtree',)),
                           ('franklin', ('franklin',))):
        if any(alias in normalized for alias in aliases):
            return group
    return normalized


def identity(ticker, data, profiles):
    return issuer(data['labels'].get(ticker, {}).get('issuer') or profiles.get(ticker, {}).get('issuer'))


def independent_peer(fund, data, profiles):
    peer = PEERS.get(fund)
    if not peer:
        return None
    a, b = (identity(x, data, profiles) for x in (fund, peer))
    return peer if a and b and a != b else None


def regime(value):
    return '上昇' if value >= .02 else '下落' if value <= -.02 else '横ばい'


def change(series, first, last):
    if first not in series or last not in series or not series[first]:
        return None
    return series[last]/series[first]-1


def window_z(series, calendar, at):
    return flow_z(series, calendar[at-20:at+1]) if at >= 20 else None


def observations(etfs, profiles, returns, as_of):
    market = returns.get(BENCHMARK, {}).get('points', {})
    days = sorted(d for d in market if d <= as_of)
    flows = {ticker: observed_flows(ticker, etfs, profiles.get(ticker, {})) for ticker in SOURCES}
    eligible = []
    cover = {}
    for ticker in FUNDS:
        index = returns.get(ticker, {}).get('points', {})
        peer = independent_peer(ticker, etfs, profiles)
        first = len(eligible)
        with_peer = 0
        for i in range(21,len(days)-LAG-HORIZON):
            day, before = days[i], days[i-1]
            entry, exit_day = days[i+LAG], days[i+LAG+HORIZON]
            z = window_z(flows[ticker], days, i)
            price = change(index, before, day)
            later = change(index, entry, exit_day)
            if z is None or price is None or later is None:
                continue
            other_z = window_z(flows[peer], days, i) if peer else None
            with_peer += other_z is not None
            eligible.append(Observation(day,ticker,entry,exit_day,
                regime(change(market,days[i-21],before)),price,price-change(market,before,day),z,
                window_z(flows[ticker],days,i-1),other_z,later-change(market,entry,exit_day),later,
                flows[ticker][day],flows[ticker].get(before),flows[peer].get(day) if peer else None))
        cover[ticker] = {'observations':len(eligible)-first, 'paired_fund':peer, 'peer_overlap':with_peer,
                          'source':returns.get(ticker, {}).get('source'),
                          'peer_source':profiles.get(peer, {}).get('source') if peer else None}
    return eligible, cover


def emitted(row, key, direction):
    positive = row.z >= SHOCK and row.flow_usd>0
    negative = row.z <= -SHOCK and row.flow_usd<0
    if key == 'outflow_resilience':
        return negative and row.reaction >= 0
    if key == 'inflow_resistance':
        return positive and row.reaction <= 0
    same_side = positive if direction>0 else negative
    if key.startswith('flow_leads'):
        return same_side and abs(row.reaction) <= QUIET
    if key.startswith('multi_'):
        return (same_side and row.peer_z is not None and direction*row.peer_z>=1
                and row.peer_flow_usd is not None and direction*row.peer_flow_usd>0)
    return (same_side and row.previous_z is not None and direction*row.previous_z<=-SHOCK
            and row.previous_flow_usd is not None and direction*row.previous_flow_usd<0)


def nonoverlap(rows):
    result = []
    for row in sorted(rows, key=lambda r: (r.day,-abs(r.z),r.ticker)):
        if not result or row.entry > result[-1].exit:
            result.append(row)
    return result


def intersects(a,b):
    return a.entry <= b.exit and b.entry <= a.exit


def matched(signals, controls):
    groups = defaultdict(list)
    for row in controls:
        if abs(row.z) < 1:
            groups[row.ticker,row.regime].append(row)
    pairs = []
    used = list(signals)
    for signal in signals:
        candidates = groups[signal.ticker,signal.regime]
        nearest = min((row for row in candidates if row.reaction*signal.reaction >= 0
                       and abs(signal.reaction-row.reaction) <= .005
                       and all(not intersects(active,row) for active in used)),
                       key=lambda r:(abs(signal.reaction-r.reaction),
                                     abs((date.fromisoformat(signal.day)-date.fromisoformat(r.day)).days),r.day),
                       default=None)
        if nearest:
            pairs.append((signal,nearest))
            used.append(nearest)
    return pairs


def cohort(rows, key, direction):
    triggered = [row for row in rows if emitted(row,key,direction)]
    signals = nonoverlap(triggered)
    pairs = matched(signals, rows)
    effects = [direction*(a.relative_return-b.relative_return) for a,b in pairs]
    wins = sum(x>0 for x in effects)
    trials = sum(x!=0 for x in effects)
    return {'raw_hits':len(triggered), 'n':len(signals), 'pairs':len(pairs), 'non_tied_pairs':trials,
            'hit_mean_pp':100*mean(direction*row.raw_return for row in signals) if signals else None,
            'effect_pp':100*mean(effects) if effects else None,
            'win_rate':wins/trials if trials else None, 'interval':wilson(wins,trials),
            'period':[signals[0].day,signals[-1].exit] if signals else None,
            'p':float(binomtest(wins,trials,.5,alternative='greater').pvalue) if trials>=MIN_PAIRS else None,
            'latest':([{'date':row.day, 'fund':row.ticker, 'z':row.z, 'market':row.regime,'flow_usd':row.flow_usd,
                        'same_day_pp':row.reaction*100, 'relative_day_pp':row.relative_reaction*100,
                        'horizon_pp':row.raw_return*100, 'exit':row.exit}
                       for row in signals[-3:]])}


def research(etfs, profiles, returns, day):
    rows, cover = observations(etfs,profiles,returns,day)
    development = [row for row in rows if row.exit < CUTOFF]
    holdout = [row for row in rows if row.day >= CUTOFF]
    studies = []
    for key,label,direction in FAMILIES:
        first, test = (cohort(block,key,direction) for block in (development,holdout))
        exploratory = (first['pairs']>=5 and test['pairs']>=5 and (first['effect_pp'] or 0)>0
                       and (test['effect_pp'] or 0)>0)
        studies.append({'id':key, 'name':label, 'direction':direction, 'development':first,
                        'holdout':test, 'exploratory':exploratory, 'adjusted_p':None,
                        'status':'研究中',
                        'reason':('独立比較の30組基準に未達' if test['non_tied_pairs']<MIN_PAIRS
                                 else '公表時刻・執行条件の前向き確認が必要')})
    pvalues = [item['holdout']['p'] for item in studies]
    for item, raw, adjusted in zip(studies, pvalues, holm([p if p is not None else 1. for p in pvalues])):
        if raw is not None:
            item['adjusted_p'] = adjusted
            if adjusted > .05:
                item['reason'] = '多重検定補正後の基準未達'
    return {'schema':SCHEMA, 'as_of':day, 'split':CUTOFF, 'research_only':True, 'accepted':0,
            'coverage':cover, 'observations':len(rows), 'holdout_observations':len(holdout),
            'hypotheses':studies}


def allocations(fund, document):
    source = next((row for row in document.get('sources', []) if row['ticker']==fund), None)
    if not source or not source['flow']:
        return None
    parts = sorted(({'name':row['name'], 'amount':leg['estimated'], 'id':row['security_id']}
                    for row in document.get('rows', []) for leg in row['contributions']
                    if leg['ticker']==fund and leg['estimated']),key=lambda row:-abs(row['amount']))
    total = fsum(abs(part['amount']) for part in parts)
    if len(parts)<8 or not total:
        return None
    return {'fund':fund,'date':document['date'],'count':len(parts),
            'top_two_share':fsum(abs(part['amount']) for part in parts[:2])/total,
            'coverage':total/abs(source['flow']), 'source':source['source'], 'filing_period':source['as_of'],
            'accepted':source['accepted'], 'top':parts[:2], 'median_amount':median(abs(p['amount']) for p in parts)}


def price_context(fund, peer, returns, day):
    market = returns.get(BENCHMARK, {}).get('points', {})
    days = sorted(market)
    at = bisect_left(days,day)
    if at>=len(days) or days[at]!=day or at<1:
        return None
    before=days[at-1]
    records={}
    for ticker in dict.fromkeys(x for x in (fund,peer,BENCHMARK) if x):
        index=returns.get(ticker,{})
        value=change(index.get('points',{}),before,day)
        if value is not None:
            records[ticker]={'pp':value*100,'source':index['source']}
    prior=change(market,days[at-21],before) if at>=21 else None
    return {'date':day,'previous':before,'returns':records,'prior_trend_pp':prior*100 if prior is not None else None,
            'regime':regime(prior) if prior is not None else None}


def briefing_context(episode, etfs, profiles, returns, exposure, macro):
    fund, day = episode['fund'], episode['date']
    peer = (episode['peer'] or {}).get('fund')
    result = price_context(fund,peer,returns,day) or {'date':day,'returns':{},'regime':None,'prior_trend_pp':None}
    result['peer_independent']=independent_peer(fund,etfs,profiles)==peer if peer else False
    for ticker, row in result['returns'].items():
        row['display'] = fund_label(ticker, etfs['labels'])
    result['concentration']=allocations(fund,exposure)
    result['macro']=[row for row in macro if row['as_of']<=day and row['name'] in {'米国債 10年','WTI 現物価格'}]
    fund_return=result['returns'].get(fund,{}).get('pp')
    amount=episode['amount']
    z=(episode['baseline'] or {}).get('z') or 0
    result['divergence'] = None
    if fund_return is not None:
        if amount<0 and z<=-SHOCK and fund_return>=0:
            result['divergence'] = 'outflow_resilience'
        elif amount>0 and z>=SHOCK and fund_return<=0:
            result['divergence'] = 'inflow_resistance'
    result['analogues'] = None
    if result['regime'] and amount and fund_return is not None:
        def same_context(date):
            past=price_context(fund,None,returns,date)
            if not past or past['regime']!=result['regime'] or fund not in past['returns']:
                return False
            previous=past['returns'][fund]['pp']
            return ((previous>0)-(previous<0)) == ((fund_return>0)-(fund_return<0))
        series=returns.get(fund,{})
        cases=analogues(fund,observed_flows(fund,etfs,profiles.get(fund,{})),series.get('points',{}),
                        day,-1 if amount<0 else 1,same_context)
        result['analogues']=describe_analogues(cases,series.get('source'))
    return result


def company_study(fund, archive):
    current = [row for item in archive if (row:=allocations(fund,item))]
    return {'id':'company_concentration','name':'組入企業への推定配分の偏り','fund':fund,
            'coverage_days':len(current), 'high_share_days':sum(row['top_two_share']>=.30 for row in current),
            'last_five':current[-5:], 'status':'研究中',
            'reason':'企業別の実際の売買額と、同業企業の約定データを同じ時点で確認できる標本が不足'}


def signed(value):
    return '欠測' if value is None else f'{value:+.2f}'


def study_markdown(study, edition):
    snapshot = edition['structure']
    rows = ['# 資金と価格の構造分析', '', f'{edition["date"]} 対象 · {edition.get("display",edition["fund"])}。判定 **NO TRADE**。',
            '', '## 対象日の比較', '',
            'ETFIQの同日総収益は前収録日から当日までの、分配金を含む米ドル建て指数の変化。推定純設定はETFIQが口数変動と基準価額から算出した。',
            '資金の発生元として確認できるのは対象ファンドの純設定・解約。出資者・受け取り先の特定には別の証拠が必要。',
            '', '| 銘柄 | 前収録日比 |', '| --- | ---: |']
    for ticker,value in snapshot['returns'].items():
        rows.append(f"| [{value.get('display',ticker)}]({value['source']}) | {signed(value['pp'])}％ |")
    rows.append('')
    if edition['peer']:
        p = edition['peer']
        rows.append(f'同業比較 {p.get("display",p["fund"])}、同日の推定純設定 {p["amount"]:,.0f}米ドル。直接経路は未確認。')
    if snapshot['regime']:
        rows.append(f'市場環境は{fund_label(BENCHMARK)}の前日までの20収録日で{snapshot["regime"]}（{signed(snapshot["prior_trend_pp"])}％）。')
    for row in snapshot['macro']:
        rows.append(f"- {row['as_of']} {row.get('display',row['name'])} {row['value']} {row['unit']}。[観測系列]({row['source']})")
    if snapshot['analogues'] is not None:
        rows.extend(('', f"同じファンド、同方向の大幅フロー、同日の価格方向、同じ市場局面にそろえた"
                         f"過去の非重複事例は{snapshot['analogues']['count']}件。"
                         f"資金の方向だけを合わせた元の比較は{edition['historical']['count']}件。"))
    c=snapshot['concentration']
    if c:
        rows.extend(('', '## 同じファンドの組入企業に対する推定配分', '',
                     f"公表済み明細で配分を計算できた{c['count']}社のうち、上位2社が絶対額の{c['top_two_share']:.1%}。"
                     f"対象ファンドの推定純設定の{c['coverage']:.1%}を銘柄に対応付けた。企業別の実売買は未確認。"
                     f"[保有明細]({c['source']})"))
        for row in c['top']:
            rows.append(f"- {equity_label(row['name'])} 推定 {row['amount']:,.0f}米ドル")
        rows.append(f"- 同じ明細に含まれる企業への推定配分の絶対額の中央値 {c['median_amount']:,.0f}米ドル")
    company=study['company']
    rows.extend(('', f"企業集中の参考値は{company['coverage_days']}収録日（上位2社が30%以上 {company['high_share_days']}日）。"
                     f"{company['reason']}。",
                 '', '## 固定した条件の時系列比較', '',
                 f"{len(study['coverage'])} ETFの範囲で、対象日までに価格・フローの条件点を{study['observations']:,}件照合。"
                 f"{study['split']}以降を独立区間とし、これ以前に結果が完結したものを参考区間とした。",
                 '異常フローは直前20収録日比で絶対値1.5標準偏差以上。価格が静かな日は前日比の絶対値0.5%以下。'
                 '別運用会社の同方向判定は関連ETFでも同方向に1標準偏差以上。急反転は前後の日で両側とも1.5標準偏差以上。',
                 '同じ日や保有期間をまとめ、同じETF・市場局面・同日価格反応が近い通常フローの対照と比較する。'
                 '比較値は信号の2収録日後から5収録日間のSPY差し引き後で、仮説方向に合わせた差（pp）。'
                 '同じ対照標本は重複利用しない。検定は同数を除いた30組以上を条件とし、固定条件全体を多重検定補正する。',
                 'フロー初回公表時刻、取引コスト、為替、約定は再現できていない。統計値は研究用。',
                 '', '| 仮説 | 独立期間の選定 | 対照組数 | 仮説向きの差 | 95%区間（方向一致率） | 状態 |',
                 '| --- | ---: | ---: | ---: | ---: | --- |'))
    for item in study['hypotheses']:
        data=item['holdout']
        bounds=data['interval']
        confidence=f'{bounds[0]:.0%}〜{bounds[1]:.0%}' if bounds else '欠測'
        rows.append(f"| {item['name']} | {data['n']} | {data['pairs']} | {signed(data['effect_pp'])} | "
                    f"{confidence} | {item['reason']} |")
    first=[x['name'] for x in study['hypotheses'] if x['exploratory']]
    rows.extend(('', '参考区間と独立区間で差が同方向になった再検証候補 '+('、'.join(first) if first else 'なし')+'。'
                 'この表示は各区間で対照5組以上の研究用条件で、採用数は0件。',
                 '', '[ETFIQの対象ファンド](https://etfiq.com/funds/'+edition['fund'].lower()+') · '
                 f"[ETFIQの対象日データ]({edition['flow_source']}) · [データ利用条件](https://etfiq.com/license/)"))
    return '\n'.join(rows)+'\n'
