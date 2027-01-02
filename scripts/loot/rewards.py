"""Compile the reviewed site assignments. No inference from chest size, biome or item value."""
from collections import defaultdict
import json
import re

from catalog import DATA, JS, chance, encode, modifier_groups, read, require, resource

SUPPLEMENTS = JS / 'policy/exploration_rewards.js'
RELICS = 'relics/loot_modifiers/relic_loot.json'
ACCESSORIES = ('relics:', 'artifacts:')
GLYPH_BONUSES = {'novice_form', 'novice_glyph'}


def count(low, high):
    require(type(low) is int and type(high) is int and 1 <= low <= high <= 64,
            f'invalid stack or roll count {low}..{high}')
    return low if low == high else {'type': 'minecraft:uniform', 'min': low, 'max': high}


def make_pool(name, choices, rate, index):
    entries = []
    for item, (low, high, weight) in choices.items():
        resource(item)
        require(item != 'minecraft:air' and type(weight) is int and weight > 0, f'bad choice: {item}')
        entry = {'type': 'minecraft:item', 'name': item, 'weight': weight}
        amount = count(low, high)
        if amount != 1:
            entry['functions'] = [{'function': 'minecraft:set_count', 'count': amount}]
        entries.append(entry)
    require(entries and rate > 0, f'empty reward: {name}')
    chance(rate)
    pool = {'name': f'good_content:{name}_{index}', 'rolls': 1, 'entries': entries}
    if rate < 1:
        pool['conditions'] = [{'condition': 'minecraft:random_chance', 'chance': rate}]
    return pool


def assign(key, owner, plan, design):
    role = plan['role']
    require(role in {'unique', 'normal', 'special'} and plan.keys() <= {
        'role', 'pools', 'omit', 'rolls', 'supplement', 'preserve', 'remove', 'signature', 'stock_from'},
        f'invalid reward assignment: {key}')
    require(role != 'unique' or plan.get('signature'), f'missing discovery: {key}')
    require('stock_from' not in plan or key in design['variants'], f'only variants can borrow stock: {key}')
    table = owner['table']
    original = table['pools']
    omit = plan.get('omit', [])
    rolls = plan.get('rolls', {})
    require(isinstance(omit, list) and all(type(i) is int for i in omit) and isinstance(rolls, dict)
            and all(isinstance(i, str) and re.fullmatch('[1-9][0-9]*', i) for i in rolls),
            f'invalid pool index or roll key: {key}')
    changes = omit + [int(i) for i in rolls]
    require(len(set(changes)) == len(changes) and all(0 < i <= len(original) for i in changes),
            f'unknown or conflicting pool edit: {key}')
    preservation = plan.get('preserve', False)
    # An authored rationale is an affirmative preserve decision; arbitrary
    # truthy JSON values and blank reasons are not decisions.
    require(type(preservation) is bool or isinstance(preservation, str) and bool(preservation.strip()),
            f'expected boolean preserve or nonempty rationale: {key}')
    preserve = bool(preservation)
    new_rolls = {int(index): count(*bounds) for index, bounds in rolls.items()}
    additions = []
    powers = 0
    tiers = design['accessories']
    for index, (name, rate) in enumerate(plan.get('pools', [])):
        choices = design['themes'][name]
        power = set(choices) & set(tiers['power'])
        if power:
            require(role == 'unique' and power == choices.keys() and not powers,
                    f'power treasure requires its own unique prize roll: {key}')
            powers += 1
        for item in choices:
            if item.startswith(ACCESSORIES):
                require(item in power or item in tiers['bonus'], f'unapproved accessory: {item}')
                require(choices[item][:2] == [1, 1], f'accessory stack: {item}')
        pool = make_pool(name, choices, rate, index)
        # Raw pools run before the container budget is known and can crowd out supplies.
        if name in GLYPH_BONUSES:
            owner.setdefault('glyph_bonus', []).append(pool)
        else:
            additions.append(pool)
    has_rewards = additions or owner.get('glyph_bonus')
    require(bool(changes or has_rewards) != preserve, f'unreviewed or conflicting reward: {key}')
    for item in plan.get('remove', []):
        resource(item)
    if plan.get('supplement'):
        require(not changes and has_rewards, f'cannot rewrite raw caller: {key}')
        if additions:
            owner['supplement'] = additions
    elif additions or changes:
        owner['delivery'] = 'override'
        for index, amount in new_rolls.items():
            original[index-1]['rolls'] = amount
        table['pools'] = [p for i, p in enumerate(original, 1) if i not in omit] + additions
        require(table['pools'], f'empty result: {key}')
    owner['reward'] = plan
    if role == 'normal' and not preserve:
        owner['general'] = design['general']
    field = design.get('field_equipment')
    if field and ('general' in owner or key in field['surface_tool_roots']):
        owner['field_magic'] = {**field['magic'], 'overworld_only': 'general' not in owner}


def apply_design(source, owners):
    design = read(source / 'rewards.json')
    sites = design['locations']
    drinks = design['general']['drinks']
    require(drinks and len(set(drinks)) == len(drinks) and all(re.fullmatch('[a-z0-9_]+', d) for d in drinks),
            'invalid general drink catalogue')
    require(sites.keys() == {k for k, v in owners.items() if v['kind'] == 'container'},
            'reward assignments must cover exactly the container catalogue')
    tiers = design['accessories']
    require(tiers.keys() == {'power', 'bonus'}, 'expected two accessory tiers')
    all_ids = [x for ids in tiers.values() for x in ids]
    require(len(all_ids) == len(set(all_ids)), 'duplicate accessory classification')
    require(not set(all_ids).intersection(read(source.parents[1] / 'kubejs/config/quarantined_items.json')['items']),
            'quarantined accessory')
    require(not sites.keys() & design['variants'].keys(), 'duplicate variant owner')
    for name in design['themes']:
        require(re.fullmatch('[a-z0-9_]+', name), f'invalid theme: {name}')
    used = {name for plan in [*sites.values(), *design['variants'].values()] for name, _ in plan.get('pools', [])}
    require(used == design['themes'].keys(), f'unbound themes: {used ^ design["themes"].keys()}')
    for key, plan in sites.items():
        assign(key, owners[key], plan, design)
    # Raw nested stock includes authored pools but not root-only LootJS effects.
    # Do not re-export the prize of a borrowed table to an ordinary room.
    from audit import closure, items, references
    graph = {k: references(v.get('table')) for k, v in owners.items()}
    for key, plan in {**sites, **design['variants']}.items():
        if plan['role'] == 'unique':
            continue
        stock = plan.get('stock_from', key)
        for table in closure(stock, graph):
            if table in owners:
                leaked = items(owners[table].get('table')) & set(tiers['power'])
                require(not leaked, f'{key}: borrowed power treasure from {table}: {leaked}')


def expand_variants(design, owners, files, excluded):
    # Variants have no native/migration counterpart. They are independent table IDs, not aliases.
    for key, plan in design['variants'].items():
        resource(key)
        require(key.startswith('good_content:expeditions/') and key not in owners and key not in excluded,
                f'invalid placement variant: {key}')
        row = {'kind': 'container', 'table': {'type': 'minecraft:chest', 'random_sequence': key, 'pools': []}}
        if 'stock_from' in plan:
            base = plan['stock_from']
            require(base in design['locations'], f'unknown base stock: {base}')
            row['table']['pools'].append({'name': 'good_content:site_stock', 'rolls': 1,
                                          'entries': [{'type': 'minecraft:loot_table', 'name': base}]})
        require(plan.get('pools') and not plan.get('supplement') and not plan.get('omit') and not plan.get('rolls'),
                f'variant must own its prize directly: {key}')
        assign(key, row, plan, design)
        require(row['table']['pools'], f'no prize at {key}')
        owners[key] = row
        files[key] = 'rewards.json'


def relic_override(design, owners):
    # Native Relics is an unconditional Forge modifier. Keep it active for every other consumer.
    ids = design['native_relic_matches']
    require(ids and len(set(ids)) == len(ids) and all(owners[k]['kind'] == 'container' for k in ids),
            'invalid native Relics exclusions')
    return {'type': 'relics:relic_loot', 'conditions': [{'condition': 'minecraft:inverted', 'term': {
        'condition': 'minecraft:any_of', 'terms': [
            {'condition': 'forge:loot_table_id', 'loot_table_id': key} for key in ids]}}]}


def field_site_call(key, group, rates, sites, tools):
    require(key in sites and group in tools and len(rates) == 3, f'invalid field equipment: {key}')
    formatted = ', '.join(chance(rate) for rate in rates)
    return f"    fieldSite('{key}', {json.dumps(tools[group])}, {formatted})"


def magic_tickets(names, weights):
    # Preserve one ticket for each discovery. Extra weight changes selection, not roll count.
    require(isinstance(weights, dict) and weights.keys() <= set(names)
            and all(type(w) is int and 1 <= w <= 64 for w in weights.values()),
            'invalid field magic weights')
    return list(range(len(names))) + [i for i, name in enumerate(names)
                                    for _ in range(weights.get(name, 1) - 1)]


def field_magic(magic, general, surface):
    tools = magic['implements']
    require(tools and len(set(tools)) == len(tools), 'empty or duplicate casting implements')
    for item in tools:
        resource(item)
    spells = []
    for name, parts in magic['spells'].items():
        require(name.strip() and 2 <= len(parts) <= 10 and parts[0] in ('touch', 'projectile', 'self'),
                f'incomplete field spell: {name}')
        glyphs = ['ars_nouveau:glyph_' + part for part in parts]
        for glyph in glyphs:
            resource(glyph)
        spells.append([name, glyphs])
    require(spells, 'empty field spell list')
    implements = magic_tickets(tools, magic['implement_weights'])
    parchments = magic_tickets(magic['spells'], magic['spell_weights'])
    lines = [f"    const parchmentChance = {chance(magic['parchment_chance'])}",
             f"    const implementChance = {chance(magic['implement_chance'])}",
             f'    const fieldImplements = {json.dumps(tools)}',
             f'    const implementsPool = {implements}.map(i => fieldImplements[i]).filter(id => Item.exists(id))',
             '    const fieldSpells = [', ',\n'.join('        ' + json.dumps(s) for s in spells), '    ]',
             f'    const spellPool = {parchments}.map(i => fieldSpells[i])',
             '    function registerFieldMagic(bonus) {']
    # The same two sets as generalEquipment, once per root regardless of extra local rolls.
    for roots, overworld in ((general, 'false'), (surface, 'true')):
        lines.extend(group + f'.apply(fieldMagicRoll({overworld}, bonus))'
                     for group in modifier_groups(roots, '        '))
    return lines + ['    }', '    registerFieldMagic(false)']


def projections(source, owners, design):
    remove = defaultdict(list)
    glyphs = defaultdict(list)
    additions = []
    for key, owner in sorted(owners.items()):
        plan = owner.get('reward', {})
        if plan.get('remove'):
            remove[tuple(plan['remove'])].append(key)
        rolls, bonuses = [], []
        for name, rate in plan.get('pools', []):
            bonus = name in GLYPH_BONUSES
            if not bonus and 'supplement' not in owner:
                continue
            choices = design['themes'][name]
            total = sum(v[2] for v in choices.values())
            entries = [[item, *values] for item, values in choices.items()]
            cap = ', 27' if bonus else ''
            (bonuses if bonus else rolls).append(f'        roll(ctx, {rate}, {total}, {json.dumps(entries)}{cap})')
        if rolls:
            additions += [f"    event.addLootTableModifier('{key}').apply(ctx => {{", *rolls, '    })']
        if bonuses:
            glyphs[tuple(bonuses)].append(key)
    # The named cache/flux additions are shared by many helpers. Filter once on the final root,
    # never on the helper itself, a backpack's raw draw, or an unrelated mob/block drop.
    affixes = design['omit_workshop_injections']
    require(len(set(affixes)) == len(affixes) and all(owners[k]['kind'] == 'container' for k in affixes),
            'invalid workshop exclusions')
    group = tuple('part_affixes:' + item for item in (
        'affixed_part_cache', 'recasting_flux', 'shearing_flux', 'grafting_flux', 'ruinous_flux'))
    remove[group] = list(dict.fromkeys([*remove[group], *affixes]))
    lines = []
    for items, keys in remove.items():
        for group in modifier_groups(keys):
            lines.append(group)
            lines += [f"        .removeLoot('{item}')" for item in items]
    field = design['field_equipment']
    groups = field['tools']
    for name, tools in groups.items():
        require(tools and len(set(tools)) == len(tools), f'invalid field tool group: {name}')
        for tool in tools:
            resource(tool)
    general = design['general']
    keys = sorted(k for k, row in owners.items() if 'general' in row)
    for key, (group, *rates) in field['sites'].items():
        additions.append(field_site_call(key, group, rates, design['locations'], groups))
    # Deduplicate across professions: one general roll per tool ID, not one per appearance.
    tools = sorted({tool for group in groups.values() for tool in group})
    additions.append(f'    const fieldTools = {json.dumps(tools)}')
    surface = field['surface_tool_roots']
    require(len(set(surface)) == len(surface) and all(
        owners.get(k, {}).get('kind') == 'container' and k not in keys for k in surface),
        'invalid or duplicate surface tool root')
    if keys or surface:
        additions.extend(field_magic(field['magic'], keys, surface))
    rates = field['per_type_chance']
    require(set(rates) - {'default'} <= set(keys), 'unknown field rate override')
    registrations = defaultdict(list)
    for key in keys:
        registrations[chance(rates.get(key, rates['default']))].append(key)
    for rate, tables in registrations.items():
        additions.extend(block + f'.apply(generalEquipment({rate}))' for block in modifier_groups(tables))
    # Surface boxes outside the general stock policy get equipment, not hooks or drinks.
    additions.extend(block + f".apply(generalEquipment({chance(rates['default'])}, true))"
                     for block in modifier_groups(surface))
    # Each reference site sets the odds of one tool, not the entire profession roll.
    supplies = field['local_supplies']
    require(set(supplies) == {'rod', 'bowl'}, 'invalid local supplies')
    covered = set(keys) | set(surface)
    for kind, assignments in supplies.items():
        seen = set()
        for reference, tables in assignments.items():
            group, rate, _, _ = field['sites'][reference]
            require(tables and len(set(tables)) == len(tables) and set(tables) <= covered - seen,
                    f'invalid or duplicate local {kind} roots: {reference}')
            seen.update(tables)
            per_tool = chance(rate / len(groups[group]))
            additions.extend(block + f".apply(localSupply('{kind}', {per_tool}))"
                             for block in modifier_groups(tables))
    drinks = ',\n'.join(f"        'water_collection:{name}'" for name in general['drinks'])
    js = (source / 'rewards.js.in').read_text().replace('@assignments@', '\n'.join(lines + additions))
    js = js.replace('@hand_crank_chance@', chance(field['hand_crank_chance']))
    js = js.replace('@drinks@', drinks).replace('@drink_chance@', chance(general['drink_chance']))
    final = [group + '.apply(addDrink)' for group in modifier_groups(keys)]
    if keys or surface:
        final.append('    registerFieldMagic(true)')
    for rolls, roots in glyphs.items():
        for group in modifier_groups(roots):
            final.extend([group + '.apply(function addGlyphBonuses(ctx) {', *rolls, '    })'])
    js = js.replace('@general@', '\n'.join(final))
    return {SUPPLEMENTS: js, DATA / RELICS: encode(relic_override(design, owners))}
