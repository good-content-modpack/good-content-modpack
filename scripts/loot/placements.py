"""Splice verified LootTable strings and fixed barrel inventories, preserving all other NBT bytes."""
import gzip
import io
import struct

from catalog import DATA, digest, require, resource
from structure_loot_inputs import NbtReader


class LocatedString(str):
    pass


class LocatedList(list):
    pass


class LocationReader(NbtReader):
    def payload(self, kind, depth=0):
        if kind in (8, 9):
            start = self.stream.tell()
            value = (LocatedString if kind == 8 else LocatedList)(super().payload(kind, depth))
            value.span = start, self.stream.tell()
            return value
        return super().payload(kind, depth)


def template_path(key):
    mod, name = resource(key)
    return f'{mod}/structures/{name}.nbt'


def barrel_bytes(stacks):
    # The pinned barrels contain only Slot, id, Count, in that exact NBT order.
    # Check against the input bytes before splicing; never discard unknown tags.
    data = bytearray(struct.pack('>Bi', 10, len(stacks)))
    for stack in stacks:
        name = stack['id'].encode('ascii')
        data += b'\x01\x00\x04Slot' + bytes([stack['Slot']])
        data += b'\x08\x00\x02id' + struct.pack('>H', len(name)) + name
        data += b'\x01\x00\x05Count' + bytes([stack['Count'], 0])
    return bytes(data)


def patch(raw, spec, reverse=False):
    reader = LocationReader(raw)
    template = reader.root()
    require(reader.stream.tell() == len(raw), 'extra data after structure NBT')
    palettes = template.get('palettes') or [template['palette']]
    edits = {}
    for swap in spec['changes']:
        pos = swap['pos']
        hits = [block for block in template['blocks'] if block['pos'] == pos]
        require(len(hits) == 1, f'expected exactly one block at {pos}')
        block = hits[0]
        require(all(p[block['state']]['Name'] == swap['block'] for p in palettes), f'block drift at {pos}')
        tag = block.get('nbt', {})
        value = tag.get('LootTable')
        before, after = swap['from'], swap['to']
        if reverse:
            before, after = after, before
        require(not tag.get('Items') and isinstance(value, LocatedString) and value == before,
                f'wrong table or prefilled inventory at {pos}: expected {before}, found {value}')
        require(value.span not in edits, f'duplicate placement at {pos}')
        target = after.encode('ascii')
        edits[value.span] = struct.pack('>H', len(target)) + target
    for rule in spec.get('remove_barrel_seeds', []):
        pos = rule['pos']
        hits = [block for block in template['blocks'] if block['pos'] == pos]
        require(len(hits) == 1 and all(p[hits[0]['state']]['Name'] == 'minecraft:barrel' for p in palettes),
                f'expected one barrel at {pos}')
        tag = hits[0].get('nbt', {})
        items = tag.get('Items')
        require(isinstance(items, LocatedList) and 'LootTable' not in tag and items.span not in edits,
                f'expected unique prefilled barrel at {pos}')
        seeds = [{'Slot': slot, 'id': name, 'Count': count}
                 for name, stacks in rule['seeds'].items() for slot, count in stacks]
        keep = [stack for stack in items if stack['id'] not in rule['seeds']]
        full = sorted(keep + seeds, key=lambda stack: stack['Slot'])
        require(seeds and len({s['Slot'] for s in full}) == len(full), f'invalid seed slots at {pos}')
        start, end = items.span
        require(raw[start:end] == barrel_bytes(keep if reverse else full), f'barrel contents drift at {pos}')
        edits[items.span] = barrel_bytes(full if reverse else keep)
    require(edits, 'empty placement declaration')
    for (start, end), replacement in sorted(edits.items(), reverse=True):
        raw = raw[:start] + replacement + raw[end:]
    return raw


def validate(sites, owners, variants):
    targets = set()
    for key, spec in sites.items():
        template_path(key)
        require(spec['changes'] or spec.get('remove_barrel_seeds'), f'empty placement: {key}')
        for rule in spec.get('remove_barrel_seeds', []):
            require(rule['seeds'].keys() <= {'minecraft:pumpkin_seeds', 'minecraft:melon_seeds', 'minecraft:wheat_seeds'},
                    f'non-food seed removal at {key}')
        for swap in spec['changes']:
            before, after = swap['from'], swap['to']
            require(before not in variants and after in variants and owners[before]['kind'] == 'container'
                    and variants[after].get('stock_from', before) == before,
                    f'bad placement at {key}')
            targets.add(after)
    require(variants.keys() <= targets, f'unplaced variants: {variants.keys() - targets}')


def verify_outputs(root, sites):
    # A reverse splice must reconstruct the exact pinned, decompressed template. Works in offline CI.
    for key, spec in sites.items():
        data = gzip.decompress((root / DATA / template_path(key)).read_bytes())
        require(digest(patch(data, spec, reverse=True)) == spec['sha256'], f'unrelated NBT change: {key}')


def compile_templates(root, sites, sources, report):
    outputs = {}
    for key, spec in sites.items():
        path = template_path(key)
        provider, data = sources[path]
        original = gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data
        require(provider == spec['provider'] and digest(original) == spec['sha256'], f'template drift: {key}')
        projected = patch(original, spec)
        require(patch(projected, spec, reverse=True) == original, f'NBT round trip failed: {key}')
        existing = root / DATA / path
        if existing.exists():
            # The archive scan intentionally skips this output. Never clobber a
            # pack-specific structure edit just because the native input matches.
            current = gzip.decompress(existing.read_bytes())
            require(current in (original, projected), f'unreviewed existing structure override: {path}')
        out = io.BytesIO()
        with gzip.GzipFile(fileobj=out, mode='wb', mtime=0) as stream:
            stream.write(projected)
        outputs[DATA / path] = out.getvalue()
        for swap in spec['changes']:
            before = report['tables'][swap['from']]['placements']
            target = report['tables'][swap['to']]['placements']
            matches = [p for p in before if p['template'] == provider + '!data/' + path and p['pos'] == swap['pos']]
            require(len(matches) == 1, f'placement not in original graph: {key}')
            before.remove(matches[0])
            target.append(dict(matches[0], template='kubejs!data/' + path, redirected_from=swap['from']))
        for rule in spec.get('remove_barrel_seeds', []):
            matches = [(i, row) for i, row in enumerate(report['prefilled'])
                       if row['template'] == provider + '!data/' + path and row['pos'] == rule['pos']]
            require(len(matches) == 1, f'prefilled barrel not in original graph: {key}')
            index, row = matches[0]
            row['template'] = 'kubejs!data/' + path
            row['items'] = [stack for stack in row['items'] if stack['id'] not in rule['seeds']]
            for item in rule['seeds']:
                report['prefilled_by_item'][item].remove(index)
    report['placement_overrides'] = sites
    return outputs
