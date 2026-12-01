"""Validate the generated artifact before replacing the published snapshot."""
import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from gcfi.etf_holdings import usable_cusip, usable_isin
from gcfi import distribution, priority_etf, prospective, taiwan
from gcfi.open_etf import ARCHIVE, KEEP
from gcfi.patterns import FORWARD_PROTOCOL, NEW_YORK
from gcfi.reports import FILES
from gcfi.flow_dashboard import market_edition, QUARTERLY, FRED_PAGE
from gcfi.long_history import FILENAME as LONG, LIMIT, accepted
from gcfi.starter import FILENAME as STARTER, overview
from gcfi.fresh_sources import FILENAME as FRESHNESS, independent_sources


def verify(output):
    limit = 250 * 1024 * 1024
    size = sum(path.stat().st_size for path in output.rglob('*') if path.is_file())
    if size > limit:
        raise ValueError(f'Artifact {size:,} bytes exceeds its {limit:,}-byte cap')
    data = json.loads((output / 'snapshot.json').read_text())
    if data['trade_status'] != 'NO TRADE' or not (output / 'index.html').exists():
        raise ValueError('Invalid dashboard artifact')
    now = datetime.now(timezone.utc).date()
    total = 0
    kinds = set()
    for item in data['catalog']:
        doc = json.loads((output / 'series' / (item['id'] + '.json')).read_text())
        rows = doc['rows']
        if doc['item'] != item or len(rows) != item['observations']:
            raise ValueError(f'Detail and catalog disagree: {item["id"]}')
        periods = [row['period_end'] for row in rows]
        if periods != sorted(set(periods)) or date.fromisoformat(periods[-1]) > now:
            raise ValueError(f'Invalid time series: {item["id"]}')
        if rows[-1]['period_end'] != item['latest']['period_end']:
            raise ValueError(f'Latest detail and catalog disagree: {item["id"]}')
        observed = 0
        for row in rows:
            source_url, retrieved = doc['imports'][row['source']]
            if row['status'] not in {'observed', 'missing'} or not source_url.startswith('https://') or not retrieved:
                raise ValueError(f'Invalid provenance: {item["id"]}')
            value = row.get('net_flow') if item['kind'] in {'flow', 'tic', 'mmf'} else row.get('price') if item['kind'] in {'fx', 'spot', 'commodity'} else row.get('value')
            if (value is None) != (row['status'] == 'missing'):
                raise ValueError(f'Missingness disagrees with value: {item["id"]}')
            observed += value is not None
        if item['observed'] != observed:
            raise ValueError(f'Observation count differs: {item["id"]}')
        kinds.add(item['kind'])
        total += len(rows)
    expected = {'flow', 'tic', 'position', 'fx', 'rate'}
    if data['mmf_status'] in {'archive', 'observed'}:
        expected.add('mmf')
    if any(item['kind'] == 'liquidity' for item in data['catalog']):
        expected.add('liquidity')
    for optional in ('spot', 'fundamentals', 'credit', 'commodity'):
        if any(item['kind'] == optional for item in data['catalog']):
            expected.add(optional)
    if kinds != expected:
        raise ValueError('Missing expected source types')
    etfs = json.loads((output / 'etf-open.json').read_text())
    distribution.validate_release(etfs,lambda name:(output/name).read_bytes(),deep=True)
    from gcfi.world_site import verify as verify_world_site
    verify_world_site(output)
    priority_etf.verify(json.loads((output / priority_etf.FILE).read_text()), etfs,
                        json.loads((output / taiwan.FILE).read_text()))
    sessions = etfs['sessions']
    days = [session['date'] for session in sessions]
    if etfs['credit']['name'] != 'ETFIQ' or days != sorted(set(days)) or len(days) > KEEP:
        raise ValueError('Invalid ETF attribution or snapshot chronology')
    labels = etfs['labels']
    if any(item.get('instrument_id') != f'US:ETF:{ticker}' or not item.get('ja') or not item.get('name')
           or item.get('market') != '米国上場' for ticker,item in labels.items()):
        raise ValueError('Fund naming or identity is missing')
    charts = json.loads((output / 'etf-chart.json').read_text())['series']
    context = json.loads((output / 'flow-context.json').read_text())
    if context['date'] != (days[-1] if days else '') or context['calendar'] != sorted(set(context['calendar'])):
        raise ValueError('Public flow calendar does not match its ETF editions')
    for ticker, history in context['verified_fund_flows'].items():
        if (ticker not in labels or history['source'] != f'https://etfiq.com/data/flows/funds/{ticker.lower()}.json'
                or not history['retrieved_at'] or not set(history['values']).issubset(context['calendar'])
                or any(not math.isfinite(value) for value in history['values'].values())):
            raise ValueError('Invalid verified fund flow supplement')
    supplements = json.loads((output / LONG).read_text())
    histories = supplements['history']
    if (len(histories)>LIMIT or supplements['credit']!=etfs['credit']
            or supplements['as_of']!=(days[-1] if days else None)
            or any(ticker not in labels or not accepted(ticker,row,days[-1]) or
                   [day for day,_ in row['daily']] != sorted({day for day,_ in row['daily']}) or
                   any(day>days[-1] or not math.isfinite(value) for day,value in row['daily'])
                   for ticker,row in histories.items())):
        raise ValueError('Public daily history contains unsupported observations')
    histories = histories | {ticker:{'daily':list(row['values'].items())}
                             for ticker,row in context['verified_fund_flows'].items()}
    starter = json.loads((output / STARTER).read_text())
    market_video=market_edition(etfs,context['calendar'],histories)
    expected_overview = overview(etfs,context['calendar'],histories,market_video['period_example'] if market_video else None)
    if starter is not None and expected_overview is not None:
        expected_overview['built_at'] = starter['built_at']
    if starter != expected_overview:
        raise ValueError('Starter briefing does not reconcile to the daily archive')
    health=json.loads((output/FRESHNESS).read_text())
    observed={entry['key']:entry for entry in health['series']}
    sources=independent_sources(now)
    if (len(observed)!=len(health['series']) or observed['etfiq']['date']!=(days[-1] if days else None)
            or set(health['references'])!=set(sources)
            or any(health['references'][key]['terms']!=spec[2] for key,spec in sources.items())
            or context['ecb_fx']!={day:rates['JPY']/rates['USD']
                                  for day,rates in health['references']['ecb']['rows'].items()}):
        raise ValueError('Source freshness references do not match public values')
    for key,feed in health['references'].items():
        if (feed['date']!=max(feed['rows'],default=None) or observed[key]['date']!=feed['date']
                or any(date.fromisoformat(day)>now for day in feed['rows'])):
            raise ValueError('Invalid freshness observation period')
    for key,record in observed.items():
        checks=health['polls'][key]
        if len(checks)>48 or len(checks)!=record['attempts'] or record['successes']>record['attempts']:
            raise ValueError('Invalid acquisition success measure')
    for record in health['reconciliation']:
        if record['ticker'] not in labels or record['daily_estimate']-record['reported_net']!=record['difference']:
            raise ValueError('Invalid SEC month comparison')
    if {record['id'] for record in context['references'] if record['frequency']=='四半期'} != set(QUARTERLY):
        raise ValueError('The verified Federal Reserve quarterly archive is incomplete')
    for reference in context['references']:
        values = reference['values']
        if ([day for day,_ in values] != sorted({day for day,_ in values}) or
                not reference['source'].startswith('https://') or not reference['retrieved_at'] or
                any(date.fromisoformat(day)>now or (value is not None and not math.isfinite(value)) for day,value in values) or
                reference['frequency']=='四半期' and (
                    reference['source']!=FRED_PAGE+reference['id'] or not any(value is not None for _,value in values))):
            raise ValueError('Invalid public flow reference')
    for filing in etfs['sec'].get('reported_assets',[]):
        if (filing['ticker'] not in labels or not filing['source'].startswith('https://www.sec.gov/Archives/edgar/data/')
                or not filing['net_assets_usd']>0 or not math.isfinite(filing['net_assets_usd'])
                or date.fromisoformat(filing['as_of'])>datetime.fromisoformat(filing['accepted']).date()):
            raise ValueError('Invalid reported net asset provenance')
    for ticker, chart in charts.items():
        retrieved=chart.get('retrieved_at')
        if (ticker not in labels or chart['source'] != f'https://etfiq.com/funds/{ticker.lower()}'
                or set(chart) != {'points','source','retrieved_at'}
                or retrieved and datetime.fromisoformat(retrieved).tzinfo is None
                or any(not days[0] <= day <= now.isoformat() or not math.isfinite(value) or value <= 0
                       for day,value in chart['points'].items())):
            raise ValueError('Invalid public total-return chart')
    for session in sessions:
        if len(session['funds']) < 300 or not session['first_seen']:
            raise ValueError('Invalid ETF daily coverage or acquisition time')
        for ticker, (flow, rate, status, _) in session['funds'].items():
            if ticker not in etfs['labels'] or (flow is None) != (status != 'ok'):
                raise ValueError(f'Invalid ETF snapshot for {ticker}')
            if status != 'ok' and rate is not None:
                raise ValueError(f'An excluded ETF has a flow rate: {ticker}')
    history = etfs['lookthrough_network']
    if set(history) != set(days) or etfs['forecast_coverage']['status'] != 'NO TRADE':
        raise ValueError('Missing exposure history or unsupported forecast')
    for edition in sessions:
        exposure = json.loads((output / 'lookthrough' / (edition['date'] + '.json')).read_text())
        if exposure['date'] != edition['date']:
            raise ValueError('Each equity allocation file must match its session')
        if history[edition['date']] and not exposure['rows']:
            raise ValueError('Missing equity allocation detail')
        gross = math.fsum(abs(row['estimated']) for row in exposure['rows'])
        concentration = exposure['allocation_concentration']
        if (concentration is None) != (gross == 0) or (concentration and
                not math.isclose(concentration['absolute_net_usd'], gross)):
            raise ValueError('Allocation concentration does not reconcile')
        amounts = {}
        for equity in exposure['rows']:
            if not (usable_cusip(equity['security_id']) or usable_isin(equity['security_id'])):
                raise ValueError('Placeholder security identifier in allocation')
            contributions = equity['contributions']
            if not math.isclose(math.fsum(x['estimated'] for x in contributions), equity['estimated'], abs_tol=.000001):
                raise ValueError('Security allocation does not reconcile')
            if len({x['ticker'] for x in contributions}) != len(contributions):
                raise ValueError('Duplicate fund contribution')
            for item in contributions:
                ticker = item['ticker']
                flow = edition['funds'][ticker][0]
                if not math.isclose(flow * item['weight_pct'] / 100, item['estimated'], abs_tol=.000001):
                    raise ValueError('Invalid signed flow allocation')
                amounts[ticker] = amounts.get(ticker, 0.) + item['estimated']
        for source in exposure['sources']:
            if (abs(source['allocated']) > abs(source['flow']) + .000001 or
                    not math.isclose(source['allocated'], amounts.pop(source['ticker']), abs_tol=.000001)):
                raise ValueError('Fund allocation exceeds or disagrees with source')
        if amounts:
            raise ValueError('Missing fund provenance for allocation')
    forecast = etfs['backtest']
    tape = json.loads((output / etfs['forecast_archive']).read_text())['sessions']
    tape_days = [row['date'] for row in tape]
    if (tape_days != sorted(set(tape_days)) or not set(days).issubset(tape_days)
            or forecast['archived_sessions'] != len(tape) or forecast['status'] != 'NO TRADE'
            or len(forecast['results']) != forecast['registered'] * len(forecast['horizons'])
            or (forecast['registered'] == 0 and forecast['verified_executable_prices'] != 0)):
        raise ValueError('Invalid point-in-time forecast audit')
    if etfs['prospective_archive'] != prospective.ARCHIVE:
        raise ValueError('Missing prospective ETF archive pointer')
    forward_tape = json.loads((output / prospective.ARCHIVE).read_text())
    prospective.validate(forward_tape, ARCHIVE + 'latest.json')
    forward = forecast['prospective']
    summary = prospective.summarize(forward_tape, forward['market_feeds'], forward['results'])
    if forward != summary or forward_tape['credit'] != etfs['credit']:
        raise ValueError('Prospective ETF ledger and dashboard disagree')
    brokers = etfs['brokers']
    if set(brokers) != {'monex', 'rakuten'}:
        raise ValueError('Missing broker verification records')
    for entry in brokers.values():
        if entry['status'] not in {'ok', 'unavailable'} or (entry['status'] == 'ok' and not entry['retrieved_at']):
            raise ValueError('Invalid broker verification status')
        codes = entry.get('available', [])
        if codes != sorted(set(codes)):
            raise ValueError('Duplicate broker availability tickers')
    regional = json.loads((output / taiwan.FILE).read_text())
    if (regional['trade_status'] != 'NO TRADE' or regional['license'] != taiwan.LICENSE
            or regional['credit'] != {key: list(row) for key, row in taiwan.CREDIT.items()}
            or data['taiwan']['markets'] != {key: value['date'] for key, value in regional['markets'].items()}):
        raise ValueError('Taiwan market attribution or public date disagrees')
    for venue, item in regional['markets'].items():
        for row in item['rows'].values():
            net = row['net']
            if net is not None and (venue != 'tpex' or len(net) != 4 or sum(net[:3]) != net[3]):
                raise ValueError('Invalid regional TPEx net trade')
    for study in regional['reference'].values():
        if study['trade_status'] != 'NO TRADE' or study['currency'] != 'TWD':
            raise ValueError('Unverified Taiwan execution claim')
    reports = output / 'reports'
    briefing = json.loads((reports / 'index.json').read_text())
    study = briefing['forward']
    if study['protocol'] != FORWARD_PROTOCOL or study['observations_checked_at'] != forward_tape['checked_at']:
        raise ValueError('Published briefing does not match the real-time observation tape')
    for case in study['cases']:
        observed, sealed, checked = (datetime.fromisoformat(stamp) for stamp in
                                     (case['first_seen'], case['sealed_at'], study['checked_at']))
        outcome = case['result']
        if observed > sealed or sealed > checked or (
            outcome and not sealed.astimezone(NEW_YORK).date().isoformat() < outcome['entry'] < outcome['exit']
        ):
            raise ValueError('Briefing includes a non-forward research result')
    if sessions:
        if (briefing['as_of'] != days[-1] or briefing['status'] != 'ready'
                or briefing['trade_status'] != 'NO TRADE' or len(briefing['patterns']) != 5
                or briefing['files'] != FILES or any(row['status'] != '研究中' for row in briefing['patterns'])):
            raise ValueError('Published product references an unsupported ETF signal')
        episode = briefing['episode']
        if briefing['market_video'] != market_video:
            raise ValueError('Market video evidence does not reconcile to the daily archive')
        actual = sessions[-1]['funds'][episode['fund']]
        if (episode['date'] != days[-1] or episode['amount'] != actual[0] or actual[2] != 'ok'
                or episode['classification'] != 'estimated' or episode['counterparty'] != 'unverified'
                or episode.get('display') != f"{episode['fund']}（{labels[episode['fund']]['ja']}）"
                or any(x['fund'] != episode['fund'] for x in episode['companies'])):
            raise ValueError('Published fund episode uses inconsistent claims')
        recent_case = episode['historical']['most_recent']
        if recent_case and (
            recent_case['fund'] != episode['fund'] or recent_case['end'] > episode['date']
            or recent_case['date'] >= episode['date'] or len(recent_case['prices']) != 6
        ):
            raise ValueError('Historical video example crosses the subject or time boundary')
        structure = json.loads((reports/'structure.json').read_text())
        structure_text = (reports/'structure.md').read_text()
        context = episode['structure']
        similar = (context['analogues'] or {}).get('most_recent')
        if (structure['schema']!='flow-structure-v1' or structure['as_of']!=episode['date']
                or structure['accepted'] or len(structure['hypotheses'])!=8 or context['date']!=episode['date']
                or structure['company']['fund']!=episode['fund'] or 'ETFIQ' not in structure_text
                or (similar and (similar['fund']!=episode['fund'] or similar['end']>episode['date']))):
            raise ValueError('Structure report mixes reporting periods or unsupported signals')
        if not (reports / FILES['image']).read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Missing briefing graphic')
        for kind in ('daily', 'weekly'):
            text = (reports / FILES[kind]).read_text()
            if 'ETFIQ' not in text or 'NO TRADE' not in text or briefing['as_of'] not in text:
                raise ValueError('Missing briefing provenance or restrictions')
        discovery = json.loads((reports / 'research.json').read_text())
        keys = [(row['ticker'], row['family']) for row in discovery['candidates']]
        if (len(keys) != 120 or len(set(keys)) != len(keys) or discovery['accepted'] != 0
                or any(row['status'] not in {'研究中', '棄却'} for row in discovery['candidates'])
                or 'NO TRADE' not in (reports / 'research.md').read_text()):
            raise ValueError('Invalid discovery publication')
    print(f'Verified ETF history: {len(sessions)} editions, {len(etfs["labels"]):,} tickers')
    print(f'Verified {len(data["catalog"]):,} series, {total:,} observations, {size / 1024**2:.1f} MiB')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
