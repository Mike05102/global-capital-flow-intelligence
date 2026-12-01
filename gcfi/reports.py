"""Create the GCFI daily briefing, weekly briefing, and shareable artwork."""
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from math import fsum
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin

from PIL import Image, ImageDraw, ImageFont

from gcfi.data import download, utc_now
from gcfi import discovery, flow_history, flow_price, fund_directory, structure, video_evidence
from gcfi.open_etf import fund_profile, profile_url
from gcfi.names import INDICES, fund_label, equity_label
from gcfi.patterns import TICKERS, broader_indices, forward_report, indices, pattern_report
from gcfi.prospective import ARCHIVE
from gcfi.flow_dashboard import market_edition, write_flow_context
from gcfi.long_history import write_long
from gcfi.market_calendar import expected
from gcfi.starter import FILENAME as STARTER, overview

FILES = {'daily': 'note.md', 'weekly': 'weekly.md', 'image': 'x.png'}
SOURCE = 'https://etfiq.com/flows/'
MARKET_LINK = 'https://mike05102.github.io/global-capital-flow-intelligence/'


def ranked(amounts, limit=5):
    largest = sorted(amounts.items(), key=lambda pair: (-pair[1], pair[0]))
    smallest = sorted(amounts.items(), key=lambda pair: (pair[1], pair[0]))
    return {'in': [[key, value] for key, value in largest if value > 0][:limit],
            'out': [[key, value] for key, value in smallest if value < 0][:limit]}


def amounts(session):
    return {ticker: row[0] for ticker, row in session['funds'].items() if row[2] == 'ok' and row[0] is not None}


def groups(values, labels):
    out = {}
    for dimension in ('region', 'sector', 'segment', 'strategy'):
        totals = defaultdict(list)
        for ticker, flow in values.items():
            key = 'geography_ja' if dimension == 'region' else f'{dimension}_ja'
            group = labels[ticker].get(key) or labels[ticker].get(dimension) or '未分類'
            totals[group].append(flow)
        out[dimension] = ranked({key: fsum(value) for key, value in totals.items()})
    return out


def lead_story(values, odd, fields, offsets, labels=None):
    if odd and abs(odd[0][1]) >= 3:
        ticker, z, value = odd[0]
        action = '流入' if value > 0 else '流出'
        rate = fields[ticker][1]
        rate_text = '' if rate is None else f'。前回純資産に対して{rate:+.2f}％'
        display = fund_label(ticker, labels)
        spoken_name = (labels or {}).get(ticker, {}).get('ja') or ticker
        return {'key':'anomaly', 'ticker':ticker, 'value':value, 'headline':f'{display}に異例の{action}',
                'detail':f'{amount_usd(value)} · {z:+.2f}σ',
                'lead':f'{display}の推定{action}は{amount_usd(value)}。直前20収録日比で{z:+.2f}標準偏差'
                       f'{rate_text}。金額順位とは別に、銘柄自身の平常時からの差を確認する。',
                'speech':f'{spoken_name}で、異例の資金{action}です。', 'mode':'fund'}
    offset = max(offsets, key=lambda row: min(row['in'], row['out']), default=None)
    if offset and min(offset['in'], offset['out']) >= 1_000_000_000:
        index = offset['index']
        index = f'{index}（{INDICES.get(index.casefold(),"参照指数")}）'
        return {'key':'offset', 'ticker':None, 'value':None, 'headline':f'{index}に同時流入と流出',
                'detail':f"流入 {amount_usd(offset['in'])} · 流出 {amount_usd(-offset['out'])}",
                'lead':f'{index}連動ETFの集計では推定の流入と流出が両側に出た。指数全体でまとめると、この分かれ方が見えにくくなる。',
                'speech':'同じ指数に連動するETFで、資金の動きが分かれました。', 'mode':'fund'}
    ticker, value = max(values.items(), key=lambda item: abs(item[1]))
    action = '流入' if value > 0 else '流出' if value < 0 else '純設定ゼロ'
    display = fund_label(ticker, labels)
    return {'key':'largest', 'ticker':ticker, 'value':value, 'headline':f'{display}の{action}が最大',
            'detail':amount_usd(value), 'lead':f'推定純設定の絶対額で{display}が首位。流入と流出を分けた順位、関連業種の集中度と照合する。',
            'speech':f'最大の資金変動は、{ticker}でした。', 'mode':'fund'}


def brief(etfs, signals, exposure, market=None):
    if not etfs['sessions']:
        return {'status': 'missing', 'generated_at': utc_now(), 'patterns': signals}
    session = etfs['sessions'][-1]
    day = date.fromisoformat(session['date'])
    todays = amounts(session)
    if not todays:
        return {'status': 'missing', 'generated_at': utc_now(), 'patterns': signals}
    gross_positive = fsum(x for x in todays.values() if x > 0)
    leaders = ranked(todays)
    start = (day-timedelta(days=day.weekday())).isoformat()
    week = [row for row in etfs['sessions'] if start <= row['date'] <= day.isoformat()]
    sample = defaultdict(list)
    for edition in week:
        for ticker, amount in amounts(edition).items():
            sample[ticker].append(amount)
    combined = {ticker: fsum(days) for ticker, days in sample.items() if len(days) == len(week)}
    odd = [(ticker, etfs['metrics'][ticker]['z'], flow) for ticker, flow in todays.items()
           if etfs['metrics'].get(ticker, {}).get('z') is not None and abs(etfs['metrics'][ticker]['z']) >= 2]
    odd.sort(key=lambda item: (-abs(item[1]), item[0]))
    equities = [{'name': row['name'], 'display': row.get('display') or equity_label(row['name']),
                 'amount_usd': row['estimated'], 'funds': row['funds'],
                 'contributions': row.get('contributions', [])[:4]}
                for row in exposure.get('rows', [])[:5]]
    context = []
    for key in ('DEXJPUS', 'DGS10', 'eia-wti'):
        series = (market or {}).get(key)
        if not series:
            continue
        points = [row for row in series['rows'] if row['status'] == 'observed' and row['period_end'] <= session['date']]
        if not points:
            continue
        row = points[-1]
        val = row.get('price') if row.get('price') is not None else row.get('value')
        context.append({'name': series['name'], 'display': f"{'WTI' if key=='eia-wti' else key}（{series['name']}）",
                        'as_of': row['period_end'], 'value': val,
                        'unit': series['unit'], 'source': series['source_page']})
    week_leaders = ranked(combined)
    used = {ticker for selection in (leaders,week_leaders) for direction in selection.values()
            for ticker,_ in direction} | {item[0] for item in odd[:8]}
    used.update(ticker for row in equities for ticker in row['funds'])
    used.update(item.get(field) for item in signals for field in ('ticker', 'peer') if item.get(field))
    return {'status': 'ready', 'trade_status': etfs['trade_status'], 'generated_at': utc_now(),
            'as_of': day.isoformat(), 'retrieved_at': session['retrieved_at'], 'feed_state': etfs['state'],
            'coverage': len(todays), 'available_funds': len(session['funds']), 'source': SOURCE,
            'source_edition': session['source'], 'license': etfs['credit']['license'],
            'net_usd': fsum(todays.values()), 'gross_positive_usd': gross_positive,
            'top_inflow_share': fsum(value for _, value in leaders['in'])/gross_positive if gross_positive else None,
            'funds': leaders, 'groups': groups(todays, etfs['labels']), 'anomalies': odd[:8], 'equities': equities,
            'topic': lead_story(todays, odd, session['funds'], etfs.get('offsets', []), etfs['labels']),
            'fund_names': {ticker: fund_label(ticker, etfs['labels']) for ticker in sorted(used)},
            'week': {'start': start, 'through': day.isoformat(), 'dates': [row['date'] for row in week],
                     'coverage': len(combined), 'net_usd': fsum(combined.values()), 'funds': week_leaders,
                     'groups': groups(combined, etfs['labels'])},
            'patterns': signals, 'context': context, 'files': FILES}


def amount_usd(value):
    return f'{value/1e6:+,.1f} 百万 USD'


def percent(value):
    return '—' if value is None else f'{value*100:,.2f}％'


def safe_md(value):
    return str(value).replace('\n', ' ').replace('|', '¦').replace('<', '＜').replace('>', '＞')


def list_rows(values, names=None):
    return '\n'.join(f'- {safe_md((names or {}).get(label,label))}　{amount_usd(value)}' for label, value in values) or '- 該当データなし'


def pattern_markdown(patterns, names=None):
    names = names or {}
    rows = []
    for item in patterns:
        interval = item['interval']
        interval_text = '—' if interval is None else '–'.join(map(percent, interval))
        period = '—' if not item['period'] else '〜'.join(item['period'])
        rows.append(f"| {item['name']} | {item['status']} | {period} | {item['occurrences']} | {item['sample']} | "
                    f"{percent(item['win_rate'])} | {interval_text} | {percent(item['mean_return'])} | "
                    f"{percent(item.get('benchmark_return'))} |")
    lines = ['## 固定ルールの参考検証', '',
             '推定フローの対象日から2収録日後を開始時点とし、5収録日後までの分配金再投資込み指数を評価した。'
             '最終40％で集計し、サンプルの保有期間は重複を除いた。個別株集中は同一証券の適格なリターンを待っている。'
             '方向一致率は各ルールで事前に定めた方向との一致で、平均値は原資産の符号を維持する。'
             'セクターローテーションだけはXLEとXLFの収益率差を評価した。過去の初回公表時刻、コスト、円転の実証がない参考値である。', '',
             '| 条件 | 状態 | 評価期間 | 発生 | 非重複 n | 方向一致率 | 95％区間 | 平均 | 条件なし |',
             '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |', *rows, '',
             '### 判定条件と失敗例', '']
    for item in patterns:
        failures = '、'.join(f"{row['signal']}（{percent(row['return'])}）" for row in item['failures'])
        examples = '、'.join(f"{row['signal']}（{percent(row['return'])}）" for row in item['examples'])
        evidence = ''
        if item.get('source'):
            evidence = f" [ETFIQ {names.get(item['ticker'],item['ticker'])}の総収益指数・{item['source_as_of']}]({item['source']})"
        if item.get('peer_source'):
            evidence += f" · [ETFIQ {names.get(item['peer'],item['peer'])}の総収益指数・{item['peer_as_of']}]({item['peer_source']})"
        lines.append(f"- **{item['name']}**　{item['rule']}。"
                     f" 失敗例 {failures or '集計対象なし'}。直近の類似例 {examples or '集計対象なし'}。{item['limitation']}。{evidence}")
    return '\n'.join(lines)


def forward_markdown(report):
    study = report.get('forward')
    if study is None:
        return ''
    cases = study['cases']
    return ('## 前向きの参考研究\n\n'
            f'新しい版の条件を取得時に固定。最終照合 {study["checked_at"]}。'
            f'条件確認済み {len(study["reviewed_through"])}種類、条件成立 {len(cases)}件、'
            f'参考リターン確定 {sum(row["result"] is not None for row in cases)}件。'
            '登録したニューヨーク日付より後の最初の総収益指数と5収録日後の指数を比較する。'
            '取引コスト・円転・約定は厳密検証の系統で別途評価する。'
            f'[登録記録]({urljoin(MARKET_LINK, "reports/index.json")})')


def daily_text(report):
    names = report.get('fund_names', {})
    anomalies = '\n'.join(f'- {names.get(ticker,ticker)}　{amount_usd(flow)}、直前20収録日比 {z:+.2f}σ'
                          for ticker, z, flow in report['anomalies']) or '- 算出可能な対象から絶対値2σ以上の該当なし'
    equities = '\n'.join(f"- {safe_md(row.get('display',row['name']))}　推定 {amount_usd(row['amount_usd'])}（{'、'.join(names.get(code,code) for code in row['funds'])}）"
                         for row in report['equities']) or '- 同日の推定配分は欠測'
    context = '\n'.join(f"- {safe_md(row.get('display',row['name']))}　{row['value']:,.3g} {row['unit']}（{row['as_of']}）。[原資料]({row['source']})"
                        for row in report['context']) or '- 比較できる公表系列は欠測'
    return f"""# 世界のETF資金フロー 日次版 {report['as_of']}

## {safe_md(report['topic']['headline'])}

{safe_md(report['topic']['lead'])} [対象データ]({report['source_edition']})

米国上場ETFの推定純設定・交換は**{amount_usd(report['net_usd'])}**。{report['coverage']:,}銘柄を集計し、収録{report['available_funds']:,}銘柄のうち残りは欠測・検証除外。流入上位5本はプラス側合計の{percent(report['top_inflow_share'])}。取得 {report['retrieved_at']}。

## 流入上位

{list_rows(report['funds']['in'], names)}

## 流出上位

{list_rows(report['funds']['out'], names)}

## 業種と投資対象

分類を米国上場ETFの投資対象・投資戦略として集計した。大分類の未分類額も保持する。逆方向の流れが同時に出た場合も、同じ投資家による資金移動やニュースとの因果関係は未確認。

### 業種別の流入上位

{list_rows(report['groups']['sector']['in'])}

### 投資対象地域別の流入上位

{list_rows(report['groups']['region']['in'])}

### サブセクター別の流入上位

{list_rows(report['groups']['segment']['in'])}

### 投資戦略別の流出上位

{list_rows(report['groups']['strategy']['out'])}

## 同時期の市場環境

対象日までに観測された公表系列の最新値。値動きやフローの原因の帰属は保留。

{context}

## 平常時から外れたフロー

{anomalies}

## ETF保有比率から推定した個別株への配分

{equities}

{pattern_markdown(report['patterns'], names)}

{forward_markdown(report)}

## 候補条件の探索

銘柄、価格の動き、フローの方向を組み合わせた条件を探索し、別の時期のデータで評価する。価格条件だけで評価した結果、失敗例、標本数を研究版に掲載。[パターン研究レポート]({urljoin(MARKET_LINK, "reports/research.md")})

## 出典

ETFIQ算出の推定フロー・総収益指数。フロー対象日 {report['as_of']}。[ETFIQ Flows]({report['source']}) · [対象データ]({report['source_edition']}) · [利用条件]({report['license']})

個別株配分はSECの公開N-PORTの保有比率とETFIQの推定フローを使ったGCFIの試算。[SEC N-PORT](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets)

市場の調査と統計研究。売買判定 {report['trade_status']}。[ダッシュボード]({MARKET_LINK})
"""


def weekly_text(report):
    week = report['week']
    names = report.get('fund_names', {})
    return f"""# 世界のETF資金フロー 週間版 {week['start']}〜{week['through']}

収録日 {len(week['dates'])}日（{'、'.join(week['dates'])}）。全収録日に値がある{week['coverage']:,}銘柄の推定純設定・交換は**{amount_usd(week['net_usd'])}**。対象週の未配信取引日や欠測銘柄は累計から除外。

## ファンドの流入上位

{list_rows(week['funds']['in'], names)}

## ファンドの流出上位

{list_rows(week['funds']['out'], names)}

## 業種の流入上位

{list_rows(week['groups']['sector']['in'])}

## 業種の流出上位

{list_rows(week['groups']['sector']['out'])}

{pattern_markdown(report['patterns'], names)}

{forward_markdown(report)}

ETFIQ算出、対象期間 {week['start']}〜{week['through']}。[ETFIQ Flows]({report['source']}) · [利用条件]({report['license']})

市場の調査と統計研究。売買判定 {report['trade_status']}。[ダッシュボード]({MARKET_LINK})
"""


def share_image(path, report):
    image = Image.new('RGB', (1600, 900))
    draw = ImageDraw.Draw(image)
    for y in range(900):
        draw.line((0, y, 1600, y), fill=(8+y//250, 16+y//260, 30+y//130))
    for x in range(52, 1600, 80):
        draw.line((x, 0, x, 900), fill='#142238')
    fonts = {}
    def label(x, y, text, size, color, bold=False):
        key = (size, bold)
        if key not in fonts:
            weight = 'Bold' if bold else 'Regular'
            location = f'/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc'
            fonts[key] = ImageFont.truetype(location, size)
        draw.text((x, y), str(text), font=fonts[key], fill=color)

    draw.rectangle((64, 58, 65+1480, 62), fill='#35dbcc')
    label(64, 77, 'GCFI  /  MARKET RESEARCH', 22, '#6be6d9', True)
    label(62, 123, report['topic']['headline'][:34], 54, '#f1f5fc', True)
    label(65, 209, f"対象日 {report['as_of']}   ｜   推定純設定・交換   ｜   {report['coverage']:,} 銘柄", 27, '#a4b7cf')
    label(66, 268, amount_usd(report['net_usd']), 48, '#f1f5fc', True)
    label(1030, 275, f"流入上位5本の集中度  {percent(report['top_inflow_share'])}", 24, '#a4b7cf')
    bars = [(title, report['funds'][key][:4], color) for title, key, color in
            [('推定流入 上位', 'in', '#45e6be'), ('推定流出 上位', 'out', '#ff8390')]]
    scale = max((abs(value) for _, entries, _ in bars for _, value in entries), default=1)
    for col, (title, entries, color) in enumerate(bars):
        x = 64+col*753
        draw.rounded_rectangle((x, 358, x+718, 740), radius=15, fill='#101f35', outline='#273e57')
        label(x+27, 377, title, 32, color, True)
        for i, (ticker, value) in enumerate(entries):
            y = 453+i*64
            label(x+27, y-8, report.get('fund_names', {}).get(ticker,ticker), 17, '#e4edf9', True)
            left = x+365
            bar_width = round(100*abs(value)/scale)
            draw.rounded_rectangle((left, y+4, left+max(3, bar_width), y+24), radius=5, fill=color)
            label(x+469, y-5, amount_usd(value), 21, '#e4edf9')
    label(65, 771, '出典 ETFIQ算出  https://etfiq.com/flows/  ｜  分類・集計 GCFI', 23, '#a4b7cf')
    label(65, 819, '市場調査・統計研究  ｜  NO TRADE  ｜  確認済みの直接移動経路なし', 22, '#ecd293')
    image.save(path, optimize=True)


def structure_profiles(etfs, featured):
    profiles = dict(etfs['profiles'])

    def load(ticker):
        try:
            body, received = download(profile_url(ticker),86400,timeout=9,max_attempts=1)
            return ticker,fund_profile(json.loads(body),ticker,received)
        except (OSError, ValueError, KeyError) as exc:
            print(f'ETF structural profile {ticker}: {exc}')
            return ticker,profiles.get(ticker,{})

    missing = [ticker for ticker in dict.fromkeys((*structure.SOURCES,featured))
               if not profiles.get(ticker,{}).get('daily_single_session')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        profiles.update(pool.map(load,missing))
    return profiles


def build_reports(output, today, market, references=None, priority_quotes=None):
    from gcfi.etf_source import priority_prices

    etfs = json.loads((output / 'etf-open.json').read_text())
    returns = priority_quotes if priority_quotes is not None else priority_prices(today,{})
    base=tuple(ticker for ticker in dict.fromkeys(TICKERS + discovery.FUNDS + structure.FUNDS) if ticker not in returns)
    returns = returns | indices(today,base)
    signals = pattern_report(etfs['profiles'], returns)
    try:
        body, _ = download(urljoin(MARKET_LINK, 'reports/index.json'), 0, timeout=10, max_attempts=2)
        previous = json.loads(body).get('forward')
    except HTTPError as error:
        if error.code != 404:
            raise
        previous = None
    tape = json.loads((output / ARCHIVE).read_text())
    last = etfs['sessions'][-1]['date'] if etfs['sessions'] else None
    exposure = json.loads((output / 'lookthrough' / f'{last}.json').read_text()) if last else {}
    summary = brief(etfs, signals, exposure, market)
    summary['forward'] = forward_report(previous, tape, etfs['profiles'], returns, utc_now())
    directory = output / 'reports'
    directory.mkdir()
    profiles = etfs['profiles']
    if summary['status'] == 'ready':
        subject = video_evidence.featured_fund(summary, etfs)
        profiles = structure_profiles(etfs,subject)
        peers = (video_evidence.PEERS.get(subject) or (structure.PEERS.get(subject),))[0]
        returns.update(indices(today,tuple(ticker for ticker in (subject,peers) if ticker and ticker not in returns)))
        episode = video_evidence.episode(summary, etfs, exposure, subject, profiles[subject], returns.get(subject,{}))
        episode['structure'] = structure.briefing_context(episode,etfs,profiles,returns,exposure,summary['context'])
        summary['episode'] = episode
        structural = structure.research(etfs,profiles,returns,summary['as_of'])
        structural['company'] = structure.company_study(subject, (json.loads(path.read_text()) for path in
                                               sorted((output/'lookthrough').glob('*.json'))))
        (directory / 'structure.json').write_text(json.dumps(structural,ensure_ascii=False,allow_nan=False))
        (directory / 'structure.md').write_text(structure.study_markdown(structural,episode))
        rates, coverage = flow_history.known_rates(etfs, returns, etfs['profiles'], today)
        study = discovery.evaluate(etfs['profiles'], returns, rates, discovery.peer_signs(etfs))
        study['flow_rate_coverage'] = coverage
        study['soxx_long'] = flow_history.soxx_long(etfs['profiles'].get('SOXX'), returns.get('SOXX'))
        (directory / 'research.json').write_text(json.dumps(study, ensure_ascii=False, allow_nan=False))
        (directory / 'research.md').write_text(discovery.research_markdown(study, summary, etfs["labels"]))
        (directory / FILES['daily']).write_text(daily_text(summary))
        (directory / FILES['weekly']).write_text(weekly_text(summary))
        share_image(directory / FILES['image'], summary)
        print(f'Reports: {summary["as_of"]}, {summary["coverage"]} ETFs, '
              f'{sum(bool(row["sample"]) for row in signals)} patterns with reference samples')
        chart_funds = dict.fromkeys(('QQQ', 'QQQM', 'TLT',
                                    *(ticker for group in summary['funds'].values() for ticker,_ in group)))
        returns.update(indices(today,tuple(ticker for ticker in chart_funds if ticker not in returns and
                                          ticker in etfs['labels'])[:8]))
    # Reuse the licensed calculated indices. Never export the provider's vendor close.
    expanded_returns=returns|broader_indices(today,etfs,returns)
    charts = {ticker: {'source': feed['source'], 'retrieved_at': feed.get('retrieved_at'),
                       'points': {day: value for day, value in feed['points'].items()
                                  if etfs['sessions'][0]['date'] <= day <= today.isoformat()}}
              for ticker, feed in expanded_returns.items() if last and ticker in etfs['labels']}
    (output / 'etf-chart.json').write_text(json.dumps({'series': charts}, allow_nan=False, separators=(',',':')))
    flow_price.export(output,etfs,expanded_returns,profiles,last)
    fund_directory.export_prices(output,expanded_returns,last)
    calendar = write_flow_context(output,market,etfs,returns,today,profiles,references)
    supplemental = write_long(output,etfs,today)
    histories = supplemental | {ticker:{'daily':[[day,flow] for day,flow in record['daily'] if day in calendar]}
                                for ticker,record in profiles.items()
                                if ticker in etfs['labels'] and record.get('daily_single_session')}
    summary['market_video'] = market_edition(etfs,calendar,histories)
    summary['market_session_lag']=expected('nyse',datetime.fromisoformat(utc_now()),last)['session_lag']
    edition=summary['market_video']
    first_view = overview(etfs,calendar,histories,edition['period_example'] if edition else None)
    (output / STARTER).write_text(json.dumps(first_view,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    (directory / 'index.json').write_text(json.dumps(summary, ensure_ascii=False, allow_nan=False))
