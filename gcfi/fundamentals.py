"""Selected U.S. issuers' standardized original SEC quarter facts."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from gcfi.data import download, observation
from gcfi.sec_filings import SEC_HEADERS

COMPANYFACTS = 'https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json'
SEC_API = 'https://www.sec.gov/search-filings/edgar-application-programming-interfaces'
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


def collect_fundamentals(today):
    def issuer(item):
        ticker, cik = item
        source = COMPANYFACTS.format(cik)
        try:
            body, retrieved = download(source, 24*3600, stale_on_error=14*86400,
                                       extra_headers=SEC_HEADERS, timeout=12, max_attempts=1)
            facts = quarter_facts(json.loads(body), cik, today, retrieved)
        except (OSError, ValueError, KeyError) as exc:
            print(f'SEC Company Facts {ticker}: {exc}')
            return {}
        series = {}
        for key, (name, tag, rows) in facts.items():
            ident = f'sec-{ticker.lower()}-{key}'
            series[ident] = {'id': ident, 'name': f'{ticker} {name}', 'group': ticker, 'kind': 'fundamentals',
                             'unit': 'USD', 'source': 'SEC Company Facts', 'source_page': source,
                             'concept': f'us-gaap:{tag}', 'rows': rows}
        return series

    with ThreadPoolExecutor(max_workers=3) as pool:
        return {key: value for result in pool.map(issuer, ISSUERS.items()) for key, value in result.items()}
