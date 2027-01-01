import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from pt_candidate import manifest, contingent_versions, recover
from pt_checks import (ArtifactDrift, Checks, PrerequisiteError, UnsupportedProfile, bind_metadata,
                       can_share_unit, celestial_providers, city_planner_evidence, city_proofs, inputs_for,
                       machine_owner_evidence, results, suites, RUNTIME)
from pt_plan import PACK
from pt_snapshot import jar_hash
from pt_graph import dependencies, verification_graph
from pt_impact import jar_domains, harness_keys
from pt_inputs import key
from pt_publish import changes_for, reviewed_notes, scan, tested_kit as verified_kit
from pt_records import Records
from pt_release import execute_all


class ProfileChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_population_and_phase_boundaries(self):
        pack = Path(__file__).resolve().parents[1]
        policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
        graph = manifest(pack)
        expected = {'repo-' + m['modId'] for m in graph.values()}
        self.assertEqual(set(policy['reviewed']), expected)
        native = {k for k, row in policy['reviewed'].items() if row.get('native')}
        for row in policy['reviewed'].values():
            self.assertRegex(row['head'], r'^[a-f0-9]{40}$')
            self.assertLessEqual({'repo-' + p for p in row['providers']}, expected)
        self.assertGreaterEqual(len(native), 39)
        schedule = suites(graph, policy)
        self.assertEqual(len(schedule), len(set(schedule)))
        early = {'compile-dtgoety' if n == 'repo-dtgoety' else 'unit-' + n[5:] for n in native}
        self.assertEqual(early, {n for n in schedule if n.startswith(('unit-', 'compile-'))})
        self.assertLess(max(schedule.index(mid) for mid in early), min(schedule.index(mid) for mid in native))
        self.assertEqual(schedule[:2], ['server-kit', 'smoke'])
        self.assertEqual(tuple(n for n in schedule if n in RUNTIME), RUNTIME)
        self.assertEqual(tuple(schedule[1-len(RUNTIME):]), RUNTIME[1:])
        self.assertIn('repo-ore_deposits', native)
        self.assertNotIn('repo-auto_fading_survival_hud', native)

    def test_compile_and_fixture_edges_are_distinct_and_conservative(self):
        graph, commits, policy = {}, {}, {'reviewed': {}}
        for mid in ('consumer', 'fixture', 'provider', 'other'):
            path = self.root / 'mod_source' / mid
            path.mkdir(parents=True)
            def git(*args):
                return subprocess.check_output(['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@localhost',
                                                *args], cwd=path, text=True).strip()
            git('init', '-q')
            source = path / 'build.gradle'
            source.write_text("runtimeOnly files('fixture-1.jar')" if mid == 'consumer' else 'plugins { }')
            git('add', 'build.gradle')
            git('commit', '-qm', 'fixture')
            commits[mid] = git('rev-parse', 'HEAD')
            source.write_text('local unrelated edit')
            graph[mid] = {'modId': mid, 'artifact': mid + '-1.jar'}
            policy['reviewed']['repo-' + mid] = {'providers': [], 'head': commits[mid]}
        graph['fixture']['dependsOn'] = ['provider']
        policy['reviewed']['repo-provider']['providers'] = ['consumer']
        def deps():
            bound = verification_graph(self.root / 'pack', graph, commits, policy)
            return dependencies('consumer', bound, commits, policy)
        self.assertEqual(deps(), {'consumer', 'fixture', 'provider'})
        self.assertNotIn('dependsOn', graph['consumer'])
        policy['reviewed']['repo-other']['head'] = 'outdated'
        self.assertEqual(deps(), set(graph))
        policy['reviewed']['repo-other']['head'] = commits['other']
        policy['reviewed']['repo-provider']['head'] = 'outdated'
        self.assertEqual(deps(), set(graph))

    def test_single_review_change_does_not_reset_unrelated_evidence(self):
        pack = Path(__file__).resolve().parents[1]
        graph = manifest(pack)
        policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
        commits = {n: policy['reviewed']['repo-' + m['modId']]['head'] for n, m in graph.items()}
        pair = {'client_sha256': 'client', 'server_sha256': 'server'}
        def capture():
            return {s: inputs_for(s, graph, commits, commits, pair, 'env', policy) for s in suites(graph, policy)}
        before = capture()
        owner = 'repo-automated_excavation_fuel'
        policy['reviewed'][owner]['head'] = 'a' * 40
        after = capture()
        self.assertEqual({n for n in after if before[n] != after[n]}, {owner})
        policy['future_global_rule'] = 1
        self.assertTrue(all(after[n] != row for n, row in capture().items()))
        # Do not silently re-introduce a global reset via the pack Git tree.
        def commit(path, content):
            def git(*args):
                subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@localhost', *args],
                               cwd=self.root, check=True)
            (self.root / path).write_text(content)
            git('add', path)
            git('commit', '-qm', 'fixture')
            return harness_keys(self.root, 'HEAD')
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        (self.root / 'gradle').mkdir()
        first = commit('gradle/pt-policy.json', 'a')
        self.assertEqual(first, commit('gradle/pt-policy.json', 'b'))
        self.assertNotEqual(first, commit('runner', 'changed'))

    def test_only_indirect_single_output_versions_can_collapse(self):
        graph = {'root': {'modId': 'root'}, 'typed': {'modId': 'water_collection'}, 'leaf': {'modId': 'leaf'}}
        planned = dict.fromkeys(graph, '0.0.1')
        prior = {'mod_label': 'plain', 'components': {n: {'version': '0.0.0'} for n in graph}}
        report = {'components': {n: {'proposed': '0.0.0'} for n in graph}}
        report['components']['root']['proposed'] = '0.0.1'
        self.assertEqual(contingent_versions(graph, report, planned, prior), {'leaf'})
        self.assertFalse(contingent_versions(graph, report, planned, None))
        for legacy in (None, 'numeric'):
            self.assertFalse(contingent_versions(graph, report, planned, dict(prior, mod_label=legacy)))
        prior['components']['leaf']['compiled_commit'] = 'old'
        report['components']['leaf']['commit'] = 'new'
        self.assertFalse(contingent_versions(graph, report, planned, prior))

    def test_gameplay_projection_keeps_forge_and_secondary_metadata(self):
        source = (b'[[mods]]\r\nmodId="owner"\r\ndisplayName = "Owned"\r\nversion="1.2.3"\r\n'
                  b'[[mods]]\r\nmodId="extra"\r\ndisplayName="Extra"\r\n')
        with tempfile.TemporaryDirectory() as folder:
            artifact = Path(folder) / 'fixture.jar'
            def digest(descriptor, version='0.2.3'):
                with ZipFile(artifact, 'w') as jar:
                    jar.writestr('META-INF/mods.toml', descriptor)
                    jar.writestr('META-INF/better-content-source.properties', 'pt_version=' + version)
                return jar_domains(artifact)
            plain = digest(source)
            self.assertEqual(plain, digest(source, '0.2.4'))
            for old, new in [(b'Owned', b'Owned [0.2.3]'), (b'Owned', b'Owned [PT 0.2.3]'),
                             (b'Extra', b'Extra [0.2.3]'), (b'1.2.3', b'1.2.5')]:
                self.assertNotEqual(plain, digest(source.replace(old, new)))

    def test_resume_same_serial_only_in_shadow(self):
        records = Records(self.root)
        calls = []
        def run(name, log):
            calls.append(name)
            log.write_text('fixture')
            return []
        def attempt(n, serial, resume=True):
            return execute_all(records, ['smoke'], {'smoke': {}}, run, {'mode': 'shadow'}, False,
                               str(n), serial, resume)['smoke']['status']
        self.assertEqual(attempt(1, 1), 'passed')
        self.assertEqual(attempt(2, 1), 'inherited')
        self.assertEqual(attempt(3, 2), 'passed')
        self.assertEqual(attempt(4, 2, False), 'passed')
        self.assertEqual(len(calls), 3)

    def test_incomplete_latest_invocation_cannot_resurrect_a_pass(self):
        records = Records(self.root)
        def run(name, log):
            log.write_text(name)
            return []
        for attempt in ('1', '2'):
            execute_all(records, ['smoke'], {'smoke': {}}, run, {'mode': 'shadow'}, False, attempt)
        self.assertEqual(records.receipt('smoke', key({}))['attempt'], '2')
        (self.root / 'attempts/2/smoke/start.json').unlink()
        self.assertIsNone(records.receipt('smoke', key({})))

    def test_recover_after_durable_commit_rechecks_proofs_and_never_consumes_twice(self):
        records = Records(self.root)
        proof = self.root / 'archive'
        proof.write_bytes(b'original')
        item = {'work': str(self.root), 'serial': 1, 'previous': None, 'proofs': {str(proof): jar_hash(proof)}}
        records.put('packages/00000001.json', item)
        records.put('pending.json', {'work': str(self.root)})
        proof.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'packaged input changed'):
            recover(records, self.root)
        self.assertTrue((self.root / 'pending.json').exists())
        proof.write_bytes(b'original')
        self.assertEqual(recover(records, self.root), item)
        self.assertEqual(list(records.history()), [item])
        self.assertFalse((self.root / 'pending.json').exists())

    def test_interruption_never_reuses_partial_log(self):
        records = Records(self.root)
        def cancel(name, log):
            log.write_text('partial')
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            execute_all(records, ['smoke'], {'smoke': {}}, cancel, {'mode': 'shadow'}, False, '1', 1)
        self.assertEqual(records.get('attempts/1/smoke/result.json')['status'], 'interrupted')

    def test_blocked_unsupported_and_unsafe_are_different(self):
        records = Records(self.root)
        calls = []
        def fail(name, log):
            calls.append(name)
            raise {'missing': PrerequisiteError, 'unknown': UnsupportedProfile, 'changed': ArtifactDrift}[name](name)
        order = ['missing', 'unknown', 'changed', 'never']
        for i in (0, 1):
            rows = execute_all(records, order[i:], dict.fromkeys(order, {}), fail, {'mode': 'shadow'}, False, str(i+1), 1)
            self.assertEqual(list(rows), [order[i]])
        with self.assertRaises(ArtifactDrift):
            execute_all(records, order[2:], dict.fromkeys(order, {}), fail, {'mode': 'shadow'}, False, '3', 1)
        self.assertEqual(calls, order[:-1])
        self.assertEqual([records.get(f'attempts/{i}/{n}/result.json')['status'] for i, n in enumerate(calls, 1)],
                         ['blocked', 'unsupported', 'interrupted'])

    def test_metropolis_requires_every_pure_program_not_gradle_or_junit_success(self):
        repo = self.root / 'underwater-city-dimension'
        src = repo / 'src/test/java/com/goodcontent/underwatercity/AuthoredPaletteContracts.java'
        src.parent.mkdir(parents=True)
        src.touch()
        for program in ('FixtureCellsTest', 'FixtureTemplateBoundsUnit', 'MetropolisScenesUnit', 'WalkTransitionsTest'):
            src.with_name(program + '.java').touch()
        log = self.root / 'gradle.log'
        witnesses = {
            'planner:plannerSafetyUnits': 'Planner safety units: 5 passed',
            'runFixtureCellsTest': 'Fixture cell units: 3 passed',
            'runFixtureTemplateBoundsUnit': 'Fixture rotated-corner bounds unit passed',
            'runMetropolisScenesUnit': 'All 32 seed-bound camera poses are distinct, excluding ID and kind',
            'runWalkTransitionsTest': 'Walk transition units: 4 passed',
            'planner:contracts': 'PASS planner contracts: 1 assertions; 32 seeds;',
            'planner:fluidInterfaceContracts': 'PASS fluid-interface selection: 1 assertions;',
            'planner:hullContracts': 'PASS complete dry-envelope adjacency: 1 air cells, six faces;',
            'planner:metropolisContracts': 'PASS metropolis candidate: 1 assertions, 40 seeds x 3 regions;',
            'planner:metropolisJourneyContracts': 'PASS pure metropolis journey intentions checks=1 native_traversal=false',
            'planner:metropolisSupportContracts': 'MetropolisSupportContracts PASS checks=1 cells=1',
            'authoredPaletteContracts': 'PASS AuthoredPaletteContracts: 1 pure checks; native registry/physics NOT RUN',
        }
        def verify(omit=None):
            raw = ''.join(f'> Task :{task}\n{line}\n' for task, line in witnesses.items() if task != omit)
            log.write_text(raw + '> Task :verifyGeneration\nBUILD SUCCESSFUL\n')
            return results(repo, log, False, ['verifyGeneration'])
        self.assertEqual(verify(), [])
        for task in witnesses:
            with self.assertRaisesRegex(ValueError, task):
                verify(task)
        verify()
        prior = (log, jar_hash(log))
        tasks = [task for task in witnesses if task.startswith('planner:')]
        native = self.root / 'native.log'
        reader = self.root / 'restart-reader.log'
        native.write_text(''.join(f'> Task :{task} UP-TO-DATE\n' for task in tasks))
        reader.write_text(log.read_text())  # Gradle may legitimately re-execute.
        self.assertEqual(city_planner_evidence(prior, [native, reader]), log)
        for invalid in (' SKIPPED', ' FROM-CACHE', ' NO-SOURCE', '', f' UP-TO-DATE\n> Task :{tasks[0]} UP-TO-DATE'):
            reader.write_text(native.read_text().replace(' UP-TO-DATE', invalid, 1))
            with self.assertRaisesRegex(ValueError, 'planner:'):
                city_planner_evidence(prior, [native, reader])
        reader.write_text('')
        with self.assertRaisesRegex(ValueError, 'planner:'):
            city_planner_evidence(prior, [native, reader])
        log.write_text('changed')
        with self.assertRaises(ArtifactDrift):
            city_planner_evidence(prior, [native])
        src.with_name('AnotherTest.java').touch()
        with self.assertRaises(UnsupportedProfile):
            verify()

    def test_no_source_is_not_a_unit_pass_even_with_old_xml(self):
        (self.root / 'src/test').mkdir(parents=True)
        xml = self.root / 'build/test-results/test/TEST-old.xml'
        xml.parent.mkdir(parents=True)
        xml.write_text('<testsuite><testcase name="old"/></testsuite>')
        log = self.root / 'test.log'
        log.write_text('> Task :compileJava\n> Task :test NO-SOURCE\nBUILD SUCCESSFUL\n')
        with self.assertRaisesRegex(ValueError, 'executed JUnit'):
            results(self.root, log, False, ['compileJava'])

    def test_city_restart_binds_both_attempt_local_logs_and_palette(self):
        result = {'scenario': 'restart'}
        logs = []
        for key_, phase in [('writer', 'restart-write'), ('reader', 'restart-read')]:
            log = self.root / f'metropolis-{phase}.log'
            log.write_text(phase)
            logs.append(log)
            result[key_] = {'scenario': phase, 'log': str(log), 'log_sha256': jar_hash(log),
                            'seed': '7182', 'palette_profile': 'authored_modded', 'wrapper_acceptance': True}
        receipt = self.root / 'metropolis-native-result.json'
        receipt.write_text(json.dumps({'schema': 1, 'human_acceptance': False, 'result': result}))
        self.assertEqual(city_proofs(self.root, 'restart', 'authored_modded'), [receipt, *logs])
        with self.assertRaisesRegex(ValueError, 'restart-write'):
            city_proofs(self.root, 'restart', 'vanilla_core')
        logs[1].write_text('drift')
        with self.assertRaisesRegex(ValueError, 'restart-read'):
            city_proofs(self.root, 'restart', 'authored_modded')

    def test_only_proven_paired_native_lane_can_recheck_local_compilation(self):
        repo = self.root / 'example'
        repo.mkdir()
        definition = repo / 'build.gradle'
        definition.touch()
        checks = Checks.__new__(Checks)
        checks.by_id = {'example': repo}
        checks.graph = {'example': {'tasks': ['verifyFull']}}
        checks.reviews = {'repo-example': {'native': {'task': 'runGameTestServer'}}}
        checks.work = checks.pack = self.root
        checks.workers, checks.env, checks.completed_units = {}, {}, {}
        checks.offline, checks.test_filter = True, None
        first = self.root / 'unit.log'
        first.write_text('unit')
        with patch('pt_checks.run') as run, patch('pt_checks.results', return_value=[]):
            def verify(paired):
                checks.repository('example', self.root / 'native.log')
                args, _, env, _ = run.call_args.args
                self.assertIn('--no-build-cache', args)
                self.assertIn('runGameTestServer', args)
                self.assertIn(str(self.root / 'scripts/pt-verification.gradle'), args)
                self.assertEqual('--rerun-tasks' in args, not paired)
                self.assertEqual('GC_PT_COMPLETED_UNIT' in env, paired)
            verify(False)
            checks.completed_units['example'] = {first: jar_hash(first)}
            verify(True)
            definition.write_text('verifyCoverageInputs')
            verify(False)
            definition.write_text('')
            first.write_text('tampered')
            with self.assertRaises(ArtifactDrift):
                verify(True)
            self.assertEqual(run.call_count, 3)

    def test_machine_owner_reuse_binds_all_four_nested_builds(self):
        unit = self.root / 'unit.log'
        native = self.root / 'native.log'
        owners = ('SpiceApi', 'WaterApi', 'IndustrialHeat', 'RailBeetle')
        tasks = ''.join(f'> Task :compile{x}Owner\n' for x in owners)
        reused = tasks.replace('Owner\n', 'Owner SKIPPED\n')
        marker = 'PT_MACHINE_OWNER_TREES_VERIFIED ' + 'a' * 64 + '\n'
        unit.write_text(tasks + marker.replace('_VERIFIED', ''))
        for valid in (tasks, reused + marker):
            native.write_text(valid)
            machine_owner_evidence(unit, native)
        for invalid in (reused, reused + marker * 2, reused + marker.replace('a', 'b'),
                        reused.replace(' SKIPPED', '', 1) + marker, tasks + marker, tasks.splitlines()[0]):
            native.write_text(invalid)
            with self.assertRaises((ArtifactDrift, ValueError)):
                machine_owner_evidence(unit, native)
        unit.write_text(reused + marker.replace('_VERIFIED', ''))
        native.write_text(reused + marker)
        with self.assertRaises(ValueError):
            machine_owner_evidence(unit, native)

    def test_native_coverage_requires_same_invocation_test(self):
        self.assertTrue(can_share_unit(True, ['verifyFull'], ''))
        self.assertFalse(can_share_unit(False, ['verifyFull'], ''))
        self.assertFalse(can_share_unit(True, ['test'], ''))
        for guard in ('val verifyCoverageInputs by tasks.registering', "tasks.register('verifyCoverageInputs')"):
            self.assertFalse(can_share_unit(True, ['verifyFull'], guard))

    def test_native_lane_keeps_the_unit_proof_and_goety_rejects_new_sources(self):
        directory = self.root / 'src/test/java'
        directory.mkdir(parents=True)
        log = self.root / 'native.log'
        log.write_text('> Task :compileJava\n> Task :test SKIPPED\nAll 2 required tests passed\nBUILD SUCCESSFUL\n')
        self.assertEqual(results(self.root, log, True, ['compileJava'], compile_only=True), [])
        (directory / 'Actual.java').touch()
        with self.assertRaises(UnsupportedProfile):
            results(self.root, log, True, ['compileJava'], compile_only=True)
        proof = self.root / 'TEST-unit.xml'
        proof.write_text('<testsuite><testcase name="ran"/></testsuite>')
        proofs = {proof: jar_hash(proof)}
        self.assertEqual(results(self.root, log, True, [], unit_proofs=proofs), [proof])
        proof.write_text('altered')
        with self.assertRaises(ArtifactDrift):
            results(self.root, log, True, [], unit_proofs=proofs)
        with self.assertRaisesRegex(ValueError, 'executed JUnit'):
            results(self.root, log, True, [])

    def test_rail_witness_requires_own_execution_before_native_and_distinct_proofs(self):
        expected = ['nativeWitnessTest', 'runGameTestServer']
        unit = self.root/'TEST-unit.xml'
        unit.write_text('<testsuite/>')
        proofs = {unit: jar_hash(unit)}
        log = self.root/'rail.log'
        def run(order):
            log.write_text('> Task :test SKIPPED\n' + ''.join(f'> Task :{task}\n' for task in order) +
                           'All 43 required tests passed\nBUILD SUCCESSFUL\n')
            return results(self.root, log, {'minimum': 43}, expected, unit_proofs=proofs)
        with self.assertRaisesRegex(ValueError, 'incomplete Rail'):
            run(expected)
        xml = self.root/'build/test-results/nativeWitnessTest/TEST-rail.xml'
        xml.parent.mkdir(parents=True)
        cases = ''.join(f'<testcase classname="Witness" name="test{i}"/>' for i in range(59))
        xml.write_text(f'<testsuite>{cases}</testsuite>')
        self.assertEqual(run(expected), [unit, xml])
        with self.assertRaisesRegex(ValueError, 'before the native'):
            run(reversed(expected))
        for bad in (cases.replace('test58', 'test57'), cases.replace('/>', '><skipped/></testcase>', 1)):
            xml.write_text(f'<testsuite>{bad}</testsuite>')
            with self.assertRaisesRegex(ValueError, 'incomplete Rail'):
                run(expected)

    def test_celestial_compile_fixture_never_enters_runtime_stage(self):
        name = 'better-celestial-events-0.1.0.jar'
        stage = self.root / 'providers'
        stage.mkdir()
        (stage / 'owner.jar').write_bytes(b'provider')
        fixture = self.root / 'inputs/fixtures' / name
        fixture.parent.mkdir(parents=True)
        fixture.write_bytes(b'compile-only')
        inputs = self.root / PACK / 'gradle/pt-inputs.json'
        inputs.parent.mkdir(parents=True)
        inputs.write_text(json.dumps({'fixtures': {name: jar_hash(fixture)}}))
        isolated = celestial_providers(self.root, stage)
        self.assertEqual({p.name for p in stage.iterdir()}, {'owner.jar'})
        self.assertEqual({p.name for p in isolated.iterdir()}, {'owner.jar', name})
        self.assertEqual(isolated, celestial_providers(self.root, stage))
        (isolated / name).write_bytes(b'untrusted')
        with self.assertRaises(ArtifactDrift):
            celestial_providers(self.root, stage)

    def test_frozen_baseline_is_replaced_only_by_authenticated_candidate_metadata(self):
        source, target = self.root / PACK, self.root / 'verify'
        source.mkdir()
        (target / 'gradle').mkdir(parents=True)
        (target / 'mods').mkdir()
        jar = target / 'mods/fixture.jar'
        jar.write_bytes(b'new')
        (target / 'gradle/active-custom-mods.json').write_text(json.dumps({'mods': [{'artifact': 'fixture.jar'}]}))
        index = source / 'index.toml'
        index.write_text(f'hash-format="sha256"\n[[files]]\nfile="mods/fixture.jar"\nhash="{jar_hash(jar)}"\n')
        pack = source / 'pack.toml'
        pack.write_text(f'[index]\nfile="index.toml"\nhash-format="sha256"\nhash="{jar_hash(index)}"\n')
        item = {'work': str(self.root), 'proofs': {str(f): jar_hash(f) for f in [index, pack]}}
        (target / 'index.toml').write_text('baseline')
        bind_metadata(target, item)
        self.assertEqual(index.read_bytes(), (target / 'index.toml').read_bytes())
        jar.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'pin mismatch'):
            bind_metadata(target, item)
        index.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'metadata drift'):
            bind_metadata(target, item)

    def test_native_minimums_and_profile_counts(self):
        log = self.root / 'task.log'
        def check(*counts):
            log.write_text('> Task :headlessGameTest\n' + ''.join(f'All {n} required tests passed\n' for n in counts)
                           + 'BUILD SUCCESSFUL\n')
            return results(self.root, log, {'profiles': 2, 'minimum': 4}, ['headlessGameTest'])
        for counts in [(4,), (3, 4), (4, 0)]:
            with self.assertRaises(ValueError):
                check(*counts)
        self.assertEqual(check(4, 5), [])
        profile = {'profiles': 2, 'minimum': 4, 'second_task': 'secondProfile'}
        raw = log.read_text()
        with self.assertRaisesRegex(ValueError, 'separate native'):
            results(self.root, log, profile, ['headlessGameTest'])
        log.write_text(raw.replace('All 5 required', '> Task :secondProfile\nAll 5 required'))
        self.assertEqual(results(self.root, log, profile, ['headlessGameTest']), [])
        log.write_text(raw + '> Task :secondProfile\n')
        with self.assertRaisesRegex(ValueError, 'separate native'):
            results(self.root, log, profile, ['headlessGameTest'])

    def test_changelog_review_covers_unpublished_versions_and_breaks(self):
        records = Records(self.root)
        change = {'impact': 'breaking', 'commit': 'a' * 40, 'subject': 'Schema changed'}
        history = [{'components': {'mod': {'changes': [dict(change, commit=commit)], 'version': version}}}
                   for commit, version in [('old', '0.0.0'), ('a' * 40, '0.1.0'), ('a' * 40, '0.1.0')]]
        records.put('published/mod/pt-0.0.0.json', {'attempt': 'earlier'})
        changes = changes_for(records, history, 'mod')
        self.assertEqual(changes, [change])
        review = {'changelog_digest': key(changes)}
        with self.assertRaisesRegex(ValueError, 'migration'):
            reviewed_notes(review, changes)
        review['migration'] = 'Back up before migration.'
        self.assertIn('Back up', reviewed_notes(review, changes))
        with self.assertRaisesRegex(ValueError, 'unreviewed changelog'):
            reviewed_notes(review, [dict(change, subject='Different')])

    def test_publication_requires_the_tested_kit_for_this_exact_pair(self):
        kit = self.root / 'server-kit.zip'
        with ZipFile(kit, 'x') as stream:
            stream.writestr('manifest.json', json.dumps({'schema': 'gc.server-kit.v1', 'client': 'c', 'server': 's'}))
        pair = {'client_sha256': 'c', 'server_sha256': 's'}
        receipt = {'status': 'passed', 'proofs': {str(kit): jar_hash(kit)}}
        summary = {'results': {'server-kit': receipt}}
        self.assertEqual(verified_kit(summary, pair), kit)
        with self.assertRaisesRegex(ValueError, 'different candidate'):
            verified_kit(summary, dict(pair, client_sha256='different'))
        receipt['status'] = 'failed'
        with self.assertRaisesRegex(ValueError, 'missing tested'):
            verified_kit(summary, pair)
        receipt['status'] = 'inherited'
        kit.write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'changed'):
            verified_kit(summary, pair)

    def test_nested_release_members_and_java_world_package(self):
        jar = self.root / 'runtime.jar'
        client = self.root / 'client.zip'
        for entry in ('com/goodcontent/lineage/world/Archive.class', 'com/goodcontent/lineage/world/level.dat',
                      'saves/Player/region/r.0.0.mca', 'world/playerdata/steve.dat', 'readme'):
            with ZipFile(jar, 'w', compression=ZIP_DEFLATED) as output:
                output.writestr(entry, b'ghp_' + b'X' * 40 if entry == 'readme' else b'\xca\xfe\xba\xbe')
            with ZipFile(client, 'w') as output:
                output.write(jar, 'overrides/mods/runtime.jar')
            if entry.endswith('.class'):
                scan(client)
            else:
                with self.assertRaises(ValueError):
                    scan(client)


if __name__ == '__main__':
    unittest.main()
