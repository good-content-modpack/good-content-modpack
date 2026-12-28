from pathlib import Path
import tempfile
import unittest

from pt_plan import PACK, git, plan, proposal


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
