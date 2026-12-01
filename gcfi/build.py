"""Build the static site after validating all sources."""
import argparse
import json
import os
import shutil
from datetime import date, timedelta, timezone, datetime
from pathlib import Path
from urllib.error import URLError

from gcfi.analysis import flow_statistics, position_statistics, research
from gcfi.data import MOF_LICENSE, collect, utc_now
from gcfi.credit import TERMS as CREDIT_TERMS, collect_credit
from gcfi import distribution, pink_sheet, priority_etf, taiwan, world_markets, world_site
from gcfi import source_health
from gcfi.flow_reconciliation import collect_reconciliation
from gcfi.reports import build_reports
from gcfi.liquidity import LIQUIDITY
from gcfi.eia import COPYRIGHT, energy_series
from gcfi.fundamentals import SEC_API, collect_fundamentals
from gcfi.sec_filings import Edgar
from gcfi.open_etf import collect_open
from gcfi.mmf import STATS, archived_mmf, collect_mmf, rotation

MISSING = [
    '国別・地域別 ETF／ファンド純流入と純資産', 'セクター・サブセクター別の ETF フロー',
    '個別株・ETF の価格／売買代金・組入比率', 'MMF の個別ファンド級データ',
    'JPX 投資部門別売買・空売り・信用残', 'SEC 13F 組入明細、個別ヘッジファンドの実際の取引',
    '暗号資産の現物フロー・約定価格、商品現物の日中価格・対象外の商品', 'VIX・格付別の信用スプレッド',
    '企業業績・決算・IR', '国内証券会社・暗号資産取引所の商品取扱情報',
]


def build(output):
    today = datetime.now(timezone.utc).date()
    items = collect(today)
    items.update(energy_series(today))
    try:
        items.update(collect_credit(today))
    except (OSError, ValueError, KeyError) as exc:
        print(f'FRB credit unavailable: {exc}')
    try:
        items.update(pink_sheet.load_monthly(today))
    except (OSError, ValueError, KeyError) as exc:
        print(f'World Bank Pink Sheet unavailable: {exc}')
    sec_client = Edgar()
    fundamentals = collect_fundamentals(today, sec_client)
    items.update(fundamentals)
    mmf_status = 'observed'
    try:
        items.update(collect_mmf(today))
    except (URLError, TimeoutError, ValueError, KeyError, StopIteration) as exc:
        print(f'SEC MMF unavailable: {exc}')
        archived = archived_mmf(today)
        items.update(archived)
        mmf_status = 'archive' if archived else 'missing'
    liquidity = []
    for key, source, name, page, cadence, limit, loader, note in LIQUIDITY:
        metadata = {'name': source, 'cadence': cadence, 'kind': 'liquidity', 'terms': page,
                    'stale_after_days': limit, 'note': note}
        try:
            rows = loader(today)
            items[key] = {'id': key, 'name': name, 'group': '米ドル流動性', 'kind': 'liquidity',
                          'unit': 'USD', 'source': source, 'source_page': page, 'rows': rows}
        except (URLError, TimeoutError, ValueError, KeyError) as exc:
            print(f'{source} unavailable: {exc}')
            metadata['unavailable'] = True
        liquidity.append(metadata)
    stages = {}
    for item in items.values():
        if item.get('leaf'):
            for row in item['rows']:
                stages.setdefault(row['period_end'], []).append({'id': item['id'], 'leaf': True, 'latest': row})
    expected_leaves = sum(1 for item in items.values() if item.get('leaf'))
    history = {day: rotation(parts) for day, parts in sorted(stages.items())
               if len(parts) == expected_leaves}
    stage = output.parent / f'.{output.name}-staging'
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(Path('web'), stage)
    collect_open(today, stage, sec_client)
    previous_health=source_health.previous()
    references=source_health.current_references(today,previous_health)
    priority_probe=source_health.local('probes.json')
    checked=priority_probe.get('priority_checked_at')
    recent=checked and timedelta(0) <= datetime.now(timezone.utc)-datetime.fromisoformat(checked) <= timedelta(minutes=30)
    build_reports(stage,today,items,references,priority_probe.get('priority_prices') if recent else None)
    taiwan_report = taiwan.collect(today, items.get('DEXJPUS', {}).get('rows', []), stage)
    etfs=json.loads((stage/'etf-open.json').read_text())
    priority=priority_probe.get('priority') if recent else None
    priority_report=priority_etf.export(stage,today,etfs,taiwan_report,priority)
    markets=world_markets.export(stage,today,items,priority_report)
    reconciliation=collect_reconciliation(etfs)
    source_health.export(stage,today,items,taiwan_report,previous_health,references,reconciliation)
    detail = stage / 'series'
    detail.mkdir()
    catalog = []
    for key, item in items.items():
        rows = item.pop('rows')
        entry = {**item, 'latest': rows[-1], 'observations': len(rows),
                 'observed': sum(row['status'] == 'observed' for row in rows),
                 'first_period': rows[0]['period_end'],
                 'latest_observed_period': next((row['period_end'] for row in reversed(rows)
                                                  if row['status'] == 'observed'), None),
                 'age_days': (today - date.fromisoformat(rows[-1]['period_end'])).days}
        if item['kind'] == 'flow':
            entry['statistics'] = flow_statistics(rows)
        elif item['kind'] == 'position':
            entry['statistics'] = position_statistics(rows)
        catalog.append(entry)
        # Detail and exploratory model results are fetched on demand.
        # Keep source URL and retrieval time in a per-series dictionary.
        # Omitted data fields are null, never zero or filled values.
        imports = []
        import_ids = {}
        compact_rows = []
        for row in rows:
            provenance = (row['source_url'], row['retrieved_at'])
            if provenance not in import_ids:
                import_ids[provenance] = len(imports)
                imports.append(provenance)
            compact = {field: value for field, value in row.items()
                       if value is not None and field not in {'source_url', 'retrieved_at'}
                       and (field != 'period_start' or value != row['period_end'])}
            compact['source'] = import_ids[provenance]
            compact_rows.append(compact)
        document = {'item': entry, 'imports': imports, 'rows': compact_rows}
        if key == 'DEXJPUS':
            document['research'] = research(rows)
        (detail / f'{key}.json').write_text(json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    sources = [
        {'name': '財務省', 'cadence': '週次', 'kind': 'flow', 'stale_after_days': 15, 'terms': MOF_LICENSE,
         'note': '対外及び対内証券売買契約等の状況（指定報告機関）。億円を円に換算。対外・対内は報告者の居住区分。国別経路は非公表。'},
        {'name': '米財務省 TIC', 'cadence': '月次', 'kind': 'tic', 'stale_after_days': 80,
         'terms': 'https://home.treasury.gov/data/treasury-international-capital-tic-system',
         'note': 'Form SLT の長期証券取引・保有残高。百万ドルをドルに換算。対米は保有・取引報告の地域、対外は証券発行地域。地域集計を個別国と足し合わせません。'},
        {'name': 'CFTC', 'cadence': '週次', 'kind': 'position', 'stale_after_days': 20, 'terms': 'https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm',
         'note': 'Financial Futures / Disaggregated、先物のみ。買い建玉から売り建玉を差し引いた契約枚数。報告対象外に個人以外も含まれます。'},
        {'name': 'FRB / FRED', 'cadence': '為替・週次公表', 'kind': 'fx', 'stale_after_days': 15,
         'terms': 'https://fred.stlouisfed.org/legal/',
         'note': 'FRB H.10 の日次参考値を週次公表。為替は約定価格の代用にはできません。'},
        {'name': 'FRB / FRED', 'cadence': '金利・営業日', 'kind': 'rate', 'stale_after_days': 7,
         'terms': 'https://fred.stlouisfed.org/legal/',
         'note': 'FRB H.15 の米国債金利。'},
    ]
    sources.append({'name': '米連邦準備制度理事会', 'cadence': '月次観測', 'kind': 'credit',
                    'terms': CREDIT_TERMS, 'stale_after_days': 65,
                    'note': '理事会公表の GZ 信用スプレッドと超過債券プレミアム。単位はパーセントポイント。各月の初回公表時刻は未確認。'})
    sources.append({'name': pink_sheet.PUBLISHER, 'cadence': '月次公表', 'kind': 'commodity',
                    'terms': pink_sheet.TERMS, 'stale_after_days': 75,
                    'note': 'CC BY 4.0 の World Bank 商品価格データから金・銀・銅・穀物の月次平均を抽出。約定価格・日中値とは区別。'})
    sources.append({'name': '米国 EIA', 'cadence': '日次観測・原則週次公表', 'kind': 'spot',
                    'terms': COPYRIGHT, 'stale_after_days': 14,
                    'note': 'WTI・Brent・Henry Hub の現物参考値。日次値の初回公表時刻と約定は未確認。'})
    sources.append({'name': 'SEC Company Facts', 'cadence': '四半期の提出に随時対応', 'kind': 'fundamentals',
                    'terms': SEC_API, 'stale_after_days': 125,
                    'archived': bool(fundamentals) and all(item.get('archived') for item in fundamentals.values()),
                    'note': '6社の米国会計基準の売上高・純利益。SEC 提出日を確認し、欠けた四半期は補完しない。'})
    sources.extend(liquidity)
    if mmf_status != 'missing':
        sources.append({'name': 'SEC MMF', 'cadence': '月次', 'kind': 'mmf', 'terms': STATS, 'archived': mmf_status == 'archive',
                        'note': 'SEC Form N-MFP 公表集計。純設定額は申込額から解約額を控除。流入率は前月末純資産を分母として計算。'})
    summary = {'version': 1, 'revision': os.getenv('GITHUB_SHA'), 'built_at': utc_now(), 'catalog': catalog, 'sources': sources,
               'taiwan': {'file': taiwan.FILE,
                          'markets': {key: value['date'] for key, value in taiwan_report['markets'].items()}},
               'mmf_status': mmf_status, 'mmf_rotation': rotation(catalog), 'mmf_rotation_history': history,
               'missing': MISSING, 'trade_status': 'NO TRADE'}
    (stage / 'snapshot.json').write_text(json.dumps(summary, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    distribution.export(stage, etfs)
    world_site.export(stage, etfs, markets)
    if output.exists():
        shutil.rmtree(output)
    stage.replace(output)
    print(f'Built {len(catalog)} series and {sum(row["observations"] for row in catalog):,} observations in {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('dist'))
    args = parser.parse_args()
    build(args.output)
