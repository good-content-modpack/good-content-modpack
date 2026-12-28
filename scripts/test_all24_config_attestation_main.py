#!/usr/bin/env python3
"""Config validation checks that do not depend on historical build artifacts."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).with_name('all24_config_attestation_main.py')
spec = importlib.util.spec_from_file_location('all24_config_attestation_tested', SOURCE)
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


class ConfigAttestationTests(unittest.TestCase):
    def test_duplicate_json_key_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key'):
            config.strict_json(b'{"enabled":true,"enabled":false}')

    def test_unrecognized_semantic_exception_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unknown changed config path'):
            config.equivalent('new-mod/settings.toml', None, b'a = 1\n', b'a = 2\n')

    def test_java_property_whitespace_distinguishes_java_value_boundaries(self):
        name = 'nomobfarm.properties'
        self.assertEqual('same_typed_properties', config.equivalent(name, None, b'# old\rk= abc  \r\nx=2', b'k=abc  \nx=2\n'))
        for changed in (b'k=abc  \n', b'k=abc\x0c\n', b'k=abc\x85\n', b'k=abc\\\nx=y\n', b'k\n'):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                config.equivalent(name, None, b'k=abc\n', changed)

    def test_numeric_and_bool_types_do_not_cross_semantic_allowlists(self):
        for name, packaged, expected, observed in (
            ('c2me.toml', None, b'[nested]\nx = [1]', b'[nested]\nx = [1.0]'),
            ('defaultresources.json', None, b'{"nested":{"a":true}}', b'{"nested":{"a":1}}'),
            ('ftbbackups2.json', b'{"enabled":false,"nested":[0]}', b'{"enabled":true,"nested":[0]}', b'{"enabled":0,"nested":[0]}'),
            ('ftbbackups2.json', b'{"enabled":false,"nested":[0]}', b'{"enabled":true,"nested":[0]}', b'{"enabled":false,"nested":[0.0]}'),
            ('emi_loot_config.toml', None, b'skippedKeys = ["a", "b"]\nextra=true', b'skippedKeys = ["b", "a"]\nextra=1'),
        ):
            with self.subTest(name=name, observed=observed), self.assertRaises(ValueError):
                config.equivalent(name, packaged, expected, observed)
        gamerules = b'[gamerules.player]\nspawn_radius=10\n[gamerules.spawning]\ndo_patrol_spawning=true\n[gamerules.updates]\ndo_daylight_cycle=true\n'
        name = 'globalgamerules-common.toml'
        self.assertEqual('packaged_value_over_smoke_fixture_override', config.equivalent(name, gamerules, gamerules,
            gamerules.replace(b'spawn_radius=10', b'spawn_radius=0').replace(b'daylight_cycle=true', b'daylight_cycle=false')))
        for bad in (gamerules.replace(b'spawn_radius=10', b'spawn_radius=false'),
                    gamerules.replace(b'patrol_spawning=true', b'patrol_spawning=1'),
                    gamerules.replace(b'daylight_cycle=true', b'daylight_cycle=1')):
            with self.assertRaises(ValueError):
                config.equivalent(name, gamerules, gamerules, bad)

    def test_wind_seed_normalizes_only_two_exact_numeric_tokens(self):
        name = 'forgeendertech/Wind.cfg'
        base = b'wind {\n    # Random seed [range: -2147483648 ~ 2147483647, default: 321]\n    I:randomSeed=321\n}\n'
        changed = base.replace(b'321', b'-17')
        self.assertEqual('bounded_random_seed_only', config.equivalent(name, None, base, changed))
        for invalid in (changed.replace(b'    I:', b'  I:'), changed.replace(b'    # Random', b'\n    # Random'),
                        changed.replace(b'=-17', b'=-170junk'), changed.replace(b'=-17', b'=17'),
                        changed.replace(b'-17',b'2147483648'), changed.replace(b'}\n',b'} # metadata\n')):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'seed'):
                config.equivalent(name,None,base,invalid)

    def test_failed_source_never_supplies_a_registry_expansion(self):
        native = ['test:invented'] + [f'test:number_{index}' for index in range(49)]
        attempt = {'status': 'FAILED', 'promotion': {'fixture': {'registered_biomes': sorted(native), 'source_process': 'false'}}}
        with TemporaryDirectory() as tmp:
            registry = config.bind_source_config(Path(tmp), attempt, 'a' * 64)
        self.assertIsNone(registry)
        smoke = {f'fixture/{i}': b'old' for i in range(21)}
        witness = {name: b'changed' for name in smoke}
        smoke['endermanoverhaul.jsonc'] = witness['endermanoverhaul.jsonc'] = b'{}'
        for name in config.OPTIONAL_ABSENT: smoke[name] = b'known-only'
        for name in config.OPTIONAL_NEW: witness[name] = b'known-only'
        extra = 'forgeendertech/Biomes/test$invented.cfg'
        candidate = {**smoke, extra: config.DISABLED_BIOME_TEMPLATE.replace(b'BIOME_NAMESPACE:BIOME_PATH', b'test:invented')}
        with self.assertRaisesRegex(ValueError, 'Unknown new config path'):
            config.verify(candidate, {'endermanoverhaul.json': b'{}'}, smoke, witness, registered_biomes=registry)

    def test_terminal_tree_binding_rejects_pass_omission_and_retained_drift(self):
        original = config.inventory_sha({'seed.cfg': b'old'})
        changed = config.inventory_sha({'seed.cfg': b'policy-permitted-changed-seed'})
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = {'registered_biomes': ['test:fixture_biome'], 'source_process': '42@unit'}
            (root / 'world-axiom-succession-fixture-v1.json').write_text(json.dumps(fixture))
            for status in ('PASS', 'FAILED'):
                result = {'status': status, 'promotion': {'fixture': fixture}, 'config_output': {'candidate_tree_sha256': original}}
                self.assertEqual(fixture['registered_biomes'] if status == 'PASS' else None, config.bind_source_config(root, result, original))
                with self.assertRaisesRegex(ValueError, 'differs from terminal source'):
                    config.bind_source_config(root, result, changed)
            with self.assertRaisesRegex(ValueError, 'differs from terminal source'):
                config.bind_source_config(root, {'status': 'PASS'}, original)

    def test_inaccessible_nested_config_is_not_omitted(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            inaccessible = root / 'hidden'
            inaccessible.mkdir()
            iterdir = Path.iterdir
            def walk(path):
                if path == inaccessible: raise PermissionError('fixture scan denied')
                return iterdir(path)
            with patch.object(Path, 'iterdir', walk), self.assertRaisesRegex(PermissionError, 'fixture scan denied'):
                config.tree(root)


if __name__ == '__main__':
    unittest.main()
