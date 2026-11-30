"""Prepare a portable commercial-host artifact without creating accounts or deploying."""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
import shutil
from urllib.parse import quote, urlsplit

PUBLIC = 'https://mike05102.github.io/global-capital-flow-intelligence/'
HOSTS = {'hb.afl.rakuten.co.jp', 'afl.rakuten.co.jp', 'a.r10.to'}
SLOT_NAMES = {'rakuten':'楽天アフィリエイト','broker':'証券会社の広告','sponsor':'企業スポンサー'}
TEXT = {'.html','.json','.xml','.txt','.md','.webmanifest'}


def https_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in (None,443) or any(c.isspace() or ord(c)<32 or c in '<>\\' for c in value)):
        raise ValueError('Use an ordinary HTTPS URL')
    return parsed


def host_base(value):
    parsed = https_url(value)
    host = parsed.hostname
    if (host == 'github.io' or host.endswith('.github.io') or host == 'github.com'
            or parsed.query or parsed.fragment or parsed.path not in ('','/')):
        raise ValueError('Commercial artifacts require a separate HTTPS hosting origin')
    return value.rstrip('/')+'/'


def approved(config):
    if not config or config.get('owner_approved') is not True:
        raise ValueError('Commercial activation requires owner approval recorded in configuration')
    ads = config.get('placements',[])
    for item in ads:
        kind = item.get('kind')
        if (kind not in SLOT_NAMES or item.get('approved') is not True or not item.get('label','').strip()
                or not item.get('approval_ref','').strip()):
            raise ValueError('Each placement needs a recorded approval and a descriptive label')
        expires = item.get('expires')
        if expires and date.fromisoformat(expires) < date.today():
            raise ValueError('Advertising approval has expired')
        destination = https_url(item['url'])
        if kind=='rakuten' and destination.hostname not in HOSTS:
            raise ValueError('Use the original approved Rakuten affiliate link')
    pub = config.get('adsense_publisher')
    if pub and not re.fullmatch(r'pub-[0-9]{16}',pub):
        raise ValueError('Invalid AdSense publisher record')
    metrics = config.get('analytics')
    if metrics and not re.fullmatch(r'G-[A-Z0-9]{6,14}',metrics):
        raise ValueError('Invalid Google Analytics measurement identifier')
    return ads, pub, metrics


def add_commercial_features(root, ads, publisher, metrics):
    home = root/'index.html'
    markup = home.read_text(encoding='utf-8')
    if ads:
        links = ''.join(f'<li>{SLOT_NAMES[item["kind"]]} <a rel="sponsored noreferrer noopener" href="'
                        f'{escape(item["url"])}">{escape(item["label"])}</a></li>' for item in ads)
        ad = ('<aside class="panel" aria-label="広告・PR"><h2>広告・PR</h2>'
              '<p>広告リンクを通じて、GCFIが報酬を受け取る場合があります。</p><ul>'+links+'</ul></aside>')
        markup = markup.replace('</main>',ad+'</main>',1)
    if publisher:
        (root/'ads.txt').write_text(f'google.com, {publisher}, DIRECT, f08c47fec0942fa0\n',encoding='ascii')
        markup=markup.replace('</head>',f'<meta name="google-adsense-account" content="ca-{publisher}"></head>',1)
    home.write_text(markup,encoding='utf-8')
    if metrics:
        for file in root.rglob('index.html'):
            path=file.relative_to(root)
            if path.parts[0] in {'embed','measurement'}:
                continue
            tag=(f'<script type="module" src="{ "../"*len(path.parent.parts) or "./"}traffic.mjs" '
                 f'data-analytics="{metrics}"></script>')
            html=file.read_text(encoding='utf-8')
            file.write_text(html.replace('</head>',tag+'</head>',1),encoding='utf-8')


def prepare(source, output, base, *, config=None, activate=False):
    base=host_base(base)
    if output.exists():
        raise ValueError('Choose a new output directory')
    if not (source/'social.json').is_file() or not (source/'snapshot.json').is_file():
        raise ValueError('Use a verified production artifact')
    files=[file for file in source.rglob('*') if file.is_file()]
    if len(files)>20_000 or any(file.stat().st_size>25*1024*1024 for file in files):
        raise ValueError('Artifact exceeds Cloudflare Pages Free static limits')
    values=approved(config) if activate else None
    shutil.copytree(source,output)
    if activate:
        for file in output.rglob('*'):
            if file.is_file() and file.suffix in TEXT:
                text=file.read_text(encoding='utf-8')
                converted=text.replace(PUBLIC,base).replace(quote(PUBLIC,safe=''),quote(base,safe=''))
                if converted!=text:
                    file.write_text(converted,encoding='utf-8')
        add_commercial_features(output,*values)
    else:
        # The evaluation URL stays out of search while GitHub Pages remains canonical.
        (output/'_headers').write_text('/*\n  X-Robots-Tag: noindex, follow\n',encoding='utf-8')
        for file in output.rglob('index.html'):
            text=file.read_text(encoding='utf-8')
            if 'name="robots"' not in text:
                file.write_text(text.replace('</head>','<meta name="robots" content="noindex,follow"></head>',1),
                                encoding='utf-8')
    print(f'Portable asset directory: {output} ({len(files):,} input files)')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--base',required=True)
    parser.add_argument('--activate',action='store_true')
    parser.add_argument('--approved-config',type=Path)
    args=parser.parse_args()
    config=json.loads(args.approved_config.read_text()) if args.approved_config else None
    prepare(args.source,args.output,args.base,config=config,activate=args.activate)
