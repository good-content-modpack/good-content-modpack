"""Isolated diagnostic selection and provider preparation; no RC or qualification writes."""
import json
from pathlib import Path
import re
import subprocess

from pt_candidate import manifest
from pt_providers import MOD_INPUTS, builds, decisions, remember, stage, checked_tree, verification_only, missing_typed
from pt_checks import RUNTIME
from pt_inputs import key, materialize
from pt_plan import git, PACK
from pt_snapshot import freeze, jar_hash


def _confirmation(records, base, name, failed, commits, serial):
    """Only a complete, independently finalized single-suite retry is repair evidence."""
    plan = records.get(base / 'plan.json')
    if (plan.get('source') != str(failed) or plan['order'] != [name] or plan.get('tests')
            or plan.get('flake') or plan.get('incident') or (records.root / base / 'end.json').exists()
            or not (records.root / base / 'summary.json').is_file()):
        return None
    inputs = plan['inputs'][name]
    if ((name in (*RUNTIME, 'server-kit') and plan['serial'] != serial) or
            any(plan['commits'].get(n) != commits.get(n) for n in [PACK, *inputs.get('dependencies', {})])):
        return None
    start = records.get(base / name / 'start.json')
    result = records.get(base / name / 'result.json')
    summary = records.get(base / 'summary.json')
    if (inputs['suite'] != name or result['status'] != 'passed'
            or summary['status'] != 'diagnostic-passed' or summary['failures'] or summary['unrun']
            or summary['results'] != {name: result} or summary['attempt'] != base.name
            or result['attempt'] != base.name or not summary['serial'] == result['serial'] == plan['serial']
            or start['inputs'] != inputs or result['fingerprint'] != key(inputs) or not result['proofs']
            or any(not Path(p).is_file() or Path(p).resolve() != Path(p) or jar_hash(Path(p)) != digest
                   for p, digest in result['proofs'].items())):
        return None
    return result['fingerprint']


def pending_repairs(records, commits, serial):
    """Walk real starts across both lanes. Stopping before summary cannot erase a failure."""
    from pt_operator import attempts
    from pt_control import active
    bases = attempts(records, 'attempts') + attempts(records, 'diagnostics')
    finished, recent, pending = set(), {}, {}
    for base in sorted(bases, key=lambda p: int(p.name), reverse=True):
        for start in (records.root / base).glob('*/start.json'):
            name = start.parent.name
            if name in finished:
                continue
            path = base / name / 'result.json'
            if not (records.root / path).is_file():
                lane = records.root if base.parts[0] == 'attempts' else records.root / 'diagnostics'
                if (active(lane) or {}).get('attempt') == base.name:
                    continue
                status = 'interrupted'
            else:
                status = records.get(path)['status']
            if status == 'passed' and base.parts[0] == 'diagnostics':
                recent.setdefault(name, []).append(base)
                continue
            finished.add(name)
            if status == 'passed':
                continue  # A later actual RC pass supersedes historical incidents.
            passes = recent.get(name, [])[:2]
            proofs = [_confirmation(records, b, name, base, commits, serial) for b in passes]
            if len(proofs) == 2 and proofs[0] and proofs[0] == proofs[1]:
                continue
            pending[name] = dict(failure=str(base), latest=(passes or [base])[0].name,
                                 confirmed=int(bool(proofs and proofs[0])))
    return pending


def repair_message(pending):
    return 'Repair gate: two consecutive matching isolated passes required. Only a shipping fix for an exact-artifact check can use build first.\n' + '\n'.join(
        f"  {name} {row['confirmed']}/2: ./release.main.kts retry --suite {name} --attempt {row['latest']}"
        for name, row in sorted(pending.items()))


def admit(opts, pending, shipping):
    if not pending:
        return None
    # A real runtime fix may require new bytes. Allow packaging ONLY, never a combined run.
    if (opts.action == 'build' and shipping and not opts.force_build
            and set(pending) <= {*RUNTIME, 'server-kit'}):
        return None
    if opts.action == 'retry' and opts.suite and len(opts.suite) == 1 and opts.suite[0] in pending:
        row = pending[opts.suite[0]]
        if opts.attempt is None or str(opts.attempt) in (row['latest'], Path(row['failure']).name):
            return row['failure']
    raise ValueError(repair_message(pending))


def previous(records, attempt=None):
    paths = [p for kind in ('attempts', 'diagnostics') for p in (records.root / kind).glob('*/plan.json')
             if p.parent.name.isdigit() and (not attempt or p.parent.name == str(attempt))]
    if not paths:
        raise ValueError('no recorded attempt to diagnose')
    path = max(paths, key=lambda p: int(p.parent.name)).relative_to(records.root)
    return path.parent, records.get(path)


def select(records, opts, graph, names, inputs, prior):
    repair = getattr(opts, 'repair', None)
    base, plan = previous(records, Path(repair).name if repair else opts.attempt)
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
                    if not repair and int(later.parent.parent.name) > int(base.name):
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
        files = git(root, 'diff', '--no-renames', '--name-only', '-z', before[name], commit, '--').split('\0')
        if any(f and (not f.endswith('.md') or (name != PACK and not verification_only(name, f))) for f in files):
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


def preview_cost(records, report, selection):
    report['provider_rebuild'] = builds(selection) if report['selected'] else []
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


def providers(pack, report, item, cache, offline, register, *, records=None, compiler_factory=None):
    # Use the ordinary source-aware dependency waves but stop BEFORE dist, PT stamping or ledger consumption.
    graph = manifest(pack)
    selection = decisions(records, pack, graph, report, item)
    if all(row['mode'] == 'sealed' for row in selection.values()) and not missing_typed(item):
        return item
    work = freeze(pack, report, records=records)
    register(work)
    root = work / PACK
    env = materialize(work, cache)
    compiler = stage(work, graph, selection, item, env, compiler_factory=compiler_factory)
    env.update(GC_PT_PROVIDER_ONLY='1',
               GC_PT_OFFLINE=str(int(offline)))
    subprocess.run(['./release.main.kts', '--runtime-tiers', 'none'], cwd=root, env=env, check=True)
    built = json.loads((work / 'diagnostic-providers.json').read_text())
    if built.keys() != graph.keys():
        raise ValueError('incomplete diagnostic providers')
    typed = {}
    for n, row in built.items():
        path = root / 'mods' / graph[n]['artifact']
        bound = selection[n]
        expected = 'rebuilt' if bound['mode'] == 'build' else 'reused'
        if (row['commit'] != bound['commit'] or jar_hash(path) != row['sha256'] or row['mode'] != expected or
                (expected == 'reused' and row['sha256'] != bound['sha256'])):
            raise ValueError(f'unbound diagnostic provider: {n}')
        row['artifact'] = str(path)
        if graph[n]['modId'] in MOD_INPUTS['typedProviders']:
            typed[n] = checked_tree(work / 'mod_source' / n / 'build/classes/java/main')
            if 'typed' in bound and bound['typed'] != typed[n]:
                raise ValueError(f'changed typed provider: {n}')
    if compiler:
        compiler.save_nested(env)
    for n in builds(selection):
        remember(records, work, graph[n], n, selection[n], built[n], typed)
    return dict(item, work=str(work), components=built, typed=typed,
                proofs={str(root / f): jar_hash(root / f) for f in ('pack.toml', 'index.toml')})
