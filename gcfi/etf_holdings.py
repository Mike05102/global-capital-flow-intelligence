"""Point-in-time look-through of public SEC filing weights."""
import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

NY = ZoneInfo('America/New_York')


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
        if re.fullmatch(r'[A-Z0-9]{9}', cusip) and math.isfinite(weight) and 0 < weight <= 100:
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
    for ticker, filing in qualifying.items():
        daily_flow = session['funds'][ticker][0]
        for holding in filing['holdings']:
            item = records.setdefault(holding['cusip'], {'name': holding['name'], 'cusip': holding['cusip'],
                                                        'estimated': 0., 'funds': []})
            item['estimated'] += daily_flow * holding['weight_pct'] / 100
            if ticker not in item['funds']:
                item['funds'].append(ticker)
    rows = sorted(records.values(), key=lambda row: abs(row['estimated']), reverse=True)
    return {'date': day.isoformat(), 'rows': rows, 'sources': [
        {key: filing[key] for key in ('ticker', 'as_of', 'accepted', 'retrieved_at', 'source')}
        for filing in qualifying.values()]}


def archived_filings():
    return json.loads(Path('data/public-nport-equity.json').read_text())
