"""Local PT build, qualification and resume entry point. Never issues legacy readiness markers."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from pt_candidate import build, manifest, recover, validate_files, versions
from pt_checks import ArtifactDrift, Checks, PrerequisiteError, RUNTIME, inputs_for, suites
from pt_inputs import art_profile, key, materialize, preflight, tree
from pt_graph import verification_graph
from pt_impact import gameplay_key, harness_keys, runtime_inputs
from pt_incidents import blockers, incident
from pt_plan import PACK, plan
from pt_records import Records
from pt_snapshot import freeze, jar_hash


def environment_key(pack, offline):
    java = subprocess.check_output(['java', '-version'], stderr=subprocess.STDOUT, text=True)
    solver = Path(os.getenv('GC_PT_POWERGRID', Path.home() / '.cache/good-content/pt/powergrid')) / 'libpowergridNative7.so'
    tools = {name: jar_hash(Path(path).resolve()) if (path := shutil.which(name)) else None
             for name in ('java', 'javac', 'jcmd', 'kotlin', 'python3', 'node', 'git', 'Xvfb')}
    pins = json.loads((pack / 'gradle/pt-inputs.json').read_text())
    specific = {'repo-ore_deposits': art_profile(), 'repo-powered_chunk_loaders': key([
        pins.pop('powergrid'), jar_hash(solver) if solver.is_file() and not solver.is_symlink() else None])}
    common = key({'os': platform.platform(), 'arch': platform.machine(), 'java': java,
                'tools': tools, 'python': sys.version,
                'host': platform.node(), 'cpu': os.cpu_count(), 'offline': offline,
                'pins': pins,
                'gradle_init': tree(Path.home() / '.gradle/init.d'),
                'jvm_options': [os.getenv(k) for k in ('JAVA_TOOL_OPTIONS', '_JAVA_OPTIONS', 'JDK_JAVA_OPTIONS',
                                                     'JAVA_OPTS', 'JAVA_HOME', 'BC_JAVA', 'GRADLE_OPTS', 'GRADLE_USER_HOME')]})
    return common, specific


def execute_all(records, names, fingerprints, run, policy, force, attempt, serial=None, resume=False):
    outcomes = {}
    for name in names:
        inputs = fingerprints[name]
        fingerprint = key(inputs)
        receipt = records.receipt(name, fingerprint)
        same_attempt_inputs = resume and serial is not None and receipt and receipt.get('serial') == serial
        reuse = receipt and not force and (policy['mode'] == 'validated' or same_attempt_inputs)
        if reuse:
            outcomes[name] = dict(receipt, status='inherited')
            print(f'{name}: inherited from {receipt["attempt"]}', flush=True)
            continue
        reason = 'forced' if force else ('shadow reuse candidate' if receipt else 'no valid matching evidence')
        print(f'{name}: executing ({reason})', flush=True)
        base = Path('attempts') / attempt / name
        log = records.root / base / 'execution.log'
        records.put(base / 'start.json', {'inputs': inputs, 'reason': reason})
        outcome = {'attempt': attempt, 'serial': serial, 'fingerprint': fingerprint, 'status': 'failed', 'proofs': {}}
        try:
            proofs = run(name, log)
            outcome['proofs'] = {str(file): jar_hash(file) for file in [log, *proofs]}
            outcome['status'] = 'passed'
        except (KeyboardInterrupt, ArtifactDrift) as error:
            records.put(base / 'result.json', dict(outcome, status='interrupted', reason=str(error)))
            raise
        except PrerequisiteError as error:
            outcome.update(status=error.status, reason=str(error))
            print(f'{name}: {error.status} {error}', file=sys.stderr, flush=True)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError) as error:
            outcome['reason'] = str(error)
            if name in RUNTIME:
                outcome['incident'] = incident(log)
            if receipt and not force:
                outcome['shadow_disagreement'] = receipt['attempt']
            print(f'{name}: FAILED {error}', file=sys.stderr, flush=True)
        records.put(base / 'result.json', outcome)
        outcomes[name] = outcome
    return outcomes


def qualify(records, pack, report, item, cache, options, policy):
    validate_files(item)
    if versions(pack, report, item)[PACK] != item['components'][PACK]['version']:
        raise ValueError('shipping changes require a new candidate')
    attempt = str(time.time_ns())
    commits = {n: c['commit'] for n, c in report['components'].items()}
    graph = verification_graph(pack, manifest(pack), commits, policy)
    hashes = {n: item['components'][n]['sha256'] for n in graph}
    names = suites(graph, policy)
    if len(set(names)) != len(names):
        raise ValueError('duplicate suite')
    profile = environment_key(pack, options.offline)
    common, specific = profile
    inputs = {n: inputs_for(n, graph, commits, hashes, item['pair'], [common, specific.get(n)], policy) for n in names}
    harness = harness_keys(pack, commits[PACK])
    projected = policy.get('reviewed_language_only') is True and all(row['review_matches'] for row in graph.values())
    gameplay = gameplay_key(item, graph) if projected else None
    for name in names:
        if name in RUNTIME:
            inputs[name] = runtime_inputs(name, inputs[name], item, harness, gameplay,
                                          dict(policy, reviewed_language_only=projected))
        else:
            inputs[name]['harness'] = harness['verification']
    # Every attempt owns new test output, GameTest fixtures and disposable worlds.
    work = freeze(pack, report)
    frozen = work / PACK
    if (json.loads((frozen / 'gradle/pt-policy.json').read_text()) != policy or
            environment_key(frozen, options.offline) != profile or manifest(frozen) != manifest(pack)):
        raise ValueError('verification policy, pins or manifest changed during planning')
    materialize(work, cache)
    checks = Checks(work, item, options.offline)
    records.put(f'attempts/{attempt}/plan.json', {'serial': item['serial'], 'work': str(work),
                                                 'order': names, 'graph': graph, 'inputs': inputs})
    outcomes = execute_all(records, names, inputs, checks.execute, policy, options.force_test, attempt,
                           item['serial'], resume=options.action == 'resume')
    if profile != environment_key(pack, options.offline):
        raise ValueError('verification environment changed during execution')
    validate_files(item)
    failed = [n for n, result in outcomes.items() if result['status'] not in ('passed', 'inherited')]
    reproduced = blockers(records, policy.get('resolutions', {}), outcomes, item['serial'])
    failed.extend(reproduced)
    summary = {'schema': 'gc.pt.qualification.v1', 'attempt': attempt, 'serial': item['serial'],
               'reproduced': reproduced,
               'identity': key(item), 'policy': key(policy), 'results': outcomes, 'failures': failed,
               'status': 'failed' if failed else 'shadow' if policy['mode'] == 'shadow' else 'qualified'}
    records.put(f'attempts/{attempt}/summary.json', summary)
    print(f'Attempt {attempt}: {summary["status"]}, {len(failed)} failures: {failed}')
    if failed:
        raise ValueError('qualification failed; prior evidence preserved')
    return summary


def dispatch(opts, pack, records):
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
        from pt_publish import review_inventory
        print(json.dumps(review_inventory(records, history), indent=2, sort_keys=True))
        return
    prior = history[-1] if history else None
    report = plan(pack, prior)
    planned = versions(pack, report, prior)
    policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
    if policy['schema'] != 'gc.pt.policy.v1' or policy['mode'] not in ('shadow', 'validated'):
        raise ValueError('unknown qualification policy')
    cache = Path.home() / '.cache/good-content/pt'
    print('PT', planned[PACK], 'components:', len(planned), 'policy:', policy['mode'], flush=True)
    preflight(pack, cache)
    if opts.action in ('test', 'resume'):
        if (records.root / 'pending.json').exists():
            raise ValueError('recover pending packaging before testing or publishing the previous serial')
        if not prior or (opts.serial and int(opts.serial) != prior['serial']):
            raise ValueError('select the latest packaged candidate; previous failures remain immutable')
        item = prior
    else:
        item = build(records, pack, report, cache, opts.force_build, opts.offline)
    print('Packaged serial:', item['serial'], 'workspace:', item['work'], flush=True)
    if opts.action == 'build':
        return
    # Re-evaluate the checkout against the consumed revision, not a moving working tree.
    verified = plan(pack, item)
    if any(row['commit'] != verified['components'][n]['commit'] for n, row in report['components'].items()):
        raise ValueError('source changed after planning; resume with clean sources')
    summary = qualify(records, pack, verified, item, cache, opts, policy)
    if opts.action == 'release' or (opts.action == 'resume' and policy['publication']):
        if not policy['publication'] or summary['status'] != 'qualified':
            raise ValueError('publication disabled until shadow and redistribution review pass')
        from pt_publish import publish
        publish(records, item, summary, policy)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'test', 'release', 'resume', 'recover', 'review'])
    parser.add_argument('serial', nargs='?', type=int)
    for flag in ('force-build', 'force-test', 'force-all', 'offline'):
        parser.add_argument('--' + flag, action='store_true')
    opts = parser.parse_args()
    if opts.force_all:
        opts.force_build = opts.force_test = True
    if ((opts.serial is not None and (opts.action != 'resume' or opts.serial < 1)) or
            (opts.force_build and opts.action not in ('build', 'release')) or
            (opts.force_test and opts.action in ('build', 'recover', 'review'))):
        parser.error('incompatible PT arguments')
    state = Path.home() / '.local/state/good-content/pt'
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / 'release.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        dispatch(opts, Path(__file__).resolve().parents[1], Records(state))


if __name__ == '__main__':
    try:
        main()
    except (ArtifactDrift, ValueError, OSError, KeyError, subprocess.CalledProcessError) as problem:
        sys.exit(f'PT stopped: {problem}')
