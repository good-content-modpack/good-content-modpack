"""Operator views use disposable signed records, never the operator's live ledger."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pt_control import Control, brief, status
import pt_operator as op
import pt_release
from pt_plan import PACK
from pt_records import Records
from pt_retry import affected, preview_cost


class OperatorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.records = Records(self.root / 'state')
        self.name = 'repo-example'

    def result(self, base, state, **extras):
        base = Path(base)
        plan = dict(serial=14, order=[self.name], work=str(self.root), inputs={self.name: {}},
                    offline=True, commits={PACK: base.name}, **extras)
        self.records.put(base / 'plan.json', plan)
        self.records.put(base / self.name / 'start.json', {'inputs': {}})
        if state:
            self.records.put(base / self.name / 'result.json', {'status': state, 'attempt': base.name})

    def test_preparation_error_precedes_previous_pass(self):
        self.result('diagnostics/1', 'passed')
        self.records.put('diagnostics/1/summary.json', {'status': 'diagnostic-passed'})
        control = Control(self.records.root / 'diagnostics', 'retry')
        with self.assertRaisesRegex(ValueError, 'compile failure'):
            with op.invocation(self.records, control, 'retry'), control.own():
                control.boundary('preparing')
                raise ValueError('compile failure')
        report = status(self.records, diagnostics=True)
        op.overview(self.records, self.root, report, True)
        self.assertIn('compile failure', brief(report).splitlines()[0])
        self.assertEqual(report['outcome'], 'diagnostic-passed')
        self.assertEqual(report['launch']['phase'], 'preparing')

    def test_start_without_end_reports_lost_owner(self):
        self.records.put('invocations/attempts/1/start.json', {'pid': 1, 'birth': 'wrong'})
        self.assertEqual(op.latest_launch(self.records, False)['status'], 'interrupted')

    def test_worklist_keeps_rc_failure_until_later_actual_rc_pass(self):
        self.result('attempts/10', 'passed')
        self.result('attempts/11', 'failed')
        self.result('attempts/12', 'failed')
        self.result('diagnostics/13', 'passed')
        self.records.put('diagnostics/13/summary.json', {'status': 'diagnostic-passed'})
        row, = op.worklist(self.records)
        self.assertEqual(row['occurrences'], ['12', '11'])
        self.assertEqual(row['status'], 'failed')
        self.assertEqual(row['diagnostic']['status'], 'passed')
        self.assertEqual(row['changed_since_pass'], {PACK: '12'})
        self.assertIn('--attempt 13 --offline', row['retry'])
        self.result('diagnostics/14', 'passed', tests='One.test')
        self.assertEqual(op.worklist(self.records)[0]['diagnostic']['status'], 'filtered pass')
        self.result('attempts/15', 'passed')
        self.assertEqual(op.worklist(self.records), [])

    def test_active_start_is_not_an_interruption(self):
        self.result('attempts/1', None)
        with Control(self.records.root, 'test').own() as owner:
            owner.boundary('checking', attempt='1')
            self.assertFalse(op.worklist(self.records))
        self.assertEqual(op.worklist(self.records)[0]['status'], 'interrupted')

    def test_watchdog_blocker_displayed_even_with_all_suite_passes(self):
        self.result('attempts/1', 'passed', launched=100)
        self.records.put('attempts/1/summary.json', {'status': 'failed', 'reproduced': {'xyz': {'signature': 'watchdog'}}})
        report = status(self.records)
        self.assertIn('Qualification blocked: watchdog', brief(report))
        self.assertGreater(report['elapsed_s'], 60)
        self.assertFalse(report['promoted'])

    def test_storage_totals_separate_checkouts_and_orphan_gaps(self):
        self.result('attempts/1', None)
        summary = op.storage_summary(self.records, {str(self.root): 'retained unresolved fixture',
            'cache': {'files': 2, 'bytes': 12}, 'clone': {'checkouts': 3,
            'payloads': {'attempts/2': {'files': 1, 'bytes': 20}}}})
        self.assertEqual(summary['eligible']['bytes'], 32)
        self.assertEqual(summary['eligible']['checkouts'], 3)
        self.assertIn('need fresh promoted passes: repo-example', op.storage_text(summary))

    def test_storage_does_not_suggest_promotion_can_repair_environment_drift(self):
        self.result('diagnostics/1', 'passed')
        self.records.put('diagnostics/1/end.json', {'reason': 'environment changed'})
        summary = op.storage_summary(self.records, {str(self.root): 'retained unresolved fixture'})
        self.assertIn('Manual evidence review: environment changed', op.storage_text(summary))
        self.assertNotIn('needs_fresh_promotion', summary['retained'][str(self.root)])

    def test_verify_cli_preview_is_read_only_and_run_uses_diagnostic_lane(self):
        state = self.root / '.local/state/good-content/pt'
        records = Records(state)
        records.put('packages/00000001.json', {'serial': 1, 'previous': None,
                                               'typed': {}, 'components': {PACK: {'version': '0.0.0'}}})
        report = {'components': {PACK: {'commit': 'head'}}}
        output = io.StringIO()
        with patch.object(Path, 'home', return_value=self.root), patch('pt_release.launch') as launch:
            with patch('sys.argv', ['pt', 'verify-changes', '--json']), redirect_stdout(output), \
                    patch('pt_release.plan', return_value=report), patch('pt_release.versions', return_value={PACK: '0.0.0'}), \
                    patch('pt_release.verification_graph', return_value={}), patch('pt_retry.affected', return_value={'selected': {}, 'new_candidate': False}):
                pt_release.main()
            self.assertEqual(json.loads(output.getvalue()), {'selected': {}, 'new_candidate': False,
                             'estimated_suite_s': 0, 'unknown_duration': [], 'provider_rebuild': []})
            launch.assert_not_called()
            self.assertFalse((state / 'invocations').exists())
            with patch('sys.argv', ['pt', 'verify-changes', '--run', '--offline']):
                pt_release.main()
            opts, _, _, control, replace, _ = launch.call_args.args
            self.assertTrue(opts.auto_select and opts.offline)
            self.assertEqual(opts.action, 'retry')
            self.assertEqual(control.root, state / 'diagnostics')
            self.assertFalse(replace)
            self.assertEqual(op.latest_launch(records, True)['action'], 'verify-changes')
            self.assertIsNone(op.latest_launch(records, False))
            self.assertEqual(len(list(records.history())), 1)

    def test_workflow_separates_development_from_rebuild_and_retest_cost(self):
        self.result('attempts/10', 'failed')
        graph = {'a': {'modId': 'a'}, 'b': {'modId': 'b', 'dependsOn': ['a']}, 'c': {'modId': 'c'}}
        prior = {'serial': 14, 'components': {n: {'commit': 'old', 'compiled_commit': 'old'} for n in graph}}
        def advice(same):
            selection = {n: {'mode': 'build' if n == 'a' and not same else 'sealed'} for n in graph}
            return '\n'.join(op.workflow(self.records, prior, graph, dict(a='new', b='old', c='old'), same, 'shadow', 5,
                                         selection=selection))
        same = advice(True)
        self.assertIn('0/3 planned provider rebuilds', same)
        self.assertIn('test --force-test runs all 5 checks with 0 mod rebuilds', same)
        self.assertIn('original packaged mod commits', same)
        self.assertIn('diff uses incremental providers and 5 fresh checks', same)
        changed = advice(False)
        self.assertIn('1/3 planned provider rebuilds', changed)
        self.assertIn('no dist, PT version or RC credit', changed)
        self.assertIn('build incrementally before exact-pair tests', changed)
        self.assertNotIn('test --force-test', changed)
        self.records.put('promotions/1.json', 'marker')
        self.assertIn('Shadow runs all 5 checks', advice(False))

    def test_failed_status_shows_harness_invalidation_without_suggesting_recovery(self):
        self.result('attempts/1', 'passed')
        self.records.put('attempts/1/summary.json', {'status': 'failed'})
        report = status(self.records)
        report['harness_changed'] = [self.name]
        text = brief(report)
        self.assertIn('1/1 prior passes have changed harness inputs', text)
        self.assertNotIn('./release.main.kts resume', text)

    def test_help_explains_development_without_state_or_launch(self):
        with patch('sys.argv', ['pt', '--help']), redirect_stdout(io.StringIO()) as output, \
                patch('pt_release.launch') as launch, self.assertRaises(SystemExit) as exit_:
            pt_release.main()
        self.assertEqual(exit_.exception.code, 0)
        self.assertIn('retry --suite NAME', output.getvalue())
        self.assertIn('verify-changes', output.getvalue())
        self.assertIn('no mod rebuild', output.getvalue())
        launch.assert_not_called()

    def test_cost_excludes_reused_dependents_and_only_times_passing_attempts(self):
        self.result('attempts/1', 'failed')
        report = {'new_candidate': True, 'selected': {self.name: {}}}
        selection = {'a': {'mode': 'build'}, 'b': {'mode': 'sealed'}}
        preview_cost(self.records, report, selection)
        self.assertEqual(report['provider_rebuild'], ['a'])
        self.assertEqual(report['unknown_duration'], [self.name])
        self.result('attempts/2', 'passed')
        selection['a']['mode'] = 'cached'
        preview_cost(self.records, report, selection)
        self.assertEqual(report['provider_rebuild'], [])
        self.assertEqual(report['unknown_duration'], [])

    def test_diagnostics_choose_latest_per_suite_without_launching_runtime(self):
        self.result('attempts/10', 'failed')
        self.result('diagnostics/12', 'failed')
        prior = {'components': {'example': {'sha256': 'abc'}}, 'pair': {'client_sha256': 'c', 'server_sha256': 's'}}
        graph = {'example': {'modId': 'example', 'review_matches': True}}
        policy = {'reviewed': {self.name: {'head': 'v', 'providers': []}}}
        keys = dict(common='c', repository='r', verification='v')
        with patch('pt_retry.changes_since_attempt', side_effect=lambda *a: {'example'} if a[-1] == '10' else set()), \
                patch('pt_impact.harness_keys', return_value=keys):
            report = affected(self.records, self.root, graph, {PACK: 'x', 'example': 'v'}, policy, prior, True)
        self.assertNotIn(self.name, report['selected'])
        self.assertIn('pack-unit', report['selected'])
        self.assertIn('tele-soak', report['explicit_runtime'])
        self.assertNotIn('tele-soak', report['selected'])
