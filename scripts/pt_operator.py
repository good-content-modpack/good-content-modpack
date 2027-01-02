"""Read-only PT operator views. Only the invocation journal writes, never qualification credit."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import subprocess
import time

from pt_control import StopRun, active, birth, brief, failure_excerpt, retry_command, status
from pt_plan import PACK


WORKFLOW_HELP = '''PT workflow: ./release.main.kts COMMAND (see docs/releasing.md)
  plan --brief                   Read-only: compare committed sources to the latest package.
  build --detach                 Package changed inputs; no qualification or publication.
  test --force-test --detach     Fresh qualification on the sealed pair.
  retry --suite NAME --attempt ID --detach    One repair confirmation.
  status --brief                 Current owner, candidate, repair state and next action.
  stop --attempt ID              Drain the named owner (add --diagnostics for a retry).
Omit --detach for synchronous exit codes. Competing launches never replace or queue.

Advanced commands:
  failures --brief               Inspect failures and their exact retry commands.

Develop a fix first (clean commits; no dist, PT version or RC credit):
  retry --suite NAME --attempt ID   With open failures, run only one failed suite at a time.
  First failure stops new checks. Two matching full-suite diagnostic passes on the fix
  are required before packaging or qualification. Only exact-artifact fixes may build first.
  retry --mod ID | retry --closure ID   Check one mod or its verification dependents.
  verify-changes                    Preview affected checks and provider rebuilds; --run executes.
  Build changed runtime inputs or cache misses only. Retest dependents without rebuilding them.
  Verification-only edits use sealed providers. Exact-pair checks need packaged bytes.

Qualify separately:
  build                 Incremental packaging; a new package consumes versions even if tests fail.
  resume SERIAL         Same package; only matching verified passes can carry over. Not fresh.
  test --force-test     Fresh checks on sealed bytes; no mod rebuild except cache repair. Verification may compile.
  diff                  Incremental providers; without a promotion all checks run fresh.
  full                  Force every mod rebuild AND every check; not the development loop.
  status --brief        Track progress; add --diagnostics for development runs.'''


def workflow(records, prior, graph, commits, same, mode, checks, *, selection):
    """Explain work selection, not authority to run or reuse a receipt."""
    from pt_providers import builds
    from pt_retry import pending_repairs, repair_message
    lines = []
    if prior and (pending := pending_repairs(records, commits, prior['serial'])):
        lines.append(repair_message(pending))
        lines.append('After repair only:')
    if prior and not prior.get('rejected') and attempts(records, 'attempts'):
        providers = builds(selection)
        lines.append('Dev: retry --suite NAME --attempt ID or preview verify-changes | '
                     f'{len(providers)}/{len(graph)} planned provider rebuilds for non-runtime diagnostics; '
                     'no dist, PT version or RC credit.')
        if same:
            lines.append(f"Same serial {prior['serial']}: test --force-test runs all {checks} checks with {len(providers)} mod rebuilds; "
                         'resume may inherit matching verified passes only (not fresh).')
            if any(commits[n] != prior['components'][n]['commit'] for n in graph):
                lines.append('Forced reproduction requires the original packaged mod commits, not these verification revisions.')
        else:
            lines.append('Shipping changed: build incrementally before exact-pair tests. Packaging consumes versions; no resume.')
    if not any((records.root / 'promotions').glob('*.json')):
        lines.append(f'No promotion: diff uses incremental providers and {checks} fresh checks.')
    else:
        lines.append('Diff compares tests to the last promotion; builds use the latest sealed providers. ' +
                     (f'Shadow runs all {checks} checks.' if mode == 'shadow' else 'Reuse requires verified evidence.'))
    lines.append('Provider counts exclude verification compilation and temporary test JARs.')
    return lines


@contextmanager
def invocation(records, control, action):
    lane = 'diagnostics' if control.state['action'] == 'retry' else 'attempts'
    base = Path('invocations') / lane / control.state['id']
    records.put(base / 'start.json', dict(control.state, action=action))
    result = {'status': 'finished'}
    try:
        yield
    except BaseException as exc:
        result = {'status': 'stopped' if isinstance(exc, StopRun) and str(exc) == 'stopped' else 'failed',
                  'reason': str(exc)[:1000] or type(exc).__name__}
        raise
    finally:
        records.put(base / 'end.json', dict(result, finished=time.time(), phase=control.state['phase'],
                                            attempt=control.state.get('attempt'), serial=control.state.get('serial')))


def latest_launch(records, diagnostics):
    lane = 'diagnostics' if diagnostics else 'attempts'
    path = max((records.root / 'invocations' / lane).glob('*/start.json'), default=None)
    if not path:
        return None
    base = path.parent.relative_to(records.root)
    start = records.get(base / 'start.json')
    if (path.parent / 'end.json').exists():
        end = records.get(base / 'end.json')
    else:
        try:
            alive = birth(start['pid']) == start['birth']
        except (FileNotFoundError, ProcessLookupError):
            alive = False
        end = {'status': 'in progress' if alive else 'interrupted'}
    return dict(start, **end)


def attempts(records, area):
    return sorted((p.parent.relative_to(records.root) for p in (records.root / area).glob('*/plan.json')
                   if p.parent.name.isdigit()), key=lambda p: int(p.name), reverse=True)


def latest_checks(records, area):
    """Latest actual start per suite; a later interruption is not a pass."""
    found = {}
    for base in attempts(records, area):
        for start in (records.root / base).glob('*/start.json'):
            found.setdefault(start.parent.name, base)
    return found


def result_at(records, base, name):
    location = base / name
    records.get(location / 'start.json')
    if not (records.root / location / 'result.json').exists():
        lane = records.root / 'diagnostics' if base.parts[0] == 'diagnostics' else records.root
        live = active(lane)
        return {'status': 'running' if live and live.get('attempt') == base.name else 'interrupted'}
    return records.get(location / 'result.json')


def diagnostic_note(records, base, name):
    result = result_at(records, base, name)
    plan = records.get(base / 'plan.json')
    status = result['status']
    if status == 'passed':
        if plan.get('tests'):
            status = 'filtered pass'
        elif not (records.root / base / 'summary.json').is_file():
            status = 'pass before finalization'
        elif records.get(base / 'summary.json')['status'] != 'diagnostic-passed':
            status = 'pass in unsuccessful batch'
    return {'attempt': base.name, 'status': status, 'serial': plan['serial'],
            'log': str(records.root / base / name / 'execution.log')}


def worklist(records):
    """Derive history from signed records; no mutable queue or inferred fix claims."""
    diagnostics = latest_checks(records, 'diagnostics')
    rows, previous = {}, {}
    for base in attempts(records, 'attempts'):
        for start in (records.root / base).glob('*/start.json'):
            name = start.parent.name
            if name in previous:
                continue
            result = result_at(records, base, name)
            if result['status'] == 'running':
                continue
            if result['status'] == 'passed':
                previous[name] = base
                continue
            if name not in rows:
                rows[name] = {'suite': name, 'attempt': base.name, 'status': result['status'], 'occurrences': []}
            rows[name]['occurrences'].append(base.name)
    for name, base in diagnostics.items():
        if name in previous and int(previous[name].name) > int(base.name):
            continue
        if name in rows:
            if int(base.name) > int(rows[name]['attempt']):
                rows[name]['diagnostic'] = diagnostic_note(records, base, name)
        elif result_at(records, base, name)['status'] not in ('passed', 'running'):
            rows[name] = {'suite': name, 'attempt': base.name, 'status': 'diagnostic failure',
                          'occurrences': [], 'diagnostic_only': True}
    for name, row in rows.items():
        base = Path('diagnostics' if row.get('diagnostic_only') else 'attempts') / row['attempt']
        diag = row.get('diagnostic')
        latest = diagnostics[name] if diag else base
        plan = records.get(base / 'plan.json')
        source = records.get(latest / 'plan.json')
        result = result_at(records, base, name)
        log = records.root / base / name / 'execution.log'
        before = records.get(previous[name] / 'plan.json').get('commits', {}) if name in previous else {}
        commits = plan.get('commits', {})
        row.update(serial=plan['serial'], log=str(log), reason=result.get('reason') or result['status'],
                   excerpt=result.get('excerpt') or failure_excerpt(log), incident=result.get('incident'),
                   source_manifest=str(records.root / base / 'plan.json'), pack_commit=commits.get(PACK),
                   last_pass=previous[name].name if name in previous else None,
                   changed_since_pass={n: sha for n, sha in commits.items() if before.get(n) != sha} if before else None,
                   retry=retry_command(name, latest.name, source.get('offline', False)))
    return sorted(rows.values(), key=lambda row: row['suite'])


def failure_text(rows):
    lines = [f'{len(rows)} checks needing review (diagnostics never replace RC results)']
    for row in rows:
        lines.append(f"{row['suite']} | {row['status']} | serial {row['serial']} | {row['attempt']}")
        if diag := row.get('diagnostic'):
            lines.append(f"  Later diagnostic: {diag['status']} ({diag['attempt']}); RC still required")
        changes = row['changed_since_pass']
        lines.extend([f"  {row['reason']}", *('  ' + hint for hint in row['excerpt']),
                      '  Changed since pass: ' + ('unknown' if changes is None else ', '.join(changes) or 'none'),
                      f"  Log: {row['log']}", f"  Sources: {row['source_manifest']}",
                      f"  Last RC pass: {row['last_pass'] or 'unknown'}; previous failures/interruptions: {row['occurrences'][1:]}",
                      '  After a relevant committed fix: ' + row['retry']])
    return '\n'.join(lines)


def change_text(report):
    selected = report['selected']
    lines = [f"Dev: {len(selected)} affected diagnostics | no dist, PT version or RC credit",
             'Shipping changed: package before exact-pair checks.' if report['new_candidate'] else
             'Unchanged distribution: use sealed providers; no packaging needed.']
    lines.append(f"{len(report['provider_rebuild'])} provider rebuilds | ~{report['estimated_suite_s']/60:.0f} min of checks "
                 f"excluding preparation and {len(report['unknown_duration'])} unknown durations")
    if report['full_cohort']:
        lines.append('Conservative selection: full-cohort dependencies present; unrelated checks may be included.')
    for kind in ('pack', 'recipes', 'unit', 'compile', 'repo', 'city'):
        names = [n for n in selected if n.split('-')[0] == kind]
        if names:
            lines.append(f"{kind} ({len(names)}): " + ', '.join(names[:5]) + (' …' if len(names) > 5 else ''))
    if report['explicit_runtime']:
        lines.append('Separate exact-artifact checks: ' + ', '.join(report['explicit_runtime']))
    if report.get('pending_repairs'):
        from pt_retry import repair_message
        lines.append('Broad --run blocked. ' + repair_message(report['pending_repairs']))
    else:
        lines.append('Preview only. --json lists reasons; --run recomputes selection. Narrow scope: retry --suite NAME --attempt ID.')
    return '\n'.join(lines)


def overview(records, pack, result, diagnostics):
    from pt_candidate import versions
    from pt_plan import plan
    latest = latest_launch(records, diagnostics)
    if latest:
        result['launch'] = latest
    if result['active']:
        return
    if latest and latest['status'] == 'in progress':
        result['starting_or_cleaning'] = latest
        return
    if result.get('attempt'):
        area = 'diagnostics' if diagnostics else 'attempts'
        base = Path(area) / result['attempt']
        signed = records.get(base / 'plan.json')
        plan_stamp = (records.root / base / 'plan.json').stat().st_mtime
        if 'launched' in signed:
            result['preparation_s'] = max(0, int(plan_stamp - signed['launched']))
        elif signed.get('work'):
            for marker in sorted((records.root / 'workspaces').glob('*/verification.json'), reverse=True):
                owner = records.get(marker.relative_to(records.root))
                if owner['work'] == signed['work'] and owner['id'].isdigit():
                    result['preparation_s'] = max(0, int(plan_stamp - int(owner['id']) / 1e9))
                    result['elapsed_s'] += result['preparation_s']
                    break
        if 'preparation_s' in result:
            result['testing_s'] = max(0, result['elapsed_s'] - result['preparation_s'])
    if diagnostics:
        return
    result['diagnostic_launch'] = latest_launch(records, True)
    if not result.get('diagnostic') and (result['diagnostic_launch'] or {}).get('status') == 'in progress':
        result['starting_or_cleaning'] = result['diagnostic_launch']
        return
    recent = attempts(records, 'diagnostics')
    if recent:
        base = recent[0]
        summary = base / 'summary.json'
        result['latest_diagnostic'] = {'attempt': base.name, 'status': records.get(summary)['status']
                                       if (records.root / summary).is_file() else 'incomplete'}
    for rows in result.get('failures', {}).values():
        for row in rows:
            name = row['suite']
            for base in recent:
                if int(base.name) <= int(result['attempt']):
                    break
                if (records.root / base / name / 'start.json').exists():
                    row['diagnostic'] = diagnostic_note(records, base, name)
                    break
    if result.get('diagnostic'):
        result['next_action'] = 'Follow active diagnostics: status --diagnostics --brief'
        return
    if (records.root / 'pending.json').exists():
        result['next_action'] = 'Inspect pending packaging before recovery; do not launch another build'
        return
    history = list(records.history())
    prior = history[-1] if history else None
    if prior:
        result['package'] = {'serial': prior['serial'], 'version': prior['components'][PACK]['version'],
                             'build': prior.get('build'), 'rejected': bool(prior.get('rejected'))}
    try:
        from pt_baseline import latest
        report = plan(pack, prior, history=history, promoted=latest(records, history) is not None)
        if report['blockers']:
            result['blockers'] = report['blockers']
            result['next_action'] = 'Resolve source blockers: plan --brief'
            return
        proposed = versions(pack, report, prior)[PACK]
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        result['next_action'] = f'Inspect source plan: {error}'
        return
    result['proposed'] = proposed
    result['same_distribution'] = bool(prior and not prior.get('rejected') and proposed == result['package']['version'])
    from pt_retry import pending_repairs, repair_message
    if prior and (pending := pending_repairs(records, {n: row['commit'] for n, row in report['components'].items()}, prior['serial'])):
        result['pending_repairs'] = pending
        result['next_action'] = repair_message(pending)
    elif not prior or prior.get('rejected'):
        result['next_action'] = 'Review plan --brief before Full'
    elif not result['same_distribution']:
        result['next_action'] = ('Dev: preview verify-changes or retry a relevant suite without packaging. '
                                 'Shipping changed: build before exact-pair checks; no resume.')
    elif result.get('serial') != prior['serial']:
        result['next_action'] = 'Review plan --brief for fresh qualification of the latest package'
    elif result.get('reproduced'):
        result['next_action'] = 'Review reproduced incident evidence before qualification'
    elif result.get('failures'):
        result['next_action'] = 'Review plan --brief before fresh qualification; diagnostics give no RC credit'
    elif result.get('outcome') == 'incomplete':
        result['next_action'] = 'Inspect incomplete attempt; check recovery eligibility'
    elif not result.get('promoted'):
        result['next_action'] = 'Latest package has no confirmed promotion here; review qualification status'
    else:
        result['next_action'] = 'Review promoted evidence; publication is separate'


def dashboard(records, report):
    """Short default view. Never transfer counts between candidates or evidence lanes."""
    live = report.get('active') or report.get('diagnostic')
    if live:
        diagnostic = not report.get('active')
        view = status(records, diagnostics=True) if diagnostic else report
        if (view.get('active') or {}).get('id') != live['id']:
            return 'Owner changed; refresh status --brief'
        flag = ' --diagnostics' if diagnostic else ''
        text = f"Running: {live['action']} | owner {live['id']} | {live['phase']}\n" + brief(view)
        if live['phase'] == 'finalizing' or live.get('request'):
            return text + '\nNext: wait for the owner to finish'
        return text + f"\nStop: ./release.main.kts stop{flag} --attempt {live['id']}"
    if owner := report.get('starting_or_cleaning'):
        return f"Running: {owner['action']} | owner {owner['id']} | preflight or cleanup"
    lines = ['Runner: idle']
    package = report.get('package')
    if package:
        label = 'Rejected' if package['rejected'] else 'Sealed'
        lines.append(f"{label}: PT {package['version']} | Build {package['build']} | serial {package['serial']}")
        if not package['rejected'] and report.get('serial') != package['serial']:
            lines.append('Qualification: not attempted on this candidate')
    if 'attempt' in report:
        previous = package and report['serial'] != package['serial']
        counts = ', '.join(f'{v} {k}' for k, v in report['counts'].items() if v)
        label = 'Previous qualification' if previous else 'Qualification'
        outcome = report['outcome'] or 'incomplete'
        lines.append(f"{label} (serial {report['serial']}): {outcome} | {counts} | {report['attempt']}")
        if report['outcome'] in ('qualified', 'shadow') and not report['promoted']:
            lines.append('Promotion not confirmed; do not use as a baseline')
        for blocker in report['reproduced'].values():
            lines.append('Qualification blocked: ' + blocker['signature'])
        failures = [row for rows in report['failures'].values() for row in rows]
        for row in failures[:3]:
            reason = row['excerpt'][0][:200] if row['excerpt'] else row['log']
            lines.append(f"  {row['suite']}: {reason}")
        if len(failures) > 3:
            lines.append(f'  {len(failures)-3} more; see failures --brief')
    for key in ('launch', 'diagnostic_launch'):
        launch = report.get(key)
        if launch and not launch.get('attempt') and launch['status'] != 'finished':
            state = 'stopped' if launch.get('reason') == 'stopped' else launch['status']
            lines.append(f"Last {launch['action']} launch: {state} during {launch['phase']} (no attempt)")
            if state == 'failed' and launch.get('reason'):
                lines.append('  ' + launch['reason'].splitlines()[0][:180])
    if diag := report.get('latest_diagnostic'):
        lines.append(f"Last diagnostic attempt: {diag['status']} | {diag['attempt']} (no RC credit)")
    if report.get('blockers'):
        lines.append('Source blockers: ' + ', '.join(report['blockers']) + ' | repair eligibility unknown')
    if report.get('next_action'):
        lines.append('Next: ' + report['next_action'])
    return '\n'.join(lines)


def storage_summary(records, report):
    totals = Counter(files=0, bytes=0, checkouts=0, tracked_files=0, cache_bytes=0, fixture_bytes=0)
    retained, skipped = {}, Counter()
    for work, row in report.items():
        if isinstance(row, str):
            retained[work] = {'reason': row}
            continue
        if row.get('retained'):
            retained[work] = {'reason': row['retained']}
        totals['cache_bytes'] += row.get('bytes', 0)
        payloads = list(row.get('payloads', {}).values())
        if 'iteration' in row:
            payloads.append(row['iteration'])
        totals['fixture_bytes'] += sum(v['bytes'] for v in payloads)
        for part in (row, *payloads):
            for field in totals:
                totals[field] += part.get(field, 0)
            skipped.update(part.get('skipped', {}))
    for area in ('attempts', 'diagnostics'):
        for base in attempts(records, area):
            plan = records.get(base / 'plan.json')
            roots = {plan.get('work'), plan.get('provider_work')} & retained.keys()
            if not roots:
                continue
            outstanding, missing, orphan = [], [], False
            for name in plan['order']:
                suite = base / name
                if (records.root / suite / 'result.json').is_file():
                    if records.get(suite / 'result.json')['status'] != 'passed':
                        outstanding.append(name)
                else:
                    missing.append(name)
                    orphan |= (records.root / suite / 'start.json').exists()
            required = outstanding + (missing if orphan else [])
            end = base / 'end.json'
            reason = records.get(end).get('reason') if (records.root / end).is_file() else None
            for work in roots:
                retained[work].update(serial=plan['serial'], attempt=base.name, area=area)
                if retained[work]['reason'] == 'retained unresolved fixture':
                    if required:
                        retained[work]['needs_fresh_promotion'] = required
                    else:
                        retained[work]['reason'] = 'Manual evidence review: ' + (reason or 'no verified completion')
    return {'eligible': dict(totals), 'skipped': dict(skipped), 'retained': retained}


def storage_text(summary, applied=False):
    t = summary['eligible']
    label = 'Removed' if applied else 'Eligible'
    lines = [f"{label}: {t['bytes']/2**30:.2f} GiB logical payloads ({t['files']} files), "
             f"plus {t['checkouts']} checkouts ({t['tracked_files']} tracked files); not physical savings"]
    lines.append(f"Cache duplicates: {t['cache_bytes']:,} bytes | disposable fixtures: {t['fixture_bytes']:,} bytes")
    for reason, count in Counter(v['reason'] for v in summary['retained'].values()).items():
        lines.append(f'{count} × {reason}')
    groups = Counter(tuple(sorted(v['needs_fresh_promotion'])) for v in summary['retained'].values()
                     if v.get('needs_fresh_promotion'))
    for names, count in groups.items():
        lines.append(f"  {count} workspace(s) need fresh promoted passes: {', '.join(names)}")
    if summary['skipped']:
        lines.append(f"Skipped inputs: {summary['skipped']}")
    return '\n'.join(lines)
