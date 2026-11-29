"""Narration and visual chapters from the same edition as the written briefing."""
from dataclasses import dataclass, replace

from gcfi.reports import SOURCE, amounts, groups, ranked


@dataclass(frozen=True)
class Chapter:
    title: str
    headline: str
    fact: str
    interpretation: str
    narration: tuple[str, ...]
    mode: str
    credit: str = SOURCE
    ticker: str | None = None


def display_amount(value):
    return f'{value/1e8:+,.2f} 億 USD'


def speech_amount(value):
    sign = 'プラス' if value >= 0 else 'マイナス'
    return f'{sign}{abs(value)/1e8:.2f}億ドル'


def leading(block, sign, *, known=False):
    match = next((row for row in block[sign] if not known or row[0] != '未分類'), None)
    if not match:
        return '該当データなし', '—'
    return match[0], display_amount(match[1])


def archive(sessions, labels):
    frames = []
    for session in sessions:
        flow = amounts(session)
        if not flow:
            continue
        frame = groups(flow, labels)
        frame['fund'] = ranked(flow)
        frames.append({'date': session['date'], 'coverage': len(flow), 'groups': frame})
    return frames[-16:]


def chapters(brief, frames, research, *, detailed):
    day = brief['as_of']
    day_read = f'{int(day[5:7])}月{int(day[8:])}日'
    leaders = brief['funds']
    up, up_value = leading(leaders, 'in')
    down, down_value = leading(leaders, 'out')
    region, region_value = leading(brief['groups']['region'], 'in', known=True)
    sector, sector_value = leading(brief['groups']['sector'], 'in', known=True)
    concentration = brief['top_inflow_share']
    concentration_label = '欠測' if concentration is None else f'{concentration:.1%}'
    theme = brief['topic']
    anomaly = next(iter(brief['anomalies']), None)
    company = next(iter(brief['equities']), None)
    sample = max((p for p in brief['patterns'] if p['sample']), key=lambda p: p['sample'], default=None)
    n_events = len(brief.get('forward', {}).get('cases', []))
    n_research = len(research['candidates'])
    qualified = research['accepted']
    selected_status = f'売買の判定は、ノー・トレードです。' if not qualified else '検証の詳細は研究レポートをご覧ください。'
    overview = Chapter(
        '資金フローの全体像', display_amount(brief['net_usd']), f'{day} · {brief["coverage"]:,} ETFを集計',
        '米国上場ETFの推定純設定・交換', (
            f'{day_read}の資金フローです。米国上場イーティーエフの推定純設定は、{speech_amount(brief["net_usd"])}でした。',
            '対象地域は分散しています。集計根拠は口数と純資産価格で、取引所の売買代金とは異なります。',
        ), 'fund')
    opening = Chapter('今日の資金フロー', theme['headline'], theme['detail'],
                      '金額順位と平常時からの差を比較', (theme['speech'],
                      f'対象は{day_read}。集計できたETFは{brief["coverage"]}銘柄です。'),
                      theme['mode'], ticker=theme['ticker'])
    rank = Chapter(
        '流入と流出の上位', f'{up}  /  {down}', f'流入 {up_value}　流出 {down_value}',
        f'流入上位5本の集中度 {concentration_label}', (
            f'推定流入の首位は{up}。推定流出の首位は{down}です。上位のファンドと金額を比較します。',
            '緑と赤の線は同時期に集計した別々の推定値です。この間で資金が直接動いたかは確認されていません。',
        ), 'fund')
    geography = Chapter(
        '投資対象への集中', region, f'地域別 {region_value}　業種首位 {sector}',
        '対象地域と上場市場を区別', (
            f'地域分類で推定流入が最も多いのは、{region}です。上場市場と、ファンドが投資する地域は異なります。',
            f'業種別では、分類できた中で{sector}が首位でした。複数の業種にまたがる資産や、分類が不明な資産もあります。',
        ), 'region')
    replay = Chapter(
        '収録日の比較', f'{len(frames)} 日分を再生', f'{frames[0]["date"]}  →  {day}',
        '各時点の金額で順位を更新', (
            f'収録された{len(frames)}日分を順に再生します。各時点の有効なファンドから上位を再計算しています。',
            '欠測をゼロで埋めると、実際には確認できない順位変動が生まれます。配信のある日だけを表示します。',
        ), 'replay')
    sector_story = Chapter(
        '業種と異常フロー', f'{sector}  {sector_value}',
        f'{anomaly[0]} {anomaly[1]:+.2f}σ · 直前20収録日比' if anomaly else '2σを超える対象は未確認',
        '背景は同時期の観測を確認', (
            f'{sector}が業種別の推定流入で首位でした。各ファンドの過去の水準と比べ、外れた変化にも注目します。',
            (f'{anomaly[0]}の推定フローは直前二十収録日比で、{abs(anomaly[1]):.1f}標準偏差ほどの'
             f'{"流入側" if anomaly[1] > 0 else "流出側"}にあります。材料との因果関係は確認中です。'
             if anomaly else 'この版では、算出できた対象に、絶対値が二標準偏差を超えるフローはありません。'),
        ), 'sector')
    top_edges = sorted((company or {}).get('contributions', []), key=lambda row: -abs(row['estimated']))
    edge = top_edges[0] if top_edges else None
    equity = Chapter(
        '企業への推定波及', company['name'] if company else '企業別は欠測',
        (f"{edge['ticker']}  組入 {edge['weight_pct']:.1f}％  寄与 {display_amount(edge['estimated'])}"
         if edge else display_amount(company['amount_usd']) if company else '利用できる保有比率が不足'),
        '取引実測ではなく保有比率による試算', (
            ('保有する割合から、会社ごとの資金配分を推定します。'
             if not edge else f"この会社が{edge['ticker']}に占める割合は、およそ{edge['weight_pct']:.1f}パーセント。"
             'この割合から、資金配分を推定します。'),
            ('表示中の企業は試算の上位です。明細の公表後に組入比率が変わることがあり、実際の取引額は別に確認する必要があります。'
             if company else 'この対象日に企業別推定に使える明細がなかったため、企業の数値は欠測です。'),
        ), 'equity', 'https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets')
    context = brief['context'][:3]
    context_text = [f'{row["name"]} {row["value"]:,.2f} {row["unit"]}' for row in context]
    backdrop = Chapter(
        '同時期の市場環境', context_text[0] if context else '同時期の公表値は欠測',
        context_text[1] if len(context_text) > 1 else '観測日と配信日を区別',
        '金利・為替・原油は文脈として表示', (
            '金利、為替、原油の公表系列から、フローの対象日までの観測値を参照しています。指標ごとに、利用できた日付は異なります。',
            '資金フローと同時に動くことだけで、因果関係は判断できません。元の観測日と出典は日次記事で確認できます。',
        ), 'sector', 'FRED / U.S. EIA')
    history = Chapter(
        '過去の類似局面', sample['name'] if sample else '適格な標本は未蓄積',
        f'評価標本 {sample["sample"]}件 · 平均 {sample["mean_return"]:+.2%}' if sample else '参考成績は欠測',
        f'最大 {n_research} 候補から探索・独立照合', (
            ('過去の類似局面について、条件のあとに総収益指数がどう変わったかを確認します。発生回数と評価に使った標本数を分けて表示します。'
             if sample else '同じ条件を評価できる価格と資金フローの重なりが不足しています。'),
            '失敗事例も研究レポートに掲載します。過去の公表時刻や取引コストを再現できない成績は、参考値として扱います。',
        ), 'fund', sample.get('source', SOURCE) if sample else SOURCE)
    close = Chapter(
        '次に検証すること', 'NO TRADE' if not qualified else '独立検証の結果を確認',
        f'前向き登録 {n_events} 件 · 採用 {qualified} 条件',
        '研究の条件と失敗例は公開レポートへ', (
            f'{selected_status}条件の初回観測から同じ方法で追跡し、結果を蓄積します。',
            '次の版で推定フローの集中が続くかを確認します。結果と失敗事例は、ジーシーエフアイの研究レポートで確認できます。',
        ), 'fund')
    if detailed:
        front = (sector_story, replay, rank) if theme['key']=='anomaly' else (rank, overview, replay)
        return (opening, *front, geography, equity, backdrop, history, close)
    second = sector_story if theme['key']=='anomaly' else rank
    texts = (theme['speech'],
             (f'{anomaly[0]}のフローは、平常時から大きく外れました。' if second==sector_story
              else f'流入首位は{up}。流出首位は{down}です。'),
             f'{len(frames)}収録日を比較します。',
             '企業への配分は保有比率から推定しています。',
             '条件と失敗例は、ジーシーエフアイの研究レポートへ。')
    return tuple(replace(part, narration=(line,)) for part, line in
                 zip((opening, second, replay, equity, close), texts))
