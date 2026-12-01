"""Build the ad-free Cloudflare mirror from the verified public GitHub Pages release."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

from gcfi.commercial import PUBLIC, prepare
from gcfi.distribution import GOOGLE_VERIFICATION_FILE, validate_release
from gcfi.monetization import configure_preview

CLOUDFLARE = 'https://global-capital-flow-intelligence.pages.dev/'
EXPORT = 'cloudflare-export'
RELAY = 'https://raw.githubusercontent.com/Mike05102/global-capital-flow-intelligence/refs/heads/pages-mirror-transfer/'
PART_SIZE = 20 * 1024 * 1024
FILE_LIMIT = 25 * 1024 * 1024
FILE_COUNT = 20_000
SITE_LIMIT = 250 * 1024 * 1024
INLINE_LIMIT = 64 * 1024
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')
HOOK = re.compile(r'https://api\.cloudflare\.com/client/v4/pages/webhooks/deploy_hooks/[A-Za-z0-9_-]+')
OVERLAY_FILES = {'gcfi/monetization.py','tests/test_monetization.py','DEVELOPMENT_STATUS.md','DISTRIBUTION_OPERATIONS.md',
                 'gcfi/live_check.py','gcfi/cloudflare.py','tests/test_cloudflare.py','.github/workflows/update.yml'}
GITHUB_COMPARE = 'https://api.github.com/repos/Mike05102/global-capital-flow-intelligence/compare/'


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
        remote = {}
        with tarfile.open(fileobj=stream,mode='w:xz',preset=3) as archive:
            for path in sorted(source.rglob('*')):
                name = path.relative_to(source)
                if not path.is_file() or name.parts[0] == EXPORT:
                    continue
                size = path.stat().st_size
                if path.is_symlink() or size>FILE_LIMIT:
                    raise ValueError('The public release contains an unsupported Cloudflare asset')
                if size>INLINE_LIMIT:
                    remote[name.as_posix()]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':size}
                else:
                    archive.add(path,arcname=name.as_posix(),recursive=False)
        stream.seek(0)
        parts = []
        while chunk := stream.read(PART_SIZE):
            digest = hashlib.sha256(chunk).hexdigest()
            (destination/f'{digest}.bin').write_bytes(chunk)
            parts.append({'sha256': digest, 'bytes':len(chunk)})
    if not 0 < len(parts) <= 6:
        raise ValueError('Cloudflare export exceeds the bounded transfer allowance')
    index = {'schema':2, 'revision':revision, 'built_at':snapshot['built_at'], 'parts':parts, 'remote':remote}
    (destination/'index.json').write_text(json.dumps(index, separators=(',', ':')), encoding='utf-8')
    bundled = sum(part['bytes'] for part in parts)
    print(f'Packed release {revision[:7]} in {len(parts)} parts ({bundled:,} bytes) with {len(remote)} direct assets', flush=True)


def download(path, limit, *, origin=PUBLIC):
    request = Request(origin+path, headers={'User-Agent':'GCFI Cloudflare Pages build'})
    with urlopen(request, timeout=25) as reply:
        body = reply.read(limit+1)
    if not body or len(body)>limit:
        raise ValueError('Cloudflare source asset has an unexpected length')
    return body


@lru_cache(maxsize=8)
def only_overlay_changes(published, checked_out):
    request = Request(GITHUB_COMPARE+published+'...'+checked_out,
                      headers={'User-Agent':'GCFI Cloudflare Pages build','Accept':'application/vnd.github+json'})
    with urlopen(request,timeout=15) as reply:
        result = json.loads(reply.read(2 * 1024 * 1024))
    files = result['files']
    return (result['status']=='ahead' and 0<len(files)<300
            and all(row['filename'] in OVERLAY_FILES
                    and row.get('previous_filename',row['filename']) in OVERLAY_FILES for row in files))


def fetch_bundle(expected=None):
    # Match both read-only URLs to avoid mixing data editions when a CDN refreshes.
    stamp = str(time.time_ns())
    path = f'{EXPORT}/index.json?check={stamp}'
    relay = False
    try:
        index = json.loads(download(path,FILE_LIMIT))
    except HTTPError as error:
        if error.code != 404:
            raise
        # A Pages release can omit the export when the artifact budget is full.
        index = json.loads(download(path,FILE_LIMIT,origin=RELAY))
        relay = True
    if (index['schema'] not in (1,2) or not SHA.fullmatch(index['revision'])
            or not 0<len(index['parts'])<=6):
        raise ValueError('Invalid Cloudflare export manifest')
    if expected and index['revision']!=expected and not only_overlay_changes(index['revision'],expected):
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
        path = f'{EXPORT}/{digest}.bin'
        data = download(path,size,origin=RELAY) if relay else download(path,size)
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Cloudflare bundle checksum mismatch')
        archive.write(data)
    archive.seek(0)
    return index, archive


def check_member(name, size, names):
    path = PurePosixPath(name)
    if (not path.parts or path.is_absolute() or path.as_posix()!=name or '\\' in name or '..' in path.parts
            or path.parts[0] in {'.git', EXPORT} or name in names or not 0<=size<=FILE_LIMIT):
        raise ValueError('Cloudflare bundle contains an unsafe or oversized asset')
    names.add(name)


def checked_size(outputs):
    if len(outputs)+2>FILE_COUNT or sum(outputs.values())>SITE_LIMIT:
        raise ValueError('Cloudflare bundle exceeds the free file count or site allowance')


def extract(archive, output, schema=1, remote=None):
    names = set()
    sizes = {}
    remote = remote if remote is not None else {}
    for name, entry in remote.items():
        digest, size = entry['sha256'], entry['bytes']
        if not DIGEST.fullmatch(digest) or type(size) is not int or size<=INLINE_LIMIT:
            raise ValueError('Invalid direct Cloudflare asset')
        check_member(name,size,names)
        sizes[name]=size
    if schema==2:
        with tarfile.open(fileobj=archive,mode='r:xz') as bundle:
            files = bundle.getmembers()
            for entry in files:
                if not entry.isfile():
                    raise ValueError('Cloudflare bundle contains an unsupported member')
                check_member(entry.name,entry.size,names)
                sizes[entry.name]=entry.size
            checked_size(sizes)
            bundle.extractall(output,filter='data')
        return
    with ZipFile(archive) as bundle:
        files = bundle.infolist()
        for entry in files:
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if kind not in (0,stat.S_IFREG) or entry.is_dir():
                raise ValueError('Cloudflare bundle contains an unsupported member')
            check_member(entry.filename,entry.file_size,names)
            sizes[entry.filename]=entry.file_size
        checked_size(sizes)
        bundle.extractall(output)


def fetch_direct(remote, output):
    def get_asset(name, entry):
        digest, size = entry['sha256'], entry['bytes']
        route=f'{quote(name,safe="/")}?sha256={digest}'
        for attempt in range(3):
            try:
                data=download(route,size)
                break
            except HTTPError as error:
                delay=error.headers.get('Retry-After','')
                if (attempt==2 or error.code not in {408,429,500,502,503,504}
                        or delay and (not delay.isdecimal() or int(delay)>15)):
                    raise
                time.sleep(max(2**attempt,int(delay or '0')))
            except (URLError, TimeoutError, ConnectionError):
                if attempt==2:
                    raise
                time.sleep(2**attempt)
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError(f'Direct Cloudflare asset checksum mismatch: {name}')
        file=output/name
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(data)

    with ThreadPoolExecutor(max_workers=10) as pool:
        for task in [pool.submit(get_asset,name,entry) for name,entry in remote.items()]:
            task.result()


def stage(index, archive, output):
    with tempfile.TemporaryDirectory() as work:
        source = Path(work)
        remote = index.get('remote',{})
        extract(archive,source,index['schema'],remote)
        fetch_direct(remote,source)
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
        production = os.getenv('CF_PAGES_BRANCH')=='main'
        world_release = (source/'world-sitemap.xml').is_file()
        if world_release:
            from gcfi.world_site import verify
            verify(source)
        prepare(source, output, CLOUDFLARE)
        if production:
            if world_release:
                (output/'sitemap.xml').write_bytes((output/'world-sitemap.xml').read_bytes())
            configure_preview(output)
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
        if err.code==304 and equivalent_publications():
            print('Cloudflare Pages already serves the verified GitHub Pages data edition.')
            return
        raise SystemExit(f'Cloudflare Pages deploy hook returned HTTP {err.code}') from None
    except (OSError, ValueError):
        raise SystemExit('Cloudflare Pages deploy hook was not accepted') from None
    print('Cloudflare Pages accepted a data-only build.')


def equivalent_publications():
    identities=[]
    edition=os.getenv('GCFI_PUBLIC_REVISION') or os.getenv('GITHUB_SHA') or ''
    freshness=edition if SHA.fullmatch(edition) else str(int(time.time()))
    try:
        for base in (PUBLIC,CLOUDFLARE):
            request=Request(base+f'snapshot.json?revision={freshness}',
                            headers={'Cache-Control':'no-cache','User-Agent':'GCFI publication check'})
            with urlopen(request,timeout=12) as result:
                release=json.load(result)
                identities.append((release['revision'],release['built_at']))
        revision,built_at=identities[0]
        return (identities[0]==identities[1] and bool(SHA.fullmatch(revision)) and bool(built_at)
                and (not SHA.fullmatch(edition) or revision==edition))
    except (OSError, ValueError, KeyError, TypeError):
        return False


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
