"""A separate, licensed nowcast of priority ETF holdings changes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from gcfi.data import download, utc_now
from gcfi.etf_source import LIVE, finite
from gcfi.market_calendar import expected
from gcfi import tpex_flows

FILE = 'priority-etf.json'
PUBLIC = LIVE.rsplit('/', 1)[0] + '/' + FILE
ORIGIN = 'https://cryptokeyhole.com'
LICENSE = 'https://creativecommons.org/licenses/by/4.0/'
TERMS = ORIGIN + '/methodology/#licence'
WINDOW = 24
SCALES = {'Daily net flow by fund, in US$ millions': 1_000_000,
          'Daily net flow by fund, in US$ thousands': 1_000}
GROUPS = {
    'bitcoin': ('ビットコイン', ''),
    'ethereum': ('イーサリアム', 'ethereum/'),
    'solana': ('ソラナ', 'solana/'),
    'xrp': ('XRP', 'xrp/'),
    'litecoin': ('ライトコイン', 'litecoin/'),
    'chainlink': ('チェーンリンク', 'chainlink/'),
}
WATCH = {
    'IHI': '米国医療機器株ETF', 'IBIT': 'ビットコイン現物ETF',
    'SPY': '米国S&P500 ETF', 'VOO': '米国S&P500 ETF', 'VTI': '米国株式市場全体ETF',
    'QQQ': 'NASDAQ100 ETF', 'EFA': '先進国株ETF（米国・カナダ除く）',
    'EEM': '新興国株ETF', 'SOXX': '米国半導体株ETF', 'SMH': '半導体株ETF',
    'AIQ': 'AI・関連技術株ETF', 'BOTZ': 'ロボット・AI株ETF', 'XLF': '米国金融株ETF',
    'KBE': '米国銀行株ETF', 'XLE': '米国エネルギー株ETF', 'XOP': '米国石油・ガス開発株ETF',
    'ITA': '米国航空宇宙・防衛株ETF', 'PPA': '米国航空宇宙・防衛株ETF',
    'TLT': '米国20年超国債ETF', 'IEF': '米国7〜10年国債ETF', 'AGG': '米国総合債券ETF',
    'GLD': '金現物連動ETF', 'IAU': '金現物連動ETF', 'SLV': '銀現物連動ETF',
    'GBTC': 'ビットコイン現物ETF', 'BTC': 'ビットコイン現物ETF',
    'ETH': 'イーサリアム現物ETF', 'ETHE': 'イーサリアム現物ETF',
}
TPEX_SECONDARY = ('00679B', '00687B', '00720B', '00751B')
# The source uses English month abbreviations independent of the runner locale.
MONTHS = {month: index for index, month in enumerate(
    'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(), start=1)}
MISSING = {'…', '·', 'n/a', 'new', '–', '—', ''}
SUCCESS = {'fetched', 'not_modified'}


def page_url(group):
    return ORIGIN + '/etf-flows/' + GROUPS[group][1]


class DailyTable(HTMLParser):
    """Read only the public daily USD table, ignoring the token-unit table."""
    def __init__(self):
        super().__init__()
        self.target = False
        self.table = False
        self.done = False
        self.caption = ''
        self.rows = []
        self.row = None
        self.capture = None
        self.text = []

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        if tag == 'div' and 'ef-unit-usd' in (dict(attrs).get('class') or '').split():
            self.target = True
        if tag == 'table' and self.target:
            self.table = True
        if not self.table:
            return
        if tag == 'tr':
            self.row = []
        elif tag == 'caption' or tag in {'td', 'th'} and self.row is not None:
            self.capture, self.text = tag, []

    def handle_data(self, data):
        if self.capture:
            self.text.append(data)

    def handle_endtag(self, tag):
        if not self.table:
            return
        if tag == self.capture:
            value = ' '.join(''.join(self.text).split())
            if tag == 'caption':
                self.caption = value
            else:
                self.row.append(value)
            self.capture = None
        if tag == 'tr' and self.row:
            self.rows.append(self.row)
            self.row = None
        if tag == 'table':
            self.table, self.done = False, True


def parse(body, today):
    markup = body.decode('utf-8')
    if '/methodology/#licence' not in markup or 'CC BY 4.0' not in markup:
        raise ValueError('CryptoKeyhole reuse attribution unavailable')
    table = DailyTable()
    table.feed(markup)
    if table.caption not in SCALES or not table.done or len(table.rows) < 2:
        raise ValueError('Public CryptoKeyhole daily USD table not found')
    header, *records = table.rows
    tickers = header[1:-1]
    if (header[0] != 'Day' or header[-1] != 'Total' or not tickers
            or len(tickers) != len(set(tickers))
            or not all(re.fullmatch(r'[A-Z][A-Z0-9]{0,7}', ticker) for ticker in tickers)):
        raise ValueError('Unexpected public ETF columns')
    days = {}
    for cells in records[:WINDOW]:
        if len(cells) != len(header):
            raise ValueError('Incomplete CryptoKeyhole row')
        day, month, year = cells[0].split()
        day = date(int(year), MONTHS[month], int(day))
        if day > today or day.weekday() >= 5 or day.isoformat() in days:
            raise ValueError('Unexpected CryptoKeyhole date')
        converted = {}
        for ticker, cell in zip(tickers, cells[1:-1]):
            number = cell.replace('−', '-').replace(',', '')
            if number in MISSING:
                continue
            if not re.fullmatch(r'[+-]?\d+(?:\.\d+)?', number):
                raise ValueError('Unexpected CryptoKeyhole amount')
            converted[ticker] = int(Decimal(number) * SCALES[table.caption])
        days[day.isoformat()] = converted
    return tickers, days


def fetch_group(group, today, prior, root=Path('.cache/source-health')):
    url = page_url(group)
    try:
        raw, retrieved, result = download(url, 0, cache=root / 'priority-http',
                                         timeout=12, max_attempts=1, with_outcome=True)
        tickers, records = parse(raw, today)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'CryptoKeyhole {group}: {error}')
        return {**prior, 'source': url, 'status': 'stale' if prior.get('days') else 'unavailable',
                'tickers': prior.get('tickers', []), 'days': prior.get('days', {})}
    days = {**prior.get('days', {})}
    for day, values in records.items():
        published = days.get(day, {})
        days[day] = {
            ticker: {'usd': value, 'first_seen_at': published.get(ticker, {}).get('first_seen_at', retrieved),
                     'retrieved_at': (published[ticker]['retrieved_at']
                                      if ticker in published and published[ticker]['usd'] == value else retrieved)}
            for ticker, value in values.items()
        }
    return {'source': url, 'status': result, 'retrieved_at': retrieved, 'tickers': tickers,
            'days': {day: days[day] for day in sorted(days)[-WINDOW:]}}


def collect(today, prior, root=Path('.cache/source-health')):
    # Limit parallel connections to one host and back off until the next poll on errors.
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {key: pool.submit(fetch_group, key, today, prior.get(key, {}), root) for key in GROUPS}
        return {key: job.result() for key, job in futures.items()}


def previous():
    try:
        raw, _ = download(PUBLIC, 0, timeout=8, max_attempts=1)
        doc = json.loads(raw)
        return doc if doc.get('schema') == 1 else {}
    except (OSError, ValueError, AttributeError):
        return {}


def publication_changed(feeds, old):
    for key, feed in feeds.items():
        previous_feed = old.get(key, {})
        if (feed['days'] != previous_feed.get('days', {}) or feed['tickers'] != previous_feed.get('tickers', [])
                or (feed['status'] in SUCCESS) != (previous_feed.get('status') in SUCCESS)):
            return True
    return False


def summarize(feeds, funds, now, *, legacy=False):
    latest = expected('nyse', now, None)['latest_expected']
    etfiq = {}
    refs = {}
    descriptions = dict(WATCH)
    if legacy:
        for ticker in ('IHI', 'IBIT'):
            descriptions.pop(ticker)
    for group, feed in feeds.items():
        for ticker in feed['tickers']:
            descriptions[ticker] = f'{GROUPS[group][0]}現物ETF'
            refs[ticker] = (group, {day: {'date': day, **row[ticker]}
                                    for day, row in feed['days'].items() if ticker in row})
    for session in funds['sessions']:
        for ticker in descriptions.keys() & session['funds'].keys():
            value, _, status, *_ = session['funds'][ticker]
            if status == 'ok' and finite(value) is not None:
                etfiq.setdefault(ticker, {})[session['date']] = {
                    'date': session['date'], 'usd': value, 'source': session['source'],
                    'published_at': session.get('published_at'), 'retrieved_at': session['retrieved_at']}
    rows = []
    for ticker, description in descriptions.items():
        group, history = refs.get(ticker, (None, {}))
        estimates = etfiq.get(ticker, {})
        a, b = max(estimates, default=None), max(history, default=None)
        matched = max(estimates.keys() & history.keys(), default=None)
        compare = None if matched is None else {
            'date': matched, 'etfiq_usd': estimates[matched]['usd'], 'reference_usd': history[matched]['usd'],
            'difference': history[matched]['usd'] - estimates[matched]['usd'],
        }
        row = {'ticker': ticker, 'name': description, 'group': group,
                     'in_detail': ticker in funds.get('labels', {}),
                     'estimate': estimates.get(a), 'reference': history.get(b), 'comparison': compare,
                     'state': 'current_estimate' if a == latest and a is not None else
                     'current_reference' if b == latest and b is not None and feeds[group]['status'] in SUCCESS else
                     'delayed' if a or b else 'missing'}
        if not legacy:
            row['formal_name'] = funds.get('labels', {}).get(ticker, {}).get('name')
        rows.append(row)
    counts = {key: sum(row['state'] == key for row in rows)
              for key in ('current_estimate', 'current_reference', 'delayed', 'missing')}
    return {'latest_session': latest, 'rows': rows, 'counts': counts,
            'advanced': sum(row['state'] == 'current_reference' for row in rows)}


def exchange(regional):
    market = regional.get('markets', {}).get('tpex', {})
    status = regional.get('source_status', {}).get('institution', {})
    credit = regional['credit']['institution']
    rows = []
    for code in TPEX_SECONDARY:
        quantities = market.get('rows', {}).get(code, {}).get('net')
        if quantities is not None:
            rows.append({'ticker': code, 'name': tpex_flows.WATCH[code], 'units': quantities[3]})
    return {'date': market.get('date') if rows else None, 'rows': rows,
            'received_at': status.get('received_at'), 'source': credit[3], 'terms': credit[2],
            'archived': status.get('status') == 'stale' or bool(market.get('stale'))}


def export(output, today, funds, regional, feeds=None):
    old = previous()
    if feeds is None:
        feeds = collect(today, old.get('feeds', {}))
    tpex_estimate = tpex_flows.collect(regional, old.get('tpex_estimate', {}))
    now = datetime.now(timezone.utc)
    doc = {'schema': 1, 'checked_at': now.isoformat(), 'terms': TERMS, 'license': LICENSE,
           'publisher': 'CryptoKeyhole', 'feeds': feeds, **summarize(feeds, funds, now),
           'exchange': exchange(regional), 'tpex_estimate': tpex_estimate}
    (output / FILE).write_text(json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    return doc


def verify(doc, funds, regional):
    if (doc['schema'] != 1 or doc['publisher'] != 'CryptoKeyhole'
            or doc['terms'] != TERMS or doc['license'] != LICENSE or set(doc['feeds']) != set(GROUPS)):
        raise ValueError('Invalid priority ETF attribution')
    checked = datetime.fromisoformat(doc['checked_at'])
    if checked.tzinfo is None:
        raise ValueError('Priority ETF check has no time zone')
    legacy = not any('formal_name' in row for row in doc['rows'])
    summary = summarize(doc['feeds'], funds, checked, legacy=legacy)
    if any(doc[key] != value for key, value in summary.items()) or doc['exchange'] != exchange(regional):
        raise ValueError('Published priority ETF sources or classifications disagree')
    tpex_flows.verify(doc['tpex_estimate'], regional)
    for key, feed in doc['feeds'].items():
        if (feed['source'] != page_url(key) or feed['status'] not in SUCCESS | {'stale', 'unavailable'}
                or len(feed['days']) > WINDOW or len(feed['tickers']) != len(set(feed['tickers']))):
            raise ValueError('Invalid priority ETF feed')
        for day, rows in feed['days'].items():
            if date.fromisoformat(day) > checked.date():
                raise ValueError('Future priority ETF observation')
            for value in rows.values():
                if (type(value['usd']) is not int or
                        not datetime.fromisoformat(value['first_seen_at']) <=
                        datetime.fromisoformat(value['retrieved_at']) <= checked):
                    raise ValueError('Invalid priority ETF amount or retrieval time')
