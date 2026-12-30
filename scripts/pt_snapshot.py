"""Isolate committed PT inputs, excluding ignored build outputs and previous evidence."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

from pt_plan import git, PACK


def jar_hash(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('missing or unsafe artifact')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pinned_jars(pack):
    mods = json.loads((pack / 'gradle/active-custom-mods.json').read_text())['mods']
    required = {'mods/' + m['artifact'] for m in mods}
    if len(required) != len(mods) or any(not re.fullmatch(r'mods/[A-Za-z0-9._+-]+\.jar', f) for f in required):
        raise ValueError('invalid artifact names')
    index = tomllib.loads((pack / 'index.toml').read_text())
    pins = {}
    for entry in index['files']:
        name = entry['file']
        if not name.endswith('.jar'):
            continue
        if name not in required or name in pins or entry.get('hash-format', index.get('hash-format')) != 'sha256':
            raise ValueError(f'unexpected, duplicate or unpinned JAR: {name}')
        pins[name] = entry['hash']
    if required != pins.keys():
        raise ValueError(f'missing artifact pins: {sorted(required - pins.keys())}')
    return pins


def freeze(pack, report, parent=None, *, records=None):
    if report['blockers']:
        raise ValueError('cannot snapshot blocked sources')
    destination = Path(tempfile.mkdtemp(prefix='pt-sources-', dir=parent or Path.home() / '.tmp'))
    # Register the private inode before the first clone. A crash before sources.json
    # otherwise leaves a multi-GB checkout indistinguishable from a user directory.
    if records is not None:
        info = destination.stat()
        records.put(f'preparations/{destination.name}.json', dict(
            work=str(destination), owned=[info.st_dev, info.st_ino],
            commits={n: c['commit'] for n, c in report['components'].items()}))
    print(f'Snapshot directory: {destination}', file=sys.stderr)
    for name, source in report['components'].items():
        relative = Path(PACK) if name == PACK else Path('mod_source') / name
        root = destination / relative
        root.parent.mkdir(exist_ok=True)
        subprocess.run(['git', 'clone', '-q', '--no-checkout', '--no-hardlinks', '--',
                        str(pack.parent / relative), str(root)], check=True)
        git(root, 'remote', 'set-url', 'origin', source['origin'])
        git(root, 'checkout', '-q', '--detach', source['commit'])
        if git(root, 'rev-parse', 'HEAD') != source['commit'] or git(root, 'status', '--porcelain=v1'):
            raise ValueError(f'{name}: clone does not match selected source')
        if any(line.startswith(('120000 ', '160000 ')) for line in git(root, 'ls-files', '--stage').splitlines()):
            raise ValueError(f'{name}: unreviewed symlink or submodule in source')
    frozen = destination / PACK
    pins = pinned_jars(frozen)
    errors = []
    for name, expected in pins.items():
        try:
            src, dst = pack / name, frozen / name
            if src.parent.is_symlink() or jar_hash(src) != expected:
                raise ValueError('source artifact differs from frozen index')
            dst.parent.mkdir(exist_ok=True)
            with src.open('rb') as reader, dst.open('xb') as writer:
                shutil.copyfileobj(reader, writer)
            if jar_hash(dst) != expected:
                raise ValueError('artifact changed during copy')
        except (OSError, ValueError) as error:
            errors.append(f'{name}: {error}')
    if errors:
        raise ValueError('\n'.join(errors))
    if git(frozen, 'status', '--porcelain=v1'):
        raise ValueError('copying baseline artifacts changed the pack tree')
    snapshot = {'schema': 'gc.pt.sources.v1', 'sources': report, 'bundled_sha256': pins}
    with (destination / 'sources.json').open('x') as output:
        json.dump(snapshot, output, indent=2, sort_keys=True)
    return destination
