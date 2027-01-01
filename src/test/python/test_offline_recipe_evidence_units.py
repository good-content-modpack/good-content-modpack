import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from check_cooking_recipes import NATIVE_CUTTING, validate  # noqa: E402
from check_loaded_grout_and_metals import check_policy_heat  # noqa: E402
from derive_metal_stock_policy import derive  # noqa: E402


def python_probe(code, *args, optimized=False):
    return subprocess.run([sys.executable, '-B', *(['-O'] if optimized else []), '-c', code, *map(str, args)],
                          cwd=SCRIPTS, capture_output=True, text=True, timeout=10)


class OfflineRecipeEvidenceUnits(unittest.TestCase):
    def test_assertion_validators_fail_closed_before_evidence_access_under_optimization(self):
        for module, check, arg in (
            ('check_bronze_workshop_dump', 'check', 'None'),
            ('check_loaded_grout_and_metals', 'verify', 'None'),
            ('check_progression_dump', 'check', 'None'),
            ('structure_loot_unused', 'compute', 'None'),
            ('test_dimensional_physics', 'check', ''),
        ):
            with self.subTest(module=module):
                result = python_probe(f'from {module} import {check}; {check}({arg}); print("CLEAN")', optimized=True)
                self.assertNotEqual(0, result.returncode)
                self.assertIn('validation requires assertions; disable Python optimization', result.stderr)
                self.assertNotIn('CLEAN', result.stdout)

    def test_cooking_source_flags_refuse_both_native_fruit_redirects(self):
        policy = json.loads((ROOT / 'kubejs/config/cooking_recipes.json').read_text())
        self.assertEqual(2, validate(policy))
        for fruit in NATIVE_CUTTING:
            key = 'fruitsdelight:cutting/' + fruit
            for field, message in [('remove_ids', 'removed redirect'), ('pending_source_ids', 'require a native source')]:
                with self.subTest(fruit=fruit, field=field):
                    mutant = copy.deepcopy(policy)
                    mutant.setdefault(field, []).append(key)
                    with self.assertRaisesRegex(ValueError, message):
                        validate(mutant)

    def test_loaded_heat_requires_live_targets_and_rejects_retired_ironstone(self):
        retired = 'ore_deposits:compat/tconstruct/melting/ironstone_chunk'
        live = 'ore_deposits:compat/tconstruct/melting/tin_quartz_chunk'
        targets = [(retired, 800), (live, 950)]
        row = {'id': live, 'fluids_out': [{'id': 'tconstruct:molten_tin'}], 'requirements': {'heat': 900}}
        check_policy_heat({live: row}, targets)
        with self.assertRaisesRegex(AssertionError, 'ironstone'):
            check_policy_heat({live: row, retired: {'id': retired}}, targets)
        with self.assertRaisesRegex(AssertionError, 'tin_quartz_chunk'):
            check_policy_heat({}, targets)

    def test_loaded_heat_uses_final_primary_fluid_not_path_or_byproduct(self):
        key = 'tconstruct:smeltery/melting/metal/cobalt/scorched_duct'
        for fluid, base, expected in (
            ('tconstruct:molten_brass', 950, 950), ('tconstruct:molten_bronze', 800, 950),
            ('tconstruct:molten_copper', 950, 500), ('tconstruct:molten_zinc', 950, 900),
            ('fission_reactors:molten_thorium', 950, 1500), ('kubejs:molten_stock_iesnium', 950, 1500),
            ('tconstruct:scorched_stone', 950, 950),
        ):
            with self.subTest(fluid=fluid):
                row = {'id': key, 'fluids_out': [{'id': fluid}, {'id': 'tconstruct:molten_copper'}],
                       'requirements': {'heat': expected}}
                check_policy_heat({key: row}, [(key, base)])
                row['requirements']['heat'] = base if base != expected else 1500
                with self.assertRaisesRegex(AssertionError, 'expected heat'):
                    check_policy_heat({key: row}, [(key, base)])

    def test_stock_volume_validation_survives_optimized_execution(self):
        item_ids = ['test:cursed_nugget', 'test:cursed_ingot', 'test:cursed_block']
        tags = dict(zip(('forge:nuggets/cursed', 'forge:ingots/cursed', 'forge:storage_blocks/cursed'),
                        ([item] for item in item_ids)))
        tags['test:mixed'] = [item_ids[0], item_ids[2]]
        root_recipe = {'id': 'minecraft:iron_block', 'type': 'minecraft:crafting_shaped', 'inputs': [],
                       'outputs': [], 'fluids_out': [], 'fluids_in': [], 'requirements': {}}
        probe = 'from derive_metal_stock_policy import derive; from pathlib import Path; import sys; derive(Path(sys.argv[1])); print("CLEAN")'
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            def write(stem, data):
                (path / f'{stem}.json').write_text(json.dumps(data))
            write('tags', {'item_tags': tags})
            write('registries', {'items': {item: {} for item in item_ids}, 'fluids': []})
            for input_id, count, error in [
                ('forge:nuggets/cursed', 9, None),
                ('forge:nuggets/cursed', 8, 'changes volume: 80 mB input, 90 mB output'),
                ('test:mixed', 9, 'Mixed stock alternatives'),
            ]:
                shaped = dict(root_recipe, id='test:stock', inputs=[{'id': input_id, 'kind': 'tag', 'count': count}],
                              outputs=[{'id': item_ids[1], 'count': 1}])
                write('recipes', {'recipes': [root_recipe, shaped]})
                result = python_probe(probe, path, optimized=True)
                if error is None:
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertIn('test:stock', derive(path)[0]['removed_ids'])
                else:
                    self.assertNotEqual(0, result.returncode)
                    self.assertIn('test:stock', result.stderr)
                    self.assertIn(error, result.stderr)
                    self.assertNotIn('CLEAN', result.stdout)


if __name__ == '__main__':
    unittest.main()
