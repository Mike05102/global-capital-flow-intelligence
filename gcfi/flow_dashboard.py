"""Point-in-time inputs for the flow dashboard and its video edition."""
from collections import defaultdict
import csv
from datetime import date, timedelta
import io
import json
from math import fsum
from pathlib import Path

from gcfi.data import FRED, download, number
from gcfi.names import fund_label

ASSESSMENT_RATE = .02
FRED_PAGE = 'https://fred.stlouisfed.org/series/'
FED_TERMS = 'https://www.federalreserve.gov/disclaimer.htm'
FLOW_CONTEXT_URL = 'https://mike05102.github.io/global-capital-flow-intelligence/flow-context.json'
QUARTERLY = {
    'BOGZ1FU634090005Q': '米国MMFの金融資産取引',
    'BOGZ1FU633061105Q': '米国MMFの米国債純取得',
    'BOGZ1FU564022005Q': '米国ETFの債券純取得',
    'BOGZ1FU654090000Q': '米国投資信託の金融資産取引',
    'BOGZ1FU864090005Q': '米国ファンド・ヘッジファンド等の金融資産取引',
}


def valid_flow(row):
    return row[0] if row and row[2] == 'ok' and row[0] is not None else None


def aum_range(row, minimum=ASSESSMENT_RATE):
    flow = valid_flow(row)
    rate = row[1] if row else None
    if not flow or rate is None or abs(rate) < minimum or flow * rate <= 0:
        return None
    amount, magnitude = 100 * abs(flow), abs(rate)
    return [amount / magnitude, amount / (magnitude + .005), amount / (magnitude - .005)]


def summarize(entries, labels, dimension):
    groups = defaultdict(list)
    for ticker, value in entries.items():
        groups[labels[ticker].get(dimension) or '分類未確認'].append(value)
    return sorted(({'name': name, 'net': fsum(values), 'in': fsum(v for v in values if v > 0),
                    'out': fsum(v for v in values if v < 0), 'n': len(values)}
                   for name, values in groups.items()), key=lambda row: (-abs(row['net']), row['name']))


def market_edition(etfs, calendar, histories=None):
    labels, sessions = etfs['labels'], etfs['sessions']
    if not sessions:
        return None
    latest = sessions[-1]
    days = sorted(set(calendar) | {row['date'] for row in sessions})
    by_date = {row['date']: row for row in sessions}
    previous = max((day for day in days if day < latest['date']), default=None)

    def eligible(row):
        return {ticker: value for ticker, raw in row['funds'].items()
                if (value := valid_flow(raw)) is not None}

    current = eligible(latest)
    before = eligible(by_date[previous]) if previous in by_date else {}
    if not current:
        return None
    rises = sorted((t for t,v in current.items() if v > 0), key=lambda t: (-current[t], t))
    falls = sorted((t for t,v in current.items() if v < 0), key=lambda t: (current[t], t))
    cohort = falls[:10] + rises[:10]
    focus = max(cohort, key=lambda ticker: abs(current[ticker]), default=max(current,key=lambda t:abs(current[t])))
    recent = sessions[-8:]
    tape = []
    for session in recent:
        funds = session['funds']
        totals = eligible(session)
        tape.append({'date': session['date'], 'net': fsum(totals.values()) if totals else None,
                     'funds': {ticker: {'flow': valid_flow(funds.get(ticker)),
                                       'aum': aum_range(funds.get(ticker))}
                               for ticker in cohort}})
    groups = {}
    for dimension in ('region_ja','sector_ja','segment_ja','asset_ja'):
        now = summarize(current,labels,dimension)
        groups[dimension] = [group for group in now if group['name'] != '分類未確認'][:5]

    def fund(ticker):
        prior = before.get(ticker)
        return {'ticker':ticker,'name':fund_label(ticker,labels),'flow':current[ticker],
                'before':prior,'change':current[ticker]-prior if prior is not None else None,
                'aum':aum_range(latest['funds'][ticker])}

    comparable = current.keys() & before.keys()
    matched_change = fsum(current[t] - before[t] for t in comparable) if comparable else None
    period_example = None
    if histories:
        as_of = date.fromisoformat(latest['date'])
        spans = {weeks:[day for day in days if (as_of-timedelta(weeks=weeks)).isoformat()<day<=latest['date']]
                 for weeks in (1,4,13)}
        complete = []
        for ticker, source in histories.items():
            if ticker not in current:
                continue
            points_by_day = dict(source['daily'])
            figures = {}
            for weeks, period in spans.items():
                points = [valid_flow(by_date[day]['funds'][ticker]) if ticker in by_date.get(day,{}).get('funds',{}) else points_by_day.get(day)
                          for day in period]
                if period and days[0] <= (as_of-timedelta(weeks=weeks)).isoformat() and None not in points:
                    figures[str(weeks)] = fsum(points)
            if len(figures)==len(spans):
                complete.append((ticker,figures))
        if complete:
            code,figures = max(complete,key=lambda pair:(any(v<0 for v in pair[1].values())
                                                         and any(v>0 for v in pair[1].values()),
                                                         abs(current[pair[0]]),pair[0]))
            period_example = {'ticker':code,'name':fund_label(code,labels),'values':figures}
    return {'schema':'market-map-v1','date':latest['date'],'prior':previous,'coverage':len(current),
            'net':fsum(current.values()),'gross_in':fsum(v for v in current.values() if v>0),
            'gross_out':fsum(v for v in current.values() if v<0),'change':matched_change,
            'change_n':len(comparable),'groups':groups,'focus':fund(focus),
            'leaders':{'in':[fund(t) for t in rises[:4]],'out':[fund(t) for t in falls[:4]]},
            'cohort':{'out':falls[:10],'in':rises[:10]},
            'names':{t:fund_label(t,labels) for t in cohort},
            'classification':{t:{key:labels[t].get(key) for key in ('region_ja','sector_ja','segment_ja')} for t in cohort},
            'period_example':period_example,
            'tape':tape,
            'source':etfs['credit']['page'],'source_edition':latest['source']}


def parse_quarterly(body, today):
    csv_data = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    columns = csv_data.fieldnames or []
    if not columns or columns[0] not in {'observation_date','DATE'} or not set(QUARTERLY).issubset(columns):
        raise ValueError('Unexpected Federal Reserve quarterly export')
    result = {code: [] for code in QUARTERLY}
    seen = set()
    for record in csv_data:
        first = date.fromisoformat(record[columns[0]])
        if first.day != 1 or first.month not in {1,4,7,10} or first in seen:
            raise ValueError('Invalid quarterly observation dates')
        seen.add(first)
        end = date(first.year+(first.month == 10), (first.month+2)%12+1, 1)-timedelta(days=1)
        if end > today:
            continue
        for code in QUARTERLY:
            raw = record[code]
            value = number(raw)
            if value is None and raw not in {'', '.', 'NA'}:
                raise ValueError('Invalid Federal Reserve observation')
            result[code].append([end.isoformat(),value*1e6 if value is not None else None])
    if any(sum(value is not None for _,value in values)<8 for values in result.values()):
        raise ValueError('Insufficient Federal Reserve quarterly coverage')
    return result


def fed_quarterly(today):
    endpoint = FRED + ','.join(QUARTERLY) + '&cosd=2016-01-01'
    try:
        body, retrieved, outcome = download(endpoint, 86400, timeout=12, max_attempts=2,
                                            stale_on_error=21*86400, with_outcome=True)
        series = parse_quarterly(body,today)
    except (OSError, ValueError, KeyError) as exc:
        print(f'FRB quarterly: {exc}')
        archive = json.loads(Path('data/public-z1-flows.json').read_text())
        try:
            previous, _ = download(FLOW_CONTEXT_URL, 0, timeout=5, max_attempts=1)
            archive.extend(json.loads(previous)['references'])
        except (OSError, ValueError, KeyError):
            pass
        valid = {}
        for row in archive:
            key = row.get('id')
            if key in QUARTERLY and row.get('source')==FRED_PAGE+key and row.get('frequency')=='四半期':
                known = valid.get(key)
                if not known or row['retrieved_at']>known['retrieved_at']:
                    valid[key] = {**row,'archived':True}
        return list(valid.values())
    return [{'id':code,'name':name,'frequency':'四半期','basis':'資産の純取得等・非季節調整','currency':'USD',
             'source':FRED_PAGE+code,'retrieved_at':retrieved,'values':series[code],
             'terms':FED_TERMS,'archived':outcome=='stale'} for code,name in QUARTERLY.items()]


def compatible_history(items):
    keys = {'mmf-institutional-prime','mmf-retail-prime','mmf-total'}
    tic_labels = {'tic-1-99990-total':'米財務省TIC・海外公的機関の対米長期証券純取得',
                  'tic-1-99991-total':'米財務省TIC・海外非公的主体の対米長期証券純取得',
                  'tic-1-82643-total':'米財務省TIC・海外預金取扱機関の対米長期証券純取得',
                  'tic-1-82651-total':'米財務省TIC・海外その他金融機関の対米長期証券純取得',
                  'tic-1-84018-total':'米財務省TIC・ファンド持分の対米純取得'}
    mmf = [(key,item) for key,item in items.items() if item['kind']=='mmf']
    weekly = [(key,item) for key,item in items.items() if item['kind']=='flow']
    selected = weekly + [(key,item) for key,item in mmf if key in keys or item.get('leaf')]
    selected += [(key,items[key]) for key in tic_labels if key in items]
    bases = {'tic':'報告された対米純取得・内訳に重複','mmf':'純設定・解約','flow':'指定報告機関の純取引'}
    return [{'id':key,'name':tic_labels.get(key,item['name']),'frequency':'週次' if item['kind']=='flow' else '月次',
             'basis':bases[item['kind']],
             'currency':item['unit'],'source':item['source_page'],'retrieved_at':item['rows'][-1]['retrieved_at'],
             'published_date':item['rows'][-1].get('published_date'),'published_at':item['rows'][-1].get('published_at'),
             'values':[[row['period_end'],row['net_flow']] for row in item['rows'][-96:]]}
            for key,item in selected]


def write_flow_context(output, market, etfs, returns, today, profiles=None, independent=None):
    latest = etfs['sessions'][-1]['date'] if etfs['sessions'] else ''
    calendar = sorted(day for day in returns.get('SPY',{}).get('points',{}) if day<=latest)[-320:]
    fx = market.get('DEXJPUS',{}).get('rows',[])
    yen = {row['period_end']:row['price'] for row in fx[-180:] if row['status']=='observed' and row['price']>0}
    ecb=(independent or {}).get('ecb',{})
    ecb_yen={day:r['JPY']/r['USD'] for day,r in ecb.get('rows',{}).items()}
    verified = {ticker:{'source':profile['source'],'retrieved_at':profile['retrieved_at'],
                       'values':{day:flow for day,flow in profile['daily'] if day in calendar}}
                for ticker,profile in (profiles or {}).items()
                if ticker in etfs['labels'] and profile.get('daily_single_session')}
    public = {'date':latest,'calendar':calendar,'fx':yen,'ecb_fx':ecb_yen,'ecb_fx_source':ecb.get('page'),
              'verified_fund_flows':verified,
              'fx_source':FRED_PAGE+'DEXJPUS','references':compatible_history(market)+fed_quarterly(today)}
    (output/'flow-context.json').write_text(json.dumps(public,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    return calendar
