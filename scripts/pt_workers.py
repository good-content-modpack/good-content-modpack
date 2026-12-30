"""Private PT Gradle homes. Only isolated mod commands participate; pack tiers stay exclusive."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Event
import time

from pack_test_children import main as supervise
from pt_control import active, atomic, birth, mutex

GIB = 2**30
POOL = Path.home() / '.cache/good-content/gradle-workers'
LOCK = Path.home() / '.tmp/better-content-gradle.lock'
SEED = ('wrapper/dists', 'caches/modules-2', 'caches/forge_gradle', 'caches/parchmentgradle', 'goodcontent-local-sdk')


def memory():
    available = int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0]) * 1024
    group = Path('/sys/fs/cgroup')
    limit = (group / 'memory.max').read_text().strip()
    if limit != 'max':
        available = min(available, int(limit) - int((group / 'memory.current').read_text()))
    return available


def slots(cpu, ram, space, existing, seed):
    # Each command has two Gradle workers, up to 4 GiB heap plus a test JVM and native memory.
    # Reserve 2 GiB for generated transforms per private cache in addition to its seed.
    count = min(cpu // 2, max(0, ram - 4 * GIB) // (7 * GIB))
    while count and count * 2 * GIB + max(0, count - existing) * seed > space:
        count -= 1
    return count


def worker_space(action, usage, free):
    # Test/resume cannot package or build a second provider workspace. Keep the
    # 32 GiB verification capacity plus 8 GiB contingency for fixture growth.
    # Build-capable and unknown actions retain the full 48 GiB reserve.
    reserve = 40 if action in ('test', 'resume') else 48
    return min(usage['budget'] - usage['allocated'], free) - reserve * GIB


def prepare(control, usage):
    source = Path.home() / '.gradle'
    if (os.getenv('GC_PT_SERIAL') == '1' or os.getenv('GRADLE_USER_HOME') or
            any((source / 'init.d').glob('*')) or any(source.glob('init.gradle*')) or
            (source / 'gradle.properties').exists()):
        return {}
    POOL.mkdir(mode=0o700, parents=True, exist_ok=True)
    if POOL.resolve() != POOL:
        raise ValueError('unsafe PT worker cache path')
    cpu = len(os.sched_getaffinity(0))
    quota, period = Path('/sys/fs/cgroup/cpu.max').read_text().split()
    if quota != 'max':
        cpu = min(cpu, int(quota) // int(period))
    with mutex(LOCK):
        # Seed only from idle local dependencies, never link files or copy daemon state or credentials.
        roots = [source / p for p in SEED if (source / p).is_dir()]
        size = sum(p.stat().st_blocks * 512 for root in roots for p in root.rglob('*') if p.is_file())
        existing = 0
        while (POOL / str(existing) / '.ready').is_file():
            existing += 1
        space = worker_space(control.state['action'], usage, shutil.disk_usage(POOL).free)
        count = slots(cpu, memory(), space, existing, max(size, 5 * GIB))
        if count < 2:
            print(f'PT: private workers unavailable (CPU {cpu}, RAM {memory()/GIB:.1f} GiB, '
                  f'cache allowance {space/GIB:.1f} GiB, existing {existing}); using serial Gradle', flush=True)
            return {}
        for index in range(count):
            home = POOL / str(index)
            if index >= existing:
                control.boundary('seeding private Gradle caches', worker=index)
                print(f'Preparing private Gradle cache {index + 1}/{count}', flush=True)
                with tempfile.TemporaryDirectory(dir=POOL) as temp:
                    ready = Path(temp) / 'home'
                    ready.mkdir()
                    for root in roots:
                        shutil.copytree(root, ready / root.relative_to(source), ignore=shutil.ignore_patterns('*.lock', '*.lck', 'gc.properties'))
                    (ready / '.ready').touch()
                    ready.rename(home)
            if home.resolve() != home or not (home / '.ready').is_file():
                raise ValueError('invalid PT worker cache')
    print(f'PT private Gradle pool: {count} homes; admission follows live pressure', flush=True)
    return {'GC_PT_WORKERS': str(count), 'GC_PT_OWNER': control.state['id'], 'GC_PT_LANE': str(control.root)}


def pressure():
    if memory() < 7 * GIB:
        return 'memory headroom'
    for resource, threshold in [('memory', 1), ('io', 10), ('cpu', 20)]:
        line = (Path('/proc/pressure') / resource).read_text().splitlines()[0]
        if float(line.split('avg10=')[1].split()[0]) >= threshold:
            return resource + ' pressure'
    return None


def acquire(pool, count, stack):
    # Keep the slot locked through child drain. A crash releases the kernel lease.
    with mutex(pool / 'admission.lock'):
        free = None
        occupied = 0
        for i in range(count):
            handle = (pool / f'{i}.lock').open('a')
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                occupied += 1
            else:
                if free is None:
                    stack.enter_context(handle)
                    free = pool / str(i)
                    continue
            handle.close()
        if free is None:
            return None, 'all private caches busy'
        # Always permit one isolated job to make progress under external contention.
        if occupied and (reason := pressure()):
            return None, reason
        return free, None


def sibling_lease(stack, repo):
    # Machine Parts runs nested gradlew commands inside these sibling projects.
    # Their build/ and project .gradle/ directories are not private Gradle homes.
    machine = 'tinkers-construct-and-create-machine-parts-and-performance'
    owners = {'farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning',
              'thirst-was-taken-water-collection-and-purification', 'create-heat-pipes-and-coolant-loops',
              'rail-beetle-automatic-track-layer', 'diet-nutrition-and-metabolism'}
    if repo == machine or repo in owners:
        handle = stack.enter_context((POOL / 'machine-parts-owners.lock').open('a'))
        mode = fcntl.LOCK_EX if repo == machine else fcntl.LOCK_SH
        fcntl.flock(handle, mode | fcntl.LOCK_NB)


def worker(command):
    lane = Path(os.environ['GC_PT_LANE'])
    owner = os.environ['GC_PT_OWNER']
    info = lane / 'workers' / owner / f'{os.getpid()}.json'
    info.parent.mkdir(parents=True, exist_ok=True)
    row = dict(repository=Path.cwd().name, pid=os.getpid(), birth=birth(os.getpid()))
    previous = None
    deadline = time.monotonic() + 1800
    try:
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError(f'PT worker admission timed out: {previous}')
            state = active(lane)
            if not state or state['id'] != owner or state.get('request'):
                return 130
            with ExitStack() as stack:
                # Exclude legacy/global Gradle users, including serial diagnostics.
                lock = stack.enter_context(LOCK.open('a'))
                try:
                    fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                    sibling_lease(stack, row['repository'])
                except BlockingIOError:
                    home, reason = None, 'exclusive Gradle or sibling build operation'
                else:
                    home, reason = acquire(POOL, int(os.environ['GC_PT_WORKERS']), stack)
                if home:
                    if home.resolve() != home or not (home / '.ready').is_file():
                        raise ValueError('private Gradle home not ready')
                    temp = home / 'tmp'
                    temp.mkdir(exist_ok=True)
                    os.environ.update(GRADLE_USER_HOME=str(home), TMPDIR=str(temp))
                    os.environ.pop('GRADLE_RO_DEP_CACHE', None)
                    atomic(info, dict(row, worker=home.name))
                    return supervise(command)
                if reason != previous:
                    atomic(info, dict(row, waiting=reason))
                    previous = reason
            time.sleep(1)
    finally:
        info.unlink(missing_ok=True)


def schedule(names, width, execute, before, *, stopped=None):
    """Stop admitting on failure. Drain all admitted work, including its proof capture."""
    running = {}
    if stopped is None:
        stopped = Event()

    def checked(name):
        if stopped.is_set():
            return
        try:
            if execute(name) is False:
                stopped.set()
        except BaseException:
            stopped.set()
            raise

    with ThreadPoolExecutor(max_workers=width) as pool:
        for name in names:
            if stopped.is_set():
                break
            # Rail's extra witness JVM timed out connecting under concurrent
            # GameTest writeback. Drain peers for that suite, not ordinary units.
            mod = name.startswith(('unit-', 'compile-', 'repo-')) and name != 'repo-rail_beetle'
            repo = name.split('-', 1)[1] if mod else None
            while running and (not mod or len(running) >= width or repo in running.values()):
                done, _ = wait(running, return_when=FIRST_COMPLETED)
                for job in done:
                    running.pop(job)
                    job.result()
            # Another worker may have failed even if the job we awaited passed.
            if stopped.is_set():
                break
            before(name)
            if mod and width > 1:
                running[pool.submit(checked, name)] = repo
            else:
                checked(name)
        for job in running:
            job.result()


if __name__ == '__main__':
    sys.exit(worker(sys.argv[1:]))
