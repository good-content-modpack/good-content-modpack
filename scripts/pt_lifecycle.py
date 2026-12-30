"""Storage-only decisions. Never a test result, promotion, or publication input."""
import os
from pathlib import Path
import re
import subprocess

from pt_inputs import key
from pt_snapshot import jar_hash


BUDGET = 300_000_000_000


def allocation():
    # One traversal: never count a hardlink once per project, or include other mounts.
    total = int(subprocess.check_output(['du', '-sx', '-B1', '--', str(Path.home())]).split()[0])
    return dict(allocated=total, budget=BUDGET, review_required=total >= BUDGET)


def plans(records):
    for lane in ('attempts', 'diagnostics'):
        for path in (records.root / lane).glob('*/plan.json'):
            base = path.parent.relative_to(records.root)
            if not base.name.isdigit():
                raise ValueError('invalid attempt number')
            yield base, records.get(base / 'plan.json')


def optional(records, path):
    return records.get(path) if os.path.lexists(records.root / path) else None


def incident(records, base, plan):
    """Bind every actual failure and orphan start, not unexecuted obligations."""
    summary = optional(records, base / 'summary.json')
    end = optional(records, base / 'end.json')
    if summary and (summary['attempt'] != base.name or summary['serial'] != plan['serial']):
        raise ValueError('inconsistent incident summary')
    issues = {}
    for name in plan['order']:
        if not re.fullmatch(r'[\w-]+', name):
            raise ValueError('invalid suite')
        result = optional(records, base / name / 'result.json')
        if result and (result['attempt'] != base.name or result['serial'] != plan['serial']):
            raise ValueError('inconsistent incident result')
        if summary and result and summary.get('results', {}).get(name) != result:
            raise ValueError('terminal receipt disagrees with suite result')
        if result and result['status'] == 'passed':
            continue
        start = optional(records, base / name / 'start.json')
        if result or start:
            if not start or start['inputs'] != plan['inputs'][name] or start['inputs']['suite'] != name:
                raise ValueError('incident start mismatch')
            issues[name] = key([start, result])
    if summary:
        for name in summary.get('failures', []):
            if name not in plan['order']:
                issues['@finalization'] = key(summary)
            else:
                issues.setdefault(name, key(summary))
        if summary.get('reproduced') or (summary.get('status') == 'failed' and not issues):
            issues['@finalization'] = key(summary)
    if end and end.get('reason') not in ('stopped', 'superseded'):
        issues['@finalization'] = key(end)
    if not summary and not end and not issues:
        issues['@missing-terminal'] = key(plan)
    return {'plan': key(plan), 'terminal': key([summary, end]), 'issues': issues}


def verification(records, base, plan, name):
    # Never search past a newer failed, filtered or abandoned execution. Require
    # operator review of relevance as well as immutable evidence of a real pass.
    for other, later in sorted(plans(records), key=lambda pair: int(pair[0].name), reverse=True):
        if int(other.name) <= int(base.name):
            break
        start = optional(records, other / name / 'start.json')
        result = optional(records, other / name / 'result.json')
        if not start and not result:
            continue
        summary = optional(records, other / 'summary.json')
        inputs = later['inputs'].get(name)
        if (not start or not result or not summary or later.get('tests') or name not in later['order']
                or later['serial'] < plan['serial'] or not inputs or inputs['suite'] != name
                or start['inputs'] != inputs or result['fingerprint'] != key(inputs)
                or summary['attempt'] != other.name or result['attempt'] != other.name
                or summary['serial'] != later['serial'] or result['serial'] != later['serial']
                or summary['results'].get(name) != result or result['status'] != 'passed'
                or name in summary['failures'] or name in summary['unrun'] or summary.get('reproduced')
                or summary['status'] not in ('shadow', 'qualified', 'failed', 'diagnostic-passed')
                or not result['proofs'] or (records.root / other / 'end.json').exists()
                or (later['serial'] == plan['serial'] and inputs == plan['inputs'].get(name)
                    and later['commits'] == plan['commits'])):
            break
        for p, digest in result['proofs'].items():
            if Path(p).resolve() != Path(p) or jar_hash(Path(p)) != digest:
                raise ValueError('changed verification proof: ' + p)
        return {'execution': str(other), 'result': key(result), 'plan': key(later)}
    raise ValueError('no applicable newer verified execution for ' + name)


def review(records, reference, reason, *, unreproducible=False, apply=False):
    if not re.fullmatch(r'(attempts|diagnostics)/[0-9]+', reference) or not reason.strip():
        raise ValueError('require attempts/ID or diagnostics/ID and a storage justification')
    base = Path(reference)
    plan = records.get(base / 'plan.json')
    details = incident(records, base, plan)
    if not details['issues']:
        raise ValueError('no incident to close')
    evidence = {} if unreproducible else {n: verification(records, base, plan, n) for n in details['issues']}
    row = dict(details, reason=reason, verified=evidence,
               disposition='unreproducible' if unreproducible else 'repaired')
    if apply:
        records.put(Path('storage-decisions') / base / 'review.json', row)
    return row


def storage_proof(records, path, digest):
    """Only for rechecking existing storage decisions, never suite credit or a new review."""
    path = Path(path)
    if path.resolve() != path:
        return False
    if os.path.lexists(path):
        return jar_hash(path) == digest
    temp = Path.home() / '.tmp'
    if not path.is_relative_to(temp) or not re.fullmatch('[0-9a-f]{64}', digest):
        return False
    work = temp / path.relative_to(temp).parts[0]
    if not re.fullmatch(r'pt-sources-[\w-]+', work.name) or os.path.lexists(work):
        return False
    retired = optional(records, Path('workspace-disposals') / (work.name + '.json'))
    if not retired or retired['work'] != str(work) or retired['proofs'].get(str(path)) != digest:
        return False
    blob = records.root / 'storage-proofs' / digest
    return blob.resolve() == blob and blob.is_file() and jar_hash(blob) == digest


def reviewed(records, base, plan):
    row = optional(records, Path('storage-decisions') / base / 'review.json')
    if not row:
        return False
    details = incident(records, base, plan)
    if not details['issues'] or not row['reason'].strip() or any(row[k] != v for k, v in details.items()):
        raise ValueError('storage decision no longer matches incident')
    if row['disposition'] == 'unreproducible':
        return True
    if row['disposition'] != 'repaired' or set(row['verified']) != set(details['issues']):
        raise ValueError('incomplete repair record')
    # The repair is a historical fact, not credit for a future revision. Validate
    # its exact proofs again before acting, even if more runs have since started.
    for name, proof in row['verified'].items():
        other = Path(proof['execution'])
        result = records.get(other / name / 'result.json')
        if (key(records.get(other / 'plan.json')) != proof['plan'] or key(result) != proof['result']
                or records.get(other / 'summary.json')['results'][name] != result
                or any(not storage_proof(records, p, sha) for p, sha in result['proofs'].items())):
            raise ValueError('changed repair evidence')
    return True


def retired_consumer(records, base, plan, package):
    """A separate operator decision may release a disposed fixture's ZIP hold, never its failure."""
    row = optional(records, Path('retired-consumers') / base / 'release.json')
    if not row:
        return False
    work = Path(plan['work'])
    if (work.parent != Path.home() / '.tmp' or not re.fullmatch(r'pt-sources-[\w-]+', work.name)
            or os.path.lexists(work) or plan['serial'] != package['serial']):
        raise ValueError('retired consumer identity conflict')
    retired = records.get(Path('workspace-disposals') / (work.name + '.json'))
    if (retired['work'] != str(work) or plan.get('owned', retired['owned']) != retired['owned']
            or not row['reason'].strip() or row['package'] != key(package) or row['workspace'] != key(retired)
            or row['execution'] != str(base) or row['incident'] != incident(records, base, plan)):
        raise ValueError('retired consumer binding changed')
    return True


def keep_pairs(records, history):
    """Rolling distribution window plus explicit pins and unresolved consumers."""
    good = [item['serial'] for item in history if not item.get('rejected')]
    keep = set(good[-1:]) | {item['serial'] for item in history if item.get('rejected')}
    promoted = []
    for path in sorted((records.root / 'promotions').glob('*.json'), key=lambda p: int(p.stem), reverse=True):
        manifest = records.get(f'canonical/{path.stem}/manifest.json')
        serial = manifest['serial']
        if (manifest['attempt'] != path.stem or not 1 <= serial <= len(history)
                or manifest['identity'] != key(history[serial-1]) or records.get(path.relative_to(records.root)) != key(manifest)):
            raise ValueError('invalid rollback identity')
        if serial not in promoted:
            promoted.append(serial)
    keep.update(promoted[:2])
    if not promoted:
        keep.update(good[-2:])
        keep.update(i['serial'] for i in history if i.get('build') in (212, 213))
    for item in history:
        if os.path.lexists(records.root / 'pins' / str(item['serial'])):
            keep.add(item['serial'])
    for base, plan in plans(records):
        if plan['serial'] in keep or (records.root / 'disposals' / f"{plan['serial']:08}" / 'done.json').is_file():
            continue
        if (incident(records, base, plan)['issues'] and not reviewed(records, base, plan)
                and not retired_consumer(records, base, plan, history[plan['serial'] - 1])):
            keep.add(plan['serial'])
    return keep
