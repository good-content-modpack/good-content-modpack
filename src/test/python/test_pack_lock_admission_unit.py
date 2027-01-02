import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import textwrap
import time
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[3]


class PackLockAdmissionUnit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.lock = shutil.copy2(ROOT / 'pack-test-lock.main.kts', self.root / 'pack-test-lock.main.kts')
        self.release = shutil.copy2(ROOT / 'release.main.kts', self.root / 'release.main.kts')
        self.copy_child_supervisor(self.root)
        self.owner = self.state / 'owner.json'
        self.env = dict(os.environ, BC_PACK_TEST_STATE_ROOT=str(self.state), GC_PT_RELEASE_ROOT=str(self.root),
                        KOTLIN_MAIN_KTS_COMPILED_SCRIPTS_CACHE_DIR=str(self.root / 'script-cache'))
        for key in ('BC_PACK_TEST_LOCK_OWNER', 'BC_PACK_TEST_LOCK_TOKEN', 'BC_PACK_TEST_ROOT'):
            self.env.pop(key, None)
        self.marker = self.root / 'only-a-unit-marker'

    @staticmethod
    def copy_child_supervisor(checkout):
        folder = checkout / 'scripts'
        folder.mkdir(exist_ok=True)
        shutil.copy2(ROOT / 'scripts/pack_test_children.py', folder / 'pack_test_children.py')

    def execute(self, *command, extra=None, cwd=None):
        return subprocess.run([str(arg) for arg in command], cwd=cwd or self.root, env=dict(self.env, **(extra or {})),
                              timeout=120, capture_output=True, text=True)

    def stale_environment(self):
        (self.state / 'runner.lock').touch()
        # A real matching ancestor identity with no corresponding kernel lock.
        # This exercises the lock requirement, not merely rejection of a dead PID.
        reader = self.root / 'OwnerStart.java'
        reader.write_text('''class OwnerStart {
            public static void main(String[] a) {
                System.out.println(ProcessHandle.of(Long.parseLong(a[0])).orElseThrow().info().startInstant().orElseThrow());
            }
        }''')
        result = self.execute('java', reader, os.getpid())
        self.assertEqual(0, result.returncode, result.stderr)
        self.owner.write_text(json.dumps({'schema': 'bc.pack_test_owner.v1', 'token': 'stale-fixture', 'pid': os.getpid(),
                                          'process_started_at': result.stdout.strip(), 'kind': 'release'}))
        return {'BC_PACK_TEST_LOCK_TOKEN': 'stale-fixture', 'BC_PACK_TEST_LOCK_OWNER': str(self.owner)}

    def test_no_live_record_lock_means_no_inherited_dispatch(self):
        env = self.stale_environment()
        attempted = self.execute(self.lock, 'run', 'test', 'fixture', '--', 'touch', self.marker, extra=env)
        self.assertEqual(75, attempted.returncode, attempted.stderr)
        self.assertFalse(self.marker.exists())
        self.assertTrue(self.owner.exists())

    def test_real_lock_allows_reentry_and_releases_only_owned_metadata(self):
        result = self.execute(self.lock, 'run', 'release', 'outer', '--', self.lock, 'run', 'test', 'nested',
                              '--', 'touch', self.marker)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(self.marker.is_file())
        self.assertFalse(self.owner.exists())

    def test_supervisor_waits_for_normal_shutdown_but_rejects_leaks(self):
        supervisor = self.root / 'scripts/pack_test_children.py'
        result = self.execute('python3', supervisor, 'bash', '-c', '(sleep .15; touch drained) &')
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue((self.root / 'drained').is_file())
        result = self.execute('python3', supervisor, 'bash', '-c', 'sleep 60 &')
        self.assertEqual(75, result.returncode, result.stderr)
        self.assertIn('outstanding children', result.stderr)

    def test_single_use_gradle_can_finish_cache_cleanup_after_normal_drain(self):
        wrapper = self.root / 'gradlew'
        wrapper.write_text('#!/bin/sh\npython3 -c "import time; time.sleep(5.5); open(\'swept\', \'w\').close()" '
                           'org.gradle.launcher.daemon.bootstrap.GradleDaemon 8.8 &\n')
        wrapper.chmod(0o700)
        result = self.execute('python3', self.root / 'scripts/pack_test_children.py', wrapper, '--no-daemon')
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue((self.root / 'swept').is_file())

    def test_signaled_lock_owner_retains_lock_until_detached_writer_is_reaped(self):
        writer = self.root / 'writer.py'
        writer.write_text(textwrap.dedent('''
            import os, signal, time
            from pathlib import Path
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            Path('writer.pid').write_text(str(os.getpid()))
            with Path('writes').open('ab', buffering=0) as log:
                while True:
                    log.write(b'x'); time.sleep(.02)
        '''))
        launcher = 'import subprocess, sys, time; subprocess.Popen([sys.executable, "writer.py"], start_new_session=True); time.sleep(90)'
        pidfile = self.root / 'writer.pid'
        output = self.root / 'writes'
        child_fd = None
        with (self.root / 'supervisor.log').open('w') as log:
            wrapper = subprocess.Popen([self.lock, 'run', 'test', 'ownership-fixture', '--', 'python3', '-B', '-c', launcher],
                                       cwd=self.root, env=self.env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                       start_new_session=True)
            try:
                deadline = time.monotonic() + 90
                while not output.exists() and wrapper.poll() is None and time.monotonic() < deadline:
                    time.sleep(.03)
                self.assertTrue(output.exists(), (self.root / 'supervisor.log').read_text())
                owner = json.loads(self.owner.read_bytes())
                child_pid = int(pidfile.read_text())
                child_fd = os.pidfd_open(child_pid, 0)
                os.kill(owner['pid'], signal.SIGTERM)  # only the lock-owning JVM, not the workload's process group
                with (self.state / 'runner.lock').open('rb+') as fd:
                    with self.assertRaises(BlockingIOError):
                        fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertNotEqual(0, wrapper.wait(timeout=15))
                self.assertFalse(self.owner.exists())
                with self.assertRaises(ProcessLookupError):
                    signal.pidfd_send_signal(child_fd, 0)
                with (self.state / 'runner.lock').open('rb+') as fd:
                    fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                if child_fd is not None:
                    try: signal.pidfd_send_signal(child_fd, signal.SIGKILL)
                    except ProcessLookupError: pass
                    finally: os.close(child_fd)
                if wrapper.poll() is None:
                    os.killpg(wrapper.pid, signal.SIGTERM)
                    wrapper.wait(timeout=10)

    def test_busy_status_only_reports_safe_owner_metadata(self):
        self.owner.write_text(json.dumps({'schema': 'bc.pack_test_owner.v1', 'token': 'secret-fixture-token',
            'pid': os.getpid(), 'process_started_at': '2026-01-01T00:00:00Z', 'kind': 'test',
            'selector': 'accidental-secret-selector', 'agent': 'private-handoff', 'command': 'build --password private-arg'}))
        with (self.state / 'runner.lock').open('wb') as fd:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.execute(self.lock, 'run', 'test', 'fixture', '--', 'touch', self.marker)
        self.assertEqual(75, result.returncode, result.stderr)
        self.assertIn(f'pid={os.getpid()} kind=test', result.stderr)
        for secret in ('secret-fixture-token', 'accidental-secret-selector', 'private-handoff', 'private-arg', '--password'):
            self.assertNotIn(secret, result.stderr + result.stdout)
        self.assertFalse(self.marker.exists())

    def test_canonical_release_operands_survive_external_cwd_and_nested_reentry(self):
        gradle = self.root / 'gradlew'
        gradle.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > only-a-unit-marker\n')
        gradle.chmod(0o700)
        caller = self.root / 'external-dir'; caller.mkdir()
        for opts, expected in [(['--fresh-source-plan', 'plan.json'], ['releaseFreshSourcePlan=plan.json']),
                               (['--visual-tier', 'package.json', '--visual-review', 'review.json'],
                                ['releaseVisualPackage=package.json', 'releaseVisualReview=review.json'])]:
            for already_locked in (False, True):
                with self.subTest(opts=opts, already_locked=already_locked):
                    prefix = [self.lock, 'run', 'release', 'fixture', '--'] if already_locked else []
                    reply = self.execute(*prefix, self.release, *opts, cwd=caller)
                    self.assertEqual(0, reply.returncode, reply.stderr)
                    command = self.marker.read_text().splitlines()
                    for pair in expected:
                        name, path = pair.split('=', 1)
                        self.assertIn(f'-P{name}={caller / path}', command)

    def test_identical_checkouts_keep_live_invocation_paths_under_shared_kotlin_cache(self):
        a, b = self.root / 'checkout-a', self.root / 'checkout-b'
        for checkout in (a, b):
            checkout.mkdir()
            shutil.copy2(ROOT / 'test.main.kts', checkout / 'test.main.kts')
            shutil.copy2(ROOT / 'pack-test-lock.main.kts', checkout / 'pack-test-lock.main.kts')
            self.copy_child_supervisor(checkout)
            gradle = checkout / 'gradlew'
            gradle.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@" > only-a-unit-marker\n')
            gradle.chmod(0o700)
        options = ['smoke', '--client', 'fixture-client.zip', '--server', 'fixture-server.zip']
        for checkout, cwd in ((a, a), (b, a)):
            marker = checkout / self.marker.name
            result = self.execute(checkout / 'test.main.kts', *options, cwd=cwd)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(str(checkout), marker.read_text().splitlines()[0])
            self.assertIn(f'-PsessionServer={cwd / "fixture-server.zip"}', marker.read_text().splitlines())
            self.assertFalse((checkout / 'generated').exists())
            marker.unlink()
        self.assertFalse((a / self.marker.name).exists())

    def test_legacy_release_checks_outer_and_direct_dispatch_before_work(self):
        gradle = self.root / 'gradlew'
        gradle.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > only-a-unit-marker\n')
        gradle.chmod(0o700)
        opts = ['--visual-tier', 'not-a-real-candidate.json', '--visual-review', 'not-a-real-review.json']
        env = self.stale_environment()
        for prefix, extra in [([], env), (['--lock-dispatch'], env), (['--lock-dispatch'], dict(env, BC_PACK_TEST_LOCK_TOKEN='wrong'))]:
            with self.subTest(prefix=prefix, token=extra['BC_PACK_TEST_LOCK_TOKEN']):
                result = self.execute(self.release, *prefix, *opts, extra=extra)
                self.assertEqual(75, result.returncode, result.stderr)
                self.assertFalse(self.marker.exists())
                self.assertFalse((self.root / 'generated').exists())
        result = self.execute(self.release, *opts)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual('validateFreshVisualTier', self.marker.read_text().splitlines()[1])
        self.assertFalse(self.owner.exists())
        self.assertFalse((self.root / 'generated').exists())


if __name__ == '__main__':
    unittest.main()
