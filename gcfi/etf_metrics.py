"""Describe ETF flows on a common session calendar without filling gaps."""
import statistics

WINDOWS = (1, 5, 20, 60)
INDEX_GROUPS = {
    'SPY': 'S&P 500', 'VOO': 'S&P 500', 'IVV': 'S&P 500', 'SPYM': 'S&P 500',
    'SPLG': 'S&P 500', 'QQQ': 'Nasdaq-100', 'QQQM': 'Nasdaq-100',
    'IWM': 'Russell 2000', 'VTWO': 'Russell 2000',
    'AGG': 'Bloomberg U.S. Aggregate Bond', 'BND': 'Bloomberg U.S. Aggregate Bond (浮動調整)',
}
THEME_SECTORS = {
    'banks': '金融', 'finance': '金融', 'insurance': '金融',
    'energy': 'エネルギー', 'oil-gas': 'エネルギー', 'natural-resources': '資源',
    'health': '医療', 'biotech': '医療', 'medical-devices': '医療', 'therapeutics': '医療',
    'semis': '情報技術', 'ai': '情報技術', 'ai-infra': '情報技術', 'robotics': '情報技術',
    'materials': '素材', 'utilities': '公益', 'defense': '資本財・防衛',
    'gold': '貴金属', 'silver': '貴金属', 'bitcoin': '暗号資産', 'ether': '暗号資産',
}
SECTOR_FUNDS = {
    'XLK': '情報技術', 'VGT': '情報技術', 'XLF': '金融', 'VFH': '金融',
    'XLE': 'エネルギー', 'VDE': 'エネルギー', 'XLB': '素材', 'VAW': '素材',
    'XLV': '医療', 'VHT': '医療', 'XLU': '公益', 'VPU': '公益',
    'XLI': '資本財', 'VIS': '資本財', 'XLC': '通信', 'VTEB': '債券',
    'XLY': '一般消費財', 'XLP': '生活必需品', 'XLRE': '不動産',
}


REGIONS = {
    'japan': '日本', 'india': 'インド', 'europe': '欧州', 'china-region': '中国地域',
    'pacific-asia': 'アジア太平洋', 'asia-ex-japan': '日本除くアジア太平洋',
    'latin-america': '中南米', 'emerging-markets': '新興国',
}
SECTORS = {
    'sector-communications': '通信', 'sector-consumer-cyclical': '一般消費財',
    'sector-consumer-defensive': '生活必需品', 'sector-energy': 'エネルギー',
    'sector-financial': '金融', 'sector-health': '医療', 'sector-industrials': '資本財',
    'sector-materials': '素材', 'sector-real-estate': '不動産', 'sector-real-estate-global': '不動産',
    'sector-technology': '情報技術', 'sector-utilities': '公益',
}


def classify(labels, profiles, leverage, taxonomy):
    for ticker, item in labels.items():
        profile = profiles.get(ticker, {})
        leveraged = leverage.get(ticker, {})
        placement = taxonomy.get(ticker, {})
        segment = placement.get('segment')
        group = placement.get('group')
        category = placement.get('category')
        region = item.get('region') or REGIONS.get(segment)
        if group == 'us-stocks':
            region = region or '米国'
        elif segment and segment.startswith('global-'):
            region = region or 'グローバル'
        item.update(
            region=region,
            sector=SECTOR_FUNDS.get(ticker) or THEME_SECTORS.get(item.get('theme')) or SECTORS.get(segment),
            segment=segment,
            classification_status=placement.get('status'),
            index=INDEX_GROUPS.get(ticker) or profile.get('index'),
            strategy=leveraged.get('strategy') or profile.get('strategy') or (category if placement.get('status') == 'desk' else group),
            asset=category if category in {'stocks', 'bonds', 'commodities', 'allocation', 'crypto'}
            else profile.get('asset') or item.get('category') or None,
            leverage=leveraged.get('factor'),
        )


def flow_metrics(labels, sessions, profiles):
    if not sessions:
        return {}
    # The SPY series supplies additional reported dates. If it is absent or
    # skips an archived date, every archived date still remains in the calendar.
    snapshot = {record['date']: record['funds'] for record in sessions}
    oldest_profile = {d for d, _ in profiles.get('SPY', {}).get('daily', [])}
    dates = sorted(set(snapshot) | oldest_profile)
    latest = sessions[-1]['date']
    dates = [d for d in dates if d <= latest][-61:]
    result = {}
    for ticker in sessions[-1]['funds']:
        profile = dict(profiles.get(ticker, {}).get('daily', []))
        series = []
        rates = []
        for day in dates:
            row = snapshot.get(day, {}).get(ticker)
            series.append(row[0] if row else profile.get(day))
            rates.append(row[1] if row else None)
        value = series[-1]
        if value is None:
            continue
        windows = {}
        for days in WINDOWS:
            eligible = series[-days:]
            if len(eligible) == days and all(n is not None for n in eligible):
                windows[str(days)] = sum(eligible)
        streak = 0
        if value:
            for point in reversed(series):
                if not point or (point > 0) != (value > 0):
                    break
                streak += 1 if value > 0 else -1
        previous = rates[-2] if len(rates) > 1 else None
        baseline = series[-21:-1]
        z = None
        if len(baseline) == 20 and all(point is not None for point in baseline):
            spread = statistics.stdev(baseline)
            if spread > 0:
                z = round((value - statistics.mean(baseline)) / spread, 3)
        result[ticker] = {'windows': windows, 'streak': streak, 'z': z,
                          'acceleration': round(rates[-1] - previous, 5)
                          if rates[-1] is not None and previous is not None else None}
    return result


def same_index_offsets(labels, funds):
    groups = {}
    for ticker, (flow, _rate, status, _reversal) in funds.items():
        group = labels[ticker].get('index')
        # Do not conflate leveraged or unknown index products with the core
        # vehicles. Only separately confirmed core groups enter this proxy.
        if not group or ticker not in INDEX_GROUPS or status != 'ok' or not flow:
            continue
        item = groups.setdefault(group, {'in': 0, 'out': 0, 'funds': 0})
        item['in' if flow > 0 else 'out'] += abs(flow)
        item['funds'] += 1
    return [{'index': index, **item, 'overlap': min(item['in'], item['out'])}
            for index, item in groups.items() if item['in'] and item['out']]
