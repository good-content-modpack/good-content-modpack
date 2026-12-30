"""Unit tests for the supervisor's isolated contract writer; no launcher is sourced."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


SUPERVISOR = Path(__file__).resolve().parents[3] / 'lineage-world-succession-and-inheritance-server.sh'


class LineageContractPublicationUnitTest(unittest.TestCase):
    def publish(self, target, *, fail_sync=False):
        function = re.search(r'^atomic_write\(\) \{\n.*?^\}', SUPERVISOR.read_text(), re.M | re.S).group()
        mock_sync = 'sync() { [[ "${@: -1}" != *.partial.* ]]; }\n' if fail_sync else ''
        return subprocess.run(
            ['bash', '--noprofile', '--norc', '-c', mock_sync + function + '\natomic_write "$1" new value',
             'atomic_write_unit', str(target)],
            env={**os.environ, 'BASH_ENV': ''}, capture_output=True, check=False,
        )

    def test_stale_fixed_partial_does_not_redirect_or_block_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'contract'
            stale = Path(directory) / 'contract.partial'
            stale.write_text('old retained evidence')
            result = self.publish(target)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual('new\nvalue\n', target.read_text())
            self.assertEqual('old retained evidence', stale.read_text())
            self.assertFalse(list(target.parent.glob('contract.partial.*')))

    def test_control_fsync_still_precedes_rename_and_directory_sync_is_mandatory(self):
        function = re.search(r'^atomic_write\(\) \{\n.*?^\}', SUPERVISOR.read_text(), re.M | re.S).group()
        probe = '''
sync() {
  printf '%s\\n' "$*"
  if [[ "${@: -1}" == *.partial.* ]]; then
    [[ $(<"$contract") == old ]] && command sync "$@"
  else
    [[ $(<"$contract") == "$magic" ]] || exit 93
    command sync "$@" || exit 94
    return 92
  fi
}
contract=$1; magic=$2
atomic_write "$contract" "$magic"
'''
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'contract'
            for magic in ('BC_PRESTIGE_SUCCESSOR_LAUNCH_INTENT_V1', 'BC_PRESTIGE_ACTIVE_SUCCESSOR_V2',
                          'BC_PRESTIGE_SHUTDOWN_V5', 'BC_PRESTIGE_TRANSACTION_PHASE_V2'):
                target.write_text('old')
                result = subprocess.run(['bash', '-c', function + probe, 'test', str(target), magic],
                                        env={**os.environ, 'BASH_ENV': ''}, text=True, capture_output=True)
                self.assertEqual(92, result.returncode, result.stderr)
                prefix = '-f -- ' if magic.endswith('PHASE_V2') else '-- '
                file_sync, directory_sync = result.stdout.splitlines()
                self.assertTrue(file_sync.startswith(prefix + str(target) + '.partial.'))
                self.assertEqual(prefix + directory, directory_sync)

    def test_failed_file_sync_keeps_previous_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'contract'
            target.write_text('previous complete value')
            result = self.publish(target, fail_sync=True)
            self.assertNotEqual(0, result.returncode)
            self.assertEqual('previous complete value', target.read_text())
            self.assertFalse(list(target.parent.glob('contract.partial.*')))
