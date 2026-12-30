"""Allowlist disposable PT outputs. Never walk arbitrary user-provided or legacy roots."""
import json
import os
from pathlib import Path
import re
import stat

from pt_inputs import key
from pt_plan import PACK
from pt_snapshot import jar_hash


def identity(work):
    info = work.stat()
    return [info.st_dev, info.st_ino]


def discard_duplicate_inputs(records, item, cache):
    return duplicate_inputs(records, item, cache, apply=True)['bytes']


def duplicate_inputs(records, item, cache, *, apply=False, protected=(), check=None):
    """Preview or drop only private JARs still reproducible in an independent cache."""
    work = Path(item['work'])
    if (work.parent != records.root / 'candidates' or work.resolve() != work or item.get('rejected')
            or item != records.get(f"packages/{item['serial']:08}.json")):
        raise ValueError('not a sealed candidate')
    downloads = Path(os.getenv('BC_PACKAGE_ARTIFACT_CACHE', Path.home() / '.cache/bc/packwiz-downloads'))
    if records.get(f"consumed/{item['serial']:08}.json") != key(item):
        raise ValueError('package consumption mismatch')
    protected = set(protected) | {Path(p) for p in item['proofs']}
    report = {'files': 0, 'bytes': 0, 'skipped': {}}

    def skip(reason):
        counts = report['skipped']
        counts[reason] = counts.get(reason, 0) + 1

    def unchanged(before, after):
        # Reading for SHA-256 can legitimately update atime.
        return (before.st_dev == after.st_dev and before.st_ino == after.st_ino
                and before.st_ctime_ns == after.st_ctime_ns and before.st_size == after.st_size)

    checked = False
    for local, original in ((work / '.cache/bc/packwiz-downloads', downloads), (work / 'inputs', cache)):
        if local.resolve() != local:
            raise ValueError('linked package cache')
        for path in local.rglob('*.jar'):
            source = original / path.relative_to(local)
            if path in protected:
                skip('protected')
                continue
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.resolve() != path
                    or info.st_uid != os.getuid() or info.st_dev != work.stat().st_dev):
                skip('shared or unsafe input')
                continue
            if not source.is_file():
                skip('cache missing')
                continue
            if (source.resolve() != source or source.is_relative_to(records.root)
                    or source.is_relative_to(Path.home() / '.tmp') or source.samefile(path)):
                skip('not an independent cache')
                continue
            cached = source.stat()
            if cached.st_size != info.st_size or jar_hash(source) != jar_hash(path):
                skip('cache differs')
                continue
            if not checked:
                if check:
                    check()
                checked = True
            if apply:
                if (not unchanged(info, path.lstat()) or not unchanged(cached, source.stat())
                        or path.resolve() != path or source.resolve() != source):
                    raise ValueError('dependency changed during cleanup')
                path.unlink()
            report['files'] += 1
            report['bytes'] += info.st_size
    return report


def resolved_sessions(records, base, plan, name):
    # Failed suites don't have passing proofs. Require the original attempt log,
    # generated session identity and exact candidate pair, not a folder name.
    log = records.root / base / name / 'execution.log'
    if not log.is_file() or log.resolve() != log:
        return
    pair = records.get(f"packages/{plan['serial']:08}.json")['pair']
    root = Path(plan['work']) / PACK / 'generated/test-evidence'
    for receipt in root.glob(f'pt-*/{name}/run.json'):
        if receipt.resolve() != receipt:
            raise ValueError('linked session')
        session = receipt.parent
        data = json.loads(receipt.read_bytes())
        if (data.get('schema') == 'bc.session_run.v2' and data.get('tier') == name
                and data.get('status') in ('failed', 'passed') and data.get('run_id') == session.parent.name
                and data.get('fixture') == str(session / 'fixture') and data.get('candidates') == pair):
            with log.open('rb') as stream:
                if any(str(session).encode() in line for line in stream):
                    yield receipt


def reclaimable(records, base, *, completed_results=None, protected=(), resolved=False):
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
        if result['attempt'] != base.name:
            continue
        if result['status'] != 'passed':
            if not retired or not resolved:
                continue
            proofs = set(resolved_sessions(records, base, plan, name))
        for proof in proofs:
            if proof.name != 'run.json':
                continue
            session = proof.parent
            if (session.parent.parent != work / PACK / 'generated/test-evidence' or session.name != name
                    or not re.fullmatch('pt-[0-9]+', session.parent.name)):
                raise ValueError('unknown session root')
            fixture = session / 'fixture'
            for install in (fixture / 'client', fixture / 'heat-peer', fixture / 'server/good-content-server'):
                folders.extend(install / target for target in ('mods', 'libraries', 'tacz', 'kubejs', 'world',
                                                               'resourcepacks', 'defaultconfigs', 'config',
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


def inventory(records, base=None, *, apply=False, completed_results=None, protected=(), resolved=False):
    if apply and base is None:
        raise ValueError('cleanup requires a completed owned attempt')
    bases = [base] if base else [p.parent.relative_to(records.root) for kind in ('attempts', 'diagnostics')
                                for p in (records.root / kind).glob('*/plan.json')]
    rows = {}
    for location in bases:
        count = size = 0
        for file in reclaimable(records, location, completed_results=completed_results, protected=protected,
                                resolved=resolved):
            size += file.stat().st_size
            count += 1
            if apply:
                file.unlink()
        rows[str(location)] = {'files': count, 'bytes': size}
    return rows
