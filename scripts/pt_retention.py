"""Retire disposable detached clones in place. Signed proof paths must never move."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

import pt_disposal
import pt_lifecycle
import pt_scratch
from pt_candidate import validate_files
from pt_control import active, birth, mutex
from pt_inputs import key
from pt_plan import PACK, git
from pt_snapshot import jar_hash, pinned_jars
from pt_storage import duplicate_inputs, identity, inventory, iteration_files, verified_copies


def register(records, control, work, role):
    state = control.state
    row = {k: state[k] for k in ('id', 'pid', 'birth', 'action')}
    row.update(work=str(work), owned=identity(work), role=role, sources=jar_hash(work / 'sources.json'))
    records.put(f"workspaces/{state['id']}/{role}.json", row)


def session_keeper(proc):
    # A reboot replaces the user manager even when old PT checkouts survive.
    # Verify the protected PAM helper's parent and scope, not its age or name alone.
    pid = (proc / 'stat').read_text().rsplit(')', 1)[1].split()[1]
    parent = proc.parent / pid
    uid = os.getuid()
    scope = f'0::/user.slice/user-{uid}.slice/user@{uid}.service/init.scope'
    return ((proc / 'comm').read_text().strip() == '(sd-pam)' and
            (proc / 'cmdline').read_bytes().rstrip(b'\0') == b'(sd-pam)' and
            parent.stat().st_uid == uid and (parent / 'exe').readlink() == Path('/usr/lib/systemd/systemd') and
            (parent / 'cmdline').read_bytes() == b'/usr/lib/systemd/systemd\0--user\0' and
            (parent / 'cgroup').read_text().strip() == (proc / 'cgroup').read_text().strip() == scope)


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
            # Unknown unreadable processes still block cleanup.
            try:
                if session_keeper(proc):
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
            protected.update(Path(row['artifact']) for row in plan.get('providers', {}).values() if 'artifact' in row)
            if 'owned' not in plan:
                continue  # no authenticated inode: never infer ownership from a directory name
            owners.setdefault(plan['work'], dict(work=plan['work'], owned=plan['owned'], role='verification'))
            if plan['work'] in plans or owners[plan['work']]['owned'] != plan['owned']:
                raise ValueError('ambiguous verification workspace')
            plans[plan['work']] = (base, plan)
            if plan.get('provider_work'):
                if plan['provider_work'] in plans:
                    raise ValueError('shared provider workspace')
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
    return owners, plans, protected


def fresh_passes(records, last, required):
    """Only actual executions bound to the latest promotion can close an incident."""
    attempt = last['attempt']
    base = Path('attempts') / attempt
    plan = records.get(base / 'plan.json')
    summary = records.get(base / 'summary.json')
    if (summary['schema'] != 'gc.pt.qualification.v1' or summary['status'] not in ('shadow', 'qualified')
            or summary['attempt'] != attempt or summary['serial'] != last['serial'] or plan['serial'] != last['serial']
            or summary['identity'] != last['identity'] or summary['failures'] or summary['unrun']
            or plan['commits'] != last['commits'] or set(plan['order']) != set(summary['results'])):
        return False
    for name in required:
        result = summary['results'].get(name)
        if (not result or result['status'] != 'passed' or result['attempt'] != attempt
                or result['serial'] != last['serial'] or plan['inputs'][name]['suite'] != name
                or records.receipt(name, key(plan['inputs'][name])) != result):
            return False
    return True


def confirmed_repairs(records, base, plan, required, replacement):
    """Only a pair of isolated confirmations of this exact failure on the sealed repair.

    This permits scratch retirement, not disposal of failed installations or package pairs.
    """
    from pt_retry import _confirmation, relevant
    if set(pt_lifecycle.incident(records, base, plan)['issues']) != required:
        return False
    commits = {name: row['commit'] for name, row in replacement['components'].items()}
    changed = {n for n, c in commits.items() if n in plan['commits'] and c != plan['commits'][n]}
    for name in required:
        later = sorted((path.parent.parent.relative_to(records.root)
                        for lane in ('attempts', 'diagnostics')
                        for path in (records.root / lane).glob(f'*/{name}/start.json')
                        if int(path.parent.parent.name) > int(base.name)), key=lambda p: int(p.name), reverse=True)[:2]
        if len(later) != 2 or any(p.parts[0] != 'diagnostics' for p in later):
            return False
        fingerprints = [_confirmation(records, p, name, base, commits, replacement['serial']) for p in later]
        if not fingerprints[0] or fingerprints[0] != fingerprints[1]:
            return False
        inputs = records.get(later[0] / 'plan.json')['inputs'][name]
        if not relevant(name, plan['inputs'][name], inputs, changed):
            return False
    return True


def completed(records, base, plan, last, replacement=None):
    path = records.root / base
    summary = records.get(base / 'summary.json') if (path / 'summary.json').exists() else None
    end = records.get(base / 'end.json') if (path / 'end.json').exists() else {}
    results, orphaned = {}, set()
    for name in plan['order']:
        suite = base / name
        if (records.root / suite / 'result.json').exists():
            result = records.get(suite / 'result.json')
            if result['attempt'] != base.name or result['serial'] != plan['serial']:
                raise ValueError('mismatched suite identity')
            results[name] = result
        elif (records.root / suite / 'start.json').exists():
            start = records.get(suite / 'start.json')
            if (summary or end or not start.get('inputs') or start['inputs'] != plan.get('inputs', {}).get(name)
                    or start['inputs'].get('suite') != name):
                return None
            orphaned.add(name)
    if summary and (summary['attempt'] != base.name or summary['serial'] != plan['serial']):
        raise ValueError('mismatched terminal receipt')
    required = {n for n, r in results.items() if r['status'] != 'passed'}
    if orphaned:
        # No invented terminal receipt. Keep every generated file, and require
        # fresh coverage for unrun work too, not just the interrupted suite.
        required.update(set(plan['order']) - results.keys())
    elif not summary and not end:
        return None  # insufficient evidence to distinguish a missing start from an abandoned plan
    decision = pt_lifecycle.reviewed(records, base, plan)
    if decision:
        pass  # Storage only: a reviewed incident need not wait for unrelated qualification.
    elif required or (summary and summary['status'] == 'failed'):
        if (not required or not last or int(last['attempt']) <= int(base.name) or last['serial'] < plan['serial']
                or not fresh_passes(records, last, required)):
            if (not replacement or not required or orphaned or
                    any(results[n]['status'] != 'failed' for n in required) or
                    not confirmed_repairs(records, base, plan, required, replacement)):
                return None
    elif end.get('reason') not in (None, 'superseded', 'stopped'):
        return None
    elif summary and summary['status'] not in ('shadow', 'qualified', 'diagnostic-passed'):
        return None
    if orphaned:
        # Revalidate an orphan's original results even with explicit disposition.
        for name, result in results.items():
            inputs = records.get(base / name / 'start.json')['inputs']
            if (inputs != plan['inputs'][name] or inputs['suite'] != name or key(inputs) != result['fingerprint']
                    or (result['status'] == 'passed' and not result['proofs'])
                    or any(jar_hash(Path(p)) != digest for p, digest in result['proofs'].items())):
                return None
    return results, bool(orphaned)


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


def sweep(records, live, *, apply=False, report_unmanaged=False):
    with maintenance(records.root):
        return _sweep(records, live, apply, report_unmanaged=report_unmanaged)


def package_inputs(records, item, protected, *, apply):
    work = Path(item['work'])
    if (item.get('schema') != 'gc.pt.packaged.v1' or not re.fullmatch(r'pt-sources-[\w-]+', work.name)
            or not work.is_dir() or work.stat().st_uid != os.getuid() or work.stat().st_mode & 0o077):
        raise ValueError('unrecognized package workspace')
    # Package records predate inode registration. Bind the private root to its
    # signed package marker and both signed indexes, not just a directory name.
    marker = Path(item['pair']['client']).parent.parent / 'package-ready.json'
    if marker.parent.parent != work / PACK / 'dist':
        raise ValueError('wrong package marker root')
    if busy(work, {}):
        raise StorageBusy('package in use')

    def recheck():
        # Empty historical caches need no package proof reads (in particular no ZIP scans).
        for path in (marker, work / PACK / 'pack.toml', work / PACK / 'index.toml'):
            if path.resolve() != path or str(path) not in item['proofs']:
                raise ValueError('changed package identity')
        for side in ('client', 'server'):
            archive = marker.parent / side / 'good-content.zip'
            if str(archive) != item['pair'][side] or item['proofs'][str(archive)] != item['pair'][side + '_sha256']:
                raise ValueError('wrong package archive')
        validate_files(item)
        if busy(work, {}):
            raise StorageBusy('package became active')

    return duplicate_inputs(records, item, Path.home() / '.cache/good-content/pt',
                            apply=apply, protected=protected, check=recheck)


def package_proofs(history, protected):
    seen = set()
    for item in history:
        if item['work'] in seen:
            raise ValueError('shared package workspace')
        seen.add(item['work'])
        protected.update(Path(p) for p in item['proofs'])


def new_package_inputs(records, item):
    _, _, protected = candidates(records)
    package_proofs(records.history(), protected)
    return package_inputs(records, item, protected, apply=True)['bytes']


def retirement_intent(records, work, owner, commits):
    # An interrupted sweep can leave whole repositories already retired. Never
    # infer that from an absent .git: require the original authenticated intent.
    path = Path('retirement-intents') / (work.name + '.json')
    expected = dict(work=str(work), owned=owner['owned'], commits=key(commits))
    started = (records.root / path).exists()
    if started and records.get(path) != expected:
        raise ValueError('changed retirement identity')
    return path, expected, started


def unfinished_freezes(records, live, protected, known, apply, report):
    # Only clones completed before the snapshot manifest was written. No build
    # outputs, untracked files or directories without an authenticated identity.
    for path in (records.root / 'preparations').glob('*.json'):
        row = records.get(path.relative_to(records.root))
        work = Path(row['work'])
        done = Path('retired-preparations') / path.name
        if (row['work'] in known or (records.root / done).exists() or
                os.path.lexists(work / 'sources.json') or not work.exists()):
            continue
        try:
            if (work.name != path.stem or not re.fullmatch(r'pt-sources-[\w-]+', work.name) or
                    work.parent not in (records.root / 'candidates', Path.home() / '.tmp') or
                    work.resolve() != work or identity(work) != row['owned'] or work.stat().st_mode & 0o077 or
                    work.stat().st_uid != os.getuid() or live.resolve().is_relative_to(work) or busy(work, {}) or
                    any(os.path.lexists(work / p) for p in ('inputs', 'versions.json', PACK + '/generated', PACK + '/dist'))):
                raise ValueError('unrecognized or busy partial snapshot')
            clones = {}
            for name, commit in row['commits'].items():
                rel = _relative(name)
                repo = work / rel
                if os.path.lexists(repo / '.git'):
                    clones[repo] = inspect_clone(repo, live.parent / rel, commit, {}, protected)
            stats = dict(checkouts=len(clones), tracked_files=sum(map(len, clones.values())))
            if apply:
                if (busy(work, {}) or work.resolve() != work or identity(work) != row['owned'] or
                        os.path.lexists(work / 'sources.json')):
                    raise ValueError('snapshot changed during cleanup')
                remove_clones(clones)
                records.put(done, dict(stats, preparation=key(row)))
            report[str(work)] = stats
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
            report[str(work)] = f'retained: {error}'


def remove_clones(clones):
    for repo, paths in clones.items():
        for path in paths:
            path.unlink()
        shutil.rmtree(repo / '.git')


def reproduction_scratch(records, history, live, protected, apply, report):
    sealed = {item['work'] for item in history}
    for path in (records.root / 'reproductions').glob('*.json'):
        row = records.get(path.relative_to(records.root))
        work = Path(row['work'])
        marker = Path('retired-reproductions') / path.name
        if (records.root / marker).exists():
            continue
        try:
            number = row['serial']
            if (work.name != path.stem or not re.fullmatch(r'pt-sources-[\w-]+', work.name) or
                    str(work) in sealed or work.parent != records.root / 'candidates' or work.resolve() != work or
                    work.stat().st_uid != os.getuid() or work.stat().st_mode & 0o077 or identity(work) != row['owned'] or
                    live.resolve().is_relative_to(work) or not 1 <= number <= len(history) or
                    key(history[number - 1]) != row['original'] or history[number - 1].get('rejected') or
                    jar_hash(work / 'sources.json') != row['sources'] or busy(work, {}) or
                    os.path.lexists(records.root / 'pins' / str(number))):
                raise ValueError('unrecognized, pinned or busy reproduction')
            proofs = {Path(p) for p in row['proofs']}
            if any(not p.is_relative_to(work) or p.resolve() != p or jar_hash(p) != row['proofs'][str(p)] for p in proofs):
                raise ValueError('changed reproduction evidence')
            meta = {work / PACK / n: row['proofs'][str(work / PACK / n)] for n in ('pack.toml', 'index.toml')}
            intent, binding, started = retirement_intent(records, work, row, row['commits'])
            clones = {}
            for name, commit in row['commits'].items():
                rel = _relative(name)
                repo = work / rel
                if not started or os.path.lexists(repo / '.git'):
                    clones[repo] = inspect_clone(repo, live.parent / rel, commit, meta, protected | proofs)
            plan = dict(row, provider_work=str(work))
            cutoff = path.stat().st_mtime_ns
            exclude = protected.union(proofs, *clones.values())
            files = iteration_files(work, plan, {}, exclude, retired_at=cutoff, build_only=True)

            def recheck():
                if (busy(work, {}) or work.resolve() != work or identity(work) != row['owned'] or
                        os.path.lexists(records.root / 'pins' / str(number))):
                    raise ValueError('reproduction became active or pinned')

            stats = verified_copies(records, work, Path.home() / '.cache/good-content/pt', exclude,
                                    apply, recheck, cutoff=cutoff)
            stats.update(checkouts=len(clones), tracked_files=sum(map(len, clones.values())),
                         iteration=dict(files=len(files), bytes=sum(v.st_size for v in files.values())))
            if apply:
                recheck()
                if not started:
                    records.put(intent, binding)
                pt_scratch.discard(files)
                remove_clones(clones)
                records.put(marker, dict(stats, reproduction=key(row)))
            report[str(work)] = stats
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
            report[str(work)] = f'retained: {error}'


def spare_inputs(records, work, owner, receipt, protected, apply):
    """Only pre-terminal dependency copies, never runtime installations or outputs."""
    def check():
        if (work.resolve() != work or identity(work) != owner['owned'] or str(work) != owner['work']
                or work.stat().st_uid != os.getuid() or work.stat().st_mode & 0o077
                or not re.fullmatch(r'pt-sources-[\w-]+', work.name) or busy(work, {})):
            raise ValueError('unrecognized or busy cache owner')

    check()
    return verified_copies(records, work, Path.home() / '.cache/good-content/pt', protected,
                           apply, check, cutoff=(records.root / receipt).stat().st_mtime_ns, dependencies_only=True)


def failed_build_inputs(records, managed, protected, apply, report):
    import hmac
    prefix = 'build failed; retained '
    for end in (records.root / 'invocations/attempts').glob('*/end.json'):
        receipt = end.relative_to(records.root)
        event = records.get(receipt)
        reason = event.get('reason') or ''
        if (event.get('phase') != 'packaging' or event.get('status') != 'failed'
                or not reason.startswith(prefix)):
            continue
        work = Path(reason[len(prefix):])
        if (work.parent != records.root / 'candidates' or str(work) in managed
                or not work.exists() or work.resolve() != work):
            continue
        try:
            prep = records.get(f'preparations/{work.name}.json')
            request = work / 'failed-request.json'
            if request.resolve() != request:
                raise ValueError('linked failed request')
            # pt_candidate renames the original signed request without re-signing it.
            doc = json.loads(request.read_text())
            if (not hmac.compare_digest(doc['mac'], records.sign('pending.json', doc['data']))
                    or doc['data']['work'] != str(work)):
                raise ValueError('unbound failed request')
            stats = spare_inputs(records, work, prep, receipt, protected, apply)
            report[str(work)] = dict(stats, retained='retained: failed packaging evidence')
        except (ValueError, KeyError, TypeError, OSError) as error:
            report[str(work)] = f'retained: {error}'


def _sweep(records, live, apply, *, report_unmanaged=False):
    if (records.root / 'pending.json').exists():
        return {'pending': 'retained: recover pending package first'}
    running = [state for lane in (records.root, records.root / 'diagnostics') if (state := active(lane))]
    if running:
        return {state.get('work') or state['id']: 'active' for state in running}
    owners, plans, protected = candidates(records)
    history = list(records.history())
    consumers = protected.copy()
    package_proofs(history, protected)
    from pt_baseline import latest
    last = latest(records, history)
    if last and (not last['attempt'].isdigit() or records.get(f"promotions/{last['attempt']}.json") != key(last)):
        raise ValueError('promotion attempt mismatch')
    report = {}
    keep = pt_lifecycle.keep_pairs(records, history)
    expiring = [i for i in history if i['serial'] not in keep and not
                (records.root / 'disposals' / f"{i['serial']:08}" / 'done.json').exists()]
    if expiring:
        for item in history:
            if item['serial'] in keep and not item.get('rejected') and item.get('pair'):
                validate_files(item)
    latest_pair = next((i for i in reversed(history) if not i.get('rejected')), None)
    managed = set(owners) | {item['work'] for item in history}
    managed.update(str(records.root / 'candidates' / p.stem) for p in (records.root / 'reproductions').glob('*.json'))
    known = managed | {plan['work'] for _, plan in pt_lifecycle.plans(records)}
    unfinished_freezes(records, live, protected, known, apply, report)
    failed_build_inputs(records, known, protected, apply, report)
    if report_unmanaged:
        # List unmatched names only. Neither a legacy plan nor a directory prefix
        # authorizes inspecting its payload or assuming ownership.
        for root in (records.root / 'candidates', Path.home() / '.tmp'):
            for work in root.glob('pt-sources-*'):
                if str(work) not in managed and not (records.root / 'retired-preparations' / (work.name + '.json')).exists():
                    report.setdefault(str(work), 'retained: unmanaged snapshot; manual review only')
    reproduction_scratch(records, history, live, protected, apply, report)
    for item in history:
        location = item['work']
        if Path(location).parent != records.root / 'candidates':
            continue  # never adopt legacy roots
        try:
            if item['serial'] not in keep:
                shared = consumers.union(*(map(Path, other['proofs']) for other in history if other is not item))
                report[location] = pt_disposal.expire(records, item, live, protected, shared, apply=apply,
                                                       busy=busy, inspect_clone=inspect_clone, relative=_relative)
                continue
            if item.get('rejected'):
                report[location] = {'retained': 'retained: rejected candidate'}
            else:
                report[location] = package_inputs(records, item, protected, apply=apply)
                scratch = pt_scratch.package_outputs(records, item, protected, latest_pair, busy, apply)
                if scratch:
                    report[location]['iteration'] = scratch
            # Source review, build reuse and publication select the latest candidate only.
            # Retained pairs still need their original proofs, providers and ZIPs, not 53 clones.
            if (latest_pair and item['serial'] < latest_pair['serial'] and item.get('pair')
                    and not os.path.lexists(records.root / 'pins' / str(item['serial']))):
                stats = pt_disposal.expire(records, item, live, protected, consumers, apply=apply,
                                           busy=busy, inspect_clone=inspect_clone, relative=_relative,
                                           checkouts_only=True)
                if stats:
                    report[location].update(checkouts=stats['checkouts'], tracked_files=stats['tracked_files'])
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
            report[location] = f'retained: {error}'
    for location, owner in owners.items():
        work = Path(location)
        disposal = pt_lifecycle.optional(records, Path('workspace-disposals') / (work.name + '.json'))
        if disposal:
            if (disposal['work'] != location or disposal['owned'] != owner['owned'] or os.path.lexists(work)):
                report[location] = 'retained: disposed workspace identity conflict'
            continue
        marker = Path('retired') / (work.name + '.json')
        rollover = Path('iteration-cleanup') / marker.name
        retired = (records.root / marker).exists()
        base, plan = plans.get(location, (None, None))
        try:
            replacement = None
            if plan and latest_pair and 1 <= plan['serial'] < latest_pair['serial']:
                old = history[plan['serial'] - 1]
                if os.path.lexists(records.root / 'pins' / str(plan['serial'])):
                    report[location] = 'retained: pinned version'
                    continue
                if (not old.get('rejected') and old.get('components') and latest_pair.get('components') and
                        old['components'][PACK]['version'] != latest_pair['components'][PACK]['version']):
                    replacement = latest_pair
            if retired:
                if owner['role'] == 'provider' and plan:
                    prior = records.get(marker)
                    if prior['owned'] != owner['owned'] or prior['work'] != location:
                        raise ValueError('provider retirement identity changed')
                    check_root(work, owner)
                    stats = spare_inputs(records, work, owner, marker, protected, apply)
                    if stats['files']:
                        report[location] = stats
                if not replacement or (records.root / rollover).exists():
                    continue
                prior = records.get(marker)
                if (prior['work'] != location or prior['owned'] != owner['owned'] or
                        ('payloads' not in prior and owner['role'] != 'provider')):
                    continue  # orphans, bare snapshots and unbound roots are never backfilled
            check_root(work, owner)
            if busy(work, owner):
                report[location] = 'in use'
                continue
            metadata = {}
            if plan:
                completion = completed(records, base, plan, last, replacement)
                if completion is None:
                    report[location] = 'retained unresolved fixture'
                    serial = plan['serial']
                    terminal = base / 'summary.json'
                    if (not retired and (records.root / terminal).is_file()
                            and not os.path.lexists(records.root / 'pins' / str(serial))
                            and records.get(terminal)['status'] == 'failed'):
                        stats = spare_inputs(records, work, owner, terminal, protected, apply)
                        if stats['files']:
                            report[location] = dict(stats, retained='retained unresolved fixture')
                    done = Path('stopped-installs') / (work.name + '.json')
                    if (not retired and owner['role'] == 'verification' and location == plan['work'] and
                            1 <= serial <= len(history) and not (records.root / done).exists() and
                            not os.path.lexists(records.root / 'pins' / str(serial))):
                        files = pt_scratch.stopped_install(records, base, plan, history[serial - 1], protected)
                        if files:
                            stats = dict(files=len(files), bytes=sum(s.st_size for s in files.values()))
                            report[location] = dict(retained='retained unresolved fixture', iteration=stats)
                            if apply:
                                check_root(work, owner)
                                if busy(work, owner) or os.path.lexists(records.root / 'pins' / str(serial)):
                                    raise ValueError('stopped workspace became active or pinned')
                                pt_scratch.discard(files)
                                records.put(done, dict(stats, plan=key(plan), owned=owner['owned']))
                    continue
                results, orphaned = completion
                commits = plan['commits']
                if not 1 <= plan['serial'] <= len(history):
                    raise ValueError('unknown package serial')
                item = history[plan['serial'] - 1]
                if not retired:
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
            intent, binding, started = retirement_intent(records, work, owner, commits)
            clones = {}
            for name, commit in commits.items():
                rel = _relative(name)
                repo = work / rel
                if retired or (started and not os.path.lexists(repo / '.git')):
                    if repo.resolve() != repo or os.path.lexists(repo / '.git'):
                        raise ValueError('retired checkout replaced')
                else:
                    clones[repo] = inspect_clone(repo, live.parent / rel, commit, metadata, protected)
            row = dict(report.get(location, {}), checkouts=len(clones), tracked_files=sum(map(len, clones.values())))
            extra = {}
            if plan and not orphaned:
                if replacement:
                    # A signed retirement covers old scratch, not files added or modified afterwards.
                    cutoff = (records.root / marker).stat().st_mtime_ns if retired else None
                    extra = iteration_files(work, plan, results, protected.union(*clones.values()), retired_at=cutoff)
                    row['iteration'] = {'from': plan['serial'], 'to': replacement['serial'],
                                        'files': len(extra), 'bytes': sum(s.st_size for s in extra.values())}
                if not retired and owner['role'] == 'verification':
                    row['payloads'] = inventory(records, base, apply=apply, completed_results=results,
                                                protected=protected.union(extra, *clones.values()),
                                                resolved=pt_lifecycle.reviewed(records, base, plan))
            if apply:
                check_root(work, owner)
                if busy(work, owner) or (replacement and os.path.lexists(records.root / 'pins' / str(plan['serial']))):
                    raise ValueError('workspace became active or pinned')
                if not retired and not started:
                    records.put(intent, binding)
                pt_scratch.discard(extra)
                remove_clones(clones)
                if not retired:
                    records.put(marker, dict(row, work=location, owned=owner['owned']))
                if 'iteration' in row:
                    records.put(rollover, dict(row['iteration'], work=location, owned=owner['owned'], plan=key(plan)))
            if not retired or extra:
                report[location] = row
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
            report[location] = f'retained: {error}'
    return report


def automatic(records, live):
    try:
        report = sweep(records, live, apply=True)
        if report:
            retained = sum(isinstance(row, str) or 'retained' in row for row in report.values())
            print(f'PT retirement: {len(report)} entries reported, {retained} retained; '
                  'see storage --json when idle', flush=True)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f'PT retention deferred: {error}', file=sys.stderr, flush=True)
