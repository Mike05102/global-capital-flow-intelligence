"""EIA daily energy spot reference marks, published in weekly editions."""
import re
from datetime import datetime, timedelta
from html import unescape

from gcfi.data import download, number, observation

COPYRIGHT = 'https://www.eia.gov/about/copyrights_reuse.php'
PETROLEUM = 'https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={}&f=D'
ENERGY = {
    'eia-wti': ('WTI 現物価格', 'USD/bbl', PETROLEUM.format('RWTC'), 'Cushing, OK WTI Spot Price'),
    'eia-brent': ('Brent 現物価格', 'USD/bbl', PETROLEUM.format('RBRTE'), 'Europe Brent Spot Price'),
    'eia-henry': ('Henry Hub 天然ガス現物価格', 'USD/MMBtu',
                  'https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm', 'Henry Hub Natural Gas Spot Price'),
}
WEEK = re.compile(r'(\d{4}) ([A-Za-z]{3})-\s*(\d+)\s+to\s+[A-Za-z]{3}-\s*\d+')


def parse(body, source, label, retrieved, today):
    html = body.decode('utf-8', errors='replace')
    contents = unescape(re.sub(r'<[^>]*>', ' ', html))
    if label not in ' '.join(contents.split()):
        raise ValueError('EIA heading changed')
    edition = re.search(r'(?<!Next )Release Date:\s*(\d{1,2}/\d{1,2}/\d{4})', contents)
    if edition is None:
        raise ValueError('EIA release date unavailable')
    published = datetime.strptime(edition[1], '%m/%d/%Y').date()
    if published > today:
        raise ValueError('Future EIA release date')
    cutoff = today - timedelta(days=3653)
    rows = {}
    weeks = set()
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', html, re.S | re.I):
        cells = [unescape(re.sub(r'<[^>]*>', '', raw)).strip()
                 for raw in re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S | re.I)]
        if not cells:
            continue
        begin = WEEK.fullmatch(cells[0])
        if not begin:
            continue
        if len(cells) != 6:
            raise ValueError('EIA weekly row does not have five day columns')
        monday = datetime.strptime(' '.join(begin.groups()), '%Y %b %d').date()
        if monday.weekday() != 0 or monday in weeks:
            raise ValueError('Unexpected EIA weekday or overlapping weekly rows')
        weeks.add(monday)
        for i, cell in enumerate(cells[1:]):
            day = monday + timedelta(days=i)
            if cutoff <= day <= published:
                # The edition date is available, but the first publication
                # timestamp for each independent daily mark is unknown.
                point = number(cell)
                if cell not in {'', '-', '--', 'NA', 'W'} and point is None:
                    raise ValueError('Unknown EIA price field')
                rows[day] = observation(day.isoformat(), retrieved, source, currency='USD', price=point)
    if len(rows) < 100 or not any(row['status'] == 'observed' for row in rows.values()):
        raise ValueError('Truncated EIA daily history')
    return published.isoformat(), [row for _, row in sorted(rows.items())]


def energy_series(today):
    items = {}
    for key, (name, unit, source, label) in ENERGY.items():
        try:
            body, retrieved = download(source, 12*3600, stale_on_error=14*86400, timeout=12, max_attempts=2)
            edition, rows = parse(body, source, label, retrieved, today)
            items[key] = {'id': key, 'name': name, 'group': 'エネルギー', 'kind': 'spot',
                          'unit': unit, 'source': '米国 EIA', 'source_page': source, 'source_edition': edition,
                          'rows': rows}
        except (ValueError, OSError) as exc:
            print(f'EIA {key}: {exc}')
    return items
