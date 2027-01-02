"""Isolated PT control tests. No real checkout or build is dispatched."""
import contextlib
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import pt_operator
import pt_release
from pt_control import Control, StopRun, active, mutex, operation, signal_run, status
from pt_records import Records


class Operations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / '.local/state/good-content/pt'
        self.records = Records(self.root)
        self.diag = self.root / 'diagnostics'
        self.diag.mkdir(exist_ok=True)

    def test_competing_launch_neither_queues_nor_supersedes_either_lane(self):
        with patch.object(Path, 'home', return_value=self.home), patch('pt_release.launch') as launch:
            for lane in (self.root, self.diag):
                with operation(self.root), Control(lane, 'test' if lane == self.root else 'retry').own() as owner:
                    for args in (['full'], ['build', '--detach'], ['release'], ['diff'], ['test'],
                                 ['retry', '--suite', 'smoke'], ['verify-changes', '--run']):
                        with patch.object(sys, 'argv', ['pt', *args]), self.assertRaisesRegex(StopRun, owner.state['id']):
                            pt_release.main()
                        self.assertNotIn('request', active(lane))
                    launch.assert_not_called()
                    self.assertFalse((self.root / 'invocations').exists())
                    dashboard = pt_operator.dashboard(self.records, status(self.records))
                    flag = ' --diagnostics' if lane == self.diag else ''
                    self.assertIn(f"stop{flag} --attempt {owner.state['id']}", dashboard)
                with operation(self.root):
                    with self.assertRaisesRegex(StopRun, 'not queued'):
                        with operation(self.root):
                            self.fail('admitted during cleanup')

    def test_explicit_stop_before_attempt_is_not_a_failed_suite(self):
        with patch.object(Path, 'home', return_value=self.home), contextlib.redirect_stderr(io.StringIO()):
            for args in (['stop'], ['stop', '--attempt', '0'], ['release', '--detach']):
                with patch.object(sys, 'argv', ['pt', *args]), self.assertRaises(SystemExit) as err:
                    pt_release.main()
                self.assertEqual(2, err.exception.code)
            owner = Control(self.diag, 'retry')
            with self.assertRaises(StopRun), pt_operator.invocation(self.records, owner, 'retry'), owner.own():
                owner.boundary('freezing')
                with self.assertRaises(ValueError):
                    signal_run(self.diag, 'stopped', 'stale')
                with patch.object(sys, 'argv', ['pt', 'stop', '--diagnostics', '--attempt', owner.state['id']]):
                    pt_release.main()
                owner.boundary('ready')
            launch = pt_operator.latest_launch(self.records, True)
            self.assertEqual(launch['status'], 'stopped')
            self.assertIsNone(launch['attempt'])

    def test_previous_rc_and_diagnostic_never_credit_new_candidate(self):
        report = dict(package=dict(serial=28, build=227, version='0.0.26', rejected=False),
                      attempt='12', serial=26, outcome='failed', counts=dict(passed=102, failed=1, unrun=2),
                      reproduced={}, failures={}, latest_diagnostic=dict(status='diagnostic-passed', attempt='13'),
                      diagnostic_launch=dict(action='retry', status='failed', reason='stopped', phase='freezing'),
                      blockers={'repo': 'dirty'}, next_action='Resolve source blockers')
        text = pt_operator.dashboard(self.records, report)
        self.assertIn('Qualification: not attempted on this candidate', text)
        self.assertIn('Previous qualification (serial 26): failed | 102 passed', text)
        self.assertIn('stopped during freezing', text)
        self.assertIn('no RC credit', text)
        self.assertIn('repair eligibility unknown', text)
        self.assertEqual(1, text.count('Next:'))

    def test_detached_owner_survives_observer_and_holds_operation_until_done(self):
        code = '''
from pathlib import Path
from unittest.mock import patch
import pt_release, time
from pt_control import active
home = Path.home()
def fixture(opts, pack, records, control, *args):
    with control.own():
        (home/'ready').write_text(str(active(control.root)['pid']))
        for _ in range(200):
            if (home/'finish').exists(): break
            time.sleep(.05)
with patch('pt_release.launch', fixture):
    pt_release.main()
'''
        env = dict(os.environ, HOME=str(self.home), PYTHONPATH=str(Path(__file__).resolve().parent))
        for k in ('GC_PT_RELEASE_ROOT', 'GC_PT_QUEUE'):
            env.pop(k, None)
        for args in (['test', '--force-test'], ['retry', '--suite', 'smoke', '--attempt', '123'], ['build']):
            for name in ('ready', 'finish'):
                (self.home / name).unlink(missing_ok=True)
            proc = subprocess.Popen([sys.executable, '-B', '-c', code, *args, '--detach'], cwd=self.home,
                                    start_new_session=True, env=env, stdout=subprocess.PIPE, text=True)
            output, _ = proc.communicate(timeout=5)
            self.assertEqual(proc.returncode, 0)
            self.assertIn('Launched PID', output)
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
            try:
                for _ in range(100):
                    if (self.home / 'ready').exists():
                        break
                    time.sleep(.02)
                self.assertTrue((self.home / 'ready').exists())
                with self.assertRaises(BlockingIOError), mutex(self.root / 'operation.lock', wait=False):
                    self.fail('child lost the operation lock after observer exit')
                with self.assertRaisesRegex(StopRun, 'not queued'), operation(self.root):
                    self.fail('duplicate operation admitted')
            finally:
                (self.home / 'finish').touch()
            for _ in range(100):
                try:
                    with operation(self.root):
                        break
                except StopRun:
                    time.sleep(.02)
            else:
                self.fail('operation lease not released')
            self.assertEqual('finished', pt_operator.latest_launch(self.records, args[0] == 'retry')['status'])
