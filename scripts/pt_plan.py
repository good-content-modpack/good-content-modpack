"""Read-only PT source and version planning. A plan is never a packaging receipt."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

PACK = 'good-content-modpack'
IMPACTS = ('none', 'marginal', 'breaking')


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).rstrip('\n')


def proposal(version, iteration, changes):
    if type(iteration) is not int or iteration < 0:
        raise ValueError('invalid playtest iteration')
    if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', version):
        raise ValueError('invalid PT version')
    x, y, z = map(int, version.split('.'))
    if x > iteration:
        raise ValueError('iteration rollback')
    impact = max((IMPACTS.index(change) for change in changes), default=0)
    if x != iteration:
        return f'{iteration}.0.0'
    if impact == 2:
        return f'{x}.{y + 1}.0'
    return f'{x}.{y}.{z + int(impact == 1)}'


def changes_since(root, base, head):
    if not re.fullmatch('[0-9a-f]{40}', base):
        raise ValueError('expected full source commit')
    git(root, 'merge-base', '--is-ancestor', base, head)
    changes = []
    for sha in git(root, 'rev-list', '--reverse', f'{base}..{head}').splitlines():
        trailers = git(root, 'show', '-s', '--format=%(trailers:key=PT-Change,valueonly)', sha).splitlines()
        if len(trailers) != 1 or trailers[0] not in IMPACTS:
            raise ValueError(f'{sha}: missing, duplicate or unknown PT-Change')
        changes.append({'commit': sha, 'impact': trailers[0], 'subject': git(root, 'show', '-s', '--format=%s', sha)})
    return changes


def inspect(root, name, iteration, previous):
    if Path(git(root, 'rev-parse', '--show-toplevel')).resolve() != root.resolve():
        raise ValueError('not a repository root')
    origin = git(root, 'remote', 'get-url', 'origin')
    if not re.fullmatch(r'(https://github\.com/|git@github\.com:)good-content-modpack/' + re.escape(name) + r'(\.git)?', origin):
        raise ValueError('unexpected origin; review repository identity')
    head = git(root, 'rev-parse', 'HEAD')
    dirty = bool(git(root, 'status', '--porcelain=v1', '--untracked-files=all', '--ignore-submodules=none'))
    changes = changes_since(root, previous['commit'], head) if previous else []
    version = previous['version'] if previous else f'{iteration}.0.0'
    proposed = proposal(version, iteration, [c['impact'] for c in changes])
    suffix = 'dirty' if dirty else 'dev' if not previous or changes else ''
    if head != git(root, 'rev-parse', 'HEAD'):
        raise ValueError('HEAD changed while inspecting sources')
    return {'commit': head, 'origin': origin, 'dirty': dirty, 'changes': changes,
            'display': f'PT {version}' + (f'+{suffix}.{head[:7]}' if suffix else ''),
            'proposed': proposed if not dirty else None,
            'license_files': git(root, 'ls-files', '--', ':(top,icase,glob)LICENSE*', ':(top,icase,glob)COPYING*').splitlines()}


def ledger_version(previous, proposed, iteration, used, promoted):
    """Before the first promotion, record breaks but stay on the preparation line."""
    prefix = f'{iteration}.0.'
    if not promoted and not proposed.startswith(prefix):
        # A minor may already have been consumed by an unqualified package.
        # Leave its receipt untouched and resume *after* the last preparation build.
        last = max((int(v.split('.')[2]) for v in used if v.startswith(prefix)), default=-1)
        proposed = prefix + str(last + 1)
    if proposed != previous:
        # The first post-promotion break must not reclaim that old minor either.
        while proposed in used:
            if not proposed.endswith('.0') or proposed == prefix + '0':
                raise ValueError(f'already consumed PT version {proposed}')
            proposed = proposal(proposed, iteration, ['breaking'])
    return proposed


def plan(pack, baseline=None, *, history=None, promoted=False):
    manifest = json.loads((pack / 'gradle/active-custom-mods.json').read_text())
    names = [PACK] + [m['repository'] for m in manifest['mods']]
    if len(set(names)) != len(names) or not all(re.fullmatch('[a-z0-9-]+', n) for n in names):
        raise ValueError('invalid or duplicate repository identity')
    iteration = json.loads((pack / 'gradle/playtest.json').read_text())['iteration']
    previous = {}
    if baseline is not None:
        previous = baseline['components']
        if baseline['schema'] != 'gc.pt.packaged.v1' or set(previous) != set(names) or not all(previous.values()):
            raise ValueError('expected complete packaged baseline; review population changes')
    components, blockers = {}, {}
    for name in names:
        repo = pack if name == PACK else pack.parent / 'mod_source' / name
        try:
            report = inspect(repo, name, iteration, previous.get(name))
            if history and not report['dirty']:
                used = {item['components'][name]['version'] for item in history}
                report['proposed'] = ledger_version(previous[name]['version'], report['proposed'], iteration, used, promoted)
            components[name] = report
            if report['dirty']:
                blockers[name] = 'dirty worktree or index'
        except (ValueError, TypeError, KeyError, OSError, subprocess.CalledProcessError) as exc:
            blockers[name] = str(exc)
    return {'schema': 'gc.pt.plan.v1', 'iteration': iteration, 'initial_preview': baseline is None,
            'components': components, 'blockers': blockers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='last packaged component versions, including failed RCs')
    parser.add_argument('--freeze', action='store_true', help='isolate clean Git sources and verified bundled JARs under ~/.tmp')
    parser.add_argument('--explain', action='store_true', help='include verification dependencies, phase order and proposed build decisions')
    parser.add_argument('--brief', action='store_true', help='show version decision, blockers and first checks')
    opts = parser.parse_args()
    pack = Path(__file__).resolve().parents[1]
    baseline = json.loads(opts.baseline.read_text()) if opts.baseline else None
    state = Path.home() / '.local/state/good-content/pt'
    records = None
    if baseline is None and any((state / name).exists() for name in ('packages', 'consumed')):
        from pt_records import Records
        records = Records(state)
        history = list(records.history())
        baseline = history[-1] if history else None
    if records:
        from pt_baseline import latest
        report = plan(pack, baseline, history=history, promoted=latest(records, history) is not None)
    else:
        report = plan(pack, baseline)
    if not report['blockers']:
        from pt_candidate import versions
        try:
            planned = versions(pack, report, baseline)
            report['versions'] = planned
            report['updates'] = [n for n, version in planned.items()
                                 if not baseline or version != baseline['components'][n]['version']]
            report['same_distribution'] = not report['updates']
            if opts.explain or opts.brief:
                from pt_candidate import contingent_versions, manifest
                from pt_checks import suites
                from pt_graph import dependencies, verification_graph
                policy = json.loads((pack / 'gradle/pt-policy.json').read_text())
                commits = {n: row['commit'] for n, row in report['components'].items()}
                source_graph = manifest(pack)
                graph = verification_graph(pack, source_graph, commits, policy)
                report['contingent_versions'] = sorted(contingent_versions(graph, report, planned, baseline))
                report['verification'] = {'mode': policy['mode'], 'order': suites(graph, policy, records), 'components': {
                    n: {'review_matches': row['review_matches'], 'build_dependencies': row.get('dependsOn', []),
                        'verification_dependencies': sorted(dependencies(n, graph, commits, policy)),
                        'build': 'initial' if not baseline else 'unchanged' if n not in report['updates'] else
                        'source' if planned[n] == report['components'][n]['proposed'] else 'provider'}
                    for n, row in graph.items()}}
                if records and not (state / 'pending.json').exists():
                    from pt_operator import workflow
                    report['workflow'] = workflow(records, baseline, source_graph, commits, report['same_distribution'],
                                                  policy['mode'], len(report['verification']['order']))
        except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as problem:
            report['blockers']['classification'] = str(problem)
    if (state / 'pending.json').exists():
        report['blockers']['pending'] = 'Recover the pending package before building'
    if opts.freeze and not report['blockers']:
        from pt_snapshot import freeze
        try:
            report['snapshot'] = str(freeze(pack, report))
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            report['blockers']['snapshot'] = str(error)
    if opts.brief:
        if report['blockers']:
            for name, why in report['blockers'].items():
                print(f'Blocked: {name}: {why}')
        else:
            order = report['verification']['order']
            decision = 'unchanged distribution' if report['same_distribution'] else 'new candidate required'
            print(f"PT {planned[PACK]} | {decision} | {len(report['updates'])} proposed version updates (upper bound)")
            print(f"{len(order)} checks | {policy['mode']} | first: {', '.join(order[:6])}")
            for line in report.get('workflow', []):
                print(line)
            if 'snapshot' in report:
                print('Snapshot:', report['snapshot'])
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if report['blockers'] else 0


if __name__ == '__main__':
    sys.exit(main())
