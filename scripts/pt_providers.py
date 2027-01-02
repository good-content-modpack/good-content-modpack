"""Runtime provider decisions. Build order and verification reachability are not invalidation rules."""
import json
import subprocess
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tomllib
import zipfile

from pt_inputs import key, tree
from pt_plan import PACK, git
from pt_records import store
from pt_snapshot import jar_hash

MOD_INPUTS = json.loads((Path(__file__).resolve().parents[1] / 'src/main/resources/pt-mod-inputs.json').read_text())
STAMP = 'META-INF/better-content-source.properties'
CLASSES = Path('build/classes/java/main')


def verification_only(name, path):
    # Do not infer from a task/class name: some GameTests ship in src/main.
    if path.startswith('src/main/') or path in MOD_INPUTS['productionOnly'].get(name, ()):
        return False
    if path in MOD_INPUTS['verificationOnly'].get(name, ()):
        return True
    parts = path.split('/')
    if parts[0] == 'src':
        return len(parts) > 2 and parts[1] in MOD_INPUTS['testTrees']
    return (path in MOD_INPUTS['metadata'] or path.startswith('.github/workflows/') or
            ((len(parts) == 1 or parts[0] == 'docs') and path.lower().endswith('.md')))


def production_key(repo, commit):
    # Git blobs, paths and modes, not timestamps or mutable checkout contents.
    entries = git(repo, 'ls-tree', '-rz', '--full-tree', commit).split('\0')
    selected = []
    for entry in filter(None, entries):
        path = entry.split('\t', 1)[1]
        if verification_only(repo.name, path):
            continue
        selected.append(entry)
    return key(selected)


def production_changed(repo, old, new, artifact=None):
    if old == new:
        return False
    paths = git(repo, 'diff', '--no-renames', '--name-only', '-z', old, new, '--').split('\0')
    if any(p and not verification_only(repo.name, p) for p in paths):
        return True
    # Reject mistaken exclusions if the previous runtime actually contains the file/class.
    if artifact:
        with zipfile.ZipFile(artifact) as jar:
            names = set(jar.namelist())
            for path in filter(None, paths):
                member = re.sub(r'^src/[^/]+/(?:resources|java|kotlin)/', '', path)
                if member in names or (member.endswith(('.java', '.kt')) and
                        any(member.rsplit('.', 1)[0] + suffix in names for suffix in ('.class', 'Kt.class'))):
                    return True
    return False


def payload_digest(path):
    """The only permitted change on a label-only build is the source stamp."""
    import hashlib
    with zipfile.ZipFile(path) as jar:
        if len(jar.namelist()) != len(set(jar.namelist())) or STAMP not in jar.namelist():
            raise ValueError('missing stamp or duplicate runtime member')
        return key({n: hashlib.sha256(jar.read(n)).hexdigest() for n in jar.namelist() if n != STAMP})


def checked_tree(source):
    if (not source.is_dir() or source.resolve() != source or any(p.is_symlink() for p in source.rglob('*'))
            or not any(source.rglob('*.class'))):
        raise ValueError('missing or unsafe typed provider')
    return tree(source)


def missing_typed(item):
    missing = set()
    for name, expected in item['typed'].items():
        try:
            if checked_tree(Path(item['work']) / 'mod_source' / name / CLASSES) != expected:
                missing.add(name)
        except (ValueError, OSError):
            missing.add(name)
    return missing


def cache_slot(records, name, mod, identity):
    return records.root / 'provider-cache' / key([name, mod['modId'], mod['artifact'], identity])


def cached(records, repo, mod, commit, identity):
    slot = cache_slot(records, repo.name, mod, identity)
    if slot.resolve() != slot:
        raise ValueError('unsafe provider cache directory')
    for path in sorted(slot.glob('*/receipt.json'), key=lambda p: p.lstat().st_mtime_ns, reverse=True):
        try:
            if path.resolve() != path:
                raise ValueError('linked receipt')
            row = records.get(path.relative_to(records.root))
            artifact = path.parent / mod['artifact']
            if (row['identity'] != identity or row['repository'] != repo.name or artifact.parent != path.parent or
                    jar_hash(artifact) != row['sha256'] or not re.fullmatch('[0-9a-f]{40}', row['commit']) or
                    production_changed(repo, row['commit'], commit, artifact)):
                raise ValueError('invalid cached runtime')
            out = dict(mode='cached', commit=row['commit'], artifact=str(artifact), sha256=row['sha256'])
            if mod['modId'] in MOD_INPUTS['typedProviders']:
                classes = path.parent / 'classes'
                if checked_tree(classes) != row['typed']:
                    raise ValueError('changed cached classes')
                out.update(classes=str(classes), typed=row['typed'])
            return out
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
            print(f'{repo.name}: ignoring invalid disposable provider cache: {error}', file=sys.stderr)
    return None


def diagnostic_output(records, prior, repo, mod, commit):
    """An intact signed, finalized provider from the same serial can seed a cold cache.

    Never infer a pass from this lookup. Typed providers also need the separately
    authenticated class tree, which may already have been retired.
    """
    if not prior or 'serial' not in prior:
        return None
    name = repo.name
    for folder in sorted((records.root / 'diagnostics').glob('[0-9]*'), reverse=True):
        if not folder.name.isdigit() or not (folder / 'summary.json').is_file():
            continue
        base = folder.relative_to(records.root)
        summary = records.get(base / 'summary.json')
        if summary['serial'] < prior['serial']:
            break
        if (summary['status'] != 'diagnostic-passed' or summary['identity'] != key(prior)
                or summary['failures'] or summary['unrun'] or summary['attempt'] != folder.name
                or (folder / 'end.json').exists()):
            continue
        plan = records.get(base / 'plan.json')
        if (not plan.get('provider_work') or plan['serial'] != prior['serial'] or
                plan['tests'] or plan['incident'] or plan['flake']):
            continue
        old = plan['providers'].get(name, {})
        if old.get('mode') != 'rebuilt' or old['commit'] != plan['commits'].get(name):
            continue
        work = Path(plan['provider_work'])
        artifact = Path(old['artifact'])
        try:
            if (artifact != work / PACK / 'mods' / mod['artifact'] or artifact.resolve() != artifact or
                    jar_hash(artifact) != old['sha256'] or production_changed(repo, old['commit'], commit, artifact)):
                continue
            row = dict(mode='cached', commit=old['commit'], artifact=str(artifact), sha256=old['sha256'])
            if mod['modId'] in MOD_INPUTS['typedProviders']:
                classes = work / 'mod_source' / name / CLASSES
                if checked_tree(classes) != plan['typed'][name]:
                    continue
                row.update(classes=str(classes), typed=plan['typed'][name])
            return row
        except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile):
            continue
    return None


def obsolete_descriptor(prior, artifact):
    if prior.get('mod_label', 'plain') == 'plain':
        return False
    with zipfile.ZipFile(artifact) as jar:
        mods = tomllib.loads(jar.read('META-INF/mods.toml').decode())['mods']
    return any(re.search(r'\d+\.\d+', mod.get('displayName', '')) for mod in mods)


def decisions(records, pack, graph, report, prior, *, force=False):
    """Select by own committed production inputs. Never substitute a damaged seal."""
    result = {}
    for name, mod in graph.items():
        repo = pack.parent / 'mod_source' / name
        commit = report['components'][name]['commit']
        old = prior and prior['components'][name]
        repair = False
        legacy = old and not force and obsolete_descriptor(prior, old['artifact'])
        if old and not force and not legacy and not production_changed(repo, old['compiled_commit'], commit, old['artifact']):
            row = dict(mode='sealed', commit=old['compiled_commit'], artifact=old['artifact'], sha256=old['sha256'])
            if mod['modId'] in MOD_INPUTS['typedProviders']:
                classes = Path(prior['work']) / 'mod_source' / name / CLASSES
                try:
                    if checked_tree(classes) != prior['typed'][name]:
                        raise ValueError('changed typed output')
                    row.update(classes=str(classes), typed=prior['typed'][name])
                except (ValueError, OSError, KeyError) as error:
                    print(f'{name}: {error}; reconstructing typed output', file=sys.stderr)
                    repair = True
                    row = None
            if row:
                result[name] = row
                continue
        identity = production_key(repo, commit)
        hit = None
        if records and not force:
            hit = cached(records, repo, mod, commit, identity) or diagnostic_output(records, prior, repo, mod, commit)
        if legacy and hit and obsolete_descriptor(prior, hit['artifact']):
            hit = None
        if repair and hit:
            # Restore only the missing tree. Never let an unstamped diagnostic JAR
            # replace sealed runtime bytes with the same immutable label.
            if (hit['typed'] != prior['typed'][name] or
                    payload_digest(Path(hit['artifact'])) != payload_digest(Path(old['artifact']))):
                raise ValueError(f'{name}: cached typed provider differs from signed package')
            hit.update(mode='sealed', commit=old['compiled_commit'], artifact=old['artifact'], sha256=old['sha256'])
        if hit:
            result[name] = hit
        else:
            reason = ('initial build' if not old else 'forced rebuild' if force else
                      'obsolete Forge descriptor; no valid replacement' if legacy else
                      'typed classes missing or invalid; no verified replacement' if repair else
                      'production inputs changed; no verified matching artifact')
            result[name] = dict(mode='build', commit=commit, identity=identity, reason=reason)
    return result


def builds(selection):
    return sorted(n for n, row in selection.items() if row['mode'] == 'build')


def bind_reproductions(selection, prior, planned):
    """Recompile when requested, but never invent a new stamp for an existing version."""
    if not prior:
        return
    for name, row in selection.items():
        old = prior['components'][name]
        if row['mode'] != 'build' or planned[name] != old['version']:
            continue
        row.update(reproduce=old['sha256'], stamp_commit=old['compiled_commit'])
        if name in prior['typed']:
            row['typed'] = prior['typed'][name]


def stage(work, graph, selection, prior, env, *, compiler_factory=None):
    """Bind Kotlin staging to the same decision as the preview; verify each private copy."""
    contract = {}
    for name, row in selection.items():
        mode = row['mode']
        contract[name] = {k: row[k] for k in ('mode', 'commit', 'sourceCommit', 'identity', 'sha256', 'reproduce',
                                             'previousArtifact', 'previousHash') if k in row}
        if prior and mode != 'sealed':
            previous = prior['components'][name]
            contract[name].update(previousArtifact=previous['artifact'], previousHash=previous['sha256'])
        source = prior['components'][name] if mode == 'build' and prior else row
        if 'artifact' in source:
            dst = work / PACK / 'mods' / graph[name]['artifact']
            shutil.copy2(source['artifact'], dst)
            if jar_hash(dst) != source['sha256']:
                raise ValueError(f'{name}: runtime changed during staging')
        if 'classes' in row:
            target = work / 'mod_source' / name / CLASSES
            if target.exists():
                target.rename(work / 'bootstrap-before-reuse')
            shutil.copytree(row['classes'], target, symlinks=True)
            if checked_tree(target) != row['typed']:
                raise ValueError(f'{name}: typed provider drift')
    file = work / 'provider-selection.json'
    store(file, contract)
    env['GC_PT_SELECTION'] = str(file)
    print(f'Runtime providers: {len(builds(selection))} compile, {len(selection)-len(builds(selection))} reuse; '
          f'compile: {builds(selection)}', flush=True)
    for name in builds(selection):
        print(f"  {name}: {selection[name]['reason']}", flush=True)
    if compiler_factory and any(graph[n]['modId'] == 'machine_parts' for n in builds(selection)):
        compiler = compiler_factory(work / PACK)
        compiler.prepare_nested(env)
        return compiler
    return None


def remember(records, work, mod, name, decision, output, typed):
    """Cache compiler output, never a suite receipt. Publish only after verified copies."""
    identity = decision['identity']
    if cached_row := cached(records, work / 'mod_source' / name, mod, decision['commit'], identity):
        if cached_row['sha256'] == output['sha256'] and cached_row.get('typed') == typed.get(name):
            return
    slot = cache_slot(records, name, mod, identity)
    if slot.resolve() != slot:
        raise ValueError('unsafe provider cache directory')
    slot.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=slot))
    jar = folder / mod['artifact']
    shutil.copy2(output['artifact'], jar)
    if jar_hash(jar) != output['sha256'] or output['commit'] != decision['commit']:
        raise ValueError(f'{name}: changed compiler output')
    row = dict(repository=name, identity=identity, commit=decision['commit'], sha256=output['sha256'])
    if name in typed:
        shutil.copytree(work / 'mod_source' / name / CLASSES, folder / 'classes', symlinks=True)
        if checked_tree(folder / 'classes') != typed[name]:
            raise ValueError(f'{name}: changed typed provider')
        row['typed'] = typed[name]
    records.put((folder / 'receipt.json').relative_to(records.root), row)
