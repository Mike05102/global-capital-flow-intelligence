"""Official liquidity indicators. Amounts are balances or operation results."""
import calendar
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser

from gcfi.data import dedupe, download, number, observation

H6 = 'https://www.federalreserve.gov/releases/h6/current/default.htm'
RRP_PAGE = 'https://www.newyorkfed.org/markets/desk-operations/reverse-repo'
RRP_API = 'https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json'


class RetailTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_table = False
        self.column = None
        self.parts = []
        self.dates = {}
        self.amounts = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'table':
            self.in_table = attrs.get('id') == 't3tg1'
        if not self.in_table or tag not in {'th', 'td'}:
            return
        headers = attrs.get('headers', '').split()
        row = attrs.get('id', '') if tag == 'th' else next((h for h in headers if h.startswith('t3tg1r')), '')
        if re.fullmatch(r't3tg1r\d+', row):
            if tag == 'th' and 't3tg1a1' in headers:
                self.column = (self.dates, row)
            elif tag == 'td' and 't3tg1b3' in headers:
                self.column = (self.amounts, row)

    def handle_data(self, data):
        if self.column:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.column and tag in {'td', 'th'}:
            column, row = self.column
            column[row] = ''.join(self.parts).strip()
            self.parts.clear()
            self.column = None
        if tag == 'table':
            self.in_table = False


def parse_h6(body, retrieved, today):
    page = body.decode('utf-8')
    release = re.search(r'Release Date:\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})', page)
    if not release or 'Not Seasonally Adjusted Components of M1 and M2. Billions of dollars.' not in page:
        raise ValueError('H.6 release date or units changed')
    edition = datetime.strptime(release[1], '%B %d, %Y').date()
    parser = RetailTable()
    parser.feed(page)
    rows = []
    for key, label in parser.dates.items():
        month, year = label.replace('.', '').split()
        month = datetime.strptime(month[:3], '%b').month
        year = int(year)
        end = date(year, month, calendar.monthrange(year, month)[1])
        amount = number(parser.amounts.get(key))
        if end > edition or edition > today:
            raise ValueError('Invalid H.6 observation or release date')
        rows.append(observation(end.isoformat(), retrieved, H6, start=end.replace(day=1).isoformat(),
                                release=edition.isoformat(), currency='USD',
                                value=round(amount * 1e9) if amount is not None else None))
    if len(rows) < 12 or not any(row['value'] is not None for row in rows):
        raise ValueError('H.6 retail MMF table incomplete')
    return dedupe(rows)


def parse_rrp(body, retrieved, url, today):
    entries = json.loads(body)['repo']['operations']
    rows = []
    ids = set()
    for entry in entries:
        if entry['operationType'] != 'Reverse Repo':
            continue
        key = entry['operationId']
        day = date.fromisoformat(entry['operationDate'])
        amount = entry['totalAmtAccepted']
        if key in ids or day > today or type(amount) is not int or amount < 0:
            raise ValueError('Invalid NY Fed RRP operation')
        ids.add(key)
        row = observation(day.isoformat(), retrieved, url, currency='USD', value=amount)
        row['operation_id'] = key
        rows.append(row)
    if len(rows) < 100:
        raise ValueError('NY Fed RRP history incomplete')
    # Dates can have multiple operations. Key the historical series by date
    # and explicitly sum the accepted amounts of distinct operations.
    totals = {}
    for row in rows:
        day = row['period_end']
        if day not in totals:
            totals[day] = {**row, 'operation_ids': []}
            del totals[day]['operation_id']
            totals[day]['value'] = 0
        totals[day]['operation_ids'].append(row['operation_id'])
        totals[day]['value'] += row['value']
    return [totals[day] for day in sorted(totals)]


def federal_retail(today):
    body, retrieved = download(H6, 12 * 3600)
    return parse_h6(body, retrieved, today)


def reverse_repo(today):
    url = (f'{RRP_API}?startDate={today.year - 1}-01-01&endDate={today.isoformat()}'
           '&operationType=Reverse%20Repo')
    body, retrieved = download(url, 3600)
    return parse_rrp(body, retrieved, url, today)


LIQUIDITY = [
    ('frb-retail-mmf', 'FRB H.6', '個人向け MMF 残高', H6, '月次', 62, federal_retail,
     '月平均・季節調整前。FRB の定義に基づく個人向け残高。SEC の月末純資産や純設定額とは定義が異なります。'),
    ('nyfed-rrp', 'NY Fed', 'リバースレポ落札額', RRP_PAGE, '営業日', 6, reverse_repo,
     'ニューヨーク連銀オペの落札額を実施日ごとに集計。MMF のみの取引や純設定額を表す系列ではありません。'),
]
