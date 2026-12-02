"""Estimate Taipei Exchange ETF subscriptions from dated official units and NAV."""
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from urllib.parse import urlencode

from gcfi.data import download, number
from gcfi.taiwan import CREDIT, NAV, TPEX, nav_rows, quote_rows
from gcfi.unit_flows import Units, estimate

WATCH = {
    '00679B': '元大・米国20年超国債ETF', '00687B': '国泰・米国20年超国債ETF',
    '00720B': '元大・米国投資適格社債ETF', '00751B': '元大・米国高格付け社債ETF',
    '00877': '復華・中国5G関連株ETF', '00887': '永豊・中国テクノロジー株ETF',
    '00888': '永豊・台湾ESG株ETF', '00928': '中信・台湾店頭ESG株ETF',
    '00955': '中信・日本商社株ETF', '00987B': '野村・豪州10年超国債ETF',
}
ASSETS = {'00679B':'government','00687B':'government','00720B':'corporate','00751B':'corporate','00987B':'government',
          '00877':'equity','00887':'equity','00888':'equity','00928':'equity','00955':'equity'}
ARCHIVE = 'https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes?'
ARCHIVE_TERMS = 'https://data.gov.tw/dataset/11370'


def earlier_weekday(day):
    previous = date.fromisoformat(day) - timedelta(days=1)
    while previous.weekday() >= 5:
        previous -= timedelta(days=1)
    return previous.isoformat()


def source_url(day):
    return ARCHIVE + urlencode({'date': day.replace('-', '/'), 'response': 'json', 'type': 'DailyClose'})


def past_units(payload, day, codes=WATCH):
    if payload.get('date') != day.replace('-', '') or payload.get('stat') != 'ok':
        raise ValueError('No exact official prior TPEx trading-day snapshot')
    tables = [table for table in payload['tables'] if table['title'] == '上櫃股票行情']
    if len(tables) != 1 or tables[0]['date'].replace('/', '') != str(int(day[:4])-1911)+day[5:7]+day[8:]:
        raise ValueError('TPEx historical period differs from the requested day')
    table, = tables
    fields = ['代號', '發行股數', '收盤', '次日 參考價']
    positions = [table['fields'].index(key) for key in fields]
    result = {}
    for raw in table['data']:
        code, units, price, next_price = (raw[pos] for pos in positions)
        if code not in codes:
            continue
        u, p, next_p = number(units), number(price), number(next_price)
        if code in result:
            raise ValueError('Duplicate fund in TPEx prior snapshot')
        if u and u > 0 and u.is_integer() and p and p > 0 and next_p and next_p > 0:
            result[code] = [int(u), p, next_p]
    if not result:
        raise ValueError('No eligible ETF units in TPEx historical snapshot')
    return result


def marks(rows, codes=WATCH):
    return {code: list(nav) for code in codes if (nav := rows.get(code)) is not None}


def traded_etfs(rows):
    return {code for code, row in rows.items()
            if row.get('type') == 'ETF' or code in WATCH or ('type' not in row and code.startswith('00'))}


def unit_signature(rows):
    marks = sorted((code, rows[code].get('units_observed')) for code in traded_etfs(rows))
    return sha256(json.dumps(marks, separators=(',', ':')).encode()).hexdigest()


def units_changed(today, prior):
    try:
        body, _ = download(TPEX, 60, timeout=8, max_attempts=1)
        result = quote_rows(json.loads(body), 'tpex', today)
        return (result['date'] == prior.get('date') and prior.get('unit_signature') is not None
                and unit_signature(result['rows']) != prior['unit_signature'])
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'TPEx dated unit probe: {error}')
        return False


def nav_changed(today, prior, eligible=None):
    try:
        body, _ = download(NAV, 0, timeout=8, max_attempts=1)
        fresh = marks(nav_rows(body, today), eligible or prior or WATCH)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'TPEx flow NAV probe: {error}')
        return False
    return bool(fresh) and fresh != prior


def archived_quotes(day, snapshot, names, nav_marks):
    return {code: {'type':'ETF', 'name':names[code]['name'], 'units_observed':units, 'close':close,
                   'nav':nav_marks.get(code)}
            for code, (units,close,_) in snapshot.items() if code in names and nav_marks.get(code,[None])[0]==day}


def calculate(day, current, previous):
    output = []
    session = date.fromisoformat(day)
    prior_session = date.fromisoformat(earlier_weekday(day))
    for code in sorted(traded_etfs(current)):
        info = current[code]
        name = WATCH.get(code) or info.get('name') or code
        nav = info.get('nav')
        units = info.get('units_observed')
        close = info.get('close')
        if not units or not close or not nav or nav[0] != day or code not in previous:
            continue
        start, last_close, adjusted_close = previous[code]
        # A changed official reference can signal a split, rights event or dividend.
        # Leave unusual jumps unestimated if an issuer event cannot be ruled out.
        if (adjusted_close != last_close or abs(units / start - 1) >= .2
                or abs(close / last_close - 1) >= .2 or abs(nav[1] / close - 1) >= .2):
            continue
        instrument = f'TPEX:ETF:{code}'
        estimate_row = estimate(Units(instrument, prior_session, 'TWD', start), Units(instrument, session, 'TWD', units),
                                prior_session, nav[1], date.fromisoformat(nav[0]), 'TWD')
        if estimate_row is None:
            continue
        output.append({'ticker': code, 'name': name, 'units_prior': start, 'units': units,
                       'nav': nav[1], 'net_units': estimate_row['net_units'], 'twd': estimate_row['amount']})
    return output


def collect(regional, old):
    market = regional.get('markets', {}).get('tpex', {})
    day = market.get('date')
    raw = market.get('rows', {})
    nav_marks = marks({code: row.get('nav') for code, row in raw.items()}, sorted(traded_etfs(raw)))
    source_status = regional.get('source_status', {})
    quote, nav = (source_status.get(key, {}) for key in ('tpex', 'nav'))
    previous = earlier_weekday(day) if day else None
    url = source_url(previous) if previous else None
    result = {'method': 'units_delta_x_close_nav', 'date': day, 'prior_date': previous, 'rows': [],
              'nav_marks': nav_marks, 'prior_units': {}, 'date_received_at': quote.get('received_at'),
              'eligible_codes':sorted(traded_etfs(raw)), 'unit_signature':unit_signature(raw) if day else None,
              'nav_received_at': nav.get('received_at'), 'prior_received_at': None,
              'archive': url, 'archive_terms': ARCHIVE_TERMS, 'quote': CREDIT['tpex'][3],
              'quote_terms': CREDIT['tpex'][2], 'nav': NAV, 'nav_terms': CREDIT['nav'][2], 'status': 'missing',
              'backfill': None}
    if not url or not any(mark[0] in {day,previous} for mark in nav_marks.values()):
        return result
    try:
        if market.get('stale') or nav.get('status') == 'stale':
            raise ValueError('Official quote or NAV is currently unavailable')
        body, retrieved = download(url, 12*3600, timeout=12, max_attempts=1)
        old_units = past_units(json.loads(body), previous, nav_marks)
        result.update(prior_units=old_units, prior_received_at=retrieved,
                      rows=calculate(day, raw, old_units), status='fetched')
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        print(f'TPEx daily-flow estimates: {error}')
        if old.get('rows') and old.get('date') == day:
            return {**old, 'status': 'stale'}
        return result
    # Bond and international funds often publish NAV a day after domestic
    # funds. Complete that older session using two exact official snapshots.
    older_quotes = archived_quotes(previous, old_units, raw, nav_marks)
    if not older_quotes:
        return result
    start = earlier_weekday(previous)
    archive = source_url(start)
    try:
        body, received = download(archive, 12*3600, timeout=12, max_attempts=1)
        beginning = past_units(json.loads(body), start, older_quotes)
        result['backfill'] = {'date':previous, 'prior_date':start, 'archive':archive,
                              'prior_received_at':received, 'prior_units':beginning,
                              'rows':calculate(previous, older_quotes, beginning)}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        print(f'TPEx delayed NAV backfill: {error}')
    return result


def verify(doc, regional):
    market = regional.get('markets', {}).get('tpex', {})
    day = market.get('date')
    if (doc['method'] != 'units_delta_x_close_nav' or doc['date'] != day
            or doc['quote'] != CREDIT['tpex'][3] or doc['quote_terms'] != CREDIT['tpex'][2]
            or doc['nav'] != NAV or doc['nav_terms'] != CREDIT['nav'][2]
            or doc['archive_terms'] != ARCHIVE_TERMS
            or doc['prior_date'] != (earlier_weekday(day) if day else None)
            or doc['archive'] != (source_url(doc['prior_date']) if day else None)):
        raise ValueError('Invalid TPEx ETF share and NAV attribution')
    if doc['status'] == 'fetched':
        if doc['rows'] != calculate(day, market['rows'], doc['prior_units']) or not doc['prior_received_at']:
            raise ValueError('Published TPEx shares and NAV do not reproduce ETF estimates')
    elif doc['status'] == 'stale':
        for row in doc['rows']:
            if (row['ticker'] not in traded_etfs(market['rows']) or row['units']-row['units_prior'] != row['net_units']
                    or float(round(Decimal(str(row['nav'])) * row['net_units'], 2)) != row['twd']):
                raise ValueError('Invalid archived TPEx estimate')
    elif doc['status'] != 'missing' or doc['rows']:
        raise ValueError('Missing observations produced TPEx estimates')
    if backfill := doc.get('backfill'):
        older = backfill['date']
        reconstructed = archived_quotes(older, doc['prior_units'], market['rows'], doc['nav_marks'])
        start = earlier_weekday(older)
        if (older!=doc['prior_date'] or backfill['prior_date']!=start or backfill['archive']!=source_url(start)
                or not backfill['prior_received_at']
                or backfill['rows']!=calculate(older,reconstructed,backfill['prior_units'])):
            raise ValueError('TPEx delayed NAV estimate is not reproducible')
