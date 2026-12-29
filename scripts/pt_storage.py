"""Allowlist disposable PT outputs. Never walk arbitrary user-provided or legacy roots."""
import os
from pathlib import Path
import re
import stat

from pt_plan import PACK
from pt_snapshot import jar_hash


def identity(work):
    info = work.stat()
    return [info.st_dev, info.st_ino]


def discard_duplicate_inputs(records, item, cache):
    """Drop only private package downloads still reproducible byte-for-byte in the original cache."""
    work = Path(item['work'])
    if (work.parent != records.root / 'candidates' or work.resolve() != work or item.get('rejected')
            or item != records.get(f"packages/{item['serial']:08}.json")):
        raise ValueError('not a sealed candidate')
    downloads = Path(os.getenv('BC_PACKAGE_ARTIFACT_CACHE', Path.home() / '.cache/bc/packwiz-downloads'))
    removed = 0
    for local, original in ((work / '.cache/bc/packwiz-downloads', downloads), (work / 'inputs', cache)):
        if local.resolve() != local:
            raise ValueError('linked package cache')
        for path in local.rglob('*'):
            if (path.suffix != '.jar' or path.is_symlink() or not path.is_file()
                    or str(path) in item['proofs'] or path.resolve() != path):
                continue
            source = original / path.relative_to(local)
            if (source.is_file() and not source.is_symlink() and not source.resolve().is_relative_to(work)
                    and jar_hash(source) == jar_hash(path)):
                removed += path.stat().st_size
                path.unlink()
    return removed


def reclaimable(records, base, *, completed_results=None, protected=()):
    plan = records.get(base / 'plan.json')
    work = Path(plan['work'])
    if 'owned' not in plan or not work.is_dir():
        return
    if (work.parent != Path.home() / '.tmp' or not re.fullmatch(r'pt-sources-[\w-]+', work.name)
            or work.resolve() != work or identity(work) != plan['owned']):
        raise ValueError('unrecognized PT fixture root')
    retired = completed_results is not None
    if not retired:
        if not (records.root / base / 'summary.json').exists():
            return
        summary = records.get(base / 'summary.json')
        if summary['attempt'] != base.name or summary['serial'] != plan['serial']:
            raise ValueError('wrong fixture receipt')
        completed_results = summary['results']
    protected = set(protected)
    folders = []
    for name, result in completed_results.items():
        proofs = {Path(p) for p in result['proofs']}
        protected.update(proofs)
        if result['status'] != 'passed' or result['attempt'] != base.name:
            continue
        for proof in proofs:
            if proof.name != 'run.json':
                continue
            session = proof.parent
            if (session.parent.parent != work / PACK / 'generated/test-evidence' or session.name != name
                    or not re.fullmatch('pt-[0-9]+', session.parent.name)):
                raise ValueError('unknown session root')
            fixture = session / 'fixture'
            for install in (fixture / 'client', fixture / 'server/good-content-server'):
                folders.extend(install / target for target in ('mods', 'libraries', 'tacz', 'kubejs', 'world',
                                                               'Distant_Horizons_server_data'))
    # Keep all shared inputs on a failed attempt for incident diagnosis.
    if retired or summary['status'] in ('qualified', 'shadow', 'diagnostic-passed'):
        folders += [work / '.cache/bc/packwiz-downloads', work / 'inputs', work / 'celestial-compile-only']
        for repo in [work / PACK, *(work / 'mod_source').iterdir()]:
            folders.extend(repo / 'build' / sub for sub in ('classes', 'kotlin', 'tmp', 'generated'))
    for folder in folders:
        if not folder.is_dir():
            continue
        if folder.resolve() != folder or not folder.is_relative_to(work):
            raise ValueError('unsafe cleanup directory')
        for root, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = [d for d in dirs if d.lower() not in {'logs', 'crash-reports', 'backups', 'saves', '.git'}]
            for name in files:
                path = Path(root) / name
                if (path in protected or re.search('log|receipt|report|proof|evidence|crash|backup', name, re.I)
                        or path.suffix in ('.txt', '.jsonl', '.xml') or not stat.S_ISREG(path.lstat().st_mode)):
                    continue
                yield path


def inventory(records, base=None, *, apply=False, completed_results=None, protected=()):
    if apply and base is None:
        raise ValueError('cleanup requires a completed owned attempt')
    bases = [base] if base else [p.parent.relative_to(records.root) for kind in ('attempts', 'diagnostics')
                                for p in (records.root / kind).glob('*/plan.json')]
    rows = {}
    for location in bases:
        count = size = 0
        for file in reclaimable(records, location, completed_results=completed_results, protected=protected):
            size += file.stat().st_size
            count += 1
            if apply:
                file.unlink()
        rows[str(location)] = {'files': count, 'bytes': size}
    return rows
