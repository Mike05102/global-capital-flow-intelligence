"""Point-in-time ETF tests on executable session opens, in JPY."""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import isfinite, sqrt
from statistics import mean, stdev

import numpy as np
from scipy.stats import binomtest, pearsonr, spearmanr
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from gcfi.forecast_gate import first_observation, timestamp_with_offset as timestamp

HORIZONS = (1, 3, 5, 10, 20, 60)
FAMILIES = ('ridge', 'tree', 'forest', 'boosting', 'ensemble', 'condition')
MIN_TRAIN = 120
MIN_TEST = 30
ALPHA = .05


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


@dataclass(frozen=True)
class Opportunity:
    entry: datetime
    exit: datetime
    label_available: datetime
    price: tuple
    flow: tuple
    long: float
    benchmark: float
    regime: str


def session_features(ticker, history, publications, decision, time_basis):
    if time_basis not in {'publication', 'observed'}:
        raise ValueError('Unknown forecast clock')
    if len(history) != 21:
        return None
    if any(not positive(bar.get('close')) or
           timestamp(bar['close_available_at']) > decision for bar in history):
        return None
    raw_flow = []
    for bar in history:
        edition = publications.get(bar['date'])
        actual_release = edition and edition.get('initial_publication_at')
        if time_basis == 'publication' and (not actual_release or timestamp(actual_release) > decision
                or timestamp(edition['first_seen']) < timestamp(actual_release)):
            return None
        row = first_observation(edition, ticker, decision) if edition else None
        raw_flow.append(row[1] if row and row[1] is not None and isfinite(row[1]) else None)
    if None in raw_flow:
        return None
    close = [bar['close'] for bar in history]
    returns = [b / a - 1 for a, b in zip(close, close[1:])]
    daily_vol = stdev(returns)
    trade_volumes = [bar.get('volume') for bar in history[-6:]]
    if not all(positive(value) for value in trade_volumes):
        return None
    change = close[-1] / close[-6] - 1
    price = (returns[-1], change, close[-1] / close[0] - 1, daily_vol,
             trade_volumes[-1] / mean(trade_volumes[:-1]))
    rate = raw_flow[-1]
    streak = 0
    for value in reversed(raw_flow):
        if not value or not rate or (value > 0) != (rate > 0):
            break
        streak += 1 if rate > 0 else -1
    spread = stdev(raw_flow[:-1])
    z = (rate - mean(raw_flow[:-1])) / spread if spread else 0.
    features = (rate, rate - raw_flow[-2], sum(raw_flow[-5:]), float(streak), z)
    return price, features, 'up' if price[2] > 0 else 'down'


def instrument_trials(ticker, editions, bars, currency, entry_cost_bps, exit_cost_bps, fx, *, time_basis='publication'):
    """Use an explicit session calendar with nulls for unavailable opens/closes.

    Costs are per side, including commissions and slippage. FX must be a
    timestamped executable JPY rate, with long entries at ask and exits at bid.
    Session proceeds and features use the trusted first versions supplied by
    the adapter. Quotes are used within five minutes of the scheduled open.
    """
    if currency not in {'JPY', 'USD'} or not all(
            type(cost) in (int, float) and isfinite(cost) and 0 <= cost < 10000
            for cost in (entry_cost_bps, exit_cost_bps)):
        raise ValueError('Invalid currency or costs')
    result = {horizon: [] for horizon in HORIZONS}
    if not bars:
        return result
    days = [date.fromisoformat(bar['date']) for bar in bars]
    opens = [timestamp(bar['open_at']) for bar in bars]
    if days != sorted(set(days)) or opens != sorted(set(opens)):
        raise ValueError('Duplicate or unordered venue sessions')
    publications = {edition['date']: edition for edition in editions}
    fx_times = [timestamp(quote['at']) for quote in fx]
    if fx_times != sorted(set(fx_times)):
        raise ValueError('Duplicate or unordered FX quotes')

    def rate_at(instant, side):
        if currency == 'JPY':
            return 1.
        index = bisect_right(fx_times, instant) - 1
        if index < 0 or instant - fx_times[index] > timedelta(minutes=5):
            return None
        quote = fx[index]
        if (not positive(quote['bid']) or not positive(quote['ask'])
                or quote['ask'] < quote['bid'] or quote.get('kind') != 'executable_quote'
                or timestamp(quote['available_at']) > instant):
            return None
        return quote[side]

    def executable(index):
        bar = bars[index]
        if (bar.get('open_kind') != 'exchange_open_auction' or not positive(bar.get('open'))
                or not positive(bar.get('benchmark_open'))):
            return None
        ready = timestamp(bar['open_confirmed_at'])
        if ready < opens[index]:
            raise ValueError('An auction result cannot precede its execution')
        return bar['open'], bar['benchmark_open'], ready

    for index in range(21, len(bars) - 1):
        decision = opens[index] - timedelta(minutes=1)
        features = session_features(ticker, bars[index-21:index], publications, decision, time_basis)
        if features is None:
            continue
        price, flow, regime = features
        entry, ask = executable(index), rate_at(opens[index], 'ask')
        if entry is None or ask is None:
            continue
        for horizon, trials in result.items():
            if index + horizon >= len(bars):
                continue
            end = index + horizon
            exit_price, bid = executable(end), rate_at(opens[end], 'bid')
            if exit_price is None or bid is None:
                continue
            turnover_factor = (1 - exit_cost_bps / 10000) / (1 + entry_cost_bps / 10000)
            rate_factor = (bid / ask) * turnover_factor
            trials.append(Opportunity(
                opens[index], opens[end], max(entry[2], exit_price[2]), price, flow,
                exit_price[0] / entry[0] * rate_factor - 1,
                exit_price[1] / entry[1] * rate_factor - 1, regime,
            ))
    return result


def predict(family, training, tests, feature_set):
    def features(row):
        if feature_set == 'augmented':
            return (*row.price, *row.flow)
        if feature_set == 'price_volume':
            return row.price
        return row.price[:-1]
    x = np.array([features(row) for row in training])
    y = np.array([row.long for row in training])
    test = np.array([features(row) for row in tests])
    if family == 'condition':
        return condition(x, y, test, feature_set == 'augmented',
                         [row.regime for row in training], [row.regime for row in tests])
    estimators = {
        'ridge': make_pipeline(StandardScaler(), Ridge(alpha=10)),
        'tree': DecisionTreeRegressor(max_depth=2, min_samples_leaf=15, random_state=0),
        'forest': RandomForestRegressor(n_estimators=24, max_depth=3, min_samples_leaf=15, random_state=0),
        'boosting': GradientBoostingRegressor(n_estimators=30, max_depth=2, min_samples_leaf=15, random_state=0),
    }
    if family == 'ensemble':
        return np.mean([model.fit(x, y).predict(test) for model in estimators.values()], axis=0), None
    return estimators[family].fit(x, y).predict(test), None


FEATURES = ('return_1', 'return_5', 'return_20', 'volatility', 'volume_ratio',
            'flow_rate', 'flow_acceleration', 'flow_5', 'flow_streak', 'flow_z')


def condition(x, y, test, with_flow, train_regimes, test_regimes):
    train_regimes, test_regimes = np.array(train_regimes), np.array(test_regimes)
    best = (0., None, None, None)
    for regime in (None, 'up', 'down'):
        base = np.ones(len(x), dtype=bool) if regime is None else train_regimes == regime
        if base.sum() < 20:
            continue
        pool = []
        for index in range(x.shape[1]):
            lo, hi = np.quantile(x[base, index], [.25, .75])
            if lo < hi:
                pool.extend([((index, 'le', float(lo)), x[:, index] <= lo),
                             ((index, 'ge', float(hi)), x[:, index] >= hi)])
        for i, (rule, mask) in enumerate(pool):
            options = [((rule,), mask)]
            options.extend(((rule, second), mask & other) for second, other in pool[i+1:]
                           if second[0] != rule[0])
            for rules, selected in options:
                if with_flow and all(index < 5 for index, _, _ in rules):
                    continue
                selected = selected & base
                if selected.sum() < 20:
                    continue
                returns = y[selected]
                # Estimate all thresholds and select the regime in training.
                score = float(returns.mean() - returns.std(ddof=1) / sqrt(len(returns)))
                if score > best[0]:
                    best = (score, rules, float(returns.mean()), regime)

    estimates = np.zeros(len(test))
    if best[1] is None:
        return estimates, None
    selected = np.ones(len(test), dtype=bool)
    rules = []
    if best[3] is not None:
        selected &= test_regimes == best[3]
        rules.append({'feature': 'market_regime', 'operator': 'eq', 'threshold': best[3]})
    for index, op, threshold in best[1]:
        selected &= test[:, index] <= threshold if op == 'le' else test[:, index] >= threshold
        rules.append({'feature': FEATURES[index], 'operator': op, 'threshold': threshold})
    estimates[selected] = best[2]
    return estimates, rules


def nonoverlapping(rows):
    selected = []
    for row in rows:
        if not selected or row.entry >= selected[-1].exit:
            selected.append(row)
    return selected


def metric(trials, predictions, horizon):
    positions = [row for row, prediction in zip(trials, predictions) if prediction > 0]
    net = [row.long for row in positions]
    if not net:
        return {'sample': 0}
    wins = [r for r in net if r > 0]
    losses = [r for r in net if r < 0]
    n = len(net)
    p = len(wins) / n
    z = 1.959963984540054
    mid = (p + z*z / (2*n)) / (1 + z*z/n)
    radius = (z * sqrt(p*(1-p)/n + z*z/(4*n*n))) / (1 + z*z/n)
    all_returns = [row.long if signal > 0 else 0. for row, signal in zip(trials, predictions)]
    equity = high = 1.
    drawdown = 0.
    for value in all_returns:
        equity *= 1 + value
        high = max(high, equity)
        drawdown = max(drawdown, 1 - equity/high)
    spread = stdev(all_returns) if len(all_returns) > 1 else 0.
    return {'sample': n, 'win_rate': p, 'wilson95': [mid-radius, mid+radius], 'expected_return': mean(net),
            'avg_gain': mean(wins) if wins else None, 'avg_loss': mean(losses) if losses else None,
            'profit_factor': sum(wins)/-sum(losses) if losses else None, 'max_drawdown': drawdown,
            'sharpe': mean(all_returns)/spread*sqrt(252/horizon) if spread else None,
            'benchmark_excess': mean(row.long-row.benchmark for row in positions)}


def diagnostics(rows):
    results = []
    for label in ('all', 'up', 'down'):
        subset = [row for row in rows if label == 'all' or row.regime == label]
        values = [row.flow[0] for row in subset]
        targets = [row.long for row in subset]
        if len(subset) >= MIN_TEST and len(set(values)) > 1 and len(set(targets)) > 1:
            results.append({'regime': label, 'n': len(subset),
                            'pearson': float(pearsonr(values, targets).statistic),
                            'spearman': float(spearmanr(values, targets).statistic)})
    return results


def sign_p(values):
    active = [x for x in values if abs(x) > 1e-12]
    return binomtest(sum(x > 0 for x in active), len(active), .5, alternative='greater').pvalue if active else 1.


def test_horizon(rows, horizon):
    # Split by time, before discarding overlapping held positions on each side.
    if len(rows) < MIN_TRAIN + MIN_TEST:
        return {'status': 'insufficient', 'aligned': len(rows)}
    usual = int(len(rows)*.75)
    # Ensure the independent period can hold the prespecified sample count
    # at long horizons too, without searching for a favorable split.
    feasible = len(rows) - MIN_TEST * horizon
    boundary = max(MIN_TRAIN, min(usual, feasible))
    holdout = nonoverlapping(rows[boundary:])
    if len(holdout) < MIN_TEST:
        return {'status': 'insufficient', 'aligned': len(rows), 'holdout': len(holdout)}
    fit = [row for row in rows[:boundary] if row.label_available < holdout[0].entry - timedelta(minutes=1)]
    if len(fit) < MIN_TRAIN:
        return {'status': 'insufficient', 'aligned': len(rows), 'holdout': len(holdout)}
    folds = []
    split = [int(len(fit)*fraction) for fraction in (.50, .67, .83, 1.)]
    for first, last in zip(split, split[1:]):
        stop = fit[last].entry if last < len(fit) else holdout[0].entry
        validation = nonoverlapping([row for row in fit[first:last] if row.label_available < stop])
        if not validation:
            continue
        train = [row for row in fit[:first] if row.label_available < validation[0].entry - timedelta(minutes=1)]
        if len(train) >= 40 and len(validation) >= 3:
            folds.append((train, validation))
    if len(folds) < 2:
        return {'status': 'insufficient', 'aligned': len(rows), 'holdout': len(holdout)}

    def tune(feature_set):
        scores = {}
        for family in FAMILIES:
            returns = []
            for train, val in folds:
                predictions, _ = predict(family, train, val, feature_set)
                returns.extend(row.long if p > 0 else 0. for row, p in zip(val, predictions))
            scores[family] = mean(returns)
        family = max(FAMILIES, key=scores.get)
        predictions, rule = predict(family, fit, holdout, feature_set)
        return family, scores, predictions, rule

    base, base_scores, price_predictions, _ = tune('price')
    volume, volume_scores, volume_predictions, _ = tune('price_volume')
    full, full_scores, flow_predictions, rule = tune('augmented')
    return {'status': 'evaluated', 'aligned': len(rows), 'training': len(fit), 'folds': len(folds),
            'price_model': base, 'price_volume_model': volume, 'augmented_model': full,
            'price_validation_returns': base_scores, 'price_volume_validation_returns': volume_scores,
            'augmented_validation_returns': full_scores, 'condition': rule,
            **paired_metrics(holdout, horizon, price_predictions, volume_predictions, flow_predictions)}


def paired_metrics(holdout, horizon, price_predictions, volume_predictions, flow_predictions):
    baseline = metric(holdout, price_predictions, horizon)
    strategy = metric(holdout, flow_predictions, horizon)
    active = [row for row, p in zip(holdout, flow_predictions) if p > 0]

    def difference(comparator):
        return [row.long * (int(b > 0) - int(a > 0))
                for row, a, b in zip(holdout, comparator, flow_predictions)]

    paired = difference(price_predictions)
    volume_paired = difference(volume_predictions)
    p = 1.
    if len(active) >= MIN_TEST and all(
            mean(values) > 0 and sum(abs(x) > 1e-12 for x in values) >= MIN_TEST
            for values in (paired, volume_paired)):
        # All one-sided claims must pass, including improvement over an
        # otherwise identical volume-aware model to isolate the flow signal.
        p = max(sign_p(paired), sign_p(volume_paired), sign_p([row.long for row in active]),
                sign_p([row.long-row.benchmark for row in active]))
    return {'holdout': len(holdout), 'test_start': holdout[0].entry.isoformat(),
            'test_end': holdout[-1].exit.isoformat(), 'paired_mean': mean(paired),
            'volume_paired_mean': mean(volume_paired), 'price': baseline,
            'price_volume': metric(holdout, volume_predictions, horizon),
            'augmented': strategy, 'lead_correlations': diagnostics(holdout), 'p': float(p)}


def holm(reports):
    ordered = sorted(reports, key=lambda row: row.get('p', 1.))
    running = 0.
    for i, report in enumerate(ordered):
        running = max(running, min(1., report.get('p', 1.) * (len(ordered)-i)))
        if report['status'] == 'evaluated':
            report['adjusted_p'] = running
            # A statistical candidate still requires separate market coverage review.
            report['statistical_pass'] = (running < ALPHA and report['augmented']['expected_return'] > 0
                                          and report['augmented']['benchmark_excess'] > 0)


def evaluate(editions, market):
    """One comparison family for all registered instruments and horizons."""
    results = []
    for ticker, dataset in sorted(market.items()):
        trials = instrument_trials(ticker, editions, dataset['bars'], dataset['currency'],
                                   dataset['entry_cost_bps'], dataset['exit_cost_bps'], dataset.get('fx', []))
        results.extend({'ticker': ticker, 'horizon': h, **test_horizon(trials[h], h)} for h in HORIZONS)
    holm(results)
    return {'status': 'NO TRADE', 'horizons': list(HORIZONS), 'results': results,
            'registered': len(market), 'verified_executable_prices': sum(
                bar.get('open_kind') == 'exchange_open_auction' and positive(bar.get('open'))
                for dataset in market.values() for bar in dataset['bars'])}
