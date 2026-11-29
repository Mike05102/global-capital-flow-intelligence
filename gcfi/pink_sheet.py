"""Select monthly numerical series from the World Bank Pink Sheet dataset."""
import re
import subprocess
from calendar import month_name, monthrange
from datetime import date, datetime
from urllib.parse import urlsplit

from gcfi.data import download, number, observation

MARKET = 'https://www.worldbank.org/en/research/commodity-markets'
CATALOG = 'https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections'
TERMS = 'https://www.worldbank.org/ext/en/legal/terms-conditions/datasets'
PUBLISHER = 'World Bank · Commodity Prices (Pink Sheet)'
PDF_LINK = re.compile(r'https://thedocs\.worldbank\.org/en/doc/[a-z0-9-]+/related/'
                      r'CMO-Pink-Sheet-([A-Za-z]+)-(\d{4})\.pdf')
MONTHS = {name: i for i, name in enumerate(month_name) if name}
INDICATORS = {
    'Gold': ('gold', '金', '$/toz', '貴金属'),
    'Silver': ('silver', '銀', '$/toz', '貴金属'),
    'Copper': ('copper', '銅', '$/mt', '工業金属'),
    'Maize': ('maize', 'トウモロコシ', '$/mt', '農産物'),
    'Soybeans': ('soybeans', '大豆', '$/mt', '農産物'),
    'Rice, Thailand 5%': ('rice', 'コメ（タイ 5％）', '$/mt', '農産物'),
    'Wheat, U.S., HRW': ('wheat', '小麦（米国 HRW）', '$/mt', '農産物'),
}
MAX_ISSUES = 6


def issues(html, today):
    candidates = {}
    for match in PDF_LINK.finditer(html):
        if match[1] not in MONTHS:
            continue
        month = date(int(match[2]), MONTHS[match[1]], 1)
        if month <= today:
            candidates[month] = match[0]
    return candidates


def decode_report(body):
    if not body.startswith(b'%PDF-'):
        raise ValueError('World Bank report is not a PDF')
    try:
        result = subprocess.run(['pdftotext', '-layout', '-f', '1', '-l', '2', '-', '-'],
                                input=body, capture_output=True, check=True, timeout=20)
    except subprocess.SubprocessError as exc:
        raise ValueError('Cannot read designated World Bank PDF tables') from exc
    return result.stdout.decode('utf-8')


def monthly_rows(text, issue_month, url, retrieved, today):
    pages = [page.splitlines() for page in text.split('\f') if page.strip()]
    rows = {}
    for page in pages:
        title = next((line for line in page if 'World Bank Commodities Price Data (The Pink Sheet)' in line), '')
        timestamp = re.search(r'([A-Za-z]+ \d{1,2}, \d{4})\s*$', title)
        if not timestamp:
            continue
        released = datetime.strptime(timestamp[1], '%B %d, %Y').date()
        if released.replace(day=1) != issue_month or released > today:
            raise ValueError('World Bank issue date disagrees with the publication link')
        index = next(i for i, line in enumerate(page) if 'Monthly Averages' in line and 'Quarterly Averages' in line)
        names, years = page[index+1].split()[-3:], page[index+2].split()[-3:]
        months = [date(int(year), MONTHS[name], 1) for name, year in zip(names, years, strict=True)]
        if len(months) != 3 or months != sorted(set(months)) or months[-1] >= issue_month:
            raise ValueError('World Bank monthly columns are not chronological')
        for line in page[index+3:]:
            for name, (key, _, unit, _) in INDICATORS.items():
                pattern = r'^\s*' + re.escape(name) + r'\s+(?:\*\*\s+)?' + re.escape(unit) + r'\s+'
                if not re.match(pattern, line):
                    continue
                values = line.split()[-3:]
                if key in rows or len(values) != 3:
                    raise ValueError('Unexpected World Bank indicator row')
                records = []
                for start, raw in zip(months, values, strict=True):
                    end = start.replace(day=monthrange(start.year, start.month)[1])
                    value = number(raw)
                    if (value is not None and value <= 0) or (value is None and raw != '..'):
                        raise ValueError('Invalid World Bank monthly price')
                    records.append(observation(end.isoformat(), retrieved, url, start=start.isoformat(),
                                               release=released.isoformat(), currency='USD', price=value))
                rows[key] = records
    if set(rows) != {entry[0] for entry in INDICATORS.values()}:
        raise ValueError('World Bank monthly table lacks expected prices or units')
    return rows


def load_monthly(today):
    site, _ = download(MARKET, 24*3600, stale_on_error=7*86400, timeout=12, max_attempts=2)
    choices = issues(site.decode('utf-8'), today)
    if not choices:
        raise ValueError('No recognized World Bank issue links')
    latest = choices[max(choices)]
    landing = latest.split('/related/', 1)[0] + '/world-bank-commodities-price-data-the-pink-sheet'
    if urlsplit(landing).hostname != 'thedocs.worldbank.org':
        raise ValueError('Unrecognized Bank publication origin')
    try:
        related, _ = download(landing, 24*3600, stale_on_error=7*86400, timeout=12, max_attempts=2)
        choices.update(issues(related.decode('utf-8'), today))
    except OSError as exc:
        print(f'World Bank related issues unavailable: {exc}')
    merged = {entry[0]: {} for entry in INDICATORS.values()}
    for month, url in sorted(choices.items())[-MAX_ISSUES:]:
        try:
            payload, received = download(url, 7*86400, stale_on_error=30*86400, timeout=12, max_attempts=1)
            for name, group in monthly_rows(decode_report(payload), month, url, received, today).items():
                merged[name].update((row['period_end'], row) for row in group)
        except (OSError, ValueError, KeyError, StopIteration, IndexError) as exc:
            print(f'World Bank {month}: {exc}')
    result = {}
    for key, label, unit, group in INDICATORS.values():
        if not merged[key]:
            continue
        identifier = 'wb-' + key
        result[identifier] = {'id': identifier, 'name': f'{label} 月次参考価格', 'group': group,
                              'kind': 'commodity', 'unit': unit.replace('$', 'USD'), 'source': PUBLISHER,
                              'source_page': CATALOG, 'terms': TERMS, 'rows':
                              [merged[key][end] for end in sorted(merged[key])]}
    return result
