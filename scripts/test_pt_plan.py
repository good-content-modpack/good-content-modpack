import hashlib
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pt_release

from pt_plan import PACK, git, plan, proposal
from pt_snapshot import freeze


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pack = Path(tmp.name) / PACK
        self.mod = Path(tmp.name) / 'mod_source/example'
        (self.pack / 'gradle').mkdir(parents=True)
        (self.pack / 'gradle/playtest.json').write_text('{"iteration":0}')
        (self.pack / 'gradle/active-custom-mods.json').write_text('{"mods":[{"repository":"example"}]}')
        self.mod.mkdir(parents=True)
        self.baseline = {'schema': 'gc.pt.packaged.v1', 'components': {}}
        for repo in (self.pack, self.mod):
            git(repo, 'init', '-q', '-b', 'main')
            git(repo, 'remote', 'add', 'origin', f'https://github.com/good-content-modpack/{repo.name}.git')
            git(repo, 'add', '.')
            self.commit(repo, 'baseline')
            self.baseline['components'][repo.name] = {'commit': git(repo, 'rev-parse', 'HEAD'), 'version': '0.2.5'}

    def commit(self, repo, trailer):
        git(repo, '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid',
            'commit', '--allow-empty', '-qm', 'change', '-m', trailer)

    def test_freeze_preserves_selected_commit_and_rejects_corrupt_ignored_jar(self):
        (self.pack / 'gradle/active-custom-mods.json').write_text(
            '{"mods":[{"repository":"example","artifact":"example.jar"}]}')
        (self.pack / '.gitignore').write_text('/mods/*.jar\n')
        (self.pack / 'mods').mkdir()
        artifact = self.pack / 'mods/example.jar'
        artifact.write_bytes(b'pin')
        digest = hashlib.sha256(b'pin').hexdigest()
        (self.pack / 'index.toml').write_text(
            f'hash-format="sha256"\n[[files]]\nfile="mods/example.jar"\nhash="{digest}"\n')
        git(self.pack, 'add', '.')
        self.commit(self.pack, 'PT-Change: marginal')
        selected = plan(self.pack)
        self.commit(self.mod, 'PT-Change: breaking')
        snapshot = freeze(self.pack, selected, self.pack.parent)
        self.assertEqual(git(snapshot / 'mod_source/example', 'rev-parse', 'HEAD'),
                         selected['components']['example']['commit'])
        self.assertTrue((snapshot / 'sources.json').exists())
        artifact.write_bytes(b'changed')
        self.assertEqual((snapshot / PACK / 'mods/example.jar').read_bytes(), b'pin')
        with self.assertRaisesRegex(ValueError, 'differs from frozen index'):
            freeze(self.pack, plan(self.pack), self.pack.parent)
        self.assertEqual(len(list(self.pack.parent.glob('pt-sources-*/sources.json'))), 1)

    def test_only_build_freezes_once_and_full_keeps_independent_verification(self):
        (self.pack / 'gradle/pt-policy.json').write_text('{"schema":"gc.pt.policy.v1","mode":"shadow"}')
        (self.pack / 'gradle/active-custom-mods.json').write_text('{"mods":[]}')
        (self.pack / 'index.toml').write_text('files=[]')
        git(self.pack, 'add', '.')
        self.commit(self.pack, 'PT-Change: marginal')
        for action, expected in [('build', 1), ('full', 2)]:
            with self.subTest(action=action):
                records = Mock(root=self.pack.parent / action)
                records.root.mkdir()
                records.history.return_value = []
                opts = SimpleNamespace(action=action, force_build=False, offline=False)
                def snapshot(pack, report, parent=None, **kwargs):
                    self.assertIs(kwargs['records'], records)
                    return freeze(pack, report, parent or records.root, **kwargs)
                with patch('pt_release.capacity'), patch('pt_release.pt_baseline.latest', return_value=None), \
                     patch('pt_release.preflight'), patch('pt_release.pt_retention.register') as register, \
                     patch('pt_release.freeze', side_effect=snapshot), \
                     patch('pt_candidate.materialize', side_effect=RuntimeError('stop before Gradle')) as stage:
                    with self.assertRaisesRegex(RuntimeError, 'stop before Gradle'):
                        pt_release.dispatch(opts, self.pack, records, Mock())
                snapshots = list(records.root.rglob('sources.json'))
                self.assertEqual(expected, len(snapshots))
                work = stage.call_args.args[0]
                self.assertEqual(records.root / 'candidates', work.parent)
                self.assertIn(work / 'sources.json', snapshots)
                if action == 'build':
                    register.assert_not_called()
                else:
                    verification = register.call_args.args[2]
                    self.assertNotEqual(work, verification)
                    self.assertIn(verification / 'sources.json', snapshots)
                    self.assertFalse((verification / PACK / 'index.toml').samefile(work / PACK / 'index.toml'))

    def test_aggregate_once(self):
        self.assertEqual(proposal('0.2.5', 0, ['marginal'] * 5), '0.2.6')
        self.assertEqual(proposal('0.2.5', 1, ['breaking']), '1.0.0')
        with self.assertRaises(ValueError):
            proposal('1.0.0', 0, [])
        for level in ('marginal', 'breaking', 'marginal'):
            self.commit(self.mod, 'PT-Change: ' + level)
        report = plan(self.pack, self.baseline)
        self.assertFalse(report['blockers'])
        self.assertEqual(report['components']['example']['proposed'], '0.3.0')
        self.assertIn('+dev.', report['components']['example']['display'])
        self.assertEqual(report['components'][PACK]['display'], 'PT 0.2.5')

    def test_preparation_stays_on_zero_minor_and_does_not_reuse_consumed_versions(self):
        def package(pack, mod):
            return {**self.baseline, 'components': {n: {**row, 'version': pack if n == PACK else mod}
                    for n, row in self.baseline['components'].items()}}
        prior = package('0.0.15', '0.0.1')
        consumed = package('0.1.0', '0.1.0')
        history = [prior, consumed]
        def planned(rows, promoted=False):
            report = plan(self.pack, rows[-1], history=rows, promoted=promoted)
            self.assertFalse(report['blockers'])
            return [report['components'][n]['proposed'] for n in (PACK, 'example')]
        self.assertEqual(planned(history), ['0.0.16', '0.0.2'])
        self.assertEqual(planned(history, True), ['0.1.0', '0.1.0'])
        history.append(package('0.0.16', '0.0.2'))
        self.assertEqual(planned(history), ['0.0.16', '0.0.2'])
        self.commit(self.mod, 'PT-Change: breaking')
        self.assertEqual(planned(history), ['0.0.16', '0.0.3'])
        self.assertEqual(planned(history, True), ['0.0.16', '0.2.0'])
        self.assertEqual(planned([prior], True), ['0.0.15', '0.1.0'])

    def test_dirty_index_and_untracked_file_are_both_blockers(self):
        self.assertEqual(plan(self.pack)['components']['example']['proposed'], '0.0.0')
        for repo in (self.pack, self.mod):
            (repo / 'local').write_text('not committed')
        git(self.pack, 'add', 'local')
        report = plan(self.pack, self.baseline)
        self.assertEqual(set(report['blockers']), {PACK, 'example'})
        for item in report['components'].values():
            self.assertIn('+dirty.', item['display'])
            self.assertIsNone(item['proposed'])

    def test_nonshipping_and_unclassified(self):
        self.commit(self.mod, 'PT-Change: none')
        self.assertEqual(plan(self.pack, self.baseline)['components']['example']['proposed'], '0.2.5')
        self.commit(self.mod, 'missing trailer')
        self.commit(self.pack, 'PT-Change: none\nPT-Change: marginal')
        self.assertEqual(set(plan(self.pack, self.baseline)['blockers']), {PACK, 'example'})

    def test_wrong_population_and_origin(self):
        del self.baseline['components']['example']
        with self.assertRaises(ValueError):
            plan(self.pack, self.baseline)
        git(self.mod, 'remote', 'set-url', 'origin', 'https://github.com/other/example.git')
        self.assertIn('example', plan(self.pack)['blockers'])


if __name__ == '__main__':
    unittest.main()
