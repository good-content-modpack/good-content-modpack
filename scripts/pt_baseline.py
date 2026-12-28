"""Canonical exact-pair evidence. A signed promotion is the last, atomic commit point."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

from pt_inputs import key
from pt_snapshot import jar_hash


SIDES = ('client', 'server')


def validate_inventory(path, side, run):
    data = json.loads(path.read_bytes())
    if (data['schema'], data['side'], data['run']) != ('gc.pt.inventory.v1', side, run):
        raise ValueError('wrong PT inventory identity')
    if not {'minecraft', 'forge', 'recipe_exports'} <= data['mods'].keys() or not data['forge']:
        raise ValueError('missing live mod or Forge inventory')
    for row in [*data['registries'].values(), *data['forge'].values()]:
        if not isinstance(row['keys'], list) or not isinstance(row['tags'], dict):
            raise ValueError('missing registry keys or tags')
    for row in data['registries'].values():
        if set(row['keys']) != row.get('network_ids', {}).keys():
            raise ValueError('missing network IDs for recipe decoding')
    for registry in ('minecraft:item', 'minecraft:block', 'minecraft:fluid'):
        row = data['registries'][registry]
        if not row['keys'] or not row['tags']:
            raise ValueError(f'empty registry or tags: {registry}')
    if side == 'client':
        return
    recipes = data['recipes_network_base64']
    if not recipes or len(recipes) != data['recipe_count'] or not all(
            name and base64.b64decode(payload, validate=True) for name, payload in recipes.items()):
        raise ValueError('incomplete live recipe payloads')
    for surface in ('loot', 'worldgen', 'dimensions'):
        row = data[surface]
        if row['complete'] is not True or row['error_count'] != 0 or row['issues']:
            raise ValueError(f'incomplete {surface} inventory')
    loot = data['loot']
    if not loot['tables'] or not len(loot['tables']) == loot['table_count'] == loot['registered_table_count']:
        raise ValueError('missing effective loot tables')
    world = data['worldgen']
    for name in ('configured_features', 'placed_features', 'biomes', 'structures', 'biome_modifiers'):
        counts = world['registry_counts'][name]
        if not world[name] or not len(world[name]) == counts['encoded'] == counts['registered']:
            raise ValueError(f'incomplete world generation: {name}')
    dims = data['dimensions']
    if not dims['loaded_dimensions'] or len(dims['loaded_dimensions']) != dims['loaded_dimension_count']:
        raise ValueError('missing dimensions')


def configuration(pair):
    result = {}
    for side in SIDES:
        with zipfile.ZipFile(pair[side]) as archive:
            files = {f.filename: hashlib.sha256(archive.read(f)).hexdigest() for f in archive.infolist()
                     if not f.is_dir() and set(Path(f.filename).parts) & {'config', 'defaultconfigs', 'kubejs'}}
            if not files:
                raise ValueError(f'missing {side} configuration')
            result[side] = files
    return result


def promote(records, item, summary, plan, control):
    attempt = summary['attempt']
    if (summary['status'] not in ('shadow', 'qualified') or summary['failures'] or summary['identity'] != key(item)
            or summary['serial'] != item['serial'] or plan['serial'] != item['serial']
            or set(plan['order']) != set(summary['results']) or set(plan['commits']) != set(item['components'])
            or plan != records.get(f'attempts/{attempt}/plan.json')):
        raise ValueError('cannot promote incomplete qualification')
    for name, result in summary['results'].items():
        proof = records.receipt(name, key(plan['inputs'][name]))
        if (not proof or result['status'] not in ('passed', 'inherited') or
                dict(result, status='passed') != proof):
            raise ValueError(f'changed qualification proof: {name}')
    smoke = summary['results']['smoke']
    if smoke['serial'] != item['serial']:
        raise ValueError('Smoke belongs to another serial')
    proofs = smoke['proofs']
    receipt, = [Path(p) for p in proofs if Path(p).name == 'run.json']
    session = json.loads(receipt.read_text())
    if session['candidates'] != item['pair'] or session['tier'] != 'smoke' or session['status'] != 'passed':
        raise ValueError('wrong Smoke pair')
    base = Path('canonical') / attempt
    folder = records.root / base
    folder.mkdir(parents=True, exist_ok=False)
    files = {}
    for side in SIDES:
        source = receipt.parent / f'pt-{side}.json'
        target = folder / source.name
        shutil.copyfile(source, target)
        digest = jar_hash(target)
        if proofs[str(source)] != digest:
            raise ValueError('changed Smoke inventory')
        validate_inventory(target, side, session['run_id'])
        files[target.name] = digest
    manifest = {'serial': item['serial'], 'attempt': attempt, 'pair': item['pair'], 'identity': key(item),
                'commits': plan['commits'], 'components': item['components'], 'files': files,
                'configuration': configuration(item['pair']), 'summary': key(summary)}
    control.boundary('finalizing')
    records.put(base / 'manifest.json', manifest)
    records.put(f'attempts/{attempt}/summary.json', summary)
    # store() links a fully written, fsynced signed record into place. No mutable latest pointer.
    records.put(f'promotions/{attempt}.json', key(manifest))


def latest(records, history):
    path = max((records.root / 'promotions').glob('*.json'), key=lambda p: int(p.stem), default=None)
    if not path:
        return None
    attempt = path.stem
    base = Path('canonical') / attempt
    manifest = records.get(base / 'manifest.json')
    summary = records.get(f'attempts/{attempt}/summary.json')
    serial = manifest['serial']
    if (not 1 <= serial <= len(history) or manifest['identity'] != key(history[serial-1]) or
            records.get(path.relative_to(records.root)) != key(manifest) or manifest['summary'] != key(summary)
            or set(manifest['files']) != {'pt-client.json', 'pt-server.json'} or
            any(jar_hash(records.root / base / f) != sha for f, sha in manifest['files'].items())):
        raise ValueError('canonical baseline changed; restore signed evidence')
    return manifest
