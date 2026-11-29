"""Narration, captions, and visual focus for a six-scene financial explanation."""
from dataclasses import dataclass

from gcfi.video_evidence import amount_ja, direction


@dataclass(frozen=True)
class Beat:
    focus: str
    caption: str
    narration: str | None = None


@dataclass(frozen=True)
class Chapter:
    key: str
    title: str
    beats: tuple[Beat, ...]


def rate_ja(value, *, signed=True):
    if value is None:
        return '欠測'
    prefix = ('＋' if value > 0 else '−' if value < 0 else '') if signed else ''
    return f'{prefix}{abs(value):.2f}％'


def trend_ja(value):
    action = '上昇' if value > 0 else '下落' if value < 0 else '横ばい'
    return f'{abs(value):.2f}％{action}' if value else action


def day_ja(day):
    return f'{int(day[5:7])}月{int(day[8:])}日'


def study_history(edition):
    matched=edition.get('structure',{}).get('analogues')
    return (matched,True) if matched and matched['count'] else (edition['historical'],False)


def chapters(edition, *, detailed):
    code = edition['fund']
    known_name = edition['name']
    fund = edition.get('display',f'{code}（{known_name}）')
    amount = edition['amount']
    action = direction(amount)
    approx = amount_ja(amount, rounded=True)
    spoken = amount_ja(amount, rounded=True, spoken=True)
    information=edition.get('structure',{})
    prices=information.get('returns',{})
    actual=prices.get(code,{}).get('pp')
    if information.get('divergence') and actual is not None:
        conclusion = f'は推定{action}。同日の総収益は{trend_ja(actual)}しました。' if actual else (
            f'は推定{action}。当日の総収益は横ばいでした。')
        opening = Beat('fund',fund+conclusion,code+conclusion)
    elif amount:
        opening = Beat('fund', f'{fund}で約{approx}の{action}が推定されました。',
                       f'{known_name}で、およそ{spoken}の{action}が推定されました。')
    else:
        opening = Beat('fund', f'{fund}の推定純設定額はゼロでした。',f'{known_name}の推定純設定額はゼロでした。')
    first = Chapter('finding', '結論', (opening,))
    boundary = f'の{action}は推定値です。資金の相手先は確認できません。'
    flow_beats = [Beat('boundary',fund+boundary,code+boundary)]
    if detailed and (peer := edition['peer']):
        movement = (f'約{amount_ja(peer["amount"],rounded=True)}の推定{direction(peer["amount"])}'
                    if peer['amount'] else '推定純設定ゼロ')
        flow_beats.append(Beat('peer',f'比較対象の{peer.get("display",peer["fund"])}は{movement}でした。',
                              f'比較対象の{peer["fund"]}は{movement}でした。'))
        flow_beats.append(Beat('boundary', '同じ日に観測した別ファンドの数字です。直接の移動先は分かりません。'))
    flow = Chapter('flow', '資金はどこから・どこへ', tuple(flow_beats))

    base = edition['baseline']
    if base and base['ratio'] is not None:
        short = Beat('today', f'今回は、直前20収録日のいつもの動きの約{base["ratio"]:.1f}倍です。')
        baseline_beats = (
            Beat('usual', f'直前20収録日で、流入・流出額の大きさの中央値は約{amount_ja(base["typical_absolute"],rounded=True)}です。'),
            short,
        ) if detailed else (short,)
    elif base:
        baseline_beats = (Beat('usual','直前20収録日の流入・流出額の中央値はゼロでした。'),)
    else:
        baseline_beats = (Beat('usual','普段と比較するための日次履歴は不足しています。'),)
    if actual is not None and 'SPY' in prices and code!='SPY':
        broad=trend_ja(prices['SPY']['pp'])
        compare=Beat('price_now',f'{fund}の同日総収益は{trend_ja(actual)}。米国の大型株は{broad}です。',
                     f'{code}の同日総収益は{trend_ja(actual)}。米国の大型株は{broad}です。')
        baseline_beats=(*baseline_beats,compare) if detailed else (compare,)
    baseline = Chapter('baseline', '普段との比較', baseline_beats)

    holdings = edition['companies']
    equity_beats = []
    for n, record in enumerate(holdings[:2] if detailed else holdings[:1]):
        name, value = record['name'], record['estimated']
        title = f'{record["symbol"]}（{name}）' if record.get('symbol') else name
        if detailed:
            weight = f'の明細上の組入比率は{record["weight"]:.1f}％。'
            allocation = f'のフローからの推定配分は{amount_ja(value,rounded=True,signed=True)}です。'
            equity_beats.append(Beat(f'company:{n}', title+weight+fund+allocation,name+weight+code+allocation))
        else:
            impact = 'マイナス' if value<0 else 'プラス'
            allocation = f'への推定配分は約{amount_ja(value,rounded=True)}の{impact}です。'
            equity_beats.append(Beat(f'company:{n}',title+allocation,name+allocation))
    if not equity_beats:
        equity_beats.append(Beat('holdings','組入企業に割り当てるための保有明細は不足しています。'))
    elif detailed:
        c=information.get('concentration')
        equity_beats.append(Beat('holdings',f'配分を計算できた企業のうち、上位2社に{100*c["top_two_share"]:.0f}パーセントが集中します。保有比率による試算です。'
                            if c else '保有比率による試算です。企業の実際の売買額は確認できません。'))
    companies = Chapter('companies', '関連企業への推定配分', tuple(equity_beats))

    history, refined = study_history(edition)
    case = history['most_recent']
    if case:
        five = trend_ja(case['prices'][-1][1])
        date = day_ja(case['date'])
        path = Beat('price', f'同じETFの類似例では、5営業日後の総収益は{five}でした。')
        matched=information.get('analogues')
        context_note=(f'資金の方向、当日の価格、市場局面が似た直近例は{date}です。' if refined
                      else '市場と当日の価格までそろった事例は見つかりませんでした。流出入だけが似た例を参考にします。'
                      if matched is not None else f'同じ方向へ大きく資金が動いた直近の例は{date}です。')
        history_beats = (
            Beat('example', context_note),
            path,
            Beat('sample', f'類似の{history["count"]}件のうち、5営業日後は{history["positive"]}件上昇、'
                            f'{history["negative"]}件下落でした。過去の参考値です。'),
        ) if detailed else (path,)
    else:
        history_beats = (Beat('example','同じETFで、比較できる過去の値動きは確認できませんでした。'),)
    historical = Chapter('history', '類似局面とその後の価格', history_beats)

    watch_beats = (
        Beat('watch_flow',f'次の公表で、{fund}の資金動向を確認します。',
             f'次の公表で、{code}から資金が出続けるかを確認します。' if amount<0
             else f'次の公表で、{code}への流入が続くかを確認します。' if amount>0
             else f'次の公表で、{code}への資金の動きが出るかを確認します。'),
        Beat('watch_price','一度の資金変動から、次の価格は判断できません。次の公表で値動きも確認します。'),
    ) if detailed else (Beat('watch_flow','資金の動きだけで、価格は読めません。'),
                        Beat('watch_price','次の公表で、両方を確認します。'))
    watch = Chapter('watch', '次の公表で確認すること', watch_beats)
    return first, flow, baseline, companies, historical, watch
