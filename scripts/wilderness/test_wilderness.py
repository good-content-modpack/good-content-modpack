"""Structural invariants for the shipped data; no game, downloads or renderer needed."""
from collections import Counter
import csv
import gzip
import hashlib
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

    def test_workshop_grids(self):
        cfg = load(gen.CONFIG)
        structures = {v['name']:v for v in cfg['structures']}
        sets = {v['name']:v for v in cfg['structure_sets']}
        salts = {v[2] for v in gen.GRIDS.values()}
        plans = []
        families = []
        for tier, count, spacing, separation, padding in [
                ('small',4,28,7,1), ('medium',18,34,10,1), ('large',8,64,18,2)]:
            grid = load(DATA/f'worldgen/structure_set/workshops/{tier}.json')
            self.assertEqual(grid['placement']['type'], 'minecraft:random_spread')
            salt = grid['placement']['salt']
            self.assertNotIn(salt, salts)
            salts.add(salt)
            for settings in (grid['placement'], sets[gen.SHOP+tier]):
                self.assertEqual((settings['spacing'], settings['separation']), (spacing, separation))
            self.assertEqual(sum(e['weight'] for e in grid['structures']), count)
            habitats = set()
            for entry in grid['structures']:
                key = entry['structure']
                families.append(key)
                override = structures[key]
                self.assertEqual(override['overlap_padding'], padding)
                self.assertTrue(override['enable_flatness_check'])
                self.assertEqual(override['flatness_check_max_height_difference'], 3)
                path = key.split(':')[1]+'.json'
                site = load(DATA/'worldgen/structure'/path)
                self.assertEqual(site['start_pool'], key)
                self.assertEqual(site['terrain_adaptation'], 'beard_thin')
                self.assertTrue(any(b.startswith('minecraft:') for b in site['biomes']))
                habitats.update(site['biomes'])
                pool = load(DATA/'worldgen/template_pool'/path)
                self.assertEqual(len(pool['elements']), entry['weight'])
                for option in pool['elements']:
                    self.assertEqual(option['weight'], 1)
                    self.assertEqual(option['element']['projection'], 'rigid')
                    plans.append(option['element']['location'])
            self.assertLessEqual(gen.MIDGARD, habitats)
        self.assertCountEqual(families, [gen.SHOP+k for k in gen.SHOPS])
        self.assertCountEqual(plans, [gen.SHOP+p.stem for p in (DATA/'structures/workshops').glob('*.nbt')])

    def test_workshop_salvage_and_assays(self):
        files = list((DATA/'structures/workshops').glob('*.nbt'))
        self.assertEqual(len({p.read_bytes() for p in files}), 30)
        locked = load(ROOT/'scripts/loot/inputs.lock.json')['source']['other_pack_data']
        self.assertEqual({k:v for k,v in locked.items() if '/structures/workshops/' in k},
                         {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        wind = {'cistern_house': (8,105), 'redcap_windmill': (10,86), 'kingfisher_mill': (9,91)}
        forbidden = {'create:'+name for name in ('water_wheel','large_water_wheel',
            'steam_engine','creative_motor','mechanical_crafter','crushing_wheel','deployer','precision_mechanism')}
        forbidden.update({'createsifter:sifter','createsifter:brass_sifter','minecraft:diamond',
                          'minecraft:wheat','minecraft:wheat_seeds','minecraft:lava','minecraft:water','tconstruct:pickaxe'})
        for path in files:
            with self.subTest(plan=path.stem):
                t = NbtReader(gzip.decompress(path.read_bytes())).root()
                draught = path.stem in ('horse_mill', 'draught_sawmill')
                self.assertEqual(t['entities'], [{'blockPos':[6,4,7], 'pos':[6.5,4.0,7.5],
                    'nbt':{'id':'minecraft:marker','Tags':['gc_draught_socket']}}] if draught else [])
                blocks = {tuple(b['pos']):t['palette'][b['state']]['Name'] for b in t['blocks']}
                self.assertEqual(blocks.get((6,3,7)) == 'createhorsepower:horse_crank', draught)
                self.assertEqual(list(blocks.values()).count('createhorsepower:horse_crank'), int(draught))
                self.assertEqual(len(blocks), len(t['blocks']))
                self.assertTrue(all(0 <= n < limit <= 32 for pos in blocks for n,limit in zip(pos,t['size'])))
                counts = Counter(blocks.values())
                self.assertEqual(counts['minecraft:barrel'], 1)
                if path.stem == 'honey_bottling_house':
                    self.assertEqual(counts['complicated_bees:apiary'], 2)
                    for x in (2,4):
                        self.assertEqual(blocks[x,2,9], 'complicated_bees:apiary')
                        self.assertEqual(blocks[x,1,9], 'minecraft:stripped_spruce_log')
                        self.assertEqual(blocks[x,2,10], 'minecraft:air')
                    for z in (10,11):
                        self.assertEqual(blocks[3,1,z], 'minecraft:air')
                        for x in (1,2,4,5):
                            self.assertEqual(blocks[x,0,z], 'minecraft:grass_block')
                            self.assertIn(blocks[x,1,z], {'minecraft:cornflower','minecraft:poppy',
                                                        'minecraft:dandelion','minecraft:oxeye_daisy'})
                for part in ('create:windmill_bearing','create:radial_chassis'):
                    self.assertEqual(counts[part], int(path.stem in wind))
                if path.stem in wind:
                    radius, size = wind[path.stem]
                    states = {tuple(b['pos']): t['palette'][b['state']] for b in t['blocks']}
                    tags = {tuple(b['pos']): b.get('nbt') for b in t['blocks']}
                    x,y,z = next(p for p,v in blocks.items() if v == 'create:radial_chassis')
                    self.assertEqual(tags[x,y,z], {'id':'create:chassis','ScrollValue':radius})
                    self.assertEqual(states[x,y,z]['Properties'], dict(axis='z', sticky_east='true',
                        sticky_west='true', sticky_north='true', sticky_south='true'))
                    self.assertEqual(states[x,y,z-1]['Properties'], {'facing':'south'})
                    self.assertEqual(tags[x,y,z-1], {'id':'create:windmill_bearing','QueueAssembly':1})
                    self.assertEqual(states[x,y,z-2]['Name'], 'create:shaft')
                    self.assertEqual(states[x,y,z-2]['Properties']['axis'], 'z')
                    # The entire chassis disk must be authored, including air to clear vegetation.
                    disk = {(a,h,z) for a in range(x-radius,x+radius+1) for h in range(y-radius,y+radius+1)
                            if (a-x)**2+(h-y)**2 <= (radius+.5)**2}
                    rotor = {p for p in disk if blocks[p] != 'minecraft:air'}
                    self.assertEqual(len(rotor), size)
                    self.assertGreaterEqual(sum(blocks[p].endswith('_sail') for p in rotor), 8)
                    todo = [(x,y,z)]
                    while todo:
                        a,h,k = todo.pop()
                        if (a,h,k) in rotor:
                            rotor.remove((a,h,k))
                            todo.extend([(a+1,h,k),(a-1,h,k),(a,h+1,k),(a,h-1,k)])
                    self.assertFalse(rotor)
                items = Counter()
                for b in t['blocks']:
                    if 'nbt' not in b:
                        continue
                    be = b['nbt']
                    block = blocks[tuple(b['pos'])]
                    if block in ('create:windmill_bearing','create:radial_chassis'):
                        self.assertEqual(tuple(b['pos']), (x,y,z-1 if block.endswith('bearing') else z))
                        continue
                    self.assertEqual(set(be), {'id','Items'})  # no runtime state, loot rolls or coordinates
                    self.assertIn(block, {'minecraft:barrel','tconstruct:part_builder',
                                          'tconstruct:seared_table','tconstruct:scorched_table'})
                    self.assertEqual(be['id'], 'tconstruct:table' if block.endswith('_table') else block)
                    for slot, stack in enumerate(be['Items']):
                        self.assertEqual(stack['Slot'], slot)
                        self.assertTrue(1 <= stack['Count'] <= 4)
                        items[stack['id']] += stack['Count']
                        if 'tag' in stack:
                            self.assertEqual(stack['tag'], {'Material':'tconstruct:wood'})
                self.assertFalse(forbidden.intersection(counts.keys() | items.keys()))
                self.assertFalse({'create:windmill_bearing','create:radial_chassis'}.intersection(items))
                for material in ('seared','scorched'):
                    prefix = 'tconstruct:'+material+'_'
                    self.assertNotIn(prefix+'faucet', counts)  # installed faucets do not rotate in 1.20.1
                    self.assertEqual(items[prefix+'faucet'], counts[prefix+'table']+counts[prefix+'basin'])
                if counts['create:mechanical_press']:
                    x,y,z = next(p for p,b in blocks.items() if b == 'create:mechanical_press')
                    if path.stem == 'ember_smithy':
                        self.assertEqual(blocks[x-1,y,z], 'create:hand_crank')
                        self.assertEqual(blocks[x-2,y-2,z], 'minecraft:polished_andesite')
                    else:
                        self.assertEqual(blocks[x-1,y,z], 'create:shaft')
                        self.assertEqual(blocks[x-2,y,z], 'create:cogwheel')
                    self.assertEqual(blocks[x,y-2,z], 'create:depot')
                if path.stem in ('assay_cabin','prospectors_assay_house'):
                    for key in ('tconstruct:part_builder','tconstruct:tinker_station','create:millstone',
                                'create:hand_crank','create:cogwheel'):
                        self.assertEqual(counts[key], 1)
                    for key in ('ore_deposits:ore_chunk_tin_quartz','createsifter:string_mesh',
                                'tconstruct:tool_handle','tconstruct:tool_binding'):
                        self.assertEqual(items[key], 1)
                    self.assertGreaterEqual(items['tconstruct:pattern'], 1)

    def test_draught_workshops(self):
        for plan, end in [('horse_mill',14), ('draught_sawmill',16)]:
            t = NbtReader(gzip.decompress((DATA/f'structures/workshops/{plan}.nbt').read_bytes())).root()
            cells = {tuple(b['pos']):t['palette'][b['state']] for b in t['blocks']}
            self.assertEqual(cells[6,3,7]['Properties'], dict.fromkeys(
                ('has_worker','small_worker','medium_worker','large_worker'), 'false'))
            # Horse Power checks all 48 blocks below the walk. Leave headroom on the entire ring.
            for x in range(3,10):
                for z in range(4,11):
                    if (x,z) == (6,7):
                        continue
                    self.assertIn(cells[x,2,z]['Name'], ('minecraft:dirt_path','minecraft:gravel'))
                    for y in range(3,6):
                        self.assertEqual(cells[x,y,z]['Name'], 'minecraft:air')
            for x in (6,end):
                self.assertEqual(cells[x,1,7], {'Name':'create:gearbox','Properties':{'axis':'z'}})
                self.assertEqual(cells[x,2,7]['Name'], 'create:shaft')
                self.assertEqual(cells[x,2,7]['Properties']['axis'], 'y')
            for x in range(7,end):
                self.assertEqual(cells[x,1,7]['Name'], 'create:shaft')
                self.assertEqual(cells[x,1,7]['Properties']['axis'], 'x')
            if plan == 'horse_mill':
                self.assertEqual(cells[end,3,7]['Name'], 'create:millstone')
            else:
                self.assertEqual(cells[end,3,7], {'Name':'create:gearbox','Properties':{'axis':'x'}})
                self.assertEqual([cells[x,3,5]['Name'] for x in range(14,19)],
                                 ['create:depot','create:mechanical_saw'] + ['create:belt']*3)
                for x in (15,16):
                    self.assertEqual(cells[x,3,6]['Name'], 'create:cogwheel')
                    self.assertEqual(cells[x,3,6]['Properties']['axis'], 'z')

    def test_workshop_hand_drives(self):
        # Hand work belongs at a bench, not on a rotor, sweep or factory line.
        stations = {
            'millwrights_hall':1, 'ember_smithy':1, 'granary_mill':2,
            'marigold_bakery':1, 'orchid_dyeworks':1, 'honey_bottling_house':1,
            'assay_cabin':1, 'masons_yard':1, 'bell_kiln_pottery':2,
            'carpenter':1, 'prospectors_assay_house':1,
        }
        for path in (DATA/'structures/workshops').glob('*.nbt'):
            t = NbtReader(gzip.decompress(path.read_bytes())).root()
            blocks = {tuple(b['pos']):t['palette'][b['state']] for b in t['blocks']}
            cranks = [p for p,b in blocks.items() if b['Name']=='create:hand_crank']
            self.assertEqual(len(cranks), stations.get(path.stem,0), path.stem)
            for x,y,z in cranks:
                self.assertEqual(y, 3 if path.stem=='ember_smithy' else 2, path.stem)
                if path.stem in ('marigold_bakery','bell_kiln_pottery','honey_bottling_house'):
                    self.assertIn(blocks[x,y,z]['Properties']['facing'], ('east','west','north','south'))
            if path.stem == 'carpenter':
                self.assertEqual(cranks, [(13,2,8)])
                self.assertEqual(blocks[13,2,7]['Properties']['axis'], 'z')
                self.assertEqual(blocks[10,2,6]['Name'], 'minecraft:barrel')
                self.assertEqual(blocks[11,2,6]['Name'], 'create:depot')
                self.assertEqual(blocks[12,2,6]['Name'], 'create:mechanical_saw')
                for x,part in enumerate(('start','middle','end'), 13):
                    segment = blocks[x,2,6]
                    self.assertEqual(segment['Name'], 'create:belt')
                    self.assertEqual(segment['Properties']['part'], part)
                    self.assertEqual(segment['Properties']['slope'], 'horizontal')
                    self.assertEqual(segment['Properties']['facing'], 'east')
                    self.assertEqual(blocks[x,3,6]['Name'], 'minecraft:air')
                # Opposite shaft rotation carries stock through the saw, not back onto the belt.
                for x in (12,13):
                    self.assertEqual(blocks[x,2,5]['Name'], 'create:cogwheel')
                    self.assertEqual(blocks[x,2,5]['Properties']['axis'], 'z')
            if path.stem in ('redcap_windmill','kingfisher_mill'):
                (x,y,z), = [p for p,b in blocks.items() if b['Name']=='create:millstone']
                self.assertEqual(blocks[x,y-1,z]['Name'], 'create:gearbox')
                self.assertEqual(blocks[x+1,y,z]['Name'], 'minecraft:air')

    def test_no_single_site_smeltery_or_foundry(self):
        # Count the entire site, not just the visible vessel. Drains and chutes
        # double as floors and two matching ones melt into a controller's metal.
        melter = Counter(seared_melter=1, seared_heater=1, seared_table=1, seared_faucet=1)
        stripped = Counter(seared_drain=1, seared_table=1, seared_faucet=1)
        salvage = {
            'armourer':melter, 'weaponsmith':melter, 'prospectors_assay_house':melter,
            'village_smithy':stripped, 'great_smelting_works':stripped,
            'refractory_brickworks':Counter(seared_bricks=1, grout=2),
            'scorched_foundry':Counter(scorched_drain=1, scorched_alloyer=1, scorched_anvil=2,
                scorched_ingot_gauge=2, scorched_fuel_tank=1, scorched_table=2, scorched_faucet=2),
        }
        for path in (DATA/'structures/workshops').glob('*.nbt'):
            t = NbtReader(gzip.decompress(path.read_bytes())).root()
            stock = Counter(t['palette'][b['state']]['Name'] for b in t['blocks'])
            for b in t['blocks']:
                for item in b.get('nbt',{}).get('Items',[]):
                    stock[item['id']] += item['Count']
            self.assertFalse({'tconstruct:smeltery_controller','tconstruct:foundry_controller'} & stock.keys(), path.stem)
            parts = Counter({k.split(':')[1]:v for k,v in stock.items() if k.startswith(
                ('tconstruct:seared_', 'tconstruct:scorched_', 'tconstruct:grout', 'tconstruct:nether_grout'))})
            self.assertEqual(parts, salvage.get(path.stem, Counter()), path.stem)
            # Even with unlimited lining, each clay ball makes three grout.
            clay = 4 * stock['minecraft:clay'] + stock['minecraft:clay_ball']
            self.assertLessEqual(clay, 2 if path.stem == 'bell_kiln_pottery' else 0, path.stem)

    def test_workshop_casting_access(self):
        # Authored fronts face south. Faucets are loose stock: the mounting spaces
        # must be free and every outlet must actually face its receiving vessel.
        outlets = Counter()
        for path in (DATA/'structures/workshops').glob('*.nbt'):
            with self.subTest(plan=path.stem):
                t = NbtReader(gzip.decompress(path.read_bytes())).root()
                blocks = {tuple(b['pos']):t['palette'][b['state']] for b in t['blocks']}
                def name(x,y,z):
                    return blocks[x,y,z]['Name']
                receivers = set()
                for (x,y,z), state in blocks.items():
                    key = state['Name']
                    if not key.startswith('tconstruct:'):
                        continue
                    if key.endswith(('_drain','_melter','_alloyer')):
                        self.assertEqual(state['Properties']['facing'], 'south')
                        self.assertEqual(name(x,y,z+1), 'minecraft:air')
                        receivers.add((x,y-1,z+1))
                        outlets[path.stem] += 1
                    if key.endswith('_chute') or (key.endswith('_fuel_tank') and y == 2):
                        if key.endswith('_chute'):
                            self.assertEqual(state['Properties']['facing'], 'east')
                        for h in (y-1,y):
                            self.assertEqual(name(x+1,h,z), 'minecraft:air', (key,x,h,z))
                self.assertEqual(receivers, {p for p,b in blocks.items() if b['Name'] in {
                    'tconstruct:seared_table','tconstruct:scorched_table','tconstruct:seared_basin'}})
                # No gold platform is supplied for a scorched basin.
                self.assertNotIn('tconstruct:scorched_basin', {v['Name'] for v in blocks.values()})
        self.assertEqual(outlets, {'village_smithy':1, 'great_smelting_works':1, 'scorched_foundry':2,
                                   'prospectors_assay_house':1, 'armourer':1, 'weaponsmith':1})

    def test_workshop_pipe_runs(self):
        # Follow actual open ports, not just adjacent blocks. A branch which reaches
        # a decorative tank shell, or exceeds pump range, is not a working feed.
        limit = tomllib.loads((ROOT/'defaultconfigs/create-server.toml').read_text())['fluids']['mechanicalPumpRange']
        directions = {'east':(1,0,0), 'west':(-1,0,0), 'up':(0,1,0), 'down':(0,-1,0),
                      'north':(0,0,-1), 'south':(0,0,1)}
        def step(p,d):
            return tuple(a+b for a,b in zip(p,d))
        for path in (DATA/'structures/workshops').glob('*.nbt'):
            with self.subTest(plan=path.stem):
                t = NbtReader(gzip.decompress(path.read_bytes())).root()
                blocks = {tuple(b['pos']):t['palette'][b['state']] for b in t['blocks']}
                pipes = {p:{step(p,d) for k,d in directions.items() if b['Properties'][k]=='true'}
                         for p,b in blocks.items() if b['Name']=='create:fluid_pipe'}
                pumps = {p:b['Properties']['facing'] for p,b in blocks.items() if b['Name']=='create:mechanical_pump'}
                seen = set()
                def ends(start, first):
                    pending = [(start,first,1)]
                    result = set()
                    while pending:
                        previous,p,dist = pending.pop()
                        self.assertLessEqual(dist, limit, p)
                        if p not in pipes:
                            result.add((p,blocks[p]['Name']))
                            continue
                        self.assertNotIn(p, seen, p)
                        seen.add(p)
                        self.assertIn(previous, pipes[p], p)
                        self.assertGreaterEqual(len(pipes[p]), 2, p)
                        pending.extend((p,q,dist+1) for q in pipes[p] if q != previous)
                    return result
                tank = 'create:fluid_tank'
                spout = 'create:spout'
                expected = {
                    'honey_bottling_house': {(3,1,5): ({((3,4,4),'create:item_drain')}, {((4,3,6),spout)})},
                    'cistern_house': {
                        (15,2,9): ({((1,0,9),'minecraft:air')}, {((15,7,9),tank)}),  # dry collector
                        (17,2,9): ({((17,7,9),tank)}, {((6,1,7),tank), ((9,1,7),tank)}),
                        **{(x,1,9): ({((x,1,7),tank)}, {((x,3,11),spout)}) for x in (6,9)},
                    },
                }.get(path.stem, {})
                self.assertEqual(pumps.keys(), expected.keys())
                for p,facing in pumps.items():
                    d = directions[facing]
                    self.assertEqual(ends(p,step(p,tuple(-v for v in d))), expected[p][0])
                    self.assertEqual(ends(p,step(p,d)), expected[p][1])
                if path.stem == 'old_engine_house':  # stripped pump, intact header and jacket
                    self.assertEqual(blocks[8,4,4]['Name'],tank)
                    self.assertEqual(ends((8,4,4),(9,4,4)), {((4,7,6),tank)})
                self.assertEqual(seen, pipes.keys())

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
        shops = {gen.SHOP+k for k in gen.SHOPS}
        self.assertEqual({r['name'] for r in cfg['structure_sets']},
                         set(gen.SPACING) | {gen.PREFIX+k for k in gen.GRIDS} | {gen.SHOP+k for k in gen.SHOP_GRIDS})
        totems = {'takesapillage:villager_totem_'+kind for kind in ('inland','mountain','shore','ocean')}
        self.assertEqual({r['name'] for r in cfg['structures'] if r.get('is_disabled') and
                          r['name'].startswith('takesapillage:villager_totem_')}, totems)
        self.assertFalse(any('villager_totem' in tag for tag in gen.TAG_ADDITIONS))
        self.assertEqual({r['name'] for r in cfg['structures'] if not r.get('is_disabled')},
                         (land | own | shops)-totems-{'minecraft:shipwreck_beached','minecraft:trail_ruins'})
        self.assertEqual({r['name'] for r in cfg['structures'] if 'whitelisted_biomes' in r}, set(gen.EXTRA))
        for key in ['structures','structure_sets']:
            self.assertEqual(len(cfg[key]),len({v['name'] for v in cfg[key]}))
        for row in cfg['structures']:
            if row.get('is_disabled'):
                continue
            self.assertIn(row['name'],land | own | shops)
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
