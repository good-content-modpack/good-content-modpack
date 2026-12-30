"""Control-plane regressions. No runtime or live PT state."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pt_baseline
import pt_retry
import pt_storage
from pt_control import (Control, StopRun, active, brief, capacity, failure_excerpt, recovery_commands,
                        signal_run, status)
from pt_checks import failure_first, prepare_fission_fixture, prepare_village_walls_fixture
from pt_inputs import art_profile, key
from pt_impact import harness_keys, suite_harness
from pt_plan import PACK
from pt_records import Records
from pt_release import environment_key, execute_all
from pt_snapshot import jar_hash


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.records = Records(self.root / 'state')
        self.calls = []
        self.order = ['server-kit', 'smoke', 'pack-unit', 'tele-soak']
        self.inputs = {n: {'test': n} for n in self.order}
        self.plan = {'serial': 1, 'order': self.order, 'inputs': self.inputs, 'commits': {'a': 'head'}}
        self.failing_suite = None

    def run_check(self, name, log):
        self.calls.append(name)
        log.write_text(name)
        if self.failing_suite == name:
            raise ValueError('fixture failure')
        return []

    def attempt(self, number, area='attempts', **kwargs):
        self.records.put(f'{area}/{number}/plan.json', self.plan)
        return execute_all(self.records, self.order, self.inputs, self.run_check, {'mode': 'validated'},
                           False, str(number), 1, area=area, gate=True, **kwargs)

    def test_failure_first_uses_last_observed_rc_not_diagnostics_or_unrun(self):
        order = ['server-kit', 'smoke', 'pack-unit', 'recipes', 'unit-a', 'compile-b',
                 'repo-a', 'repo-b', 'city-bootstrap', 'city-restart', 'industrial-heat', 'tele-soak']
        self.assertEqual(failure_first(self.records, order), order)
        for name in ('pack-unit', 'repo-a', 'repo-b', 'city-restart', 'industrial-heat'):
            self.records.put(f'attempts/9/{name}/result.json', {'status': 'failed'})
        self.records.put('attempts/10/pack-unit/result.json', {'status': 'passed'})
        self.records.put('attempts/10/repo-b/result.json', {'status': 'interrupted'})
        self.records.put('diagnostics/11/repo-a/result.json', {'status': 'passed'})
        self.records.put('diagnostics/11/recipes/result.json', {'status': 'failed'})
        self.assertEqual(failure_first(self.records, order), ['server-kit', 'smoke', 'unit-a', 'compile-b',
            'repo-a', 'repo-b', 'city-bootstrap', 'city-restart', 'industrial-heat', 'pack-unit', 'recipes', 'tele-soak'])
        with self.assertRaises(ValueError):
            failure_first(self.records, order + ['repo-a'])
        with self.assertRaises(ValueError):
            failure_first(self.records, order[1:])
        path = self.records.root / 'attempts/9/repo-a/result.json'
        path.write_text(path.read_text().replace('failed', 'passed'))
        with self.assertRaisesRegex(ValueError, 'changed record'):
            failure_first(self.records, order)

    def test_failure_hints_are_bounded_and_not_a_test_or_retry_override(self):
        self.records.put('attempts/7/plan.json', dict(self.plan, offline=True))
        def run(name, log):
            log.write_text('[LogTestReporter]: echo.denied failed! archive not readable\n' +
                           'Execution failed for task :runGameTestServer\n')
            if name == 'pack-unit':
                raise ValueError(f'command failed (1): {log}')
            return []
        results = execute_all(self.records, self.order, self.inputs, run, {'mode': 'shadow'}, True,
                              '7', 1, gate=True, offline=True)
        self.assertNotIn('tele-soak', results)
        self.assertFalse((self.records.root / 'attempts/7/tele-soak').exists())
        self.assertEqual(status(self.records, 7)['counts']['unrun'], 1)
        self.assertEqual(results['pack-unit']['status'], 'failed')
        report = status(self.records, 7)
        text = brief(report)
        self.assertIn('echo.denied failed! archive not readable', text)
        self.assertIn('./release.main.kts retry --suite pack-unit --attempt 7 --offline', text)
        self.assertNotIn('--incident', text)
        self.assertNotIn('--flake', text)
        self.records.put('diagnostics/12/plan.json', self.plan)
        self.records.put('diagnostics/12/pack-unit/start.json', {'inputs': self.inputs['pack-unit']})
        self.records.put('diagnostics/12/pack-unit/result.json', {'status': 'passed'})
        self.records.put('attempts/13/smoke/start.json', {'inputs': self.inputs['smoke']})
        updated = status(self.records, 7)
        self.assertEqual(updated['counts'], report['counts'])
        self.assertIn('retry --suite pack-unit --attempt 12 --offline', brief(updated))
        log = self.root / 'example.log'
        self.assertEqual(failure_excerpt(log), [])
        log.write_text('[industrial-heat] {"type":"heat_case","status":"failed","reason":"lost age"}\n')
        self.assertEqual(failure_excerpt(log), ['lost age'])
        log.write_text(''.join(f'AssertionError: {i}\x1b[31m' + 'x'*500 + '\n' for i in range(10)))
        hints = failure_excerpt(log)
        self.assertEqual(len(hints), 5)
        self.assertTrue(all(len(s) <= 300 and s.isprintable() for s in hints))

    def test_smoke_and_kit_hard_gates_leave_unrun_not_failed_or_passed(self):
        for i, name in enumerate(self.order[:2], 1):
            self.calls.clear()
            self.failing_suite = name
            checks = self.attempt(i)
            self.assertEqual(self.calls, self.order[:i])
            self.assertEqual(checks[name]['status'], 'failed')
            self.assertEqual(status(self.records, i)['counts']['unrun'], 4-i)
            self.assertNotIn('pack-unit', checks)

    def test_crash_report_distinguishes_missing_result_from_unrun_and_preserves_offline(self):
        policy = {'mode': 'shadow', 'publication': False}
        self.records.put('packages/00000001.json', {'serial': 1, 'previous': None})
        self.records.put('attempts/7/plan.json', dict(self.plan, policy=key(policy), offline=True))
        self.records.put('attempts/7/server-kit/result.json', {'status': 'passed'})
        self.records.put('attempts/7/smoke/start.json', {'inputs': self.inputs['smoke']})
        with Control(self.records.root, 'test').own() as owner:
            owner.boundary('checking', attempt='7')
            live = status(self.records)
            self.assertIn('Running: smoke', brief(live))
            self.assertFalse(recovery_commands(self.records, live, policy))
        report = status(self.records)
        self.assertEqual(report['counts'], {'passed': 1, 'interrupted': 1, 'unrun': 2})
        self.assertEqual(report['unrun'], ['pack-unit', 'tele-soak'])
        report['recovery'] = recovery_commands(self.records, report, policy)
        self.assertEqual(report['prior_passes'], ['server-kit'])
        report['harness_changed'] = ['server-kit']
        text = brief(report)
        self.assertIn('1/1 prior passes have changed harness inputs', text)
        self.assertIn('Other inputs and proofs not checked', text)
        self.assertIn('Interrupted: smoke (no result)', text)
        self.assertIn('Unrun: pack-unit, tele-soak', text)
        self.assertNotIn('Running:', text)
        self.assertIn('test --force-test --offline', text)
        self.assertIn('not fresh): ./release.main.kts resume 1 --offline', text)
        self.assertFalse(recovery_commands(self.records, report, dict(policy, publication=True)))
        self.assertFalse(recovery_commands(self.records, report, dict(policy, revision=2)))
        self.assertFalse(recovery_commands(self.records, dict(report, diagnostic={'id': '8'}), policy))
        self.records.put('pending.json', {'work': 'unsealed'})
        self.assertFalse(recovery_commands(self.records, report, policy))
        (self.records.root / 'pending.json').unlink()
        self.records.put('packages/00000002.json', {'serial': 2, 'previous': key({'serial': 1, 'previous': None})})
        self.assertFalse(recovery_commands(self.records, report, policy))
        start = self.records.root / 'attempts/7/smoke/start.json'
        start.write_text(start.read_text().replace('smoke', 'other'))
        with self.assertRaisesRegex(ValueError, 'changed record'):
            status(self.records)

    def test_pack_tests_do_not_reset_isolated_mod_checks_on_resume(self):
        names = ['unit-a', 'compile-b', 'repo-a', 'pack-unit', 'smoke', 'industrial-heat']
        def inputs(path):
            with patch('pt_impact.subprocess.check_output', return_value=b'100644 blob abc\t' + path + b'\0'):
                keys = harness_keys(self.root, 'HEAD')
            return {n: {'harness': suite_harness(n, keys)} for n in names}
        before = inputs(b'src/test/kotlin/Old.kt')
        after = inputs(b'src/test/kotlin/New.kt')
        self.assertEqual([n for n in names if before[n] != after[n]], ['pack-unit'])
        heat = inputs(b'test-support/forge/src/heatFixture/java/Case.java')
        self.assertEqual([n for n in names if after[n] != heat[n]], ['pack-unit', 'industrial-heat'])
        for path in (b'unknown', b'scripts/pt_checks.py', b'build.gradle.kts', b'src/main/kotlin/Runner.kt'):
            changed = inputs(path)
            self.assertTrue(all(after[n] != changed[n] for n in names))

        def attempt(number, data, force=False):
            def run(name, log):
                log.write_text(name)
                return []
            rows = execute_all(self.records, names, data, run, {'mode': 'shadow'}, force,
                               str(number), serial=14, resume=True)
            return [n for n in names if rows[n]['status'] == 'passed']
        self.assertEqual(attempt(1, before), names)
        self.records.put('attempts/2/unit-a/start.json', {'inputs': before['unit-a']})
        (self.records.root / 'attempts/1/repo-a/execution.log').write_text('changed')
        self.assertEqual(attempt(3, after), ['unit-a', 'repo-a', 'pack-unit'])
        self.assertEqual(attempt(4, after), [])
        self.assertEqual(attempt(5, after, True), names)

    def test_forced_passes_do_not_read_old_proofs_but_still_create_fresh_receipts(self):
        self.attempt(1)
        self.calls.clear()
        self.records.put('attempts/2/plan.json', self.plan)
        with patch.object(self.records, 'receipt', side_effect=AssertionError('unexpected reuse lookup')):
            execute_all(self.records, self.order, self.inputs, self.run_check, {'mode': 'shadow'}, True,
                        '2', 1, gate=True)
        self.assertEqual(self.calls, self.order)
        for name in self.order:
            self.assertEqual(self.records.receipt(name, key(self.inputs[name]))['attempt'], '2')

    def test_no_inherited_smoke_except_explicit_same_serial_resume(self):
        first = self.attempt(1)
        self.calls.clear()
        self.attempt(2, baseline=first)
        self.assertEqual(self.calls, ['smoke'])
        self.calls.clear()
        self.attempt(3, resume=True)
        self.assertEqual(self.calls, [])
        self.assertEqual(status(self.records, 3)['counts']['inherited'], 4)
        self.attempt(4, baseline={})
        self.assertEqual(self.calls, self.order)

    def test_diagnostic_receipts_cannot_grant_credit_or_inherit(self):
        self.attempt(1, area='diagnostics')
        self.assertIsNone(self.records.receipt('smoke', key(self.inputs['smoke'])))
        self.attempt(2)
        self.calls.clear()
        self.attempt(3, area='diagnostics')
        self.assertEqual(self.calls, self.order)
        self.assertEqual(self.records.receipt('smoke', key(self.inputs['smoke']))['attempt'], '2')
        self.assertEqual(list(self.records.history()), [])

    def test_stop_after_recording_active_result_and_no_superseded_promotion(self):
        for number, reason in enumerate(('stopped', 'superseded'), 1):
            self.calls.clear()
            def run(name, log):
                signal_run(self.records.root, reason, str(number))
                return self.run_check(name, log)
            with Control(self.records.root, 'full').own() as owner, patch('pt_release.capacity'):
                owner.boundary('ready', attempt=str(number))
                with self.assertRaisesRegex(StopRun, reason):
                    execute_all(self.records, self.order, self.inputs, run, {'mode': 'shadow'}, True,
                                str(number), 1, gate=True, control=owner)
                self.assertEqual(self.calls, ['server-kit'])
                self.assertEqual(self.records.get(f'attempts/{number}/server-kit/result.json')['status'], 'passed')
                with self.assertRaisesRegex(StopRun, reason):
                    owner.boundary('finalizing')
            self.assertIsNone(active(self.records.root))

    def test_supervisor_activity_only_for_current_check_and_newer_batch_logs(self):
        base = 'attempts/7'
        self.records.put(f'{base}/plan.json', dict(self.plan, work=str(self.root)))
        self.records.put(f'{base}/pack-unit/start.json', {'inputs': self.inputs['pack-unit']})
        logs = self.root / PACK / 'build/tmp/tests/junit-71'
        logs.mkdir(parents=True)
        batch = logs / 'supervisor-python-5.log'
        batch.write_text('never show this text')
        outer = self.records.root / base / 'pack-unit/execution.log'
        os.utime(outer.with_name('start.json'), (100, 100))
        os.utime(batch, (110, 110))
        with Control(self.records.root, 'test').own() as owner:
            owner.boundary('checking', attempt='7', suite='pack-unit')
            text = brief(status(self.records))
            self.assertIn('Latest supervisor batch: 6', text)
            self.assertNotIn('never show this text', text)
            outer.write_text('Gradle resumed')
            self.assertNotIn('Latest supervisor batch', brief(status(self.records)))
            outer.unlink()
        self.assertNotIn('supervisor_log', status(self.records, 7)['started_without_result'][0])

    def test_provider_progress_uses_only_current_signed_workspace_and_never_grants_passes(self):
        lane = self.records.root / 'diagnostics'
        lane.mkdir(exist_ok=True)
        with Control(lane, 'retry').own() as control:
            control.boundary('preparing', serial=14)
            self.assertNotIn('provider_workspace', status(self.records, diagnostics=True))
            work = self.root / 'provider'
            logs = work / PACK / 'generated/test-evidence/run/release'
            logs.mkdir(parents=True)
            (logs / 'mod-one.log').write_text('started')
            (logs / 'mod-two.log').write_text('started')
            (logs / 'other.log').write_text('not a mod')
            ref = f"workspaces/{control.state['id']}/provider.json"
            row = dict(control.state, role='provider', work=str(work))
            self.records.put(ref, row)
            report = status(self.records, diagnostics=True)
            self.assertEqual(report['mod_logs_started'], 2)
            self.assertNotIn('counts', report)
            self.assertIn('suites not started', brief(report))
            self.assertIn(str(logs), brief(report))
            self.records.put('diagnostics/1/plan.json', self.plan)
            self.assertNotIn('provider_workspace', status(self.records, 1, diagnostics=True))
        # Registrations are immutable. Use a separate owner for the negative case.
        with Control(lane, 'retry').own() as control:
            control.boundary('preparing', serial=14)
            ref = f"workspaces/{control.state['id']}/provider.json"
            self.records.put(ref, dict(control.state, role='provider', work=str(work), birth='wrong'))
            with self.assertRaisesRegex(ValueError, 'provider owner mismatch'):
                status(self.records, diagnostics=True)

    def test_diagnostic_owner_cannot_overwrite_or_stop_rc(self):
        root = self.records.root
        lane = root / 'diagnostics'
        lane.mkdir()
        with Control(root, 'full').own() as rc, Control(lane, 'retry').own() as retry:
            rc.boundary('checking', suite='pack-unit')
            retry.boundary('preparing')
            self.assertEqual(status(self.records)['active']['action'], 'full')
            self.assertEqual(status(self.records, diagnostics=True)['active']['action'], 'retry')
            signal_run(lane, 'stopped')
            with self.assertRaises(StopRun):
                retry.boundary('checking')
            rc.boundary('checking', suite='recipes')
            self.assertNotIn('request', active(root))

    def test_low_space_stops_before_launch(self):
        with patch('pt_control.shutil.disk_usage') as space:
            space.return_value.free = 10 * 2**30
            with self.assertRaises(StopRun):
                capacity(self.root, 18)

    def test_village_wall_arena_is_dry_structure_free_and_fresh_only(self):
        prepare_village_walls_fixture(self.root)
        path = self.root / 'run-gametest/server.properties'
        properties = dict(line.split('=', 1) for line in path.read_text().splitlines())
        settings = json.loads(properties.pop('generator-settings'))
        self.assertEqual(properties, {'level-type': 'minecraft:flat', 'generate-structures': 'false', 'level-seed': '0'})
        self.assertEqual(settings, {'biome': 'minecraft:plains', 'features': False, 'lakes': False,
                                    'structure_overrides': [], 'layers': [
                                        {'block': 'minecraft:bedrock', 'height': 1},
                                        {'block': 'minecraft:dirt', 'height': 2},
                                        {'block': 'minecraft:grass_block', 'height': 1}]})
        self.assertFalse((self.root / 'server.properties').exists())
        path.write_text('existing')
        with self.assertRaises(FileExistsError):
            prepare_village_walls_fixture(self.root)
        self.assertEqual(path.read_text(), 'existing')

    def test_fission_fixture_serializes_only_fresh_game_test_startup(self):
        prepare_fission_fixture(self.root)
        config = self.root / 'run/gameTestServer/config/fml.toml'
        self.assertEqual(config.read_text(), 'maxThreads = 1\n')
        self.assertFalse((self.root / 'config').exists())
        config.write_text('existing')
        with self.assertRaises(FileExistsError):
            prepare_fission_fixture(self.root)
        self.assertEqual(config.read_text(), 'existing')

    def test_retry_requires_relevant_committed_input(self):
        old = {'dependencies': {'a': [], 'provider': []}, 'harness': 'old'}
        for irrelevant in (set(), {'other'}, {PACK}):
            self.assertFalse(pt_retry.relevant('unit-a', old, old, irrelevant))
        self.assertTrue(pt_retry.relevant('unit-a', old, old, {'provider'}))
        self.assertTrue(pt_retry.relevant('unit-a', old, dict(old, harness='new'), {PACK}))
        self.assertFalse(pt_retry.relevant('smoke', old, old, {'a'}))

    def test_ore_probe_bypasses_shared_bytecode_but_detects_source_and_library_drift(self):
        import sys
        package = self.root / 'PIL'
        (package / '__pycache__').mkdir(parents=True)
        source = package / '__init__.py'
        source.write_text('import os\nassert __cached__.startswith(os.devnull + os.sep)\n')
        native = self.root / 'pillow.libs/libfixture.so'
        native.parent.mkdir()
        native.write_bytes(b'library')
        with patch.dict('os.environ', GC_PT_ART_PYTHON=sys.executable, PYTHONPATH=str(self.root)):
            initial = art_profile()
            self.assertIsNotNone(initial)
            (package / '__pycache__/Image.cpython-313.pyc').write_bytes(b'unused')
            self.assertEqual(initial, art_profile())
            source.write_text('changed = True\n')
            changed = art_profile()
            self.assertIsNotNone(changed)
            self.assertNotEqual(initial, changed)
            native.write_bytes(b'changed library')
            self.assertNotEqual(changed, art_profile())

    def test_checkout_edits_do_not_change_frozen_pins_but_real_tool_drift_does(self):
        live, frozen = self.root / 'live', self.root / 'snapshot'
        for folder in (live, frozen):
            (folder / 'gradle').mkdir(parents=True)
            (folder / 'gradle/pt-inputs.json').write_text('{"powergrid":{},"pin":1}')
        with patch('pt_release.art_profile', return_value='fixture'), patch('pt_release.shutil.which', return_value=None), \
                patch('pt_release.subprocess.check_output', return_value='jdk') as java:
            initial = environment_key(frozen, True)
            (live / 'gradle/pt-inputs.json').write_text('{"powergrid":{},"pin":2}')
            self.assertEqual(initial, environment_key(frozen, True))
            self.assertNotEqual(initial, environment_key(live, True))
            java.return_value = 'other jdk'
            self.assertNotEqual(initial, environment_key(frozen, True))

    def test_promotion_rechecks_proofs_before_atomic_commit(self):
        self.records.put('attempts/1/plan.json', self.plan)
        item = {'serial': 1, 'pair': {'client': 'c', 'server': 's'}, 'components': {'a': {}}}
        def run(name, log):
            self.run_check(name, log)
            if name != 'smoke':
                return []
            receipt = log.parent / 'run.json'
            receipt.write_text(json.dumps(dict(status='passed', candidates=item['pair'], tier=name, run_id='run')))
            files = [log.parent / f'pt-{side}.json' for side in ('client', 'server')]
            for path in files:
                path.write_text('inventory')
            return [receipt, *files]
        results = execute_all(self.records, self.order, self.inputs, run, {'mode': 'shadow'}, True, '1', 1, gate=True)
        summary = dict(status='shadow', serial=1, attempt='1', identity=key(item), results=results, failures=[])
        with Control(self.records.root, 'full').own() as control, patch('pt_baseline.validate_inventory'), \
                patch('pt_baseline.configuration', return_value={'client': {}, 'server': {}}):
            proof = self.records.root / 'attempts/1/pack-unit/execution.log'
            proof.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'changed qualification proof'):
                pt_baseline.promote(self.records, item, summary, self.plan, control)
            self.assertIsNone(pt_baseline.latest(self.records, [item]))
            proof.write_text('pack-unit')
            pt_baseline.promote(self.records, item, summary, self.plan, control)
            self.assertEqual(pt_baseline.latest(self.records, [item])['attempt'], '1')

    def test_failed_intermediate_package_does_not_replace_canonical(self):
        history = [{'serial': 1}, {'serial': 2}]
        self.assertIsNone(pt_baseline.latest(self.records, history))
        summary = {'status': 'shadow'}
        self.records.put('attempts/1/summary.json', summary)
        files = {}
        for side in ('client', 'server'):
            path = self.records.root / 'canonical/1' / f'pt-{side}.json'
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(side)
            files[path.name] = jar_hash(path)
        manifest = {'files': files, 'serial': 1, 'identity': key(history[0]), 'summary': key(summary)}
        self.records.put('canonical/1/manifest.json', manifest)
        self.records.put('promotions/1.json', key(manifest))
        self.records.put('attempts/2/summary.json', {'status': 'failed'})
        self.assertEqual(pt_baseline.latest(self.records, history), manifest)
        with self.assertRaises(ValueError):
            pt_baseline.promote(self.records, history[1], {'attempt': '2', 'status': 'failed'}, {}, None)
        self.assertEqual(pt_baseline.latest(self.records, history), manifest)
        path.unlink()
        with self.assertRaises(ValueError):
            pt_baseline.latest(self.records, history)

    def test_incomplete_inventory_refused(self):
        path = self.root / 'server.json'
        row = {'keys': ['one'], 'tags': {'t': ['one']}, 'network_ids': {'one': 0}}
        data = {'schema': 'gc.pt.inventory.v1', 'side': 'server', 'run': 'one',
                'mods': dict.fromkeys(['minecraft', 'forge', 'recipe_exports'], 'version'), 'forge': {'f': row},
                'registries': {'minecraft:'+n: row for n in ('item', 'block', 'fluid')},
                'recipe_count': 2, 'recipes_network_base64': {'r': 'YQ=='}}
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'recipe'):
            pt_baseline.validate_inventory(path, 'server', 'one')
        with self.assertRaisesRegex(ValueError, 'identity'):
            pt_baseline.validate_inventory(path, 'server', 'two')

    def test_immutable_cache_reclamation_requires_second_copy_and_excludes_proofs(self):
        work = self.records.root / 'candidates/pt-sources-test'
        cache = self.root / 'cache'
        inputs = work / 'inputs'
        inputs.mkdir(parents=True)
        cache.mkdir()
        for name in ('kept.jar', 'proof.jar', 'duplicate.jar', 'missing.jar'):
            (inputs/name).write_text('bytes')
            if name != 'missing.jar':
                (cache/name).write_text('changed' if name == 'kept.jar' else 'bytes')
        item = dict(work=str(work), serial=1, previous=None, proofs={str(inputs/'proof.jar'): 'hash'})
        self.records.put('packages/00000001.json', item)
        # The test itself lives under TMPDIR. Model both durable and disposable
        # copies relative to the fixture's home, never the operator's real one.
        with patch.object(Path, 'home', return_value=self.root):
            transient = self.root / '.tmp/cache'
            transient.mkdir(parents=True)
            (transient / 'duplicate.jar').write_text('bytes')
            self.assertEqual(pt_storage.discard_duplicate_inputs(self.records, item, transient), 0)
            self.assertTrue((inputs / 'duplicate.jar').is_file())
            self.assertEqual(pt_storage.discard_duplicate_inputs(self.records, item, cache), 5)
        self.assertEqual({f.name for f in inputs.iterdir()}, {'proof.jar', 'kept.jar', 'missing.jar'})
        self.assertEqual((cache/'duplicate.jar').read_text(), 'bytes')

    def test_only_successful_owned_fixture_payloads_reclaimed(self):
        base = Path('attempts/1')
        work = self.root / '.tmp/pt-sources-test'
        work.mkdir(parents=True)
        self.records.put(base/'plan.json', dict(self.plan, owned=pt_storage.identity(work), work=str(work)))
        results = {}
        for name in ('smoke', 'tele-soak'):
            session = work / PACK / 'generated/test-evidence/pt-1' / name
            mods = session / 'fixture/client/mods'
            mods.mkdir(parents=True)
            for file in ('payload.jar', 'test.log', 'proof.bin'):
                (mods/file).write_text(file)
            (mods/'external').symlink_to(self.root, target_is_directory=True)
            results[name] = {'attempt': '1', 'status': 'passed' if name == 'smoke' else 'failed',
                             'proofs': {str(session/'run.json'): '', str(mods/'proof.bin'): ''}}
        self.records.put(base/'summary.json', {'attempt': '1', 'serial': 1, 'results': results, 'status': 'failed'})
        with patch('pathlib.Path.home', return_value=self.root):
            self.assertEqual(pt_storage.inventory(self.records)['attempts/1']['files'], 1)
            self.assertTrue((mods/'payload.jar').exists())
            pt_storage.inventory(self.records, base, apply=True)
            self.assertTrue((mods/'payload.jar').exists())
            self.assertEqual(pt_storage.inventory(self.records)['attempts/1']['files'], 0)


if __name__ == '__main__':
    unittest.main()
