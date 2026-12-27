import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[3] / 'scripts'


def load(name, source):
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GenerationRulesTest(unittest.TestCase):
    def test_field_rate_rejects_booleans_in_every_position(self):
        with patch.object(sys, 'path', [str(SCRIPTS / 'loot'), *sys.path]):
            rewards = load('field_rewards_unit', SCRIPTS / 'loot/rewards.py')
        site = 'fixture:field_cache'
        tools = {'scout': ['minecraft:compass']}
        for index in range(3):
            for value in (False, True):
                with self.subTest(position=index, boolean=value):
                    rates = [0, 0.25, 1]
                    rates[index] = value
                    with self.assertRaisesRegex(ValueError, 'invalid chance'):
                        rewards.field_site_call(site, 'scout', rates, {site}, tools)
        self.assertEqual("    fieldSite('fixture:field_cache', [\"minecraft:compass\"], 0, 0.25, 1)",
                         rewards.field_site_call(site, 'scout', [0, 0.25, 1], {site}, tools))

    def test_andesite_block_regeneration_uses_seared_stone_even_with_a_molten_identity(self):
        derivative = load('metal_stock_derivation_unit', SCRIPTS / 'derive_metal_stock_policy.py')
        inputs = {
            'tags': {'item_tags': {}},
            'registries': {'items': {'create:andesite_alloy_block': {}},
                           'fluids': ['tconstruct:seared_stone', 'fixture:molten_andesite_alloy']},
            'recipes': {'recipes': [{'id': 'minecraft:iron_block', 'type': 'minecraft:crafting_shaped',
                                     'inputs': [], 'outputs': [], 'fluids_in': [], 'fluids_out': []}]},
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in inputs.items():
                (root / f'{name}.json').write_text(json.dumps(data))
            policy, _ = derivative.derive(root)
        selected = [row for row in policy['stock_melts'] if row[0] == 'create:andesite_alloy_block']
        self.assertEqual([('create:andesite_alloy_block', 'tconstruct:seared_stone', 2250)], selected)
