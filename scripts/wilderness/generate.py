"""Generate the wilderness datapack and the owned fields in Structurify. Default: check."""
import argparse
import guarded
import csv
import json
from templates import ROOT, PACK, DATA, DESIGNS, template

PREFIX = 'good_content:wilderness/'
CONFIG = ROOT / 'config/structurify.json'
INDEX = ROOT / 'docs/overworld-surface-pois.csv'


def ids(ns, names):
    return {ns + ':' + n for n in names.split()}


def mid(names):
    return ids('midgard', names)


def mc(names):
    return ids('minecraft', names)


ASPEN = mid('aspen_forest autumnal_aspen_forest sparse_aspen_forest sparse_autumnal_aspen_forest')
MAPLE = mid('maple_forest autumnal_maple_forest')
PINE = mid('boreal_forest pine_forest sparse_pine_forest')
EDGE = mid('forest_edge')
STEPPE = mid('steppe')
SCRUB = mid('xeric_shrubland')
SHORE = mid('white_shore')
BANK = mid('riverbank')
SNOW = mid('snowy_windswept_hills')
ARID = mid('arid_peaks')
JUNGLE = mid('monsoon_forest')
WOODS = ASPEN | MAPLE | PINE | EDGE
MIDGARD = WOODS | STEPPE | SCRUB | SHORE | BANK | SNOW | ARID | JUNGLE

# Use positive land lists, not is_overworld (includes deep caves and ocean).
FOREST = WOODS | JUNGLE | mc('forest flower_forest birch_forest old_growth_birch_forest dark_forest '
                              'cherry_grove taiga snowy_taiga old_growth_pine_taiga old_growth_spruce_taiga '
                              'jungle sparse_jungle bamboo_jungle windswept_forest grove wooded_badlands')
OPEN = STEPPE | SCRUB | mc('plains sunflower_plains meadow savanna savanna_plateau snowy_plains windswept_savanna')
WATER_EDGE = BANK | SHORE | mc('beach stony_shore snowy_beach swamp mangrove_swamp')
UPLAND = ARID | SNOW | mc('badlands eroded_badlands desert windswept_hills windswept_gravelly_hills snowy_slopes '
                          'stony_peaks jagged_peaks frozen_peaks ice_spikes')
LAND = FOREST | OPEN | WATER_EDGE | UPLAND
HABITAT = {
    'bivouac': LAND, 'handcart': LAND - mc('frozen_peaks jagged_peaks mangrove_swamp'),
    'blind': FOREST | OPEN | BANK | SNOW, 'fishing': WATER_EDGE,
    'supplies': LAND, 'prospector': UPLAND | OPEN | PINE | SHORE | mc('stony_shore taiga'),
    'forager': FOREST | OPEN | WATER_EDGE, 'apiary': ASPEN | MAPLE | EDGE | BANK | mc(
        'plains meadow sunflower_plains cherry_grove flower_forest forest birch_forest old_growth_birch_forest'),
    'shrine': LAND, 'cellar': LAND - mc('frozen_peaks jagged_peaks mangrove_swamp'),
    'woodcutters': FOREST | BANK, 'charcoal': FOREST | OPEN | ARID | SNOW | mc('badlands'),
}
# Three salts allow chance neighbours. One draw per grid, never one grid per design.
# Combined rate is sum(1/spacing²). These distinct periods give 3.99× the
# 20/19/22 baseline without favouring the already common supplies grid.
GRIDS = {
    'travel': (9, 2, 8325171, 'bivouac handcart blind fishing'),
    'stores': (10, 2, 8325172, 'supplies prospector forager apiary'),
    'remnants': (12, 3, 8325173, 'shrine cellar woodcutters charcoal'),
}

# Ruined workshops are authored structure templates, not extra rolls on supply grids.
# One candidate per size grid. Keep whole families habitat-specific; the last
# selection is an equal draw among the workshop plans within that family.
SHOP = 'good_content:workshops/'
SHOP_GRIDS = {  # spacing, separation, salt, additional overlap padding
    'small': (28, 7, 8325181, 1),
    'medium': (34, 10, 8325182, 1),
    'large': (64, 18, 8325183, 2),
}
COUNTRY = FOREST | OPEN | BANK
FOOTHILLS = OPEN | WOODS | BANK | SNOW | ARID | mc('taiga windswept_hills windswept_gravelly_hills wooded_badlands')
LOWLAND = COUNTRY | SHORE | mc('beach stony_shore')
SHOPS = {
    'wayside': ('small', LOWLAND, 'knappers_shelter travelling_tinkers_camp'),
    'prospecting': ('small', FOOTHILLS, 'assay_cabin'),
    'draught': ('small', OPEN | EDGE | BANK, 'horse_gin'),
    'timber': ('medium', FOREST | BANK, 'logwater_sawmill carpenter hunter_lodge draught_sawmill'),
    'craft': ('medium', COUNTRY, 'millwrights_hall ember_smithy village_smithy weaponsmith'),
    'provisions': ('medium', COUNTRY, 'granary_mill marigold_bakery honey_bottling_house horse_mill'),
    'water_trade': ('medium', LOWLAND, 'orchid_dyeworks reedbank_paper_mill bell_kiln_pottery'),
    'stone': ('medium', FOOTHILLS, 'masons_yard refractory_brickworks prospectors_assay_house'),
    'wind': ('large', LOWLAND, 'cistern_house redcap_windmill kingfisher_mill'),
    'metal': ('large', FOOTHILLS, 'old_engine_house great_smelting_works scorched_foundry'),
    'guild': ('large', COUNTRY, 'armourer master_tinker'),
}

# Add to consumer-specific tags rather than broadening climate, spawn or tree tags.
TAG_ADDITIONS = {
    'takesapillage:has_structure/villager_campsite': WOODS | STEPPE | BANK,
    'takesapillage:has_structure/pillager_campsite': WOODS | STEPPE | SCRUB,
    'takesapillage:has_structure/pillager_structure': EDGE | STEPPE,
    'takesapillage:has_structure/pillager_temple': SNOW | ARID,
    'minecraft:has_structure/igloo': SNOW,
    'minecraft:has_structure/jungle_temple': JUNGLE,
    # Towns and Towers replaces the native tags, losing Midgard's own additions.
    'minecraft:has_structure/village_plains': STEPPE,
    'minecraft:has_structure/village_taiga': mid('boreal_forest pine_forest'),
    'minecraft:has_structure/pillager_outpost': PINE | EDGE | SCRUB | SNOW,
    'forgottenruins:jungle': JUNGLE,
    'goety:has_structure/black_assembly': STEPPE | EDGE,
    'goety:has_structure/graveyard': STEPPE | EDGE,
    'goety:has_structure/royal_tribute': STEPPE | EDGE,
    'goety:has_structure/ominous_blacksmith': ARID,
    'goety:has_structure/wind_shrine': ARID | SNOW,
    'goety:has_structure/sorcerous_keep': SNOW,
    'goety:has_structure/dark_manor': SNOW,
    'goety:has_structure/blighted_shack': mid('sparse_pine_forest'),
    'ars_elemental:has_structure/starbuncle_shrine': EDGE | BANK,
}
for outpost, village, biomes in [
    ('birch_forest', 'birch_forest_romanian', ASPEN), ('forest', 'forest_ruins', MAPLE),
    ('meadow', 'meadow_swiss', EDGE), ('old_growth_taiga', 'old_growth_taiga_polish', PINE),
    ('savanna', 'savanna_plateau_ramshackled', STEPPE), ('savanna_plateau', 'wooded_badlands_tipi', SCRUB),
    ('snowy_slopes', 'snowy_slopes_inn', SNOW), ('beach', 'beach_lighthouse', SHORE),
    ('jungle', 'jungle_tribal', JUNGLE),
]:
    TAG_ADDITIONS['towns_and_towers:has_structure/pillager_outpost_'+outpost] = biomes
    TAG_ADDITIONS['towns_and_towers:has_structure/village_'+village] = biomes

# Literal vanilla IDs and shared tags: extend only this structure, retaining the default list.
EXTRA = {
    'born_in_chaos_v1:farm': STEPPE | EDGE | BANK,
    'born_in_chaos_v1:clown_caravan_plains': EDGE,
    'born_in_chaos_v1:clown_caravan_savanna': STEPPE,
    'born_in_chaos_v1:dark_tower_plain': STEPPE,
    'born_in_chaos_v1:observation_tower_plains': STEPPE,
    'born_in_chaos_v1:infernal_pumpkin': WOODS | STEPPE,
    'born_in_chaos_v1:firewell': MIDGARD - BANK - SHORE,
    'born_in_chaos_v1:grave_darktitan': STEPPE, 'born_in_chaos_v1:grave_orion': ASPEN,
    'born_in_chaos_v1:grave_derivas': PINE, 'born_in_chaos_v1:grave_somfunambulist': MAPLE | EDGE,
    'born_in_chaos_v1:grave_memesus': SNOW, 'born_in_chaos_v1:grave_tem_187': JUNGLE,
    'ars_nouveau:guardian_wilden_den': PINE,
    'ars_nouveau:hunter_wilden_den': EDGE, 'ars_nouveau:stalker_wilden_den': EDGE,
    'hexerei:baba_yaga_hut': MAPLE, 'hexerei:nature_coven': MAPLE | ASPEN,
    'hexerei:owl_post_office': MAPLE | ASPEN | EDGE,
}

# Ownership outlives the desired override. Retiring an entry in EXTRA must
# not silently keep or erase the prior whitelist, including manual edits.
WHITELIST_OWNERS = (
    ids('born_in_chaos_v1', 'farm clown_caravan_plains clown_caravan_savanna dark_tower_plain observation_tower_plains '
        'infernal_pumpkin firewell grave_darktitan grave_orion grave_derivas grave_somfunambulist grave_memesus grave_tem_187')
    | ids('ars_nouveau', 'guardian_wilden_den hunter_wilden_den stalker_wilden_den')
    | ids('hexerei', 'baba_yaga_hut nature_coven owl_post_office')
)

# Effective chunk values, not factors. Unlisted sets keep their global multiplier.
SPACING = {
    # Retain the existing trace, village and epic grids, including the shared Bastille grid.
    'minecraft:igloos': (36, 9), 'ars_elemental:starbuncle_shrine': (80, 25),
    'born_in_chaos_v1:firewell': (32, 8), 'goety:black_assembly': (32, 9),
    'minecraft:villages': (88, 32), 'towns_and_towers:towns': (104, 36),
    'hexerei:dark_coven': (88, 30), 'hexerei:nature_coven': (88, 30),
    'takesapillage:pillager_structure': (80, 24),
    # Effective Build 190 spacing and separation divided by sqrt(target rate),
    # rounded to chunks. Use measured server values, not the unscaled CSV.
    # Small civilized: 2.5×.
    'born_in_chaos_v1:farm': (28, 6), 'goety:secluded_igloo': (24, 6),
    'goety:mangrove_tower': (28, 7), 'minecraft:swamp_huts': (28, 7),
    # Medium: 2×. Do not scale the marine-shared shipwreck grid.
    'ars_nouveau:wilden_den_set': (34, 11),
    'born_in_chaos_v1:clown_caravan_plains': (119, 8),
    'born_in_chaos_v1:clown_caravan_savanna': (88, 10),
    'born_in_chaos_v1:clown_caravan_taiga': (79, 8),
    'goety:blighted_shack': (68, 23), 'goety:graveyard': (31, 8),
    'hexerei:baba_yaga_hut': (99, 94), 'hexerei:witch_hut': (28, 8),
    'hexerei:owl_post_office': (30, 10), 'iceandfire:gorgon_temple': (31, 11),
    'minecraft:desert_pyramids': (31, 8), 'minecraft:jungle_temples': (31, 8),
    'minecraft:pillager_outposts': (40, 13), 'towns_and_towers:other': (31, 16),
    'takesapillage:villager_campsites': (21, 6), 'takesapillage:pillager_campsites': (40, 10),
    # Large: 1.5×, including the predominantly large Towns and Towers outpost grid.
    'born_in_chaos_v1:dark_tower_forest': (86, 16), 'born_in_chaos_v1:dark_tower_plain': (96, 16),
    'born_in_chaos_v1:dark_tower_taiga': (86, 11),
    'born_in_chaos_v1:observation_tower_forest': (74, 13),
    'born_in_chaos_v1:observation_tower_plains': (229, 13),
    'forgottenruins:ruins_desert': (59, 15), 'forgottenruins:ruins_jungle': (65, 20),
    'goety:ominous_blacksmith': (91, 28), 'goety:royal_tribute': (137, 46),
    'goety:ruined_monastery': (46, 11), 'goety:sorcerous_keep': (69, 23),
    'goety:wind_shrine': (85, 26), 'iceandfire:mausoleum': (72, 23),
    'takesapillage:pillager_temples': (56, 16), 'towns_and_towers:towers': (56, 18),
    # Mixed 4:1 medium/large grids: target 1.9× total and (4×2):(1×1.5) = 16:3.
    'forgottenruins:ruins_mangrove_swamp': (46, 12), 'forgottenruins:ruins_swamp': (46, 12),
}
WEIGHTS = {
    'takesapillage:villager_campsites': {'villager_campsite': 1, 'villager_campsite_abandoned': 1},
    'takesapillage:pillager_campsites': {'pillager_campsite': 1, 'pillager_campsite_abandoned': 2},
    'takesapillage:pillager_structure': {'pillager_camp': 6, 'bastille': 1},
    'forgottenruins:ruins_swamp': {'swamp_ruin': 16, 'swamp_ancient_city': 3},
    'forgottenruins:ruins_mangrove_swamp': {'mangrove_ruin': 16, 'mangrove_dungeon': 3},
}


def unique_rows(rows, key, roster):
    result = {}
    for row in rows:
        name = row.get(key) if isinstance(row, dict) else None
        if not isinstance(name, str) or not name.strip() or name in result:
            raise ValueError(f'{roster}: missing or duplicate {key} {name!r}')
        result[name] = row
    return result


def settings():
    with INDEX.open() as f:
        rows = list(csv.DictReader(f))
    source = unique_rows(rows, 'structure', 'POI inventory')
    land = {name: row for name, row in source.items() if row['scope'] == 'land'}
    totems = {r['structure'] for r in rows if r['structure_set'] == 'takesapillage:villager_totems'}
    if unknown := EXTRA.keys() - land.keys():
        raise ValueError(f'unreviewed whitelist structure IDs outside land inventory: {sorted(unknown)}')
    if unknown := EXTRA.keys() - WHITELIST_OWNERS:
        raise ValueError(f'whitelist structure IDs without declared field ownership: {sorted(unknown)}')
    if unknown := SPACING.keys() - {r['structure_set'] for r in land.values()}:
        raise ValueError(f'unreviewed spacing structure-set IDs outside land inventory: {sorted(unknown)}')
    if unknown := WEIGHTS.keys() - SPACING.keys():
        raise ValueError(f'weight override has no owned spacing structure-set ID: {sorted(unknown)}')
    structures, sets = {}, {}
    flat = dict(override_global_flatness_check=True, enable_flatness_check=True,
                flatness_check_allow_non_solid_blocks=False, flatness_check_mode='MANUAL',
                flatness_check_max_height_difference=1)
    for name, row in land.items():
        pad = {'W': 0, 'C': 1, 'M': 1, 'L': 2, 'E': 4}[row['impact']]
        # Leave the marine-shared placement and archaeology alone.
        if name in totems or name in ('minecraft:shipwreck_beached', 'minecraft:trail_ruins'):
            continue
        item = dict(override_global_overlap_padding=True, overlap_padding=pad)
        if name in EXTRA:
            item['whitelisted_biomes'] = sorted(EXTRA[name])
        structures[name] = item
    for name in DESIGNS:
        structures[PREFIX+name] = dict(override_global_overlap_padding=True, overlap_padding=0, **flat)
    workshop_flat = dict(flat, flatness_check_max_height_difference=3)
    for family, (tier, _, _) in SHOPS.items():
        structures[SHOP+family] = dict(override_global_overlap_padding=True,
            overlap_padding=SHOP_GRIDS[tier][3], **workshop_flat)
    grids = {**SPACING, **{PREFIX+k: v[:2] for k,v in GRIDS.items()},
             **{SHOP+k: v[:2] for k,v in SHOP_GRIDS.items()}}
    for name, (spacing, separation) in grids.items():
        item = dict(override_global_spacing_and_separation_modifier=True, spacing=spacing, separation=separation)
        if name in WEIGHTS:
            weights = {name.split(':')[0]+':'+k: v for k,v in WEIGHTS[name].items()}
            members = {n for n, r in land.items() if r['structure_set'] == name}
            if weights.keys() != members:
                raise ValueError(f'{name}: structure-set weight membership differs: {sorted(weights.keys() ^ members)}')
            item['structure_weights'] = weights
        sets[name] = item
    if missing := EXTRA.keys() - structures.keys():
        raise ValueError(f'whitelist changes are not projected for protected structure IDs: {sorted(missing)}')
    config = json.loads(CONFIG.read_text())
    rosters = {key: unique_rows(config[key], 'name', 'Structurify ' + key) for key in ('structures', 'structure_sets')}
    stale = {name for name in WHITELIST_OWNERS - EXTRA.keys()
             if 'whitelisted_biomes' in rosters['structures'].get(name, {})}
    if stale:
        raise ValueError(f'review stale owned whitelisted_biomes for structure IDs: {sorted(stale)}')
    for key, changes in [('structures', structures), ('structure_sets', sets)]:
        current = rosters[key]
        if key == 'structures':
            for name in sorted(totems):
                current[name] = dict(name=name, is_disabled=True)
        for name, values in sorted(changes.items()):
            item = current.setdefault(name, {'name': name})
            if item.get('is_disabled', False) is not False:
                raise ValueError(f'Structurify {key}: refusing owned edit to disabled or invalid ID {name}')
            item.update(values)
        config[key] = list(current.values())
    return config


def workshops():
    seen = set()
    for family, (tier, biomes, plans) in SHOPS.items():
        key = SHOP + family
        elements = []
        for plan in plans.split():
            if plan in seen:
                raise ValueError('duplicate workshop: ' + plan)
            seen.add(plan)
            # Original NBT artwork is the source. Its bytes are pinned by the
            # loot inventory and its contents checked in test_wilderness.py.
            path = DATA/f'structures/workshops/{plan}.nbt'
            yield path, path.read_bytes()
            elements.append(dict(weight=1, element=dict(element_type='minecraft:single_pool_element',
                location=SHOP+plan, processors='minecraft:empty', projection='rigid')))
        yield DATA/f'worldgen/template_pool/workshops/{family}.json', dict(
            name=key, fallback='minecraft:empty', elements=elements)
        yield DATA/f'worldgen/structure/workshops/{family}.json', dict(type='minecraft:jigsaw',
            # Place rotor clearance after trees: a radial chassis can collect branches.
            biomes=sorted(biomes), step='top_layer_modification' if family == 'wind' else 'surface_structures',
            spawn_overrides={}, start_pool=key,
            size=1, start_height={'absolute': 0}, project_start_to_heightmap='WORLD_SURFACE_WG',
            max_distance_from_center=32, terrain_adaptation='beard_thin', use_expansion_hack=False)
    for name, (spacing, separation, salt, _) in SHOP_GRIDS.items():
        yield DATA/f'worldgen/structure_set/workshops/{name}.json', dict(
            structures=[dict(structure=SHOP+family, weight=len(plans.split()))
                        for family, (tier, _, plans) in SHOPS.items() if tier == name],
            placement=dict(type='minecraft:random_spread', salt=salt, spacing=spacing, separation=separation))


def files():
    yield PACK/'pack.mcmeta', {'pack': {'description': 'Good Content | Wilderness finds', 'pack_format': 15}}
    for tag, values in TAG_ADDITIONS.items():
        ns, path = tag.split(':')
        yield PACK/f'data/{ns}/tags/worldgen/biome/{path}.json', dict(replace=False, values=sorted(values))
    yield from guarded.files()
    for family, variants in DESIGNS.items():
        key = PREFIX + family
        elements = []
        for i, (_, *layers) in enumerate(variants, 1):
            path = f'wilderness/{family}_{i}'
            yield DATA/f'structures/{path}.nbt', template(family, layers)
        # 120 tickets: even split between the original finds and contested sites.
        neutral = [f'wilderness/{family}_{i}' for i in range(1, len(variants)+1)]
        tiers = [[f'guarded/{site}' for site in group.split()] for group in guarded.MATCHES[family]]
        for paths, tickets in zip([neutral, *tiers], (60, 36, 18, 6), strict=True):
            if tickets % len(paths):
                raise ValueError(f'Uneven variant weights for {family}')
            for path in paths:
                elements.append(dict(weight=tickets//len(paths), element=dict(element_type='minecraft:single_pool_element',
                    location=f'good_content:{path}', processors='minecraft:empty', projection='rigid')))
        yield DATA/f'worldgen/template_pool/wilderness/{family}.json', dict(name=key, fallback='minecraft:empty', elements=elements)
        yield DATA/f'worldgen/structure/wilderness/{family}.json', dict(type='minecraft:jigsaw',
            biomes=sorted(HABITAT[family]), step='surface_structures', spawn_overrides={},
            start_pool=key, size=1, start_height={'absolute': 0}, project_start_to_heightmap='WORLD_SURFACE_WG',
            max_distance_from_center=16, terrain_adaptation='beard_thin', use_expansion_hack=False)
    yield from workshops()
    for name, (spacing, separation, salt, group) in GRIDS.items():
        yield DATA/f'worldgen/structure_set/wilderness/{name}.json', dict(
            # 3×3 dropped supplies fit far more sites than the other stores on uneven ground.
            structures=[dict(structure=PREFIX+k, weight=4 if name=='stores' and k!='supplies' else 1)
                        for k in group.split()],
            placement=dict(type='minecraft:random_spread', salt=salt, spacing=spacing, separation=separation))
    yield CONFIG, settings()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    expected = dict(files())
    stale = sorted(p for p in PACK.rglob('*') if p.is_file() and p not in expected)
    if args.write and stale:
        raise SystemExit('Review stale outputs before writing: ' + str(stale))
    for path, content in expected.items():
        data = content if isinstance(content, bytes) else (json.dumps(content, indent=2)+'\n').encode()
        if path.exists() and path.read_bytes() == data:
            continue
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            stale.append(path)
    if stale:
        raise SystemExit('Review stale outputs: '+str(stale))
    print(f'{len(expected)} files; {len(DESIGNS)} neutral and {len(guarded.SITES)} guarded trace families; '
          f'{len(SHOPS)} workshop families; {sum(p.suffix == ".nbt" for p in expected)} templates')


if __name__ == '__main__':
    main()
