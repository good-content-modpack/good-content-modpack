"""Exercise admission, drain and evidence barriers without launching Forge."""
from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import pt_workers as workers
from pt_control import Control, StopRun, mutex, signal_run
from pt_records import Records
from pt_release import execute_all


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_resource_bound_not_fixed_job_count(self):
        g = workers.GIB
        self.assertEqual(workers.slots(24, 64*g, 100*g, 0, 5*g), 8)
        self.assertEqual(workers.slots(6, 64*g, 100*g, 0, 5*g), 3)
        self.assertEqual(workers.slots(24, 64*g, 15*g, 0, 5*g), 2)
        self.assertEqual(workers.slots(24, 64*g, 15*g, 2, 5*g), 3)
        self.assertEqual(workers.slots(24, 64*g, -1, 3, 5*g), 0)

    def test_only_sealed_pair_verification_uses_smaller_workspace_reserve(self):
        g = workers.GIB
        usage = {'budget': 300_000_000_000, 'allocated': 236_347_695_104}
        for action in ('test', 'resume'):
            space = workers.worker_space(action, usage, 400*g)
            self.assertEqual(workers.slots(16, 64*g, space, 0, 5*g), 2)
            self.assertEqual(workers.worker_space(action, usage, 43*g), 3*g)
            self.assertLess(workers.slots(16, 64*g, 3*g, 0, 5*g), 2)
        for action in ('full', 'diff', 'release', 'build', 'unknown'):
            space = workers.worker_space(action, usage, 400*g)
            self.assertEqual(space, usage['budget'] - usage['allocated'] - 48*g)
            self.assertLess(workers.slots(16, 64*g, space, 0, 5*g), 2)

    def test_admission_excludes_busy_cache_and_releases_after_failure(self):
        with ExitStack() as first, patch.object(workers, 'pressure', return_value='io pressure'):
            self.assertEqual(workers.acquire(self.root, 2, first), (self.root/'0', None))
            with ExitStack() as second:
                self.assertEqual(workers.acquire(self.root, 2, second), (None, 'io pressure'))
            with patch.object(workers, 'pressure', return_value=None), self.assertRaises(ValueError):
                with ExitStack() as second, ExitStack() as third:
                    self.assertEqual(workers.acquire(self.root, 2, second), (self.root/'1', None))
                    self.assertIsNone(workers.acquire(self.root, 2, third)[0])
                    raise ValueError('fixture failed')
            with mutex(self.root/'1.lock', wait=False):
                pass
        with mutex(self.root/'0.lock', wait=False):
            pass

    def test_nested_machine_parts_build_excludes_sibling_writers_in_both_directions(self):
        machine = 'tinkers-construct-and-create-machine-parts-and-performance'
        rail = 'rail-beetle-automatic-track-layer'
        heat = 'create-heat-pipes-and-coolant-loops'
        with patch.object(workers, 'POOL', self.root):
            with ExitStack() as owners:
                workers.sibling_lease(owners, rail)
                workers.sibling_lease(owners, heat)
                with self.assertRaises(BlockingIOError), ExitStack() as other:
                    workers.sibling_lease(other, machine)
            with ExitStack() as nested:
                workers.sibling_lease(nested, machine)
                workers.sibling_lease(nested, 'hud-notification-library')
                with self.assertRaises(BlockingIOError), ExitStack() as other:
                    workers.sibling_lease(other, heat)

    def test_private_copies_and_supervised_lease(self):
        source = self.root/'.gradle'
        (source/'init.d').mkdir(parents=True)
        folder = source/'caches/modules-2'
        folder.mkdir(parents=True)
        (folder/'abc').write_text('input')
        (folder/'abc.lock').touch()
        records = Records(self.root/'state')
        control = Control(records.root, 'full')
        pool = self.root/'private'
        with patch.object(workers, 'POOL', pool), patch.object(workers, 'LOCK', self.root/'global'), \
                patch.object(workers, 'slots', return_value=2), patch.object(Path, 'home', return_value=self.root), \
                patch.dict(os.environ, GRADLE_USER_HOME='', GC_PT_SERIAL='0'), control.own():
            env = workers.prepare(control, {'budget': 300*workers.GIB, 'allocated': 0})
            self.assertEqual(env['GC_PT_WORKERS'], '2')
            files = [folder/'abc', pool/'0/caches/modules-2/abc', pool/'1/caches/modules-2/abc']
            self.assertEqual(len({p.stat().st_ino for p in files}), 3)
            self.assertFalse((pool/'0/caches/modules-2/abc.lock').exists())

            def command(_):
                self.assertEqual(Path(os.environ['GRADLE_USER_HOME']), pool/'0')
                self.assertEqual(Path(os.environ['TMPDIR']), pool/'0/tmp')
                for lock in [workers.LOCK, pool/'0.lock']:
                    with self.assertRaises(BlockingIOError), mutex(lock, wait=False):
                        pass
                return 7

            with patch.dict(os.environ, env), patch.object(workers, 'supervise', side_effect=command):
                self.assertEqual(workers.worker(['fixture']), 7)
                signal_run(records.root, 'stopped')
                self.assertEqual(workers.worker(['fixture']), 130)

    def test_independent_overlap_same_repo_barrier_and_exclusive_runtime(self):
        names = ['server-kit', 'smoke', 'unit-a', 'unit-b', 'repo-a', 'repo-b', 'tele-soak']
        records = Records(self.root/'state')
        control = Control(records.root, 'full')
        control.workers = {'GC_PT_WORKERS': '2'}
        pair = threading.Barrier(2, timeout=5)
        def run(name, log):
            if name.startswith('unit-'):
                self.assertTrue((records.root/'attempts/1/smoke/result.json').exists())
                pair.wait()
            if name.startswith('repo-'):
                self.assertTrue((records.root/f'attempts/1/unit-{name[5:]}/result.json').exists())
                pair.wait()
            if name == 'tele-soak':
                self.fail('runtime gate admitted after a failed parallel suite')
            log.write_text(name)
            if name == 'repo-a':
                raise ValueError('fixture failure')
            return []
        with control.own():
            rows = execute_all(records, names, dict.fromkeys(names, {}), run, {'mode': 'shadow'}, True,
                               '1', control=control, gate=True)
        self.assertEqual(list(rows), names[:-1])
        self.assertEqual(len(list((records.root/'attempts/1').glob('repo-*/result.json'))), 2)
        self.assertFalse((records.root/'attempts/1/tele-soak').exists())
        self.assertEqual([k for k, v in rows.items() if v['status'] != 'passed'], ['repo-a'])

    def test_exclusive_gate_runs_only_after_successful_peers_drain(self):
        finished = set()
        def execute(name):
            if name == 'smoke':
                self.assertEqual(finished, {'repo-a', 'repo-b'})
            finished.add(name)
        workers.schedule(['repo-a', 'repo-b', 'smoke'], 2, execute, lambda _: None)
        self.assertIn('smoke', finished)

    def test_rail_witness_suite_drains_peers_and_blocks_next_launch(self):
        coordinator = threading.get_ident()
        events = []
        def execute(name):
            events.append((name, threading.get_ident() == coordinator))
        def before(name):
            if name == 'repo-rail_beetle':
                self.assertEqual(events, [('repo-a', False)])
            if name == 'repo-b':
                self.assertEqual(events[-1], ('repo-rail_beetle', True))
        workers.schedule(['repo-a', 'repo-rail_beetle', 'repo-b'], 3, execute, before)
        self.assertEqual(events[-1], ('repo-b', False))

    def test_stop_drains_in_flight_and_no_later_admission(self):
        stopped = threading.Event()
        finished = []
        def execute(name):
            if name == 'unit-a':
                stopped.set()
            self.assertTrue(stopped.wait(5))
            finished.append(name)
        def before(name):
            if name == 'repo-a':
                raise StopRun('test')
        with self.assertRaises(StopRun):
            workers.schedule(['unit-a', 'unit-b', 'repo-a', 'smoke'], 2, execute, before)
        self.assertCountEqual(finished, ['unit-a', 'unit-b'])
