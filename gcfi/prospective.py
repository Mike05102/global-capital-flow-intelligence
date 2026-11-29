"""Track ETF observations and freeze out-of-sample estimates before the open."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import isfinite

from gcfi.backtest import (HORIZONS, MIN_TEST, MIN_TRAIN, Opportunity, holm, instrument_trials,
                           paired_metrics, predict, session_features, timestamp)

ARCHIVE = 'prospective-etf.json'
PROTOCOL = 'ridge-v1'
CONTROLS = ('price', 'price_volume', 'augmented')
MIN_LEAD = timedelta(minutes=20)
KEEP_SESSIONS = 2600


def empty_tape(checked_at):
    return {'schema': 1, 'protocol': PROTOCOL, 'started_at': checked_at, 'checked_at': None,
            'polls': 0, 'feed': 'unavailable', 'observations': {}, 'cases': []}


def record(tape, current, checked_at, outcome, source_url, watchlist):
    """Only the live endpoint can seed the forward tape. Never enroll a backfill."""
    checked = timestamp(checked_at)
    previous = tape['checked_at']
    if previous and checked <= timestamp(previous):
        return
    if outcome not in {'fetched', 'not_modified', 'cache', 'stale', 'unavailable'}:
        raise ValueError('Unknown forward feed condition')
    tape.update(checked_at=checked_at, feed=outcome, polls=tape['polls'] + 1)
    if not current or outcome in {'stale', 'unavailable'}:
        return
    if current['source'] != source_url or timestamp(current['retrieved_at']) > checked:
        raise ValueError('Invalid prospective observation origin')
    all_observations = tape['observations']
    day = current['date']
    if (all_observations and day < max(all_observations)) or date.fromisoformat(day) > checked.date():
        raise ValueError('Prospective ETF feed date moved outside the observation window')
    versions = all_observations.setdefault(day, [])
    selected = {key: current['funds'][key] for key in watchlist if key in current['funds']}
    if not versions or selected != versions[-1]['funds']:
        versions.append({'observed_at': checked_at, 'source_received_at': current['retrieved_at'],
                         'source': source_url, 'funds': selected})
    for expired in sorted(all_observations)[:-KEEP_SESSIONS]:
        del all_observations[expired]


def version_at(tape, day, cutoff):
    versions = tape['observations'].get(day, ())
    return next((row for row in reversed(versions) if timestamp(row['observed_at']) <= cutoff), None)


def first_editions(tape):
    return [{'date': day, 'first_seen': versions[0]['observed_at'], 'funds': versions[0]['funds']}
            for day, versions in sorted(tape['observations'].items())]


def trade_calendar(dataset):
    """Merge official upcoming opens and realized bars without guessing trading days."""
    bars = dataset['bars']
    if not bars:
        return []
    future = dataset.get('calendar', [])
    if [point['date'] for point in future] != sorted({point['date'] for point in future}):
        raise ValueError('Duplicated or unordered upcoming sessions')
    realized = {point['date']: point for point in bars}
    opens = {point['date']: point for point in future}
    for day in realized.keys() & opens.keys():
        if timestamp(realized[day]['open_at']) != timestamp(opens[day]['open_at']):
            raise ValueError('Realized venue session contradicts its schedule')
    calendar = bars + [point for point in future if point['date'] > bars[-1]['date']]
    stamps = [timestamp(point['open_at']) for point in calendar]
    if stamps != sorted(set(stamps)):
        raise ValueError('Duplicate or unordered prospective open times')
    return calendar


def sealed_estimate(ticker, horizon, target, history, publications, decision, training):
    train = [row for row in training if row.label_available <= decision]
    if len(train) < MIN_TRAIN:
        return None
    features = session_features(ticker, history, publications, decision, 'observed')
    if features is None:
        return None
    entry = timestamp(target['open_at'])
    price, flow, regime = features
    instance = Opportunity(entry, entry, decision, price, flow, 0., 0., regime)
    estimates = {key: float(predict('ridge', train, [instance], key)[0][0]) for key in CONTROLS}
    return {'ticker': ticker, 'horizon': horizon, 'entry_at': entry.isoformat(),
            'observed_through': history[-1]['date'], 'decision_at': decision.isoformat(),
            'estimates': estimates, 'price_features': list(price), 'flow_features': list(flow),
            'regime': regime, 'training': len(train), 'outcome': None}


def advance(tape, market, now, watchlist):
    """Settle only decisions already in the previous public tape, then enroll new cases."""
    cases = tape['cases']
    existing = defaultdict(list)
    for case in cases:
        existing[case['ticker'], case['horizon']].append(case)
    editions = first_editions(tape)
    publications = {row['date']: row for row in editions}
    for ticker, dataset in sorted(market.items()):
        bars = dataset['bars']
        trials = instrument_trials(ticker, editions, bars, dataset['currency'], dataset['entry_cost_bps'],
                                   dataset['exit_cost_bps'], dataset.get('fx', []), time_basis='observed')
        calendar = trade_calendar(dataset)
        indices = {timestamp(point['open_at']): index for index, point in enumerate(calendar)}
        upcoming = next((i for i, point in enumerate(calendar)
                         if timestamp(point['open_at']) > now), None)
        for horizon, realized in trials.items():
            previous = existing[ticker, horizon]
            outcomes = {row.entry: row for row in realized if row.label_available <= now}
            for case in previous:
                entry = timestamp(case['entry_at'])
                if case['outcome'] is None and entry in outcomes:
                    result = outcomes[entry]
                    case['outcome'] = {'exit_at': result.exit.isoformat(),
                                       'label_available_at': result.label_available.isoformat(),
                                       'settled_at': now.isoformat(), 'long': result.long,
                                       'benchmark': result.benchmark}
            if upcoming is None or upcoming < 21:
                continue
            target = calendar[upcoming]
            if timestamp(target['open_at']) - now < MIN_LEAD:
                continue
            last_index = indices.get(timestamp(previous[-1]['entry_at'])) if previous else None
            if previous and (last_index is None or upcoming - last_index < horizon):
                continue
            case = sealed_estimate(ticker, horizon, target, calendar[upcoming-21:upcoming],
                                   publications, now, realized)
            if case:
                cases.append(case)

    # Count the entire declared hypothesis family, including instruments that
    # still have no eligible tape, so missing groups cannot relax correction.
    results = []
    for ticker in sorted(watchlist):
        for horizon in HORIZONS:
            settled = []
            for case in existing.get((ticker, horizon), []):
                if not case['outcome']:
                    continue
                outcome = case['outcome']
                trial = Opportunity(timestamp(case['entry_at']), timestamp(outcome['exit_at']),
                                    timestamp(outcome['label_available_at']), tuple(case['price_features']),
                                    tuple(case['flow_features']), outcome['long'], outcome['benchmark'], case['regime'])
                if settled and trial.entry < settled[-1][0].exit:
                    raise ValueError('Overlapping prospective outcomes')
                settled.append((trial, case['estimates']))
            row = {'ticker': ticker, 'horizon': horizon, 'status': 'insufficient', 'settled': len(settled)}
            if len(settled) >= MIN_TEST:
                signals = [[values[key] for _, values in settled] for key in CONTROLS]
                row.update(paired_metrics([trial for trial, _ in settled], horizon, *signals), status='evaluated')
            results.append(row)
    holm(results)
    return results


def summarize(tape, market_count, results):
    observations = tape['observations']
    counts = Counter(case['outcome'] is not None for case in tape['cases'])
    return {'status': 'NO TRADE', 'clock': 'first_observed', 'protocol': PROTOCOL,
            'started_at': tape['started_at'], 'checked_at': tape['checked_at'], 'polls': tape['polls'],
            'feed': tape['feed'], 'days': len(observations),
            'latest_period': max(observations, default=None),
            'latest_first_observed': observations[max(observations)][0]['observed_at'] if observations else None,
            'revisions': sum(len(versions)-1 for versions in observations.values()),
            'market_feeds': market_count, 'forecasts': len(tape['cases']), 'settled': counts[True],
            'evaluated': sum(row['status'] == 'evaluated' for row in results),
            'results': [row for row in results if row['status'] == 'evaluated']}


def validate(tape, source_url):
    if tape['schema'] != 1 or tape['protocol'] != PROTOCOL:
        raise ValueError('Unknown prospective tape protocol')
    start, checked = timestamp(tape['started_at']), timestamp(tape['checked_at'])
    if checked < start or tape['polls'] < 1 or len(tape['observations']) > KEEP_SESSIONS:
        raise ValueError('Invalid prospective tape boundary')
    for day, versions in tape['observations'].items():
        if not versions or date.fromisoformat(day) > checked.date():
            raise ValueError('Invalid prospective data period')
        first = timestamp(versions[0]['observed_at'])
        if version_at(tape, day, first) != versions[0]:
            raise ValueError('Cannot replay the first observed ETF edition')
        previous = None
        last = None
        for version in versions:
            observed = timestamp(version['observed_at'])
            if (version['source'] != source_url or not start <= observed <= checked
                    or timestamp(version['source_received_at']) > observed
                    or (previous and (observed <= previous or last == version['funds']))):
                raise ValueError('Invalid order or provenance in prospective ETF versions')
            previous, last = observed, version['funds']
    keys = set()
    for case in tape['cases']:
        key = (case['ticker'], case['horizon'], timestamp(case['entry_at']))
        decision = timestamp(case['decision_at'])
        if (key in keys or case['horizon'] not in HORIZONS or not start <= decision <= checked
                or key[2] - decision < MIN_LEAD or case['training'] < MIN_TRAIN
                or set(case['estimates']) != set(CONTROLS) or not all(map(isfinite, case['estimates'].values()))):
            raise ValueError('Invalid frozen prospective forecast')
        keys.add(key)
        if outcome := case['outcome']:
            if not (key[2] < timestamp(outcome['exit_at']) <= timestamp(outcome['label_available_at'])
                    <= timestamp(outcome['settled_at']) <= checked):
                raise ValueError('Invalid prospective outcome chronology')
