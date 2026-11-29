"""Selected U.S. issuers' standardized original SEC quarter facts."""
import json
from datetime import date, timedelta
from pathlib import Path

from gcfi.data import observation
from gcfi.forecast_gate import timestamp_with_offset
from gcfi.sec_filings import Edgar

COMPANYFACTS = 'https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json'
SEC_API = 'https://www.sec.gov/search-filings/edgar-application-programming-interfaces'
ARCHIVE = Path('data/public-sec-quarterly.json')
ISSUERS = {'NVDA': 1045810, 'MSFT': 789019, 'AAPL': 320193, 'XOM': 34088, 'JPM': 19617, 'UNH': 731766}
TAGS = {
    'net-income': ('純利益', ('NetIncomeLoss',)),
    'sales': ('売上高', ('RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet', 'Revenues')),
}


def quarter_facts(document, cik, today, retrieved):
    if int(document['cik']) != cik:
        raise ValueError('SEC Company Facts registrant mismatch')
    us = document['facts']['us-gaap']
    since = today - timedelta(days=3653)
    parsed = {}
    for key, (name, tags) in TAGS.items():
        alternatives = []
        for tag in tags:
            chosen = {}
            for item in us.get(tag, {}).get('units', {}).get('USD', ()):
                if item['form'] not in {'10-Q', '10-K'} or not item.get('start'):
                    continue
                start, end, filed = (date.fromisoformat(item[field]) for field in ('start', 'end', 'filed'))
                if not (since <= end <= filed <= today and 70 <= (end-start).days <= 110):
                    continue
                if (filed-end).days > 100 or type(item['val']) is not int:
                    continue
                chosen.setdefault(end, []).append(item)
            observations = []
            for end, options in sorted(chosen.items()):
                first = min(item['filed'] for item in options)
                original = [item for item in options if item['filed'] == first]
                measured = {item['val'] for item in original}
                if len(measured) != 1:
                    continue
                row = observation(end.isoformat(), retrieved, COMPANYFACTS.format(cik),
                                  start=original[0]['start'], release=first, currency='USD', value=measured.pop())
                row['accession'] = original[0]['accn']
                observations.append(row)
            if observations:
                alternatives.append((name, tag, observations))
        if alternatives:
            # Prefer the tag with the most recent reported quarter. Keep one
            # consistent accounting concept for the whole series.
            parsed[key] = max(alternatives, key=lambda entry: (entry[2][-1]['period_end'], len(entry[2])))
    return parsed


def collect_fundamentals(today, client=None):
    client = client or Edgar()
    saved = json.loads(ARCHIVE.read_text())
    series = {
        key: {**item, 'archived': True}
        for key, item in saved.items()
        if 0 <= (today - timestamp_with_offset(item['rows'][-1]['retrieved_at']).date()).days <= 30
    }
    for ticker, cik in ISSUERS.items():
        if 'data.sec.gov' in client.blocked:
            break
        source = COMPANYFACTS.format(cik)
        try:
            body, retrieved = client.fetch(source, 24*3600)
            facts = quarter_facts(json.loads(body), cik, today, retrieved)
        except (OSError, ValueError, KeyError) as exc:
            print(f'SEC Company Facts {ticker}: {exc}')
            continue
        for key, (name, tag, rows) in facts.items():
            ident = f'sec-{ticker.lower()}-{key}'
            if ident in series and rows[-1]['period_end'] < series[ident]['rows'][-1]['period_end']:
                continue
            series[ident] = {'id': ident, 'name': f'{ticker} {name}', 'group': ticker, 'kind': 'fundamentals',
                             'unit': 'USD', 'source': 'SEC Company Facts', 'source_page': source,
                             'concept': f'us-gaap:{tag}', 'rows': rows}
    return series
