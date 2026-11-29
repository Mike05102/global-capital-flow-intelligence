"""Approved, normalized market feeds and reusable liquidity measurements."""
import json
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from gcfi.backtest import positive, timestamp
from gcfi.etf_holdings import usable_cusip

NY = ZoneInfo('America/New_York')
REGISTRY = Path('data/market-feeds.json')


def load_market(today, registry=REGISTRY):
    # Only repositoried, individually vetted adapters can populate this layer.
    if not registry.exists():
        return {}
    feeds = json.loads(registry.read_text())
    data = {}
    for ticker, feed in feeds.items():
        if not all(feed.get(key, '').startswith('https://') for key in ('source', 'terms')):
            raise ValueError(f'Market feed without provenance for {ticker}')
        if feed.get('public_redistribution') is not True:
            raise ValueError(f'Market feed without redistribution rights for {ticker}')
        path = registry.parent / feed['file']
        if not path.resolve().is_relative_to(registry.parent.resolve()):
            raise ValueError('Market feed must be in the approved registry directory')
        dataset = json.loads(path.read_text())
        days = [date.fromisoformat(bar['date']) for bar in dataset['bars']]
        if not days or days != sorted(set(days)) or days[-1] > today or dataset['currency'] not in {'USD', 'JPY'}:
            raise ValueError(f'Invalid market calendar or currency for {ticker}')
        if feed.get('cusip') and not usable_cusip(feed['cusip']):
            raise ValueError(f'Invalid market identifier for {ticker}')
        data[ticker] = {**dataset, 'source': feed['source'], 'terms': feed['terms'], 'cusip': feed.get('cusip')}
    return data


def equity_liquidity(exposure, market):
    """Compare modeled USD allocation to the preceding 20 verified venues days."""
    assets = {data['cusip']: (ticker, data) for ticker, data in market.items()
              if data.get('cusip') and data['currency'] == 'USD'}
    day = date.fromisoformat(exposure['date'])
    for row in exposure['rows']:
        row.update(avg_turnover_usd=None, flow_to_turnover_pct=None, market_cap_usd=None,
                   prior_return_pct=None)
        if row['cusip'] not in assets:
            continue
        ticker, dataset = assets[row['cusip']]
        prior = [bar for bar in dataset['bars'] if bar['date'] < exposure['date']][-20:]
        known = [bar for bar in prior if bar.get('available_at')
                 and timestamp(bar['available_at']).astimezone(NY).date() < day]
        if len(known) != 20 or day - date.fromisoformat(known[-1]['date']) > timedelta(days=7):
            continue
        turnover = [bar.get('turnover_usd') for bar in known]
        if not all(positive(amount) for amount in turnover):
            continue
        avg = sum(turnover) / len(turnover)
        price = known[-1].get('close')
        previous = known[-2].get('close')
        cap = known[-1].get('market_cap_usd')
        row.update(ticker=ticker, market_source=dataset['source'], avg_turnover_usd=avg,
                   market_last_session=known[-1]['date'], flow_to_turnover_pct=100*row['estimated']/avg,
                   market_cap_usd=cap if positive(cap) else None,
                   prior_return_pct=100*(price/previous - 1) if positive(price) and positive(previous) else None)
    gross = sum(abs(row['estimated']) for row in exposure['rows'])
    exposure['allocation_concentration'] = ({
        'absolute_net_usd': gross,
        'top5_share': sum(sorted((abs(row['estimated']) for row in exposure['rows']), reverse=True)[:5])/gross,
        'hhi': sum((row['estimated']/gross)**2 for row in exposure['rows']),
    } if gross else None)
    return exposure
