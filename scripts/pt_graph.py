"""Bind verification edges to selected Git objects, independently of production build order."""
from pathlib import Path
import re
import subprocess

from pt_plan import PACK


def verification_graph(pack, graph, commits, policy):
    by_id = {m['modId']: name for name, m in graph.items()}
    if len(by_id) != len(graph):
        raise ValueError('duplicate mod identity')
    reviews = policy['reviewed']
    unknown = set(reviews) - {'repo-' + mid for mid in by_id}
    if unknown:
        raise ValueError(f'unknown reviewed repositories: {sorted(unknown)}')
    aliases = {s: name for name, row in graph.items() for s in (name, row['artifact'], row['modId'])}
    tokens = re.compile(r'(?<![\w-])(?:' + '|'.join(re.escape(s) for s in sorted(aliases, key=len, reverse=True)) + r')(?![\w-])')
    bound = {}
    for name, row in graph.items():
        root = pack.parent / 'mod_source' / name
        # Read build declarations, test launchers and fixture descriptors from Git, not a
        # checkout another process could edit. Overestimating a dependency costs one run.
        data = subprocess.check_output(['git', '-C', str(root), 'grep', '-Ih', '-E',
            '[[:alnum:]_]', commits[name], '--', '*.gradle', '*.gradle.kts', '*.py', '*.sh',
            'src/nativeFixture/*.json', '*mods.toml'], text=True, errors='replace')
        mentioned = {aliases[m[0]] for m in tokens.finditer(data)} - {name}
        review = reviews.get('repo-' + row['modId'], {})
        providers = {by_id[mid] for mid in review.get('providers', [])}
        native = review.get('native')
        if native and (native['task'] not in ('headlessGameTest', 'runGameTestServer') or
                       native['minimum'] < 1 or native.get('profiles', 1) < 1):
            raise ValueError(f'invalid native profile: {name}')
        # The manifest is a build DAG. Verification may legitimately be cyclic (typed
        # bootstrap, fixture-only APIs); never insert these edges into compilation order.
        bound[name] = dict(row, verification=sorted(mentioned | providers),
                           review_matches=review.get('head') == commits[name],
                           full_cohort=bool(review.get('all_artifacts')))
    return bound


def dependencies(owner, graph, commits, policy):
    by_id = {m['modId']: name for name, m in graph.items()}
    selected = set()
    pending = [owner]
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        selected.add(name)
        row = graph[name]
        review = policy['reviewed'].get('repo-' + row['modId'], {})
        if row.get('review_matches') is False or row.get('full_cohort'):
            return set(graph)
        if name == owner:
            if review.get('head') != commits[name] or review.get('all_artifacts'):
                return set(graph)
            pending.extend(by_id[mid] for mid in review['providers'])
        pending.extend(row.get('dependsOn', []))
        pending.extend(row.get('verification', []))
    return selected
