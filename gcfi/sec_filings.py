"""Bounded discovery of ETF series and manager reports from SEC EDGAR."""
import json
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree

from gcfi.data import download, utc_now
from gcfi.etf_holdings import archived_filings, public_holdings
from gcfi.forecast_gate import timestamp_with_offset

SEC_TERMS = 'https://www.sec.gov/about/webmaster-frequently-asked-questions'
SEC_MF = 'https://www.sec.gov/files/company_tickers_mf.json'
SUBMISSIONS = 'https://data.sec.gov/submissions/CIK{:010d}.json'
ARCHIVES = 'https://www.sec.gov/Archives/edgar/data/'
SEC_HEADERS = {'User-Agent': 'GCFI Public Research github.com/Mike05102/global-capital-flow-intelligence'}
ACCESSION = re.compile(r'\d{10}-\d{2}-\d{6}')
NPORT = {'NPORT-P', 'NPORT-P/A'}
MANAGERS = {1350694: 'Bridgewater Associates', 1037389: 'Renaissance Technologies',
            1067983: 'Berkshire Hathaway'}
SEC_DAYS = 200
FILING_LIMIT = 8


class Edgar:
    """Stop new requests to an unavailable host on 403 or 429 for this run."""
    def __init__(self):
        self.blocked = set()

    def fetch(self, url, ttl):
        host = url.split('/')[2]
        if host in self.blocked:
            raise OSError(f'EDGAR host unavailable in this run: {host}')
        time.sleep(.2)
        try:
            return download(url, ttl, extra_headers=SEC_HEADERS, timeout=12, max_attempts=2)
        except HTTPError as exc:
            if exc.code in {403, 429}:
                self.blocked.add(host)
            raise


def series_map(data):
    if data['fields'] != ['cik', 'seriesId', 'classId', 'symbol']:
        raise ValueError('Unexpected SEC series mapping')
    result = {}
    ambiguous = set()
    for cik, series, _, ticker in data['data']:
        if ticker and re.fullmatch(r'S\d{9}', series) and isinstance(cik, int) and cik > 0:
            if ticker in result and result[ticker] != (cik, series):
                ambiguous.add(ticker)
            result[ticker] = (cik, series)
    return {ticker: value for ticker, value in result.items() if ticker not in ambiguous}


def records(document, cik, forms):
    if int(document['cik']) != cik:
        raise ValueError('EDGAR registrant mismatch')
    recent = document['filings']['recent']
    fields = ['accessionNumber', 'form', 'reportDate', 'acceptanceDateTime', 'primaryDocument']
    for accession, form, period, accepted, primary in zip(*(recent[field] for field in fields), strict=True):
        if (form in forms and ACCESSION.fullmatch(accession) and period and
                re.fullmatch(r'(?:[\w-]+/)?[\w.-]+\.xml', primary)):
            timestamp_with_offset(accepted)
            date.fromisoformat(period)
            # The xsl directory in submissions is the SEC rendering path. The
            # same official accession also exposes the primary XML document.
            url = f'{ARCHIVES}{cik}/{accession.replace("-", "")}/{primary.rsplit("/", 1)[-1]}'
            yield {'accession': accession, 'form': form, 'as_of': period, 'accepted': accepted, 'source': url}


def manager_report(body, filing, retrieved, cik):
    root = ElementTree.fromstring(body)
    manager = root.findtext('.//{*}filingManager/{*}name')
    section = root.find('.//{*}summaryPage')
    if section is None or not manager or root.findtext('.//{*}cik') != f'{cik:010}':
        raise ValueError('Invalid 13F cover report')
    report_date = root.findtext('.//{*}periodOfReport')
    if datetime.strptime(report_date, '%m-%d-%Y').date().isoformat() != filing['as_of']:
        raise ValueError('EDGAR report period mismatch')
    entries = int(section.findtext('{*}tableEntryTotal'))
    value = int(section.findtext('{*}tableValueTotal'))
    if entries < 0 or value < 0 or filing['as_of'] < '2023-01-01':
        raise ValueError('Unsupported 13F totals')
    return {**filing, 'retrieved_at': retrieved, 'manager': manager, 'cik': cik,
            'table_entries': entries, 'reported_usd': value,
            'confidential_omitted': section.findtext('{*}isConfidentialOmitted') == 'true'}


def collect_filings(profiles, saved, today, client=None):
    client = client or Edgar()
    cutoff = (today - timedelta(days=SEC_DAYS)).isoformat()
    filings = {(row['ticker'], row['source']): row
               for row in [*archived_filings(), *saved.get('filings', [])] if row['as_of'] >= cutoff}
    baseline = json.loads(Path('data/public-13f-reports.json').read_text())
    reports = {row['accession']: row for row in [*baseline, *saved.get('manager_reports', [])]
               if row['as_of'] >= cutoff}
    saved_attempts = saved.get('attempts', {})
    attempts = {ticker: last for ticker, last in saved_attempts.items() if last >= cutoff}
    registry = {}
    errors = []

    def submissions(cik):
        if cik not in registry:
            body, _ = client.fetch(SUBMISSIONS.format(cik), 6*3600)
            registry[cik] = json.loads(body)
        return registry[cik]

    try:
        body, registry_seen = client.fetch(SEC_MF, 7*86400)
        mapping = series_map(json.loads(body))
    except (URLError, OSError, ValueError, KeyError) as exc:
        mapping, registry_seen = {}, None
        errors.append('ETF series directory: ' + str(exc))

    queue = sorted((ticker for ticker, profile in profiles.items()
                    if ticker in mapping and profile.get('asset') not in {'Bonds', 'Commodities', 'Crypto'}),
                   key=lambda ticker: (attempts.get(ticker, ''), ticker))
    for ticker in queue[:FILING_LIMIT]:
        if 'www.sec.gov' in client.blocked or 'data.sec.gov' in client.blocked:
            break
        attempts[ticker] = utc_now()
        profile = profiles[ticker]
        cik, series = mapping[ticker]
        if profile.get('series_id') and profile['series_id'] != series:
            errors.append(f'{ticker}: conflicting SEC series')
            continue
        accessions = {row[3] for row in profile['monthly'] if row[2] >= cutoff}
        try:
            match = sorted((filing for filing in records(submissions(cik), cik, NPORT)
                            if filing['accession'] in accessions and filing['as_of'] >= cutoff),
                           key=lambda row: row['accepted'], reverse=True)
            # Obtain the newest unseen accession for each fund on this visit.
            missing = [row for row in match if 'net_assets_usd' not in
                       filings.get((ticker,row['source']),{})]
            for filing in missing[:1]:
                body, retrieved = client.fetch(filing['source'], 30*86400)
                row = public_holdings(body, ticker, series, filing['source'], filing['accepted'], retrieved)
                if row['as_of'] != filing['as_of']:
                    raise ValueError('EDGAR ETF report period mismatch')
                filings[ticker, row['source']] = row
        except (URLError, OSError, ValueError, KeyError, ElementTree.ParseError) as exc:
            errors.append(f'{ticker}: {exc}')

    latest = []
    for cik, name in MANAGERS.items():
        try:
            all_reports = [row for row in records(submissions(cik), cik, {'13F-HR', '13F-HR/A'})
                           if row['as_of'] >= cutoff]
            for filing in all_reports[:3]:
                latest.append({**filing, 'manager': name, 'cik': cik})
                if filing['accession'] not in reports and 'www.sec.gov' not in client.blocked:
                    try:
                        body, retrieved = client.fetch(filing['source'], 30*86400)
                        reports[filing['accession']] = manager_report(body, filing, retrieved, cik)
                    except (URLError, OSError, ValueError, KeyError, ElementTree.ParseError) as exc:
                        errors.append(f'{name} cover report: {exc}')
        except (URLError, OSError, ValueError, KeyError) as exc:
            errors.append(f'{name}: {exc}')
    # Preserve still-relevant metadata for a manager whose refresh failed.
    metadata = {row['accession']: row for row in saved.get('manager_index', []) if row['as_of'] >= cutoff}
    metadata.update((row['accession'], row) for row in latest)
    latest = list(metadata.values())
    known_assets = json.loads(Path('data/public-nport-assets.json').read_text())
    assets = {(row['ticker'],row['source']):row for row in [*known_assets,*saved.get('reported_assets',[])]}
    fields = ('ticker','source','as_of','accepted','retrieved_at','net_assets_usd')
    for row in filings.values():
        if row.get('net_assets_usd'):
            assets[row['ticker'],row['source']] = {field:row[field] for field in fields}
    reported_assets = sorted((row for row in assets.values() if row['as_of']>=cutoff),
                             key=lambda row:(row['ticker'],row['accepted']),reverse=True)
    for error in errors:
        print('EDGAR: ' + error)
    return {'filings': sorted(filings.values(), key=lambda row: (row['ticker'], row['accepted'])),
            'reported_assets': reported_assets,
            'manager_reports': list(reports.values()), 'manager_index': latest, 'attempts': attempts,
            'directory_retrieved_at': registry_seen, 'checked_at': utc_now(), 'terms': SEC_TERMS,
            'status': 'partial' if errors or client.blocked else 'ok'}
