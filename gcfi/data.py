"""Bounded ingestion of official public data. Missing source fields stay null."""
import calendar
import csv
import hashlib
import io
import json
import math
import re
import time
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MOF = 'https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv'
MOF_RELEASE = 'https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm'
MOF_LICENSE = 'https://www.mof.go.jp/english/about_mof/notice/index.html'
CFTC_RELEASE = 'https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm'
TIC_TABLE = 'https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table{}.txt'
TIC_TERMS = 'https://www.copyright.gov/title17/92chap1.html#105'
TIC_RELEASE = ('https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/'
               'tic-forms-instructions/securities-a-us-transactions-with-foreign-residents-in-long-term-securities')
TIC_TYPES = {
    1: ('対米', 'for_lt', {'total': '合計', 'treas': '米国債', 'agcy': '米政府機関債',
                            'corp': '米社債など', 'eqty': '米株式'}),
    2: ('米国から対外', 'us_lt', {'total': '合計', 'govt_bond': '外国政府債',
                                  'corp_bond': '外国社債', 'eqty': '外国株式'}),
}
FRED = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id='
PUBLIC_FRED_ARCHIVE = 'https://global-capital-flow-intelligence.pages.dev/series/'
RATES = {
    'DEXJPUS': ('米ドル／円', 'JPY/USD', 'fx'),
    'DEXUSEU': ('ユーロ／米ドル', 'USD/EUR', 'fx'),
    'DEXUSUK': ('英ポンド／米ドル', 'USD/GBP', 'fx'),
    'DEXUSAL': ('豪ドル／米ドル', 'USD/AUD', 'fx'),
    'DEXCAUS': ('米ドル／カナダドル', 'CAD/USD', 'fx'),
    'DEXSZUS': ('米ドル／スイスフラン', 'CHF/USD', 'fx'),
    'DEXCHUS': ('米ドル／人民元', 'CNY/USD', 'fx'),
    'DGS2': ('米国債 2年', '%', 'rate'),
    'DGS10': ('米国債 10年', '%', 'rate'),
    'DGS30': ('米国債 30年', '%', 'rate'),
    'DTB3': ('米国短期国債 3カ月', '%', 'rate'),
}
CFTC_GROUPS = {
    'fut_fin': {'Dealer': 'ディーラー', 'Asset_Mgr': '資産運用会社',
                'Lev_Money': 'レバレッジ資金', 'Other_Rept': 'その他報告対象',
                'NonRept': '報告対象外'},
    'fut_disagg': {'Prod_Merc': '生産・商業事業者', 'Swap': 'スワップディーラー',
                   'M_Money': 'マネージドマネー', 'Other_Rept': 'その他報告対象',
                   'NonRept': '報告対象外'},
}
MOF_COLUMNS = [
    ('out-equity', '対外 株式・投資ファンド持分', 3),
    ('out-long', '対外 中長期債', 6),
    ('out-short', '対外 短期債', 10),
    ('in-equity', '対内 株式・投資ファンド持分', 14),
    ('in-long', '対内 中長期債', 17),
    ('in-short', '対内 短期債', 21),
]
MAX_BYTES = 12 * 1024 * 1024

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def download(url, ttl=0, cache=Path('.cache/http'), *, stale_on_error=0, extra_headers=None,
             timeout=35, max_attempts=3, with_outcome=False):
    def result(body, retrieved, outcome):
        return (body, retrieved, outcome) if with_outcome else (body, retrieved)

    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(url.encode()).hexdigest()
    path = cache / key
    meta_path = cache / (key + '.json')
    meta = json.loads(meta_path.read_text()) if path.exists() and meta_path.exists() else {}
    if meta and time.time() - path.stat().st_mtime < ttl:
        return result(path.read_bytes(), meta['retrieved_at'], 'cache')
    headers = {'User-Agent': 'GCFI/1.0 public statistical dashboard', **(extra_headers or {})}
    if meta.get('etag'):
        headers['If-None-Match'] = meta['etag']
    if meta.get('last_modified'):
        headers['If-Modified-Since'] = meta['last_modified']
    def recover(error):
        if meta and stale_on_error:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(meta['retrieved_at'])
            if age.total_seconds() <= stale_on_error:
                print(f'Reusing validated cache from {meta["retrieved_at"]} after {type(error).__name__}: {url}')
                return result(path.read_bytes(), meta['retrieved_at'], 'stale')
        raise error

    for attempt in range(max_attempts):
        try:
            with urlopen(Request(url, headers=headers), timeout=timeout) as response:
                body = response.read(MAX_BYTES + 1)
                if not body or len(body) > MAX_BYTES:
                    raise ValueError(f'Invalid download size: {url}')
                meta = {'retrieved_at': utc_now(), 'etag': response.headers.get('ETag'),
                        'last_modified': response.headers.get('Last-Modified')}
                temporary = path.with_suffix('.tmp')
                temporary.write_bytes(body)
                temporary.replace(path)
                meta_path.write_text(json.dumps(meta))
                return result(body, meta['retrieved_at'], 'fetched')
        except HTTPError as exc:
            if exc.code == 304 and meta:
                path.touch()
                return result(path.read_bytes(), meta['retrieved_at'], 'not_modified')
            if exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
            if attempt == max_attempts - 1:
                return recover(exc)
            retry_after = exc.headers.get('Retry-After')
            if retry_after:
                # Let the next scheduled run retry rather than ignoring the server.
                return recover(exc)
        except (TimeoutError, URLError) as exc:
            if attempt == max_attempts - 1:
                return recover(exc)
        time.sleep(2 ** (attempt + 1))


def number(raw):
    try:
        value = float(unicodedata.normalize('NFKC', raw).strip().replace(',', '').replace('−', '-'))
        return value if math.isfinite(value) else None
    except (ValueError, TypeError):
        return None


def observation(end, retrieved, source, *, start=None, release=None, currency=None,
                flow=None, price=None, value=None, open_interest=None, holdings=None, holding_value=None):
    measured = any(field is not None for field in (flow, price, value))
    return {'period_start': start or end, 'period_end': end, 'published_date': release,
            'published_at': None, 'retrieved_at': retrieved, 'source_url': source,
            'currency': currency, 'aum': None, 'net_flow': flow, 'flow_rate': None,
            'price': price, 'value': value, 'open_interest': open_interest, 'positions': holdings,
            'holding_value': holding_value,
            'holding_status': 'observed' if holding_value is not None else None,
            'status': 'observed' if measured else 'missing'}


def parse_mof(body, retrieved):
    rows = list(csv.reader(io.StringIO(body.decode('cp932'))))
    heading = ' '.join(cell for row in rows[:5] for cell in row)
    if 'Unit: 100 million Yen' not in heading:
        raise ValueError('MOF unit or header changed')
    updated = re.search(r'Final Update\s+([A-Za-z]+)\s+(\d+)\s*,\s*(\d{4})', heading)
    release = datetime.strptime(' '.join(updated.groups()), '%B %d %Y').date().isoformat() if updated else None
    result = {key: [] for key, _, _ in MOF_COLUMNS}
    for row in rows[14:]:
        if not row:
            continue
        period = unicodedata.normalize('NFKC', row[0]).replace('。', '.')
        match = re.search(r'(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*~\s*(?:(\d{4})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})', period)
        if not match:
            continue
        year, month, day, end_year, end_month, end_day = (int(v) if v else None for v in match.groups())
        start = date(year, month, day)
        end = date(end_year or year + (end_month < month), end_month, end_day)
        if len(row) != 23 or not 0 <= (end - start).days <= 6:
            raise ValueError(f'Unexpected MOF row: {period}')
        for key, _, column in MOF_COLUMNS:
            value = number(row[column])
            result[key].append(observation(end.isoformat(), retrieved, MOF, start=start.isoformat(),
                                           currency='JPY', flow=round(value * 100_000_000) if value is not None else None))
    if any(len(rows) < 52 for rows in result.values()):
        raise ValueError('Incomplete MOF weekly history')
    for values in result.values():
        # The CSV header dates this edition only, and does not date older observations.
        last_date = max(row['period_end'] for row in values)
        for row in values:
            if row['period_end'] == last_date and release and release >= last_date:
                row['published_date'] = release
    return result


def cftc_rows(body):
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        members = [member for member in archive.infolist() if member.filename.lower().endswith('.txt')]
        if len(members) != 1 or members[0].file_size > 24 * 1024 * 1024:
            raise ValueError('Unexpected CFTC archive structure or size')
        content = archive.read(members[0]).decode('utf-8-sig', errors='replace')
    rows = csv.DictReader(io.StringIO(content))
    required = {'Market_and_Exchange_Names', 'Report_Date_as_YYYY-MM-DD',
                'CFTC_Contract_Market_Code', 'Open_Interest_All'}
    if not required.issubset(rows.fieldnames or []):
        raise ValueError('Unexpected CFTC archive columns')
    return rows


def add_cftc(series, family, body, retrieved, url, cutoff):
    for row in cftc_rows(body):
        as_of = date.fromisoformat(row['Report_Date_as_YYYY-MM-DD'].strip()).isoformat()
        if as_of < cutoff:
            continue
        name = row['Market_and_Exchange_Names'].strip()
        market = row['CFTC_Contract_Market_Code'].strip()
        if not re.fullmatch(r'[A-Z0-9+]{1,12}', market):
            raise ValueError(f'Invalid CFTC market code: {market!r}')
        oi = number(row['Open_Interest_All'])
        for prefix, group in CFTC_GROUPS[family].items():
            key = f'{family}-{market}-{prefix}'
            long = number(row.get(f'{prefix}_Positions_Long_All'))
            short = number(row.get(f'{prefix}_Positions_Short_All', row.get(f'{prefix}__Positions_Short_All')))
            net = long - short if long is not None and short is not None else None
            item = series.setdefault(key, {
                'id': key, 'name': name, 'group': group, 'kind': 'position', 'unit': '枚',
                'source': 'CFTC', 'source_page': CFTC_RELEASE, 'rows': [],
            })
            item['rows'].append(observation(as_of, retrieved, url, value=net, open_interest=oi,
                                            holdings={'long': long, 'short': short}))


def parse_tic(body, retrieved, table, cutoff):
    direction, prefix, types = TIC_TYPES[table]
    lines = body.decode('utf-8-sig').splitlines()
    if not any('Millions of dollars' in line for line in lines[:7]):
        raise ValueError('Unexpected TIC reporting unit')
    header = next(i for i, line in enumerate(lines[:12]) if line.startswith('country\t'))
    rows = csv.DictReader(lines[header:], delimiter='\t')
    expected = {'country', 'country_code', 'date'}
    expected.update(f'{prefix}_{kind}_{field}' for kind in types for field in ('pos', 'net'))
    if not expected.issubset(rows.fieldnames or []):
        raise ValueError('Unexpected TIC columns')
    result = {}

    def millions(raw):
        value = number(raw)
        return round(value * 1_000_000) if value is not None else None

    for row in rows:
        month = row.get('date', '')
        if not re.fullmatch(r'\d{4}-\d{2}', month or ''):
            continue
        year, month_number = map(int, month.split('-'))
        end = date(year, month_number, calendar.monthrange(year, month_number)[1]).isoformat()
        if end < cutoff:
            continue
        code = row['country_code'].strip()
        if not re.fullmatch(r'\d{5}', code):
            raise ValueError(f'Invalid TIC country code: {code!r}')
        country = row['country'].strip()
        group = ('aggregate' if country.startswith(('Total ', 'Memo:', 'Of Which: '))
                 or country in {'All Countries', 'Grand Total', 'International'} else 'country')
        for kind, name in types.items():
            key = f'tic-{table}-{code}-{kind}'
            item = result.setdefault(key, {'id': key, 'name': country, 'group': f'{direction} · {name}',
                                            'kind': 'tic', 'unit': 'USD', 'source': '米財務省 TIC',
                                            'source_page': TIC_RELEASE, 'table': table, 'asset': kind,
                                            'geography': group, 'rows': []})
            # No splice with the discontinued Form S. Holdings precede the first
            # comparable transactions in this source.
            flow = millions(row[f'{prefix}_{kind}_net']) if month >= '2023-02' else None
            holding = millions(row[f'{prefix}_{kind}_pos'])
            point=observation(end, retrieved, TIC_TABLE.format(table),
                              start=month + '-01', currency='USD', flow=flow, holding_value=holding)
            valuation=row.get(f'{prefix}_{kind}_valchg')
            if month >= '2023-02' and valuation is not None:
                point['valuation_change']=millions(valuation)
            item['rows'].append(point)
    return result


def parse_fred(body, retrieved, cutoff):
    reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    if not {'observation_date', *RATES}.issubset(reader.fieldnames or []):
        raise ValueError('Unexpected FRED columns')
    series = {key: [] for key in RATES}
    for row in reader:
        iso = date.fromisoformat(row['observation_date']).isoformat()
        if iso < cutoff or date.fromisoformat(iso).weekday() >= 5:
            continue
        if all(number(row[key]) is None for key in RATES):
            continue
        for key, (_, unit, kind) in RATES.items():
            value = number(row[key])
            series[key].append(observation(iso, retrieved, f'https://fred.stlouisfed.org/series/{key}',
                                           currency=unit.split('/')[0] if kind == 'fx' else None,
                                           price=value if kind == 'fx' and value and value > 0 else None,
                                           value=value if kind == 'rate' else None))
    if any(sum(row['status'] == 'observed' for row in rows) < 250 for rows in series.values()):
        raise ValueError('Incomplete FRED history')
    return series


def dedupe(rows):
    by_period = {}
    for row in rows:
        key = row['period_end']
        if key in by_period and by_period[key] != row:
            raise ValueError(f'Conflicting observations at {key}')
        by_period[key] = row
    return [by_period[key] for key in sorted(by_period)]


def archived_fred(cutoff, today):
    def restore(key):
        payload, _=download(f'{PUBLIC_FRED_ARCHIVE}{key}.json',43200,timeout=10,max_attempts=1)
        data=json.loads(payload)
        source=f'https://fred.stlouisfed.org/series/{key}'
        if data['item']['id']!=key or data['item']['source_page']!=source:
            raise ValueError(f'Invalid published FRED archive for {key}')
        rows=[]
        for row in data['rows']:
            day=row['period_end']
            if not cutoff<=day<=today.isoformat():
                continue
            reference,stamp=data['imports'][row['source']]
            if reference!=source or datetime.fromisoformat(stamp).date()>today:
                raise ValueError(f'Invalid archived FRED observation for {key}')
            rows.append(observation(day,stamp,reference,currency=row.get('currency'),price=row.get('price'),value=row.get('value')))
        if sum(row['status']=='observed' for row in rows)<250:
            raise ValueError(f'Incomplete archived FRED observations for {key}')
        return key,rows

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(restore,RATES))


def collect(today, years=10):
    cutoff = (today - timedelta(days=years * 365 + 3)).isoformat()
    series = {}
    body, retrieved = download(MOF, 3600)
    mof = parse_mof(body, retrieved)
    for key, name, _ in MOF_COLUMNS:
        series[key] = {'id': key, 'name': name, 'group': '日本の国際証券投資', 'kind': 'flow',
                       'unit': 'JPY', 'source': '財務省', 'source_page': MOF_RELEASE,
                       'rows': [row for row in mof[key] if row['period_end'] >= cutoff]}
    for family in CFTC_GROUPS:
        for year in range(date.fromisoformat(cutoff).year, today.year + 1):
            url = f'https://www.cftc.gov/files/dea/history/{family}_txt_{year}.zip'
            try:
                body, retrieved = download(url, 86400 * 7 if year < today.year else 6 * 3600)
            except HTTPError as exc:
                if exc.code == 404 and year == today.year and today.month == 1:
                    continue
                raise
            add_cftc(series, family, body, retrieved, url, cutoff)
    for table in TIC_TYPES:
        body, retrieved = download(TIC_TABLE.format(table), 6 * 3600)
        tic = parse_tic(body, retrieved, table, cutoff)
        if len(tic) < 200 or not any(r['net_flow'] is not None for item in tic.values() for r in item['rows']):
            raise ValueError(f'Incomplete TIC table {table}')
        series.update(tic)
    url = FRED + ','.join(RATES) + '&cosd=' + cutoff
    fred_archived=False
    try:
        body, retrieved = download(url, 3600, stale_on_error=7 * 86400,timeout=16,max_attempts=2)
        fred = parse_fred(body, retrieved, cutoff)
    except (TimeoutError, URLError):
        # A rolling cutoff changes the request URL each day. Reuse an actual
        # prior CSV only if the old snapshot still covers every expected series.
        for days in range(1, 8):
            previous = (date.fromisoformat(cutoff) - timedelta(days=days)).isoformat()
            candidate = url.removesuffix(cutoff) + previous
            key = hashlib.sha256(candidate.encode()).hexdigest()
            cache = Path('.cache/http') / key
            metadata = cache.with_suffix('.json')
            if cache.exists() and metadata.exists():
                retrieved = json.loads(metadata.read_text())['retrieved_at']
                if datetime.now(timezone.utc) - datetime.fromisoformat(retrieved) <= timedelta(days=7):
                    fred = parse_fred(cache.read_bytes(), retrieved, cutoff)
                    print(f'Reusing FRED CSV retrieved at {retrieved}')
                    break
        else:
            fred=archived_fred(cutoff,today)
            fred_archived=True
            print('Reusing the last validated public FRED release',flush=True)
    for key, (name, unit, kind) in RATES.items():
        series[key] = {'id': key, 'name': name, 'group': '為替' if kind == 'fx' else '金利',
                       'kind': kind, 'unit': unit, 'source': 'FRB / FRED',
                       'source_page': f'https://fred.stlouisfed.org/series/{key}', 'rows': fred[key],
                       'archived':fred_archived}
    for item in series.values():
        item['rows'] = dedupe(item['rows'])
        if not item['rows'] or date.fromisoformat(item['rows'][-1]['period_end']) > today:
            raise ValueError(f'Invalid observation date for {item["id"]}')
    return series
