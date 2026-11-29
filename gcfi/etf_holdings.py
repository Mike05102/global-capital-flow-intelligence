"""Point-in-time look-through of public SEC filing weights."""
import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')


def usable_cusip(value):
    return bool(value and re.fullmatch(r'[A-Z0-9]{9}', value) and len(set(value)) > 1)


def usable_isin(value):
    if not value or not re.fullmatch(r'[A-Z]{2}[A-Z0-9]{9}[0-9]', value):
        return False
    digits = ''.join(char if char.isdigit() else str(ord(char) - 55) for char in value)
    doubled = [int(char) * (1 if index % 2 == 0 else 2)
               for index, char in enumerate(reversed(digits))]
    return sum(n // 10 + n % 10 for n in doubled) % 10 == 0


def security_identifier(holding):
    cusip = holding.get('cusip')
    isin = holding.get('isin')
    if usable_isin(isin):
        # The US/Canadian ISIN embeds the corresponding CUSIP. A conflict
        # cannot be reconciled safely across filings.
        if isin[:2] in {'US', 'CA'} and usable_cusip(isin[2:11]):
            return isin[2:11] if not usable_cusip(cusip) or cusip == isin[2:11] else None
        return isin
    return cusip if usable_cusip(cusip) else None


def public_holdings(body, ticker, series_id, source, accepted, retrieved):
    root = ElementTree.fromstring(body)
    fund = root.find('.//{*}genInfo')
    if fund is None or fund.findtext('{*}seriesId') != series_id:
        raise ValueError('Unexpected SEC fund series')
    as_of = date.fromisoformat(fund.findtext('{*}repPdDate'))
    stamp = datetime.fromisoformat(accepted)
    if stamp.utcoffset() is None or stamp.astimezone(NY).date() < as_of:
        raise ValueError('SEC acceptance precedes report')
    holdings = []
    for item in root.findall('.//{*}invstOrSec'):
        if (item.findtext('{*}assetCat'), item.findtext('{*}issuerCat'), item.findtext('{*}payoffProfile')) != (
                'EC', 'CORP', 'Long'):
            continue
        isin = item.find('{*}identifiers/{*}isin')
        weight = float(item.findtext('{*}pctVal', 'nan'))
        if math.isfinite(weight) and 0 < weight <= 100:
            holdings.append({'name': item.findtext('{*}name'), 'cusip': item.findtext('{*}cusip', ''),
                             'isin': isin.get('value') if isin is not None else None, 'weight_pct': weight})
    if not any(map(security_identifier, holdings)) or sum(row['weight_pct'] for row in holdings) > 110:
        raise ValueError('Invalid or empty SEC equity weights')
    return {'ticker': ticker, 'as_of': as_of.isoformat(), 'accepted': accepted,
            'retrieved_at': retrieved, 'source': source, 'holdings': holdings,
            'net_assets_usd': filed_net_assets(root)}


def filed_net_assets(root):
    raw = root.findtext('.//{*}fundInfo/{*}netAssets')
    if raw is None:
        return None
    value = float(raw)
    return value if math.isfinite(value) and value > 0 else None


def lookthrough(session, filings):
    if not session:
        return {'date': None, 'sources': [], 'rows': []}
    day = date.fromisoformat(session['date'])
    qualifying = {}
    for filing in sorted(filings, key=lambda row: (row['as_of'], row['accepted'])):
        ticker = filing['ticker']
        known = datetime.fromisoformat(filing['accepted']).astimezone(NY).date()
        age = (day - date.fromisoformat(filing['as_of'])).days
        daily = session['funds'].get(ticker)
        if known < day and 0 <= age <= 180 and daily and daily[2] == 'ok':
            qualifying[ticker] = filing
    records = {}
    sources = []
    for ticker, filing in qualifying.items():
        daily_flow = session['funds'][ticker][0]
        weights = {}
        unidentified = 0
        for holding in filing['holdings']:
            identifier = security_identifier(holding)
            if identifier is None:
                unidentified += 1
                continue
            weight = holding['weight_pct']
            if not math.isfinite(weight) or not 0 < weight <= 100:
                raise ValueError(f'Invalid equity weight for {ticker}')
            # Avoid counting an identical disclosed row twice, while allowing
            # distinct weights for separately disclosed lots of a security.
            weights.setdefault(identifier, {})[weight] = holding['name']
        total_weight = math.fsum(weight for lots in weights.values() for weight in lots)
        if total_weight > 100:
            continue  # Long book beyond NAV is outside the allocation model.
        allocated = []
        for identifier, lots in weights.items():
            weight = math.fsum(lots)
            amount = daily_flow * weight / 100
            item = records.setdefault(identifier, {'name': next(iter(lots.values())), 'security_id': identifier,
                                                   'cusip': identifier if usable_cusip(identifier) else None,
                                                   'estimated': 0., 'funds': [], 'contributions': []})
            item['estimated'] += amount
            item['funds'].append(ticker)
            item['contributions'].append({'ticker': ticker, 'weight_pct': weight, 'estimated': amount})
            allocated.append(amount)
        sources.append({**{key: filing[key] for key in ('ticker', 'as_of', 'accepted', 'retrieved_at', 'source')},
                        'flow': daily_flow, 'allocated': math.fsum(allocated),
                        'unidentified_rows': unidentified})
    rows = sorted(records.values(), key=lambda row: abs(row['estimated']), reverse=True)
    return {'date': day.isoformat(), 'rows': rows, 'sources': sources}



def archived_filings():
    return json.loads(Path('data/public-nport-equity.json').read_text())
