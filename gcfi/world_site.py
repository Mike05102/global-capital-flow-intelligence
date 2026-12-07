"""Shared Japanese and English entry points and source-attributed discovery pages."""
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape as h
import json
from pathlib import Path
import re
import xml.etree.ElementTree as xml
from zoneinfo import ZoneInfo

from gcfi import atlas_site, distribution as dist, fund_directory, independent_flows, rotation, rotation_site, terminal_site, world_markets
from gcfi.etf_source import PRIORITY
from gcfi.fresh_sources import FILENAME as FRESHNESS

PRIMARY = world_markets.PRIMARY
HOME_ORDER = ('motion-screen','flow-atlas','regional-flows','asset-rotation','top-five','shift','atlas-history',
              'sectors','home-price','markets','home-videos','world-film','funds','details')
HOME = {'ja':('世界のお金は、いまどこへ？','ETFと公的統計から、資金の動きを毎日確認。'),
        'en':('Where is money moving?','Follow capital flows through ETFs and official market statistics.')}


def alternates(ja='', en='en/'):
    return ''.join(f'<link rel="alternate" hreflang="{lang}" href="{PRIMARY+path}">'
                   for lang, path in [('ja',ja),('en',en),('x-default',ja)])


def html(lang, path, title, desc, body, *, alternate=None, image=None, meta='', interactive=False, structured=None,
         distribution=False, modules=()):
    root='../' * path.count('/') or './'
    ja=lang=='ja'
    headline=h(title)
    canonical=PRIMARY+path
    head=dist.core_head(PRIMARY,title,desc,path,image,structured).replace('ja_JP','ja_JP' if ja else 'en_US')
    if alternate:
        head+=alternates(*alternate)
    script= f'<script type="module" src="{root}world.mjs"></script>' if interactive else ''
    if 'id="flow-atlas"' in body:
        script+=f'<script type="module" src="{root}atlas.mjs"></script>'
    if 'data-flow-panel=' in body or 'data-flow-overview' in body:
        script+=f'<script type="module" src="{root}rotation-ui.mjs"></script>'
    if distribution:
        script+=f'<script type="module" src="{root}distribution.mjs"></script>'
    script+=''.join(f'<script type="module" src="{root}{module}"></script>' for module in modules)
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark">'
            f'<title>{headline}</title>{head}{meta}<link rel="stylesheet" href="{root}world.css">'
            f'<link rel="stylesheet" href="{root}terminal.css">{script}'
            f'</head><body data-root="{root}" data-public="{canonical}">{body}</body></html>')


def header(root, lang, alternate, page):
    ja=lang=='ja'
    home=root if ja else root+'en/'
    return (f'<header class="terminal-shell"><div class="world-header"><div class="terminal-brand"><a class="world-brand" href="{home}"><span aria-hidden="true">↗</span> GCFI</a>'
            '<span class="terminal-brand-caption">Global Capital Flow Intelligence</span></div>'
            f'<a class="lang" href="{alternate}" hreflang="{"en" if ja else "ja"}" '
            f'data-language="{"en" if ja else "ja"}">{"EN" if ja else "日本語"}</a></div>'
            +terminal_site.nav(root,lang,page)+'</header>')


def footer(root, lang):
    ja=lang=='ja'
    links=[('market-data/' if ja else 'en/market-data/', 'データ・出典' if ja else 'Data & sources'),('watch/' if ja else 'en/watch/', 'お気に入り' if ja else 'Watchlist'),
           ('share/' if ja else 'en/share/','共有・動画' if ja else 'Share & video'),
           ('feed.xml' if ja else 'en/feed.xml','RSS'),('atom.xml' if ja else 'en/atom.xml','Atom')]
    return '<footer class="world-footer"><b>GCFI</b>' + ''.join(f'<a href="{root+path}">{label}</a>' for path,label in links) + '</footer>'


def freshness_panel(lang,root,health,priority):
    if not health:
        return ''
    ja=lang=='ja'
    t=lambda j,e: j if ja else e
    source=next(row for row in health['series'] if row['key']=='etfiq')
    unsettled=source.get('first_missing_hours')
    delay=''
    if unsettled is not None:
        missing=source['first_missing_session_closed_at'][:10]
        delay=t(f'{missing}取引分の公表待ち・遅延（取引終了から{unsettled:.1f}時間）',
                f'{missing} edition pending ({unsettled:.1f} hours since market close)')
        if source.get('over_24h'):
            delay+=t(' · 24時間目標超過',' · Beyond the 24-hour target')
    if source.get('checks',{}).get('newer_unread'):
        delay=t('公表一覧に新しい日次版があり、データを取得中です。','A newer edition is listed. Its data is pending retrieval.')
    if source.get('status') in {'stale','unavailable'}:
        delay=t('取得障害・保存版を表示しています。','The source is unavailable. Displaying the archived edition.')+' '+delay
    by_code={row['ticker']:row for row in priority.get('rows',[])}
    indices=health.get('indices',{})
    def stamp(value):
        if not value:
            return t('未確認','Unknown')
        zone=ZoneInfo('Asia/Tokyo') if ja else timezone.utc
        return datetime.fromisoformat(value).astimezone(zone).strftime('%Y-%m-%d %H:%M %Z')
    def when(feed):
        if not feed:
            return t('欠測','Unavailable')
        detail=t('取得','Retrieved')+' '+stamp(feed.get('retrieved_at'))
        return f'<time datetime="{h(feed["date"])}">{h(feed["date"])}</time><small>{h(detail)}</small>'
    history=[]
    url=root+('' if ja else 'en/')+'funds/'
    for ticker in PRIORITY:
        row=by_code.get(ticker,{})
        data=row.get('reference')
        origin=priority.get('feeds',{}).get(row.get('group'),{})
        estimate=row.get('estimate')
        name=(row.get('name') if ja else row.get('formal_name')) or ticker
        index=indices.get(ticker)
        source_credit=(f'<a href="{h(index["source"])}">ETFIQ</a>' if index else '')
        estimate_date=when(estimate)
        if estimate and estimate.get('published_at'):
            estimate_date+=f'<small>{t("公表","Published")} {h(stamp(estimate["published_at"]))}</small>'
        reference=when(data)
        if data and origin.get('source'):
            reference+=f' <a href="{h(origin["source"])}">CryptoKeyhole</a>'
            if origin['status']=='stale':
                reference+=f'<small>{t("保存版","Archived")}</small>'
        history.append(f'<tr><th scope="row"><a href="{url}">{h(ticker)}</a><small>{h(name) if name!=ticker else ""}</small></th>'
                       f'<td>{estimate_date}</td><td>{when(index)} {source_credit}</td>'
                       f'<td>{reference}</td></tr>')
    external=[]
    for key,ja_label,en_label,field,unit in (
        ('ecb','ECB 米ドル／円参考値','ECB USD/JPY reference','JPY','JPY/USD'),
        ('treasury','米国債10年利回り','U.S. Treasury 10-year yield','10 Yr','%'),
        ('bcb-ptax','ブラジル中銀 米ドル売値','Banco Central do Brasil USD ask','ask','BRL/USD'),
        ('ether-index','イーサリアム価格指数','Ether price index','USD','USD/ETH'),
    ):
        feed=health['references'].get(key,{})
        values=feed.get('rows',{}).get(feed.get('date'),{})
        if field not in values:
            continue
        value=values[field]/values['USD'] if key=='ecb' else values[field]
        saved=t(' · 保存版',' · Archived') if feed['status']=='stale' else ''
        publisher='CryptoKeyhole · ' if key=='ether-index' else ''
        external.append(f'<li><a href="{h(feed["page"])}">{publisher}{t(ja_label,en_label)}</a> '
                        f'<b>{value:,.4f}'.rstrip('0').rstrip('.')+f' {unit}</b> · {h(feed["date"]+saved)}</li>')
    fund_records=''.join(history)
    official=''.join(external)
    return f'''<section class="market-timing" id="source-timing" aria-labelledby="source-timing-title">
<h2 id="source-timing-title">{t('データの鮮度','Data freshness')}</h2>
<p>{t('ETFの資金フロー対象日','ETF flow observation')} <strong>{h(source['date'] or '—')}</strong>
<span> · {t('米国の最新取引終了日','Latest U.S. session closed')} <strong>{h(source['latest_expected'] or '—')}</strong></span></p>
<p class="market-timing-delay">{h(delay)}</p>
<details><summary>{t('主要8ファンド・価格・為替の更新状況','Priority ETFs, prices and FX')}</summary>
<p>{t('日次フローは純設定・解約の推定です。総収益指数には分配金を含みます。フロー・指数は別々に更新します。',
       'Daily flows are estimates of subscriptions and redemptions. Total-return indices include distributions and update separately.')}</p>
<div class="market-timing-scroll" tabindex="0" aria-label="{t('主要ETFの鮮度表','Priority ETF freshness table')}">
<table><thead><tr><th>{t('ファンド','Fund')}</th><th>{t('推定フロー','Estimated flow')}</th>
<th>{t('総収益指数','Total-return index')}</th><th>{t('保有変化の参考値','Holdings-based estimate')}</th></tr></thead><tbody>{fund_records}</tbody></table></div>
<p>{t('ETFIQの日次版の公表','ETFIQ daily edition posted')} {h(stamp(source.get('published_at')))} · {t('取得','Retrieved')} {h(stamp(source.get('retrieved_at')))} · {t('サイト集計時点','As of the site build')} {h(stamp(health.get('built_at')))}</p>
<ul>{official}</ul>
<p><a href="{root}{'' if ja else 'en/'}{independent_flows.ROUTE}">{t('独自算出の対象と公的発行統計','Independent estimate coverage and official issuance')}</a></p>
</details></section>'''


def home(lang,path,overview,image,meta,board=None,*,prices=None,status=None,health=None,priority=None):
    ja=lang=='ja'
    root='./' if ja else '../'
    t=lambda j,e: j if ja else e
    title,desc=HOME[lang]
    newest=overview[-1]
    count=f'{newest["sample"]:,}'
    summary=t(f'{newest["date"]} · 米国上場ETF {count}本 · 純設定・解約の推定',
              f'{newest["date"]} · {count} U.S.-listed ETFs · estimated subscriptions and redemptions')
    cap=t('線と粒子は共通の仮想プールへの流入・流出を表します。市場やファンド間の直接移動は確認できません。',
          'Particles show inflows and outflows against a shared virtual pool. Direct transfers between markets or funds are unverified.')
    shortcut=t('取引・推定の種類、観測日、出典を確認できます。','See the measurement type, observation date and source for each series.')
    preview = (f'<p class="world-scope" id="overview-date">{h(summary)}</p>'
               f'<a class="source" href="https://etfiq.com/methodology/flows">ETFIQ · {t("算出方法", "methodology")}</a>')
    stages=[('country',t('投資対象国','Equity destinations')),('sector',t('産業','Industries')),
            ('theme',t('投資テーマ','Themes')),('fund',t('個別ファンド','Funds'))]
    buttons=''.join(f'<button type="button" data-stage="{key}" aria-pressed="{str(i==0).lower()}">{name}</button>'
                    for i,(key,name) in enumerate(stages))
    motion=rotation_site.hero(board,ja) if board else ''
    panels=''.join(rotation_site.panel(kind,root+('' if ja else 'en/')+route,ja,home=True)
                   for kind,(route,_,_) in rotation_site.ROUTES.items()) if board else ''
    locale='' if ja else 'en/'
    atlas=atlas_site.atlas(ja)
    trends=atlas_site.trends(ja)
    dashboard=terminal_site.dashboard(overview,root+locale,prices or {},ja,status)
    freshness=freshness_panel(lang,root,health,priority or {})
    body=header(root,lang,('./en/' if ja else '../'),path)+f'''<main class="world-main terminal-home" id="overview">
<section class="hero" aria-labelledby="home-title"><div class="hero-top"><div>
<h1 id="home-title">{t('世界の資金フロー','Global capital flows')}</h1>
<p class="terminal-intro">{t('米国上場ETFの直近データから、お金の集まる先を把握。','See where money is moving in the latest U.S.-listed ETF data.')}</p></div></div>
{dashboard}{freshness}{motion}</section>
{atlas}
<div class="motion-panel-grid">{panels}</div>
<section class="world-section" id="top-five"><div class="section-title"><h2>{t('資金ランキング','Flow rankings')}</h2><span id="rank-date"></span></div><div id="top-rank" class="rank-pair"></div></section>
<nav class="detail-links motion-jump" aria-label="{t('さらに調べる','Explore more')}">
<a href="#markets">{t('国別比較','Compare markets')}</a><a href="{root}{locale}asset-rotation/">{t('資産別比較','Compare assets')}</a>
<a href="{root}{locale}analysis/">{t('分析ターミナル','Analysis terminal')}</a><a href="{root}{locale}market-data/">{t('出典と制約','Sources and coverage')}</a></nav>
<section class="world-section" id="shift"><div class="section-title"><h2>{t('資金の急変と異常フロー', 'Flow changes and unusual activity')}</h2><span id="shift-date"></span></div><div id="shift-list" class="world-rank"></div>
<details class="atlas-range"><summary>{t('普段の4倍以上のお金が動いたファンド','Funds with at least four times their typical flows')}</summary><p class="caption">{t('直前20営業日のうち10日以上の観測があるファンドを比較。平常値は日次フローの絶対額の中央値です。', 'Includes funds with observations for at least 10 of the prior 20 sessions. Typical flow is the median daily absolute amount.')}</p><div id="anomaly-list" class="world-rank"></div></details></section>
{trends}
<section class="world-section" id="sectors"><div class="section-title"><h2>{t('産業・テーマへの資金集中','Capital by industry and theme')}</h2><span>{t('米国上場ETFの推定','U.S.-listed ETF estimates')}</span></div><div id="group-tabs" class="world-tabs" role="group" aria-label="{t('分類軸','Classification')}"></div><div id="group-map" class="market-grid"></div><p id="group-note" class="caption"></p></section>
<section class="world-section" id="home-price"><div class="section-title"><h2>{t('資金フローと価格','Flows and prices')}</h2><a href="{root}{locale}analysis/#flow-price-panel">{t('分析ターミナル','Analysis terminal')}</a></div>
<div id="flow-price-result" aria-live="polite"></div></section>
<section class="world-section" id="markets"><div class="section-title"><h2>{t('世界各国の資金フロー','Capital flows by market')}</h2><span id="market-coverage"></span></div>
<div class="world-tabs" id="market-tabs" role="group" aria-label="{t('データの種類','Data type')}"></div>
<p class="caption" id="market-scope">{shortcut}</p><div class="world-controls"><label>{t('国・地域・銘柄','Market or fund')} <input id="market-search" type="search"></label><label>{t('期間','Period')} <select id="market-period"></select></label><label id="market-direction-label">{t('方向','Direction')} <select id="market-direction"></select></label><label id="market-instrument-label">{t('ファンドの種類','Fund type')} <select id="market-instrument"></select></label></div><p id="market-counts" class="caption" role="status"></p><div class="global-map"><canvas id="geo-market" aria-hidden="true"></canvas><p class="caption">{t('円は統計の対象市場と金額の大きさを表します。','Circles mark the reporting market and the size of its figure.')} · <a href="https://www.naturalearthdata.com/about/terms-of-use/">Natural Earth</a></p></div><div id="market-grid" class="market-grid"></div><div id="market-detail" class="market-detail" aria-live="polite"></div><section id="market-compare" class="market-compare" hidden></section></section>
<section class="world-section" id="home-videos"><h2>{t('動画・履歴再生','Videos and replays')}</h2>
<div class="detail-links"><a href="{root}{locale}share/">{t('配信動画・共有素材','Videos and share assets')}</a><a href="{root}{locale}flows/">{t('資金フローレポート','Flow reports')}</a></div>
{rotation_site.media(ja,root) if board else ""}</section>
<details class="world-section world-glossary" id="archive-film"><summary>{t('ETFの過去データをアニメーションで見る','Replay historical ETF flows')}</summary>{preview}
<div class="film" id="world-film"><canvas id="flow-film" aria-hidden="true"></canvas>
<div class="film-direction"><div><span></span>{t('流出', 'Outflow')}</div><div><span></span>{t('流入', 'Inflow')}</div></div>
<div class="film-lists" id="film-lists"></div></div>
<div class="film-player"><div id="film-stages" role="group" aria-label="{t('場面', 'Scenes')}">{buttons}</div>
<div class="film-controls"><button type="button" id="film-play" aria-pressed="false">{t('再生', 'Play')}</button><label>{t('観測日', 'Observation')} <select id="film-date" disabled></select></label></div></div>
<div class="film-progress" aria-hidden="true"><span id="film-progress"></span></div><p class="caption">{cap}</p></details>
<section class="world-section" id="funds"><div class="section-title"><h2>{t('ファンド別の資金フロー','Capital flows by fund')}</h2><span id="fund-count"></span><a href="{root}{locale}funds/">{t('ファンド一覧で比較','Compare in the fund directory')}</a></div><div class="world-controls"><label>{t('銘柄コード・名称','Ticker or fund name')} <input id="fund-search" type="search" placeholder="SOXX"></label><label>{t('並べ替え','Sort')} <select id="fund-order"><option value="absolute">{t('金額の大きさ','Flow magnitude')}</option><option value="in">{t('流入順','Inflows')}</option><option value="out">{t('流出順','Outflows')}</option><option value="rate">{t('流入率順','Flow rate')}</option></select></label></div><div id="fund-list" class="world-rank"></div><button id="fund-more" type="button" hidden>{t('さらに表示','Show more')}</button><div id="fund-detail" class="market-detail" aria-live="polite"></div></section>
<section class="world-section" id="details"><div class="section-title"><h2>{t('詳細分析','Detailed analysis')}</h2></div><div class="detail-links">
<a href="{root}{'analysis/' if ja else 'en/analysis/'}"><b>{t('分析ターミナル','Analysis terminal')}</b><span>{t('時系列、価格、資金波及、統計を確認','Fund history, returns, equity exposure and validation')}</span></a>
<a href="{root}{'flows/' if ja else 'en/flows/'}"><b>{t('国・産業・ファンド別のレポート','Country, industry and fund reports')}</b><span>{t('観測履歴、比較、出典、埋め込み','History, comparisons, sources and charts')}</span></a>
<a href="{root}market-data/"><b>{t('公的統計とデータ定義','Official sources and data downloads')}</b><span>{shortcut}</span></a></div>
<details class="world-glossary"><summary>{t('用語の意味','Glossary')}</summary><dl>
<dt>{t('純流入','Net inflow')}</dt><dd>{t('流入合計から流出合計を引いた金額。','Inflows minus outflows.')}</dd>
<dt>{t('純設定・解約','Net subscriptions and redemptions')}</dt><dd>{t('ファンドの口数が設定で増え、解約で減る動きを金額に換算したもの。','The value of fund shares created minus shares redeemed.')}</dd>
<dt>{t('純資産総額（AUM）','Assets under management (AUM)')}</dt><dd>{t('ファンドの保有資産から負債を差し引いた総額。','The value of fund assets less liabilities.')}</dd>
<dt>{t('流入率','Flow rate')}</dt><dd>{t('ファンド規模に対する純流入額の割合。','Net inflow as a share of fund assets.')}</dd></dl></details></section>
<p id="world-state" class="caption" role="status"></p><noscript>{t('グラフの再生にはJavaScriptが必要です。', 'Enable JavaScript to play the interactive charts.')} <a href="{root}market-data/">{t('静的な市場統計を見る','Read the static market statistics')}</a></noscript></main>'''+footer(root,lang)
    metadata={'@context':'https://schema.org','@type':'WebSite','name':'GCFI','url':PRIMARY+path,'inLanguage':lang,'description':desc}
    search_title = ('世界の資金フロー・ETF資金流入ランキング | GCFI' if lang == 'ja'
                    else 'Global Capital Flows and ETF Fund Flow Rankings | GCFI')
    search_desc = ('世界のETF資金流入・流出、株式・債券・為替の公的統計と市場動向を、観測日と出典付きで確認。'
                   if lang == 'ja' else
                   'Explore global ETF inflows and outflows, equity, bond and currency market statistics with observation dates and sources.')
    metadata['description'] = search_desc
    metadata['alternateName'] = 'Global Capital Flow Intelligence'
    return html(lang,path,search_title,search_desc,body,alternate=('', 'en/'),image=image,meta=meta,interactive=True,structured=metadata,distribution=True)


def write_page(output, lang, path, title, desc, body, alternate, *, image=None, structured=None, distribution=False):
    root='../'*path.count('/')
    opposite=alternate[1 if lang=='ja' else 0]
    dist.document(output,Path(path),html(lang,path,title,desc,header(root,lang,root+opposite,path)+
                  f'<main class="world-main world-article">{body}</main>'+footer(root,lang),
                  alternate=alternate,image=image,structured=structured,distribution=distribution))


def money(value, currency='USD'):
    return '—' if value is None else f'{value:,.0f} {currency}'


def series_table(points, currency, lang, amount=None):
    ja=lang=='ja'
    rows=list(reversed(points[-15:]))
    scale=max((abs(r['value']) for r in rows if r['value'] is not None),default=1) or 1
    table=[]
    for row in rows:
        value=row['value']
        width=round(abs(value)/scale*100) if value is not None else 0
        klass='up' if value is not None and value>=0 else 'down'
        table.append(f'<tr><th scope="row">{row["observed_on"]}</th><td>{money(value,currency)}<div class="mini-track"><i class="{klass}" style="--width:{width}%"></i></div></td>'
                     f'<td>{h(row.get("published_on") or "—")}</td><td>{h(row["retrieved_at"] or "—")}</td></tr>')
    headings=(('観測日',amount or '純取引額','公表日','取得日時') if ja else
              ('Period end',amount or 'Net transactions','Published','Retrieved'))
    return '<div class="world-scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in headings)+'</tr></thead><tbody>'+''.join(table)+'</tbody></table></div>'


NAMES={'monthly':('月次','Monthly'),'annual':('年次','Annual'),'weekly':('週次','Weekly'), 'daily':('日次','Daily'),
       'quarterly':('四半期','Quarterly'), 'portfolio':('証券投資','Portfolio investment'),
       'portfolio_equity':('株式・ファンド持分','Portfolio equity'), 'portfolio_debt':('債券・債務証券','Portfolio debt'),
       'long_term_portfolio':('長期証券投資','Long-term securities'),
       'institutional_trades':('投資主体の純売買','Institutional net trades'), 'etf_subscriptions':('ETF純設定推定','Estimated ETF subscriptions'),
       'etf_issuance':('ETFの純発行','ETF net issuance'),'fund_issuance':('投資ファンドの純発行','Investment fund net issuance'),
       'etf_gross_issues':('ETFの総発行','ETF gross issuance'),'etf_redemptions':('ETFの解約','ETF redemptions'),
       'etf_outstanding':('ETF受益証券の残高','ETF shares outstanding value'),
       'etf_transactions':('ETFの金融取引','ETF financial transactions'),
       'etf_asset_transactions':('ETF部門の資産取引','ETF sector asset transactions'),
       'investor_turnover':('投資主体の売買額','Investor trading value'),
       'fund_asset_transactions':('ファンドの金融資産取引','Fund asset transactions'),
       'portfolio_partner':('相手国・地域別の証券投資','Portfolio investment by partner geography'),
       'portfolio_investor':('投資主体別の対外証券投資','Outbound portfolio investment by investor type'),
       'mmf_flow':('MMF純設定','MMF net subscriptions'),'mmf_assets':('MMF純資産','MMF net assets'),
       'inbound':('対内','Inbound'),'outbound':('対外','Outbound'),'net':('純取引','Net'),'balance':('残高','Balance')}
MARKET_NAMES={'US':('米国','United States'),'JP':('日本','Japan'),'CN':('中国','China'),'HK':('香港','Hong Kong'),
              'TW':('台湾','Taiwan'),'KR':('韓国','South Korea'),'IN':('インド','India'),'SG':('シンガポール','Singapore'),
              'GB':('英国','United Kingdom'),'DE':('ドイツ','Germany'),'FR':('フランス','France'),'CH':('スイス','Switzerland'),
              'CA':('カナダ','Canada'),'AU':('オーストラリア','Australia'),'BR':('ブラジル','Brazil'),'U2':('ユーロ圏','Euro area'),
              'AE':('アラブ首長国連邦','United Arab Emirates'),'SA':('サウジアラビア','Saudi Arabia'),'IL':('イスラエル','Israel'),
              'QA':('カタール','Qatar'),'IT':('イタリア','Italy'),'ES':('スペイン','Spain'),'NL':('オランダ','Netherlands'),
              'BE':('ベルギー','Belgium'),'AT':('オーストリア','Austria'),'PT':('ポルトガル','Portugal'),
              'FI':('フィンランド','Finland'),'GR':('ギリシャ','Greece'),'IE':('アイルランド','Ireland'),
              'AR':('アルゼンチン','Argentina'),'CL':('チリ','Chile'),'CO':('コロンビア','Colombia'),
              'CR':('コスタリカ','Costa Rica'),'CZ':('チェコ','Czechia'),'DK':('デンマーク','Denmark'),
              'EE':('エストニア','Estonia'),'HU':('ハンガリー','Hungary'),'ID':('インドネシア','Indonesia'),
              'IS':('アイスランド','Iceland'),'LT':('リトアニア','Lithuania'),'LU':('ルクセンブルク','Luxembourg'),
              'LV':('ラトビア','Latvia'),'MX':('メキシコ','Mexico'),'NO':('ノルウェー','Norway'),
              'NZ':('ニュージーランド','New Zealand'),'PL':('ポーランド','Poland'),'RU':('ロシア','Russia'),
              'SK':('スロバキア','Slovakia'),'SI':('スロベニア','Slovenia'),'SE':('スウェーデン','Sweden'),
              'TR':('トルコ','Türkiye'),'ZA':('南アフリカ','South Africa'),'KW':('クウェート','Kuwait'),
              'MY':('マレーシア','Malaysia'),'PH':('フィリピン','Philippines'),'TH':('タイ','Thailand')}


def official_pages(output, market_doc):
    entries = {}
    for feed in market_doc['feeds'].values():
        for row in feed['series']:
            if len([item for item in row['points'] if item['value'] is not None])>=3 and row['market'] in MARKET_NAMES:
                entries.setdefault(row['market'],[]).append((row,feed['status']))
    paths={}
    for lang in HOME:
        ja=lang=='ja'
        i=0 if ja else 1
        root='' if ja else 'en/'
        guides=[]
        for market, groups in sorted(entries.items()):
            name=MARKET_NAMES[market][i]
            sub=f'market-data/{market.lower()}/'
            path=root+sub
            title=f'{name}の資金フロー' if ja else f'{name} capital flows'
            scope=('観測範囲、対象期間、通貨の異なる統計を系列ごとに表示します。' if ja else
                   'The series cover different populations, periods and currencies. Each is shown separately.')
            body=[f'<h1>{title}</h1><p>{scope}</p>']
            for row,state in groups:
                labels=' · '.join([*(NAMES[k][i] for k in (row['kind'],row['frequency'],row['direction'])),
                                   *([MARKET_NAMES.get(row['counterparty'],(row['counterparty'],)*2)[i]] if row.get('counterparty') else []),
                                   *([row['name_ja'] if ja else row['name_en']] if row.get('name_en') else [])])
                newest=next(x for x in reversed(row['points']) if x['value'] is not None)
                provenance='出典 · 利用条件' if ja else 'Source · licence'
                archived='（保存済み）' if ja else ' (archived release)'
                flag=archived if state=='stale' or row.get('status')=='archived' else ''
                if row.get('method')=='three_official_months':
                    flag+='（公式月次3件の合計）' if ja else ' (sum of three official months)'
                prev=next((item for item in reversed(row['points']) if item['observed_on']<newest['observed_on']),None)
                delta=money(newest['value']-prev['value'],row['currency']) if prev and prev['value'] is not None else '—'
                amount=NAMES[row['kind']][i] if row['kind'] in independent_flows.ETF_KINDS else None
                body.append(f'<section><h2>{labels}{flag}</h2><p><strong>{money(newest["value"],row["currency"])}</strong> · {newest["observed_on"]} · '
                            f'{"前回差" if ja else "Change"} {delta}</p>{series_table(row["points"],row["currency"],lang,amount)}'
                            f'<p>{provenance} <a href="{h(newest["source_url"])}">{h(row["source"])}</a> · '
                            f'<a href="{h(row["terms"])}">{"利用条件" if ja else "Licence"}</a></p></section>')
            write_page(output,lang,path,title+' | GCFI',scope,''.join(body),(sub,'en/'+sub),
                       structured={'@context':'https://schema.org','@type':'Dataset','name':title,'description':scope,
                                   'url':PRIMARY+path,'isAccessibleForFree':True,'inLanguage':lang,
                                   'distribution':{'@type':'DataDownload','encodingFormat':'application/json',
                                                   'contentUrl':PRIMARY+world_markets.FILE}})
            paths[path]=None
            guides.append(f'<li><a href="./{market.lower()}/">{name}</a></li>')
        desc=('取引所・中央銀行・統計機関の公表値と、ETF純設定推定の区分。' if ja else
              'Exchange, central bank and statistical agency data, with ETF subscription estimates shown separately.')
        title='世界市場のデータと出典' if ja else 'Market data and sources'
        source_info=('主要項目：kind は測定対象、frequency は観測頻度、published_on は公表日、retrieved_at は取得日時。空欄は未確認です。'
                     if ja else 'Fields: kind identifies the measurement, frequency the observation interval, published_on the release date, and retrieved_at the retrieval time. Null means unavailable.')
        write_page(output,lang,root+'market-data/',title+' | GCFI',desc,
                   f'<h1>{title}</h1><p>{desc}</p><p>{source_info}</p><a href="{PRIMARY+world_markets.FILE}">JSON · {world_markets.FILE}</a>'
                   +'<ul class="market-directory">'+''.join(guides)+'</ul>',('market-data/','en/market-data/'))
        paths[root+'market-data/']=None
    return paths


def topic_name(entry):
    if entry['ticker']:
        return entry['ticker'] + ' · ' + (entry.get('formal_name') or entry['ticker'])
    return {'world':'U.S.-listed ETF flows','country/us':'United States','country/japan':'Japan','country/china':'China',
            'country/india':'India','industry/health':'Health care','industry/technology':'Technology',
            'industry/industrials':'Industrials','industry/financials':'Financials','industry/real-estate':'Real estate',
            'industry/utilities':'Utilities','subsector/medical-devices':'Medical devices',
            'subsector/long-treasury':'Long-term U.S. Treasuries','theme/ai':'Artificial intelligence',
            'theme/ai-infra':'AI infrastructure'}.get(entry['id'],entry['id'].split('/')[-1].replace('-',' ').title())


def english_topics(output, etfs, catalogue):
    records = [{**entry,'formal_name':etfs['labels'].get(entry['ticker'],{}).get('name')} for entry in catalogue['pages']]
    directory='<ul class="market-directory">'+''.join(f'<li><a href="{PRIMARY+"en/"+entry["path"]}">{h(topic_name(entry))}</a></li>'
                                                         for entry in records if entry['id']!='world')+'</ul>'
    routes={}
    for entry in records:
        path=entry['path']
        mirror='en/'+path
        topic=topic_name(entry)
        scope='Estimates of net subscriptions and redemptions for U.S.-listed ETFs, classified by investment exposure.'
        data=json.loads((output/entry['json']).read_bytes())
        latest=data['latest']
        headline=f'{latest["observed_on"]}: {money(latest["usd"])} across {latest["sample"]:,} funds.'
        points=[{'observed_on':r['observed_on'],'value':r['usd'],'published_on':r.get('published_at'),
                 'retrieved_at':r.get('retrieved_at')} for r in data['history']]
        prior=data.get('comparison') or {}
        comparison=(f'<p>Change since {h(prior["observed_on"])}: {money(prior["change_usd"])} '
                    f'across {prior["sample"]:,} matched funds.</p>' if prior.get('observed_on') else '')
        iframe=f'<iframe title="Fund-flow chart" loading="lazy" src="{PRIMARY}embed/{entry["id"]}/chart/"></iframe>'
        embed=f'<details><summary>Embed this chart</summary><code>{h(iframe)}</code></details>'
        share=f'{PRIMARY+mirror}?utm_source=share&amp;utm_medium=referral&amp;utm_campaign=capital_flows'
        body=(f'<h1>{h(topic)}</h1><p>{scope}</p><p><strong>{headline}</strong></p>{comparison}'
              f'{series_table(points,"USD","en")}<p>Source <a href="{dist.SOURCES["source"]}">ETFIQ</a> · '
              f'<a href="{dist.SOURCES["license"]}">Licence</a> · <a href="{PRIMARY+entry["json"]}">JSON</a> · '
              f'<a href="{share}">Shareable URL</a></p><div class="detail-links">'
              f'<button type="button" data-save="{h(entry["id"])}">Add to watchlist</button>'
              f'<button type="button" data-share="{share}" data-title="{h(topic)}">Share</button></div>'
              f'<p data-feedback role="status"></p>{embed}'+(directory if entry['id']=='world' else ''))
        dataset = {'@context':'https://schema.org','@type':'Dataset','name':topic,'description':scope,
                   'url':PRIMARY+mirror,'inLanguage':'en','isAccessibleForFree':True,
                   'distribution':{'@type':'DataDownload','contentUrl':PRIMARY+entry['json'],'encodingFormat':'application/json'}}
        write_page(output,'en',mirror,('U.S.-listed ETF Fund Flows' if entry['id']=='world' else topic+' ETF Fund Flows')+' | GCFI',topic+': '+headline+' '+scope,body,(path,mirror),image=entry['image'],structured=dataset,distribution=True)
        original=output/path/'index.html'
        text=original.read_text(encoding='utf-8')
        dist.write(original,text.replace('</head>',alternates(path,mirror)+'</head>',1))
        routes[mirror]=latest['retrieved_at']
    return routes


def english_watch(output):
    body=('<h1>Watchlist and updates</h1><p>Save a fund, theme or market from the research pages. Your preferences belong to this browser.</p>'
          '<button type="button" data-check>Check for updates</button><p data-watch-status role="status"></p><ul data-watch></ul>')
    write_page(output,'en','en/watch/','Watchlist and updates | GCFI','Save funds, industries or other coverage.',
               body,('watch/','en/watch/'),distribution=True)
    path=output/'en/watch/index.html'
    dist.write(path,path.read_text().replace('</head>','<meta name="robots" content="noindex,follow"></head>'))


def analytical_pages(output):
    for lang in HOME:
        en=lang=='en'
        title='Analysis terminal' if en else '分析ターミナル'
        path='en/analysis/' if en else 'analysis/'
        root='../'*path.count('/')
        desc=('Explore ETF flows, fund returns, and estimated stock exposure.' if en else 'ETF、価格指数と株式への推定配分を比較できます。')
        legacy='Advanced legacy tools (Japanese)' if en else '高度な分析・統計検証'
        body=f'''<h1>{title}</h1><p>{desc}</p>
<section id="flow-price-panel"><h2>{'Fund flows and returns' if en else '資金フローと価格の4象限'}</h2><div id="flow-price-result" aria-live="polite"></div></section>
<section><h2>{'Fund history and returns' if en else 'ファンドのフロー履歴と価格指数'}</h2>
<div class="world-controls"><label>{'Ticker' if en else '銘柄コード'} <input id="analysis-ticker" type="search" value="SOXX"></label><button type="button" id="analysis-go">{'Show fund' if en else '表示'}</button></div><div id="analysis-result" class="market-detail" aria-live="polite"></div></section>
<section id="stocks"><h2>{'Estimated stock exposure' if en else '個別株への推定配分'}</h2><div id="analysis-equity" class="world-rank"></div></section>
<section><h2>{'Pattern research and independent validation' if en else 'パターン研究・独立検証'}</h2><div id="analysis-research" class="research"></div></section>
<p><a href="{root}analysis.html#detail-analysis">{legacy}</a></p><p id="world-state" role="status"></p>'''
        dist.document(output,Path(path),html(lang,path,title+' | GCFI',desc,header(root,lang,root+('analysis/' if en else 'en/analysis/'),path)+
            f'<main class="world-main world-article">{body}</main>'+footer(root,lang),alternate=('analysis/','en/analysis/'),interactive=True))


def directory_page(output,lang):
    ja=lang=='ja'
    routes=(terminal_site.ROUTE,'en/'+terminal_site.ROUTE)
    target=routes[0 if ja else 1]
    root='../'*target.count('/')
    title='ファンド一覧' if ja else 'Fund directory'
    desc='収録済みETFのフロー、純資産、価格を検索・比較。' if ja else 'Search and compare fund flows, net assets and ETF price data.'
    page=header(root,lang,root+routes[1 if ja else 0],target)
    page+=f'<main class="world-main terminal-directory">{terminal_site.directory(ja)}</main>'+footer(root,lang)
    dist.document(output,Path(target),html(lang,target,title+' | GCFI',desc,page,alternate=routes,
                                           interactive=True,modules=('fund-directory.mjs',)))
    return target


def english_share(output):
    social=json.loads((output/'social.json').read_bytes())
    catalogue=json.loads((output/'discovery.json').read_bytes())
    row=catalogue['pages'][0]['latest']
    day=social['observed_on']
    posts={key:(f'{day} | U.S.-listed ETFs: {money(row["usd"])} in estimated net subscriptions across {row["sample"]:,} funds. '
                'Source: ETFIQ. Explore global capital flows for free.\n'+PRIMARY+
                f'en/?utm_source={key}&utm_medium=social&utm_campaign=capital_flows') for key in social['posts']}
    social['posts_en']=posts
    dist.write_json(output/'social.json',social)
    cards=''.join(f'<section><h2>{h(key)}</h2><textarea rows="4" readonly aria-label="{h(key)}">{h(value)}</textarea></section>' for key,value in posts.items())
    media=''.join(f'<li><a href="../../{item["path"]}" download>{h(key)} MP4</a> · {item["seconds"]} sec · Japanese audio · '
                  f'<a href="../../media/{h(key)}.en.vtt" download>English captions</a></li>'
                  for key,item in social['videos'].items())
    body=(f'<h1>Share the latest capital flows</h1><p>Observation {day}. Source '
          f'<a href="{dist.SOURCES["source"]}">ETFIQ</a>.</p><p><a href="../../{social["image"]}" download>Download share image</a></p>'
          f'<ul>{media}</ul>{cards}')
    write_page(output,'en','en/share/','Share capital flows | GCFI','Daily social posts, graphics and video.',body,('share/','en/share/'),image=social['image'])


def canonicalize(output):
    for file in output.rglob('index.html'):
        text=file.read_text(encoding='utf-8')
        new=re.sub(r'(<link rel="canonical" href="|<meta property="og:url" content=")'+re.escape(dist.PUBLIC),
                   lambda match:match.group(1)+PRIMARY,text)
        if text!=new:
            file.write_text(new,encoding='utf-8')


def english_feeds(output, overview):
    rss=xml.Element('rss',version='2.0')
    channel=xml.SubElement(rss,'channel')
    atom=xml.Element('feed',xmlns=dist.ATOM)
    base=PRIMARY+'en/'
    for name,value in [('title','GCFI capital flows'),('link',base),('description',HOME['en'][1]),('language','en')]:
        xml.SubElement(channel,name).text=value
    xml.SubElement(atom,'title').text='GCFI capital flows'
    xml.SubElement(atom,'id').text=base+'atom.xml'
    xml.SubElement(atom,'updated').text=overview[-1]['retrieved_at']
    xml.SubElement(atom,'link',href=base+'atom.xml',rel='self')
    xml.SubElement(xml.SubElement(atom,'author'),'name').text='GCFI'
    for edition in reversed(overview[-12:]):
        observation=edition['date']
        url=base+'flows/?utm_source=en_feed&utm_medium=feed#edition-'+observation
        key=base+'flows/?observation='+observation
        title=f'{observation} U.S.-listed ETF flows'
        description=f'{money(edition["net"])} in estimated net subscriptions across {edition["sample"]:,} funds. Source: ETFIQ.'
        item=xml.SubElement(channel,'item')
        for tag,value in [('title',title),('link',url),('description',description)]:
            xml.SubElement(item,tag).text=value
        xml.SubElement(item,'guid',isPermaLink='false').text=key
        if edition.get('published_at'):
            xml.SubElement(item,'pubDate').text=format_datetime(datetime.fromisoformat(edition['published_at']))
        entry=xml.SubElement(atom,'entry')
        for tag,value in [('title',title),('id',key),('updated',edition['retrieved_at']),('summary',description)]:
            xml.SubElement(entry,tag).text=value
        xml.SubElement(entry,'link',href=url)
    for name,node in [('feed',rss),('atom',atom)]:
        (output/'en'/f'{name}.xml').write_bytes(xml.tostring(node,encoding='utf-8',xml_declaration=True))


def export(output, etfs, markets):
    overview,funds=world_markets.frames(etfs)
    if not overview:
        raise ValueError('No observed ETF session for the home page')
    dist.write_json(output/'world-briefing.json',{'schema':1,'status':etfs['source_state'],'sessions':overview})
    dist.write_json(output/'world-funds.json',{'as_of':overview[-1]['date'],'rows':funds})
    fund_directory.export(output,etfs,markets)
    prices=json.loads((output/fund_directory.PRICES).read_bytes())
    health_path=output/FRESHNESS
    health=json.loads(health_path.read_bytes()) if health_path.exists() else None
    priority_path=output/'priority-etf.json'
    priority=json.loads(priority_path.read_bytes()) if priority_path.exists() else {}
    taiwan=json.loads((output/'taiwan-market.json').read_bytes())
    independent=independent_flows.document(etfs,priority,markets,taiwan)
    dist.write_json(output/independent_flows.FILE, independent)
    original=(output/'index.html').read_text(encoding='utf-8')
    meta=''.join(re.findall(r'<meta name="(?:google-site-verification|msvalidate\.01)" content="[^"<>]+">',original))
    original=re.sub(r'<link rel="canonical" href="[^"<>]+">','<meta name="robots" content="noindex,follow">',original,count=1)
    dist.write(output/'analysis.html',original)
    catalogue=json.loads((output/'discovery.json').read_bytes())
    board=rotation.document(etfs,markets)
    board['leaders']=overview[-1]['leaders']
    replay={f['key']:f.pop('history') for f in (*board['regional'],*board['assets']) if f.get('history')}
    dist.write_json(output/rotation.REPLAY,replay)
    dist.write_json(output/rotation.FILE,board)
    new_routes={}
    for lang,path in [('ja',''),('en','en/')]:
        dist.document(output,Path(path),home(lang,path,overview,catalogue['pages'][0]['image'],meta if lang=='ja' else '',board,
                                           prices=prices,status=etfs['source_state'],health=health,priority=priority))
        new_routes[directory_page(output,lang)]=overview[-1]['retrieved_at']
        independent_route=path+independent_flows.ROUTE
        title='ETFの独自フローと公的統計' if lang=='ja' else 'Independent ETF flows and official statistics'
        source_body=independent_flows.body(independent,lang,MARKET_NAMES,ecb_terms=world_markets.ECB_TERMS,
                                          fed_terms=world_markets.FED_ETF_TERMS)
        write_page(output,lang,independent_route,title+' | GCFI',title,source_body,
                   (independent_flows.ROUTE,'en/'+independent_flows.ROUTE))
        new_routes[independent_route]=None
        for kind,(route,ja,en) in rotation_site.ROUTES.items():
            target=path+route
            title=ja if lang=='ja' else en
            root='../'*target.count('/')
            source=root+path+'market-data/'
            write_page(output,lang,target,title+' | GCFI',title,rotation_site.panel(kind,source,lang=='ja'),(route,'en/'+route))
            new_routes[target]=None
    analytical_pages(output)
    routes=official_pages(output,markets) | english_topics(output,etfs,catalogue) | new_routes
    english_feeds(output,overview)
    english_watch(output)
    for entry in catalogue['pages']:
        formal=etfs['labels'].get(entry['ticker'],{}).get('name')
        entry['name_en']=topic_name({**entry,'formal_name':formal})
    dist.write_json(output/'discovery.json',catalogue)
    legacy=output/'english-dashboard.html'
    if legacy.exists():
        content=legacy.read_text(encoding='utf-8')
        dist.write(legacy,content.replace('</head>', '<meta name="robots" content="noindex,follow"></head>',1))
    routes |= {'en/':overview[-1]['retrieved_at'],'analysis/':None,'en/analysis/':None,'en/share/':None}
    english_share(output)
    sitemap=xml.parse(output/'sitemap.xml')
    for node in sitemap.getroot():
        location=node.find(f'{{{dist.SITEMAP}}}loc')
        location.text=location.text.replace(dist.PUBLIC,PRIMARY,1)
    for route,value in sorted(routes.items()):
        node=xml.SubElement(sitemap.getroot(),f'{{{dist.SITEMAP}}}url')
        xml.SubElement(node,f'{{{dist.SITEMAP}}}loc').text=PRIMARY+route
        if value:
            xml.SubElement(node,f'{{{dist.SITEMAP}}}lastmod').text=value
    xml.register_namespace('',dist.SITEMAP)
    sitemap.write(output/'world-sitemap.xml',encoding='utf-8',xml_declaration=True)
    dist.write(output/'robots.txt',f'User-agent: *\nAllow: /\nSitemap: {PRIMARY}world-sitemap.xml\n')
    guide=(output/'llms.txt').read_text(encoding='utf-8').replace(dist.PUBLIC,PRIMARY)
    dist.write(output/'llms.txt',guide+f'\n- [Official international flows]({PRIMARY+world_markets.FILE}): compare observations within the same measure, direction and frequency.\n'
               f'- [Bilingual market sources and definitions]({PRIMARY}en/market-data/).\n'
               f'- [ETF flow and return relationships]({PRIMARY}flow-price.json): matched daily observations and descriptive historical cases.\n')
    canonicalize(output)


def verify(output):
    markets=json.loads((output/world_markets.FILE).read_bytes())
    briefing=json.loads((output/'world-briefing.json').read_bytes())
    funds=json.loads((output/'world-funds.json').read_bytes())
    fund_directory.verify(json.loads((output/fund_directory.FILE).read_bytes()),
                          json.loads((output/fund_directory.PRICES).read_bytes()),
                          json.loads((output/'etf-open.json').read_bytes()),json.loads((output/'taiwan-market.json').read_bytes()))
    independent=json.loads((output/independent_flows.FILE).read_bytes())
    expected_independent=independent_flows.document(json.loads((output/'etf-open.json').read_bytes()),
        json.loads((output/'priority-etf.json').read_bytes()),markets,json.loads((output/'taiwan-market.json').read_bytes()))
    if independent!=expected_independent:
        raise ValueError('Independent ETF observations do not reconcile to the published inputs')
    for prefix,lang in (('','ja'),('en/','en')):
        page=(output/prefix/independent_flows.ROUTE/'index.html').read_text()
        if f'<html lang="{lang}">' not in page or 'id="independent-flows"' not in page:
            raise ValueError('Missing bilingual independent ETF flows')
    index=json.loads((output/'discovery.json').read_bytes())
    if markets['schema']!='gcfi-world-markets-v1' or len(markets['markets'])!=len(set(markets['markets'])):
        raise ValueError('Invalid world market catalogue')
    editions=briefing['sessions']
    if (not editions or sorted({x['date'] for x in editions})!=[x['date'] for x in editions]
            or editions[-1]['date']!=funds['as_of'] or funds['as_of']!=index['observed_on']
            or len(funds['rows'])!=editions[-1]['sample']):
        raise ValueError('World ETF briefing disagrees with published observation')
    for feed in markets['feeds'].values():
        keys=set()
        for row in feed['series']:
            key=tuple(row.get(k) for k in ('market','kind','frequency','direction','instrument','counterparty','source'))
            if key in keys or not row['terms'].startswith('https://'):
                raise ValueError('Duplicate or unlicensed world market series')
            keys.add(key)
            timeline=[point['observed_on'] for point in row['points']]
            if timeline!=sorted(set(timeline)):
                raise ValueError('Duplicate or out-of-order world market observation')
            if any(not point['source_url'].startswith('https://') or date.fromisoformat(point['observed_on'])>date.today() for point in row['points']):
                raise ValueError('World market observation has invalid provenance')
    for route,lang in [('', 'ja'),('en/','en')]:
        page=(output/route/'index.html').read_text(encoding='utf-8')
        sections=[page.find(f'id="{name}"') for name in HOME_ORDER]
        if (f'<html lang="{lang}">' not in page or f'href="{PRIMARY+route}"' not in page or 'flow-film' not in page
                or sections[0]<0 or sections!=sorted(set(sections))):
            raise ValueError('Bilingual world market home is incomplete')
        if 'id="terminal-pulse"' not in page or 'id="fund-directory"' not in (output/route/'funds/index.html').read_text():
            raise ValueError('Bilingual fund dashboard is incomplete')
    relation=json.loads((output/'flow-price.json').read_bytes())
    rotation_board=json.loads((output/rotation.FILE).read_bytes())
    rotation.verify(rotation_board,funds['as_of'],json.loads((output/rotation.REPLAY).read_bytes()))
    if relation['as_of']!=funds['as_of'] or any(
        points['latest']!=points['points'][-1]['date'] or points['matched']<len(points['points'])
        for points in relation['series'].values()
    ):
        raise ValueError('Flow and return observations disagree with the published edition')
