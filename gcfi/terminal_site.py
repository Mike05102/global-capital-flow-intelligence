"""Bilingual markup for terminal navigation, the market pulse and the directory."""
from html import escape as h

ROUTE = 'funds/'
TABS = (
    ('', 'ホーム', 'Home'), (ROUTE, 'ファンド', 'Funds'), ('#flow-atlas','マップ','Map'),
    ('#markets','世界市場','Markets'), ('regional-flows/','地域間フロー','Regional flows'),
    ('asset-rotation/','資産ローテーション','Asset rotation'), ('analysis/#stocks','個別株','Stocks'),
    ('analysis/','詳細分析','Analysis'), ('#home-videos','動画・レポート','Video & reports'),
)


def nav(root, lang, page):
    ja = lang=='ja'
    prefix = '' if ja else 'en/'
    def link(route, j, e):
        active = ' aria-current="page"' if prefix+route==page and '#' not in route else ''
        return f'<a href="{root+prefix+route}"{active}>{j if ja else e}</a>'
    compact = ''.join(link(*item) for item in TABS[:4])
    extra = ''.join(link(*item) for item in TABS[4:])
    caption = '機能一覧' if ja else 'Terminal sections'
    more = 'その他' if ja else 'More'
    return (f'<nav class="terminal-nav" aria-label="{caption}">{compact}'
            f'<div class="terminal-secondary">{extra}</div><details class="terminal-more"><summary>{more}</summary>'
            f'<div>{extra}</div></details></nav>')


def money(value, ja):
    if ja:
        return f'{value/1e8:+,.2f}億米ドル' if value else '0米ドル'
    scale,unit=(1e9,'B') if abs(value)>=1e9 else (1e6,'M')
    return f'{value/scale:+,.2f}{unit} USD' if value else '0 USD'


def pulse(editions, ja):
    recent=[item for item in editions[-12:] if 'gross_in' in item and 'gross_out' in item]
    if not recent:
        return ''
    current=recent[-1]
    t=lambda a,b:a if ja else b
    metrics=[('gross_in',t('流入合計','Total inflows')),('gross_out',t('流出合計','Total outflows')),('net',t('差引純額','Net flow'))]
    cards=''.join(f'<div class="pulse-metric"><span>{label}</span><strong data-value="{current[key]}" '
                  f'class="{"positive" if current[key]>0 else "negative" if current[key]<0 else "neutral"}">{money(current[key],ja)}</strong></div>'
                  for key,label in metrics)
    peak=max(1,*(abs(item['net']) for item in recent))
    chart=''.join(f'<span class="pulse-col" title="{item["date"]} · {money(item["net"],ja)}">'
                  f'<i class="{"up" if item["net"]>=0 else "down"}" style="--height:{abs(item["net"])/peak*47:.2f}%"></i></span>'
                  for item in recent)
    accessible=' / '.join(f'{item["date"]} {money(item["net"],ja)}' for item in recent)
    return f'''<section id="terminal-pulse" class="terminal-pulse" aria-label="{t('直近のETF日次フロー','Latest daily ETF flows')}">
<div class="pulse-head"><h2>{t('米国上場ETFの日次フロー','Daily flows for U.S.-listed ETFs')}</h2>
<span>{current['date']} · {current['sample']:,} {t('本','funds')} · {t('推定','Estimate')}</span></div>
<div class="pulse-values">{cards}</div>
<figure><figcaption>{t('直近の観測日の純流入・流出','Net flows on recent observed dates')}</figcaption>
<div class="pulse-chart" role="img" aria-label="{h(accessible,quote=True)}">{chart}</div>
<div class="pulse-dates"><span>{recent[0]['date']}</span><span>{current['date']}</span></div></figure></section>'''


def directory(ja):
    t=lambda a,b:a if ja else b
    periods=[('1d','1日','1 day'),('5d','5営業日','5 sessions'),('1','1か月','1 month'),('3','3か月','3 months'),
             ('6','6か月','6 months'),('ytd','年初来','YTD'),('12','1年','1 year'),('custom','任意期間','Custom')]
    options=''.join(f'<option value="{key}">{t(j,e)}</option>' for key,j,e in periods)
    definitions=[('country','投資対象国','Investment country'),('region','投資対象地域','Investment region'),('industry','産業','Industry'),
                 ('subsector','サブセクター','Subsector'),('asset','資産分類','Asset class'),('theme','投資テーマ','Theme'),('manager','運用会社','Manager')]
    filters=''.join(f'<label>{t(j,e)}<select data-facet="{key}" disabled><option value="">{t("すべて","All")}</option></select></label>'
                    for key,j,e in definitions)
    orders=[('volume','フロー規模','Flow magnitude'),('in','流入の多い順','Largest inflows'),('out','流出の多い順','Largest outflows'),
            ('rate','流入率の高い順','Highest flow rate'),('return','騰落率の高い順','Highest return'),('aum','純資産の大きい順','Largest net assets'),
            ('anomaly','平常時との差が大きい順','Most unusual flow'),('ticker','ティッカー順','Ticker')]
    sorts=''.join(f'<option value="{key}">{t(j,e)}</option>' for key,j,e in orders)
    title=t('ファンド一覧','Fund directory')
    return f'''<section id="fund-directory" class="fund-directory" aria-labelledby="directory-title">
<div class="directory-head"><div><h1 id="directory-title">{title}</h1><p>{t('米国・台湾上場ETFのフロー、純資産、価格を比較。','Compare flows, net assets and price data for U.S. and Taiwan-listed ETFs.')}</p></div>
<div id="directory-stamps" class="directory-stamps"></div></div>
<form id="directory-controls" class="directory-toolbar">
<div class="directory-primary"><label class="directory-search">{t('ファンド名・ティッカー','Fund name or ticker')}
<input id="directory-search" name="q" type="search" placeholder="SOXX" autocomplete="off"></label>
<label>{t('上場市場','Listing venue')}<select id="directory-venue" disabled></select></label>
<label>{t('期間','Period')}<select id="directory-period">{options}</select></label>
<label>{t('並べ替え','Sort')}<select id="directory-sort">{sorts}</select></label></div>
<div id="directory-dates" class="directory-primary" hidden><label>{t('開始日','From')}<input type="date" id="directory-from"></label>
<label>{t('終了日','To')}<input type="date" id="directory-to"></label></div>
<details class="directory-filter"><summary>{t('分類・条件で絞り込む','Filter by category or flow')}</summary>
<div class="directory-primary">{filters}<label>{t('資金フロー','Flow direction')}<select id="directory-sign">
<option value="">{t('すべて','All')}</option><option value="in">{t('流入','Inflow')}</option><option value="out">{t('流出','Outflow')}</option>
<option value="anomaly">{t('異常フロー（平常の4倍以上）','Unusual flow (≥4× typical)')}</option></select></label></div></details>
<div class="directory-toggles"><label class="directory-watch"><input id="directory-watch" type="checkbox">{t('お気に入りのみ','Watchlist only')}</label>
<div role="group" aria-label="{t('小型チャート','Mini chart')}">
<button type="button" data-directory-chart="flow" aria-pressed="true">{t('資金フロー','Fund flow')}</button>
<button type="button" data-directory-chart="price" aria-pressed="false">{t('価格・指数','Price / index')}</button></div></div></form>
<p id="directory-status" role="status">{t('収録データを読み込んでいます。','Loading the fund directory.')}</p>
<div class="directory-columns" aria-hidden="true"><span>{t('銘柄・投資対象','Fund and exposure')}</span><span>{t('純資金フロー','Net flow')}</span>
<span>{t('純資産','Net assets')}</span><span>{t('流入率','Flow rate')}</span><span>{t('騰落率','Return')}</span><span>{t('価格・NAV','Price / NAV')}</span><span>{t('推移','History')}</span></div>
<div id="directory-rows"></div>
<div id="directory-pagination" class="directory-pagination" hidden>
<button type="button" id="directory-prev">{t('前のページ','Previous')}</button><span id="directory-page"></span>
<button type="button" id="directory-next">{t('次のページ','Next')}</button></div>
<details class="directory-method"><summary>{t('計算方法と欠測','Method and missing values')}</summary>
<p>{t('純フローは推定値です。複数日の累計は必要な営業日がそろった場合に表示します。日次の流入率から求めた起点純資産と、提出資料に記載された純資産は区別します。',
       'Net flows are estimates. A period total requires every session. Starting assets inferred from daily flow rates are identified separately from reported net assets.')}</p>
<p>{t('米国の騰落率は分配込み総収益指数から計算し、指数を終値やNAVとして表示しません。台湾は同じ市場の公表終値を使います。金額順は通貨別です。',
       'U.S. returns use a total return index. Index levels are separate from closing prices and NAV. Taiwan returns use published closes. Amounts are ranked within each currency.')}</p>
<p>{t('異常度は当日フローの絶対額を直前20営業日内の観測値（最低10日）の絶対額中央値で割ります。',
       'Unusual flow divides the absolute daily flow by the median absolute flow over the prior 20 sessions, with at least 10 observations.')}</p></details>
<noscript>{t('ファンド一覧の検索にはJavaScriptが必要です。','Enable JavaScript to search the fund directory.')}</noscript></section>'''
