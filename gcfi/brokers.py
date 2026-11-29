"""Verify published cash ETF listings without copying broker tables."""
import csv
import io
import json
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

from gcfi.data import download

MONEX = 'https://mxp1.monex.co.jp/pc/pdfroot/public/50/99/Monex_US_LIST.csv'
RAKUTEN = 'https://www.rakuten-sec.co.jp/web/foreign/etf/etf-etn-reit/lineup/0-etf.html'
SYMBOL = re.compile(r'[A-Z0-9][A-Z0-9.-]{0,11}')


def monex_cash(body):
    rows = csv.reader(io.StringIO(body.decode('cp932')))
    stamp = next(rows, [''])[0]
    match = re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日', stamp.strip())
    if not match:
        raise ValueError('Missing Monex list date')
    as_of = date(*(int(value) for value in match.groups())).isoformat()
    listed = {row[0] for row in rows if len(row) >= 5 and row[4].strip() == 'ETF' and SYMBOL.fullmatch(row[0])}
    if len(listed) < 30:
        raise ValueError('Monex ETF list incomplete')
    return listed, as_of


class CashTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.current = None
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.current = ([], set())
            self.anchor = None
        if tag == 'a' and self.current:
            href = urlsplit(dict(attrs).get('href', ''))
            if (href.path == '/web/market/search/us_search/quote.html'
                    and href.hostname in {None, 'www.rakuten-sec.co.jp'}):
                ric = parse_qs(href.query).get('ric', [''])[0]
                self.anchor = (ric.rsplit('.', 1)[0], [])

    def handle_data(self, data):
        if self.current:
            self.current[0].append(data.strip())
        if self.anchor:
            self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor:
            ticker, parts = self.anchor
            if self.current and SYMBOL.fullmatch(ticker) and ''.join(parts).strip() == ticker:
                self.current[1].add(ticker)
            self.anchor = None
        if tag == 'table' and self.current:
            self.tables.append(self.current)
            self.current = None


def rakuten_cash(body):
    parser = CashTable()
    parser.feed(body.decode('utf-8'))
    matches = [tickers for text, tickers in parser.tables if 'コード' in text and '経費率' in text
               and 5 <= len(tickers) <= 100]
    if len(matches) != 1:
        raise ValueError('Rakuten cash ETF subset unavailable')
    return matches[0], None


def collect_brokers(tickers, previous, today):
    definitions = (
        ('monex', 'マネックス証券', MONEX, '公式現物一覧', monex_cash),
        ('rakuten', '楽天証券', RAKUTEN, '現物買付手数料無料の掲載分', rakuten_cash),
    )
    result = {}
    for key, name, url, scope, parser in definitions:
        source = {'name': name, 'url': url, 'scope': scope}
        try:
            body, acquired = download(url, 12 * 3600)
            listed, as_of = parser(body)
            if as_of and date.fromisoformat(as_of) > today:
                raise ValueError('Broker list has a future date')
            result[key] = {**source, 'available': sorted(listed & tickers), 'retrieved_at': acquired,
                           'as_of': as_of, 'status': 'ok'}
        except (URLError, OSError, ValueError) as exc:
            print(f'Broker availability unconfirmed for {key}: {exc}')
            candidates = [previous.get(key, {})]
            if key == 'monex':
                candidates.append(json.loads(Path('data/monex-cash-evidence.json').read_text()))
            recent = []
            for cached in candidates:
                if cached.get('retrieved_at'):
                    acquired = datetime.fromisoformat(cached['retrieved_at']).date()
                    if timedelta(0) <= today - acquired <= timedelta(days=30):
                        recent.append(cached)
            known = max(recent, key=lambda record: record['retrieved_at'], default={})
            result[key] = {**source, **known, 'available': sorted(set(known.get('available', [])) & tickers),
                           'status': 'unavailable'}
    return result
