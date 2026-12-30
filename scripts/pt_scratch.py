"""File-level retirement outside a complete verification checkout. Caller holds both lanes."""
import json
import os
from pathlib import Path
import re
import stat

from pt_inputs import key
from pt_plan import PACK, git
from pt_snapshot import jar_hash
from pt_storage import identity, iteration_files


def discard(files):
    for path, before in files.items():
        now = path.lstat()
        if (path.resolve() != path or now.st_nlink != 1 or now.st_dev != before.st_dev or
                now.st_ino != before.st_ino or now.st_ctime_ns != before.st_ctime_ns):
            raise ValueError('scratch changed during cleanup')
        path.unlink()


def stopped_install(records, base, plan, item, protected):
    """A stopped run has no summary. Trust only its own signed passing runtime results.

    Never retire the checkout, a world, shared inputs or any failed fixture here.
    """
    end = base / 'end.json'
    if (base.parts[0] != 'attempts' or not (records.root / end).is_file() or
            (records.root / base / 'summary.json').exists() or
            records.get(end) != {'attempt': base.name, 'reason': 'stopped'} or item.get('rejected')):
        return {}
    work = Path(plan['work'])
    files = {}
    for name in plan['order']:
        result = base / name / 'result.json'
        if not (records.root / result).exists():
            continue
        row = records.get(result)
        if row['status'] != 'passed' or row['attempt'] != base.name:
            continue
        for p in row['proofs']:
            proof = Path(p)
            if proof.name != 'run.json':
                continue
            session = proof.parent
            if (session.parent.parent != work / PACK / 'generated/test-evidence' or session.name != name or
                    not re.fullmatch(r'pt-[0-9]+', session.parent.name) or row['serial'] != plan['serial'] or
                    row['fingerprint'] != key(plan['inputs'][name]) or
                    records.get(base / name / 'start.json')['inputs'] != plan['inputs'][name] or
                    any(Path(f).resolve() != Path(f) or jar_hash(Path(f)) != h for f, h in row['proofs'].items())):
                raise ValueError('unverified stopped session')
            run = json.loads(proof.read_bytes())
            fixture = session / 'fixture'
            if (run.get('schema') != 'bc.session_run.v2' or run.get('status') != 'passed' or
                    run.get('run_id') != session.parent.name or run.get('tier') != name or
                    run.get('fixture') != str(fixture) or run.get('candidates') != item['pair']):
                raise ValueError('stopped session identity mismatch')
            cutoff = (records.root / result).stat().st_mtime_ns
            for side in ('client', 'heat-peer', 'server/good-content-server'):
                for sub in ('mods', 'libraries'):
                    folder = fixture / side / sub
                    if folder.resolve() != folder:
                        raise ValueError('linked stopped installation')
                    for path in folder.rglob('*.jar'):
                        info = path.lstat()
                        if (path not in protected and path.resolve() == path and info.st_nlink == 1 and
                                info.st_ctime_ns < cutoff and info.st_dev == work.stat().st_dev and
                                info.st_uid == os.getuid() and stat.S_ISREG(info.st_mode) and
                                not {'backups', 'saves', 'world', 'logs', 'playerdata'} & set(path.parts)):
                            files[path] = info
    return files


def package_outputs(records, item, protected, replacement, busy, apply):
    """Compact only superseded, retained packages. Their Git trees back source review."""
    work = Path(item['work'])
    serial = item['serial']
    marker = Path('package-scratch') / f'{serial:08}.json'
    if (not replacement or serial >= replacement['serial'] or not item.get('typed') or
            item['components'][PACK]['version'] == replacement['components'][PACK]['version'] or
            (records.root / marker).exists() or os.path.lexists(records.root / 'pins' / str(serial))):
        return None
    owned = identity(work)
    # package_inputs already verified the private root and signed consumption.
    # Never sweep files added or modified after sealing, or any tracked build tree.
    sealed = (records.root / 'consumed' / f'{serial:08}.json').stat().st_mtime_ns
    commits = {}
    for name, component in item['components'].items():
        if name == PACK:
            continue
        if not re.fullmatch('[a-z0-9-]+', name):
            raise ValueError('unsafe package repository')
        repo = work / 'mod_source' / name
        if (repo.resolve() != repo or not (repo / '.git').is_dir() or (repo / '.git').is_symlink() or
                git(repo, 'rev-parse', 'HEAD') != component['commit'] or
                git(repo, 'ls-tree', 'HEAD', '--', 'build') or git(repo, 'ls-files', '--', 'build')):
            continue
        commits[name] = component['commit']
    plan = dict(provider_work=str(work), commits=commits, typed=item['typed'])
    files = iteration_files(work, plan, {}, protected, retired_at=sealed, build_only=True)
    stats = dict(files=len(files), bytes=sum(v.st_size for v in files.values()))
    if apply:
        if (identity(work) != owned or work.resolve() != work or busy(work, {}) or
                os.path.lexists(records.root / 'pins' / str(serial))):
            raise ValueError('package became active or pinned')
        discard(files)
        records.put(marker, dict(stats, original=key(item), owned=owned, replacement=replacement['serial']))
    return stats
