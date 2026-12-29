"""Isolated diagnostic selection and provider preparation; no RC or qualification writes."""
import json
from pathlib import Path
import re
import shutil
import subprocess

from pt_candidate import closure, manifest, MOD_INPUTS
from pt_checks import RUNTIME
from pt_inputs import materialize, tree
from pt_plan import git, PACK
from pt_snapshot import freeze, jar_hash


def previous(records, attempt=None):
    paths = [p for kind in ('attempts', 'diagnostics') for p in (records.root / kind).glob('*/plan.json')
             if p.parent.name.isdigit() and (not attempt or p.parent.name == str(attempt))]
    if not paths:
        raise ValueError('no recorded attempt to diagnose')
    path = max(paths, key=lambda p: int(p.parent.name)).relative_to(records.root)
    return path.parent, records.get(path)


def select(records, opts, graph, names, inputs, prior):
    base, plan = previous(records, opts.attempt)
    if opts.failed:
        selected = set()
        for name in plan['order']:
            path = base / name / 'result.json'
            if (records.root / path).exists() and records.get(path)['status'] not in ('passed', 'inherited'):
                selected.add(name)
    elif opts.mod or opts.closure:
        matches = [n for n, row in graph.items() if (opts.mod or opts.closure) in (n, row['modId'])]
        if len(matches) != 1:
            raise ValueError('specify an active repository or mod ID')
        owner = matches[0]
        selected = {n for n in names if owner in inputs[n].get('dependencies', {})
                    and n.startswith(('unit-', 'compile-', 'repo-'))} if opts.closure else {
            n for n in names if n in {p + graph[owner]['modId'] for p in ('repo-', 'unit-', 'compile-')}}
    else:
        selected = set(opts.suite or [])
    if not selected or not selected <= set(names):
        raise ValueError(f'choose existing suites; unmatched: {sorted(selected - set(names))}')
    if opts.tests and (len(selected) != 1 or not next(iter(selected)).startswith(('pack-unit', 'unit-'))
                       or not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[\w$]+)+', opts.tests)):
        raise ValueError('--tests requires one unit lane and a JVM class or method name')
    if opts.incident or opts.flake:
        if not (opts.incident or opts.flake).strip():
            raise ValueError('provide an infrastructure incident or investigation reason')
    else:
        if not prior:
            raise ValueError('no source baseline')
        for name in selected:
            for kind in ('diagnostics', 'attempts'):
                for later in (records.root / kind).glob(f'*/{name}/start.json'):
                    if int(later.parent.parent.name) > int(base.name):
                        raise ValueError(f'{name}: newer attempt exists; compare with it instead')
            old = plan['inputs'].get(name, {})
            if not relevant(name, old, inputs[name], prior):
                raise ValueError(f'{name}: no relevant committed fix since {base}; do not retry to green')
    return [n for n in names if n in selected], str(base)


def relevant(name, old, new, changes):
    # A failed run's provider JARs, policy flags or a new environment alone are not a fix.
    if name in (*RUNTIME, 'server-kit'):
        return bool(changes) and (old.get('distribution') != new.get('distribution') or
                                  PACK in changes and old.get('harness') != new.get('harness'))
    owners = set(new['dependencies']) | set(old.get('dependencies', {}))
    return bool(changes & owners) or (PACK in changes and old.get('harness') != new.get('harness'))


def changes_since_attempt(records, pack, commits, history, attempt):
    _, plan = previous(records, attempt)
    before = plan.get('commits') or {n: row['commit'] for n, row in history[plan['serial']-1]['components'].items()}
    changed = set()
    for name, commit in commits.items():
        if commit == before[name]:
            continue
        root = pack if name == PACK else pack.parent / 'mod_source' / name
        git(root, 'merge-base', '--is-ancestor', before[name], commit)
        files = git(root, 'diff', '--name-only', '-z', before[name], commit, '--').split('\0')
        if any(f and not f.startswith('docs/') and not f.endswith('.md') for f in files):
            changed.add(name)
    return changed


def affected(records, pack, graph, commits, policy, prior, shipping):
    """Use the same start history, dependency closure and relevance rules as retry."""
    from pt_checks import inputs_for, suites
    from pt_impact import harness_keys, suite_harness
    from pt_operator import attempts, latest_checks
    rc = attempts(records, 'attempts')
    if not rc:
        raise ValueError('no RC plan for change comparison; start with Full')
    references = latest_checks(records, 'attempts')
    for name, base in latest_checks(records, 'diagnostics').items():
        if name not in references or int(base.name) > int(references[name].name):
            references[name] = base
    harness = harness_keys(pack, commits[PACK])
    hashes = {n: prior['components'][n]['sha256'] for n in graph}
    history = list(records.history())
    plans, changes, selected, deferred = {}, {}, {}, {}
    for name in suites(graph, policy):
        base = references.get(name, rc[0])
        if base not in plans:
            plans[base] = records.get(base / 'plan.json')
            changes[base] = changes_since_attempt(records, pack, commits, history, base.name)
        old = plans[base]['inputs'].get(name, {})
        current = inputs_for(name, graph, commits, hashes, prior['pair'], None, policy)
        current['harness'] = suite_harness(name, harness)
        changed = changes[base]
        runtime = name in (*RUNTIME, 'server-kit')
        if not (runtime and shipping) and not relevant(name, old, current, changed):
            continue
        reasons = sorted(changed & (set(current['dependencies']) | set(old.get('dependencies', {}))))
        if PACK in changed and current['harness'] != old.get('harness'):
            reasons.append('pack harness')
        if runtime and (shipping or current['distribution'] != old.get('distribution')):
            reasons.append('distribution')
        # Exact-artifact tiers are never launched implicitly, especially the soaks.
        target = deferred if runtime else selected
        target[name] = {'reference': base.name, 'reasons': reasons}
    return {'selected': selected, 'explicit_runtime': deferred, 'new_candidate': shipping,
            'full_cohort': any(m.get('full_cohort') for m in graph.values())}


def provider_changes(graph, commits, item):
    changed = {n for n in graph if commits[n] != item['components'][n]['compiled_commit']}
    changed.update(n for n, row in graph.items() if row['modId'] in MOD_INPUTS['typedProviders'])
    return changed


def preview_cost(records, report, graph, commits, item):
    changed = provider_changes(graph, commits, item) if report['new_candidate'] and report['selected'] else set()
    report['provider_rebuild'] = sorted(closure(graph, changed))
    missing = set(report['selected'])
    seconds = 0
    from pt_operator import attempts
    for base in attempts(records, 'attempts'):
        if not missing:
            break
        for name in list(missing):
            path = base / name / 'result.json'
            start = records.root / base / name / 'start.json'
            if start.is_file() and (records.root / path).is_file() and records.get(path)['status'] == 'passed':
                seconds += max(0, (records.root / path).stat().st_mtime - start.stat().st_mtime)
                missing.remove(name)
    report.update(estimated_suite_s=int(seconds), unknown_duration=sorted(missing))


def providers(pack, report, item, cache, offline, register):
    # Use the ordinary source-aware dependency waves but stop BEFORE dist, PT stamping or ledger consumption.
    work = freeze(pack, report)
    register(work)
    root = work / PACK
    env = materialize(work, cache)
    graph = manifest(root)
    for name, row in graph.items():
        old = item['components'][name]
        target = root / 'mods' / row['artifact']
        shutil.copy2(old['artifact'], target)
        if jar_hash(target) != old['sha256']:
            raise ValueError(f'provider changed: {name}')
    changed = provider_changes(graph, {n: row['commit'] for n, row in report['components'].items()}, item)
    env.update(GC_PT_REBUILD=','.join(sorted(closure(graph, changed))), GC_PT_PROVIDER_ONLY='1',
               GC_PT_OFFLINE=str(int(offline)))
    subprocess.run(['./release.main.kts', '--runtime-tiers', 'none'], cwd=root, env=env, check=True)
    built = json.loads((work / 'diagnostic-providers.json').read_text())
    if built.keys() != graph.keys():
        raise ValueError('incomplete diagnostic providers')
    typed = {}
    for n, row in built.items():
        path = root / 'mods' / graph[n]['artifact']
        if (row['commit'] != report['components'][n]['commit'] or jar_hash(path) != row['sha256'] or
                (n in changed and row['mode'] != 'rebuilt')):
            raise ValueError(f'unbound diagnostic provider: {n}')
        row['artifact'] = str(path)
        if graph[n]['modId'] in MOD_INPUTS['typedProviders']:
            typed[n] = tree(work / 'mod_source' / n / 'build/classes/java/main')
    return dict(item, work=str(work), components=built, typed=typed,
                proofs={str(root / f): jar_hash(root / f) for f in ('pack.toml', 'index.toml')})
