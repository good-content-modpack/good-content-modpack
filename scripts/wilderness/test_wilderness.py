"""Structural invariants for the shipped data; no game, downloads or renderer needed."""
import csv
import gzip
import json
from pathlib import Path
import re
import sys
import tomllib
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as gen
from templates import DATA, ROOT, DESIGNS, LOOT, PACK
sys.path.insert(0, str(ROOT/'scripts'))
from structure_loot_inputs import NbtReader


def load(path):
    return json.loads(path.read_text())


class Finds(unittest.TestCase):
    def test_projection(self):
        expected = dict(gen.files())
        self.assertEqual({p for p in PACK.rglob('*') if p.is_file()}, set(expected)-{gen.CONFIG})
        for p, data in expected.items():
            self.assertEqual(p.read_bytes() if isinstance(data, bytes) else load(p), data, p)

    def test_all_supply_barrels_are_shared(self):
        policy = tomllib.loads((ROOT/'config/lootr-common.toml').read_text())
        self.assertLessEqual(set(LOOT.values()), set(policy['loot_table_blacklist']))

    def test_novice_glyphs_use_only_shared_supply_roots_and_castable_tier_one_items(self):
        plan = load(ROOT/'scripts/loot/rewards.json')
        pools = {'novice_form': .05, 'novice_glyph': .10}
        expected = {
            'novice_form': {'touch', 'self', 'projectile'},
            'novice_glyph': {'light', 'break', 'launch', 'gust', 'pull', 'leap', 'bounce',
                             'snare', 'pickup', 'delay', 'sensitive'},
        }
        for name, glyphs in expected.items():
            theme = plan['themes'][name]
            self.assertEqual(set(theme), {'ars_nouveau:glyph_' + glyph for glyph in glyphs})
            for glyph in glyphs:
                self.assertEqual(theme['ars_nouveau:glyph_' + glyph][:2], [1, 1])
                config = ROOT / 'config/ars_nouveau' / f'glyph_{glyph}.toml'
                rule = tomllib.loads(config.read_text())['general']
                self.assertTrue(rule['enabled'], glyph)
                self.assertFalse(rule['starter'], glyph)
                self.assertEqual(rule['glyph_tier'], 1, glyph)
        for key, site in plan['locations'].items():
            draws = [(name, rate) for name, rate in site.get('pools', []) if name in pools]
            self.assertEqual(draws, list(pools.items()) if key in LOOT.values() else [], key)
            if key in LOOT.values() and key.startswith('takesapillage:'):
                self.assertTrue(site['supplement'], key)  # Keep the native table intact.

    def test_template_contract(self):
        templates = list((DATA/'structures/wilderness').glob('*.nbt'))
        self.assertEqual(len(templates), 30)
        self.assertEqual(len({p.read_bytes() for p in templates}), 30)
        js = (ROOT/'kubejs/server_scripts/policy/exploration_rewards.js').read_text()
        assignments = re.findall(r'event\.addLootTableModifier\(([^()]+)\)\.apply\(generalEquipment\(', js)
        tools = set(re.findall(r'"([a-z0-9_.-]+:[a-z0-9_./-]+)"', ''.join(assignments)))
        self.assertTrue(set(LOOT.values()) <= tools, set(LOOT.values())-tools)
        buried = 0
        for file in templates:
            with self.subTest(file=file.name):
                t = NbtReader(gzip.decompress(file.read_bytes())).root()
                self.assertEqual(t['entities'], [])
                x,y,z = t['size']
                self.assertTrue(x<=6 and z<=6 and y<=4)
                blocks = {tuple(b['pos']):t['palette'][b['state']] for b in t['blocks']}
                self.assertEqual(len(blocks),len(t['blocks']))
                for pos, state in blocks.items():
                    self.assertTrue(all(0<=n<limit for n,limit in zip(pos,t['size'])))
                    if state['Name']=='minecraft:campfire':
                        self.assertEqual(state['Properties']['lit'],'false')
                boxes = [b for b in t['blocks'] if 'nbt' in b]
                self.assertEqual(len(boxes),1)
                box = boxes[0]
                family = file.stem.rsplit('_',1)[0]
                self.assertEqual(box['nbt'],{'id':'minecraft:barrel','LootTable':LOOT[family]})
                i,j,k = box['pos']
                self.assertEqual(blocks[i,j,k]['Name'],'minecraft:barrel')
                self.assertEqual(sum(v['Name']=='minecraft:barrel' for v in blocks.values()),1)
                if j==0:
                    buried += 1
                    self.assertEqual(blocks[i,1,k]['Name'],'minecraft:air')
                else:
                    self.assertIn((i,j-1,k),blocks)
                    self.assertNotIn((i,j+1,k),blocks)
                # Every elevated component must connect to soil, not float.
                remaining = {p for p,s in blocks.items() if s['Name']!='minecraft:air'}
                frontier = [p for p in remaining if p[1]==0]
                while frontier:
                    pos = frontier.pop()
                    if pos not in remaining:
                        continue
                    remaining.remove(pos)
                    frontier.extend(p for p in remaining if sum(abs(a-b) for a,b in zip(pos,p))==1)
                self.assertFalse(remaining)
        self.assertEqual(buried,12)  # Also leaves 18 raised barrels.

    def test_guarded_pools_and_residents(self):
        paths = set((DATA/'structures/guarded').glob('*.nbt'))
        self.assertEqual(len(paths), 30)
        self.assertEqual(len({p.read_bytes() for p in paths}), 30)
        referenced = set()
        for family in DESIGNS:
            pool = load(DATA/f'worldgen/template_pool/wilderness/{family}.json')
            weights = [0, 0, 0, 0]
            for item in pool['elements']:
                key = item['element']['location'].removeprefix('good_content:')
                if key.startswith('wilderness/'):
                    weights[0] += item['weight']
                    continue
                path = DATA/f'structures/{key}.nbt'
                referenced.add(path)
                tier, = [i for i, group in enumerate(gen.guarded.MATCHES[family], 1)
                         if path.stem in group.split()]
                weights[tier] += item['weight']
                t = NbtReader(gzip.decompress(path.read_bytes())).root()
                box, = [b for b in t['blocks'] if 'nbt' in b]
                self.assertEqual(box['nbt'], {'id':'minecraft:barrel', 'LootTable':LOOT[family]})
                resident, = t['entities']
                self.assertEqual(resident['pos'], [3., 1., 4.])
                self.assertEqual(resident['blockPos'], [3, 1, 4])
                self.assertEqual(resident['nbt']['PersistenceRequired'], 1)
                self.assertNotIn('UUID', resident['nbt'])
                self.assertNotIn('NoAI', resident['nbt'])
                blocks = {tuple(b['pos']):t['palette'][b['state']]['Name'] for b in t['blocks']}
                self.assertNotIn('minecraft:spawner', blocks.values())
                solid = {p for p, name in blocks.items() if name != 'minecraft:air'}
                queue = [p for p in solid if p[1] == 0]
                while queue:
                    pos = queue.pop()
                    if pos in solid:
                        solid.remove(pos)
                        queue.extend(p for p in solid if sum(abs(a-b) for a,b in zip(pos,p)) == 1)
                self.assertFalse(solid, key)
                x, y, z = box['pos']
                self.assertNotIn((x, y+1, z), blocks, key)
                for x in (2, 3):
                    for z in (3, 4):
                        self.assertEqual(blocks[x,0,z], 'minecraft:coarse_dirt')
                        for y in (1, 2, 3):
                            self.assertEqual(blocks[x,y,z], 'minecraft:air')
            self.assertEqual(weights, [60,36,18,6])
        self.assertEqual(referenced, paths)

    def test_habitat_and_grids(self):
        preset = load(ROOT/'datapacks/worldgen_compat_fixes/data/minecraft/worldgen/world_preset/normal.json')
        biomes = preset['dimensions']['minecraft:overworld']['generator']['biome_source']['biomes']
        selected = {b['biome'] for b in biomes if b['biome'].startswith('midgard:')}
        self.assertEqual(selected, gen.MIDGARD)
        self.assertEqual(len(selected),17)
        self.assertEqual(set(DESIGNS),set(gen.HABITAT))
        self.assertEqual(len(DESIGNS),12)
        self.assertEqual(sorted(DESIGNS),sorted(k for *_,g in gen.GRIDS.values() for k in g.split()))
        self.assertEqual(len(set(v[2] for v in gen.GRIDS.values())),3)
        self.assertTrue(set.union(*gen.TAG_ADDITIONS.values(), *gen.EXTRA.values()) == selected)
        for b in selected:
            available = {k for k,v in gen.HABITAT.items() if b in v}
            self.assertGreaterEqual(len(available),6,b)
            for *_, group in gen.GRIDS.values():
                self.assertTrue(available.intersection(group.split()),b)
        for v in gen.HABITAT.values():
            self.assertFalse(any('ocean' in b or 'caves' in b for b in v))
        for camp in ['villager','pillager']:
            self.assertIn('midgard:steppe',gen.TAG_ADDITIONS[f'takesapillage:has_structure/{camp}_campsite'])
        self.assertIn('midgard:boreal_forest',gen.TAG_ADDITIONS['minecraft:has_structure/village_taiga'])

    def test_candidate_density_vs_build_190(self):
        sets = {row['name']:row for row in load(gen.CONFIG)['structure_sets']}
        def rate(name, before):
            return (before / sets[name]['spacing'])**2

        previous = sum(1/s**2 for s in (20,19,22))
        current = sum(1/sets[gen.PREFIX+k]['spacing']**2 for k in gen.GRIDS)
        self.assertAlmostEqual(current/previous, 4, delta=.02)
        for name, before, target in [
            ('born_in_chaos_v1:farm',44,2.5), ('goety:secluded_igloo',38,2.5),
            ('minecraft:swamp_huts',44,2.5), ('goety:mangrove_tower',44,2.5),
            ('takesapillage:villager_campsites',30,2), ('takesapillage:pillager_campsites',56,2),
            ('ars_nouveau:wilden_den_set',48,2), ('hexerei:witch_hut',40,2),
            ('towns_and_towers:towers',68,1.5), ('iceandfire:mausoleum',88,1.5),
        ]:
            self.assertAlmostEqual(rate(name,before),target,delta=.05,msg=name)
        for name, small in [('ruins_swamp','swamp_ruin'), ('ruins_mangrove_swamp','mangrove_ruin')]:
            key = 'forgottenruins:'+name
            weights = sets[key]['structure_weights']
            share = weights['forgottenruins:'+small]/sum(weights.values())
            self.assertAlmostEqual(rate(key,64)*share/.8,2,delta=.05)
            self.assertAlmostEqual(rate(key,64)*(1-share)/.2,1.5,delta=.05)
        for name, grid in {'minecraft:villages':(88,32), 'towns_and_towers:towns':(104,36),
                           'hexerei:dark_coven':(88,30), 'hexerei:nature_coven':(88,30),
                           'takesapillage:pillager_structure':(80,24)}.items():
            self.assertEqual((sets[name]['spacing'],sets[name]['separation']),grid,name)
        self.assertEqual(sets['takesapillage:pillager_structure']['structure_weights'],
                         {'takesapillage:pillager_camp':6,'takesapillage:bastille':1})
        for name in ['minecraft:woodland_mansions','goety:dark_manor','goety:wrecked_mansion']:
            self.assertNotIn(name,sets)

    def test_scoped_overrides(self):
        cfg = load(gen.CONFIG)
        self.assertTrue(cfg['general']['prevent_structure_overlap'])
        with gen.INDEX.open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), len({r['structure'] for r in rows}))
        land = {r['structure'] for r in rows if r['scope']=='land'}
        self.assertTrue(gen.TAG_ADDITIONS.keys() <= {r['biomes'].lstrip('#') for r in rows if r['scope']=='land'})
        own = {gen.PREFIX+k for k in DESIGNS}
        self.assertEqual({r['name'] for r in cfg['structure_sets']},
                         set(gen.SPACING) | {gen.PREFIX+k for k in gen.GRIDS})
        totems = {'takesapillage:villager_totem_'+kind for kind in ('inland','mountain','shore','ocean')}
        self.assertEqual({r['name'] for r in cfg['structures'] if r.get('is_disabled') and
                          r['name'].startswith('takesapillage:villager_totem_')}, totems)
        self.assertFalse(any('villager_totem' in tag for tag in gen.TAG_ADDITIONS))
        self.assertEqual({r['name'] for r in cfg['structures'] if not r.get('is_disabled')},
                         (land | own)-totems-{'minecraft:shipwreck_beached','minecraft:trail_ruins'})
        self.assertEqual({r['name'] for r in cfg['structures'] if 'whitelisted_biomes' in r}, set(gen.EXTRA))
        for key in ['structures','structure_sets']:
            self.assertEqual(len(cfg[key]),len({v['name'] for v in cfg[key]}))
        for row in cfg['structures']:
            if row.get('is_disabled'):
                continue
            self.assertIn(row['name'],land | own)
            if row['name'] in own:
                self.assertEqual(row['overlap_padding'],0)
                self.assertTrue(row['enable_flatness_check'])
        for row in cfg['structure_sets']:
            self.assertTrue(row['override_global_spacing_and_separation_modifier'])
            self.assertTrue(0<=row['separation']<row['spacing'])
            self.assertNotIn(row['name'],['minecraft:shipwrecks','ae2:meteorite','timed_expeditions:dimensional_fonts',
                                          'takesapillage:villager_totems','minecraft:trail_ruins'])
            self.assertTrue(all(w>0 for w in row.get('structure_weights',{}).values()))


if __name__ == '__main__':
    unittest.main()
