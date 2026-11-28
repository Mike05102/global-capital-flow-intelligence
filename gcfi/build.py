"""Build the static site after validating all sources."""
import argparse
import json
import shutil
from datetime import date, timezone, datetime
from pathlib import Path

from gcfi.analysis import flow_statistics, position_statistics, research
from gcfi.data import MOF_LICENSE, collect, utc_now

MISSING = [
    '国別・地域別 ETF／ファンド純流入と純資産', 'セクター・サブセクター別の ETF フロー',
    '個別株・ETF の価格／売買代金・組入比率', 'MMF の個人・機関・政府・Prime 内訳',
    'JPX 投資部門別売買・空売り・信用残', 'SEC 13F 保有と個別ヘッジファンド売買',
    '暗号資産・暗号資産 ETF、商品現物価格', 'VIX・信用スプレッド',
    '企業業績・決算・IR', '国内証券会社・暗号資産取引所の商品取扱情報',
]


def build(output):
    today = datetime.now(timezone.utc).date()
    items = collect(today)
    stage = output.parent / f'.{output.name}-staging'
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(Path('web'), stage)
    detail = stage / 'series'
    detail.mkdir()
    catalog = []
    for key, item in items.items():
        rows = item.pop('rows')
        entry = {**item, 'latest': rows[-1], 'observations': len(rows),
                 'observed': sum(row['status'] == 'observed' for row in rows),
                 'first_period': rows[0]['period_end'],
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
        {'name': '財務省', 'cadence': '週次', 'kind': 'flow', 'terms': MOF_LICENSE,
         'note': '対外及び対内証券売買契約等の状況（指定報告機関）。億円を円に換算。対外・対内は報告者の居住区分。国別経路は非公表。'},
        {'name': '米財務省 TIC', 'cadence': '月次', 'kind': 'tic',
         'terms': 'https://home.treasury.gov/data/treasury-international-capital-tic-system',
         'note': 'Form SLT の長期証券取引・保有残高。百万ドルをドルに換算。対米は保有・取引報告の地域、対外は証券発行地域。地域集計を個別国と足し合わせません。'},
        {'name': 'CFTC', 'cadence': '週次', 'kind': 'position', 'terms': 'https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm',
         'note': 'Financial Futures / Disaggregated、先物のみ。買い建玉から売り建玉を差し引いた契約枚数。報告対象外に個人以外も含まれます。'},
        {'name': 'FRB / FRED', 'cadence': '為替は週次公表、金利は日次', 'kind': 'fx',
         'terms': 'https://fred.stlouisfed.org/legal/',
         'note': 'FRB H.10 / H.15 に由来する観測値。為替は約定価格の代用にはできません。'},
    ]
    summary = {'version': 1, 'built_at': utc_now(), 'catalog': catalog, 'sources': sources,
               'missing': MISSING, 'trade_status': 'NO TRADE'}
    (stage / 'snapshot.json').write_text(json.dumps(summary, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    if output.exists():
        shutil.rmtree(output)
    stage.replace(output)
    print(f'Built {len(catalog)} series and {sum(row["observations"] for row in catalog):,} observations in {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('dist'))
    args = parser.parse_args()
    build(args.output)
