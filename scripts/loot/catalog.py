"""Pack-owned exploration loot sources and projections. No Minecraft dependencies."""
from collections import defaultdict
from copy import deepcopy
import os
import tempfile
import hashlib
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path('scripts/loot')
DATA = Path('kubejs/data')
JS = Path('kubejs/server_scripts')
BEETLES = JS / 'transport/20_found_rail_beetles.js'
HOOKS = JS / 'utility/21_starter_hook_loot.js'
PNCR = JS / 'progression/82_pneumaticcraft_acquisition.js'
REGISTRY = DATA / 'forge/loot_modifiers/global_loot_modifiers.json'
ID = re.compile(r'[a-z0-9_.-]+:[a-z0-9_./-]+')


def require(test, message):
    if not test:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'duplicate JSON key: {key}')
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def encode(value):
    return json.dumps(value, indent=2, allow_nan=False) + '\n'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def resource(key):
    require(ID.fullmatch(key) and not {'', '.', '..'}.intersection(key.replace(':', '/').split('/')),
            f'invalid resource ID: {key}')
    return key.split(':', 1)


def table_path(key):
    namespace, name = resource(key)
    return DATA / namespace / 'loot_tables' / (name + '.json')


def load_owners(source):
    owners, files = {}, {}
    for path in sorted((source / 'locations').rglob('*.json')):
        for key, row in read(path).items():
            resource(key)
            require(key not in owners, f'duplicate owner for {key}: {path} and {files.get(key)}')
            require(row.keys() <= {'kind', 'native', 'table', 'delivery', 'beetle', 'hooks', 'remove', 'calls', 'placement'},
                    f'unknown authoring field in {key}')
            require(row['kind'] in {'container', 'injection', 'helper', 'unresolved', 'retained', 'failure'},
                    f'unknown role for {key}')
            require(row.get('delivery', 'override') in ('matched', 'override'), f'bad delivery for {key}')
            if row.get('delivery') == 'matched':
                require(row.get('native') and 'table' in row, f'missing matched definition: {key}')
            if 'table' in row:
                table = row['table']
                require(isinstance(table, dict) and isinstance(table.get('pools'), list), f'invalid table {key}')
                require(row['kind'] != 'unresolved' or row.get('delivery') == 'matched',
                        f'cannot replace unresolved table {key}')
                require(table['pools'] or row['kind'] == 'injection', f'empty placeholder: {key}')
            owners[key], files[key] = row, str(path.relative_to(source))
    excluded = {}
    for reason, keys in read(source / 'excluded.json').items():
        for key in keys:
            resource(key)
            require(key not in owners and key not in excluded, f'conflicting disposition: {key}')
            excluded[key] = reason
    require(owners, 'no exploration loot owners')
    for key, row in owners.items():
        require('table' in row or (row['kind'] == 'unresolved' and 'native' not in row),
                f'missing authored table: {key}')
        if row['kind'] == 'unresolved':
            require(not {'beetle', 'hooks', 'remove', 'calls'} & row.keys(), f'unresolved writer: {key}')
        for child in row.get('calls', []):
            require(child in owners and child != key, f'{key}: unknown external helper {child}')
    if (source / 'rewards.json').exists():
        from rewards import apply_design
        apply_design(source, owners)
    return owners, files, excluded


def chance(value):
    require(type(value) in (int, float) and 0 <= value <= 1, f'invalid chance: {value}')
    return str(value)


def modifier_groups(keys, indent='    '):
    # Bound the number of varargs per exact-ID registration, not one modifier per chest.
    for start in range(0, len(keys), 32):
        targets = ',\n'.join(indent + '    ' + json.dumps(k) for k in keys[start:start+32])
        yield f'{indent}event.addLootTableModifier(\n{targets}\n{indent})'


def lootjs(owners, root, actions):
    """Keep original file positions, guards, item-major registration order and independent rolls."""
    beetle = actions['starter_package']
    resource(beetle['item'])
    require(re.fullmatch(r'\{[a-zA-Z0-9_:,]+\}', beetle['nbt']), 'invalid starter package marker')
    lines = ["// Found Beetles are an early rail-work exception to manufactured machine parts.",
             '// The item marker is read once by RailBeetleItem and yields fixed, ordinary supplies.',
             'LootJS.modifiers(event => {', "    if (!Platform.isLoaded('rail_beetle')) return"]
    for key, row in sorted(owners.items()):
        if 'beetle' in row:
            lines += [f"    event.addLootTableModifier('{key}')",
                      f"        .randomChance({chance(row['beetle'])})",
                      f"        .addLoot(Item.of('{beetle['item']}', '{beetle['nbt']}'))"]
    yield BEETLES, '\n'.join(lines + ['})', ''])

    order = actions['hook_order']
    require(len(set(order)) == len(order) and all(re.fullmatch('[a-z_]+', x) for x in order), 'bad hook order')
    hooks = sorted((row['hooks']['order'], key) for key, row in owners.items() if 'hooks' in row)
    require(len({i for i, _ in hooks}) == len(hooks), 'duplicate hook registration order')
    rates, targets = [], defaultdict(list)
    for _, key in hooks:
        hook = owners[key]['hooks']
        rates.append(f"        '{key}': {chance(hook['chance'])}")
        names = hook['items']
        require(len(set(names)) == len(names) and set(names) <= set(order), f'bad hook placement {key}')
        for name in names:
            targets[name].append(key)
    entries = []
    for name in order:
        keys = targets[name]
        if not keys:
            continue
        items = ',\n'.join(f"            '{key}'" for key in keys)
        value = 'Object.keys(earlyTables)' if len(keys) == len(hooks) else f'[\n{items}\n        ]'
        entries.append(f'        {name}: {value}')
    # The six original sites keep their own selections instead of rolling twice.
    general = defaultdict(list)
    for key, row in sorted(owners.items()):
        if 'general' in row and 'hooks' not in row:
            general[row['general']['hook_chance']].append(key)
    groups = [f'{group}.randomChance({chance(rate)}).addLoot(Item.of(item).withCount(1))'
              for rate, keys in general.items() for group in modifier_groups(keys, '        ')]
    template = (root / SOURCE / 'hooks.js.in').read_text()
    template = template.replace('@general@', '\n'.join(groups))
    yield HOOKS, template.replace('@rates@', ',\n'.join(rates)).replace('@placements@', ',\n'.join(entries))

    yield PNCR, mechanic_house_projection((root / PNCR).read_text(), owners)


def mechanic_house_projection(text, owners):
    # This writer owns only the exact generated removeLoot grammar. A new
    # listener, side-effect or hand-authored line in the region is never erased.
    before, marker, tail = text.partition('// The pinned PneumaticCraft mechanic-house chest')
    lines = [marker + ' otherwise bypasses the',
             '// pressure/electronics tablet recipe with a direct Amadron Tablet loot entry.',
             'LootJS.modifiers(function (event) {']
    head = re.escape('\n'.join(lines) + '\n')
    target = rf"    event\.addLootTableModifier\('{ID.pattern}'\)\n"
    remove = rf"(?:        // [^\n]*\n)*        \.removeLoot\('{ID.pattern}'\)\n"
    require(marker and re.fullmatch(head + rf'(?:{target}(?:{remove})+)*\}}\)[ \t\n]*', marker + tail),
            'unexpected mechanic-house script boundary or generated content')
    for key, row in sorted(owners.items()):
        if row.get('remove'):
            resource(key)
            lines.append(f"    event.addLootTableModifier('{key}')")
            for item, reason in row['remove'].items():
                resource(item)
                lines.extend(f'        // {line}' for line in reason.splitlines())
                lines.append(f"        .removeLoot('{item}')")
    return before + '\n'.join(lines + ['})', ''])


def exact_tree_equal(left, right):
    if type(left) is not type(right): return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(exact_tree_equal(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(exact_tree_equal(a, b) for a, b in zip(left, right))
    return left == right


def config_projection(text, fields):
    """Own only named single-line settings, not entire third-party configs."""
    expected = deepcopy(tomllib.loads(text))
    for binding, value in fields.items():
        table, _, field = binding.partition('/')
        # Let TOML parse quoted keys and dotted section names. Every binding
        # must name a real key in the original semantic tree, not a string line.
        address = tomllib.loads(f'{table}\n{field} = 1\n')
        container = expected
        while isinstance(address, dict):
            require(len(address) == 1, f'invalid config binding {binding}')
            key, address = next(iter(address.items()))
            require(isinstance(container, dict) and key in container, f'missing declared config key {binding}')
            if isinstance(address, dict): container = container[key]
            else: container[key] = value
    section, found, result = '', set(), []
    for line in text.splitlines(keepends=True):
        if line.strip().startswith('['):
            section = line.strip()
        left, eq, right = line.partition('=')
        if eq and not left.lstrip().startswith('#'):
            key = section + '/' + left.strip()
            if key in fields:
                require(key not in found and '#' not in right, f'ambiguous config key {key}')
                found.add(key)
                line = left + '= ' + json.dumps(fields[key], allow_nan=False) + '\n'
        result.append(line)
    require(found == fields.keys(), f'missing config bindings: {fields.keys() - found}')
    projected = ''.join(result)
    require(exact_tree_equal(tomllib.loads(projected), expected), 'config projection changed data outside its declared fields')
    return projected


def provider_path(name):
    match = re.fullmatch(r'([^/]+)/(loot_modifiers|modifiers/loot_tables|mantle/loot_injectors)/(.+)\.json', name)
    require(match, f'unsupported contributor path: {name}')
    resource(match[1] + ':' + match[3])
    path = DATA / name
    require(path != REGISTRY, 'registry must be authored in forge.json')
    return path


def render(root, owners, actions, forge, providers):
    # Matched delivery is an explicit, checked no-op, not a fallback or merge. Overriding
    # an identical resource can change Forge's built-in/custom LootTableLoadEvent path.
    outputs = {table_path(k): encode(v['table']) for k, v in owners.items()
               if 'table' in v and v.get('delivery') != 'matched'}
    entries = forge['entries']
    require(forge['replace'] is True and len(entries) == len(set(entries)), 'invalid Forge registration order')
    for key in entries:
        resource(key)
    outputs[REGISTRY] = encode(forge)
    for name, binding in providers.items():
        path = provider_path(name)
        require(binding.keys() == {'targets', 'definition', 'delivery'} and binding['targets']
                and set(binding['targets']) <= owners.keys() and binding['delivery'] in ('matched', 'override'),
                f'invalid provider binding {name}')
        require(isinstance(binding['definition'], dict) and binding['definition'], f'empty provider {name}')
        if binding['delivery'] == 'override':
            outputs[path] = encode(binding['definition'])
    outputs.update(lootjs(owners, root, actions))
    for file, fields in actions['settings'].items():
        path = Path(file)
        require(path.parent in (Path('config'), Path('defaultconfigs'), Path('server-config/config-overrides'))
                and path.suffix == '.toml', f'bad settings path: {file}')
        if isinstance(fields, str):
            fields = actions['settings'][fields]
        outputs[path] = config_projection((root / path).read_text(), fields)
    return outputs


def content(value):
    return value if isinstance(value, bytes) else value.encode()


def check_outputs(root, owners, outputs, providers):
    errors = []
    for path, text in outputs.items():
        target = root / path
        if not target.is_file() or target.read_bytes() != content(text):
            errors.append(f'stale or missing generated output: {path}')
    for path in [*(table_path(key) for key in owners), *(provider_path(name) for name in providers)]:
        if path not in outputs and (root / path).exists():
            errors.append(f'unowned override on baseline: {path}')
    return errors


def apply(root, outputs):
    for path in outputs:
        require(not any((root / part).is_symlink() for part in (path, *path.parents)), f'symlink in {path}')
    for path, text in outputs.items():
        target = root / path
        if not target.exists() or target.read_bytes() != content(text):
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
                    temporary = Path(tmp.name)
                    tmp.write(content(text))
                os.chmod(temporary, 0o644)
                os.replace(temporary, target)
            except BaseException as error:
                if temporary is not None:
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError as cleanup:
                        error.add_note(f'could not remove uncommitted output {temporary}: {cleanup}')
                raise
            print('wrote', path)
