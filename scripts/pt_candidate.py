"""Resolve the next immutable PT candidate and bind it to the existing package gate."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
import zipfile

from pt_inputs import key, materialize, tree
from pt_plan import git, PACK, proposal
from pt_records import store
from pt_snapshot import freeze, jar_hash
from pt_storage import identity

MOD_INPUTS = json.loads((Path(__file__).resolve().parents[1] / 'src/main/resources/pt-mod-inputs.json').read_text())

UPSTREAM = {
    'staaaaaaaaaaaack-fork-dynamic-item-load-management': 'frank89722/Staaaaaaaaaaaack@04bf4f52185012f5d87e2b21d52953de6074499c',
    'midgard-fork-overworld-biomes': 'SbeevYT/Midgard-Forge-1.20.1@c1971e6ebb3d8436d8e2b5195c96acf2744fd7e4',
    'nuclearcraft-neohaul-fork-create-fission-reactors-and-turbines': 'nathanrreed/Nuclearcraft-Neohaul@a2b4bb75bd1ce0d5c60ad5a92508bc0d1e758009',
}


def manifest(pack):
    return {m['repository']: m for m in json.loads((pack / 'gradle/active-custom-mods.json').read_text())['mods']}


def closure(graph, changed):
    result = set(changed)
    while True:
        more = {name for name, row in graph.items() if result.intersection(row.get('dependsOn', []))} - result
        if not more:
            return result
        result.update(more)


def versions(pack, report, prior):
    if report['blockers']:
        raise ValueError(json.dumps(report['blockers'], indent=2))
    graph = manifest(pack)
    components = report['components']
    planned = {name: row['proposed'] for name, row in components.items()}
    if not prior:
        return planned
    last = prior['components']
    for name, row in components.items():
        if planned[name] != last[name]['version'] or not row['changes']:
            continue
        root = pack if name == PACK else pack.parent / 'mod_source' / name
        diff = git(root, 'diff', '--no-renames', '--name-only', '-z', last[name]['commit'], row['commit'], '--')
        nonshipping = ('docs/', *(prefix + tree + '/' for tree in MOD_INPUTS['testTrees'] for prefix in ('', 'src/')))
        if name == PACK:
            nonshipping += ('src/', 'scripts/', 'test-support/')
        for path in filter(None, diff.split('\0')):
            if name == PACK and path in ('release.main.kts', 'test.main.kts', 'pack-test-lock.main.kts', 'gradle/pt-policy.json'):
                continue
            if path in MOD_INPUTS['verificationOnly'].get(name, ()):
                continue
            if name == PACK and path == 'gradle/pt-inputs.json':
                def production_pins(commit):
                    pins = json.loads(git(root, 'show', f'{commit}:{path}'))
                    pins.pop('powergrid', None)  # native test-only solver; never staged for packaging
                    return pins
                if production_pins(last[name]['commit']) == production_pins(row['commit']):
                    continue
            if path not in ('scripts/pt_installer.py', 'scripts/pt_archive.py') and (
                    path.startswith(nonshipping) or path in MOD_INPUTS['metadata']
                    or ('/' not in path and path.endswith('.md'))):
                continue
            raise ValueError(f'{name}: PT-Change none does not cover {path}; classify the change before packaging')
    # Removing old version suffixes requires fresh bytes even for unchanged mods.
    direct = {n for n in graph if planned[n] != last[n]['version'] or prior.get('mod_label') != 'plain'}
    if direct or planned[PACK] != last[PACK]['version'] or prior.get('rejected'):
        # A forced build embeds the current commit, even for test-only edits.
        # Reserve a direct version only when making a new distribution.
        direct.update(n for n in graph if last[n].get('compiled_commit') != components[n].get('commit'))
    changed = closure(graph, direct)
    # Changed compile inputs are a new component revision even when its own Git HEAD stayed put.
    for name in changed | ({PACK} if changed else set()):
        if planned[name] == last[name]['version']:
            planned[name] = proposal(last[name]['version'], report['iteration'], ['marginal'])
    return planned


def contingent_versions(graph, report, planned, prior):
    # A transitive proposal is an upper bound, never authority to relabel an
    # unchanged JAR. Typed providers also supply class trees outside the JAR.
    if not prior or prior.get('mod_label') != 'plain':
        return set()
    return {n for n, mod in graph.items() if mod['modId'] not in MOD_INPUTS['typedProviders']
            and report['components'][n].get('commit') == prior['components'][n].get('compiled_commit')
            and report['components'][n]['proposed'] == prior['components'][n]['version'] != planned[n]}


def validate_files(item, *, ledger_only=False):
    if item.get('rejected') and not ledger_only:
        raise ValueError('rejected package: immutable version produced different bytes; rebuild required')
    for path, digest in item['proofs'].items():
        if jar_hash(Path(path)) != digest:
            raise ValueError(f'packaged input changed: {path}')


def stamp_only(old, new, old_commit, new_commit):
    stamp = 'META-INF/better-content-source.properties'
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
        names = a.namelist()
        if names != b.namelist() or len(set(names)) != len(names) or old_commit == new_commit:
            return False
        before = a.read(stamp)
        line = f'commit={old_commit}\n'.encode()
        return (before.count(line) == 1 and before.replace(line, f'commit={new_commit}\n'.encode()) == b.read(stamp)
                and all(a.read(n) == b.read(n) for n in names if n != stamp))


def packaged(pack, report, planned, prior, work, marker, *, quarantine=False):
    receipt = json.loads(marker.read_text())
    if receipt['schema'] != 'bc.package_ready.v1' or receipt['status'] != 'packaged':
        raise ValueError('no verified package')
    pair = receipt['candidates']
    artifacts = [marker, pack / 'index.toml', pack / 'pack.toml']
    for side in ('client', 'server'):
        path = marker.parent / side / 'good-content.zip'
        if str(path) != pair[side] or jar_hash(path) != pair[side + '_sha256']:
            raise ValueError(f'{side}: package digest mismatch')
        artifacts.append(path)
    evidence = work / PACK / 'generated/test-evidence' / receipt['run_id'] / 'release'
    for name in ('archive-members.json', 'provenance.json'):
        file = evidence / name
        if jar_hash(file) != receipt['proofs_sha256'][name] or str(file) != receipt['proofs'][name]['path']:
            raise ValueError(f'invalid {name} binding')
        artifacts.append(file)
    provenance = json.loads((evidence / 'provenance.json').read_text())
    graph = manifest(pack)
    mods = {row['repository']: row for row in provenance['mods']}
    if (graph.keys() != mods.keys() or len(provenance['mods']) != len(graph) or
            provenance['runtime_inputs'] != 'source-aware' or provenance['candidates'] != pair):
        raise ValueError('incomplete source build')
    planned = planned.copy()
    for name in contingent_versions(graph, report, planned, prior):
        if mods[name]['sha256'] == prior['components'][name]['sha256']:
            planned[name] = prior['components'][name]['version']
    components, rejected = {}, {}
    for name, row in report['components'].items():
        component = {'version': planned[name], 'commit': row['commit'], 'origin': row['origin'],
                     'changes': row['changes'], 'upstream': UPSTREAM.get(name)}
        if name != PACK:
            mod = mods[name]
            file = evidence / 'staged-jars' / graph[name]['artifact']
            if jar_hash(file) != mod['sha256']:
                raise ValueError(f'{name}: staged artifact changed')
            with zipfile.ZipFile(file) as jar:
                fields = dict(line.split('=', 1) for line in jar.read('META-INF/better-content-source.properties').decode().splitlines())
                descriptor = tomllib.loads(jar.read('META-INF/mods.toml').decode())
                owners = [m for m in descriptor['mods'] if m['modId'] == graph[name]['modId']]
                if (len(owners) != 1 or not owners[0].get('displayName', '').strip() or
                        any(re.search(r'\d+\.\d+', m.get('displayName', '')) for m in descriptor['mods'])):
                    raise ValueError(f'{name}: expected a version-free Forge displayName')
                forge_version = owners[0]['version']
                if forge_version == '${file.jarVersion}':
                    from email.parser import BytesParser
                    forge_version = BytesParser().parsebytes(jar.read('META-INF/MANIFEST.MF'))['Implementation-Version']
                if not forge_version:
                    raise ValueError(f'{name}: missing Forge version')
                component.update(forge_version=forge_version, declared_license=descriptor['license'],
                                 notices=sorted(f for f in jar.namelist() if re.search(r'(?i)(license|notice|copying)', f)))
            if (fields['pt_version'] != planned[name] or fields['pt_display'] != f'PT {planned[name]}' or
                    fields['repository'] != name or
                    fields['mod_id'] != graph[name]['modId'] or mod['mod_id'] != fields['mod_id'] or
                    mod['artifact'] != file.name or mod['commit'] != fields['commit']):
                raise ValueError(f'{name}: wrong PT stamp')
            if mod['mode'] == 'rebuilt':
                if fields['commit'] != row['commit']:
                    raise ValueError(f'{name}: wrong compiled commit')
            elif (mod['mode'] != 'reused' or not prior or prior['components'][name]['sha256'] != mod['sha256']
                  or planned[name] != prior['components'][name]['version']):
                raise ValueError(f'{name}: no trusted build for reused artifact')
            if prior and planned[name] == prior['components'][name]['version'] and mod['sha256'] != prior['components'][name]['sha256']:
                old = prior['components'][name]
                if not (quarantine and planned[PACK] != prior['components'][PACK]['version']
                        and mod['mode'] == 'rebuilt' and jar_hash(Path(old['artifact'])) == old['sha256']
                        and stamp_only(old['artifact'], file, old['compiled_commit'], fields['commit'])):
                    raise ValueError(f'{name}: immutable version produced different bytes')
                # Consume the failed build, not a second identity for an old version.
                rejected[name] = dict(artifact=str(file), sha256=mod['sha256'], commit=fields['commit'])
                artifacts.append(Path(old['artifact']))
            component.update(artifact=str(file), sha256=mod['sha256'], compiled_commit=fields['commit'])
            artifacts.append(file)
        components[name] = prior['components'][name] if name in rejected else component
    typed = {name: tree(work / 'mod_source' / name / 'build/classes/java/main') for name, m in graph.items()
             if m['modId'] in MOD_INPUTS['typedProviders']}
    return {'schema': 'gc.pt.packaged.v1', 'mod_label': 'plain', 'typed': typed, 'components': components, 'work': str(work), 'pair': pair,
            **({'rejected': rejected} if rejected else {}),
            'serial': prior['serial'] + 1 if prior else 1, 'previous': key(prior) if prior else None,
            'proofs': {str(p): jar_hash(p) for p in artifacts}, 'evidence': str(evidence)}


def build(records, pack, report, cache, force=False, offline=False, rebuild=(), *, workers=None, package_only=False):
    history = list(records.history())
    prior = history[-1] if history else None
    planned = versions(pack, report, prior)
    identical = prior and prior['components'][PACK]['version'] == planned[PACK]
    if prior:
        for name, version in planned.items():
            if version != prior['components'][name]['version'] and any(
                    item['components'][name]['version'] == version for item in history):
                raise ValueError(f'{name}: already consumed PT version {version}')
        validate_files(prior, ledger_only=True)
        if prior.get('rejected') and (identical or not force):
            raise ValueError('rejected package requires a fresh --force-build candidate')
    pending = records.root / 'pending.json'
    if pending.exists():
        raise ValueError(f'interrupted package; inspect and recover {pending} before another build')
    if identical and not force and not rebuild:
        return prior
    if identical and any(c['commit'] != prior['components'][n]['commit'] for n, c in report['components'].items() if n != PACK):
        raise ValueError('forced rebuild of an existing PT version requires its original mod revisions')
    # Package evidence embeds absolute paths. Keep the entire sealed source/build cohort
    # with its ledger, not under a disposable temp directory that can be reclaimed.
    durable = records.root / 'candidates'
    durable.mkdir(exist_ok=True)
    if package_only:
        work = pack.parent
        if (pack != work / PACK or work.parent != durable or work.resolve() != work
                or json.loads((work / 'sources.json').read_text())['sources'] != report):
            raise ValueError('expected a fresh durable package snapshot')
    else:
        work = freeze(pack, report, durable, records=records)
    env = materialize(work, cache)
    env.update(workers or {})
    frozen = work / PACK
    if prior:
        if not force:
            for name, digest in prior['typed'].items():
                if name in rebuild or planned[name] != prior['components'][name]['version']:
                    continue
                relative = Path('mod_source') / name / 'build/classes/java/main'
                source = Path(prior['work']) / relative
                if not source.is_dir() or tree(source) != digest:
                    raise ValueError(f'cached typed output changed: {name}; force rebuild required')
                target = work / relative
                if target.exists():
                    target.rename(work / 'bootstrap-before-reuse')
                shutil.copytree(source, target)
                if tree(target) != digest:
                    raise ValueError(f'typed provider changed during reuse: {name}')
            env['GC_PT_TYPED_REUSE'] = '1'
        for name, row in manifest(frozen).items():
            component = prior['components'][name]
            dst = frozen / 'mods' / row['artifact']
            shutil.copy2(component['artifact'], dst)
            if jar_hash(dst) != component['sha256']:
                raise ValueError('baseline artifact changed during copy')
    store(work / 'versions.json', {k: v for k, v in planned.items() if k != PACK})
    number = int(re.search(r'\d+$', tomllib.loads((frozen / 'pack.toml').read_text())['version'])[0])
    if prior:
        number = max(number, prior['build'])
    number = prior['build'] if identical else number + 1
    contingent = contingent_versions(manifest(frozen), report, planned, prior)
    env.update(GC_PT_REBUILD=','.join(sorted(rebuild)), GC_PT_CONTINGENT=','.join(sorted(contingent)), GC_PT_VERSIONS=str(work / 'versions.json'),
               GC_PT_VERSION=planned[PACK], GC_PT_BUILD=str(number),
               GC_PT_OFFLINE=str(int(offline)), BC_RELEASE_FORCE_REBUILD_ALL=str(int(force or not prior)))
    records.put('pending.json', {'work': str(work), 'planned': planned, 'build': number, 'report': report})
    result = subprocess.run(['./release.main.kts', '--runtime-tiers', 'none'], cwd=frozen, env=env)
    if result.returncode:
        if not list((frozen / 'dist').glob('*/package-ready.json')):
            pending.rename(work / 'failed-request.json')
        raise ValueError(f'build failed; retained {work}')
    return recover(records, pack, quarantine=False)


def record_reproduction(records, prior, item):
    # This is NOT a second package or a consumption record. Keep enough of the
    # verified reproduction to retire its private scratch after pending clears.
    work = Path(item['work'])
    if (work.parent != records.root / 'candidates' or work.resolve() != work or
            prior.get('rejected') or item.get('rejected') or item['work'] == prior['work'] or
            item['build'] != prior['build'] or any(item['pair'][s + '_sha256'] != prior['pair'][s + '_sha256']
                                                   for s in ('client', 'server'))):
        raise ValueError('invalid reproduction binding')
    path = Path('reproductions') / (work.name + '.json')
    row = dict(serial=prior['serial'], original=key(prior), owned=identity(work),
               sources=jar_hash(work / 'sources.json'), work=str(work), proofs=item['proofs'],
               commits={n: c['commit'] for n, c in item['components'].items()}, typed=item['typed'])
    if not (records.root / path).exists():
        records.put(path, row)
    elif records.get(path) != row:
        raise ValueError('reproduction identity changed')


def recover(records, pack, *, quarantine=True):
    pending = records.get('pending.json')
    work = Path(pending['work'])
    history = list(records.history())
    prior = history[-1] if history else None
    if prior and prior['work'] == str(work):
        validate_files(prior, ledger_only=quarantine)
        records.seal(prior)
        (records.root / 'pending.json').unlink()
        return prior
    markers = list((work / PACK / 'dist').glob('*/package-ready.json'))
    if len(markers) != 1:
        raise ValueError(f'expected one intact package marker, found {len(markers)} under {work}; preserve for investigation')
    marker = markers[0]
    version = pending['planned'][PACK]
    if marker.parent.name != f"pt-{version}-build-{pending['build']}":
        raise ValueError('package marker does not match requested PT and build number')
    if prior:
        validate_files(prior, ledger_only=True)
    item = packaged(work / PACK, pending['report'], pending['planned'], prior, work, marker, quarantine=quarantine)
    item['build'] = pending['build']
    if prior and prior['components'][PACK]['version'] == item['components'][PACK]['version']:
        if any(item['pair'][s] != prior['pair'][s] for s in ('client_sha256', 'server_sha256')):
            raise ValueError('forced rebuild failed reproducibility check; not a replacement')
        record_reproduction(records, prior, item)
        item = prior
    else:
        records.put(f"packages/{item['serial']:08}.json", item)
    (records.root / 'pending.json').unlink()
    return item
