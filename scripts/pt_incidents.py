"""Retain reproducible watchdog failures independently of test-cache eligibility."""
from pathlib import Path
import json

from pt_inputs import key
from pt_snapshot import jar_hash


def incident(log):
    pointer = log.with_suffix('.session')
    if not pointer.is_file():
        return None
    folder = Path(pointer.read_text())
    raw = folder / 'server.log'
    if not raw.is_file():
        return None
    # A physics queue warning, low TPS or disconnected client alone is not a watchdog.
    with raw.open(errors='replace') as stream:
        watchdog = any('ServerHangWatchdog detected that a single server tick took' in line or
                       'Considering it to be crashed, server will forcibly shutdown' in line for line in stream)
    if not watchdog and not any((folder / 'tick-stalls').glob('*/deadline.txt')):
        return None
    dimension = 'unknown'
    events = folder / 'events.jsonl'
    if events.is_file():
        with events.open() as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except ValueError:
                    break
                if event.get('type') in ('hop_started', 'relocation_started'):
                    dimension = event.get('dimension', 'unknown')
    return {'signature': 'server-tick-watchdog:' + dimension, 'session': str(folder),
            'server_log_sha256': jar_hash(raw)}


def blockers(records, resolutions, outcomes, serial):
    # Evidence of a fix must name the specific retained attempts. Later passes
    # alone cannot satisfy this gate, nor can an old resolution cover a recurrence.
    seen = {}
    for file in sorted((records.root / 'attempts').glob('*/*/result.json')):
        result = records.get(file.relative_to(records.root))
        event = result.get('incident')
        if event:
            seen.setdefault(event['signature'], {})[event['session']] = {
                'attempt': result['attempt'], 'suite': file.parent.name, 'serial': result['serial']}
    unresolved = {}
    for signature, sessions in seen.items():
        if len(sessions) < 2:
            continue
        identity = key(sessions)
        fix = resolutions.get(identity, {})
        if not (fix.get('reason') and max(row['serial'] for row in sessions.values()) < serial
                and all(outcomes[row['suite']]['status'] == 'passed' for row in sessions.values())):
            unresolved[identity] = {'signature': signature, 'sessions': sessions}
    return unresolved
