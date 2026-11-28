"""SEC published MMF net subscriptions and redemptions."""
import calendar
import json
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from gcfi.data import download, observation

BASE = 'https://www.sec.gov'
STATS = BASE + '/data-research/statistics-data-visualizations/money-market-fund-statistics'
FLOWS = STATS + '/money-market-funds-flows'
ASSETS = STATS + '/money-market-funds-assets-liabilities'
TOPICS = {
    'total': ('全 MMF', 'Total', None),
    'government': ('政府系 合計', 'Government', None),
    'prime': ('Prime 合計', 'Prime', None),
    'exempt': ('非課税 合計', 'Tax Exempt', None),
    'government-agency': ('政府系 Government', 'Government', 'Government'),
    'government-treasury': ('政府系 Treasury', 'Government', 'Treasury'),
    'prime-institutional': ('Prime 機関', 'Prime', 'Institutional'),
    'prime-retail': ('Prime 個人', 'Prime', 'Retail'),
    'exempt-institutional': ('非課税 機関', 'Tax Exempt', 'Institutional'),
    'exempt-retail': ('非課税 個人', 'Tax Exempt', 'Retail'),
}


def chart_url(page, stem):
    pattern = rf"""getJSON\(\s*['"](/files/\d{{4}}-\d{{2}}/{stem}_\d{{2}}-\d{{2}}-\d{{4}}\.json)['"]"""
    urls = set(re.findall(pattern, page.decode('utf-8')))
    if len(urls) != 1:
        raise ValueError(f'SEC chart reference changed: {stem}')
    return BASE + urls.pop()


def values(chart, parent, leaf, total):
    if leaf:
        points = chart[parent][leaf]['data']
    else:
        label = total if parent == 'Total' else parent
        points = next(entry['data'] for entry in chart['Total'] if entry['name'] == label)
    result = {}
    for point in points:
        month, value = point['name'], point['y']
        if not re.fullmatch(r'\d{4}-\d{2}', month) or month in result:
            raise ValueError('Unexpected SEC MMF observation period')
        if value is not None and (not isinstance(value, (int, float)) or not math.isfinite(value)):
            raise ValueError('Unexpected SEC MMF value')
        result[month] = value
    return result


def parse(flow_body, asset_body, flow_url, asset_url, retrieved, today):
    flow_chart = json.loads(flow_body)['Section.3_Flows_Table.3.9']
    asset_chart = json.loads(asset_body)['Section.2_Assets_and_Liabilities_Table.2.1']
    if any(chart['metadata']['units'].lower() != 'usd' for chart in (flow_chart, asset_chart)):
        raise ValueError('Unexpected SEC MMF units')
    combined = {}
    for key, (label, parent, leaf) in TOPICS.items():
        flows = values(flow_chart['data'], parent, leaf, 'Total')
        assets = values(asset_chart['data'], parent, leaf, 'Net Assets')
        rows = []
        for month, net in sorted(flows.items()):
            year, mm = map(int, month.split('-'))
            end = date(year, mm, calendar.monthrange(year, mm)[1]).isoformat()
            if end > today.isoformat():
                raise ValueError('SEC MMF reports a future observation')
            previous = f'{year - 1}-12' if mm == 1 else f'{year}-{mm - 1:02d}'
            aum = assets.get(month)
            baseline = assets.get(previous)
            row = observation(end, retrieved[0], flow_url, start=month + '-01', currency='USD', flow=net)
            row.update(aum=aum, flow_rate=net / baseline if net is not None and baseline and baseline > 0 else None,
                       aum_source_url=asset_url if aum is not None or baseline is not None else None,
                       aum_retrieved_at=retrieved[1] if aum is not None or baseline is not None else None)
            rows.append(row)
        if not rows:
            raise ValueError(f'Missing SEC MMF category: {key}')
        combined[f'mmf-{key}'] = {'id': f'mmf-{key}', 'name': label, 'group': '米国 MMF', 'kind': 'mmf',
                                  'unit': 'USD', 'source': 'SEC MMF', 'source_page': FLOWS,
                                  'leaf': leaf is not None, 'rows': rows}
    return combined


def collect_mmf(today):
    flow_page, _ = download(FLOWS, 6 * 3600)
    asset_page, _ = download(ASSETS, 6 * 3600)
    flow_url = chart_url(flow_page, 'Flows')
    asset_url = chart_url(asset_page, 'Assets_and_Liabilities')
    flow_data, flow_at = download(flow_url, 24 * 3600)
    asset_data, asset_at = download(asset_url, 24 * 3600)
    return parse(flow_data, asset_data, flow_url, asset_url, (flow_at, asset_at), today)


def archived_mmf(today):
    stored = json.loads(Path('data/sec-mmf.json').read_text())
    if today - datetime.fromisoformat(stored['retrieved'][0]).date() > timedelta(days=120):
        return {}
    return parse(json.dumps({'Section.3_Flows_Table.3.9': stored['flow']}),
                 json.dumps({'Section.2_Assets_and_Liabilities_Table.2.1': stored['asset']}),
                 stored['flow_url'], stored['asset_url'], stored['retrieved'], today)


def rotation(items):
    leaves = [item for item in items if item.get('leaf')]
    months = {item['latest']['period_end'] for item in leaves}
    if len(months) != 1 or any(item['latest']['net_flow'] is None for item in leaves):
        return []
    outgoing = [(item['id'], -item['latest']['net_flow']) for item in leaves if item['latest']['net_flow'] < 0]
    incoming = [(item['id'], item['latest']['net_flow']) for item in leaves if item['latest']['net_flow'] > 0]
    total_out = sum(amount for _, amount in outgoing)
    total_in = sum(amount for _, amount in incoming)
    return [{'from': origin, 'to': target, 'amount': outflow * inflow / max(total_out, total_in),
             'status': 'estimated', 'period_end': next(iter(months))}
            for origin, outflow in outgoing for target, inflow in incoming]
