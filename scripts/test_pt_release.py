import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from pt_archive import normalize
from pt_candidate import closure, versions, validate_files, recover, stamp_only
from pt_checks import inputs_for, RUNTIME, results, suites
from pt_inputs import key, preflight
from pt_incidents import blockers, incident
from pt_installer import install, recipe, write
from pt_plan import PACK
from pt_publish import gate, scan, send
from pt_records import Records
from pt_impact import jar_domains, runtime_inputs
from pt_release import execute_all
from pt_snapshot import jar_hash


class Qualification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.records = Records(self.root)
        self.graph = {'a': {'modId': 'one'}, 'b': {'modId': 'two', 'dependsOn': ['a']},
                      'c': {'modId': 'three', 'dependsOn': ['b']}, 'd': {'modId': 'four'}}
        self.policy = {'mode': 'validated', 'reviewed': {}, 'publication': False}
        self.names = list(RUNTIME)
        self.inputs = {n: {'suite': n, 'revision': 1} for n in self.names}
        self.runs = []
        self.failures = set()

    def run_suite(self, name, log):
        self.runs.append(name)
        log.write_text('result')
        if name in self.failures:
            raise ValueError('failed')
        return []

    def attempt(self, attempt, force=False):
        self.runs.clear()
        return execute_all(self.records, self.names, self.inputs, self.run_suite, self.policy, force, str(attempt))

    def test_stop_and_resume_on_verified_passes_only(self):
        self.failures = {'smoke', 'overworld-tele-soak'}
        first = self.attempt(1)
        self.assertEqual(self.runs, ['smoke'])
        self.assertEqual(list(first), ['smoke'])
        self.failures.remove('smoke')
        second = self.attempt(2)
        self.assertEqual(self.runs, self.names[:-1])
        self.assertNotIn('tele-soak', second)
        self.failures.clear()
        third = self.attempt(3)
        self.assertEqual(self.runs, ['overworld-tele-soak', 'tele-soak'])
        self.assertEqual(third['industrial-heat']['attempt'], '2')
        self.assertEqual(third['industrial-heat']['status'], 'inherited')
        self.assertEqual(third['tele-soak']['status'], 'passed')
        self.inputs['industrial-heat']['revision'] = 2
        self.attempt(4)
        self.assertEqual(self.runs, ['industrial-heat'])
        self.attempt(5, True)
        self.assertEqual(self.runs, self.names)

    def test_interruption_changed_proof_and_failure_supersede_old_green(self):
        self.attempt(1)
        self.records.put('attempts/2/smoke/start.json', {})
        (self.root / 'attempts/1/industrial-heat/execution.log').write_text('edited')
        self.failures = {'smoke'}
        self.attempt(3)
        self.assertEqual(self.runs, ['smoke'])
        self.attempt(4)
        self.assertEqual(self.runs, ['smoke'])
        self.failures.clear()
        self.attempt(5)
        self.assertEqual(self.runs, ['smoke', 'industrial-heat'])

    def test_shadow_never_skips(self):
        self.policy['mode'] = 'shadow'
        self.attempt(1)
        self.failures = {'tele-soak'}
        second = self.attempt(2)
        self.assertEqual(self.runs, self.names)
        self.assertEqual(second['tele-soak']['shadow_disagreement'], '1')

    def test_immutable_signed_chain(self):
        first = {'serial': 1, 'previous': None}
        self.records.put('packages/00000001.json', first)
        with self.assertRaises(FileExistsError):
            self.records.put('packages/00000001.json', first)
        self.records.put('packages/00000002.json', {'serial': 2, 'previous': key(first)})
        self.assertEqual(len(list(self.records.history())), 2)
        file = self.root / 'packages/00000001.json'
        file.write_text(file.read_text().replace('null', '1'))
        with self.assertRaises(ValueError):
            list(self.records.history())
        file.unlink()
        with self.assertRaises(ValueError):
            list(self.records.history())

    def test_lost_latest_package_or_consumption_record_never_reopens_serial(self):
        first = {'serial': 1, 'previous': None}
        self.records.put('packages/00000001.json', first)
        self.records.put('packages/00000002.json', {'serial': 2, 'previous': key(first)})
        for directory in ('packages', 'consumed'):
            path = self.root / directory / '00000002.json'
            saved = path.rename(self.root / 'quarantine')
            with self.assertRaisesRegex(ValueError, 'missing'):
                list(self.records.history())
            saved.rename(path)
        (self.root / 'packages').rename(self.root / 'packages-offline')
        with self.assertRaisesRegex(ValueError, 'missing consumed package'):
            list(self.records.history())

    def test_crash_before_consumption_record_requires_matching_pending_and_recovery(self):
        item = {'serial': 1, 'previous': None, 'work': str(self.root), 'proofs': {}}
        self.records.put('pending.json', {'work': item['work']})
        with patch.object(self.records, 'seal', side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                self.records.put('packages/00000001.json', item)
        self.assertEqual(recover(self.records, self.root), item)
        self.assertEqual(self.records.get('consumed/00000001.json'), key(item))
        self.assertFalse((self.root / 'pending.json').exists())
        (self.root / 'consumed/00000001.json').unlink()
        self.records.put('pending.json', {'work': 'different build'})
        with self.assertRaisesRegex(ValueError, 'missing consumption record'):
            list(self.records.history())

    def test_unknown_dependencies_and_transitive_provider(self):
        self.assertEqual(closure(self.graph, ['a']), {'a', 'b', 'c'})
        self.assertEqual(suites(self.graph)[-2:], ['overworld-tele-soak', 'tele-soak'])
        commits = dict.fromkeys([PACK, *self.graph], 'sha')
        def deps():
            return inputs_for('repo-three', self.graph, commits, commits, {}, 'java', self.policy)['dependencies']
        self.assertEqual(set(deps()), set(self.graph))
        self.policy['reviewed']['repo-three'] = {'head': 'old', 'providers': []}
        self.assertEqual(set(deps()), set(self.graph))
        self.policy['reviewed']['repo-three']['head'] = 'sha'
        self.assertEqual(set(deps()), {'a', 'b', 'c'})
        self.policy['reviewed']['repo-three']['providers'] = ['unknown']
        with self.assertRaises(KeyError):
            deps()

    @patch('pt_candidate.manifest')
    def test_version_changes_only_for_direct_input_and_pack_not_consumers(self, manifest):
        manifest.return_value = self.graph
        names = [PACK, *self.graph]
        prior = {'components': {n: {'version': '0.0.0'} for n in names}}
        report = {'iteration': 0, 'blockers': {}, 'components': {n: {'proposed': '0.0.0', 'changes': []} for n in names}}
        self.assertEqual(versions(None, report, prior), dict.fromkeys(names, '0.0.1'))
        prior['mod_label'] = 'numeric'
        self.assertEqual(versions(None, report, prior), dict.fromkeys(names, '0.0.1'))
        prior['mod_label'] = 'plain'
        self.assertEqual(versions(None, report, prior), dict.fromkeys(names, '0.0.0'))
        report['components']['a']['proposed'] = '0.1.0'
        self.assertEqual(versions(None, report, prior), {PACK: '0.0.1', 'a': '0.1.0', 'b': '0.0.0', 'c': '0.0.0', 'd': '0.0.0'})
        report['blockers'] = {'a': 'dirty'}
        with self.assertRaises(ValueError):
            versions(None, report, prior)

    @patch('pt_candidate.manifest')
    def test_verification_commits_retain_labels_even_on_new_distributions(self, manifest):
        manifest.return_value = self.graph
        names = [PACK, *self.graph]
        prior = {'mod_label': 'plain', 'components': {n: {'version': '0.0.0', 'compiled_commit': 'old'} for n in names}}
        report = {'iteration': 0, 'blockers': {}, 'components': {
            n: {'proposed': '0.0.0', 'changes': [], 'commit': 'new' if n == 'b' else 'old'} for n in names}}
        self.assertEqual(versions(None, report, prior), dict.fromkeys(names, '0.0.0'))
        expected = {PACK: '0.0.1', 'a': '0.0.0', 'b': '0.0.1', 'c': '0.0.0', 'd': '0.0.0'}
        self.assertEqual(versions(None, report, dict(prior, rejected={'b': {}})), expected)
        report['components'][PACK]['proposed'] = '0.0.1'
        self.assertEqual(versions(None, report, prior), dict(expected, b='0.0.0'))

    def test_stamp_conflict_never_authorizes_use_or_masks_a_payload_change(self):
        def jar(name, commit, payload=b'original', version='0.0.0'):
            path = self.root / name
            with ZipFile(path, 'x') as z:
                z.writestr('META-INF/better-content-source.properties', f'commit={commit}\npt_version={version}\n')
                z.writestr('Example.class', payload)
            return path
        old, new = jar('old', 'a'), jar('new', 'b')
        self.assertTrue(stamp_only(old, new, 'a', 'b'))
        for bad in (jar('payload', 'b', b'changed'), jar('version', 'b', version='0.0.1'), jar('other', 'c')):
            self.assertFalse(stamp_only(old, bad, 'a', 'b'))
        item = {'rejected': {'mod': {}}, 'proofs': {str(p): jar_hash(p) for p in (old, new)}}
        with self.assertRaisesRegex(ValueError, 'rejected package'):
            validate_files(item)
        validate_files(item, ledger_only=True)
        new.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'packaged input changed'):
            validate_files(item, ledger_only=True)

    def test_missing_dependencies_aggregated(self):
        pack = Path(__file__).resolve().parents[1]
        with self.assertRaises(ValueError) as error:
            preflight(pack, self.root)
        for term in ('libraries', 'maven', 'installer', 'diet_bootstrap', 'hazards', 'celestial'):
            self.assertIn(term, str(error.exception))

    def test_packwiz_listing_order_is_not_a_distribution_change(self):
        entries = [{'projectID': i, 'fileID': 100 + i, 'required': True} for i in (4, 2, 4)]
        result = []
        for index, sequence in enumerate([entries, sorted(entries, key=lambda e: e['projectID'])]):
            path = self.root / f'packwiz-{index}.zip'
            with ZipFile(path, 'x') as jar:
                jar.writestr('manifest.json', json.dumps({'files': sequence, 'minecraft': {'versions': [2, 1]}}))
                jar.writestr('modlist.html', '<ul>\n' + ''.join(f"<li>{e['projectID']}</li>\n" for e in sequence) + '</ul>\n')
            normalize(path)
            with ZipFile(path) as jar:
                data = json.loads(jar.read('manifest.json'))
                self.assertEqual(data['minecraft']['versions'], [2, 1])
                self.assertCountEqual(data['files'], entries)
                self.assertEqual(jar.read('modlist.html').count(b'<li>4</li>'), 2)
            result.append(jar_hash(path))
        self.assertEqual(*result)

    def test_archives_reproducible_and_payload_bound(self):
        hashes = []
        for index in range(3):
            path = self.root / f'{index}.zip'
            with ZipFile(path, 'w') as jar:
                for name in (['b', 'a'] if index == 0 else ['a', 'b']):
                    info = ZipInfo(name, (2001 + index, 1, 1, 0, 0, 0))
                    info.external_attr = 0o100755 << 16
                    jar.writestr(info, name if index < 2 else 'changed')
            normalize(path)
            hashes.append(jar_hash(path))
            with ZipFile(path) as jar:
                self.assertEqual(jar.getinfo('a').external_attr >> 16, 0o100755)
        self.assertEqual(hashes[0], hashes[1])
        self.assertNotEqual(hashes[1], hashes[2])
        with self.assertRaises(ValueError):
            validate_files({'proofs': {str(path): hashes[0]}})

    def test_language_projection_only_ignores_valid_translations(self):
        def project(language, code):
            file = self.root / 'example.jar'
            with ZipFile(file, 'w') as jar:
                jar.writestr('assets/example/lang/en_us.json', language)
                jar.writestr('example.class', code)
            return jar_domains(file)
        expected = project('{"tooltip":"one"}', 'a')
        self.assertEqual(expected, project('{"tooltip":"two"}', 'a'))
        self.assertNotEqual(expected, project('bad', 'a'))
        self.assertNotEqual(expected, project('{}', 'b'))
        harness = {'common': 'shared', 'industrial-heat': 'old'}
        def fingerprint(name, pair):
            return runtime_inputs(name, {'dependencies': {}, 'distribution': pair}, {}, harness,
                                  expected, {'reviewed_language_only': True})
        self.assertNotEqual(fingerprint('smoke', 'a'), fingerprint('smoke', 'b'))
        self.assertEqual(fingerprint('tele-soak', 'a'), fingerprint('tele-soak', 'b'))
        heat, emi = fingerprint('industrial-heat', 'a'), fingerprint('emi-pages', 'a')
        harness['industrial-heat'] = 'changed'
        self.assertNotEqual(heat, fingerprint('industrial-heat', 'a'))
        self.assertEqual(emi, fingerprint('emi-pages', 'a'))

    def test_repeated_watchdog_needs_review_and_a_fresh_pass_on_a_new_revision(self):
        passed = {'tele-soak': {'status': 'passed'}}
        for index in (1, 2):
            session = self.root / f'world-{index}'
            session.mkdir()
            log = session / 'runtime.log'
            log.with_suffix('.session').write_text(str(session))
            raw = session / 'server.log'
            raw.write_text('Too many physics frames in the physics frame queue')
            self.assertIsNone(incident(log))
            raw.write_text('ServerHangWatchdog detected that a single server tick took 30 seconds')
            self.records.put(f'attempts/{index}/tele-soak/result.json', {
                'serial': 1, 'attempt': str(index), 'incident': incident(log), 'status': 'failed'})
            unresolved = blockers(self.records, {}, passed, 1)
            self.assertEqual(len(unresolved), index - 1)
        review = {next(iter(unresolved)): {'reason': 'corrected chunk dependency'}}
        self.assertTrue(blockers(self.records, review, passed, 1))
        self.assertTrue(blockers(self.records, review, {'tele-soak': {'status': 'inherited'}}, 2))
        self.assertFalse(blockers(self.records, review, passed, 2))

    def test_no_false_native_pass(self):
        log = self.root / 'run.log'
        for text in ('', 'All 0 required tests passed', 'All 2 required tests passed\nFailed to start the minecraft server'):
            log.write_text(f'> Task :verifyFull\n{text}\nBUILD SUCCESSFUL')
            with self.assertRaises(ValueError):
                results(self.root, log, True, ['verifyFull'])

    def test_server_kit_reconstructs_exact_bytes_without_external_binaries(self):
        kit, client, server, rebuilt = [self.root / (n + '.zip') for n in ('kit', 'client', 'server', 'rebuilt')]
        (self.root / 'libraries').mkdir()
        forge = self.root / 'libraries/dependency.jar'
        forge.write_bytes(b'external')
        with ZipFile(client, 'x') as archive:
            write(archive, 'overrides/config/mod.toml', b'shared')
        with ZipFile(server, 'x') as archive:
            for name, data in [('config/mod.toml', b'shared'), ('eula.txt', b'eula=false\n'),
                               ('libraries/dependency.jar', b'external'), ('server.properties', b'port=1')]:
                write(archive, 'good-content-server/' + name, data)
        recipe(client, server, kit)
        with ZipFile(kit) as bundle:
            self.assertEqual(set(bundle.namelist()), {'manifest.json', 'install.py', 'inputs/server.properties'})
        forge.write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            install(kit, client, self.root, self.root, rebuilt)
        self.assertFalse(rebuilt.exists())
        forge.write_bytes(b'external')
        install(kit, client, self.root, self.root, rebuilt)
        self.assertEqual(jar_hash(server), jar_hash(rebuilt))
        with self.assertRaises(FileExistsError):
            install(kit, client, self.root, self.root, rebuilt)

    def test_no_publication_on_shadow_or_unreviewed_content(self):
        with self.assertRaises(ValueError):
            gate(self.records, {}, {}, self.policy)
        for name, payload in [('overrides/saves/f.dat', b'x'), ('../unexpected', b'x'),
                              ('config/x', b'ghp_' + b'X' * 40)]:
            with ZipFile(self.root / 'fixture.jar', 'w') as archive:
                archive.writestr(name, payload)
            with self.assertRaises(ValueError):
                scan(self.root / 'fixture.jar')

    @patch('pt_publish.gh')
    def test_draft_retries_verify_without_overwrite(self, gh):
        notes = self.root / 'notes'
        notes.write_text('notes')
        sha = jar_hash(notes)
        draft = {'name': 'version', 'isDraft': True, 'isPrerelease': True, 'body': 'notes',
                 'assets': [{'name': 'notes', 'digest': 'sha256:' + sha}]}
        gh.side_effect = ['1', json.dumps(draft), json.dumps(draft), '', json.dumps(dict(draft, isDraft=False)), 'head']
        send('test/repo', 'head', 'pt-0.0.0', 'version', notes, [notes])
        self.assertFalse(any('upload' in call.args for call in gh.call_args_list))
        notes.write_text('unexpected')
        gh.side_effect = ['1', json.dumps(dict(draft, body='unexpected'))]
        with self.assertRaises(ValueError):
            send('test/repo', 'head', 'pt-0.0.0', 'version', notes, [notes])


if __name__ == '__main__':
    unittest.main()
