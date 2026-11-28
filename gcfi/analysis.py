"""Descriptive flow statistics and isolated, exploratory FX validation."""
import math
import statistics
from bisect import bisect_right
from datetime import date, timedelta

import numpy as np
from scipy.stats import binomtest, pearsonr, spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

HORIZONS = (1, 3, 5, 10, 20, 60)
FEATURES = ('1観測日リターン', '5観測日リターン', '20観測日リターン', '20観測日ボラティリティ')
COST_BPS = 10


def flow_statistics(rows):
    values = [row['net_flow'] for row in rows]
    expected_dates = [date.fromisoformat(row['period_end']) for row in rows]

    def complete_window(weeks):
        if len(values) < weeks or any(v is None for v in values[-weeks:]):
            return None
        window = expected_dates[-weeks:]
        if any((b - a).days != 7 for a, b in zip(window, window[1:])):
            return None
        return sum(values[-weeks:])

    latest = values[-1]
    baseline = values[-53:-1]
    zscore = None
    if latest is not None and len(baseline) == 52 and all(v is not None for v in baseline):
        if complete_window(53) is not None and (deviation := statistics.stdev(baseline)):
            zscore = (latest - statistics.mean(baseline)) / deviation
    streak = None if latest is None else 0
    if latest:
        for index in range(len(values) - 1, -1, -1):
            value = values[index]
            if not value or (value > 0) != (latest > 0):
                break
            if index < len(values) - 1 and (expected_dates[index + 1] - expected_dates[index]).days != 7:
                break
            streak += 1 if latest > 0 else -1
    return {
        'windows': {'1d': None, **{f'{n}w': complete_window(n) for n in (1, 4, 13, 52)}},
        'cumulative': sum(values) if len(values) and complete_window(len(values)) is not None else None,
        'zscore': zscore,
        'acceleration': latest - values[-2] if complete_window(2) is not None else None,
        'streak': streak,
    }


def position_statistics(rows):
    latest = rows[-1]
    previous = rows[-2] if len(rows) > 1 else None
    change = None
    if previous and latest['value'] is not None and previous['value'] is not None:
        gap = date.fromisoformat(latest['period_end']) - date.fromisoformat(previous['period_end'])
        if gap.days == 7:
            change = latest['value'] - previous['value']
    return {'change': change, 'net_share': latest['value'] / latest['open_interest']
            if latest['open_interest'] and latest['value'] is not None else None}


def holm(pvalues):
    ordered = sorted(enumerate(pvalues), key=lambda pair: pair[1])
    result, running = [1.0] * len(ordered), 0.0
    for rank, (index, pvalue) in enumerate(ordered):
        running = max(running, min(1.0, pvalue * (len(ordered) - rank)))
        result[index] = running
    return result


def metrics(returns, start, end, horizon, benchmark):
    wins = returns[returns > 0]
    losses = returns[returns < 0]
    n = len(returns)
    if not n:
        return None
    test = binomtest(len(wins), n, alternative='greater')
    interval = binomtest(len(wins), n).proportion_ci(method='wilson')
    wealth = np.r_[1.0, np.cumprod(1 + returns)]
    sigma = returns.std(ddof=1) if n > 1 else 0
    return {'samples': n, 'win_rate': len(wins) / n, 'ci95': [interval.low, interval.high],
            'mean_return': float(returns.mean()), 'mean_win': float(wins.mean()) if len(wins) else None,
            'mean_loss': float(losses.mean()) if len(losses) else None,
            'profit_factor': float(wins.sum() / -losses.sum()) if len(losses) else None,
            'max_drawdown': float(np.min(wealth / np.maximum.accumulate(wealth) - 1)),
            'sharpe': float(returns.mean() / sigma * math.sqrt(252 / horizon)) if sigma else None,
            'benchmark_excess': float((returns - benchmark).mean()), 'p_value': test.pvalue,
            'start': start, 'end': end}


def features(prices, index):
    returns = np.diff(np.log(prices[index - 20:index + 1]))
    return [prices[index] / prices[index - lag] - 1 for lag in (1, 5, 20)] + [float(returns.std())]


def make_samples(rows, horizon):
    observed = [row for row in rows if row['price'] is not None]
    dates = [date.fromisoformat(row['period_end']) for row in observed]
    prices = np.array([row['price'] for row in observed])
    samples = []
    for entry in range(25, len(prices) - horizon, horizon):
        # H.10 is batched weekly. Delay features by 14 days as an explicit
        # exploratory assumption. This does not establish point-in-time vintages.
        feature = bisect_right(dates, dates[entry] - timedelta(days=14)) - 1
        if feature >= 20:
            samples.append((dates[entry].isoformat(), dates[entry + horizon].isoformat(),
                            features(prices, feature), prices[entry + horizon] / prices[entry] - 1))
    return samples


def factories():
    return {
        'ロジスティック回帰': lambda: make_pipeline(StandardScaler(), LogisticRegression(C=.3)),
        '決定木': lambda: DecisionTreeClassifier(max_depth=3, min_samples_leaf=12, random_state=7),
        'Random Forest': lambda: RandomForestClassifier(n_estimators=40, max_depth=4, min_samples_leaf=8, random_state=7),
        'Gradient Boosting': lambda: HistGradientBoostingClassifier(max_iter=45, max_leaf_nodes=7, l2_regularization=2, random_state=7),
    }


def run_horizon(rows, horizon):
    samples = make_samples(rows, horizon)
    if len(samples) < 35:
        return {'horizon': horizon, 'available': False, 'samples': len(samples), 'models': []}
    entries, exits, x, raw_returns = zip(*samples)
    x, raw_returns = np.array(x), np.array(raw_returns)
    outcomes = raw_returns > 0
    cost = COST_BPS / 10000
    final_start = int(len(samples) * .8)
    cuts = [int(len(samples) * part) for part in (.5, .6, .7, .8)]
    walk = {name: [] for name in (*factories(), 'アンサンブル')}
    independent = {}
    for start, stop in zip(cuts, cuts[1:] + [len(samples)]):
        # Purge every training label whose exit is on or after the evaluation entry.
        train_end = bisect_right(exits, entries[start - 1])
        if train_end < 12 or len(np.unique(outcomes[:train_end])) < 2:
            continue
        predictions = {}
        for name, factory in factories().items():
            model = factory()
            model.fit(x[:train_end], outcomes[:train_end])
            predictions[name] = model.predict_proba(x[start:stop])[:, 1]
        predictions['アンサンブル'] = np.mean(list(predictions.values()), axis=0)
        for name, probabilities in predictions.items():
            direction = np.where(probabilities >= .5, 1, -1)
            raw = raw_returns[start:stop]
            strategy = direction * raw - cost
            benchmark = raw - cost
            score = metrics(strategy, entries[start], exits[stop - 1], horizon, benchmark)
            if start == final_start:
                independent[name] = score
            else:
                walk[name].append(score)
    models = [{'name': name, 'walk_forward': folds, 'holdout': independent.get(name)}
              for name, folds in walk.items()]
    development = x[:final_start - 1]
    returns = raw_returns[:final_start - 1]
    correlations = []
    conditions = []
    for index, label in enumerate(FEATURES):
        column = development[:, index]
        if np.ptp(column) and np.ptp(returns):
            correlations.append({'feature': label, 'pearson': float(pearsonr(column, returns).statistic),
                                 'spearman': float(spearmanr(column, returns).statistic)})
    # Search thresholds on development history only. Evaluate one frozen
    # conjunction per horizon once, using the held-out observations.
    options = [(index, float(np.quantile(development[:, index], quantile)), quantile)
               for index in range(len(FEATURES)) for quantile in (.25, .75)]
    for first, a in enumerate(options):
        for b in options[first + 1:]:
            if a[0] == b[0]:
                continue
            mask = condition_mask(development, a) & condition_mask(development, b)
            if mask.sum() >= 12:
                conditions.append((abs(float((returns[mask] > 0).mean()) - .5), a, b))
    condition = None
    if conditions:
        _, a, b = max(conditions, key=lambda candidate: candidate[0])
        held = raw_returns[final_start:]
        mask = condition_mask(x[final_start:], a) & condition_mask(x[final_start:], b)
        condition = {'rules': [{'feature': FEATURES[index], 'operator': '≤' if q < .5 else '≥', 'threshold': threshold}
                               for index, threshold, q in (a, b)],
                     'holdout_samples': int(mask.sum()),
                     'holdout_up_fraction': float((held[mask] > 0).mean()) if mask.any() else None}
    return {'horizon': horizon, 'available': bool(independent), 'samples': len(samples), 'models': models,
            'correlations': correlations, 'condition': condition,
            'scatter': [[float(a), float(b)] for a, b in zip(development[-120:, 1], returns[-120:])]}


def condition_mask(x, option):
    index, threshold, quantile = option
    return x[:, index] <= threshold if quantile < .5 else x[:, index] >= threshold


def research(rows):
    horizons = [run_horizon(rows, horizon) for horizon in HORIZONS]
    scores = [model['holdout'] for horizon in horizons for model in horizon['models'] if model['holdout']]
    for score, adjusted in zip(scores, holm([score['p_value'] for score in scores])):
        score['holm_p'] = adjusted
    return {'status': 'NO TRADE', 'cost_bps': COST_BPS, 'horizons': horizons,
            'reason': '為替参考値の初回公表履歴と約定可能価格を確認できていないため、売買判定に使用できません。'}
