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
    return re.fullmatch(r'[A-Z0-9]{9}', value) and len(set(value)) > 1


def public_holdings(body, ticker, series_id, source, accepted, retrieved):
    root = ElementTree.fromstring(body)
    fund = root.find('.//{*}genInfo')
    if fund is None or fund.findtext('{*}seriesId') != series_id:
        raise ValueError('Unexpected SEC fund series')
    as_of = date.fromisoformat(fund.findtext('{*}repPdDate'))
    if datetime.fromisoformat(accepted).astimezone(NY).date() < as_of:
        raise ValueError('SEC acceptance precedes report')
    holdings = []
    for item in root.findall('.//{*}invstOrSec'):
        if (item.findtext('{*}assetCat'), item.findtext('{*}issuerCat'), item.findtext('{*}payoffProfile')) != (
                'EC', 'CORP', 'Long'):
            continue
        cusip = item.findtext('{*}cusip', '')
        weight = float(item.findtext('{*}pctVal', 'nan'))
        if usable_cusip(cusip) and math.isfinite(weight) and 0 < weight <= 100:
            holdings.append({'name': item.findtext('{*}name'), 'cusip': cusip, 'weight_pct': weight})
    if not holdings or sum(row['weight_pct'] for row in holdings) > 110:
        raise ValueError('Invalid or empty SEC equity weights')
    return {'ticker': ticker, 'as_of': as_of.isoformat(), 'accepted': accepted,
            'retrieved_at': retrieved, 'source': source, 'holdings': holdings}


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
            if not usable_cusip(holding['cusip']):
                unidentified += 1
                continue
            weight = holding['weight_pct']
            if not math.isfinite(weight) or not 0 < weight <= 100:
                raise ValueError(f'Invalid equity weight for {ticker}')
            # Avoid counting an identical disclosed row twice, while allowing
            # distinct weights for separately disclosed lots of a security.
            weights.setdefault(holding['cusip'], {})[weight] = holding['name']
        total_weight = math.fsum(weight for lots in weights.values() for weight in lots)
        if total_weight > 100:
            continue  # Long book beyond NAV is outside the allocation model.
        allocated = []
        for cusip, lots in weights.items():
            weight = math.fsum(lots)
            amount = daily_flow * weight / 100
            item = records.setdefault(cusip, {'name': next(iter(lots.values())), 'cusip': cusip,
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
