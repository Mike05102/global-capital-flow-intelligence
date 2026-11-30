"""Build the ad-free Cloudflare mirror from the verified public GitHub Pages release."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from gcfi.commercial import PUBLIC, prepare
from gcfi.distribution import GOOGLE_VERIFICATION_FILE, validate_release

CLOUDFLARE = 'https://global-capital-flow-intelligence.pages.dev/'
EXPORT = 'cloudflare-export'
PART_SIZE = 20 * 1024 * 1024
FILE_LIMIT = 25 * 1024 * 1024
FILE_COUNT = 20_000
SITE_LIMIT = 250 * 1024 * 1024
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')
HOOK = re.compile(r'https://api\.cloudflare\.com/client/v4/pages/webhooks/deploy_hooks/[A-Za-z0-9_-]+')


def read_json(path):
    return json.loads(path.read_bytes())


def pack(source, destination):
    snapshot = read_json(source/'snapshot.json')
    revision = snapshot['revision']
    if not SHA.fullmatch(revision or ''):
        raise ValueError('The export must come from a committed GitHub Pages build')
    etfs = read_json(source/'etf-open.json')
    validate_release(etfs, lambda name: (source/name).read_bytes(), with_media=True)
    destination.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryFile() as stream:
        with ZipFile(stream, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
            for path in sorted(source.rglob('*')):
                name = path.relative_to(source)
                if path.is_file() and name.parts[0] != EXPORT:
                    archive.write(path, name.as_posix())
        stream.seek(0)
        parts = []
        while chunk := stream.read(PART_SIZE):
            digest = hashlib.sha256(chunk).hexdigest()
            (destination/f'{digest}.bin').write_bytes(chunk)
            parts.append({'sha256': digest, 'bytes':len(chunk)})
    if not 0 < len(parts) <= 6:
        raise ValueError('Cloudflare export exceeds the bounded transfer allowance')
    index = {'schema':1, 'revision':revision, 'built_at':snapshot['built_at'], 'parts':parts}
    (destination/'index.json').write_text(json.dumps(index, separators=(',', ':')), encoding='utf-8')
    print(f'Packed verified release {revision[:7]} for Cloudflare in {len(parts)} parts', flush=True)


def download(path, limit):
    request = Request(PUBLIC+path, headers={'User-Agent':'GCFI Cloudflare Pages build'})
    with urlopen(request, timeout=25) as reply:
        body = reply.read(limit+1)
    if not body or len(body)>limit:
        raise ValueError('Cloudflare source asset has an unexpected length')
    return body


def fetch_bundle(expected=None):
    # Match both read-only URLs to avoid mixing data editions when a CDN refreshes.
    stamp = str(time.time_ns())
    index = json.loads(download(f'{EXPORT}/index.json?check={stamp}',8192))
    if (index['schema']!=1 or not SHA.fullmatch(index['revision'])
            or not 0<len(index['parts'])<=6):
        raise ValueError('Invalid Cloudflare export manifest')
    if expected and index['revision']!=expected:
        raise ValueError('Waiting for the checked-out commit to finish its GitHub Pages build')
    served = json.loads(download(f'snapshot.json?check={stamp}',FILE_LIMIT))
    if (served['revision'],served['built_at']) != (index['revision'],index['built_at']):
        raise ValueError('GitHub Pages is still rolling out its latest data edition')
    # Construct asset URLs only from validated fixed-length hashes.
    archive = io.BytesIO()
    for part in index['parts']:
        digest, size = part['sha256'], part['bytes']
        if not DIGEST.fullmatch(digest) or type(size) is not int or not 0<size<=PART_SIZE:
            raise ValueError('Invalid Cloudflare bundle part')
        data = download(f'{EXPORT}/{digest}.bin',size)
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Cloudflare bundle checksum mismatch')
        archive.write(data)
    archive.seek(0)
    return index, archive


def extract(archive, output):
    names = set()
    total = 0
    with ZipFile(archive) as bundle:
        files = bundle.infolist()
        if len(files)+2>FILE_COUNT:
            raise ValueError('Cloudflare bundle exceeds the free file count')
        for entry in files:
            name = entry.filename
            path = PurePosixPath(name)
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (not path.parts or path.is_absolute() or path.as_posix()!=name or '\\' in name or '..' in path.parts
                    or path.parts[0] in {'.git', EXPORT} or kind not in (0, stat.S_IFREG)
                    or entry.is_dir() or name in names or entry.file_size>FILE_LIMIT):
                raise ValueError('Cloudflare bundle contains an unsafe or oversized asset')
            names.add(name)
            total += entry.file_size
        if total>SITE_LIMIT:
            raise ValueError('Cloudflare bundle exceeds the site size allowance')
        bundle.extractall(output)


def stage(index, archive, output):
    with tempfile.TemporaryDirectory() as work:
        source = Path(work)
        extract(archive, source)
        snapshot = read_json(source/'snapshot.json')
        if (snapshot['revision'],snapshot['built_at']) != (index['revision'],index['built_at']):
            raise ValueError('Cloudflare bundle does not match the public manifest')
        etfs = read_json(source/'etf-open.json')
        validate_release(etfs, lambda name:(source/name).read_bytes(), deep=True, with_media=True)
        for name in (GOOGLE_VERIFICATION_FILE,'ads.txt'):
            (source/name).unlink(missing_ok=True)
        home = source/'index.html'
        markup = home.read_text(encoding='utf-8')
        if any(mark in markup for mark in ('google-adsense-account','rel="sponsored','data-analytics=')):
            raise ValueError('The source page contains an advertising or analytics integration')
        markup = re.sub(r'<meta name="(?:google-site-verification|msvalidate\.01)" content="[^"]+">', '', markup)
        home.write_text(markup, encoding='utf-8')
        prepare(source, output, CLOUDFLARE)
        # Cloudflare otherwise falls back to index.html for nonexistent URLs.
        (output/'404.html').write_text('<!doctype html><html lang="ja"><meta charset="utf-8">'
                                       '<title>ページが見つかりません | GCFI</title>'
                                       '<h1>ページが見つかりません</h1><p><a href="/">GCFIトップ</a></p></html>',
                                       encoding='utf-8')
    print(f'Cloudflare preview assembled from GitHub Pages {index["revision"][:7]}',flush=True)


def build(output, expected=None, wait_seconds=720):
    if expected and not SHA.fullmatch(expected):
        raise ValueError('Invalid checked-out commit')
    stop = time.monotonic()+wait_seconds
    last = None
    while True:
        try:
            index, archive = fetch_bundle(expected)
        except (OSError, ValueError, KeyError, TypeError) as err:
            message = str(err)
            if time.monotonic() >= stop:
                raise SystemExit(f'Cloudflare export unavailable: {message}') from err
            if message != last:
                print(message,flush=True)
                last=message
            time.sleep(min(15, max(0,stop-time.monotonic())))
        else:
            stage(index, archive, output)
            return


def trigger():
    url = os.getenv('GCFI_CLOUDFLARE_DEPLOY_HOOK','')
    if not url:
        print('Cloudflare data-only synchronization is awaiting an approved deploy hook.')
        return
    if not HOOK.fullmatch(url):
        raise SystemExit('Invalid Cloudflare Pages deploy hook format')
    try:
        with urlopen(Request(url,data=b'',method='POST'),timeout=15) as result:
            if result.status not in (200,201,202):
                raise ValueError('The hook did not accept the build')
    except HTTPError as err:
        raise SystemExit(f'Cloudflare Pages deploy hook returned HTTP {err.code}') from None
    except (OSError, ValueError):
        raise SystemExit('Cloudflare Pages deploy hook was not accepted') from None
    print('Cloudflare Pages accepted a data-only build.')


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    pack_args = commands.add_parser('pack')
    pack_args.add_argument('source',type=Path)
    pack_args.add_argument('destination',type=Path)
    build_args = commands.add_parser('build')
    build_args.add_argument('--output',type=Path,default=Path('dist-cloudflare'))
    build_args.add_argument('--wait-seconds',type=int,default=720)
    commands.add_parser('hook')
    args = parser.parse_args()
    if args.command=='pack':
        pack(args.source,args.destination)
    elif args.command=='build':
        build(args.output, os.getenv('CF_PAGES_COMMIT_SHA'), args.wait_seconds)
    else:
        trigger()


if __name__=='__main__':
    main()
