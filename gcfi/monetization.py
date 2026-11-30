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
        if not url.startswith(PUBLIC):
            raise ValueError('Unexpected source sitemap URL')
        route = url[len(PUBLIC):]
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

def configure_preview(output):
    """Only Cloudflare production calls this after mirroring the data release."""
    publisher = os.getenv('GCFI_ADSENSE_PUBLISHER', '').strip().removeprefix('ca-')
    if publisher and not PUBLISHER.fullmatch(publisher):
        print('AdSense verification skipped: expected a publisher ID.')
        publisher = ''
    link = os.getenv('GCFI_RAKUTEN_APPROVED_HTML', '')
    if link.strip():
        try:
            link = approved_link(link)
        except ValueError:
            print('Rakuten placement skipped: expected the original HTTPS text-only link.')
            link = ''
    else:
        link = ''

    if publisher:
        add_commercial_features(output, [], publisher, None)
        publish_search_routes(output)
    write_page(output, 'privacy', 'プライバシー', '''
<section class="panel spaced" aria-labelledby="device"><h2 id="device">端末に保存される情報</h2>
<p>お気に入り、更新の確認履歴、共有操作の件数、手入力した集計値は、ご利用のブラウザー内に保存します。端末のサイトデータ設定から削除できます。</p></section>
<section class="panel" aria-labelledby="delivery"><h2 id="delivery">サイト配信と外部リンク</h2>
<p>GCFIはCloudflare Pagesでサイトを配信しています。配信に伴う情報の取り扱いは<a href="https://www.cloudflare.com/ja-jp/privacypolicy/">Cloudflareのプライバシーポリシー</a>をご確認ください。</p>
<p class="spaced">リンク先では各サイトのプライバシーポリシーが適用されます。現在のGCFIはGoogle AdSenseの広告配信タグを使用していません。</p></section>''')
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
