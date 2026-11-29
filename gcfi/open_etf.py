"""ETFIQ-computed data only, with credited, bounded point-in-time snapshots."""
import json
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

from gcfi.backtest import evaluate
from gcfi.market_inputs import equity_liquidity, load_market
from gcfi import prospective
from gcfi.sec_filings import collect_filings
from gcfi.brokers import collect_brokers
from gcfi.data import download, utc_now
from gcfi.forecast_gate import forecast_coverage
from gcfi.etf_holdings import lookthrough
from gcfi.etf_metrics import classify, flow_metrics, same_index_offsets
from gcfi.names import describe_funds, equity_label
from gcfi.starter import source_publication

ORIGIN = 'https://etfiq.com'
LICENSE = ORIGIN + '/license/'
METHOD = ORIGIN + '/methodology/flows'
ARCHIVE = ORIGIN + '/data/flows/daily/'
LIVE = ('https://mike05102.github.io/global-capital-flow-intelligence/'
        'etf-open.json')
FORECAST_ARCHIVE = 'forecast-inputs.json'
FORECAST_DAYS = 2600
CREDIT = {'name': 'ETFIQ', 'page': ORIGIN + '/flows/', 'license': LICENSE, 'method': METHOD}
TICKER = re.compile(r'[A-Z0-9][A-Z0-9.-]{0,11}')
KEEP = 96
BACKFILL = 6
LEVERAGE = ORIGIN + '/data/leverage.json'
BOOKS = ORIGIN + '/data/books/index.json'
TAXONOMY = ORIGIN + '/data/categories.json'
PROFILES = (
    'SPY', 'QQQ', 'SOXX', 'XLF', 'XLE', 'XLV', 'GLD', 'TLT', 'IBIT', 'EWJ', 'EWT', 'INDA',
    'VOO', 'IVV', 'SPYM', 'QQQM', 'IWM', 'VTWO', 'VTI', 'VGK', 'FEZ', 'MCHI', 'FXI',
    'EWY', 'EEM', 'IEMG', 'VWO', 'KBE', 'KRE', 'KIE', 'XLU', 'BOTZ', 'ITA', 'XLB',
    'IHI', 'AGG', 'BND', 'HYG', 'LQD', 'SLV', 'ETHA', 'SMH', 'SOXL', 'SGOV',
)
COUNTRIES = {
    'EWJ': '日本', 'DXJ': '日本', 'FLJP': '日本', 'BBJP': '日本',
    'MCHI': '中国', 'FXI': '中国', 'KWEB': '中国', 'ASHR': '中国',
    'EWT': '台湾', 'FLTW': '台湾', 'INDA': 'インド', 'INDY': 'インド', 'FLIN': 'インド',
    'VGK': '欧州', 'IEV': '欧州', 'FEZ': 'ユーロ圏', 'EZU': 'ユーロ圏',
    'EEM': '新興国', 'IEMG': '新興国', 'VWO': '新興国', 'SPEM': '新興国',
    'SPY': '米国', 'VOO': '米国', 'IVV': '米国', 'VTI': '米国', 'RSP': '米国',
    'EWZ': 'ブラジル', 'EWW': 'メキシコ', 'EWY': '韓国', 'EWC': 'カナダ',
}
KNOWN_THEMES = {
    'XLF': 'finance', 'KBE': 'banks', 'KRE': 'banks', 'KIE': 'insurance',
    'XLU': 'utilities', 'VPU': 'utilities', 'XLE': 'energy', 'XOP': 'oil-gas',
    'XLB': 'materials', 'XLV': 'health', 'IHI': 'medical-devices',
    'BOTZ': 'robotics', 'ROBO': 'robotics', 'ITA': 'defense', 'PPA': 'defense',
    'GLD': 'gold', 'IAU': 'gold', 'SLV': 'silver', 'IBIT': 'bitcoin', 'FBTC': 'bitcoin',
    'ETHA': 'ether', 'TLT': 'treasury', 'IEF': 'treasury', 'HYG': 'high-yield',
    'LQD': 'investment-grade', 'BND': 'aggregate-bonds', 'AGG': 'aggregate-bonds',
}


def computed(doc):
    citation = doc.get('cite', {})
    if (citation.get('publisher'), citation.get('class'), citation.get('license')) != (
            'ETFIQ', 'ETFIQ-computed', LICENSE):
        raise ValueError('ETFIQ attribution or classification changed')


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        return None
    return value


def daily_snapshot(doc, source, retrieved, today):
    computed(doc)
    day = date.fromisoformat(doc['asOf'])
    ts = datetime.fromisoformat(retrieved)
    if day > today or ts.tzinfo is None or doc.get('basis') != 'daily' or doc.get('window', {}).get('days') != 1:
        raise ValueError('Unexpected ETFIQ observation period')
    output, labels = {}, {}
    for raw in doc['funds']:
        ticker = raw['ticker']
        if not TICKER.fullmatch(ticker) or ticker in output or raw.get('basis') != 'daily':
            raise ValueError(f'Invalid or duplicate ETF ticker {ticker}')
        status = raw.get('status')
        flow, rate = finite(raw.get('flowUsd')), finite(raw.get('flowPctOfStartNetAssets'))
        reversal = finite(raw.get('roundTripUsd'))
        if raw.get('held') or status == 'held':
            status, flow, rate, reversal = 'held', None, None, None
        elif status == 'spans-sessions':
            status, flow, rate, reversal = 'multi', None, None, None
        elif status != 'ok' or flow is None:
            status, flow, rate, reversal = 'missing', None, None, None
        # Keep only fields ETFIQ identifies as its calculations or labels. In
        # particular do not store source NAV, holdings, or reported net assets.
        output[ticker] = [flow, rate, status, reversal]
        labels[ticker] = {
            'name': str(raw.get('name') or ticker)[:200],
            'issuer': str(raw.get('issuer') or '')[:100],
            'category': str(raw.get('category') or '')[:55],
            'theme': str(KNOWN_THEMES.get(ticker) or raw.get('theme') or '')[:55],
            'region': COUNTRIES.get(ticker),
        }
    if len(output) < 300:
        raise ValueError('Unexpected reduction in ETFIQ coverage')
    return {'date': day.isoformat(), 'first_seen': retrieved, 'retrieved_at': retrieved, 'source': source,
            'published_at':source_publication(doc,day.isoformat()),
            'funds': output}, labels


def fund_profile(doc, ticker, retrieved):
    computed(doc)
    if doc.get('ticker') != ticker:
        raise ValueError('ETF profile ticker mismatch')
    daily = {}
    for raw in doc.get('daily', []):
        day = date.fromisoformat(raw['d']).isoformat()
        flow = finite(raw.get('flow'))
        if flow is not None and raw.get('src') in {'history', 'capture'} and raw.get('spanDays', 1) == 1:
            if day in daily and daily[day] != flow:
                raise ValueError(f'Conflicting historical flows for {ticker} on {day}')
            daily[day] = flow
    monthly = []
    for raw in doc.get('monthly', []):
        accession = raw.get('accession', '')
        month, filed, flow = raw['m'], raw.get('filed'), finite(raw.get('flow'))
        if (raw.get('src') == 'nport' and raw.get('scope') == 'fund' and flow is not None
                and re.fullmatch(r'\d{4}-\d{2}', month) and re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession or '')
                and filed and date.fromisoformat(filed).isoformat() >= month + '-01'):
            monthly.append([month, flow, filed, accession])
    return {'ticker': ticker, 'retrieved_at': retrieved, 'source': profile_url(ticker),
            'daily': sorted(daily.items())[-400:], 'daily_single_session': True, 'monthly': sorted(monthly)[-96:],
            'issuer': str(doc.get('issuer') or '')[:90] or None,
            'index': str(doc.get('index') or '')[:120] or None,
            'series_id': doc.get('seriesId'),
            'strategy': str(doc.get('desk') or '')[:60] or None,
            'asset': str(doc.get('category') or '')[:60] or None}


def profile_url(ticker):
    return f'{ORIGIN}/data/flows/funds/{ticker.lower()}.json'


def previous_state():
    # Never overwrite a published history if GitHub Pages cannot supply it.
    try:
        raw, _ = download(LIVE, 0)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        return {'sessions': [], 'labels': {}, 'profiles': {}}
    saved = json.loads(raw)
    if saved.get('schema') != 1 or not isinstance(saved.get('sessions'), list):
        raise ValueError('The published ETF history schema is invalid')
    return saved


def archive_forecast(saved, editions, output):
    archive = {}
    if saved.get('forecast_archive'):
        body, _ = download(LIVE.rsplit('/', 1)[0] + '/' + FORECAST_ARCHIVE, 0)
        old = json.loads(body)
        if old.get('schema') != 1 or not isinstance(old['sessions'], list):
            raise ValueError('Invalid published forecast archive')
        archive = {row['date']: row for row in old['sessions']}
    for edition in editions:
        day = edition['date']
        row = archive.setdefault(day, {
            'date': day, 'first_seen': edition['first_seen'], 'source': edition['source'],
            'funds': {ticker: value for ticker in PROFILES if
                      (value := edition.get('first_values', {}).get(ticker, edition['funds'].get(ticker))) is not None},
        })
        if actual_release := edition.get('initial_publication_at'):
            row.setdefault('initial_publication_at', actual_release)
    history = [archive[day] for day in sorted(archive)[-FORECAST_DAYS:]]
    encoded = json.dumps({'schema': 1, 'credit': CREDIT, 'sessions': history}, allow_nan=False, separators=(',', ':'))
    if len(encoded.encode()) > 10 * 1024 * 1024:
        raise ValueError('Forecast input archive exceeds size budget')
    (Path(output) / FORECAST_ARCHIVE).write_text(encoded)
    return history


def update_prospective(saved, current, outcome, market, output):
    checked = utc_now()
    if saved.get('prospective_archive'):
        body, _ = download(LIVE.rsplit('/', 1)[0] + '/' + prospective.ARCHIVE, 0)
        tape = json.loads(body)
        prospective.validate(tape, ARCHIVE + 'latest.json')
    else:
        tape = prospective.empty_tape(checked)
        tape['credit'] = CREDIT
    prospective.record(tape, current, checked, outcome, ARCHIVE + 'latest.json', PROFILES)
    results = prospective.advance(tape, market, datetime.fromisoformat(checked), PROFILES)
    prospective.validate(tape, ARCHIVE + 'latest.json')
    serialized = json.dumps(tape, allow_nan=False, separators=(',', ':'))
    if len(serialized.encode()) > 10 * 1024 * 1024:
        raise ValueError('Prospective ETF tape exceeds its size budget')
    (Path(output) / prospective.ARCHIVE).write_text(serialized)
    report = prospective.summarize(tape, len(market), results)
    print(f'Prospective ETF: {report["polls"]} polls, {report["days"]} days, {report["forecasts"]} sealed cases')
    return report


def merge_snapshot(sessions, edition):
    key = edition['date']
    if key in sessions:
        previous = sessions[key]
        if previous['funds'] == edition['funds']:
            if not previous.get('published_at') and edition.get('published_at'):
                previous['published_at'] = edition['published_at']
            return
        edition['first_seen'] = previous['first_seen']
        original = previous.get('first_values', {}).copy()
        old = previous['funds']
        new = edition['funds']
        for ticker in old.keys() | new.keys():
            if old.get(ticker) != new.get(ticker) and ticker not in original:
                original[ticker] = old.get(ticker)
        edition['first_values'] = original
        edition['revised'] = True
    sessions[key] = edition


def licensed_catalog(url, expected, ttl):
    body, _ = download(url, ttl, stale_on_error=14 * 86400)
    doc = json.loads(body)
    cite = doc['cite']
    if cite['publisher'] != 'ETFIQ' or cite['class'] != 'mixed' or cite['license'] != LICENSE:
        raise ValueError('Unexpected metadata attribution')
    if not set(expected).issubset(cite.get('etfiq_fields', [])):
        raise ValueError('Metadata licence field list changed')
    return doc


def leverage_labels():
    doc = licensed_catalog(LEVERAGE, ('kind', 'subkind', 'group'), 24 * 3600)
    result = {}
    for raw in doc['funds']:
        group = raw.get('group')
        match = re.search(r'\|([+-]\d+(?:\.\d+)?)$', group or '')
        if match:
            result[raw['ticker']] = {'factor': float(match[1]), 'strategy': raw.get('subkind') or raw.get('kind')}
    return result


def collect_open(today, output, sec_client=None):
    saved = previous_state()
    sessions = {edition['date']: edition for edition in saved['sessions']}
    labels = saved['labels']
    profiles = saved['profiles']
    leverage = saved.get('leverage', {})
    taxonomy = saved.get('taxonomy', {})
    published_dates = saved.get('published_dates', [])
    state = 'ok'
    live_snapshot, live_outcome = None, 'unavailable'
    source_checked = utc_now()
    try:
        body, retrieved, outcome = download(ARCHIVE + 'latest.json', 0,
                                            stale_on_error=3 * 86400, with_outcome=True)
        current, current_labels = daily_snapshot(json.loads(body), ARCHIVE + 'latest.json', retrieved, today)
        if sessions and current['date'] < max(sessions):
            raise ValueError('ETFIQ latest moved backwards')
        live_snapshot, live_outcome = current.copy(), outcome
        source_checked = utc_now()
        if outcome == 'stale':
            state = 'stale'
        merge_snapshot(sessions, current)
        labels.update(current_labels)
        archive, _ = download(ARCHIVE, 6 * 3600)
        dates = set(re.findall(r'/data/flows/daily/(\d{4}-\d{2}-\d{2})\.json', archive.decode()))
        published_dates = sorted(dates)
        cutoff = (today - timedelta(days=150)).isoformat()
        eligible = set(sorted(sessions.keys() | {day for day in dates if cutoff <= day < current['date']})[-KEEP:])
        missing = sorted(eligible - sessions.keys(), reverse=True)[:BACKFILL]
        for day in missing:
            time.sleep(.3)
            source = ARCHIVE + day + '.json'
            try:
                payload, received = download(source, 7 * 86400)
                edition, editions_labels = daily_snapshot(json.loads(payload), source, received, today)
                if edition['date'] != day:
                    raise ValueError('Archive date does not match publication path')
                merge_snapshot(sessions, edition)
                for ticker, metadata in editions_labels.items():
                    labels.setdefault(ticker, metadata)
            except (URLError, OSError, ValueError, KeyError) as exc:
                print(f'ETFIQ archive {day} unavailable: {exc}')
                state = 'partial'
        # Profiles update round-robin, oldest acquisition first. New editions do
        # not cause a request for every one of the thousands of listed funds.
        due = [ticker for ticker in PROFILES if ticker not in profiles or 'series_id' not in profiles[ticker] or
               not profiles[ticker].get('daily_single_session') or
               datetime.now(timezone.utc) - datetime.fromisoformat(profiles[ticker]['retrieved_at']) > timedelta(days=2)]
        due.sort(key=lambda ticker: profiles.get(ticker, {}).get('retrieved_at', ''))
        for ticker in due[:8]:
            time.sleep(.3)
            try:
                payload, received = download(profile_url(ticker), 86400)
                profiles[ticker] = fund_profile(json.loads(payload), ticker, received)
            except (URLError, OSError, ValueError, KeyError) as exc:
                print(f'ETFIQ profile {ticker} unavailable: {exc}')
                state = 'partial'
    except (URLError, OSError, ValueError, KeyError) as exc:
        print(f'ETFIQ unavailable: {exc}')
        state = 'stale' if sessions else 'missing'
    try:
        leverage = leverage_labels()
        kinds = licensed_catalog(BOOKS, ('kind',), 24 * 3600)['books']
        for ticker, metadata in labels.items():
            if ticker in kinds and not metadata.get('category'):
                metadata['category'] = kinds[ticker].get('kind', '')
    except (URLError, OSError, ValueError, KeyError) as exc:
        print(f'ETFIQ metadata unavailable: {exc}')
        if state == 'ok':
            state = 'partial'
    try:
        body, _ = download(TAXONOMY, 24 * 3600, stale_on_error=14 * 86400)
        doc = json.loads(body)
        computed(doc)
        taxonomy = {ticker: {field: row.get(field) for field in ('category', 'group', 'segment', 'status')}
                    for ticker, row in doc['funds'].items() if ticker in labels}
    except (URLError, OSError, ValueError, KeyError) as exc:
        print(f'ETFIQ taxonomy unavailable: {exc}')
        if state == 'ok':
            state = 'partial'
    editions = [sessions[day] for day in sorted(sessions)[-KEEP:]]
    classify(labels, profiles, leverage, taxonomy)
    describe_funds(labels)
    used = {ticker for edition in editions for ticker in edition['funds']}
    sec = collect_filings(profiles, saved.get('sec', {}), today, sec_client)
    sec['reported_assets'] = [row for row in sec['reported_assets'] if row['ticker'] in used]
    market = load_market(today)
    exposure = {edition['date']: equity_liquidity(lookthrough(edition, sec['filings']), market)
                for edition in editions}
    forecast_inputs = archive_forecast(saved, editions, output)
    etf_market = {ticker: feed for ticker, feed in market.items() if ticker in PROFILES}
    forecast = evaluate(forecast_inputs, etf_market)
    forecast['prospective'] = update_prospective(saved, live_snapshot, live_outcome, etf_market, output)
    forecast['archived_sessions'] = len(forecast_inputs)
    files = Path(output) / 'lookthrough'
    files.mkdir()
    network = {}
    for day, record in exposure.items():
        for row in record['rows']:
            row['display'] = equity_label(row['name'], row.get('ticker'))
        (files / f'{day}.json').write_text(json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
        rows = record['rows']
        # The network needs no per-fund weights. Keep the strongest paths of
        # each sign so playback can run without fetching a day's detail.
        increasing = [row for row in rows if row['estimated'] > 0][:6]
        decreasing = [row for row in rows if row['estimated'] < 0][:6]
        network[day] = [[row['display'], row['estimated']] for row in increasing + decreasing]
    result = {'schema': 1, 'credit': CREDIT, 'state': state, 'source_state': live_outcome,
              'checked_at': source_checked, 'sessions': editions,
              'labels': {ticker: labels[ticker] for ticker in sorted(used)},
              'profiles': profiles, 'leverage': leverage, 'taxonomy': taxonomy, 'published_dates': published_dates,
              'metrics': flow_metrics(labels, editions, profiles),
              'brokers': collect_brokers(used, saved.get('brokers', {}), today),
              'offsets': same_index_offsets(labels, editions[-1]['funds']) if editions else [],
              'lookthrough_network': network, 'forecast_coverage': forecast_coverage(editions),
              'sec': sec, 'backtest': forecast, 'forecast_archive': FORECAST_ARCHIVE,
              'prospective_archive': prospective.ARCHIVE,
              'trade_status': 'NO TRADE'}
    encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    if len(encoded.encode()) > 15 * 1024 * 1024:
        raise ValueError('ETF history exceeds size budget')
    (Path(output) / 'etf-open.json').write_text(encoded)
    print(f'ETFIQ {state}: {len(editions)} editions, {len(used)} distinct tickers, {len(profiles)} profiles')
