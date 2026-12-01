"""Check complete requirement traceability before generating a release."""
import argparse
import re
import subprocess
from pathlib import Path

REQUIREMENTS = 'REQUIREMENTS.md'
STATUS = 'DEVELOPMENT_STATUS.md'
ACCEPTANCE = 'ACCEPTANCE_TESTS.md'
LEDGERS = {REQUIREMENTS, STATUS, ACCEPTANCE}
ID = re.compile(r'G(?:0[1-9]|1[012345])-\d{2}')
GROUPS = {f'G{i:02}' for i in range(1, 16)}
OUTCOMES = {'一部': '部分試験のみ', '未着手': '未実施', '適合': '適合確認', '完了': '合格'}


def read_table(text, name):
    index = 1 if name == ACCEPTANCE else 0
    size = {REQUIREMENTS: 2, STATUS: 9, ACCEPTANCE: 4}[name]
    entries = {}
    for line in text.splitlines():
        if not line.startswith('|'):
            continue
        row = [cell.strip() for cell in line.strip('|').split('|')]
        if not row[0].startswith(('G0', 'G1', 'AT-G')):
            continue
        if len(row) != size or not all(row) or not ID.fullmatch(row[index]):
            raise ValueError(f'Invalid row in {name}: {line}')
        key = row[index]
        if key in entries or (name == ACCEPTANCE and row[0] != f'AT-{key}'):
            raise ValueError(f'Duplicate or mismatched identifier {key} in {name}')
        entries[key] = row
    return entries


def validate(root):
    ledger = {name: read_table((root / name).read_text(), name) for name in LEDGERS}
    requirements = set(ledger[REQUIREMENTS])
    if {key.split('-')[0] for key in requirements} != GROUPS:
        raise ValueError('Requirements must cover exactly G01–G15')
    for name in (STATUS, ACCEPTANCE):
        if requirements != set(ledger[name]):
            raise ValueError(f'{name}: missing {requirements - set(ledger[name])}, extra {set(ledger[name]) - requirements}')
    totals = {state: 0 for state in OUTCOMES}
    for key, row in ledger[STATUS].items():
        state = row[1]
        if state not in OUTCOMES or ledger[ACCEPTANCE][key][3] != OUTCOMES[state]:
            raise ValueError(f'{key}: implementation status and acceptance outcome disagree')
        totals[state] += 1
        paths = re.findall(r'`([^`]+)`', row[2])
        if state in {'一部', '適合', '完了'} and not paths:
            raise ValueError(f'{key}: implementation path missing')
        if any(not (root / path).is_file() or not (root / path).resolve().is_relative_to(root.resolve())
               for path in paths):
            raise ValueError(f'{key}: invalid implementation path')
        if state == '完了' and (row[7] not in {'なし', '解決済み'} or not re.search(r'https://', row[8])):
            raise ValueError(f'{key}: complete requires a resolved gap and linked evidence')
    return totals


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True, text=True).stdout


def validate_commits(root, base, head):
    if not re.fullmatch(r'[0-9a-f]{40}', base) or base == '0' * 40:
        raise ValueError('Commit audit requires the previous push commit')
    for revision in git(root, 'rev-list', '--reverse', f'{base}..{head}').splitlines():
        paths = set(git(root, 'diff-tree', '--no-commit-id', '-m', '--name-only', '-r', revision).splitlines())
        tracked = any(path.startswith(('gcfi/', 'web/', 'data/', 'tests/', '.github/')) or path in
                      {REQUIREMENTS, ACCEPTANCE, 'requirements.txt'} for path in paths)
        if tracked and STATUS not in paths:
            raise ValueError(f'{revision[:8]}: update {STATUS} for implementation or requirement changes')
        parent = f'{revision}^1'
        for name in LEDGERS & paths:
            try:
                before = read_table(git(root, 'show', f'{parent}:{name}'), name)
            except subprocess.CalledProcessError:
                continue  # Initial introduction of the ledger.
            after = read_table(git(root, 'show', f'{revision}:{name}'), name)
            if deleted := before.keys() - after.keys():
                raise ValueError(f'{revision[:8]} deleted fixed IDs in {name}: {sorted(deleted)}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base')
    parser.add_argument('--head', default='HEAD')
    args = parser.parse_args()
    root = Path.cwd()
    totals = validate(root)
    if args.base:
        validate_commits(root, args.base, args.head)
    print(f'Audited {sum(totals.values())} requirements across G01–G15: {totals}')


if __name__ == '__main__':
    main()
