import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

from pt_candidate import manifest
from pt_checks import results, suites, RUNTIME
from pt_graph import dependencies, verification_graph
from pt_publish import scan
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
        self.assertLess(max(schedule.index('unit-' + mid[5:]) for mid in native),
                        min(schedule.index(mid) for mid in native))
        self.assertEqual(tuple(schedule[-len(RUNTIME):]), RUNTIME)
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
        policy['reviewed']['repo-provider']['head'] = 'outdated'
        self.assertEqual(deps(), set(graph))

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

    def test_interruption_never_reuses_partial_log(self):
        records = Records(self.root)
        def cancel(name, log):
            log.write_text('partial')
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            execute_all(records, ['smoke'], {'smoke': {}}, cancel, {'mode': 'shadow'}, False, '1', 1)
        self.assertEqual(records.get('attempts/1/smoke/result.json')['status'], 'interrupted')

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
