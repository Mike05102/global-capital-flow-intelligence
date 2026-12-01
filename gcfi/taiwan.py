"""Taiwan's openly licensed trading, fund and exchange-rate datasets."""
import csv
import io
import json
import re
from datetime import date, datetime, timedelta
from html import unescape
from pathlib import Path
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

from gcfi.data import download, number, utc_now

FILE = 'taiwan-market.json'
LIVE = 'https://mike05102.github.io/global-capital-flow-intelligence/' + FILE
LICENSE = 'https://data.gov.tw/license'
TWSE = 'https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'
TPEX = 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes'
INSTITUTION = 'https://www.tpex.org.tw/openapi/v1/tpex_3insti_daily_trading'
NAV = 'https://www.sitca.org.tw/MemberK0000/F/03/nav.csv'
UNITS = 'https://openapi.twse.com.tw/v1/opendata/t187ap47_L'
FX = 'https://cpx.cbc.gov.tw/api/OpenData/FTDOpenData_Day'
JAPAN = {
    'マネックス証券': 'https://info.monex.co.jp/us-stock/adrlist.html',
    '楽天証券': 'https://www.rakuten-sec.co.jp/web/foreign/us/lineup/adr.html',
}
CREDIT = {
    'twse': ['臺灣證券交易所', '個股日成交資訊', 'https://data.gov.tw/dataset/11549', TWSE],
    'tpex': ['證券櫃檯買賣中心', '上櫃股票收盤行情', 'https://data.gov.tw/dataset/11371', TPEX],
    'institution': ['證券櫃檯買賣中心', '上櫃股票三大法人買賣明細資訊', 'https://data.gov.tw/dataset/11856', INSTITUTION],
    'nav': ['中華民國證券投資信託暨顧問商業同業公會', '證券投資信託基金每日淨值', 'https://data.gov.tw/dataset/11109', NAV],
    'units': ['臺灣證券交易所', '基金基本資料彙總表', 'https://data.gov.tw/dataset/157399', UNITS],
    'fx': ['中央銀行・台北外匯經紀股份有限公司', '銀行間市場新臺幣對美元收盤匯率', 'https://data.gov.tw/dataset/7232', FX],
}
WATCH = {'twse': ('0050', '0056', '006208', '00878', '00919', '2308', '2317', '2330', '2454'),
         'tpex': ('00411A', '00679B', '00687B', '00720B', '3105', '5483', '6147', '8069', '8299')}
CODE = re.compile(r'(?:00\d{2,3}[A-Z]?|[1-9]\d{3})')
TAIPEI = ZoneInfo('Asia/Taipei')


def local_date(raw):
    if not re.fullmatch(r'\d{7,8}', raw):
        raise ValueError('Invalid Taiwan source date')
    year = int(raw[:-4]) + (1911 if len(raw) == 7 else 0)
    return date(year, int(raw[-4:-2]), int(raw[-2:])).isoformat()


def quote_rows(payload, venue, today):
    fields = ('Code', 'Name', 'OpeningPrice', 'ClosingPrice', 'TradeVolume', 'TradeValue') if venue == 'twse' else (
        'SecuritiesCompanyCode', 'CompanyName', 'Open', 'Close', 'TradingShares', 'TransactionAmount')
    results = {}
    dates = set()
    for raw in payload:
        code, name, opening, close, volume, turnover = (raw[key] for key in fields)
        if not CODE.fullmatch(code):
            continue
        day = local_date(raw['Date'])
        dates.add(day)
        if code in results or date.fromisoformat(day) > today:
            raise ValueError('Duplicate or future Taiwan quote')
        op, cp, units, value = (number(v) for v in (opening, close, volume, turnover))
        if any(x is not None and x < 0 for x in (op, cp, units, value)):
            raise ValueError('Negative Taiwan quote or volume')
        results[code] = {'name': name, 'open': op or None, 'close': cp or None, 'volume': units, 'turnover': value}
        if venue == 'tpex' and code.startswith('00'):
            capital = number(raw.get('Capitals'))
            if capital and capital > 0 and capital.is_integer():
                results[code]['units_observed'] = int(capital)
    if len(results) < 100 or len(dates) != 1:
        raise ValueError('Invalid market-wide Taiwan price snapshot')
    return {'date': dates.pop(), 'rows': results}


def institution_rows(payload, today):
    keys = ('ForeignInvestorsInclude MainlandAreaInvestors-Difference',
            'SecuritiesInvestmentTrustCompanies-Difference', 'Dealers-Difference', 'TotalDifference')
    results = {}
    dates = set()
    for raw in payload:
        code = raw['SecuritiesCompanyCode']
        if not CODE.fullmatch(code):
            continue
        day = local_date(raw['Date'])
        dates.add(day)
        values = [number(raw[key]) for key in keys]
        if (code in results or date.fromisoformat(day) > today or
                any(v is None or not v.is_integer() for v in values) or sum(values[:3]) != values[3]):
            raise ValueError(f'Invalid institution flow for {code}')
        results[code] = [int(v) for v in values]
    if len(results) < 100 or len(dates) != 1:
        raise ValueError('Invalid institution snapshot')
    return {'date': dates.pop(), 'rows': results}


def nav_rows(body, today):
    rows = csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    if not {'日期', '受益憑證代號', '基金淨值', '幣別'} <= set(rows.fieldnames or ()):
        raise ValueError('SITCA NAV header changed')
    result = {}
    for raw in rows:
        code, day = raw['受益憑證代號'], local_date(raw['日期'])
        value = number(raw['基金淨值'])
        if not CODE.fullmatch(code) or raw['幣別'] != 'TWD' or not value or value <= 0:
            continue
        if date.fromisoformat(day) > today:
            raise ValueError('Future SITCA NAV')
        if code in result and result[code][0] == day and result[code][1] != value:
            raise ValueError('Conflicting NAV for the same product')
        if code not in result or day > result[code][0]:
            result[code] = [day, value]
    if len(result) < 50:
        raise ValueError('Empty ETF NAV coverage')
    return result


def unit_rows(payload, today):
    result = {}
    for raw in payload:
        code = raw['基金代號']
        if not CODE.fullmatch(code):
            continue
        day, raw_units = local_date(raw['出表日期']), raw['發行單位數/轉換數']
        units = number(raw_units)
        if code in result or date.fromisoformat(day) > today:
            raise ValueError('Duplicate or future fund record')
        # Published master report date. It does not prove the unit observation date.
        result[code] = [day, int(units) if units is not None and units.is_integer() and units >= 0 else None]
    if len(result) < 50:
        raise ValueError('Empty TWSE fund master coverage')
    return result


def close_fx(payload, today):
    rates = {}
    for raw in payload:
        day = local_date(raw['日期'])
        rate = number(raw['NTD_USD'])
        if not rate or rate <= 0 or day in rates or date.fromisoformat(day) > today:
            raise ValueError('Invalid CBC exchange rates')
        rates[day] = rate
    if len(rates) < 100:
        raise ValueError('Truncated Taiwan reference FX')
    return rates


def broker_record(body, acquired, name, url):
    html = body.decode('utf-8', errors='replace')
    for row in re.findall(r'<tr\b[^>]*>.*?</tr>', html, flags=re.S | re.I):
        cells = [' '.join(unescape(re.sub(r'<[^>]+>', ' ', field)).split())
                 for field in re.findall(r'<td\b[^>]*>(.*?)</td>', row, flags=re.S | re.I)]
        if cells and cells[0] == 'TSM' and any('taiwan semiconductor' in cell.lower() for cell in cells[1:]):
            match = re.search(r'(20\d\d)年\s*(\d{1,2})月\s*(\d{1,2})日現在', html)
            return {'broker': name, 'source': url, 'retrieved_at': acquired,
                    'as_of': date(*(int(x) for x in match.groups())).isoformat() if match else None,
                    'status': 'listed'}
    raise ValueError('Broker did not verify the TSM cash ADR')


def collect_brokers(previous, today):
    output = {}
    for name, url in JAPAN.items():
        try:
            body, stamp = download(url, 12*3600, timeout=12, max_attempts=1)
            output[name] = broker_record(body, stamp, name, url)
        except (OSError, ValueError) as error:
            print(f'TSM listing {name}: {error}')
            saved = previous.get(name, {})
            retrieved_at = saved.get('retrieved_at')
            if (saved.get('status') in {'listed', 'archived'} and saved.get('source') == url and retrieved_at
                    and timedelta(0) <= today-date.fromisoformat(retrieved_at[:10]) <= timedelta(days=30)):
                output[name] = {**saved, 'status': 'archived'}
            else:
                output[name] = {'broker': name, 'source': url, 'status': 'unverified'}
    return output


def collect(today, jpy_reference, output):
    from gcfi.market_reference import research_reference

    try:
        body, _ = download(LIVE, 0, timeout=12, max_attempts=2)
        old = json.loads(body)
        if old['schema'] != 1:
            raise ValueError('Unrecognized Taiwan archive')
    except HTTPError as error:
        if error.code != 404:
            raise
        old = {}
    data = {}
    health = {}
    loaders = {
        'twse': (TWSE, lambda b: quote_rows(json.loads(b), 'twse', today)),
        'tpex': (TPEX, lambda b: quote_rows(json.loads(b), 'tpex', today)),
        'institution': (INSTITUTION, lambda b: institution_rows(json.loads(b), today)),
        'nav': (NAV, lambda b: nav_rows(b, today)),
        'units': (UNITS, lambda b: unit_rows(json.loads(b), today)),
        'fx': (FX, lambda b: close_fx(json.loads(b), today)),
    }
    for key, (url, parse) in loaders.items():
        try:
            ttl = 5400 if key == 'units' else 0
            body, received, outcome = download(url, ttl, stale_on_error=3*86400, timeout=12, max_attempts=2,
                                               with_outcome=True)
            data[key] = parse(body)
            observed=data[key].get('date')
            count=len(data[key].get('rows',data[key]))
            if key in {'nav','units'}:
                observed=max((row[0] for row in data[key].values() if row[1] is not None),default=None)
                count=sum(row[1] is not None for row in data[key].values())
            elif key=='fx':
                observed=max(data[key],default=None)
            health[key] = {'status': outcome, 'received_at': received,'date':observed,'coverage':count}
        except (OSError, ValueError, KeyError) as error:
            print(f'Taiwan {key}: {error}')
            health[key] = {'status': 'unavailable', 'received_at': None}
    data.setdefault('institution', {})
    usd = data.get('fx', {})
    yen = {row['period_end']: row['price'] for row in jpy_reference if row.get('price') is not None}
    market = dict(old.get('markets', {}))
    archives = old.get('archive', {})
    for venue in WATCH:
        if venue not in data or health[venue]['status'] == 'stale':
            if venue in market:
                market[venue]['stale'] = True
            continue
        day = data[venue]['date']
        if venue in market and day < market[venue]['date']:
            market[venue]['stale'] = True
            continue
        registered = datetime.now(TAIPEI).isoformat(timespec='seconds')
        institution = data['institution']
        flows = institution['rows'] if venue == 'tpex' and institution.get('date') == day else {}
        quote = data[venue]['rows']
        rows = {}
        for code, price in quote.items():
            nav = data.get('nav', {}).get(code)
            units = data.get('units', {}).get(code)
            matched_nav = nav if nav and nav[0] <= day else None
            net = flows.get(code)
            rows[code] = {**price, 'type': 'ETF' if code.startswith('00') else '個別株',
                          'nav': matched_nav, 'units': units, 'net': net}
        fx = {'twd_per_usd': usd.get(day), 'jpy_per_usd': yen.get(day)}
        market[venue] = {'date': day, 'rows': rows, 'fx': fx, 'stale': False}
        timeline = archives.setdefault(venue, {})
        current = timeline.setdefault(day, {'quotes_received_at': health[venue]['received_at'],
                                            'observed_at': registered, 'rows': {}})
        for code in WATCH[venue]:
            if code not in rows:
                continue
            row = rows[code]
            first = current['rows'].setdefault(code, [row['open'], row['close'], row['volume'],
                                                      None, None, None, None])
            if row['net'] is not None and first[3] is None and health['institution']['status'] != 'stale':
                first[3:5] = [row['net'][3], registered]
            for offset, value in enumerate(fx.values(), start=5):
                if value is not None and first[offset] is None:
                    first[offset] = value
        for expired in sorted(timeline)[:-2600]:
            del timeline[expired]
    reports = {key: research_reference(archives.get('tpex', {}), key) for key in WATCH['tpex']}
    result = {'schema': 1, 'checked_at': utc_now(), 'license': LICENSE, 'credit': CREDIT,
              'source_status': health, 'markets': market, 'archive': archives, 'reference': reports,
              'adr': {'stock': '2330', 'symbol': 'TSM', 'brokers': collect_brokers(old.get('adr', {}).get('brokers', {}), today)},
              'trade_status': 'NO TRADE'}
    encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    if len(encoded.encode()) > 10*1024*1024:
        raise ValueError('Taiwan market data exceeds size budget')
    (Path(output) / FILE).write_text(encoded)
    print(f'Taiwan: {len(market.get("twse", {}).get("rows", {}))} TWSE quotes, '
          f'{len(market.get("tpex", {}).get("rows", {}))} TPEx quotes, '
          f'{sum(row["net"] is not None for row in market.get("tpex", {}).get("rows", {}).values())} matched flows')
    return result
