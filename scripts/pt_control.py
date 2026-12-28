"""PT operator controls. No control file is qualification evidence."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import time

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


class Control:
    def __init__(self, root, action):
        self.root = root
        self.path = root / 'active.json'
        self.state = {'id': str(time.time_ns()), 'pid': os.getpid(), 'birth': birth(os.getpid()), 'action': action,
                      'phase': 'planning', 'started': time.time()}

    @contextmanager
    def own(self, replace=False):
        if self.state['action'] == 'retry':
            # Queue diagnostics without holding admission or blocking RC takeover.
            while True:
                try:
                    with mutex(self.root / 'admission.lock', wait=False):
                        with mutex(self.root / 'release.lock', wait=False) as owner:
                            with mutex(self.root / 'control.lock'):
                                atomic(self.path, self.state)
                            held = os.dup(owner.fileno())
                    break
                except BlockingIOError:
                    time.sleep(1)
        else:
            held = self.acquire(replace)
        try:
            yield self
        finally:
            try:
                with mutex(self.root / 'control.lock'):
                    self.path.unlink(missing_ok=True)
            finally:
                os.close(held)

    def acquire(self, replace):
        # Keep a single writer even when several replacement requests arrive.
        with mutex(self.root / 'admission.lock'):
            if replace and active(self.root):
                try:
                    signal_run(self.root, 'superseded')
                except ValueError:
                    pass  # previous owner is exiting or finishing its atomic promotion
            with (self.root / 'release.lock').open('a') as owner:
                fcntl.flock(owner, fcntl.LOCK_EX | (0 if replace else fcntl.LOCK_NB))
                with mutex(self.root / 'control.lock'):
                    atomic(self.path, self.state)
                # Release admission while retaining ownership of the release lock.
                # The context below owns a duplicate descriptor for the same flock.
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


def status(records, attempt=None, *, diagnostics=False):
    root = records.root
    live = active(root)
    if live and not attempt and live['action'] == 'retry':
        diagnostics = True
    area = Path('diagnostics' if diagnostics else 'attempts')
    if not attempt:
        if live and (not diagnostics or live['action'] == 'retry'):
            attempt = live.get('attempt')
        else:
            attempt = max((p.parent.name for p in (root / area).glob('*/plan.json') if p.parent.name.isdigit()), default=None)
    result = {'active': live, 'free_gib': round(shutil.disk_usage(root).free / 2**30, 1)}
    if live:
        result.update(resources(live['pid']), run_elapsed_s=int(time.time() - live['started']))
        if live['phase'] == 'packaging' and (root / 'pending.json').exists():
            request = records.get('pending.json')
            work = Path(request['work'])
            logs = list((work / 'good-content-modpack/generated/test-evidence').glob('*/release/*.log'))
            result.update(build=request['build'], package_workspace=str(work),
                          mod_logs_started=sum(p.name.startswith('mod-') for p in logs))
            if logs:
                latest = max(logs, key=lambda p: p.stat().st_mtime)
                result.update(last_log=str(latest), log_idle_s=int(time.time()-latest.stat().st_mtime))
    if not attempt:
        return result
    base = area / str(int(attempt))
    plan = records.get(base / 'plan.json')
    order = plan['order']
    counts, failures, running, pending = Counter(), defaultdict(list), [], []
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
            running.append({'suite': name, 'log': str(log), 'elapsed_s': int(now-(path/'start.json').stat().st_mtime),
                            'log_idle_s': int(now-log.stat().st_mtime) if log.exists() else None})
            continue
        else:
            pending.append(name)
            continue
        state = row['status']
        counts[state] += 1
        if state not in ('passed', 'inherited'):
            why = (row.get('incident') or {}).get('signature') or row.get('reason') or state
            failures[why.replace(str(log), '<log>')].append({'suite': name, 'log': str(log)})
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
    if not current and running:
        counts['interrupted'] += len(running)
    if terminal:
        counts['unrun'] = len(pending)
    return dict(result, attempt=str(attempt), serial=plan['serial'], total=len(order), counts=dict(counts),
                elapsed_s=int(stamp-(root/base/'plan.json').stat().st_mtime), outcome=terminal,
                started_without_result=running, pending=len(pending), next=pending[:3], failures=dict(failures),
                pending_known_estimate_s=int(estimate), pending_unknown=len(unknown), evidence=str(root/base))
