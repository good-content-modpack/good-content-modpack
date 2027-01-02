"""Local PT build, qualification and resume entry point. Never issues legacy readiness markers."""
import argparse
import pt_baseline
import pt_retry
import pt_operator
import pt_storage
import pt_retention
import pt_lifecycle
import pt_workers
from pt_control import (Control, StopRun, brief, capacity, failure_excerpt, mutex, operation, recovery_commands,
                        retry_command, signal_run, status)
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from threading import Event
import time

from pt_candidate import build, manifest, recover, validate_files, versions
from pt_providers import decisions, missing_typed, payload_digest
from pt_compile import CompilerCache
from pt_checks import ArtifactDrift, Checks, PrerequisiteError, RUNTIME, inputs_for, suites
from pt_inputs import art_profile, key, materialize, preflight, tree
from pt_graph import verification_graph
from pt_impact import gameplay_key, harness_keys, runtime_inputs, suite_harness
from pt_incidents import blockers, incident
from pt_plan import PACK, plan
from pt_publish import review_inventory, publish
from pt_records import Records
from pt_snapshot import freeze, jar_hash


def environment_key(pack, offline):
    java = subprocess.check_output(['java', '-version'], stderr=subprocess.STDOUT, text=True)
    solver = Path(os.getenv('GC_PT_POWERGRID', Path.home() / '.cache/good-content/pt/powergrid')) / 'libpowergridNative7.so'
    tools = {name: jar_hash(Path(path).resolve()) if (path := shutil.which(name)) else None
             for name in ('java', 'javac', 'jcmd', 'kotlin', 'python3', 'node', 'git', 'Xvfb')}
    pins = json.loads((pack / 'gradle/pt-inputs.json').read_text())
    solver_key = key([pins.pop('powergrid'), jar_hash(solver) if solver.is_file() and not solver.is_symlink() else None])
    specific = {'repo-ore_deposits': art_profile(), 'repo-powered_chunk_loaders': solver_key,
                'repo-fission_reactors': solver_key}
    common = key({'os': platform.platform(), 'arch': platform.machine(), 'java': java,
                'tools': tools, 'python': sys.version,
                'host': platform.node(), 'cpu': os.cpu_count(), 'offline': offline,
                'pins': pins,
                'gradle_init': tree(Path.home() / '.gradle/init.d'),
                'jvm_options': [os.getenv(k) for k in ('JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS',
                                                     'JAVA_OPTS', 'JAVA_HOME', 'BC_JAVA', 'GRADLE_OPTS', 'GRADLE_USER_HOME')]})
    return common, specific


def execute_all(records, names, fingerprints, run, policy, force, attempt, serial=None, resume=False,
                *, control=None, area='attempts', baseline=None, gate=False, offline=False):
    outcomes = {}
    stopped = Event()
    workers = getattr(control, 'workers', {})

    def before(name):
        if control:
            control.boundary('checking', suite=name)
            capacity(records.root, 18 if name in RUNTIME else 12)

    def execute(name):
        inputs = fingerprints[name]
        fingerprint = key(inputs)
        # A forced execution can neither inherit nor compare against an old pass.
        # Promotion still authenticates every fresh result and rehashes its proofs.
        receipt = records.receipt(name, fingerprint) if area == 'attempts' and not force else None
        same_serial = serial is not None and receipt and receipt.get('serial') == serial
        reusable = policy['mode'] == 'validated' and not resume
        if baseline is not None:
            previous = baseline.get(name, {})
            reusable = reusable and receipt and dict(previous, status='passed') == receipt
        if gate and name == 'smoke' and not (resume and same_serial):
            reusable = False
        if receipt and not force and (reusable or (resume and same_serial)):
            outcomes[name] = dict(receipt, status='inherited')
            records.put(Path(area) / attempt / 'inherited' / (name + '.json'), outcomes[name])
            print(f'{name}: inherited from {receipt["attempt"]}', flush=True)
            return
        reason = 'forced' if force else ('shadow reuse candidate' if receipt else 'no valid matching evidence')
        print(f'{name}: executing ({reason})', flush=True)
        base = Path(area) / attempt / name
        log = records.root / base / 'execution.log'
        records.put(base / 'start.json', {'inputs': inputs, 'reason': reason})
        outcome = {'attempt': attempt, 'serial': serial, 'fingerprint': fingerprint, 'status': 'failed', 'proofs': {}}
        try:
            proofs = run(name, log)
            outcome['proofs'] = {str(file): jar_hash(file) for file in [log, *proofs]}
            outcome['status'] = 'passed'
        except (KeyboardInterrupt, ArtifactDrift) as error:
            stopped.set()
            records.put(base / 'result.json', dict(outcome, status='interrupted', reason=str(error)))
            raise
        except PrerequisiteError as error:
            stopped.set()
            outcome.update(status=error.status, reason=str(error))
            print(f'{name}: {error.status} {error}', file=sys.stderr, flush=True)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError) as error:
            stopped.set()  # Close admission before excerpts, log scans and durable receipt writes.
            outcome['reason'] = str(error)
            if name in RUNTIME:
                outcome['incident'] = incident(log)
            if receipt and not force:
                outcome['shadow_disagreement'] = receipt['attempt']
            print(f'{name}: FAILED {error}', file=sys.stderr, flush=True)
        if outcome['status'] != 'passed':
            outcome['excerpt'] = failure_excerpt(log)
        records.put(base / 'result.json', outcome)
        outcomes[name] = outcome
        if outcome['status'] != 'passed':
            for line in outcome['excerpt']:
                print(f'  {line}', file=sys.stderr)
            print('  After a relevant committed fix:', retry_command(name, attempt, offline), file=sys.stderr, flush=True)
            return False  # Stop admission. Already running peers still own their evidence.

    pt_workers.schedule(names, int(workers.get('GC_PT_WORKERS', 1)), execute, before, stopped=stopped)
    return {name: outcomes[name] for name in names if name in outcomes}


def qualify(records, pack, report, item, cache, options, policy, control, baseline):
    validate_files(item)
    diagnostic = options.action == 'retry'
    area = 'diagnostics' if diagnostic else 'attempts'
    attempt = str(time.time_ns())
    base = Path(area) / attempt
    control.boundary('preparing', serial=item['serial'], work=str(pack.parent))
    commits = {n: c['commit'] for n, c in report['components'].items()}
    graph = verification_graph(pack, manifest(pack), commits, policy)
    hashes = {n: item['components'][n]['sha256'] for n in graph}
    names = suites(graph, policy, None if diagnostic else records)
    if len(set(names)) != len(names):
        raise ValueError('duplicate suite')
    profile = environment_key(pack, options.offline)
    common, specific = profile

    def compiler_cache(frozen):
        return CompilerCache(records, common, frozen)

    inputs = {n: inputs_for(n, graph, commits, hashes, item['pair'], [common, specific.get(n)], policy) for n in names}
    harness = harness_keys(pack, commits[PACK])
    projected = policy.get('reviewed_language_only') is True and all(row['review_matches'] for row in graph.values())
    gameplay = gameplay_key(item, graph) if projected else None
    for name in names:
        if name in RUNTIME:
            inputs[name] = runtime_inputs(name, inputs[name], item, harness, gameplay,
                                          dict(policy, reviewed_language_only=projected))
        else:
            inputs[name]['harness'] = suite_harness(name, harness)
    work = pack.parent
    providers, source = item, None
    if diagnostic:
        if getattr(options, 'auto_select', False):
            selection = pt_retry.affected(records, pack, graph, commits, policy, item, options.shipping)
            source = {name: row['reference'] for name, row in selection['selected'].items()}
            names = list(source)
            if not names:
                raise ValueError('no changed non-runtime checks; no diagnostic launched')
            print(f'Executing {len(names)} affected diagnostic checks; runtime tiers excluded', flush=True)
        else:
            # A second confirmation compares against the failure, not the first green run.
            reference_id = Path(options.repair).name if options.repair else options.attempt
            changes = pt_retry.changes_since_attempt(records, pack, commits, list(records.history()), reference_id)
            names, source = pt_retry.select(records, options, graph, names, inputs, changes)
        print(f'Dev: {len(names)} checks; no packaging, PT version or RC credit. ' +
              ('Checking production inputs and signed provider cache.' if options.shipping else 'Reusing sealed providers.'), flush=True)
        if options.shipping:
            if set(names).intersection((*RUNTIME, 'server-kit')):
                raise ValueError('exact pair diagnostics require a packaged fix; build first')
            providers = pt_retry.providers(pack, report, item, cache, options.offline,
                                           lambda path: pt_retention.register(records, control, path, 'provider'),
                                           records=records, compiler_factory=compiler_cache)
            for data in inputs.values():
                for owner, row in data.get('dependencies', {}).items():
                    row[1] = providers['components'][owner]['sha256']
    # A class-tree cache miss is not authority to replace any sealed JAR or ZIP.
    if providers is item and (missing := missing_typed(item)):
        print('Reconstructing missing typed providers only:', sorted(missing), flush=True)
        restored = pt_retry.providers(pack, report, item, cache, options.offline,
                                      lambda path: pt_retention.register(records, control, path, 'provider'),
                                      records=records, compiler_factory=compiler_cache)
        if (restored['typed'] != item['typed'] or any(
                payload_digest(Path(restored['components'][n]['artifact'])) !=
                payload_digest(Path(item['components'][n]['artifact'])) for n in missing)):
            raise ArtifactDrift('reconstructed provider differs from signed package; repair required')
        providers = dict(item, typed_work=restored['work'])
    materialize(work, cache)
    checks = Checks(work, providers, options.offline, options.tests)
    checks.compiler_cache = compiler_cache(pack)
    checks.workers = getattr(control, 'workers', {})
    reference = {'launch_id': control.state['id'], 'launched': control.state['started'],
                 'serial': item['serial'], 'work': str(work), 'owned': pt_storage.identity(work),
                 'order': names, 'graph': graph, 'inputs': inputs, 'commits': commits, 'policy': key(policy),
                 'action': options.action, 'baseline': baseline and baseline['attempt'], 'source': source,
                 'providers': providers['components'], 'typed': providers['typed'], 'tests': options.tests,
                 'provider_work': providers.get('typed_work', providers['work']) if providers is not item else None,
                 'metadata': {name: jar_hash(pack / name) for name in ('index.toml', 'pack.toml')},
                 'incident': options.incident, 'flake': options.flake, 'offline': options.offline}
    records.put(base / 'plan.json', reference)
    previous = records.get(f"attempts/{baseline['attempt']}/summary.json")['results'] if baseline else {}
    try:
        control.boundary('ready', attempt=attempt, area=area)
        outcomes = execute_all(records, names, inputs, checks.execute, policy, options.force_test or diagnostic,
                               attempt, item['serial'], resume=options.action == 'resume', control=control,
                               area=area, baseline=previous, gate=True, offline=options.offline)
        control.boundary('validating', suite=None)
        if profile != environment_key(pack, options.offline):
            raise ArtifactDrift('verification environment changed during execution')
        checks.verify_providers()
        validate_files(item)
        unrun = [n for n in names if n not in outcomes]
        failed = [n for n, result in outcomes.items() if result['status'] not in ('passed', 'inherited')]
        reproduced = {} if diagnostic or unrun else blockers(records, policy.get('resolutions', {}), outcomes, item['serial'])
        failed.extend(reproduced)
        success = 'diagnostic-passed' if diagnostic else 'shadow' if policy['mode'] == 'shadow' else 'qualified'
        summary = {'schema': 'gc.pt.diagnostic.v1' if diagnostic else 'gc.pt.qualification.v1',
                   'attempt': attempt, 'serial': item['serial'], 'reproduced': reproduced, 'unrun': unrun,
                   'identity': key(item), 'policy': key(policy), 'results': outcomes, 'failures': failed,
                   'status': 'failed' if failed or unrun else success}
        if summary['status'] in ('shadow', 'qualified'):
            pt_baseline.promote(records, item, summary, reference, control)
        else:
            control.boundary('finalizing')
            records.put(base / 'summary.json', summary)
    except (Exception, KeyboardInterrupt) as exc:
        records.put(base / 'end.json', {'reason': str(exc) or 'interrupted', 'attempt': attempt})
        raise
    print(f'Attempt {attempt}: {summary["status"]}, {len(failed)} failures: {failed}; {len(unrun)} unrun', flush=True)
    try:
        with pt_retention.maintenance(records.root, owner=control):
            print('Disposable outputs reclaimed:', pt_storage.inventory(records, base, apply=True), flush=True)
    except pt_retention.StorageBusy as error:
        print(error, file=sys.stderr, flush=True)
    if failed or unrun:
        raise ValueError('checks failed; prior evidence preserved')
    return summary


def repair_admission(opts, records, report, prior):
    if not prior:
        return None
    commits = {n: row['commit'] for n, row in report['components'].items()}
    pending = pt_retry.pending_repairs(records, commits, prior['serial'])
    shipping = any(row['proposed'] != prior['components'][n]['version'] for n, row in report['components'].items())
    return pt_retry.admit(opts, pending, shipping)


def dispatch(opts, pack, records, control):
    if opts.action == 'recover':
        item = recover(records, pack)
        if item.get('rejected'):
            raise ValueError(f"consumed rejected serial {item['serial']}; rebuild required: {sorted(item['rejected'])}")
        print('Recovered packaged candidate', item['serial'])
        return
    history = list(records.history())
    if opts.action == 'review':
        if not history:
            raise ValueError('no packaged candidate to review')
        print(json.dumps(review_inventory(records, history), indent=2, sort_keys=True))
        return
    prior = history[-1] if history else None
    baseline = pt_baseline.latest(records, history)
    if opts.action == 'full':
        opts.force_build = opts.force_test = True
        print('Full qualification: explicitly rebuilding all providers and running every check.', flush=True)
    elif opts.action == 'diff' and not baseline:
        opts.force_test = True
        print('No promotion: incremental providers, every check fresh.', flush=True)
    capacity(records.root, 48 if opts.action in ('full', 'diff', 'build', 'release') else 32)
    report = plan(pack, prior, history=history, promoted=baseline is not None)
    if report['blockers']:
        raise ValueError(json.dumps(report['blockers']))
    # Recheck after acquiring ownership: a queued request may now face a new failure.
    opts.repair = repair_admission(opts, records, report, prior)
    control.boundary('freezing')
    # A standalone package has no subsequent verification checkout. Freeze once
    # in the durable location. Keep no-op builds in normal snapshot retirement.
    package_only = opts.action == 'build' and (opts.force_build or not prior or any(
        row['proposed'] != prior['components'][name]['version'] for name, row in report['components'].items()))
    if package_only:
        durable = records.root / 'candidates'
        durable.mkdir(exist_ok=True)
        pack = freeze(pack, report, durable, records=records) / PACK
    else:
        pack = freeze(pack, report, records=records) / PACK
        pt_retention.register(records, control, pack.parent, 'verification')
    planned = versions(pack, report, prior)
    opts.shipping = not prior or planned[PACK] != prior['components'][PACK]['version']
    policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
    if policy['schema'] != 'gc.pt.policy.v1' or policy['mode'] not in ('shadow', 'validated'):
        raise ValueError('unknown qualification policy')
    cache = Path.home() / '.cache/good-content/pt'
    print('PT', planned[PACK], 'components:', len(planned), 'policy:', policy['mode'], flush=True)
    preflight(pack, cache)
    if opts.action in ('test', 'resume', 'retry'):
        if opts.shipping and opts.action != 'retry':
            raise ValueError('shipping changes require a new candidate')
        if (records.root / 'pending.json').exists():
            raise ValueError('recover pending packaging before testing or publishing the previous serial')
        if not prior or (opts.serial and int(opts.serial) != prior['serial']):
            raise ValueError('select the latest packaged candidate; previous failures remain immutable')
        item = prior
    else:
        control.boundary('packaging', work=str(pack.parent), proposed=planned[PACK])
        item = build(records, pack, report, cache, opts.force_build, opts.offline,
                     workers=getattr(control, 'workers', {}), package_only=package_only,
                     compiler_factory=lambda root: CompilerCache(records, environment_key(root, opts.offline)[0], root))
        if not prior or prior['serial'] != item['serial']:
            try:
                with pt_retention.maintenance(records.root, owner=control):
                    removed = pt_retention.new_package_inputs(records, item)
                    print(f'Reclaimed {removed / 2**30:.2f} GiB of verified duplicate package dependencies', flush=True)
            except pt_retention.StorageBusy as error:
                print(error, file=sys.stderr, flush=True)
    print('Packaged serial:', item['serial'], 'workspace:', item['work'], flush=True)
    if opts.action == 'build':
        control.boundary('finalizing', serial=item['serial'])
        return
    summary = qualify(records, pack, report, item, cache, opts, policy, control, baseline)
    if opts.action == 'release' or (opts.action == 'resume' and policy['publication']):
        if not policy['publication'] or summary['status'] != 'qualified':
            raise ValueError('publication disabled until shadow and redistribution review pass')
        publish(records, item, summary, policy)


def main():
    parser = argparse.ArgumentParser(prog='./release.main.kts', description=pt_operator.WORKFLOW_HELP,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=['build', 'test', 'release', 'resume', 'recover', 'review',
                                          'diff', 'full', 'retry', 'status', 'stop', 'storage', 'failures', 'verify-changes'])
    parser.add_argument('serial', nargs='?', type=int)
    parser.add_argument('--attempt', type=int)
    parser.add_argument('--diagnostics', action='store_true')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--brief', action='store_true', help='human-readable view')
    output.add_argument('--json', action='store_true', help='structured operator view')
    parser.add_argument('--run', action='store_true', help='execute verify-changes diagnostics instead of preview')
    parser.add_argument('--apply', action='store_true', help='retire eligible PT workspaces (storage only)')
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument('--measure', action='store_true', help='measure allocated home bytes while idle')
    storage.add_argument('--resolve', metavar='LANE/ID', help='review a specific storage incident, not qualification')
    parser.add_argument('--because', help='required justification for --resolve')
    parser.add_argument('--unreproducible', action='store_true', help='record reviewed impossibility instead of a repair')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--suite', action='append')
    selection.add_argument('--mod')
    selection.add_argument('--closure')
    selection.add_argument('--failed', action='store_true')
    parser.add_argument('--tests')
    exception = parser.add_mutually_exclusive_group()
    exception.add_argument('--incident')
    exception.add_argument('--flake')
    for flag in ('force-build', 'force-test', 'force-all', 'offline'):
        parser.add_argument('--' + flag, action='store_true')
    parser.add_argument('--detach', action='store_true', help='run build, test or retry independently of this terminal')
    opts = parser.parse_args()
    if opts.detach and opts.action not in ('build', 'test', 'retry'):
        parser.error('--detach requires build, test or retry')
    if opts.action == 'stop' and (opts.attempt is None or opts.attempt <= 0):
        parser.error('stop requires --attempt ID from status --brief')
    if opts.run and opts.action != 'verify-changes':
        parser.error('--run requires verify-changes')
    if (opts.brief or opts.json) and (opts.action not in ('status', 'storage', 'failures', 'verify-changes') or opts.run):
        parser.error('output selection requires a reporting command')
    if opts.action in ('verify-changes', 'failures') and (opts.force_build or opts.force_test or opts.force_all):
        parser.error('forcing is not supported here')
    if (opts.apply or opts.measure or opts.resolve) and opts.action != 'storage':
        parser.error('storage flags require storage')
    if opts.measure and opts.apply:
        parser.error('measurement is read-only')
    if bool(opts.resolve) != bool(opts.because) or (opts.unreproducible and not opts.resolve):
        parser.error('use --resolve LANE/ID --because REASON [--unreproducible]')
    if opts.force_all:
        opts.force_build = opts.force_test = True
    if opts.action == 'retry' and not any((opts.suite, opts.mod, opts.closure, opts.failed)):
        parser.error('retry requires --suite, --failed, --mod or --closure')
    if ((opts.action != 'retry' and any((opts.suite, opts.mod, opts.closure, opts.failed, opts.tests, opts.incident, opts.flake))) or
            (opts.action not in ('retry', 'status', 'stop') and opts.attempt) or
            (opts.action not in ('status', 'stop') and opts.diagnostics)):
        parser.error('incompatible selector')
    if ((opts.serial is not None and (opts.action != 'resume' or opts.serial < 1)) or
            (opts.force_build and opts.action not in ('build', 'release')) or
            (opts.force_test and opts.action in ('build', 'recover', 'review'))):
        parser.error('incompatible PT arguments')
    state = Path.home() / '.local/state/good-content/pt'
    pack = Path(__file__).resolve().parents[1]
    if opts.action == 'stop':
        signal_run(state / 'diagnostics' if opts.diagnostics else state, 'stopped',
                   str(opts.attempt))
        return
    opts.auto_select = opts.action == 'verify-changes'
    if opts.auto_select and opts.run:
        opts.action = 'retry'
    if opts.action in ('status', 'storage', 'failures', 'verify-changes'):
        if not (state / '.receipt-key').exists():
            raise ValueError('no PT state')
        records = Records(state)
        human = opts.brief or (not opts.json and (sys.stdout.isatty() or opts.action in ('failures', 'verify-changes')))
        if opts.action == 'failures':
            rows = pt_operator.worklist(records)
            print(pt_operator.failure_text(rows) if human else json.dumps(rows, indent=2))
            return
        if opts.action == 'verify-changes':
            history = list(records.history())
            if not history or history[-1].get('rejected') or (state / 'pending.json').exists():
                raise ValueError('need an intact sealed candidate and no pending package')
            prior = history[-1]
            report = plan(pack, prior, history=history, promoted=pt_baseline.latest(records, history) is not None)
            planned = versions(pack, report, prior)
            commits = {n: row['commit'] for n, row in report['components'].items()}
            policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
            source_graph = manifest(pack)
            graph = verification_graph(pack, source_graph, commits, policy)
            result = pt_retry.affected(records, pack, graph, commits, policy, prior,
                                       planned[PACK] != prior['components'][PACK]['version'])
            selection = decisions(records, pack, source_graph, report, prior) if (result['new_candidate'] or missing_typed(prior)) else {}
            pt_retry.preview_cost(records, result, selection)
            if pending := pt_retry.pending_repairs(records, commits, prior['serial']):
                result['pending_repairs'] = pending
            print(pt_operator.change_text(result) if human else json.dumps(result, indent=2))
            return
        if opts.action == 'status':
            result = status(records, opts.attempt, diagnostics=opts.diagnostics)
            if opts.attempt is None:
                pt_operator.overview(records, pack, result, opts.diagnostics)
            if (result.get('outcome') in ('incomplete', 'failed') and result.get('same_distribution')
                    and result['serial'] == result['package']['serial'] and not opts.diagnostics and opts.attempt is None):
                policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
                if not result.get('pending_repairs') and (recovery := recovery_commands(records, result, policy)):
                    result['recovery'] = recovery
                # A failed attempt can also have matching passes. Show invalidations
                # even if recovery commands are withheld (e.g. policy changed).
                try:
                    harness = harness_keys(pack, 'HEAD')
                except (OSError, subprocess.CalledProcessError):
                    pass  # Status remains usable outside a Git checkout.
                else:
                    prior_plan = records.get(f"attempts/{result['attempt']}/plan.json")
                    result['harness_changed'] = [name for name in result['prior_passes']
                                                 if prior_plan['inputs'][name].get('harness') != suite_harness(name, harness)]
        else:
            if opts.measure or opts.resolve:
                with pt_retention.maintenance(state):
                    if (state / 'pending.json').exists() and opts.resolve:
                        raise ValueError('recover pending package before incident review')
                    result = pt_lifecycle.allocation() if opts.measure else pt_lifecycle.review(
                        records, opts.resolve, opts.because, unreproducible=opts.unreproducible, apply=opts.apply)
                print(json.dumps(result, indent=2))
                return
            result = pt_retention.sweep(records, pack, apply=opts.apply, report_unmanaged=True)
            if human or opts.json:
                summary = pt_operator.storage_summary(records, result)
                print(pt_operator.storage_text(summary, opts.apply) if human else
                      json.dumps({'summary': summary, 'workspaces': result}, indent=2))
                return
        if human and opts.action == 'status' and opts.attempt is None and not opts.diagnostics:
            print(pt_operator.dashboard(records, result))
        else:
            print(brief(result) if human else json.dumps(result, indent=2))
        return
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    packaging = opts.action in ('build', 'release', 'full', 'diff')
    cleanup = opts.action not in ('recover', 'review')
    lane = state / 'diagnostics' if opts.action == 'retry' else state
    if opts.action == 'retry' and not (state / '.receipt-key').is_file():
        raise ValueError('diagnostics require a sealed package')
    lane.mkdir(mode=0o700, exist_ok=True)
    with operation(state):
        if opts.detach:
            from pt_detach import detach
            if detach():
                return
        with mutex(state / 'init.lock'):
            records = Records(state)
        control = Control(lane, opts.action)
        with pt_operator.invocation(records, control, 'verify-changes' if opts.auto_select else opts.action):
            launch(opts, pack, records, control, packaging, cleanup)


def launch(opts, pack, records, control, packaging, cleanup):
    state = records.root
    if cleanup:
        # Refuse before retention, private cache seeding or snapshotting.
        history = list(records.history())
        prior = history[-1] if history else None
        admission = plan(pack, prior, history=history, promoted=pt_baseline.latest(records, history) is not None)
        if admission['blockers']:
            raise ValueError(json.dumps(admission['blockers']))
        repair_admission(opts, records, admission, prior)
        if packaging:
            capacity(state, 48)
            preflight(pack, Path.home() / '.cache/good-content/pt')
        pt_retention.automatic(records, pack)
    # Preserve independent evidence and workload locks inside the operation lease.
    try:
        with control.own():
            if opts.action in ('build', 'release', 'full', 'diff', 'test', 'resume'):
                control.boundary('checking storage budget')
                while True:
                    try:
                        with pt_retention.maintenance(state, owner=control):
                            usage = pt_lifecycle.allocation()
                            if not usage['review_required']:
                                control.workers = pt_workers.prepare(control, usage)
                        break
                    except pt_retention.StorageBusy:
                        time.sleep(2)
                        control.boundary('waiting for idle storage measurement')
                print('Workspace storage:', usage, flush=True)
                if usage['review_required']:
                    raise ValueError('300 GB workspace budget reached; investigate storage before continuing')
            dispatch(opts, pack, records, control)
    finally:
        if cleanup:
            pt_retention.automatic(records, pack)


if __name__ == '__main__':
    try:
        main()
    except (StopRun, ArtifactDrift, ValueError, OSError, KeyError, subprocess.CalledProcessError) as problem:
        sys.exit(f'PT stopped: {problem}')
