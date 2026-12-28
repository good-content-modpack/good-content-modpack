from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import structure_loot_inputs as inputs
import structure_loot_unused as unused
import rewards
from audit import bind_providers, closure, loaded_reference_graph, references, sidecar_targets
from catalog import PNCR, ROOT, SOURCE, apply, config_projection, mechanic_house_projection

spec = importlib.util.spec_from_file_location('pack_loot_evidence_unit_cli', Path(__file__).with_name('__main__.py'))
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

ROOT_TABLE = 'test:chests/root'
EXCLUDED = 'test:excluded'
GENERIC = 'test:generic'
MISSING = 'test:missing'


def nested(name):
    return {'type': 'minecraft:loot_table', 'name': name}


class LootEvidenceUnit(unittest.TestCase):
    def test_loaded_traversal_follows_excluded_helpers_and_keeps_ownership_hash_scope(self):
        tables = {ROOT_TABLE: nested(EXCLUDED), EXCLUDED: nested(GENERIC),
                  GENERIC: {'entries': [{'type': 'minecraft:item', 'name': 'test:rare'}, nested(MISSING)]}}
        report = {'tables': {ROOT_TABLE: {'document': True}}, 'excluded': {EXCLUDED: {'reason': 'fixture'}}}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            owned = {ROOT_TABLE: inputs.fingerprint(tables[ROOT_TABLE])}
            (root / 'loaded.lock.json').write_text(json.dumps({'tables': owned}))
            dump = root / 'dump.json'
            dump.write_text(json.dumps({'schema': 'bc.loot.v1', 'complete': True, 'error_count': 0,
                'tables': tables, 'snapshot_id': 'fixture', 'table_count': 3, 'registered_table_count': 3}))
            with patch.object(cli, 'SOURCE_DIR', root):
                errors = cli.observe(dump, report)
        self.assertEqual({'test:rare': [ROOT_TABLE]}, report['loaded_by_item'])
        self.assertIn(GENERIC, report['observation']['unclassified'])
        self.assertEqual([(GENERIC, MISSING)], report['observation']['missing_references'])
        self.assertEqual(inputs.fingerprint(owned), report['observation']['tables_sha256'])
        self.assertIn(f'{GENERIC}: missing loaded nested definition {MISSING}', errors)
        self.assertFalse(any('loaded table/' in error for error in errors))
        graph, _ = loaded_reference_graph({ROOT_TABLE: nested(EXCLUDED), EXCLUDED: nested(ROOT_TABLE)}, {ROOT_TABLE})
        with self.assertRaisesRegex(ValueError, 'recursive loot'):
            closure(ROOT_TABLE, graph)

    def test_malformed_dump_shapes_fail_before_updating_any_report_rows(self):
        report = {'tables': {ROOT_TABLE: {'document': True}}, 'excluded': {}}
        expected = deepcopy(report)
        base = {'schema': 'bc.loot.v1', 'complete': True, 'error_count': 0,
                'snapshot_id': 'fixture', 'table_count': 2, 'registered_table_count': 2}
        with TemporaryDirectory() as tmp:
            dump = Path(tmp) / 'dump.json'
            for doc, reason in [(None, 'dump object'), ([], 'dump object'), (dict(base, tables=[]), 'tables object')]:
                dump.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError, reason + '.*dump.json'):
                    cli.observe(dump, report)
                self.assertEqual(expected, report)
            for invalid, reason in [(None, 'invalid table'), ([], 'invalid table'),
                                    ({'pools': None}, 'expected pool list'), ({'pools': [{}, None]}, 'invalid pool 1')]:
                dump.write_text(json.dumps(dict(base, tables={ROOT_TABLE: {}, EXCLUDED: invalid})))
                with self.assertRaisesRegex(ValueError, reason + '.*test:excluded.*dump.json'):
                    cli.observe(dump, report)
                self.assertEqual(expected, report)

    def test_config_uses_exact_tokens_supporting_weights_and_pairs(self):
        ancient = 'minecraft:chests/ancient_city'
        long = ancient + '_ice_box'
        tables = {key: {'config_uses': []} for key in (ancient, long)}
        cli.attach_config_uses(tables, {
            'config/long.toml': [f'entries = ["{long},4"]'],
            'config/literal.toml': [f'entries = ["minecraft:piglin|{ancient}"]'],
            'config/vanilla_default.toml': ['entries = ["chests/ancient_city,4"]'],
            'config/tag.toml': [f'entries = ["#{ancient}"]'],
            'config/invalid.toml': [f'entries = ["outer:{ancient}", "prefix/{ancient}"]'],
            'config/digest.toml': 'not a list',
        })
        self.assertEqual(['config/literal.toml', 'config/vanilla_default.toml'], tables[ancient]['config_uses'])
        self.assertEqual(['config/long.toml'], tables[long]['config_uses'])

    def test_alt_loot_chest_tag_reaches_the_decoder_and_records_placement(self):
        def text(value):
            raw = value.encode()
            return struct.pack('>H', len(raw)) + raw
        key = 'test:chests/alt'
        # Unit fixture: a minimal template with an entity and no ordinary LootTable, Items or metadata.
        raw = (b'\x0a' + text('') + b'\x09' + text('entities') + struct.pack('>Bi', 10, 1)
               + b'\x0a' + text('nbt') + b'\x08' + text('id') + text('test:chest')
               + b'\x08' + text('specialLootChest_table') + text(key) + b'\x00\x00\x00')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'kubejs/data/test/structures/fixture.nbt'
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            details = {}
            with patch.object(inputs, '_archives', return_value=[]):
                scan = inputs.load(root, fetch=False, details=details, registry={'replace': True, 'entries': []})
        self.assertIn(key, scan[3])
        self.assertEqual({'kubejs!data/test/structures/fixture.nbt:test:chest'}, scan[2][key])
        self.assertEqual(['test:chest'], details['placements'][key][0]['blocks'])

    def test_permissive_native_or_stays_external_even_when_matched(self):
        modifier = {'type': 'test:inject', 'conditions': [{'condition': 'minecraft:any_of', 'terms': [
            {'condition': 'forge:loot_table_id', 'loot_table_id': ROOT_TABLE},
            {'condition': 'minecraft:random_chance', 'chance': 1.0}]}]}
        provider = 'test/loot_modifiers/native.json'
        mods = {'kubejs!data/forge/loot_modifiers/global_loot_modifiers.json': {'replace': True, 'entries': ['test:native']},
                'jar!data/' + provider: modifier}
        errors = []
        _, _, external = bind_providers(mods, {}, {provider: {'targets': [ROOT_TABLE], 'definition': modifier, 'delivery': 'matched'}},
                                        {ROOT_TABLE: {}}, errors)
        self.assertEqual({'test:native': modifier}, external)
        self.assertIn('new or missing injection provider: ' + provider, errors)

    def test_conditional_spore_drop_is_a_possible_creeper_target_only(self):
        path = 'jar!data/savage_and_ravage/modifiers/loot_tables/entities/creeper.json'
        selector = {'type': 'names', 'config': ['minecraft:entities/creeper'],
                    'conditions': [{'type': 'savage_and_ravage:config',
                                    'value': 'creepers_drop_spores_after_explosion_death'}]}
        self.assertEqual({'minecraft:entities/creeper'}, sidecar_targets(path, {'selector': selector}))
        for change in ({'config': [ROOT_TABLE]}, {'conditions': []}, {'extra': True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sidecar_targets(path, {'selector': selector | change})
        with self.assertRaises(ValueError):
            sidecar_targets(path.replace('creeper.json', 'other.json'), {'selector': selector})

    def test_blueprint_and_mantle_use_path_owned_codecs_not_field_fallback(self):
        blueprint = 'jar!data/test/modifiers/loot_tables/fixture.json'
        mantle = 'jar!data/test/mantle/loot_injectors/fixture.json'
        selector = {'selector': {'type': 'names', 'config': [ROOT_TABLE, GENERIC]}}
        name = {'name': ROOT_TABLE}
        self.assertEqual({ROOT_TABLE, GENERIC}, sidecar_targets(blueprint, selector))
        self.assertEqual({ROOT_TABLE}, sidecar_targets(mantle, name))
        for path, body in [(blueprint, name), (mantle, selector), (mantle, dict(name, **selector)),
                           (blueprint, dict(name, **selector)), ('test/loot_modifiers/fixture.json', name)]:
            with self.subTest(path=path, body=body), self.assertRaises(ValueError):
                sidecar_targets(path, body)

    def test_generate_only_narrow_mechanic_house_region_and_exact_toml_values(self):
        original = (ROOT / PNCR).read_text()
        out = mechanic_house_projection(original, {ROOT_TABLE: {'remove': {'test:item': 'fixture'}}})
        self.assertEqual(original.split('// The pinned', 1)[0], out.split('// The pinned', 1)[0])
        self.assertIn("event.addLootTableModifier('test:chests/root')", out)
        changed = original.replace('LootJS.modifiers(function (event)', 'ServerEvents.unrelated(keep)\nLootJS.modifiers(function (event)')
        with self.assertRaisesRegex(ValueError, 'unexpected mechanic-house script boundary'):
            mechanic_house_projection(changed, {})
        for text in ('notes = """\n[loot]\nx=2\n"""\n', 'loot.x=1\nnotes = """\n[loot]\nx=2\n"""\n'):
            with self.assertRaises(ValueError):
                config_projection(text, {'[loot]/x': 3})
        self.assertEqual('[loot]\n"Load Setting" = false\nother=1\n',
                         config_projection('[loot]\n"Load Setting" = true\nother=1\n', {'[loot]/"Load Setting"': False}))

    def test_candidate_discovery_closes_modifiers_and_nested_references_in_either_order(self):
        tables = {ROOT_TABLE: nested(EXCLUDED), EXCLUDED: {'type': 'generic'}, GENERIC: nested('final'),
                  'minecraft:final': {'type': 'generic'}, 'test:middle': {'type': 'generic'}}
        for registration in (['test:later', 'test:earlier'], ['test:earlier', 'test:later']):
            modifiers = {
                'kubejs!data/forge/loot_modifiers/global_loot_modifiers.json': {'replace': True, 'entries': registration},
                'jar!data/test/loot_modifiers/earlier.json': {'source': 'test:middle', 'loot_table': GENERIC},
                'jar!data/test/loot_modifiers/later.json': {'source': EXCLUDED, 'loot_table': 'test:middle'},
            }
            self.assertEqual(set(tables), inputs._complete_candidates(tables, {ROOT_TABLE}, modifiers))

    def test_archive_and_loaded_walk_share_canonical_nested_ids(self):
        docs = {ROOT_TABLE: nested('helper'), 'minecraft:helper': nested('deep/helper'), 'minecraft:deep/helper': {}}
        modifiers = {'kubejs!data/forge/loot_modifiers/global_loot_modifiers.json': {'replace': True, 'entries': []}}
        graph, missing = loaded_reference_graph(docs, {ROOT_TABLE})
        self.assertFalse(missing)
        self.assertEqual(set(docs), set(closure(ROOT_TABLE, graph)))
        self.assertEqual(set(docs), inputs._complete_candidates(docs, {ROOT_TABLE}, modifiers))
        self.assertEqual({'minecraft:helper'}, references(docs[ROOT_TABLE]))
        with self.assertRaisesRegex(ValueError, 'invalid nested loot table ID'):
            references(nested('bad:namespace:path'))

    def test_scan_hash_binds_changed_or_removed_loose_file_without_double_counting_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'config').mkdir(); (root / 'datapacks').mkdir()
            path = root / 'config/unrelated.cfg'
            path.write_bytes(b'nothing referenced')
            archive = root / 'datapacks/archive.zip'; archive.write_bytes(b'synthetic not scanned twice')
            def digest():
                rows = [(name, unused.sha(raw)) for name, raw in unused.loose_scan(root, {'datapacks/archive.zip'})]
                self.assertNotIn('datapacks/archive.zip', {name for name, _ in rows})
                return unused.consumer_scan_digest([['archive', 'entry-fingerprint']], rows)
            original = digest()
            path.write_bytes(b'different but still no loot reference')
            modified = digest()
            path.unlink()
            self.assertEqual(3, len({original, modified, digest()}))

    def test_failed_rename_keeps_exact_target_and_no_temporary_neighbor(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / 'table.json'
            target.write_bytes(b'prior')
            with patch('catalog.os.replace', side_effect=OSError('failed rename')), self.assertRaisesRegex(OSError, 'failed rename'):
                apply(root, {Path('table.json'): b'new'})
            self.assertEqual(b'prior', target.read_bytes())
            self.assertEqual([target], list(root.iterdir()))

    def test_pool_indices_and_preserve_have_exact_types_and_effects(self):
        design = {'variants': {}, 'general': {'drinks': ['fixture']}, 'accessories': {'power': [], 'bonus': []}}
        base = {'table': {'pools': [{'name': 'keep', 'rolls': 2}, {'name': 'omit', 'rolls': 3}]}}
        for edit in [{'omit': [1.5]}, {'omit': [True]}, {'rolls': {'01': [1, 2]}}, {'rolls': {1: [1, 2]}},
                     {'omit': [2], 'rolls': {'2': [1, 2]}}, {'omit': [2], 'preserve': 0}]:
            row = deepcopy(base)
            with self.assertRaises(ValueError):
                rewards.assign(ROOT_TABLE, row, {'role': 'normal', **edit}, design)
            self.assertEqual(base, row)
        rows = []
        for preserve in ({}, {'preserve': False}):
            row = deepcopy(base)
            rewards.assign(ROOT_TABLE, row, {'role': 'normal', 'omit': [2], 'rolls': {'1': [4, 4]}, **preserve}, design)
            self.assertEqual([{'name': 'keep', 'rolls': 4}], row['table']['pools'])
            self.assertEqual(design['general'], row['general'])
            del row['reward']
            rows.append(row)
        self.assertEqual(*rows)
        row = deepcopy(base)
        rewards.assign(ROOT_TABLE, row, {'role': 'normal', 'preserve': 'Keep existing supply rolls.'}, design)
        self.assertNotIn('general', row)
        self.assertEqual(base['table'], row['table'])

    def test_variant_requires_authored_prize_not_just_borrowed_stock(self):
        variant = 'good_content:expeditions/fixture'
        plan = {'role': 'unique', 'signature': 'fixture', 'stock_from': ROOT_TABLE, 'preserve': True}
        design = {'variants': {variant: plan}, 'locations': {ROOT_TABLE: {}},
                  'themes': {'fixture': {'test:prize': [1, 1, 1]}}, 'accessories': {'power': [], 'bonus': []}}
        owners, files = {}, {}
        with self.assertRaisesRegex(ValueError, 'must own its prize'):
            rewards.expand_variants(design, owners, files, {})
        self.assertEqual(({}, {}), (owners, files))
        plan.pop('preserve')
        plan['pools'] = [['fixture', 1]]
        rewards.expand_variants(design, owners, files, {})
        self.assertEqual([ROOT_TABLE, 'test:prize'], [pool['entries'][0]['name'] for pool in owners[variant]['table']['pools']])

    def test_matching_removal_groups_union_explicit_and_workshop_roots(self):
        affixes = ['part_affixes:' + id for id in ('affixed_part_cache', 'recasting_flux', 'shearing_flux', 'grafting_flux', 'ruinous_flux')]
        roots = ['test:chests/' + label for label in ('explicit', 'overlap', 'workshop')]
        owners = {k: {'kind': 'container'} for k in roots}
        for key in roots[:2]:
            owners[key]['reward'] = {'remove': affixes}
        design = {'omit_workshop_injections': roots[1:], 'general': {'drinks': ['juice'], 'drink_chance': 0.1},
                  'field_equipment': {'tools': {}, 'sites': {}, 'per_type_chance': {'default': 0.1},
                                      'surface_tool_roots': [], 'local_supplies': {'rod': {}, 'bowl': {}}},
                  'native_relic_matches': roots[:1]}
        js = rewards.projections(ROOT / SOURCE, owners, design)[rewards.SUPPLEMENTS]
        for key in roots:
            self.assertEqual(1, js.count(json.dumps(key)))
        for item in affixes:
            self.assertEqual(1, js.count(f".removeLoot('{item}')"))

    def test_filter_records_bastion_exception_and_ordinary_chest_separately(self):
        template = 'minecraft:netherite_upgrade_smithing_template'
        bastion, ordinary = 'minecraft:chests/bastion_treasure', 'minecraft:chests/abandoned_mineshaft'
        report = {'by_item': {template: [ordinary, bastion]}, 'tables': {bastion: {}, ordinary: {}}}
        cli.attach_filters(report)
        self.assertEqual({'all': 'remove'}, report['tables'][ordinary]['potential_filters'][template])
        self.assertNotIn(template, report['tables'][bastion].get('potential_filters', {}))
        [rule] = [rule for rule in report['filters']['table_rules'] if template in rule['removed']]
        self.assertEqual([ordinary], rule['tables'])


if __name__ == '__main__':
    unittest.main()
