"""python3 scripts/loot {check,audit,build,show}; see README.md in this directory."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import structure_loot_inputs as inputs
import placements
import rewards
from audit import (archive_evidence, attach_markers, closure, items, loaded_reference_graph,
                   matched_inputs, references, source_inputs, verify_drinks)
from catalog import (ID, ROOT, SOURCE, apply, check_outputs, encode, load_owners, read,
                     render, require)


SOURCE_DIR = ROOT / SOURCE
REPORT_DIR = ROOT / 'build/loot'


def compare(expected, current, prefix=''):
    errors = []
    for key in sorted(expected.keys() | current.keys()):
        label = prefix + key
        if key not in expected or key not in current:
            errors.append('added or removed input: ' + label)
        elif isinstance(current[key], dict) and isinstance(expected[key], dict):
            errors.extend(compare(expected[key], current[key], label + '/'))
        elif expected[key] != current[key]:
            errors.append('changed input: ' + label)
    return errors


def observe(path, report):
    """Attach a separately identified runtime observation. Never compile a loaded table back into data."""
    doc = read(path)
    require(isinstance(doc, dict), f'expected loot dump object: {path}')
    tables = doc.get('tables')
    require(isinstance(tables, dict), f'expected loot tables object: {path}')
    require(doc.get('schema') == 'bc.loot.v1' and doc.get('complete') is True
            and all(type(doc.get(key)) is int and doc[key] == count for key, count in
                    [('error_count', 0), ('table_count', len(tables)), ('registered_table_count', len(tables))])
            and isinstance(doc.get('snapshot_id'), str) and bool(doc['snapshot_id']),
            f'incomplete/unsupported loot dump: {path}')
    for key, table in tables.items():
        require(ID.fullmatch(key) and isinstance(table, dict), f'invalid table {key!r} in loot dump {path}')
        pools = table.get('pools', [])
        require(isinstance(pools, list), f'expected pool list in table {key} in loot dump {path}')
        for index, pool in enumerate(pools):
            require(isinstance(pool, dict), f'invalid pool {index} in table {key} in loot dump {path}')
    known = report['tables'].keys() | report['excluded'].keys()
    discovered = {k for k, v in tables.items() if v.get('type') == 'minecraft:chest'
                  or k.split(':', 1)[-1].startswith(('chest/', 'chests/', 'structures/', 'inject/', 'injects/'))}
    observed, loaded = {}, {}
    missing = []
    for key in report['tables']:
        if key not in tables:
            missing.append(key)
            continue
        table = tables[key]
        observed[key] = inputs.fingerprint(table)
        loaded[key] = {'sha256': observed[key], 'pools': [p.get('name') for p in table.get('pools', [])],
                       'items': sorted(items(table)), 'nested': sorted(references(table)), 'document': table}
    # A loaded table can have additional event-injected pools. Keep this separate from
    # the archive index: Forge post-roll modifiers and LootJS aren't serialized here.
    graph, unknown_edges = loaded_reference_graph(tables, discovered | observed.keys())
    discovered.update(graph.keys())
    for children in graph.values():
        discovered.update(children)
    loaded_items = {}
    for key in sorted(observed):
        for item in sorted(set().union(*(items(tables.get(k)) for k in closure(key, graph)))):
            loaded_items.setdefault(item, []).append(key)
    baseline = read(SOURCE_DIR / 'loaded.lock.json')['tables']
    errors = (['unclassified loaded reference: ' + key for key in sorted(discovered - known)]
              + [f'{parent}: missing loaded nested definition {child}' for parent, child in sorted(unknown_edges)]
              + ['missing authored table in runtime: ' + key for key in missing if report['tables'][key]['document']]
              + compare(baseline, observed, 'loaded table/'))
    for key, evidence in loaded.items():
        report['tables'][key]['loaded'] = evidence
    report['loaded_by_item'] = loaded_items
    report['observation'] = {'path': str(path), 'snapshot_id': doc['snapshot_id'], 'missing': missing,
                             'unclassified': sorted(discovered - known), 'missing_references': sorted(unknown_edges),
                             'observed': len(observed),
                             'tables_sha256': inputs.fingerprint(observed)}
    print('loaded:', doc['snapshot_id'], len(observed), 'table definitions; absent:', missing)
    return errors


def attach_config_uses(tables, references_by_file):
    for file, lines in references_by_file.items():
        if not isinstance(lines, list):
            continue
        # Preserve both table tokens in e.g. entity|table and table,weight.
        # Match the whole candidate token, never an ID-shaped substring.
        tokens = {token for line in lines for token in re.findall(r'[A-Za-z0-9_.:/#-]+', line)}
        ids = {token for token in tokens if ID.fullmatch(token)}
        ids.update('minecraft:' + token for token in tokens if token.startswith(('chest/', 'chests/'))
                   and ID.fullmatch('minecraft:' + token))
        for key in sorted(ids & tables.keys()):
            tables[key]['config_uses'].append(file)


def attach_filters(report):
    known = report['by_item'].keys() | report.get('loaded_by_item', {}).keys()
    result = subprocess.run(['node', SOURCE_DIR / 'filters.js'], cwd=ROOT,
                            input=encode({'items': sorted(known), 'tables': sorted(report['tables'])}),
                            text=True, stdout=subprocess.PIPE, check=True)
    filters = report['filters'] = json.loads(result.stdout)
    index = report['filter_targets'] = {}
    exact = {}
    potion_ids = {'minecraft:' + name for name in ('potion', 'splash_potion', 'lingering_potion', 'tipped_arrow')}
    for rule in filters['table_rules']:
        scoped = {item: {'all': 'remove'} for item in rule['removed']}
        for item, conversion in rule['conversions'].items():
            scoped.setdefault(item, {})['conversion'] = conversion
        if any('bcIsDisabledPotionDelivery' in predicate for predicate in rule['predicates']):
            for item in potion_ids:
                scoped.setdefault(item, {})['stack_check'] = 'bcIsDisabledPotionDelivery'
        for table in rule['tables']:
            for item, actions in scoped.items():
                exact.setdefault(table, {}).setdefault(item, {}).update(actions)
    for scope in ('all', 'chest_context', 'overworld_chest'):
        for item in filters[scope]:
            index.setdefault(item, {})[scope] = 'remove'
    for item, rule in filters['conversions'].items():
        index.setdefault(item, {})['conversion'] = rule
    for item in sorted(potion_ids):
        index.setdefault(item, {})['stack_check'] = 'bcIsDisabledPotionDelivery'
    for item, rules in index.items():
        context = {key: value for key, value in rules.items() if key in ('chest_context', 'overworld_chest')}
        for table in set(report['by_item'].get(item, [])) | set(report.get('loaded_by_item', {}).get(item, [])):
            effective = {**context, **exact.get(table, {}).get(item, {})}
            if effective:
                report['tables'][table].setdefault('potential_filters', {})[item] = effective


def show(name):
    path = REPORT_DIR / 'report.json'
    require(path.exists(), 'run audit first to create build/loot/report.json')
    report = read(path)
    if report['errors']:
        print('Warning: this report has unresolved check failures; see report.json', file=sys.stderr)
    matches = report['tables'].get(name) or report['excluded'].get(name)
    if name in report['tables']:
        matches = dict(matches, provider_rules={k: report['providers'][k] for k in matches['contributors']},
                       hook_notes={k: report['hooks'][k]['note'] for k in matches['hooks']},
                       shared_rules={k: report['mixed_or_inverted'][k] for k in matches['external_conditions']})
    if matches is None and any(name in report.get(index, {}) for index in
                               ('by_item', 'loaded_by_item', 'prefilled_by_item', 'filter_targets')):
        matches = {'static_references': report['by_item'].get(name, []),
                   'potential_filters': report['filter_targets'].get(name, {}),
                   'prefilled': [report['prefilled'][i] for i in report['prefilled_by_item'].get(name, [])]}
        if 'loaded_by_item' in report:
            matches['loaded_definitions'] = report['loaded_by_item'].get(name, [])
    if matches is None:
        matches = [key for key, row in report['tables'].items()
                   if name in key or name in row['owner'] or name in str(row['placements'])
                   or name in str(row['placement']) or name in str(row['contributors'])
                   or name in str(row.get('possible_markers', []))]
    require(matches, f'no static reference for {name}')
    print(encode(matches))


def run(args):
    if args.command == 'show':
        require(args.name, 'show needs a table ID, item ID or search string')
        show(args.name)
        return 0
    require(not args.name, 'unexpected argument')
    require(args.command != 'check' or not (args.fetch or args.loaded), 'use audit for native inputs')
    owners, files, excluded = load_owners(SOURCE_DIR)
    forge, actions, hooks, providers = [read(SOURCE_DIR / (name + '.json'))
                                       for name in ('forge', 'actions', 'hooks', 'providers')]
    design = read(SOURCE_DIR / 'rewards.json')
    sites = read(SOURCE_DIR / 'placements.json')
    rewards.expand_variants(design, owners, files, excluded)
    placements.validate(sites, owners, design['variants'])
    templates = {placements.template_path(key) for key in sites}
    outputs = render(ROOT, owners, actions, forge, providers)
    outputs.update(rewards.projections(SOURCE_DIR, owners, design))
    fast = source_inputs(ROOT, owners, providers, outputs)
    fast['placement_rules'] = inputs.fingerprint(sites)
    fast['bindings'] = inputs.fingerprint({k: [v['kind'], v.get('native'), v.get('calls')] for k, v in owners.items()})
    fast['matched'] = matched_inputs(owners, files, providers)
    fast['excluded'] = inputs.fingerprint(excluded)
    fast['providers'] = inputs.fingerprint({k: v['targets'] for k, v in providers.items()})
    markers = read(SOURCE_DIR / 'markers.json')
    fast['hooks'] = inputs.fingerprint(hooks)
    fast['marker_rules'] = inputs.fingerprint(markers)
    fast['forge_order'] = inputs.fingerprint(forge)
    lock_path = SOURCE_DIR / 'inputs.lock.json'
    locked = read(lock_path) if lock_path.exists() else {}
    errors = compare(locked.get('source', {}), fast)
    for key, row in owners.items():
        for child in references(row.get('table', {})):
            if child not in owners or owners[child]['kind'] == 'unresolved':
                errors.append(f'{key}: unknown/unresolved nested table {child}')
    if args.command == 'check':
        placements.verify_outputs(ROOT, sites)
    if args.command in ('audit', 'build'):
        verify_drinks(ROOT, design['general'])
        details = {}
        scan = inputs.load(ROOT, fetch=args.fetch, pack_tables=False, details=details, registry=forge,
                           generated_providers=providers.keys() | templates | {rewards.RELICS},
                           template_inputs=templates)
        foreign, report, issues = archive_evidence(scan, details, owners, files, excluded, actions, hooks, providers)
        errors += issues + compare(locked.get('archives', {}), foreign)
        outputs.update(placements.compile_templates(ROOT, sites, details['template_inputs'], report))
        require(report['forge'].get('relics:relic_loot') == {'type': 'relics:relic_loot', 'conditions': []},
                'native Relics modifier changed')
        report['forge']['relics:relic_loot'] = rewards.relic_override(design, owners)
        report['forge_without_table_selector'].remove('relics:relic_loot')
        for key in design['native_relic_matches']:
            report['tables'][key]['native_relics_excluded'] = True
        for key in design['omit_workshop_injections']:
            report['tables'][key]['workshop_injections_removed'] = True
        report['unresolved_markers'] = attach_markers(report['tables'], details['markers'], markers)
        if report['unresolved_markers']:
            errors.append('unmapped loot-like placement markers: see report.json')
        attach_config_uses(report['tables'], fast['config_references'])
        if args.loaded:
            errors.extend(observe(args.loaded, report))
        attach_filters(report)
        for item in design['accessories']['power']:
            for key in set(report['by_item'].get(item, [])) | set(report.get('loaded_by_item', {}).get(item, [])):
                plan = report['tables'][key].get('reward')
                if plan and plan['role'] != 'unique' and item not in plan.get('remove', []):
                    errors.append(f'{key}: power treasure outside unique loot: {item}')
        magic = {'ars_nouveau:spell_parchment', *design['field_equipment']['magic']['implements']}
        for item in sorted(magic & report['filter_targets'].keys()):
            errors.append(f'field magic: reward has a progression filter or conversion: {item}')
        for name, choices in design['themes'].items():
            for item in choices.keys() & report['filter_targets'].keys():
                errors.append(f'{name}: new reward has a progression filter or conversion: {item}')
        report['config_references'] = fast['config_references']
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        candidate = {'source': fast, 'archives': foreign}
        (REPORT_DIR / 'inputs.lock.json').write_text(encode(candidate))
        print('source graph:', REPORT_DIR / 'report.json')
        print('routes:', dict(Counter(row['status'] for row in report['tables'].values())))
        print('unresolved:', ', '.join(k for k, row in owners.items() if row['kind'] == 'unresolved'))
    stale = check_outputs(ROOT, owners, outputs, providers)
    if args.command == 'build' and not errors and not any(s.startswith('unowned') for s in stale):
        apply(ROOT, outputs)
        stale = check_outputs(ROOT, owners, outputs, providers)
    errors.extend(stale)
    if args.command in ('audit', 'build'):
        report['errors'] = errors
        (REPORT_DIR / 'report.json').write_text(encode(report))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print(f'{args.command}: {len(owners)} owners, {len(excluded)} exclusions, {len(providers)} provider bindings, '
          f'{len(outputs) + (len(sites) if args.command == "check" else 0)} projections match. '
          'Not a gameplay or generated-site test.')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'audit', 'build', 'show'])
    parser.add_argument('name', nargs='?')
    parser.add_argument('--fetch', action='store_true', help='allow downloading missing hash-pinned inputs')
    parser.add_argument('--loaded', type=Path, help='compare against an existing complete bc.loot.v1 dump')
    try:
        sys.exit(run(parser.parse_args()))
    except (KeyError, ValueError, TypeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f'loot: {error}')
