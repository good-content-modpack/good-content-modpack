"""PT operator controls. No control file is qualification evidence."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import time

from pt_inputs import key
from pt_records import store


@contextmanager
def mutex(path, *, wait=True):
    with path.open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def atomic(path, data):
    temp = path.with_name(f'.{path.name}.{os.getpid()}.{time.time_ns()}')
    store(temp, data)
    os.replace(temp, path)


def active(root):
    path = root / 'active.json'
    try:
        state = json.loads(path.read_text())
        if state['birth'] == birth(state['pid']):
            return state
    except (FileNotFoundError, ProcessLookupError):
        pass
    return None


def birth(pid):
    return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]


def resources(pid):
    rss, processes = 0, 0
    pending = [pid]
    while pending:
        process = Path('/proc') / str(pending.pop())
        try:
            rss += int((process / 'statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')
            processes += 1
            for task in (process / 'task').glob('*/children'):
                pending.extend(task.read_text().split())
        except (OSError, IndexError):
            continue
    return {'processes': processes, 'summed_rss_mib': round(rss / 2**20)}


def signal_run(root, reason, expected=None):
    with mutex(root / 'control.lock'):
        state = active(root)
        if not state or (expected and expected not in (state['id'], state.get('attempt'))):
            raise ValueError('no matching active PT run')
        if state['phase'] == 'finalizing':
            raise ValueError('run already finalizing')
        if state.get('request') != 'superseded':
            state['request'] = reason
        atomic(root / 'active.json', state)
        print(f"{reason} requested for {state['id']}; draining current workload", flush=True)


class StopRun(Exception):
    pass


@contextmanager
def operation(root):
    """Single non-queued CLI owner, including preflight and automatic retirement.

    This is outside the two evidence lanes: maintenance still needs their individual locks.
    Close (never explicitly unlock) so a detached child retains the lease.
    """
    with (root / 'operation.lock').open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            busy = True
        else:
            busy = False
        owner = active(root) or active(root / 'diagnostics')
        if busy or owner:
            label = f"{owner['action']} {owner['id']}" if owner else 'launch or cleanup'
            raise StopRun(f'PT busy: {label}; see status --brief. Request not queued')
        yield


class Control:
    def __init__(self, root, action):
        self.root = root
        self.path = root / 'active.json'
        self.state = {'id': str(time.time_ns()), 'pid': os.getpid(), 'birth': birth(os.getpid()), 'action': action,
                      'phase': 'planning', 'started': time.time()}

    @contextmanager
    def own(self):
        held = self.acquire()
        try:
            yield self
        finally:
            try:
                with mutex(self.root / 'control.lock'):
                    self.path.unlink(missing_ok=True)
            finally:
                os.close(held)

    def acquire(self):
        with (self.root / 'release.lock').open('a') as owner:
            try:
                fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise BlockingIOError('PT lane busy or under maintenance; request not queued') from None
            with mutex(self.root / 'control.lock'):
                atomic(self.path, self.state)
            return os.dup(owner.fileno())

    def boundary(self, phase, **fields):
        with mutex(self.root / 'control.lock'):
            state = json.loads(self.path.read_text())
            if state['id'] != self.state['id']:
                raise StopRun('ownership changed')
            if state.get('request'):
                raise StopRun(state['request'])
            self.state.update(fields, phase=phase)
            atomic(self.path, self.state)


def capacity(root, gib):
    available = shutil.disk_usage(root).free / 2**30
    if gib <= available < gib + 10:
        print(f'PT space warning: {available:.1f} GiB free; minimum {gib} GiB', flush=True)
    if available < gib:
        raise StopRun(f'low space: {available:.1f} GiB free, need {gib} GiB before next workload')


def failure_excerpt(log):
    """Bounded local diagnostic hint. Never use a log match to decide pass/fail."""
    try:
        if log.is_symlink() or not log.is_file():
            return []
        with log.open('rb') as stream:
            stream.seek(max(0, os.fstat(stream.fileno()).st_size - 512 * 1024))
            lines = stream.read(512 * 1024).decode(errors='replace').splitlines()
    except OSError:
        return []
    hints, fallback = [], []
    for line in lines:
        line = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', line).strip()
        if '"type":"heat_case"' in line and '"status":"failed"' in line:
            try:
                line = str(json.loads(line[line.index('{'):])['reason'])
            except (ValueError, KeyError, TypeError, RecursionError):
                continue
        elif not re.search(r'failed! |AssertionError:|AssertionFailedError:|^Exception in thread |^Caused by: | > .* FAILED$|^e: |: error: ', line):
            if line.startswith(('Execution failed for task ', 'E       ', 'ERROR: ')):
                fallback.append(line)
            continue
        hints.append(line)
    return list(dict.fromkeys(''.join(c for c in line if c.isprintable())[:300]
                              for line in (hints or fallback)))[-5:]


def retry_command(name, attempt, offline):
    return shlex.join(['./release.main.kts', 'retry', '--suite', name, '--attempt', str(attempt)] +
                      (['--offline'] if offline else []))


def retry_reference(records, name, attempt):
    # Match retry admission: a newer start supersedes the comparison point,
    # even when it was diagnostic and cannot replace the RC failure.
    latest = max((path for area in ('attempts', 'diagnostics')
                  for path in (records.root / area).glob(f'*/{name}/start.json')
                  if path.parent.parent.name.isdigit() and int(path.parent.parent.name) > int(attempt)),
                 key=lambda p: int(p.parent.parent.name), default=None)
    if latest is None:
        return str(attempt)
    base = latest.parent.parent.relative_to(records.root)
    records.get(base / name / 'start.json')
    if name not in records.get(base / 'plan.json')['order']:
        raise ValueError('retry reference not in signed plan')
    return base.name


def recovery_commands(records, report, policy):
    """Advice only. Admission and proof verification remain the runner's job."""
    if (report.get('outcome') != 'incomplete' or report.get('active') or report.get('diagnostic')
            or policy.get('mode') != 'shadow' or policy.get('publication') is not False
            or (records.root / 'pending.json').exists()):
        return {}
    plan = records.get(f"attempts/{report['attempt']}/plan.json")
    if plan.get('policy') != key(policy) or not isinstance(plan.get('offline'), bool):
        return {}
    history = list(records.history())
    if not history or history[-1].get('rejected') or history[-1]['serial'] != plan['serial']:
        return {}
    flags = ['--offline'] if plan['offline'] else []
    return {'fresh': shlex.join(['./release.main.kts', 'test', '--force-test', *flags]),
            'resume': shlex.join(['./release.main.kts', 'resume', str(plan['serial']), *flags])}


def brief(report):
    live = report['active'] or {}
    phase = report.get('outcome') or live.get('phase', 'idle')
    lines = [f"PT {phase} | {report['free_gib']} GiB free"]
    if live and report.get('diagnostic_view'):
        lines.append('Diagnostic only; no RC credit')
    for worker in report.get('workers', []):
        slot = 'waiting: ' + worker['waiting'] if 'waiting' in worker else 'cache ' + worker['worker']
        lines.append(f"  {worker['repository']}: {slot}")
    launch = report.get('launch')
    if launch and not live and not launch.get('attempt') and launch['status'] != 'finished':
        state = 'stopped' if launch.get('reason') == 'stopped' else launch['status']
        lines.insert(0, f"Latest {launch['action']}: {state} ({launch['phase']}) "
                     + launch.get('reason', '') + ' | previous attempt below')
    if 'preparation_s' in report:
        lines.append(f"Preparation {report['preparation_s']}s | checks and finalization {report['testing_s']}s")
    if package := report.get('package'):
        lines.append(f"Packaged PT {package['version']} (serial {package['serial']}) | proposed: {report.get('proposed', 'not available')}")
    if report.get('next_action'):
        lines.append('Next: ' + report['next_action'])
    diagnostic_launch = report.get('diagnostic_launch')
    if diagnostic_launch and not diagnostic_launch.get('attempt') and diagnostic_launch['status'] != 'finished':
        lines.append(f"Latest diagnostic launch: {diagnostic_launch['status']} | see status --diagnostics --brief")
    if diag := report.get('latest_diagnostic'):
        lines.append(f"Diagnostic {diag['attempt']}: {diag['status']} (no RC credit)")
    for identity, blocker in report.get('reproduced', {}).items():
        lines.append(f"Qualification blocked: {blocker['signature']} | resolution ID {identity}")
    if report.get('outcome') in ('shadow', 'qualified') and not report.get('promoted'):
        lines.append('Promotion not confirmed; do not use as a baseline')
    if live.get('request') and not report.get('outcome'):
        lines.append(f"Requested: {live['request']}")
    if 'attempt' not in report:
        if 'provider_workspace' in report:
            lines.append(f"Diagnostic dependency build | {report['mod_logs_started']} mod logs started | "
                         f"{report['run_elapsed_s']//60} min since launch | suites not started")
        elif 'build' in report:
            lines.append(f"Build {report['build']} | mod logs started: {report['mod_logs_started']}")
        elif live:
            lines.append(f"{report['run_elapsed_s']//60} min since launch | checks not started")
        if 'last_log' in report:
            lines.append(f"Latest log ({report['log_idle_s']}s idle): {report['last_log']}")
        return '\n'.join(lines)
    counts = report['counts']
    parts = [f'{value} {name}' for name, value in counts.items() if value]
    lines.append(f"Serial {report['serial']} | attempt {report['attempt']} | {report['total']} checks: " +
                 (', '.join(parts) or 'none completed') + f" | {report['elapsed_s']//60} min elapsed")
    for row in report['started_without_result']:
        if report['outcome']:
            lines.append(f"Interrupted: {row['suite']} (no result) | {row['log']}")
        else:
            idle = row['log_idle_s']
            age = 'no log yet' if idle is None else f'log idle {idle}s'
            lines.append(f"Running: {row['suite']} ({row['elapsed_s']}s, {age}) | {row['log']}")
            if 'supervisor_log' in row:
                lines.append(f"  Latest supervisor batch: {row['supervisor_batch']} "
                             f"({row['supervisor_idle_s']}s idle) | {row['supervisor_log']}")
    if report['outcome'] and report['pending']:
        names = report['unrun']
        lines.append('Unrun: ' + ', '.join(names[:8]) + (f' and {len(names)-8} more' if len(names) > 8 else ''))
    if not report['outcome'] and report['pending']:
        lines.append(f"Queued: {report['pending']}; next: {', '.join(report['next'])}")
    shown = 0
    for why, rows in report['failures'].items():
        for row in rows:
            shown += 1
            if shown > 3:
                continue
            if diag := row.get('diagnostic'):
                lines.append(f"{row['suite']}: {why} | later diagnostic {diag['attempt']}: {diag['status']}; RC still required")
                continue
            lines.append(f"{row['suite']}: {why} | {row['log']}")
            lines.extend('  ' + line for line in row['excerpt'])
            lines.append('  After a relevant committed fix: ' + row['retry'])
    if shown:
        lines.append('Details: failures --brief' if not report.get('diagnostic_view') else 'Details: status --diagnostics --json')
    if 'harness_changed' in report and report['prior_passes']:
        lines.append(f"Resume preview at pack HEAD: {len(report['harness_changed'])}/{len(report['prior_passes'])} "
                     'prior passes have changed harness inputs. Other inputs and proofs not checked.')
    if commands := report.get('recovery'):
        lines.append('Only for unchanged shipping inputs (check plan --explain first):')
        lines.append('  Fresh tests on the packaged pair: ' + commands['fresh'])
        lines.append('  Same-serial resume (may inherit verified passes; not fresh): ' + commands['resume'])
    return '\n'.join(lines)


def status(records, attempt=None, *, diagnostics=False):
    root = records.root
    diagnostic_run = active(root / 'diagnostics')
    live = diagnostic_run if diagnostics else active(root)
    area = Path('diagnostics' if diagnostics else 'attempts')
    if not attempt:
        if live:
            attempt = live.get('attempt')
        else:
            attempt = max((p.parent.name for p in (root / area).glob('*/plan.json') if p.parent.name.isdigit()), default=None)
    result = {'active': live, 'free_gib': round(shutil.disk_usage(root).free / 2**30, 1)}
    if not diagnostics and diagnostic_run:
        result['diagnostic'] = diagnostic_run
    if live:
        result.update(resources(live['pid']), run_elapsed_s=int(time.time() - live['started']))
        result['workers'] = []
        if live.get('id') and (not attempt or live.get('attempt') == str(attempt)):
            for path in (root / ('diagnostics' if diagnostics else '') / 'workers' / live['id']).glob('*.json'):
                try:
                    worker = json.loads(path.read_text())
                    if birth(worker['pid']) == worker['birth']:
                        result['workers'].append(worker)
                except (FileNotFoundError, ProcessLookupError):
                    continue
        work = None
        if not attempt and live['phase'] == 'packaging' and (root / 'pending.json').exists():
            request = records.get('pending.json')
            work = Path(request['work'])
            result.update(build=request['build'], package_workspace=str(work))
        elif not attempt and diagnostics and live['phase'] == 'preparing':
            reference = Path('workspaces') / live['id'] / 'provider.json'
            if (root / reference).is_file():
                provider = records.get(reference)
                if (provider['role'] != 'provider' or
                        any(provider[k] != live[k] for k in ('id', 'pid', 'birth', 'action'))):
                    raise ValueError('diagnostic provider owner mismatch')
                work = Path(provider['work'])
                result['provider_workspace'] = str(work)
        if work:
            # Only stat the active build's logs. Started logs are not passing results.
            logs = {}
            for log in (work / 'good-content-modpack/generated/test-evidence').glob('*/release/*.log'):
                try:
                    logs[log] = log.stat().st_mtime
                except FileNotFoundError:
                    continue
            result['mod_logs_started'] = sum(p.name.startswith('mod-') for p in logs)
            if logs:
                latest = max(logs, key=logs.get)
                result.update(last_log=str(latest), log_idle_s=max(0, int(time.time()-logs[latest])))
    if not attempt:
        return result
    base = area / str(int(attempt))
    plan = records.get(base / 'plan.json')
    order = plan['order']
    counts, failures, running, pending, prior_passes = Counter(), defaultdict(list), [], [], []
    now = time.time()
    summary = records.get(base / 'summary.json') if (root / base / 'summary.json').exists() else {}
    stopped = records.get(base / 'end.json') if (root / base / 'end.json').exists() else {}
    for name in order:
        suite = base / name
        path = root / suite
        log = path / 'execution.log'
        if (path / 'result.json').is_file():
            row = records.get(suite / 'result.json')
        elif name in summary.get('results', {}):
            row = summary['results'][name]
        elif (root / base / 'inherited' / (name + '.json')).exists():
            row = records.get(base / 'inherited' / (name + '.json'))
        elif (path / 'start.json').exists():
            records.get(suite / 'start.json')  # An orphaned start must still be authentic.
            running.append({'suite': name, 'log': str(log), 'elapsed_s': int(now-(path/'start.json').stat().st_mtime),
                            'log_idle_s': int(now-log.stat().st_mtime) if log.exists() else None})
            continue
        else:
            pending.append(name)
            continue
        state = row['status']
        counts[state] += 1
        if state in ('passed', 'inherited'):
            prior_passes.append(name)
        else:
            why = (row.get('incident') or {}).get('signature') or row.get('reason') or state
            failures[why.replace(str(log), '<log>')].append({
                'suite': name, 'log': str(log), 'excerpt': row.get('excerpt') or failure_excerpt(log),
                'retry': retry_command(name, retry_reference(records, name, attempt), plan.get('offline', False))})
    # Do not extrapolate fast failures into expected runtimes for long soaks.
    unknown = set(pending)
    estimate = 0
    for old in sorted((root / 'attempts').glob('[0-9]*'), reverse=True):
        if not unknown or not old.name.isdigit() or int(old.name) >= int(attempt):
            continue
        for name in list(unknown):
            start, end = old/name/'start.json', old/name/'result.json'
            if start.is_file() and end.is_file() and records.get(end.relative_to(root))['status'] == 'passed':
                estimate += max(0, end.stat().st_mtime - start.stat().st_mtime)
                unknown.remove(name)
    current = live and live.get('attempt') == str(attempt)
    terminal = stopped.get('reason') or summary.get('status') or (None if current else 'incomplete')
    last = max(p.stat().st_mtime for pattern in ('*.json', '*/*.json') for p in (root/base).glob(pattern))
    stamp = now if current else last
    if current and not terminal and plan.get('work'):
        for row in running:
            if row['suite'] != 'pack-unit':
                continue
            # Gradle can stay silent for several minutes while the supervisor
            # writes separate JUnit logs. Never scan worlds or read log contents.
            tests = Path(plan['work']) / 'good-content-modpack/build/tmp/tests'
            outer = Path(row['log'])
            newest = outer.stat().st_mtime if outer.exists() else outer.with_name('start.json').stat().st_mtime
            for log in tests.glob('junit-*/supervisor-python-*.log'):
                batch = re.fullmatch(r'supervisor-python-(\d{1,6})\.log', log.name)
                try:
                    stamp_log = log.stat().st_mtime
                except FileNotFoundError:  # JUnit removes successful batches.
                    continue
                if batch and stamp_log > newest:
                    newest = stamp_log
                    row.update(supervisor_log=str(log), supervisor_batch=int(batch[1]) + 1,
                               supervisor_idle_s=max(0, int(now - newest)))
    if not current and running:
        counts['interrupted'] += len(running)
    if terminal:
        counts['unrun'] = len(pending)
    started = plan.get('launched', (root/base/'plan.json').stat().st_mtime)
    promoted = False
    if not diagnostics and summary.get('status') in ('shadow', 'qualified'):
        marker = Path('promotions') / f'{attempt}.json'
        if (root / marker).is_file():
            manifest = records.get(f'canonical/{attempt}/manifest.json')
            promoted = records.get(marker) == key(manifest) and manifest['summary'] == key(summary)
    return dict(result, attempt=str(attempt), serial=plan['serial'], total=len(order), counts=dict(counts),
                diagnostic_view=diagnostics, reproduced=summary.get('reproduced', {}), promoted=promoted,
                elapsed_s=int(stamp-started), outcome=terminal,
                started_without_result=running, pending=len(pending), next=pending[:3], unrun=pending if terminal else [],
                failures=dict(failures), prior_passes=prior_passes,
                pending_known_estimate_s=int(estimate), pending_unknown=len(unknown), evidence=str(root/base))
