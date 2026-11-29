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


def chapters(edition, *, detailed):
    fund = edition['fund']
    known_name = edition['name']
    amount = edition['amount']
    action = direction(amount)
    approx = amount_ja(amount, rounded=True)
    spoken = amount_ja(amount, rounded=True, spoken=True)
    if amount:
        opening = Beat('fund', f'{known_name}で約{approx}の{action}が推定されました。',
                       f'{known_name}で、およそ{spoken}の{action}が推定されました。')
    else:
        opening = Beat('fund', f'{known_name}の推定純設定額はゼロでした。')
    first = Chapter('finding', '結論', (opening,))
    flow_beats = [Beat('boundary', f'{fund}の{action}は推定値です。資金の相手先は確認できません。')]
    if detailed and (peer := edition['peer']):
        movement = (f'約{amount_ja(peer["amount"],rounded=True)}の推定{direction(peer["amount"])}'
                    if peer['amount'] else '推定純設定ゼロ')
        flow_beats.append(Beat('peer', f'比較対象の{peer["fund"]}は{movement}でした。'))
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
    baseline = Chapter('baseline', '普段との比較', baseline_beats)

    holdings = edition['companies']
    equity_beats = []
    for n, record in enumerate(holdings[:2] if detailed else holdings[:1]):
        name, value = record['name'], record['estimated']
        if detailed:
            equity_beats.append(Beat(f'company:{n}', f'{name}の明細上の組入比率は{record["weight"]:.1f}％。'
                                     f'{fund}のフローからの推定配分は{amount_ja(value,rounded=True,signed=True)}です。'))
        else:
            impact = 'マイナス' if value<0 else 'プラス'
            equity_beats.append(Beat(f'company:{n}', f'{name}への推定配分は約{amount_ja(value,rounded=True)}の{impact}です。'))
    if not equity_beats:
        equity_beats.append(Beat('holdings','組入企業に割り当てるための保有明細は不足しています。'))
    elif detailed:
        equity_beats.append(Beat('holdings','保有比率による試算です。企業の実際の売買額は確認できません。'))
    companies = Chapter('companies', '関連企業への推定配分', tuple(equity_beats))

    history = edition['historical']
    case = history['most_recent']
    if case:
        five = trend_ja(case['prices'][-1][1])
        date = day_ja(case['date'])
        path = Beat('price', f'同じETFの類似例では、5営業日後の総収益は{five}でした。')
        history_beats = (
            Beat('example', f'直近の類似例は{date}です。同じ方向に資金が大きく動きました。'),
            path,
            Beat('sample', f'類似の{history["count"]}件のうち、5営業日後は{history["positive"]}件上昇、'
                            f'{history["negative"]}件下落でした。過去の参考値です。'),
        ) if detailed else (path,)
    else:
        history_beats = (Beat('example','同じETFで、比較できる過去の値動きは確認できませんでした。'),)
    historical = Chapter('history', '類似局面とその後の価格', history_beats)

    watch_beats = (
        Beat('watch_flow', f'次の公表で、{fund}から資金が出続けるかを確認します。' if amount<0
             else f'次の公表で、{fund}への流入が続くかを確認します。' if amount>0
             else f'次の公表で、{fund}への資金の動きが出るかを確認します。'),
        Beat('watch_price','一度の資金変動から、次の価格は判断できません。次の公表で値動きも確認します。'),
    ) if detailed else (Beat('watch_flow','資金の動きだけで、価格は読めません。'),
                        Beat('watch_price','次の公表で、両方を確認します。'))
    watch = Chapter('watch', '次の公表で確認すること', watch_beats)
    return first, flow, baseline, companies, historical, watch
