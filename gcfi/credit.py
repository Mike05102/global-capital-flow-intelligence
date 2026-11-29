"""Board of Governors' monthly calculated Gilchrist–Zakrajšek credit indicators."""
import csv
import io
from calendar import monthrange
from datetime import date

from gcfi.data import download, number, observation

SOURCE = 'https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv'
RELEASE = ('https://www.federalreserve.gov/econres/notes/feds-notes/'
           'updating-the-recession-risk-and-the-excess-bond-premium-20161006.html')
TERMS = 'https://www.federalreserve.gov/disclaimer.htm'
SERIES = {'gz_spread': ('fed-gz-spread', '米社債 GZ 信用スプレッド'),
          'ebp': ('fed-ebp', '米社債 超過債券プレミアム（EBP）')}


def credit_rows(body, today, retrieved):
    reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    if reader.fieldnames != ['date', 'gz_spread', 'ebp', 'est_prob']:
        raise ValueError('FRB credit CSV format changed')
    points = {}
    for row in reader:
        begin = date.fromisoformat(row['date'])
        end = begin.replace(day=monthrange(begin.year, begin.month)[1])
        if begin.day != 1 or begin in points or end > today:
            raise ValueError('Unexpected FRB credit observation date')
        values = {}
        for field in SERIES:
            value = number(row[field])
            if value is None and row[field].strip() not in {'', '.', 'NA'}:
                raise ValueError('Unrecognized FRB credit value')
            values[field] = observation(end.isoformat(), retrieved, SOURCE, start=begin.isoformat(), value=value)
        points[begin] = values
    if len(points) < 120:
        raise ValueError('Truncated FRB credit history')
    return {field: [points[month][field] for month in sorted(points)] for field in SERIES}


def collect_credit(today):
    body, retrieved = download(SOURCE, 24 * 3600, stale_on_error=21 * 86400,
                               timeout=12, max_attempts=2)
    rows = credit_rows(body, today, retrieved)
    return {key: {'id': key, 'name': name, 'group': '米社債', 'kind': 'credit',
                  'unit': 'pp', 'source': '米連邦準備制度理事会', 'source_page': RELEASE,
                  'rows': rows[field]} for field, (key, name) in SERIES.items()}
