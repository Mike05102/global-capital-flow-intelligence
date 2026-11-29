"""Assemble the claims a single video can make about one ETF on one date."""
from datetime import date
from math import isfinite
from statistics import mean, median, stdev

from gcfi.names import equity_name, fund_label

HORIZON = 5
LOOKBACK = 20
ANALOG_Z = 2
SEC = 'https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets'
FUND_PAGE = 'https://etfiq.com/funds/'
COMPANIES = {
    'abbott laboratories': ('アボット', 'ABT'), 'intuitive surgical, inc.': ('インテュイティブ・サージカル', 'ISRG'),
    'stryker corporation': ('ストライカー', 'SYK'), 'nvidia corp': ('エヌビディア', 'NVDA'),
}
PEERS = {'IHI': ('XHE', '医療機器ETF'), 'SOXX': ('SMH', '半導体ETF'), 'SPY': ('IVV', '同じS&P500指数に連動'),
         'QQQ': ('QQQM', '同じナスダック100指数に連動')}


def amount_ja(value, unit='米ドル', *, rounded=False, signed=False, spoken=False):
    absolute = abs(value)
    step = 100 if rounded and absolute >= 100_000_000 else 10 if rounded else 1
    in_man = int(absolute/10000/step+.5)*step
    oku, man = divmod(in_man, 10000)
    sign = ('−' if value < 0 else '＋' if value > 0 else '') if signed else ''
    if spoken:
        number = (f'{oku}億' if oku else '')+(f'{man}万' if man else '')
    else:
        number = (f'{oku}億' if oku else '')+(f'{man:,}万' if man else '')
    if not number:
        number = '1万未満' if absolute else '0'
    suffix = unit if not spoken or unit != '米ドル' else 'ドル'
    return sign+number+suffix


def direction(value):
    return '流出' if value < 0 else '流入' if value > 0 else '増減なし'


def featured_fund(brief, etfs):
    current = {ticker: tuple(row) for ticker, row in etfs['sessions'][-1]['funds'].items()
               if row[2] == 'ok' and row[0] is not None}
    featured = brief['topic'].get('ticker')
    if featured in current:
        return featured
    # An index-level observation can mention several funds. Choose one for the video.
    return max(current, key=lambda code: abs(current[code][0])) if current else None


def observed_flows(ticker, etfs, profile):
    series = dict(profile.get('daily', [])) if profile.get('daily_single_session') else {}
    for session in etfs['sessions']:
        row = session['funds'].get(ticker)
        if row and row[2] == 'ok' and row[0] is not None:
            series[session['date']] = row[0]
        elif row:
            series.pop(session['date'], None)
    return series


def comparison(flow, window):
    if len(window) != LOOKBACK or any(x not in flow for x in window):
        return None
    values = [flow[day] for day in window]
    typical = median(abs(value) for value in values)
    return {'days': len(values), 'typical_absolute': typical, 'mean': mean(values), 'deviation': stdev(values),
            'start': window[0], 'end': window[-1]}


def analogues(fund, flow, tri, as_of, sign, condition=None):
    days = sorted(day for day in tri if day <= as_of)
    last_allowed = len(days)-1
    cases = []
    # Latest prior matches first. The matching and embargo never look at the return magnitudes.
    for i in range(len(days)-HORIZON-1, LOOKBACK-1, -1):
        day, end = days[i], days[i+HORIZON]
        if i+HORIZON > last_allowed or day >= as_of or day not in flow or flow[day]*sign <= 0:
            continue
        baseline = comparison(flow, days[i-LOOKBACK:i])
        if not baseline or not baseline['deviation']:
            continue
        z = (flow[day]-baseline['mean'])/baseline['deviation']
        if z*sign < ANALOG_Z:
            continue
        if condition is not None and not condition(day):
            continue
        prices = [[item, 100*(tri[item]/tri[day]-1)] for item in days[i:i+HORIZON+1]]
        cases.append({'fund':fund, 'date':day, 'flow':flow[day], 'z':z, 'prices':prices, 'end':end})
        last_allowed = i-1
    return cases


def describe_analogues(cases, source):
    return {'count':len(cases), 'positive':sum(row['prices'][-1][1]>0 for row in cases),
            'negative':sum(row['prices'][-1][1]<0 for row in cases), 'most_recent':cases[0] if cases else None,
            'source':source, 'first':cases[-1]['date'] if cases else None,
            'last':cases[0]['date'] if cases else None, 'threshold':ANALOG_Z, 'sessions':HORIZON}


def featured_holdings(fund, exposure):
    records = []
    for row in exposure.get('rows', []):
        name = row['name']
        japanese, symbol = COMPANIES.get(name.casefold(), (equity_name(name) or name, row.get('ticker')))
        for part in row.get('contributions', []):
            if part['ticker'] == fund and part['weight_pct'] > 0 and part['estimated']:
                records.append({'name':japanese, 'symbol':symbol, 'company':name, 'fund':fund,
                                'weight':part['weight_pct'], 'estimated':part['estimated']})
    return sorted(records,key=lambda row: abs(row['estimated']),reverse=True)[:2]


def yen(brief, value):
    target = date.fromisoformat(brief['as_of'])
    rate = next((row for row in brief['context'] if row['unit']=='JPY/USD'
                 and isfinite(row['value']) and row['value']>0
                 and 0 <= (target-date.fromisoformat(row['as_of'])).days <= 7),None)
    if rate is None:
        return None
    return {'value':value*rate['value'], 'date':rate['as_of'], 'rate':rate['value'], 'source':rate['source']}


def episode(brief, etfs, exposure, fund, profile, index):
    day = brief['as_of']
    current = etfs['sessions'][-1]['funds']
    amount, rate, status, *_ = current[fund]
    if status != 'ok' or amount is None:
        raise ValueError('Video subject does not have an eligible current flow')
    label = etfs['labels'][fund]
    raw_name = label.get('name') or fund
    display = fund_label(fund, etfs['labels'])
    name = display.removeprefix(f'{fund}（').removesuffix('）')
    flow = observed_flows(fund, etfs, profile)
    tri = index.get('points', {})
    # Current analysis stops on the edition date even when the market source has newer sessions.
    calendar = sorted(set(tri) | set(dict(etfs['profiles'].get('SPY', {}).get('daily', []))) | {day})
    previous_days = [item for item in calendar if item<day][-LOOKBACK:]
    baseline = comparison(flow, previous_days)
    if baseline is not None:
        typical = baseline['typical_absolute']
        baseline['ratio'] = abs(amount)/typical if typical else None
        baseline['z'] = (amount-baseline['mean'])/baseline['deviation'] if baseline['deviation'] else None
    sign = -1 if amount < 0 else 1 if amount > 0 else 0
    cases = analogues(fund, flow, tri, day, sign)
    peer = None
    if fund in PEERS:
        other, scope = PEERS[fund]
        row = current.get(other)
        if row and row[2]=='ok' and row[0] is not None:
            peer = {'fund':other, 'scope':scope, 'amount':row[0], 'display':fund_label(other, etfs['labels'])}
    return {'fund':fund, 'name':name, 'display':display, 'label':raw_name, 'date':day, 'amount':amount, 'rate':rate,
            'classification':'estimated', 'counterparty':'unverified', 'yen':yen(brief,amount),
            'baseline':baseline, 'companies':featured_holdings(fund,exposure), 'peer':peer,
            'historical':describe_analogues(cases,index.get('source')),
            'fund_source':FUND_PAGE+fund.lower(), 'flow_source':brief['source_edition'], 'holdings_source':SEC}
