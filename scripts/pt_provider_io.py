"""Bridge the source-aware JVM builder to the PT inventory, never to suite receipts."""
import json
from pathlib import Path
import re
import sys
import zipfile

from pt_candidate import manifest
from pt_plan import git, PACK
from pt_providers import (CLASSES, MOD_INPUTS, STAMP, cached, checked_tree, decisions, obsolete_descriptor,
                          production_changed, production_key, remember, stage, verification_only)
from pt_records import Records
from pt_snapshot import jar_hash, pinned_jars


def stamp(file, name, mod):
    with zipfile.ZipFile(file) as jar:
        if len(jar.namelist()) != len(set(jar.namelist())) or 'META-INF/mods.toml' not in jar.namelist():
            raise ValueError(f'{name}: incomplete or ambiguous provider')
        fields = dict(line.split('=', 1) for line in jar.read(STAMP).decode().splitlines())
    if (fields.get('schema'), fields.get('repository'), fields.get('mod_id')) != (
            'bc.custom_mod_source.v1', name, mod['modId']):
        raise ValueError(f'{name}: wrong provider identity')
    if not re.fullmatch('[0-9a-f]{40}', fields.get('commit', '')):
        raise ValueError(f'{name}: expected committed provider source')
    return fields['commit']


def clean_revision(repo):
    head = git(repo, 'rev-parse', 'HEAD')
    changes = git(repo, 'diff', '--no-renames', '--name-only', '-z', 'HEAD', '--')
    changes += git(repo, 'ls-files', '-z', '--others', '--exclude-standard')
    if any(path and not verification_only(repo.name, path)
           for path in changes.split('\0')):
        raise ValueError(f'{repo.name}: commit production edits before building; refusing to stamp dirty sources')
    return head


def standalone(pack, work, records, local):
    """Private staging only. A non-PT build may read PT receipts but cannot mint them."""
    graph = manifest(pack)
    history = list(records.history()) if records else []
    prior = history[-1] if history else None
    if prior and (prior.get('rejected') or set(prior['components']) != {*graph, PACK}):
        raise ValueError('review rejected package or changed provider population before standalone staging')
    report = {'components': {n: {'commit': clean_revision(pack.parent / 'mod_source' / n)} for n in graph}}
    selection = decisions(records, pack, graph, report, prior)
    pins = pinned_jars(pack)
    for name, mod in graph.items():
        row = selection[name]
        repo = pack.parent / 'mod_source' / name
        if row['mode'] == 'build' and local:
            hit = cached(local, repo, mod, row['commit'], row['identity'])
            if hit and not obsolete_descriptor(prior or {}, hit['artifact']):
                selection[name] = row = hit
        if prior and row['mode'] != 'build':
            continue
        # A bare checkout may have newer indexed outputs than the last PT. A
        # JAR alone is never a substitute for a typed provider's class tree.
        file = pack / 'mods' / mod['artifact']
        if not file.is_file():
            continue
        digest = pins['mods/' + file.name]
        if jar_hash(file) != digest:
            raise ValueError(f'{name}: unverified bundled JAR')
        if not prior:
            # A checkpoint must still face the same ABI comparison as the original build.
            row.update(previousArtifact=str(file), previousHash=digest)
            if row['mode'] != 'build':
                continue
            row.update(artifact=str(file), sha256=digest)
        if mod['modId'] in MOD_INPUTS['typedProviders']:
            continue
        compiled = stamp(file, name, mod)
        if not obsolete_descriptor(prior or {}, file) and not production_changed(repo, compiled, row['commit'], file):
            selection[name] = dict(mode='cached', artifact=str(file), sha256=digest, commit=compiled)
    for name, row in selection.items():
        row['sourceCommit'] = report['components'][name]['commit']
    (work / PACK / 'mods').mkdir(parents=True)
    stage(work, graph, selection, prior, {})
    return selection


def checkpoint(pack, evidence, name, digest, records, contract, wave):
    """Persist a single completed provider even if another worker or packaging later fails."""
    mod = manifest(pack)[name]
    row = contract[name]
    if row['mode'] != 'build' or row.get('reproduce'):
        raise ValueError(f'{name}: unexpected provider checkpoint')
    repo = pack.parent / 'mod_source' / name
    if not re.fullmatch(r'mod-wave-[0-9]+', wave):
        raise ValueError('invalid private provider wave')
    file = evidence / wave / mod['artifact']
    if (file.resolve() != file or jar_hash(file) != digest or stamp(file, name, mod) != row['commit'] or
            clean_revision(repo) != row['commit'] or production_key(repo, row['commit']) != row['identity']):
        raise ValueError(f'{name}: unbound compiler output')
    typed = {name: checked_tree(repo / CLASSES)} if mod['modId'] in MOD_INPUTS['typedProviders'] else {}
    remember(records, pack.parent, mod, name, row,
             dict(artifact=str(file), sha256=digest, commit=row['commit']), typed)


def main(argv):
    command, folder, *args = argv
    pack = Path(__file__).resolve().parents[1]
    evidence = Path(folder)
    if (evidence.resolve() != evidence or evidence.name != 'release' or
            evidence.parent.parent != pack / 'generated/test-evidence'):
        raise ValueError('expected private release evidence directory')
    state = Path.home() / '.local/state/good-content/pt'
    local = state.parent / 'standalone-providers'
    work = evidence / 'standalone'
    if command == 'select':
        records = Records(state) if (state / '.receipt-key').is_file() else None
        if not records and ((state / 'packages').exists() or (state / 'consumed').exists()):
            raise ValueError('missing PT ledger key; restore signed history')
        standalone(pack, work, records, Records(local) if (local / '.receipt-key').is_file() else None)
    elif command == 'checkpoint':
        name, digest, wave = args
        if work.is_dir():
            records = Records(local)
        else:
            work = pack.parent
            if not (state / '.receipt-key').is_file():
                raise ValueError('missing PT ledger key')
            records = Records(state)
            preparation = records.get(f'preparations/{work.name}.json')
            if (preparation['work'] != str(work) or preparation['owned'] != [work.stat().st_dev, work.stat().st_ino]
                    or preparation['commits'][name] != git(work / 'mod_source' / name, 'rev-parse', 'HEAD')):
                raise ValueError('unbound PT workspace')
        checkpoint(pack, evidence, name, digest, records, json.loads((work / 'provider-selection.json').read_text()), wave)
    else:
        raise ValueError('unknown provider operation')


if __name__ == '__main__':
    main(sys.argv[1:])
