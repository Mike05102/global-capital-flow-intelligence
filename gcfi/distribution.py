"""Static, attributable ETF briefing pages and public feeds."""
import argparse
from datetime import datetime
from email.utils import format_datetime
from html import escape as h
import json
from math import fsum
import os
from pathlib import Path
import re
from urllib.parse import urlencode
import xml.etree.ElementTree as xml

from gcfi.etf_source import CREDIT
from gcfi.flow_dashboard import valid_flow
from gcfi.names import fund_label

PUBLIC = 'https://mike05102.github.io/global-capital-flow-intelligence/'
SEARCH_ORIGIN = 'https://global-capital-flow-intelligence.pages.dev/'
GOOGLE_VERIFICATION_FILE = 'google220f539104775fea.html'
GOOGLE_VERIFICATION_TEXT = f'google-site-verification: {GOOGLE_VERIFICATION_FILE}'
DESCRIPTION = '米国上場ETFの資金フローを日本語で確認。国・産業・投資テーマの比較と、対象日・出典付きのファンド別推定値を無料で提供します。'
METHOD = ('ETFIQ が発行済み口数の変化と基準価額などから推定した日次の純設定・解約額をGCFIが集計。'
          'プラスは設定超、マイナスは解約超。未公表、保留、複数営業日にまたがる観測を除外します。')
SCOPE = '対象は収録済みの米国上場ETFです。国や産業の集計はETFの投資先による分類です。'
SOURCES = {'publisher': 'ETFIQ', 'source': CREDIT['page'], 'license': CREDIT['license'], 'method': CREDIT['method']}
DIMENSIONS = {
    'country': ('国', 'country_ja', {'us':'米国','japan':'日本','china':'中国','india':'インド'}),
    'industry': ('産業', 'sector_ja', {'technology':'情報技術','health':'医療','financials':'金融','energy':'エネルギー',
                                    'industrials':'資本財','real-estate':'不動産','utilities':'公益'}),
    'subsector': ('サブセクター', 'segment_ja', {'semiconductors':'半導体','medical-devices':'医療機器',
                   'banks':'銀行','biotechnology':'バイオテクノロジー','long-treasury':'長期国債'}),
    'theme': ('投資テーマ', 'theme', {'ai':'人工知能','ai-infra':'AIインフラ','defense':'防衛','robotics':'ロボット',
                                      'gold':'金','nuclear':'原子力','space':'宇宙','clean-energy':'クリーンエネルギー'}),
}
FUNDS = ('SPY','VOO','QQQ','VTI','IWM','EWJ','MCHI','EWT','INDA','SOXX','SMH','AIQ',
         'BOTZ','IHI','XLF','XLE','ITA','TLT','AGG','GLD','SLV','IBIT','FBTC','ETHA')
WIDGETS = {'chart':'時系列グラフ', 'ranking':'ファンドランキング', 'heatmap':'日付別ヒートマップ'}
ATOM = 'http://www.w3.org/2005/Atom'
SITEMAP = 'http://www.sitemaps.org/schemas/sitemap/0.9'


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def write_json(path, value):
    write(path, json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')))


def document(output, path, text):
    write(output / path / 'index.html', text)


def json_ld(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')


def money(value):
    if value is None:
        return '—'
    sign = '＋' if value > 0 else '−' if value < 0 else ''
    size = abs(value)
    unit, scale = ('億米ドル', 100_000_000) if size >= 100_000_000 else (
        ('万米ドル', 10_000) if size >= 10_000 else ('米ドル', 1))
    return f'{sign}{size/scale:,.2f}'.rstrip('0').rstrip('.') + unit


def histories(etfs):
    return [
        (session, {ticker: value for ticker, record in session['funds'].items()
                   if (value := valid_flow(record)) is not None})
        for session in etfs['sessions']
    ]


def ranks(amounts, labels, count=5):
    return {side: [{'ticker': code, 'name': fund_label(code, labels), 'usd': value}
                   for code, value in sorted(amounts.items(), key=lambda entry: (-sign*entry[1], entry[0]))
                   if value*sign > 0][:count]
            for side, sign in (('in', 1), ('out', -1))}


def compile_catalog(etfs):
    if etfs['credit'] != CREDIT:
        raise ValueError('Discovery requires ETFIQ-computed, licensed data')
    editions = histories(etfs)
    labels = etfs['labels']
    if not editions or not editions[-1][1]:
        return []
    latest = editions[-1][0]
    topics = [('world', 'ETF全体', '全体', None, None, '米国上場ETF全体')]
    for dim, (title, field, options) in DIMENSIONS.items():
        topics.extend((f'{dim}/{slug}', name, title, field, slug if dim=='theme' else name, name)
                      for slug, name in options.items())
    topics.extend((f'fund/{code.lower()}', fund_label(code, labels), 'ファンド', 'ticker', code,
                   labels[code]['name']) for code in FUNDS if code in labels)
    result = []
    for ident, name, kind, field, match, formal_name in topics:
        members = {ticker for ticker, lab in labels.items()
                   if field is None or (ticker if field=='ticker' else lab.get(field)) == match}
        series = []
        matches = []
        for edition, values in editions:
            observed = {ticker: values[ticker] for ticker in sorted(members & values.keys())}
            series.append({'observed_on': edition['date'], 'sample': len(observed),
                           'usd': fsum(observed.values()) if observed else None,
                           'first_seen_at': edition.get('first_seen'),
                           'retrieved_at': edition['retrieved_at'], 'published_at': edition.get('published_at'),
                           'source_url': edition['source']})
            matches.append(observed)
        threshold = 1 if field == 'ticker' else 3
        qualified = [i for i,point in enumerate(series) if point['sample']>=threshold]
        if len(qualified)<3:
            continue
        current, previous = qualified[-1],qualified[-2]
        latest_values, previous_values = matches[current],matches[previous]
        shared = sorted(latest_values.keys() & previous_values.keys())
        comparison = {'observed_on': series[previous]['observed_on'], 'sample': len(shared),
                      'change_usd': fsum(latest_values[code]-previous_values[code]
                                         for code in shared) if shared else None}
        result.append({'id':ident, 'name':name, 'formal_name':formal_name, 'dimension':kind,
                       'classification':match, 'ticker':match if field=='ticker' else None,
                       'latest':series[current], 'site_observed_on':latest['date'], 'history':series, 'comparison':comparison,
                       'ranks':ranks(latest_values, labels) if field!='ticker' else {},
                       'source_state':etfs.get('source_state'), 'status':'estimated',
                       'currency':'USD', 'attribution':SOURCES, 'cover_universe':len(members),
                       'source_scope':SCOPE, 'calculation':METHOD})
    return result


def data_path(ident):
    return 'flows/data/' + ident.replace('/', '-') + '.json'


def landing(ident):
    return 'flows/' if ident=='world' else 'flows/' + ident + '/'


def title_of(row):
    if row['id']=='world':
        return '米国上場ETFの資金フロー'
    return row['name'] + 'のETF資金フロー' if not row['ticker'] else f"{row['name']}（{row['ticker']}）のETF資金フロー"


def summary(row):
    value = row['latest']
    return (f'{value["observed_on"]}の純設定推定は{money(value["usd"])}。'
            f'{value["sample"]:,}本の米国上場ETFを集計。')


def core_head(base, title, description, path, image=None, structured=None, indexable=True):
    url = base + path
    tags = {
        'og:type':'website', 'og:site_name':'GCFI', 'og:locale':'ja_JP', 'og:title':title,
        'og:url':url, 'og:description':description, 'twitter:card':'summary_large_image' if image else 'summary',
        'twitter:title':title, 'twitter:description':description,
    }
    if image:
        tags.update({'og:image':base+image,'og:image:alt':title,'og:image:width':'1200','og:image:height':'630',
                     'twitter:image':base+image})
    root = '../' * path.count('/') or './'
    head = (f'<meta name="description" content="{h(description)}"><link rel="canonical" href="{h(url)}">'
            f'<link rel="alternate" type="application/rss+xml" title="GCFI 資金フロー RSS" href="{root}feed.xml">'
            f'<link rel="alternate" type="application/atom+xml" title="GCFI 資金フロー Atom" href="{root}atom.xml">'
            f'<link rel="manifest" href="{root}app.webmanifest"><link rel="apple-touch-icon" href="{root}icons/app-192.png">'
            f'<link rel="icon" type="image/png" sizes="192x192" href="{root}icons/app-192.png">')
    head += ''.join(f'<meta {"property" if name.startswith("og:") else "name"}="{name}" content="{h(value)}">'
                    for name,value in tags.items())
    if not indexable:
        head += '<meta name="robots" content="noindex,follow">'
    if structured:
        head += f'<script type="application/ld+json">{json_ld(structured)}</script>'
    return head


def page(base, path, title, description, body, *, image=None, structured=None, indexable=True,
         embed=False, route=''):
    head = core_head(base, title, description, path, image, structured, indexable)
    header = (f'<header class="distribution-nav"><a class="brand" href="{base}">GCFI</a><nav aria-label="案内">'
              f'<a href="{base}flows/">資金フロー</a><a href="{base}watch/">お気に入り</a>'
              f'<a href="{base}share/">更新・共有</a></nav></header>') if not embed else ''
    footer = '' if embed else (f'<footer class="distribution-footer"><a href="{base}data-guide/">データ定義と出典</a>'
                               f'<a href="{base}feed.xml">RSS</a><a href="{base}atom.xml">Atom</a></footer>')
    root = '../' * path.count('/') or './'
    script = '' if embed else f'<script type="module" src="{root}distribution.mjs"></script>'
    rendered = (header+f'<main class="distribution{" widget" if embed else ""}">{body}</main>'+footer)
    rendered = rendered.replace(f'href="{base}',f'href="{root}')
    return (f'<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="dark"><title>{h(title)}</title>{head}'
            f'<link rel="stylesheet" href="{root}style.css"><link rel="stylesheet" href="{root}distribution.css">'
            f'{script}</head><body data-distribution="{h(route)}">{rendered}</body></html>')


def attribution(row, base, embedded=False):
    point = row['latest']
    embed_campaign = '?utm_source=embed&amp;utm_medium=referral&amp;utm_campaign=etf_flows'
    return (f'<p class="note">観測日 <time datetime="{point["observed_on"]}">{point["observed_on"]}</time>'
            f' · 算出 <a href="{h(point["source_url"])}">ETFIQ</a>'
            f' · <a href="{CREDIT["license"]}">利用条件</a>'
            + (f' · <a href="{base}{landing(row["id"])}{embed_campaign}" target="_blank" rel="noopener">Powered by GCFI</a>'
                if embedded else f' · <a href="{base}data-guide/">データ定義</a>') + '</p>')


def ranking(row, base, fund_links):
    groups = []
    for side, title in [('in','純設定上位'), ('out','純解約上位')]:
        lines = []
        for item in row['ranks'][side]:
            code = item['ticker']
            name = h(item['name'])
            if code in fund_links:
                name = f'<a href="{base}{fund_links[code]}">{name}</a>'
            lines.append(f'<li><span>{name}</span><strong class="{"positive" if side=="in" else "negative"}">'
                         f'{money(item["usd"])}</strong></li>')
        groups.append(f'<div><h3>{title}</h3><ul class="distribution-ranks">{"".join(lines) or "<li>該当なし</li>"}</ul></div>')
    return '<div class="distribution-columns">'+''.join(groups)+'</div>'


def trend(row):
    points = row['history'][-12:]
    largest = max(1, *(abs(point['usd'] or 0) for point in points))
    items = []
    for point in reversed(points):
        day, value = point['observed_on'], point['usd']
        color = 'positive' if value is not None and value >= 0 else 'negative'
        items.append(f'<tr><th scope="row"><time datetime="{day}">{day}</time></th><td>{point["sample"]:,}本</td>'
                     f'<td class="{color}">{money(value)}</td><td aria-hidden="true">'
                     + (f'<meter min="0" max="{largest}" value="{abs(value)}"></meter>' if value is not None else '')
                     + '</td></tr>')
    return ('<div class="table-scroll"><table class="distribution-trend"><thead><tr><th scope="col">観測日</th>'
            '<th scope="col">集計数</th><th scope="col">推定純設定額</th><th scope="col">金額の大きさ</th>'
            f'</tr></thead><tbody>{"".join(items)}</tbody></table></div>')


def heatmap(row):
    last = row['history'][-12:]
    max_value = max(1, *(abs(point['usd'] or 0) for point in last))
    tiles = []
    for point in last:
        value = point['usd']
        level = min(4, int(4*abs(value or 0)/max_value)+1) if value else 0
        tone = 'in' if value is not None and value > 0 else 'out' if value is not None and value < 0 else 'zero'
        tiles.append(f'<li class="heat-{tone}-{level}"><time datetime="{point["observed_on"]}">'
                     f'{point["observed_on"][5:]}</time><b>{money(value)}</b><small>{point["sample"]:,}本</small></li>')
    return '<ul class="distribution-heat">' + ''.join(tiles) + '</ul>'


def dataset(row, base, url):
    latest = row['latest']
    prior = row['history'][0]
    return {'@context':'https://schema.org','@type':'Dataset','name':title_of(row),'description':summary(row),
            'url':url,'dateModified':latest['retrieved_at'], 'inLanguage':'ja',
            'temporalCoverage':prior['observed_on']+'/'+latest['observed_on'],
            'license':CREDIT['license'],'citation':[CREDIT['page'], latest['source_url']],
            'creator':{'@type':'Organization','name':'GCFI','url':base},
            'measurementTechnique':METHOD, 'variableMeasured':{'@type':'PropertyValue','name':'推定純設定額','unitText':'USD'},
            'distribution':{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':base+data_path(row['id'])}}


def card_images(output, row):
    from PIL import Image, ImageDraw, ImageFont

    path = 'flows/share/' + row['id'].replace('/', '-') + '.jpg'
    target = output / path
    target.parent.mkdir(parents=True,exist_ok=True)
    canvas = Image.new('RGB',(1200,630),'#091526')
    draw = ImageDraw.Draw(canvas)
    for x in range(40,1200,80):
        draw.line((x,0,x,630),fill='#132338')
    for y in range(40,630,80):
        draw.line((0,y,1200,y),fill='#132338')
    draw.rounded_rectangle((49,55,1151,571), radius=24,fill='#0d1b2d',outline='#294258',width=2)
    draw.rectangle((85,100,112,104), fill='#52e1cf')
    files = Path('/usr/share/fonts/opentype/noto')
    def label(y, value, size, color, weight='Regular'):
        font = ImageFont.truetype(files/f'NotoSansCJK-{weight}.ttc',size)
        while draw.textlength(value,font=font)>1014 and size>19:
            size -= 2
            font = ImageFont.truetype(files/f'NotoSansCJK-{weight}.ttc',size)
        draw.text((85,y),value,font=font,fill=color)
    label(112,'GCFI  /  ETF資金フロー',26,'#5ae4d4','Bold')
    label(173,row['name'],53,'#eef5ff','Bold')
    label(271,money(row['latest']['usd']),79,'#66e9cb' if row['latest']['usd']>=0 else '#ffa0a9','Bold')
    label(405,f'観測日 {row["latest"]["observed_on"]}   ·   推定純設定額   ·   {row["latest"]["sample"]:,}本',27,'#c3d1e5')
    label(497,'出典 ETFIQ   /   etfiq.com/flows   ·   集計 GCFI',23,'#a9bed4')
    canvas.save(target,quality=84,optimize=True)
    return path


def topic_content(row, base, fund_links, feed_content):
    point = row['latest']
    previous = row['comparison']
    ident = row['id']
    url = base+landing(ident)
    share = base+landing(ident)+'?utm_source=share&utm_medium=referral&utm_campaign=etf_flows'
    intent = 'https://twitter.com/intent/tweet?' + urlencode({'text':row['name']+' '+summary(row),'url':share})
    stale = ('<p class="warning">取得障害のため保存済み観測を表示しています。</p>'
             if row['source_state'] in {'stale','unavailable','missing'} else '')
    if row['site_observed_on']!=point['observed_on']:
        stale += (f'<p class="warning">サイトの最新収録日 {row["site_observed_on"]} は、'
                  'この分類で公開に必要な観測がそろっていません。</p>')
    breakdown = '' if not row['ranks'] else ('<section class="panel"><h2>資金の動きが大きいファンド</h2>'
                     +ranking(row,base,fund_links)+'</section>')
    widgets = ['chart','heatmap'] + (['ranking'] if row['ranks'] else [])
    snippets = []
    for key in widgets:
        widget_url = f'{base}embed/{ident}/{key}/'
        code = (f'<iframe src="{widget_url}" title="GCFI {row["name"]} {WIDGETS[key]}" width="640" height="560" '
                'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" '
                'style="max-width:100%;border:0"></iframe>')
        snippets.append(f'<div><a href="{h(widget_url)}">{WIDGETS[key]}</a>'
                        f'<label class="sr" for="embed-{key}">{WIDGETS[key]}のHTML</label>'
                        f'<textarea id="embed-{key}" rows="3" readonly>{h(code)}</textarea>'
                        f'<button type="button" data-copy="#embed-{key}">コードをコピー</button></div>')
    formal = f'<p>{h(row["formal_name"])}</p>' if row['ticker'] else ''
    times = (f'<details class="distribution-times"><summary>公表時刻と取得時刻</summary>'
             f'<p>公表 {h(point["published_at"] or "未確認")} · 取得 '
             f'<time datetime="{h(point["retrieved_at"])}">{h(point["retrieved_at"])}</time> '
             f'· 初回観測 {h(point["first_seen_at"] or "未確認")}</p></details>')
    return (f'<p class="eyebrow">{h(row["dimension"])} · 米国上場ETF</p><h1>{h(title_of(row))}</h1>{formal}'
            f'<section class="distribution-hero panel"><p>純設定・解約の推定額</p><strong>{money(point["usd"])}</strong>'
            f'<p>{h(summary(row))} 分類した{row["cover_universe"]:,}本のうち、観測があるファンドの金額です。</p>'
            + (f'<p>前回 {previous["observed_on"]} との同一{previous["sample"]:,}本比較で '
               f'<b>{money(previous["change_usd"])}</b> の変化。</p>' if previous['sample'] else '')
            + stale + attribution(row,base) + times
            + f'<div class="distribution-actions"><button type="button" data-save="{h(ident)}">お気に入りに追加</button>'
            f'<button type="button" data-share="{h(share)}" data-title="{h(title_of(row))}">共有</button>'
            f'<a href="{h(intent)}" rel="noopener noreferrer" data-intent="x">Xで共有</a>'
            f'<a href="{base}flows/share/{ident.replace("/", "-")}.jpg" download>共有用画像</a>'
            f'<a href="{base}{data_path(ident)}">JSON</a></div><p class="note" data-feedback role="status"></p></section>'
            + breakdown + '<section class="panel"><h2>最近の観測</h2>' + trend(row) + heatmap(row)
            + '<p class="note">観測がある銘柄のみの合計です。日付別のサンプル数を比較できます。</p></section>'
            + f'<details class="panel"><summary>ブログ・Webサイトに埋め込む</summary><p class="note">'
            f'埋め込みは公開データに連動します。出典と Powered by GCFI が表示される状態でご利用ください。</p>'
            f'<div class="distribution-embeds">{"".join(snippets)}</div></details>'
            + f'<section class="panel"><h2>数字の読み方</h2><p>{METHOD}</p><p>{SCOPE} 投資判断はご自身で行ってください。</p></section>'
            + feed_content)


def feeds(output, base, etfs):
    entries = []
    for session, values in reversed(histories(etfs)[-12:]):
        if not values:
            continue
        day = session['date']
        leaders = ranks(values, etfs['labels'], 1)
        ready = [f'{item["name"]} {money(item["usd"])}' for group in leaders.values() for item in group]
        text = f'米国上場ETF {len(values):,}本の推定純設定額 {money(fsum(values.values()))}。' + ' · '.join(ready)
        entries.append({'date':day,'title':f'{day} 米国ETF資金フロー','description':text,
                        'stamp':session.get('first_seen') or session['retrieved_at'],
                        'source':session['source'],'url':base+'flows/#edition-'+day})
    rss = xml.Element('rss',version='2.0')
    channel = xml.SubElement(rss,'channel')
    atom = xml.Element('feed',xmlns=ATOM)
    xml.SubElement(atom,'id').text=base+'atom.xml'
    xml.SubElement(atom,'link',href=base+'atom.xml',rel='self')
    xml.SubElement(atom,'link',href=base+'flows/')
    xml.SubElement(atom,'title').text='GCFI ETF資金フロー'
    xml.SubElement(xml.SubElement(atom,'author'),'name').text='GCFI'
    if entries:
        xml.SubElement(atom,'updated').text=max(entry['stamp'] for entry in entries)
    for key,value in {'title':'GCFI ETF資金フロー','link':base+'flows/','description':DESCRIPTION,'language':'ja'}.items():
        xml.SubElement(channel,key).text=value
    for row in entries:
        item=xml.SubElement(channel,'item')
        entry=xml.SubElement(atom,'entry')
        guid = 'tag:mike05102.github.io,2026-11-30:gcfi-etf-'+row['date']
        xml.SubElement(item,'guid',isPermaLink='false').text=guid
        xml.SubElement(entry,'id').text=guid
        xml.SubElement(item,'pubDate').text=format_datetime(datetime.fromisoformat(row['stamp']))
        xml.SubElement(entry,'updated').text=row['stamp']
        page_url,anchor=row['url'].split('#',1)
        campaign='?utm_source={feed}&utm_medium=feed&utm_campaign=etf_flows#'
        xml.SubElement(entry,'link',href=page_url+campaign.format(feed='atom')+anchor)
        xml.SubElement(item,'link').text=page_url+campaign.format(feed='rss')+anchor
        xml.SubElement(item,'title').text=row['title']
        xml.SubElement(entry,'title').text=row['title']
        description=f'{row["description"]} 出典 ETFIQ {row["source"]}'
        xml.SubElement(item,'description').text=description
        xml.SubElement(entry,'summary').text=description
    for tree,name in ((rss,'feed.xml'),(atom,'atom.xml')):
        (output/name).write_bytes(xml.tostring(tree,encoding='utf-8',xml_declaration=True))
    lines = ''.join(f'<li id="edition-{row["date"]}"><strong>{row["date"]}</strong> {h(row["description"])}'
                    f' · <a href="{h(row["source"])}">ETFIQ</a></li>' for row in entries)
    return f'<section class="panel"><h2>最近の配信</h2><ul class="distribution-editions">{lines}</ul></section>'


def embed_pages(output, base, row, funds):
    widgets = {'chart':trend(row), 'heatmap':heatmap(row)}
    if row['ranks']:
        widgets['ranking'] = ranking(row, base, funds)
    for key, content in widgets.items():
        route = f'embed/{row["id"]}/{key}/'
        body = (f'<h1>{h(row["name"])} · {WIDGETS[key]}</h1><p class="muted">米国上場ETFの推定純設定額</p>'
                + attribution(row,base,True) + content)
        document(output, Path(route), page(base, route, WIDGETS[key]+' | GCFI', summary(row), body,
                                          indexable=False, embed=True))


def icons(output):
    from PIL import Image, ImageDraw
    target = output/'icons'
    target.mkdir(exist_ok=True)
    for size in (192,512):
        image = Image.new('RGB',(size,size),'#0b172a')
        draw=ImageDraw.Draw(image)
        m = size/512
        draw.rounded_rectangle(tuple(round(v*m) for v in (46,46,466,466)),radius=round(75*m),
                               fill='#132e47',outline='#2c7788',width=max(1,round(6*m)))
        points = [(144,314),(224,234),(279,286),(364,183),(291,183)]
        draw.line([(round(x*m),round(y*m)) for x,y in points],fill='#62ead8',width=round(24*m),joint='curve')
        draw.line([(round(x*m),round(y*m)) for x,y in [(364,183),(364,258)]],fill='#62ead8',width=round(24*m))
        image.save(target/f'app-{size}.png',optimize=True)


def home_metadata(output, base, image, actual):
    file = output/'index.html'
    markup = file.read_text(encoding='utf-8')
    start = markup.index('  <meta name="description"')
    end = markup.index('  <link rel="stylesheet"',start)
    title = '世界のETF資金フロー・資金流入ランキング | GCFI'
    main = {'@context':'https://schema.org','@type':'WebSite','name':'GCFI','url':base,'inLanguage':'ja',
            'description':DESCRIPTION}
    tags = core_head(base,title,DESCRIPTION,'',image,main)
    for name, setting in (('google-site-verification','GCFI_GOOGLE_VERIFICATION'), ('msvalidate.01','GCFI_BING_VERIFICATION')):
        value = os.getenv(setting,'')
        if value and re.fullmatch(r'[A-Za-z0-9_-]{8,128}',value):
            tags += f'<meta name="{name}" content="{value}">'
    raw = (f'  <title>{title}</title>{tags}<link rel="stylesheet" href="./distribution.css">'
           '<script type="module" src="./distribution.mjs"></script>')
    markup = markup[:start]+raw+'\n'+markup[end:]
    footer = (f'<nav class="distribution-links" aria-label="資金フローの配信">'
              f'<a href="{base}flows/">国・産業・ファンド別</a><a href="{base}watch/">お気に入りと更新通知</a>'
              f'<a href="{base}share/">共有・配信</a><a href="{base}data-guide/">出典とJSON</a></nav>')
    marker = '<div id="starter-funds" class="starter-funds" aria-label="流入・流出が最大のファンド"></div>'
    markup=markup.replace(marker, marker + (f'<p class="note"><a href="{base}flows/">国・産業・ファンド別に比較する</a>'
                           f' · <time datetime="{actual}">{actual}</time>のETF観測を公開中</p>' if actual else ''),1)
    write(file,markup.replace('</main>',footer+'</main>',1).replace(f'<a href="{base}', '<a href="./'))


def export(output, etfs, base=PUBLIC):
    rows=compile_catalog(etfs)
    if not rows or rows[0]['id'] != 'world':
        raise ValueError('No qualified discovery issue; preserve the current public site')
    opened=rows[0]['latest']
    modified=opened['retrieved_at']
    funds={row['ticker']:landing(row['id']) for row in rows if row['ticker']}
    feed_content=feeds(output,base,etfs)
    index=[]
    directories={}
    for row in rows:
        ident=row['id']
        route=landing(ident)
        image=card_images(output,row)
        index.append({'id':ident,'name':row['name'],'dimension':row['dimension'],'ticker':row['ticker'],
                      'classification':row['classification'],'path':route,'json':data_path(ident),'image':image,
                      'latest':row['latest'],'comparison':row['comparison'],'status':row['status'],
                      'source_state':row['source_state']})
        write_json(output/data_path(ident),row)
        embed_pages(output,base,row,funds)
        if ident!='world':
            directories.setdefault(row['dimension'],[]).append(f'<li><a href="{base}{route}">{h(row["name"])}</a></li>')
    grid = ''.join(f'<div><h3>{h(dim)}</h3><ul>{"".join(items)}</ul></div>' for dim,items in directories.items())
    listing='<section class="panel"><h2>投資先・ファンドから探す</h2><div class="distribution-directory">'+grid+'</div></section>'
    for row, entry in zip(rows,index,strict=True):
        route=entry['path']
        body=topic_content(row,base,funds,listing+feed_content if row['id']=='world' else '')
        document(output,Path(route),page(base,route,title_of(row)+' | GCFI',summary(row),body,
                                         image=entry['image'],structured=dataset(row,base,base+route)))
    global_image=index[0]['image']
    watch=('<h1>お気に入りと更新通知</h1><section class="panel">'
           f'<p><a href="{base}flows/">国・産業・テーマ・ファンドのページ</a>でお気に入りに追加できます。</p>'
           '<p>保存はこの端末のブラウザー内です。更新があれば、この画面またはホームに次回戻ったときにお知らせします。</p>'
           '<button data-check type="button">更新を確認</button><p data-watch-status role="status" class="note"></p>'
           '<ul class="distribution-watch" data-watch></ul></section><section class="panel"><h2>iPhoneのホーム画面に追加</h2>'
           '<p>Safariの共有メニューから「ホーム画面に追加」を選びます。</p>'
           f'<p>新着を受信するには <a href="{base}feed.xml">RSS</a> または <a href="{base}atom.xml">Atom</a> をリーダーに登録できます。</p></section>')
    document(output,Path('watch'),page(base,'watch/','ETFのお気に入りと更新通知 | GCFI',
                                     '登録したETFや投資先の最新フローを確認。',watch,indexable=False,route='watch'))
    measurement=('<h1>集客・収益の測定</h1><section class="panel"><h2>提供元の実測値</h2>'
                 '<p>各サービスの管理画面で確認した期間集計を入力できます。未入力の指標は「未計測」と表示します。保存先はこの端末です。</p>'
                 '<form id="measure-form"><div class="distribution-actions"><label>期間開始 <input name="from" type="date" required></label>'
                 '<label>期間終了 <input name="to" type="date" required></label></div>'
                 '<div class="table-scroll"><table class="distribution-trend"><thead><tr><th scope="col">指標</th>'
                 '<th scope="col">実測値</th><th scope="col">提供元</th></tr></thead><tbody id="measure-fields"></tbody></table></div>'
                 '<div class="distribution-actions"><button type="submit">この期間を保存</button>'
                 '<button id="measure-export" type="button">記録をCSVで保存</button></div></form>'
                 '<p id="measure-state" class="note" role="status"></p></section>'
                 '<section class="panel"><h2>この端末での共有操作</h2><p id="measure-actions"></p>'
                 '<p>共有メニューの利用、共有リンクのコピー、X投稿画面を開く操作を数えます。</p></section>')
    document(output,Path('measurement'),page(base,'measurement/','集客・収益の測定 | GCFI',
                                           '配信者が実測した集客と収益を端末内で記録する。',measurement,
                                           indexable=False,route='measurement'))
    guide=(f'<h1>GCFIデータ利用ガイド</h1><section class="panel"><h2>出典と対象</h2><p>{SCOPE}</p><p>{METHOD}</p>'
           '<p>この配信は推定の日次値を扱います。メインのダッシュボードでは、別系列で取引所公表値や参考値を表示します。'
           '国別フローは分類可能なファンドを集計します。異なる分類軸を横断して足し合わせると重複します。</p>'
           f'<p><a href="{CREDIT["page"]}">出典 ETFIQ</a> · <a href="{CREDIT["license"]}">再利用条件</a> · '
           f'<a href="{CREDIT["method"]}">算出方法</a></p></section>'
           '<section class="panel"><h2>データ定義</h2><dl>'
           '<dt>observed_on</dt><dd>米国市場の観測日（YYYY-MM-DD）。</dd>'
           '<dt>published_at / retrieved_at / first_seen_at</dt><dd>公表時刻、取得時刻、初回観測時刻（ISO 8601）。不明は null。</dd>'
           '<dt>usd / sample / status</dt><dd>米ドル建ての推定純設定額、観測サンプル数、データの種類。金額の null は欠測、0 は観測されたゼロ。</dd>'
           '<dt>comparison</dt><dd>両方の日に収録された同じファンドだけで前回差を計算。</dd>'
           '<dt>source_state</dt><dd>取得・保存版の状態。履歴点ごとに出典URLを掲載。</dd></dl>'
           f'<p><a href="{base}discovery.json">ページとJSONの一覧</a> · <a href="{base}flows/data/world.json">全体のJSON</a> · '
           f'<a href="{base}llms.txt">AIエージェント用の案内</a></p></section>'
           '<section class="panel"><h2>公開データの再利用</h2><p>日付とETFIQの出典リンク、推定であることを表示してください。'
           '埋め込みでは出典と Powered by GCFI が読める状態を保ってください。投資判断はご自身で行ってください。</p></section>')
    document(output,Path('data-guide'),page(base,'data-guide/','資金フローのデータ定義・出典・再利用 | GCFI',
                                          'ETF純設定推定の測定方法、欠測、データの再利用条件と公開JSON。',guide))
    write_json(output/'discovery.json',{'schema':'gcfi-issuer-estimates-v1','base':base, 'observed_on':opened['observed_on'],
                                        'retrieved_at':modified,'method':METHOD,'attribution':SOURCES,'pages':index,
                                        'guide':base+'data-guide/','rss':base+'feed.xml','atom':base+'atom.xml'})
    home_metadata(output,base,global_image,opened['observed_on'])
    # Owner-provided Google Search Console HTML verification; preserve on every public build.
    if base == PUBLIC:
        write(output/GOOGLE_VERIFICATION_FILE, GOOGLE_VERIFICATION_TEXT)
    sitemap=xml.Element('urlset',xmlns=SITEMAP)
    times = {'':modified,'data-guide/':None,'share/':modified,
             **{entry['path']:entry['latest']['retrieved_at'] for entry in index}}
    for route, stamp in times.items():
        url=xml.SubElement(sitemap,'url')
        xml.SubElement(url,'loc').text=base+route
        if stamp:
            xml.SubElement(url,'lastmod').text=stamp
    (output/'sitemap.xml').write_bytes(xml.tostring(sitemap,encoding='utf-8',xml_declaration=True))
    write(output/'llms.txt',f'''# GCFI

> Japanese ETF capital-flow research. Daily U.S.-listed ETF net subscriptions are estimates from ETFIQ.

## Sources and interpretation

- [Data guide]({base}data-guide/): dates, nulls, attribution, and permitted reuse.
- [Published ETF dataset catalogue]({base}discovery.json): classify datasets by country, industry, subsector, theme, and fund.
- [All ETF data]({base}flows/data/world.json): USD estimates and sample counts by observation date.
- [Recent releases]({base}feed.xml): observation-specific links and ETFIQ citations.

Cite the observation date and original ETFIQ page. Distinguish estimated subscriptions and redemptions from observed secondary-market trading.
''')
    write(output/'robots.txt',f'User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n')
    write_json(output/'app.webmanifest',{'id':'./','name':'GCFI 資金フロー','short_name':'GCFI','lang':'ja',
              'start_url':'./','scope':'./','display':'standalone','background_color':'#091526','theme_color':'#0b172a',
              'icons':[{'src':f'icons/app-{s}.png','sizes':f'{s}x{s}','type':'image/png'} for s in (192,512)]})
    icons(output)
    write(output/'offline.html',page(base,'offline.html','GCFI オフライン','オンラインでデータを確認できます。',
         f'<h1>オフラインです</h1><p>観測日を確認するには通信が必要です。</p><p><a href="{base}">再読み込み</a></p>',
         indexable=False,embed=True))
    media_export(output,base)
    print(f'Discovery: {len(index)} data pages for {opened["observed_on"]}')


def media_export(output, base=PUBLIC):
    index=json.loads((output/'discovery.json').read_text())
    overall=index['pages'][0]
    report=json.loads((output/'reports/index.json').read_text()) if (output/'reports/index.json').exists() else {}
    video_file=output/'media/index.json'
    video=json.loads(video_file.read_text()) if video_file.exists() else {}
    day=index['observed_on']
    video_names={'x-video':('X向け横型動画','x-video.mp4'),'vertical':('TikTok・YouTube Shorts向け縦型動画','vertical.mp4'),
                 'documentary':('YouTube向け解説動画','documentary.mp4')}
    formats={key:{'name':label,'path':'media/'+name,'as_of':video['as_of'],'seconds':video['files'][key]['duration']}
             for key,(label,name) in video_names.items() if video.get('status')=='ready' and video['as_of']<=day
             and key in video.get('files',{}) and (output/'media'/name).is_file()}
    destination=SEARCH_ORIGIN if (output/'world-briefing.json').exists() else base
    src=destination+'flows/?utm_source={source}&utm_medium=social&utm_campaign=etf_flows'
    report_name=report.get('topic',{}).get('headline') if report.get('as_of')==day else None
    label=f'{day} 米国上場ETFの資金フロー'
    line=f'{overall["latest"]["sample"]:,}本の推定純設定額は {money(overall["latest"]["usd"])}。'
    topic=f' 注目点は{report_name}。' if report_name else ''
    content={
        'x':f'{label}。{line}{topic} 出典 ETFIQ\n{src.format(source="x")}',
        'shorts':f'{label}。{line}{topic} 観測日・ファンド別の内訳はGCFIへ。出典 ETFIQ\n{src.format(source="shorts")}',
        'tiktok':f'{label}。{line}{topic} GCFIのファンド別比較へ。出典 ETFIQ\n{src.format(source="tiktok")}',
        'youtube':f'{label}。{line}{topic} ETFIQの純設定推定を使用。国別・産業別の集計とデータ定義はGCFIへ。\n{src.format(source="youtube")}',
    }
    slots=[('x','X'),('shorts','YouTube Shorts'),('tiktok','TikTok'),('youtube','YouTube')]
    social_posts=''.join(f'<div><label for="share-{key}">{name}</label><textarea id="share-{key}" rows="4" readonly>'
                         f'{h(content[key])}</textarea><button data-copy="#share-{key}" type="button">文章をコピー</button></div>'
                         for key,name in slots)
    assets=''.join(f'<li><a href="{base}{item["path"]}" download>{item["name"]}</a>'
                   f' · {item["as_of"]} · {item["seconds"]}秒</li>' for item in formats.values())
    shares='https://twitter.com/intent/tweet?'+urlencode({'text':content['x'].split('\n')[0],'url':src.format(source='x')})
    body=(f'<h1>更新・SNS共有</h1><section class="panel"><h2>{day}の配信素材</h2><p>{h(line)}</p>'
          f'<div class="distribution-actions"><a href="{h(shares)}" rel="noreferrer noopener" data-intent="x">Xで共有</a>'
          f'<a href="{base}{overall["image"]}" download>共有用画像を保存</a><a href="{base}feed.xml">RSS</a>'
          f'<a href="{base}atom.xml">Atom</a></div><p class="note">出典 <a href="{h(overall["latest"]["source_url"])}">ETFIQ</a></p>'
          f'<ul>{assets}</ul><div class="distribution-embeds">{social_posts}</div><p data-feedback role="status"></p></section>')
    document(output,Path('share'),page(base,'share/','資金フローの共有画像・動画・更新配信 | GCFI',
             '実データから生成した資金フロー画像、動画、SNS投稿文。',body,image=overall['image']))
    write_json(output/'social.json', {'observed_on':day,'source':overall['latest']['source_url'],'image':overall['image'],
                                    'videos':formats,'posts':content,'attribution':SOURCES})


def validate_release(etfs, read, base=PUBLIC, *, deep=False, with_media=False):
    if base == PUBLIC and read(GOOGLE_VERIFICATION_FILE) != GOOGLE_VERIFICATION_TEXT.encode('ascii'):
        raise ValueError('Google Search Console verification file does not match the owner-provided text')
    index=json.loads(read('discovery.json'))
    expected=compile_catalog(etfs)
    if (index['schema']!='gcfi-issuer-estimates-v1' or index['base']!=base or index['attribution']!=SOURCES
            or [row['id'] for row in index['pages']]!=[row['id'] for row in expected]
            or index['observed_on']!=etfs['sessions'][-1]['date']):
        raise ValueError('Discovery catalogue does not match the observed session')
    sitemap=xml.fromstring(read('sitemap.xml'))
    locations={link.text for link in sitemap.findall(f'./{{{SITEMAP}}}url/{{{SITEMAP}}}loc')}
    if locations!={base+route for route in ('','data-guide/','share/',*(row['path'] for row in index['pages']))}:
        raise ValueError('Discovery sitemap contains a duplicate or missing route')
    rss=xml.fromstring(read('feed.xml'))
    atom=xml.fromstring(read('atom.xml'))
    ids=[item.text for item in rss.findall('./channel/item/guid')]
    if not ids or ids!=[item.text for item in atom.findall(f'./{{{ATOM}}}entry/{{{ATOM}}}id')] or len(ids)!=len(set(ids)):
        raise ValueError('RSS and Atom do not identify the same dated editions')
    social=json.loads(read('social.json'))
    if (social['observed_on']!=index['observed_on'] or social['attribution']!=SOURCES
            or set(social['posts'])!={'x','tiktok','shorts','youtube'}):
        raise ValueError('Social posts disagree with the data edition')
    if with_media:
        manifest=json.loads(read('media/index.json'))
        if (manifest['as_of']>social['observed_on'] or
                any(item['as_of']!=manifest['as_of'] for item in social['videos'].values()) or
                {key: item['path'] for key,item in social['videos'].items()} !=
                {key: 'media/'+item['path'] for key,item in manifest['files'].items()}):
            raise ValueError('Social video links do not match the published video edition')
    for row, proof in zip(index['pages'],expected,strict=True):
        path=row['path']
        if row['latest']!=proof['latest'] or row['comparison']!=proof['comparison'] or path!=landing(row['id']):
            raise ValueError('Discovery data dates or comparisons differ from source')
        if not deep and row['id'] not in {'world','fund/soxx','country/japan'}:
            continue
        if json.loads(read(row['json']))!=proof:
            raise ValueError('Discovery dataset does not match the public archive')
        page_html=read(path+'index.html').decode()
        widget=read(f'embed/{row["id"]}/chart/index.html').decode()
        if (not any(f'<link rel="canonical" href="{origin}{path}">' in page_html for origin in (base,SEARCH_ORIGIN))
                or f'content="{base}{row["image"]}"' not in page_html or 'application/ld+json' not in page_html
                or 'Powered by GCFI' not in widget or 'ETFIQ' not in widget
                or row['latest']['observed_on'] not in widget
                or not read(row['image']).startswith(b'\xff\xd8')):
            raise ValueError('Discovery HTML or its embedded data provenance is missing')
    manifest=json.loads(read('app.webmanifest'))
    if manifest['scope']!='./' or not read('icons/app-192.png').startswith(b'\x89PNG'):
        raise ValueError('The home screen bundle is incomplete')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--media-only',action='store_true')
    args=parser.parse_args()
    if args.media_only:
        media_export(args.output)
        if (args.output/'world-briefing.json').exists():
            from gcfi.world_site import canonicalize, english_share
            english_share(args.output)
            canonicalize(args.output)
    else:
        export(args.output,json.loads((args.output/'etf-open.json').read_text()))
