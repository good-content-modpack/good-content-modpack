from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import generate as gen


class GeneratorAdmissionUnit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / 'config.json'
        self.index = self.root / 'pois.csv'
        self.index.write_text('structure,scope,structure_set,impact\nfixture:member,land,fixture:grid,C\n')
        self.original = {'structures': [{'name': 'fixture:member'}], 'structure_sets': [{'name': 'fixture:grid'}]}
        self.config.write_text(json.dumps(self.original))
        self.enterContext(patch.multiple(gen, INDEX=self.index, CONFIG=self.config, DESIGNS={}, GRIDS={},
            EXTRA={}, WHITELIST_OWNERS=set(), SPACING={'fixture:grid': (20, 8)}, WEIGHTS={'fixture:grid': {'member': 1}}))

    def test_duplicate_roster_rows_fail_and_cross_domain_same_name_is_allowed(self):
        start = self.index.read_text()
        self.index.write_text(start + 'fixture:member,land,fixture:grid,M\n')
        with self.assertRaisesRegex(ValueError, 'POI inventory: missing or duplicate structure.*fixture:member'):
            gen.settings()
        self.index.write_text(start)
        for key in ('structures', 'structure_sets'):
            changed = deepcopy(self.original)
            changed[key].append(dict(changed[key][0], unrelated=True))
            self.config.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, 'Structurify ' + key + ': missing or duplicate name'):
                gen.settings()
        self.config.write_text(json.dumps({'structures': [{'name': 'fixture:grid', 'kept': 7}],
                                           'structure_sets': [{'name': 'fixture:grid'}]}))
        result = gen.settings()
        self.assertEqual(7, result['structures'][0]['kept'])
        self.assertEqual('fixture:grid', result['structure_sets'][0]['name'])

    def test_optimized_ownership_weight_and_disable_gates_are_not_assertions(self):
        code = '''
import sys
from pathlib import Path
import generate as gen
base=Path(sys.argv[1]); case=sys.argv[2]
gen.INDEX=base/'pois.csv'; gen.CONFIG=base/'config.json'
gen.DESIGNS={}; gen.GRIDS={}; gen.EXTRA={}; gen.WHITELIST_OWNERS=set()
gen.SPACING={'fixture:grid':(20,8)}; gen.WEIGHTS={'fixture:grid':{'member':1}}
if case=='weight': gen.WEIGHTS={'fixture:grid':{'not-a-member':1}}
if case=='spacing': gen.SPACING['fixture:missing']=(20,8)
if case=='whitelist': gen.EXTRA={'fixture:missing':{'minecraft:plains'}}
gen.settings(); print('FAIL-OPEN')
'''
        disabled = deepcopy(self.original)
        disabled['structure_sets'][0]['is_disabled'] = True
        for case, message in [('disabled', 'disabled or invalid ID fixture:grid'), ('weight', 'weight membership differs'),
                              ('spacing', 'spacing structure-set IDs'), ('whitelist', 'whitelist structure IDs')]:
            with self.subTest(case=case):
                payload = json.dumps(disabled if case == 'disabled' else self.original)
                self.config.write_text(payload)
                result = subprocess.run([sys.executable, '-B', '-O', '-c', code, str(self.root), case],
                                        cwd=Path(__file__).parent, capture_output=True, text=True, timeout=10)
                self.assertNotEqual(0, result.returncode)
                self.assertIn(message, result.stderr)
                self.assertNotIn('FAIL-OPEN', result.stdout)
                self.assertEqual(payload, self.config.read_text())

    def test_owned_biome_whitelist_cannot_go_stale_or_erase_unowned_override(self):
        original = deepcopy(self.original)
        original['structures'] += [{'name': 'fixture:manual', 'whitelisted_biomes': ['minecraft:forest']}]
        original['structures'][0]['whitelisted_biomes'] = ['minecraft:taiga']
        payload = json.dumps(original)
        self.config.write_text(payload)
        with patch.object(gen, 'WHITELIST_OWNERS', {'fixture:member'}):
            with self.assertRaisesRegex(ValueError, 'stale owned whitelisted_biomes.*fixture:member'):
                gen.settings()
            self.assertEqual(payload, self.config.read_text())
            with patch.object(gen, 'EXTRA', {'fixture:member': {'minecraft:plains'}}):
                projected = gen.settings()['structures']
        self.assertEqual(['minecraft:plains'], projected[0]['whitelisted_biomes'])
        self.assertEqual(['minecraft:forest'], projected[1]['whitelisted_biomes'])

    def test_unowned_extra_refuses_write_before_existing_owned_output_changes(self):
        pack = self.root / 'pack'; pack.mkdir()
        owned = pack / 'owned.json'; owned.write_bytes(b'older owned output')
        extra = pack / 'unowned.json'; extra.write_bytes(b'leave untouched')
        future = pack / 'not-yet-written.json'
        with patch.object(gen, 'PACK', pack), patch.object(gen, 'files', return_value=[(future, b'new'), (owned, b'changed')]), \
                patch.object(sys, 'argv', ['generate.py', '--write']), self.assertRaisesRegex(SystemExit, 'before writing'):
            gen.main()
        self.assertEqual(b'older owned output', owned.read_bytes())
        self.assertEqual(b'leave untouched', extra.read_bytes())
        self.assertFalse(future.exists())


if __name__ == '__main__':
    unittest.main()
