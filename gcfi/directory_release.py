"""Reuse an exact published edition for a directory-only release."""
import json
from pathlib import Path
import re
from shutil import copyfile
from subprocess import check_output
import sys
import tarfile

from gcfi import fund_directory
from gcfi.cloudflare import FILE_LIMIT, download

ASSETS = ('fund-directory.mjs','fund-directory-model.mjs','japan-links.mjs','open-etf.mjs','terminal.css')
SCOPE = {f'web/{name}' for name in ASSETS} | {
    '.github/workflows/update.yml','gcfi/directory_release.py','gcfi/fund_directory.py',
    'tests/fund-directory.test.mjs','REQUIREMENTS.md','ACCEPTANCE_TESTS.md','DEVELOPMENT_STATUS.md',
}


def restore(archive, output, previous, revision):
    if not all(re.fullmatch(r'[a-f0-9]{40}', value) for value in (previous,revision)):
        raise ValueError('Release revisions must be full commit IDs')
    changed = set(check_output(['git','diff','--name-only',previous,revision], text=True).splitlines())
    if changed - SCOPE:
        raise ValueError('The published data edition has unrelated code changes')
    public = json.loads(download(f'snapshot.json?directory_base={previous}', FILE_LIMIT))
    output.mkdir()
    with tarfile.open(archive) as release:
        release.extractall(output, members=(entry for entry in release
                                            if entry.name.removeprefix('./').split('/')[0]!='cloudflare-export'),
                           filter='data')
    marker = output/'snapshot.json'
    snapshot = json.loads(marker.read_bytes())
    if snapshot != public or snapshot['revision'] != previous:
        raise ValueError('The artifact must match the current published edition')
    etfs = json.loads((output/'etf-open.json').read_bytes())
    fund_directory.export_brokers(output, etfs)
    for name in ASSETS:
        copyfile(Path('web')/name, output/name)
    fund_directory.write(marker, {**snapshot,'revision':revision})
    print(f'Directory only: reused data and media from {previous[:7]}', flush=True)


if __name__ == '__main__':
    archive, output, previous, revision = sys.argv[1:]
    restore(Path(archive),Path(output),previous,revision)
