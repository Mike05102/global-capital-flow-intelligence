"""Prepare optional account verification and owner-approved affiliate links."""
from html.parser import HTMLParser
import os
import re

from gcfi.commercial import HOSTS, add_commercial_features, https_url

PUBLISHER = re.compile(r'pub-[0-9]{16}')
TEXT_LINK = re.compile(r'\s*<a[ \t\r\n][^<>]+>[^<>]+</a>\s*', re.IGNORECASE)


class RakutenTextLink(HTMLParser):
    """Validate a generated text-only anchor before publishing it verbatim."""

    def __init__(self):
        super().__init__()
        self.state = 'start'
        self.has_label = False

    def reject(self, *_):
        raise ValueError('Use the original Rakuten HTTPS text-only link')

    def handle_starttag(self, tag, attrs):
        options = dict(attrs)
        if (tag != 'a' or self.state != 'start' or len(options) != len(attrs)
                or not options.get('href') or options.keys() - {'href', 'target', 'style', 'rel', 'title'}
                or options.get('target', '_blank') != '_blank'
                or options.get('style', 'word-wrap:break-word;') != 'word-wrap:break-word;'
                or set((options.get('rel') or '').split()) - {'nofollow', 'sponsored', 'noopener', 'noreferrer'}
                or https_url(options['href']).hostname not in HOSTS):
            self.reject()
        self.state = 'anchor'

    def handle_endtag(self, tag):
        if tag != 'a' or self.state != 'anchor':
            self.reject()
        self.state = 'end'

    def handle_data(self, data):
        if data.strip():
            if self.state != 'anchor':
                self.reject()
            self.has_label = True

    handle_startendtag = handle_comment = handle_decl = handle_pi = unknown_decl = reject


def approved_link(markup):
    if len(markup.encode('utf-8')) > 5000 or '\x00' in markup or not TEXT_LINK.fullmatch(markup):
        raise ValueError('The affiliate link is not valid text-only HTML')
    parser = RakutenTextLink()
    parser.feed(markup)
    parser.close()
    if parser.state != 'end' or not parser.has_label:
        parser.reject()
    return markup


def write_page(output, path, title, content, *, follow=True):
    directory = output / path
    directory.mkdir()
    robots = 'noindex,follow' if follow else 'noindex,nofollow'
    page = f'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="{robots}"><title>{title} | GCFI</title><link rel="stylesheet" href="../style.css"></head>
<body><header class="masthead"><a href="../" class="brand"><span class="mark">G</span>GCFI</a></header>
<main><h1>{title}</h1>{content}</main></body></html>'''
    (directory / 'index.html').write_text(page, encoding='utf-8')



def publish_search_routes(output):
    """Expose only the existing sitemap routes on the commercial production host."""
    from gcfi.commercial import PUBLIC
    from urllib.parse import quote, urlsplit
    from xml.etree import ElementTree as ET
    base = 'https://global-capital-flow-intelligence.pages.dev/'
    sitemap = output / 'sitemap.xml'
    if not sitemap.is_file():
        return
    root = ET.fromstring(sitemap.read_bytes())
    routes = []
    for node in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc'):
        url = node.text or ''
        origin=next((candidate for candidate in (PUBLIC,base) if url.startswith(candidate)),None)
        if origin is None:
            raise ValueError('Unexpected source sitemap URL')
        route = url[len(origin):]
        if route.startswith('/') or '..' in route.split('/') or not re.fullmatch(r'[A-Za-z0-9_/-]*', route):
            raise ValueError('Unexpected source sitemap route')
        page = output / route / 'index.html'
        if not page.is_file():
            raise ValueError('Missing source sitemap page')
        routes.append(page)
    if not routes or output / 'index.html' not in routes:
        raise ValueError('Missing homepage in source sitemap')
    # Keep non-sitemap pages excluded via a per-page meta tag; remove only the mirror-wide header.
    for page in output.rglob('index.html'):
        markup = page.read_text(encoding='utf-8')
        if page in routes:
            markup = markup.replace('<meta name="robots" content="noindex,follow">', '')
            markup = markup.replace(PUBLIC, base).replace(quote(PUBLIC,safe=''),quote(base,safe=''))
        elif 'name="robots"' not in markup:
            markup = markup.replace('</head>', '<meta name="robots" content="noindex,follow"></head>', 1)
        page.write_text(markup, encoding='utf-8')
    for name in ('sitemap.xml', 'robots.txt', 'llms.txt', 'discovery.json', 'feed.xml', 'atom.xml', 'social.json'):
        path = output / name
        if path.is_file():
            markup = path.read_text(encoding='utf-8')
            path.write_text(markup.replace(PUBLIC, base).replace(quote(PUBLIC,safe=''),quote(base,safe='')), encoding='utf-8')
    headers = output / '_headers'
    if headers.is_file():
        if headers.read_text(encoding='utf-8') != '/*\n  X-Robots-Tag: noindex, follow\n':
            raise ValueError('Unexpected mirror headers')
        headers.write_text('/*\n  X-Content-Type-Options: nosniff\n', encoding='utf-8')


def publish_english(output):
    """Static English ETF research, refreshed from the same verified data edition."""
    import json
    from html import escape
    from urllib.parse import urlencode
    from xml.etree import ElementTree as ET
    catalog = output / 'discovery.json'
    if not catalog.is_file():
        return
    data = json.loads(catalog.read_text(encoding='utf-8'))
    base = 'https://global-capital-flow-intelligence.pages.dev/'
    ns = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    sitemap = output / 'sitemap.xml'
    tree = ET.parse(sitemap)
    entries = data['pages']
    names = {'world':'Global ETF Flows','country/us':'United States','country/japan':'Japan',
             'country/china':'China','country/india':'India','industry/health':'Health Care',
             'subsector/long-treasury':'Long-Term Treasury Bonds','theme/ai':'Artificial Intelligence',
             'theme/ai-infra':'AI Infrastructure'}
    def label(item):
        ident = item['id']
        return item.get('ticker') or names.get(ident, ident.split('/')[-1].replace('-', ' ').title())
    def route(item):
        return 'en/' if item['id'] == 'world' else 'en/' + item['id'] + '/'
    def usd(value):
        return 'Not available' if value is None else f'${value:,.0f}'
    directory = '<ul>' + ''.join(
        f'<li><a href="{base}{route(item)}">{escape(label(item))}</a></li>' for item in entries) + '</ul>'
    for item in entries:
        path = route(item)
        row = json.loads((output / item['json']).read_text(encoding='utf-8'))
        point = row['latest']
        title = label(item) + (' | GCFI' if item['id']=='world' else ' ETF Fund Flows | GCFI')
        description = f"Estimated net ETF flows on {point['observed_on']}: {usd(point['usd'])}; {point['sample']:,} U.S.-listed funds observed."
        history = ''.join(f"<tr><td>{escape(p['observed_on'])}</td><td>{p['sample']:,}</td><td>{usd(p['usd'])}</td></tr>" for p in reversed(row['history'][-20:]))
        rankings = ''
        for key, heading in [('in','Largest net inflows'), ('out','Largest net outflows')]:
            if key in row['ranks']:
                rankings += f'<h2>{heading}</h2><ul>' + ''.join(
                    f"<li>{escape(p['ticker'])}: {usd(p['usd'])}</li>" for p in row['ranks'][key]) + '</ul>'
        share = 'https://twitter.com/intent/tweet?' + urlencode({'text':description+' Source: ETFIQ', 'url':base+path+'?utm_source=x&utm_medium=social'})
        stale = '<p>Source update unavailable; showing saved observations.</p>' if row.get('source_state') in {'stale','unavailable','missing'} else ''
        if row.get('site_observed_on') != point['observed_on']:
            stale += '<p>This category has an earlier qualifying observation than the latest site edition.</p>'
        ja = base + item['path']
        html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><meta name="description" content="{escape(description)}"><link rel="canonical" href="{base}{path}">
<link rel="alternate" hreflang="en" href="{base}{path}"><link rel="alternate" hreflang="ja" href="{ja}">
<link rel="alternate" type="application/rss+xml" title="GCFI English ETF flows" href="{base}en/feed.xml">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{base}{path}"><meta property="og:locale" content="en_US">
<style>body{{background:#091526;color:#e7eef7;font:16px system-ui;margin:0}}main,header,footer{{max-width:960px;margin:auto;padding:20px}}a{{color:#70e5d3}}table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;text-align:left;border-bottom:1px solid #34465a}}section{{background:#132238;padding:20px;margin:16px 0;border-radius:12px}}strong{{font-size:1.6em}}</style></head>
<body><header><a href="{base}en/">GCFI / English</a> · <a href="{ja}">日本語</a> · <a href="{base}english-dashboard.html">Interactive English dashboard</a> · <a href="{base}?lang=ja">Japanese dashboard</a></header>
<main><h1>{escape(title.split(' | ')[0])}</h1><section><p>Latest qualifying observation: {escape(point['observed_on'])}</p><strong>{usd(point['usd'])}</strong><p>Estimated net subscriptions · {point['sample']:,} funds</p>{stale}
<p>Positive values represent estimated net creations; negative values represent estimated net redemptions. These are not direct cross-border transfers or secondary-market trades.</p>
<p>Source: <a href="{escape(point['source_url'])}">ETFIQ</a> · <a href="{escape(data['attribution']['license'])}">License</a> · <a href="{escape(data['attribution']['method'])}">Methodology</a></p></section>
<section><h2>Recent observations</h2><table><thead><tr><th>Date</th><th>Funds</th><th>Net flow (USD)</th></tr></thead><tbody>{history}</tbody></table>{rankings}</section>
<p><a href="{base}{escape(item['json'])}">Download source data (JSON)</a> · <a href="{escape(share)}">Share on X</a> · <a href="{base}en/feed.xml">RSS</a></p>
<section><h2>Explore ETF flows by country, sector, theme and fund</h2>{directory}</section></main>
<footer>GCFI · Information only, not investment advice. <a href="{base}privacy/">Privacy (Japanese)</a></footer></body></html>"""
        dest = output / path / 'index.html'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding='utf-8')
        node = ET.SubElement(tree.getroot(), '{'+ns+'}url')
        ET.SubElement(node, '{'+ns+'}loc').text = base + path
        japanese = output / item['path'] / 'index.html'
        markup = japanese.read_text(encoding='utf-8')
        markup = markup.replace('</head>', f'<link rel="alternate" hreflang="ja" href="{ja}"><link rel="alternate" hreflang="en" href="{base}{path}"></head>',1)
        markup = markup.replace('</main>', f'<p><a lang="en" href="{base}{path}">English version</a></p></main>',1)
        japanese.write_text(markup, encoding='utf-8')
    dashboard = output / 'english-dashboard.html'
    if dashboard.is_file():
        markup = dashboard.read_text(encoding='utf-8')
        markup = markup.replace('</head>', f'<link rel="canonical" href="{base}english-dashboard.html"><link rel="alternate" hreflang="ja" href="{base}"><link rel="alternate" hreflang="en" href="{base}english-dashboard.html"></head>', 1)
        dashboard.write_text(markup, encoding='utf-8')
        node = ET.SubElement(tree.getroot(), '{'+ns+'}url')
        ET.SubElement(node, '{'+ns+'}loc').text = base+'english-dashboard.html'
    ET.register_namespace('',ns)
    tree.write(sitemap, encoding='utf-8', xml_declaration=True)
    rss = ET.Element('rss',version='2.0')
    channel = ET.SubElement(rss,'channel')
    for key,value in [('title','GCFI English ETF Flows'),('link',base+'en/'),('description','Estimated ETF flows from ETFIQ')]:
        ET.SubElement(channel,key).text=value
    for item in entries:
        node = ET.SubElement(channel,'item')
        url = base+route(item)
        for key,value in [('title',label(item)+' ETF flows - '+item['latest']['observed_on']),('link',url),('guid',url+'?date='+item['latest']['observed_on']),('description',usd(item['latest']['usd'])+' estimated net flows; source ETFIQ')]:
            ET.SubElement(node,key).text=value
    ET.ElementTree(rss).write(output/'en'/'feed.xml',encoding='utf-8',xml_declaration=True)
    home=output/'index.html'
    markup=home.read_text(encoding='utf-8')
    markup=markup.replace('</head>', '<link rel="alternate" hreflang="en" href="'+base+'english-dashboard.html"></head>',1)
    markup=markup.replace('</footer>', '<a href="'+base+'english-dashboard.html" lang="en">English dashboard</a> · <a href="'+base+'en/" lang="en">English ETF research</a></footer>',1)
    # English browsers default to the English dashboard; explicit language choices override.
    markup=markup.replace('</body>', '<script>if(!new URLSearchParams(location.search).has("lang")&&!location.hash&&/^en(?:-|$)/i.test(navigator.language||"")&&location.pathname==="/"){location.replace("/english-dashboard.html"+location.search)}</script></body>',1)
    home.write_text(markup,encoding='utf-8')



def publish_growth_hub(output):
    """Build a bilingual, shareable daily briefing from verified observations."""
    import json
    from html import escape as h
    from urllib.parse import urlencode
    from xml.etree import ElementTree as ET
    source = output / 'discovery.json'
    if not source.is_file():
        return
    data = json.loads(source.read_text(encoding='utf-8'))
    base = 'https://global-capital-flow-intelligence.pages.dev/'
    ns = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    sitemap = output / 'sitemap.xml'
    tree = ET.parse(sitemap)
    entries = data['pages']
    day = data['observed_on']
    world = next(e for e in entries if e['id']=='world')
    report = json.loads((output/world['json']).read_text(encoding='utf-8'))
    point = report['latest']
    def money(n, en):
        if n is None:
            return 'Not available' if en else '欠測'
        return f'${n:,.0f}' if en else f'{n/1e8:+,.2f}億米ドル'
    for en, route in [(False,'daily/'),(True,'en/daily/')]:
        title = 'Daily ETF inflows and outflows' if en else 'ETF資金流入・流出 今日のランキング'
        description = (f"ETF flow report for {point['observed_on']}: {money(point['usd'],en)} across {point['sample']:,} funds."
                       if en else f"{point['observed_on']}の米国上場ETF推定純設定額は{money(point['usd'],en)}、集計{point['sample']:,}本。")
        url = base+route
        alt = base+('daily/' if en else 'en/daily/')
        sections = []
        for key, en_title, ja_title in [('in','Largest inflows','流入上位'),('out','Largest outflows','流出上位')]:
            rows = report.get('ranks',{}).get(key,[])
            heading = en_title if en else ja_title
            items = []
            for row in rows:
                ticker = str(row['ticker'])
                target = next((e for e in entries if e.get('ticker')==ticker),None)
                label = h(ticker if en else row.get('name',ticker))
                if target:
                    path = ('en/'+target['id']+'/') if en else target['path']
                    label = f'<a href="{base}{path}">{label}</a>'
                items.append(f'<li>{label} · {money(row["usd"],en)}</li>')
            sections.append(f'<section><h2>{heading}</h2><ol>{"".join(items)}</ol></section>')
        share = 'https://twitter.com/intent/tweet?'+urlencode({'text':description+' Source: ETFIQ','url':url+'?utm_source=x&utm_medium=social&utm_campaign=daily'})
        dashboard = base+('english-dashboard.html' if en else '?lang=ja')
        rss = base+('en/feed.xml' if en else 'feed.xml')
        details = ('Figures are estimated net creations/redemptions, not observed transfers. The latest available observation can lag market close.' if en else '数値は純設定・解約の推定額です。実際の送金経路を示しません。市場終了日と観測日が異なる場合があります。')
        markup = f"""<!doctype html><html lang="{'en' if en else 'ja'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | GCFI</title><meta name="description" content="{h(description)}"><link rel="canonical" href="{url}"><link rel="alternate" hreflang="{'ja' if en else 'en'}" href="{alt}"><link rel="alternate" hreflang="{'en' if en else 'ja'}" href="{url}"><link rel="alternate" type="application/rss+xml" href="{rss}">
<meta property="og:title" content="{h(title)}"><meta property="og:description" content="{h(description)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{base}{h(world['image'])}"><meta name="twitter:card" content="summary_large_image">
<style>body{{background:#091526;color:#e7eef7;font:16px system-ui;max-width:900px;margin:auto;padding:20px}}a{{color:#70e5d3}}section{{background:#132238;padding:18px;margin:16px 0;border-radius:12px}}li{{padding:8px}}</style></head><body><header><a href="{dashboard}">GCFI Dashboard</a> · <a href="{alt}">{'日本語' if en else 'English'}</a> · <a href="{rss}">RSS</a></header><main><h1>{title}</h1><p>{h(description)}</p><p>{details}</p>{''.join(sections)}<p><a href="{h(share)}">{'Share on X' if en else 'Xで共有'}</a> · <a href="{dashboard}">{'Explore the interactive map' if en else '動的マップで詳しく見る'}</a></p><p>Source: <a href="{h(point['source_url'])}">ETFIQ</a> · <a href="{h(data['attribution']['license'])}">License</a> · <a href="{h(data['attribution']['method'])}">Methodology</a></p></main></body></html>"""
        dest=output/route/'index.html'
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(markup,encoding='utf-8')
        node=ET.SubElement(tree.getroot(),'{'+ns+'}url')
        ET.SubElement(node,'{'+ns+'}loc').text=url
        ET.SubElement(node,'{'+ns+'}lastmod').text=point['retrieved_at']
    ET.register_namespace('',ns)
    tree.write(sitemap,encoding='utf-8',xml_declaration=True)
    for name,route,label in [('index.html','daily/','ETF資金フロー最新ランキング'),('english-dashboard.html','en/daily/','Daily ETF inflow and outflow report'),('en/index.html','en/daily/','Daily ETF inflow and outflow report')]:
        path=output/name
        if path.is_file():
            markup=path.read_text(encoding='utf-8')
            markup=markup.replace('</main>',f'<p><a href="{base}{route}">{label}</a></p></main>',1)
            path.write_text(markup,encoding='utf-8')
    guide=output/'llms.txt'
    if guide.is_file():
        with guide.open('a',encoding='utf-8') as f:
            f.write(f'\n## Daily briefings\n- [English dashboard]({base}english-dashboard.html)\n- [English daily report]({base}en/daily/)\n- [Japanese daily report]({base}daily/)\n')


def configure_preview(output):
    """Only Cloudflare production calls this after mirroring the data release."""
    publisher = os.getenv('GCFI_ADSENSE_PUBLISHER', '').strip().removeprefix('ca-')
    if publisher and not PUBLISHER.fullmatch(publisher):
        print('AdSense verification skipped: expected a publisher ID.')
        publisher = ''
    analytics=os.getenv('GCFI_GA4_MEASUREMENT_ID','').strip()
    if analytics and not re.fullmatch(r'G-[A-Z0-9]{6,14}',analytics):
        print('Analytics setup skipped: expected a GA4 measurement ID.')
        analytics=''
    link = os.getenv('GCFI_RAKUTEN_APPROVED_HTML', '')
    if link.strip():
        try:
            link = approved_link(link)
        except ValueError:
            print('Rakuten placement skipped: expected the original HTTPS text-only link.')
            link = ''
    else:
        link = ''

    world_release=(output/'world-sitemap.xml').is_file()
    if publisher or analytics:
        add_commercial_features(output, [], publisher, analytics)
    if world_release or publisher:
        publish_search_routes(output)
        if not world_release:
            publish_english(output)
        publish_growth_hub(output)
    analytics_note=('<p class="spaced">同意した場合に限り、Google Analyticsで閲覧、流入元、再訪、共有操作を集計します。</p>'
                    if analytics else '')
    write_page(output, 'privacy', 'プライバシー', '''
<section class="panel spaced" aria-labelledby="device"><h2 id="device">端末に保存される情報</h2>
<p>お気に入り、更新の確認履歴、共有操作の件数、手入力した集計値は、ご利用のブラウザー内に保存します。端末のサイトデータ設定から削除できます。</p></section>
<section class="panel" aria-labelledby="delivery"><h2 id="delivery">サイト配信と外部リンク</h2>
<p>GCFIはCloudflare Pagesでサイトを配信しています。配信に伴う情報の取り扱いは<a href="https://www.cloudflare.com/ja-jp/privacypolicy/">Cloudflareのプライバシーポリシー</a>をご確認ください。</p>
<p class="spaced">リンク先では各サイトのプライバシーポリシーが適用されます。現在のGCFIはGoogle AdSenseの広告配信タグを使用していません。</p>'''
               + analytics_note + '</section>')
    footer_links = '<a href="./privacy/">プライバシー</a>'
    if link:
        write_page(output, 'resources', '学習資料', '''
<section class="panel spaced" aria-labelledby="sponsorship"><h2 id="sponsorship">広告・PR</h2>
<p>以下のリンクを通じて、GCFIは楽天アフィリエイトから報酬を受け取る場合があります。</p>
<p class="spaced">''' + link + '</p></section>', follow=False)
        footer_links += ' · <a href="./resources/">広告・PR</a>'
    home = output / 'index.html'
    markup = home.read_text(encoding='utf-8')
    home.write_text(markup.replace('</footer>', f'<span>{footer_links}</span></footer>', 1), encoding='utf-8')
