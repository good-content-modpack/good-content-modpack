import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest


spec = importlib.util.spec_from_file_location('sample_grout_tints', Path(__file__).resolve().parents[3] / 'scripts/sample_grout_tints.py')
tint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tint)


class GroutTintReferencesUnit(unittest.TestCase):
    @staticmethod
    def assets(documents):
        archive = SimpleNamespace(read=lambda path: json.dumps(documents[path]))
        return dict.fromkeys(documents, archive)

    def test_parent_cycles_are_reported_with_block(self):
        documents = {
            'assets/test/models/item/gravel.json': {'parent': 'test:block/gravel'},
            'assets/test/models/block/gravel.json': {'parent': 'test:item/gravel'},
        }
        with self.assertRaisesRegex(ValueError, 'test:gravel: cyclic model parent'):
            tint.model_textures('test:gravel', self.assets(documents))

    def test_texture_alias_cycles_are_distinct_from_valid_inherited_overrides(self):
        documents = {
            'assets/test/models/item/gravel.json': {'parent': 'test:block/gravel', 'textures': {'all': '#shade', 'actual': 'test:new'}},
            'assets/test/models/block/gravel.json': {'parent': 'builtin/generated', 'textures': {'shade': '#actual', 'actual': 'test:old'}},
        }
        textures = tint.model_textures('test:gravel', self.assets(documents))
        self.assertEqual('test:new', tint.texture_reference('test:gravel', textures, 'all'))
        with self.assertRaisesRegex(ValueError, 'test:gravel: cyclic texture alias'):
            tint.texture_reference('test:gravel', {**textures, 'actual': '#all'}, 'all')


if __name__ == '__main__':
    unittest.main()
