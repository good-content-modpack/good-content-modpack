"""Disposable parts of a sealed candidate. Never alter the consumption chain."""
import os
from pathlib import Path
import re
import shutil
import stat

from pt_inputs import key, tree
from pt_plan import PACK
from pt_snapshot import jar_hash
from pt_storage import identity


BUILD_OUTPUTS = ('classes', 'generated', 'kotlin', 'resources', 'tmp', 'createMcpToSrg',
                 'downloadMcpConfig', 'downloadMCMeta', 'extractSrg', 'reobfJar', 'plainJar', 'libs')


def generated(repo, protected, typed=False):
    for sub in BUILD_OUTPUTS:
        path = repo / 'build' / sub
        if not path.is_dir() or (typed and sub == 'classes'):
            continue
        if path.resolve() != path or path.stat().st_dev != repo.stat().st_dev:
            raise ValueError('unsafe build output')
        for parent, dirs, files in os.walk(path):
            dirs[:] = [d for d in dirs if d not in ('logs', 'backups', 'saves', 'world', 'crash-reports', '.git', 'test-results')]
            for name in files:
                file = Path(parent) / name
                if file.lstat().st_dev != repo.stat().st_dev:
                    raise ValueError('foreign mount inside build output')
                if (file not in protected and file.suffix not in ('.log', '.jsonl', '.txt', '.xml', '.patch', '.diff')
                        and stat.S_ISREG(file.lstat().st_mode) and file.stat().st_uid == os.getuid()):
                    yield file


def expire(records, item, live, protected, consumers, *, apply, busy, inspect_clone, relative, checkouts_only=False):
    work = Path(item['work'])
    if (item != records.get(f"packages/{item['serial']:08}.json")
            or key(item) != records.get(f"consumed/{item['serial']:08}.json")
            or work.parent != records.root / 'candidates' or work.resolve() != work
            or not re.fullmatch(r'pt-sources-[\w-]+', work.name) or work.stat().st_mode & 0o077
            or work.stat().st_uid != os.getuid() or live.resolve().is_relative_to(work)
            or item['schema'] != 'gc.pt.packaged.v1' or (item.get('rejected') and not checkouts_only) or busy(work, {})):
        raise ValueError('unrecognized or busy sealed workspace')
    pair = item['pair']
    folder = Path(pair['client']).parent.parent
    marker = folder / 'package-ready.json'
    if (folder.parent != work / PACK / 'dist' or str(marker) not in item['proofs']
            or marker.resolve() != marker or jar_hash(marker) != item['proofs'][str(marker)]):
        raise ValueError('invalid package binding')
    retired = Path('package-checkouts') / f"{item['serial']:08}"
    journal = retired if checkouts_only else Path('disposals') / retired.name
    binding = {'identity': key(item), 'owned': identity(work), 'pair': pair}
    compact = (records.root / retired / 'done.json').exists()
    if compact:
        if (records.get(retired / 'intent.json') != binding or records.get(retired / 'done.json') != binding
                or any(os.path.lexists(work / relative(n) / '.git') for n in item['components'])):
            raise ValueError('retired checkout replaced')
        if checkouts_only:
            return {}
    started = (records.root / journal / 'intent.json').exists()
    if started and records.get(journal / 'intent.json') != binding:
        raise ValueError('disposal identity changed')
    zips = []
    for side in ('client', 'server'):
        p = folder / side / 'good-content.zip'
        if (p.resolve() != p or str(p) != pair[side] or item['proofs'][str(p)] != pair[side + '_sha256']
                or (not checkouts_only and p in consumers)):
            raise ValueError('shared or unsafe pair')
        if started and not checkouts_only and not p.exists():
            continue
        if not p.is_file() or p.stat().st_nlink != 1 or jar_hash(p) != pair[side + '_sha256']:
            raise ValueError('changed archive')
        if not checkouts_only:
            zips.append(p)
    if (records.root / journal / 'done.json').exists():
        if not started or zips or records.get(journal / 'done.json') != binding:
            raise ValueError('invalid disposal receipt')
        return {'files': 0, 'bytes': 0}
    for p, sha in item['proofs'].items():
        if p not in (pair['client'], pair['server']) and (Path(p).resolve() != Path(p) or jar_hash(Path(p)) != sha):
            raise ValueError('changed package proof')
    for name, digest in item['typed'].items():
        if tree(work / relative(name) / 'build/classes/java/main') != digest:
            raise ValueError('changed typed provider')
    meta = {work / PACK / n: item['proofs'][str(work / PACK / n)] for n in ('pack.toml', 'index.toml')}
    clones, files = {}, []
    # The Git metadata check scans this set per repository. Only paths in this workspace can match.
    protected = {p for p in protected if p.is_relative_to(work)}
    for name, component in item['components'].items():
        rel = relative(name)
        repo = work / rel
        if repo.resolve() != repo:
            raise ValueError('linked package checkout')
        if not ((started or compact) and not os.path.lexists(repo / '.git')):
            # Rejection keeps the prior canonical component, not the checkout that produced the conflict.
            frozen = item.get('rejected', {}).get(name, component)
            clones[repo] = inspect_clone(repo, live.parent / rel, frozen['commit'], meta, protected)
            if name in item['typed'] and any(p.is_relative_to(repo / 'build/classes') for p in clones[repo]):
                raise ValueError('tracked typed provider')
        if not checkouts_only:
            files.extend(generated(repo, protected, name in item['typed']))
    files = sorted(set(files).difference(*clones.values()))
    row = {'checkouts': len(clones), 'tracked_files': sum(map(len, clones.values())),
           'files': len(files) + len(zips), 'bytes': sum(p.stat().st_size for p in files + zips)}
    if apply:
        if (busy(work, {}) or identity(work) != binding['owned'] or work.resolve() != work
                or os.path.lexists(records.root / 'pins' / str(item['serial']))):
            raise ValueError('workspace became active or pinned')
        if not started:
            records.put(journal / 'intent.json', binding)
        for file in files:
            file.unlink()
        for repo, paths in clones.items():
            for file in paths:
                file.unlink()
            shutil.rmtree(repo / '.git')
        for path in zips:
            if path.resolve() != path or jar_hash(path) != item['proofs'][str(path)]:
                raise ValueError('archive changed during retirement')
            path.unlink()
        records.put(journal / 'done.json', binding)
    return row
