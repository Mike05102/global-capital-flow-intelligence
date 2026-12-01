"""Bilingual markup for terminal navigation, the market pulse and the directory."""
from html import escape as h
from urllib.parse import quote

from gcfi.fund_directory import finite

ROUTE = 'funds/'
TABS = (
    ('', 'ホーム', 'Home'), (ROUTE, 'ファンド', 'Funds'), ('#flow-atlas','マップ','Map'),
    ('#markets','世界市場','Markets'), ('regional-flows/','地域間フロー','Regional flows'),
    ('asset-rotation/','資産ローテーション','Asset rotation'), ('analysis/#stocks','個別株','Stocks'),
    ('analysis/','詳細分析','Analysis'), ('#home-videos','動画・レポート','Video & reports'),
)
ICONS = {
    'home':'M3 10 12 3l9 7M5 9v11h14V9m-9 11v-6h4v6',
    'fund':'M12 3 3 8l9 5 9-5-9-5ZM3 12l9 5 9-5M3 16l9 5 9-5',
    'map':'M12 4a2 2 0 1 0 0 .01M5 19a2 2 0 1 0 0 .01m14 0a2 2 0 1 0 0 .01M11 6 6 17m7-11 5 11m-11 2h10',
    'world':'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20m-10-10a15 15 0 0 1 0 20m0-20a15 15 0 0 0 0 20',
    'more':'M4 6h16M4 12h16M4 18h16',
    'in':'m3 17 6-6 4 4 7-8m-6 0h6v6',
    'out':'m3 7 6 6 4-4 7 8m-6 0h6v-6',
    'asset':'M20 7v5h-5M4 17v-5h5m11 0a8 8 0 0 0-14-5m-2 5a8 8 0 0 0 14 5',
    'bars':'M5 20v-6m7 6V9m7 11V4',
}


def icon(name):
    return (f'<svg class="terminal-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{ICONS[name]}"/></svg>')


def nav(root, lang, page):
    ja = lang=='ja'
    prefix = '' if ja else 'en/'
    def link(route, j, e, symbol=None):
        active = ' aria-current="page"' if prefix+route==page and '#' not in route else ''
        return f'<a href="{root+prefix+route}"{active}>{icon(symbol) if symbol else ""}<span>{j if ja else e}</span></a>'
    compact = ''.join(link(*item,symbol) for item,symbol in zip(TABS[:4],('home','fund','map','world')))
    extra = ''.join(link(*item) for item in TABS[4:])
    caption = '機能一覧' if ja else 'Terminal sections'
    more = 'その他' if ja else 'More'
    return (f'<nav class="terminal-nav" aria-label="{caption}">{compact}'
            f'<div class="terminal-secondary">{extra}</div><details class="terminal-more"><summary>{icon("more")}<span>{more}</span></summary>'
            f'<div>{extra}</div></details></nav>')


def money(value, ja):
    if ja:
        return f'{value/1e8:+,.2f}億米ドル' if value else '0米ドル'
    scale,unit=(1e9,'B') if abs(value)>=1e9 else (1e6,'M')
    return f'{value/scale:+,.2f}{unit} USD' if value else '0 USD'


def compact_money(value, ja):
    if not value:
        return '0'
    if ja:
        scale,suffix=(1e8,'億') if abs(value)>=1e8 else (1e4,'万') if abs(value)>=1e4 else (1,'')
    else:
        scale,suffix=(1e9,'B') if abs(value)>=1e9 else (1e6,'M') if abs(value)>=1e6 else (1e3,'K') if abs(value)>=1e3 else (1,'')
    sign='+' if value>0 else '−'
    number=f'{abs(value)/scale:,.2f}'.rstrip('0').rstrip('.')
    return sign+number+suffix


def tone(value):
    return 'positive' if value>0 else 'negative' if value<0 else 'neutral'


def pulse(editions, ja, *, archived=False):
    recent=[item for item in editions[-12:] if 'gross_in' in item and 'gross_out' in item]
    if not recent:
        return ''
    current=recent[-1]
    t=lambda a,b:a if ja else b
    metrics=[('gross_in',t('流入合計','Total inflows')),('gross_out',t('流出合計','Total outflows')),('net',t('差引純額','Net flow'))]
    cards=''.join(f'<div class="pulse-metric pulse-{key}"><span>{label}</span><strong data-value="{current[key]}" '
                  f'class="{tone(current[key])}">{compact_money(current[key],ja)}</strong></div>'
                  for key,label in metrics)
    peak=max(1,*(abs(item['net']) for item in recent))
    chart=''.join(f'<span class="pulse-col" title="{item["date"]} · {money(item["net"],ja)}">'
                  f'<i class="{"up" if item["net"]>=0 else "down"}" style="--height:{abs(item["net"])/peak*47:.2f}%"></i></span>'
                  for item in recent)
    accessible=' / '.join(f'{item["date"]} {money(item["net"],ja)}' for item in recent)
    return f'''<section id="terminal-pulse" class="terminal-pulse" aria-label="{t('直近のETF日次フロー','Latest daily ETF flows')}">
<div class="pulse-head"><h2>{t('米国上場ETFの日次フロー','Daily flows for U.S.-listed ETFs')}</h2>
<span>{current['date']} · {current['sample']:,} {t('本','funds')} · {t('推定','Estimate')} · {t('米ドル','USD')}{t(' · 保存済み',' · archived') if archived else ''}</span></div>
<div class="pulse-values">{cards}</div>
<figure><figcaption>{t('日次純額','Daily net flow')}</figcaption>
<div class="pulse-chart" role="img" aria-label="{h(accessible,quote=True)}">{chart}</div>
<div class="pulse-dates"><span>{recent[0]['date']}</span><span>{current['date']}</span></div></figure></section>'''


def fund_name(row, ja):
    return (row[5] or row[1]) if ja else row[1]


def fund_link(root, ticker):
    return f'{root}analysis/?ticker={quote(ticker,safe="")}'


def ranks(frame, prefix, ja):
    cards=[]
    for positive, title, symbol in ((True,'流入上位' if ja else 'Top inflows','in'),
                                    (False,'流出上位' if ja else 'Top outflows','out')):
        leaders=[row for row in frame['leaders'] if (row[2]>0 if positive else row[2]<0)][:3]
        rows=''.join(f'<li><a href="{fund_link(prefix,row[0])}"><b>{h(row[0])}</b>'
                     f'<strong class="{tone(row[2])}" data-value="{row[2]}">{compact_money(row[2],ja)}</strong>'
                     f'<span>{h(fund_name(row,ja))}</span></a></li>' for row in leaders)
        contents=(f'<ol>{rows}</ol>' if rows else f'<p>{"該当なし" if ja else "None observed"}</p>')
        cards.append(f'<section class="quick-rank {symbol}"><h2><a href="#top-five">{icon(symbol)}{title}'
                     f'<span aria-hidden="true">›</span></a></h2>{contents}</section>')
    return '<div class="quick-pair quick-ranks">'+''.join(cards)+'</div>'


def index_window(prices, ticker, day):
    dates=prices.get('dates',[])
    row=prices.get('rows',{}).get(f'US:ETF:{ticker}')
    if row is None or day not in dates:
        return []
    end=dates.index(day)
    offset,values=row['values']
    return [values[i-offset] if 0<=i-offset<len(values) else None for i in range(max(0,end-4),end+1)]


def index_spark(values, change, ja):
    eligible=[value for value in values if finite(value)]
    if not eligible:
        return '<span aria-hidden="true">—</span>'
    minimum=min(eligible)
    spread=max(eligible)-minimum
    paths=[]
    dots=[]
    previous=False
    for i,value in enumerate(values):
        if not finite(value):
            previous=False
            continue
        x=3+70*i/max(1,len(values)-1)
        y=17-14*(value-minimum)/spread if spread else 10
        paths.append(f'{"L" if previous else "M"}{x:.2f} {y:.2f}')
        if not previous:
            dots.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.4"/>')
        previous=True
    label='最大5営業日の総収益指数' if ja else 'Total return index, up to five sessions'
    style=tone(change) if change is not None else 'neutral'
    return (f'<svg class="quick-spark {style}" role="img" aria-label="{label}" viewBox="0 0 76 20">'
            f'<path d="{" ".join(paths)}"/>{"".join(dots)}</svg>')


def fund_glance(frame, prefix, prices, ja):
    t=lambda j,e:j if ja else e
    leaders=sorted(frame['leaders'],key=lambda row:-abs(row[2]))[:6]
    items=[]
    for row in leaders:
        ticker,_,flow,*_=row
        index=index_window(prices,ticker,frame['date'])
        change=None
        if len(index)>=2 and all(finite(value) and value>0 for value in index[-2:]):
            value=(index[-1]/index[-2]-1)*100
            if finite(value):
                change=value
        change_text=f'{change:+.2f}%' if change is not None else '—'
        value_attr=f' data-value="{change}"' if change is not None else ''
        name=h(fund_name(row,ja))
        items.append(f'<li><a class="quick-fund-line" href="{fund_link(prefix,ticker)}">'
                     f'<span class="quick-fund-name"><b>{h(ticker)}</b><small>{name}</small></span>'
                     f'<strong class="{tone(flow)}" data-value="{flow}">{compact_money(flow,ja)}</strong>'
                     f'<strong class="{tone(change) if change is not None else "neutral"}"{value_attr}>{change_text}</strong>'
                     f'<span class="quick-spark-cell">{index_spark(index,change,ja)}</span></a></li>')
    return f'''<section class="quick-funds">
<h2>{icon('bars')}{t('各ファンドの動き','Fund movers')}<a href="{prefix}funds/">{t('全銘柄を見る','All funds')} <span aria-hidden="true">›</span></a></h2>
<div class="quick-fund-line quick-fund-columns" aria-hidden="true"><span>{t('銘柄・投資対象','Fund / exposure')}</span>
<span>{t('純フロー','Net flow')}</span><span>{t('日次騰落','1-day return')}</span><span>{t('指数推移','Index trend')}</span></div>
<ul>{''.join(items)}</ul><p class="quick-source">{t('騰落率・チャートは分配込み総収益指数。— は欠測。','Returns and charts use total return indices. A dash marks missing data.')}</p>
</section>'''


def allocation(frame, key, title, note, target, symbol, ja):
    rows=frame['groups'].get(key,[])[:5]
    peak=max((abs(row[2]) for row in rows),default=1) or 1
    contents=''.join(f'<li><div><b>{h(row[0] if ja else row[1])}</b>'
                     f'<strong class="{tone(row[2])}" data-value="{row[2]}">{compact_money(row[2],ja)}</strong></div>'
                     f'<span class="quick-bar {tone(row[2])}" aria-hidden="true">'
                     f'<i style="--bar:{abs(row[2])/peak*50:.2f}%"></i></span></li>' for row in rows)
    summary=f'<ul>{contents}</ul>' if contents else f'<p class="quick-source">{"データ未収録" if ja else "No data available"}</p>'
    return (f'<section class="quick-allocation"><h2><a href="{target}">{icon(symbol)}{title}'
            f'<span aria-hidden="true">›</span></a></h2><p class="quick-source">{note}</p>{summary}</section>')


def dashboard(editions, prefix, prices, ja, status):
    frame=editions[-1]
    t=lambda j,e:j if ja else e
    region=allocation(frame,'region',t('投資先地域','Investment regions'),t('米国ETFの投資対象別','U.S. ETFs by exposure'),
                      '#regional-flows','world',ja)
    assets=allocation(frame,'asset',t('資産別フロー','Flows by asset'),t('米国ETFの資産分類別','U.S. ETFs by asset class'),
                      '#asset-rotation','asset',ja)
    return ('<div class="terminal-dashboard">'
            +pulse(editions,ja,archived=status in {'stale','unavailable','missing'})
            +ranks(frame,prefix,ja)+fund_glance(frame,prefix,prices,ja)
            +f'<div class="quick-pair quick-allocations">{region}{assets}</div></div>')


def directory(ja):
    t=lambda a,b:a if ja else b
    periods=[('1d','1日','1 day'),('5d','5営業日','5 sessions'),('1','1か月','1 month'),('3','3か月','3 months'),
             ('6','6か月','6 months'),('ytd','年初来','YTD'),('12','1年','1 year'),('custom','任意期間','Custom')]
    options=''.join(f'<option value="{key}">{t(j,e)}</option>' for key,j,e in periods)
    definitions=[('country','投資対象国','Investment country'),('region','投資対象地域','Investment region'),('industry','産業','Industry'),
                 ('subsector','サブセクター','Subsector'),('asset','資産分類','Asset class'),('theme','投資テーマ','Theme'),('manager','運用会社','Manager')]
    filters=''.join(f'<label>{t(j,e)}<select data-facet="{key}" disabled><option value="">{t("すべて","All")}</option></select></label>'
                    for key,j,e in definitions)
    orders=[('volume','規模順','Magnitude'),('in','流入順','Inflows'),('out','流出順','Outflows'),
            ('rate','流入率順','Flow rate'),('return','騰落率順','Return'),('aum','純資産順','Net assets'),
            ('anomaly','異常度順','Unusual flows'),('ticker','銘柄順','Ticker')]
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
<div class="directory-columns" aria-hidden="true"><span>{t('銘柄・投資対象','Fund / exposure')}</span><span>{t('純フロー','Net flow')}</span>
<span class="directory-wide">{t('純資産','Net assets')}</span><span class="directory-wide">{t('流入率','Flow rate')}</span>
<span>{t('騰落率','Return')}</span><span class="directory-wide">{t('価格・NAV','Price / NAV')}</span><span>{t('推移','Chart')}</span></div>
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
