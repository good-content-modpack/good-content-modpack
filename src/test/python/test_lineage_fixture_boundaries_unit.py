import io
import os
from pathlib import Path
import signal
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

import test_world_axiom_supervisor as supervisor
from test_world_axiom_supervisor import PACK, run_isolated_fixture


class LineageFixtureBoundariesUnit(unittest.TestCase):
    def test_java_check_reads_actual_version_after_benign_options_notice(self):
        text = (PACK / 'lineage-world-succession-and-inheritance-server.sh').read_text()
        check = text[text.index('java_major() {'):text.index('export BC_JAVA="$JAVA"')]
        launcher = (PACK / 'run.sh').read_text()
        self.assertNotIn(' -version', launcher)
        self.assertIn('exec "$SCRIPT_DIR/lineage-world-succession-and-inheritance-server.sh" "$@"', launcher)
        for banner, status, expected in [
            ('openjdk version "17.0.17" 2025-10-21', 0, None),
            ('java version "17"', 0, None),
            ('openjdk version "21.0.1"', 0, 'requires Java 17, found 21'),
            ('java version "1.8.0_452"', 0, 'requires Java 17, found 8'),
            ('not a Java version banner "17.0.17"', 0, 'could not determine Java version'),
            ('openjdk version "17.0.17"', 6, 'could not determine Java version'),
        ]:
            with self.subTest(banner=banner, status=status):
                # The function is the only executed check; neither launcher nor logging/world paths run.
                script = '''set -Eeuo pipefail
                    fixture_java() {
                        [[ "$1" == -version ]] || return 99
                        printf 'Picked up JAVA_TOOL_OPTIONS: -Dtest.version="21.0.1"\n%s\npost-banner text\n' "$BANNER" >&2
                        return "$STATUS"
                    }
                    die() { printf '%s\n' "$*" >&2; exit 1; }
                    JAVA=fixture_java
                ''' + check
                result = subprocess.run(['bash', '-c', script], text=True, capture_output=True, timeout=5,
                                        env=dict(os.environ, BANNER=banner, STATUS=str(status)))
                self.assertEqual(0 if expected is None else 1, result.returncode, result.stderr)
                if expected is not None:
                    self.assertIn(expected, result.stderr)

    def test_launcher_rejects_searchable_directory_before_supervisor(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'run.sh').write_bytes((PACK / 'run.sh').read_bytes())
            stub = root / 'lineage-world-succession-and-inheritance-server.sh'
            stub.write_text('#!/bin/bash\nprintf supervisor-called\n')
            stub.chmod(0o700)
            result = subprocess.run(['bash', str(root / 'run.sh')], capture_output=True, text=True, timeout=5,
                                    env=dict(os.environ, BC_JAVA=str(root)))
        self.assertEqual(1, result.returncode)
        self.assertEqual('', result.stdout)
        self.assertIn('Java was not found', result.stderr)

    def test_packwiz_alias_preserves_literal_arguments_with_stub_only(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            stub = root / 'packwiz'
            stub.write_text('#!/bin/bash\nprintf \'%s\\0\' "$@"\n')
            stub.chmod(0o700)
            (root / 'matched.txt').touch()
            result = subprocess.run(['/bin/bash', str(PACK / 'pca.sh'), 'has spaces', '*.txt', ''], cwd=root,
                                    env=dict(os.environ, PATH=str(root)), capture_output=True, timeout=5, check=True)
        self.assertEqual(b'cf\0install\0has spaces\0*.txt\0\0', result.stdout)

    def test_supervisor_fixture_owner_cleans_even_a_partial_constructor(self):
        owner = supervisor.WorldAxiomSupervisorTests()
        owner.setUp()
        self.addCleanup(owner.doCleanups)
        root = Path(supervisor.FIXTURE_WORKSPACE.get())
        normal = root / 'ordinary-evidence.txt'
        normal.write_text('synthetic receipt')
        with patch('test_world_axiom_supervisor.shutil.copy2', side_effect=OSError('unit constructor fault')):
            with self.assertRaisesRegex(OSError, 'unit constructor fault'):
                supervisor.SupervisorFixture()
        self.assertEqual(1, len(list(root.glob('fixture-*'))))
        self.assertTrue(owner.doCleanups())
        self.assertFalse(root.exists())
        with self.assertRaises(LookupError):
            supervisor.FIXTURE_WORKSPACE.get()

    def test_fixture_queue_wait_flushes_once_and_restarts_quiet_window_after_contention(self):
        counters = ['0 ' * 10 + str(ms) for ms in (0, 100, 200, 1900, 2000, 2100, 2200)]
        with patch.object(supervisor.subprocess, 'run') as sync, patch.object(Path, 'is_file', return_value=True), \
                patch.object(Path, 'read_text', side_effect=counters), patch.object(supervisor.time, 'sleep') as sleep, \
                patch.object(supervisor.time, 'monotonic', side_effect=range(12)):
            supervisor.await_fixture_io()
            sync.assert_called_once_with(['sync', '-f', '--', supervisor.TEMP], check=True)
            self.assertEqual(6, sleep.call_count)

    def test_fixture_preflush_failure_is_fatal_even_without_block_statistics(self):
        with patch.object(Path, 'is_file', return_value=False), patch.object(supervisor.subprocess, 'run') as sync:
            supervisor.await_fixture_io()
            sync.assert_called_once_with(['sync', '-f', '--', supervisor.TEMP], check=True)
            sync.side_effect = subprocess.CalledProcessError(1, 'sync')
            with self.assertRaises(subprocess.CalledProcessError):
                supervisor.await_fixture_io()

    def test_fixture_timeout_reports_last_phase_before_owner_cleanup(self):
        owner = supervisor.WorldAxiomSupervisorTests()
        owner.setUp()
        self.addCleanup(owner.doCleanups)
        fixture = supervisor.SupervisorFixture(mode='bad_axiom_digest')
        def timeout(command, *, output, **kwargs):
            output.write('publishing archive checksum')
            raise subprocess.TimeoutExpired(command, 120)
        with patch.object(supervisor, 'run_isolated_fixture', side_effect=timeout) as run, \
                patch('sys.stderr', new_callable=io.StringIO) as log:
            with self.assertRaises(subprocess.TimeoutExpired):
                fixture.run()
            run.assert_called_once()
            self.assertIn('bad_axiom_digest', log.getvalue())
            self.assertIn('publishing archive checksum', log.getvalue())

    def test_fixture_cleanup_signals_owned_group_before_reaping_even_on_timeout(self):
        for exit_state, timeout, return_code in [(object(), 1, 86), (None, 0, -9)]:
            with self.subTest(timeout=timeout):
                os_calls = Mock()
                os_calls.process.pid = 1234
                os_calls.process.returncode = return_code
                os_calls.waitid.return_value = exit_state
                with patch('test_world_axiom_supervisor.subprocess.Popen', return_value=os_calls.process) as start, \
                        patch('test_world_axiom_supervisor.os.waitid', os_calls.waitid), \
                        patch('test_world_axiom_supervisor.os.killpg', os_calls.killpg):
                    if exit_state is None:
                        with self.assertRaises(subprocess.TimeoutExpired):
                            run_isolated_fixture(['fixture'], env={}, cwd=None, output=None, timeout=timeout)
                    else:
                        result = run_isolated_fixture(['fixture'], env={}, cwd=None, output=None, timeout=timeout)
                        self.assertEqual(86, result.returncode)
                self.assertTrue(start.call_args.kwargs['start_new_session'])
                self.assertEqual([call.waitid(os.P_PID, 1234, os.WEXITED | os.WNOWAIT | os.WNOHANG),
                                  call.killpg(1234, signal.SIGKILL), call.process.wait(timeout=5)], os_calls.mock_calls)


if __name__ == '__main__':
    unittest.main()
