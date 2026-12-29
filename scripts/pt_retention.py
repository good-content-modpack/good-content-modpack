"""Retire disposable detached clones in place. Signed proof paths must never move."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

from pt_control import active, birth, mutex
from pt_plan import PACK, git
from pt_snapshot import jar_hash, pinned_jars
from pt_storage import identity, inventory


def register(records, control, work, role):
    state = control.state
    row = {k: state[k] for k in ('id', 'pid', 'birth', 'action')}
    row.update(work=str(work), owned=identity(work), role=role, sources=jar_hash(work / 'sources.json'))
    records.put(f"workspaces/{state['id']}/{role}.json", row)


def busy(work, owner):
    if owner.get('pid') and owner['pid'] != os.getpid():
        try:
            if birth(owner['pid']) == owner['birth']:
                return True
        except (FileNotFoundError, ProcessLookupError):
            pass
    # An orphaned child can outlive the runner. Never reclaim its checkout.
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            for link in (proc / 'cwd', *(proc / 'fd').iterdir()):
                try:
                    if Path(os.readlink(link)).is_relative_to(work):
                        return True
                except (FileNotFoundError, ProcessLookupError):
                    pass
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError:
            # systemd's protected PAM session keeper predates the workspace and
            # never runs PT workloads. Unknown unreadable processes block cleanup.
            try:
                parent = (proc / 'stat').read_text().rsplit(')', 1)[1].split()[1]
                if ((proc / 'comm').read_text().strip() == '(sd-pam)' and
                        (Path('/proc') / parent / 'comm').read_text().strip() == 'systemd' and
                        proc.stat().st_ctime < work.stat().st_ctime):
                    continue
            except (OSError, IndexError):
                pass
            return True
    return False


def check_root(work, row):
    if (work.parent != Path.home() / '.tmp' or not re.fullmatch(r'pt-sources-[\w-]+', work.name)
            or work.resolve() != work or not work.is_dir() or identity(work) != row['owned']
            or work.stat().st_uid != os.getuid() or work.stat().st_mode & 0o077):
        raise ValueError('unrecognized workspace identity')
    if row.get('sources') and jar_hash(work / 'sources.json') != row['sources']:
        raise ValueError('changed snapshot manifest')


def _relative(name):
    if not re.fullmatch('[a-z0-9-]+', name):
        raise ValueError('unrecognized source name')
    return Path(PACK) if name == PACK else Path('mod_source') / name


def inspect_clone(repo, live, commit, metadata, protected):
    """Only release Git-owned files. Never use git clean/reset or delete a checkout root."""
    dot = repo / '.git'
    if (repo.resolve() != repo or not dot.is_dir() or dot.is_symlink() or
            (dot / 'worktrees').exists() or (dot / 'objects/info/alternates').exists() or
            (dot / 'index.lock').exists() or not (dot / 'HEAD').read_text().strip() == commit or
            git(repo, 'rev-parse', '--show-toplevel') != str(repo) or git(repo, 'rev-parse', 'HEAD') != commit or
            git(repo, 'remote', 'get-url', 'origin') != git(live, 'remote', 'get-url', 'origin')):
        raise ValueError(f'not an independent detached PT clone: {repo.name}')
    refs = set(git(repo, 'for-each-ref', '--format=%(objectname)').splitlines()) | {commit}
    refs.update(git(repo, 'reflog', '--all', '--format=%H').splitlines())
    # Never delete a local branch, stash or detached commit not present in the source repository.
    present = subprocess.check_output(['git', '-C', str(live), 'cat-file', '--batch-check=%(objectname)'],
                                      input=''.join(f'{ref}\n' for ref in refs), text=True)
    if set(present.splitlines()) != refs:
        raise ValueError(f'unbacked Git history: {repo.name}')
    if git(repo, 'diff', '--cached', '--name-only'):
        raise ValueError(f'staged changes: {repo.name}')
    changed = set(filter(None, git(repo, 'diff', '--name-only', '-z', 'HEAD').split('\0')))
    for name in changed:
        path = repo / name
        if path not in metadata or jar_hash(path) != metadata[path]:
            raise ValueError(f'unexpected edits: {repo.name}/{name}')
    if any(p.is_relative_to(dot) for p in protected):
        raise ValueError('Git metadata referenced by evidence')
    files = []
    for name in filter(None, git(repo, 'ls-files', '-z').split('\0')):
        path = repo / name
        if path in protected or name.endswith(('.log', '.jsonl')):
            continue
        if not path.is_relative_to(repo) or '..' in path.parts or path.is_symlink() or not path.is_file():
            raise ValueError(f'unsafe tracked input: {name}')
        files.append(path)
    return files


def paired_diagnostic(records, base, plan):
    # The first provider-only run predates dual workspace registration. Its
    # signed plan nevertheless pins every provider path, commit and SHA-256.
    # Require *both* original snapshots, their identical refreshed indexes and
    # the full signed provider population. Never adopt a root from its name.
    if (base.parts[0] != 'diagnostics' or 'metadata' in plan or not plan.get('providers') or
            not (records.root / base / 'summary.json').is_file() or
            records.get(base / 'summary.json')['status'] != 'diagnostic-passed'):
        return None
    paths = {Path(row['artifact']).parent for row in plan['providers'].values()}
    if len(paths) != 1 or set(plan['providers']) != set(plan['commits']) - {PACK}:
        return None
    folder = paths.pop()
    source, test = folder.parent.parent, Path(plan['work'])
    if (source.parent != Path.home() / '.tmp' or folder != source / PACK / 'mods' or source == test or
            not source.is_dir() or folder.resolve() != folder):
        return None
    check_root(test, plan)
    owner = dict(work=str(source), role='provider', owned=identity(source), sources=jar_hash(test / 'sources.json'))
    check_root(source, owner)
    if any(jar_hash(source / PACK / name) != jar_hash(test / PACK / name) for name in ('index.toml', 'pack.toml')):
        return None
    expected = {}
    for name, row in plan['providers'].items():
        file = Path(row['artifact'])
        if row['commit'] != plan['commits'][name] or jar_hash(file) != row['sha256']:
            return None
        expected['mods/' + file.name] = row['sha256']
    if expected != pinned_jars(source / PACK):
        return None
    return owner


def candidates(records):
    owners, plans, protected = {}, {}, set()
    for path in (records.root / 'workspaces').glob('*/*.json'):
        row = records.get(path.relative_to(records.root))
        owners[row['work']] = row
    for kind in ('attempts', 'diagnostics'):
        for path in (records.root / kind).glob('*/plan.json'):
            base = path.parent.relative_to(records.root)
            plan = records.get(base / 'plan.json')
            for result in path.parent.glob('*/result.json'):
                row = records.get(result.relative_to(records.root))
                protected.update(Path(p) for p in row['proofs'])
            if 'owned' not in plan:
                continue  # no authenticated inode: never infer ownership from a directory name
            owners.setdefault(plan['work'], dict(work=plan['work'], owned=plan['owned'], role='verification'))
            plans[plan['work']] = (base, plan)
            if plan.get('provider_work'):
                plans[plan['provider_work']] = (base, plan)
            elif not (records.root / 'retired' / (Path(plan['work']).name + '.json')).exists():
                try:
                    peer = paired_diagnostic(records, base, plan)
                except (OSError, ValueError, KeyError):
                    peer = None
                if peer:
                    owners[peer['work']] = peer
                    plans[peer['work']] = (base, plan)
                    plan['metadata'] = {}
                    for name in ('pack.toml', 'index.toml'):
                        plan['metadata'][name] = jar_hash(Path(plan['work']) / PACK / name)
                        protected.update(Path(p) / PACK / name for p in (plan['work'], peer['work']))
            protected.update(Path(row['artifact']) for row in plan.get('providers', {}).values() if 'artifact' in row)
    return owners, plans, protected


def completed(records, base, plan, resolved):
    path = records.root / base
    summary = records.get(base / 'summary.json') if (path / 'summary.json').exists() else None
    end = records.get(base / 'end.json') if (path / 'end.json').exists() else {}
    results = {}
    for name in plan['order']:
        suite = base / name
        if (records.root / suite / 'result.json').exists():
            result = records.get(suite / 'result.json')
            if result['attempt'] != base.name or result['serial'] != plan['serial']:
                raise ValueError('mismatched suite identity')
            results[name] = result
        elif (records.root / suite / 'start.json').exists():
            return None
    if summary and (summary['attempt'] != base.name or summary['serial'] != plan['serial']):
        raise ValueError('mismatched terminal receipt')
    failures = {n for n, r in results.items() if r['status'] != 'passed'}
    if failures or (summary and summary['status'] == 'failed'):
        if not failures or not failures <= resolved:
            return None
    elif end.get('reason') not in (None, 'superseded', 'stopped'):
        return None
    elif summary and summary['status'] not in ('shadow', 'qualified', 'diagnostic-passed'):
        return None
    return results


class StorageBusy(BlockingIOError):
    pass


@contextmanager
def maintenance(root, *, owner=None):
    # An active.json check alone races admission. Hold the same flocks as the
    # runners, including for dry runs: walking fixtures can stall world saves.
    # Never queue for a peer while holding our own lane's release lock.
    with ExitStack() as locks:
        diagnostics = root / 'diagnostics'
        diagnostics.mkdir(mode=0o700, exist_ok=True)
        try:
            locks.enter_context(mutex(root / 'retention.lock', wait=False))
            for lane in (root, diagnostics):
                if owner is None or lane != owner.root:
                    locks.enter_context(mutex(lane / 'release.lock', wait=False))
        except BlockingIOError as error:
            raise StorageBusy('PT storage deferred: qualification, diagnostics or cleanup in progress') from error
        yield


def sweep(records, live, *, apply=False):
    with maintenance(records.root):
        return _sweep(records, live, apply)


def _sweep(records, live, apply):
    owners, plans, protected = candidates(records)
    history = list(records.history())
    for item in history:
        protected.update(Path(p) for p in item['proofs'])
    from pt_baseline import latest
    last = latest(records, history)
    passed = set()
    if last:
        summary = records.get(f"attempts/{last['attempt']}/summary.json")
        passed = {n for n, result in summary['results'].items() if result['status'] == 'passed'}
    running = [state for lane in (records.root, records.root / 'diagnostics') if (state := active(lane))]
    active_work = {state.get('work') for state in running}
    active_ids = {state['id'] for state in running}
    report = {}
    for location, owner in owners.items():
        work = Path(location)
        marker = Path('retired') / (work.name + '.json')
        if (records.root / marker).exists():
            continue
        base, plan = plans.get(location, (None, None))
        if location in active_work or owner.get('id') in active_ids:
            report[location] = 'active'
            continue
        try:
            check_root(work, owner)
            if busy(work, owner):
                report[location] = 'in use'
                continue
            metadata = {}
            if plan:
                resolved = passed if last and int(last['attempt']) > int(base.name) and last['serial'] >= plan['serial'] else set()
                results = completed(records, base, plan, resolved)
                if results is None:
                    report[location] = 'retained unresolved fixture'
                    continue
                commits = plan['commits']
                item = history[plan['serial'] - 1]
                for name in ('index.toml', 'pack.toml'):
                    metadata[work / PACK / name] = plan.get('metadata', {}).get(name) or item['proofs'][str(Path(item['work']) / PACK / name)]
            else:
                # Only bare snapshots abandoned before any builds/fixtures ran are eligible.
                if (work / 'inputs').exists() or (work / PACK / 'generated').exists():
                    report[location] = 'retained incomplete preparation'
                    continue
                commits = {n: c['commit'] for n, c in json.loads((work / 'sources.json').read_text())['sources']['components'].items()}
            if PACK not in commits or live.resolve().is_relative_to(work):
                raise ValueError('invalid checkout cohort')
            clones = {}
            for name, commit in commits.items():
                rel = _relative(name)
                repo = work / rel
                clones[repo] = inspect_clone(repo, live.parent / rel, commit, metadata, protected)
            row = {'checkouts': len(clones), 'tracked_files': sum(map(len, clones.values()))}
            if plan and owner['role'] == 'verification':
                row['payloads'] = inventory(records, base, apply=apply, completed_results=results, protected=protected)
            if apply:
                check_root(work, owner)
                if busy(work, owner):
                    raise ValueError('workspace became active')
                for repo, files in clones.items():
                    for path in files:
                        path.unlink()
                    shutil.rmtree(repo / '.git')
                records.put(marker, dict(row, work=location, owned=owner['owned']))
            report[location] = row
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
            report[location] = f'retained: {error}'
    return report


def automatic(records, live):
    try:
        report = sweep(records, live, apply=True)
        if report:
            print('PT checkout retirement:', report, flush=True)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f'PT retention deferred: {error}', file=sys.stderr, flush=True)
