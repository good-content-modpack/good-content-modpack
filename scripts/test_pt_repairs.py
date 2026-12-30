"""Repair admission with disposable receipts. No Gradle, Minecraft or live PT state."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from pt_inputs import key
from pt_plan import PACK
from pt_records import Records
from pt_release import launch
from pt_retry import admit, pending_repairs, select
from pt_snapshot import jar_hash


class RepairGate(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.records = Records(Path(root.name))
        self.commits = {PACK: 'runner', 'rail': 'fix'}
        self.name = 'repo-rail'
        self.opts = SimpleNamespace(action='retry', suite=[self.name], tests=None, failed=False,
                                    incident=None, flake=None, attempt=1, mod=None, closure=None, force_build=False)

    def record(self, number, passed=False, area='diagnostics', *, environment='local', **extra):
        base = Path(area) / str(number)
        name = self.name
        inputs = {'suite': name, 'environment': environment, 'dependencies': {'rail': ['fix', 'hash']}}
        if name == 'smoke':
            inputs.pop('dependencies')
            inputs['distribution'] = ['client', 'server']
        plan = dict(commits=self.commits, order=[name], source='attempts/1', serial=1, inputs={name: inputs})
        plan.update(extra)
        self.records.put(base / 'plan.json', plan)
        self.records.put(base / name / 'start.json', {'inputs': inputs})
        log = self.records.root / base / name / 'execution.log'
        log.write_text('execution')
        result = dict(attempt=base.name, serial=1, fingerprint=key(inputs), status='passed' if passed else 'failed',
                      proofs={str(log): jar_hash(log)})
        self.records.put(base / name / 'result.json', result)
        if passed:
            self.records.put(base / 'summary.json', dict(attempt=base.name, serial=1, results={name: result},
                             status='diagnostic-passed', failures=[], unrun=[]))
        return log

    def pending(self):
        return pending_repairs(self.records, self.commits, 1)

    def test_stopped_failure_blocks_every_broad_entry_before_retirement_or_freeze(self):
        self.record(1, area='attempts')
        self.records.put('attempts/1/end.json', {'reason': 'stopped'})
        prior = {'components': {n: {'version': '0.0.0'} for n in self.commits}, 'serial': 1}
        report = {'components': {n: {'commit': c, 'proposed': '0.0.1'} for n, c in self.commits.items()}, 'blockers': {}}
        with patch.object(self.records, 'history', return_value=[prior]), patch('pt_release.plan', return_value=report), \
                patch('pt_release.pt_baseline.latest', return_value=None), patch('pt_release.pt_retention.automatic') as retire, \
                patch('pt_release.freeze') as freeze:
            for action in ['build', 'release', 'test', 'resume', 'full', 'diff', 'retry']:
                opts = SimpleNamespace(action=action, suite=None, force_build=True, force_test=True)
                with self.assertRaisesRegex(ValueError, 'repo-rail 0/2'):
                    launch(opts, Path('unused'), self.records, Mock(), True, True)
            retire.assert_not_called()
            freeze.assert_not_called()
        for suites in [['smoke'], [self.name, 'smoke']]:
            self.opts.suite = suites
            with self.assertRaisesRegex(ValueError, 'Repair gate'):
                admit(self.opts, self.pending(), True)

    def test_confirm_against_failure_not_last_green_and_recheck_proofs(self):
        self.record(1, area='attempts')
        self.record(2, True)
        self.assertEqual(self.pending()[self.name]['confirmed'], 1)
        self.opts.attempt = 2
        self.opts.repair = admit(self.opts, self.pending(), True)
        inputs = self.records.get('attempts/1/plan.json')['inputs']
        with self.assertRaisesRegex(ValueError, 'no relevant committed fix'):
            select(self.records, self.opts, {}, [self.name], inputs, {'unrelated'})
        self.assertEqual(select(self.records, self.opts, {}, [self.name], inputs, {'rail'}), ([self.name], 'attempts/1'))
        log = self.record(3, True)
        self.assertEqual(self.pending(), {})
        self.assertTrue(pending_repairs(self.records, dict(self.commits, rail='other'), 1))
        log.write_text('tampered')
        self.assertEqual(self.pending()[self.name]['confirmed'], 0)

    def test_intervening_failure_filter_flags_or_different_inputs_cannot_unlock(self):
        self.record(1, area='attempts')
        self.record(2, True)
        for i, change in enumerate([dict(tests='a.b'), dict(flake='probe'), dict(incident='infra'),
                                    dict(order=[self.name, 'other']), dict(environment='other')], 3):
            self.record(i, True, **change)
            self.assertIn(self.name, self.pending())
        self.record(8, True)
        self.assertIn(self.name, self.pending())
        self.record(9, True)
        self.assertFalse(self.pending())
        self.record(10)
        self.assertEqual(self.pending()[self.name]['failure'], 'diagnostics/10')
        self.record(11, True)
        self.assertEqual(self.pending()[self.name]['confirmed'], 0)

    def test_runtime_needs_real_bytes_only_build_may_make_them(self):
        self.name = 'smoke'
        self.record(1, area='attempts')
        self.opts.action = 'build'
        self.assertIsNone(admit(self.opts, self.pending(), True))
        with self.assertRaises(ValueError):
            admit(self.opts, self.pending(), False)
        self.opts.force_build = True
        with self.assertRaises(ValueError):
            admit(self.opts, self.pending(), True)
        self.record(2, True)
        self.record(3, True)
        self.assertFalse(self.pending())
        self.assertIn(self.name, pending_repairs(self.records, self.commits, 2))
