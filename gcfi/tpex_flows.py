"""Estimate Taipei Exchange ETF subscriptions from dated official units and NAV."""
from datetime import date, timedelta
from decimal import Decimal
import json
from urllib.parse import urlencode

from gcfi.data import download, number
from gcfi.taiwan import CREDIT, NAV, nav_rows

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


def past_units(payload, day):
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
        if code not in WATCH:
            continue
        u, p, next_p = number(units), number(price), number(next_price)
        if code in result:
            raise ValueError('Duplicate fund in TPEx prior snapshot')
        if u and u > 0 and u.is_integer() and p and p > 0 and next_p and next_p > 0:
            result[code] = [int(u), p, next_p]
    if not result:
        raise ValueError('No eligible ETF units in TPEx historical snapshot')
    return result


def marks(rows):
    return {code: list(nav) for code in WATCH if (nav := rows.get(code)) is not None}


def nav_changed(today, prior):
    try:
        body, _ = download(NAV, 0, timeout=8, max_attempts=1)
        fresh = marks(nav_rows(body, today))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'TPEx flow NAV probe: {error}')
        return False
    return bool(fresh) and fresh != prior


def calculate(day, current, previous):
    output = []
    for code, name in WATCH.items():
        info = current.get(code, {})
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
        delta = units - start
        twd = float(round(Decimal(str(nav[1])) * delta, 2))
        output.append({'ticker': code, 'name': name, 'units_prior': start, 'units': units,
                       'nav': nav[1], 'net_units': delta, 'twd': twd})
    return output


def collect(regional, old):
    market = regional.get('markets', {}).get('tpex', {})
    day = market.get('date')
    raw = market.get('rows', {})
    nav_marks = marks({code: row.get('nav') for code, row in raw.items()})
    source_status = regional.get('source_status', {})
    quote, nav = (source_status.get(key, {}) for key in ('tpex', 'nav'))
    previous = earlier_weekday(day) if day else None
    url = source_url(previous) if previous else None
    result = {'method': 'units_delta_x_close_nav', 'date': day, 'prior_date': previous, 'rows': [],
              'nav_marks': nav_marks, 'prior_units': {}, 'date_received_at': quote.get('received_at'),
              'nav_received_at': nav.get('received_at'), 'prior_received_at': None,
              'archive': url, 'archive_terms': ARCHIVE_TERMS, 'quote': CREDIT['tpex'][3],
              'quote_terms': CREDIT['tpex'][2], 'nav': NAV, 'nav_terms': CREDIT['nav'][2], 'status': 'missing'}
    if not url or not any(row[0] == day for row in nav_marks.values()):
        return result
    try:
        if market.get('stale') or nav.get('status') == 'stale':
            raise ValueError('Official quote or NAV is currently unavailable')
        body, retrieved = download(url, 12*3600, timeout=12, max_attempts=1)
        old_units = past_units(json.loads(body), previous)
        result.update(prior_units=old_units, prior_received_at=retrieved,
                      rows=calculate(day, raw, old_units), status='fetched')
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        print(f'TPEx daily-flow estimates: {error}')
        if old.get('rows') and old.get('date') == day:
            return {**old, 'status': 'stale'}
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
            if (row['ticker'] not in WATCH or row['units']-row['units_prior'] != row['net_units']
                    or float(round(Decimal(str(row['nav'])) * row['net_units'], 2)) != row['twd']):
                raise ValueError('Invalid archived TPEx estimate')
    elif doc['status'] != 'missing' or doc['rows']:
        raise ValueError('Missing observations produced TPEx estimates')
