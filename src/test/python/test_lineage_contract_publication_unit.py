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

    def test_failed_file_sync_keeps_previous_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'contract'
            target.write_text('previous complete value')
            result = self.publish(target, fail_sync=True)
            self.assertNotEqual(0, result.returncode)
            self.assertEqual('previous complete value', target.read_text())
            self.assertFalse(list(target.parent.glob('contract.partial.*')))
