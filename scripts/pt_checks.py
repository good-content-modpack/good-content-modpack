"""One frozen verification workspace per attempt. Never copy worlds or resume a running test."""
import json
import tempfile
from pathlib import Path
import re
import shutil
import subprocess
import time
import threading
import tomllib
from xml.etree import ElementTree

from pt_candidate import manifest, MOD_INPUTS
from pt_graph import dependencies
from pt_installer import recipe, install
from pt_inputs import ART_ENV, art_python, environment, key, stage_solver, tree
from pt_native_timing import wait_native
from pt_plan import PACK
from pt_baseline import validate_inventory
from pt_snapshot import jar_hash, pinned_jars

RUNTIME = ('smoke', 'dimension-fonts', 'emi-pages', 'industrial-heat', 'overworld-tele-soak', 'tele-soak')
CITY = {'city-bootstrap': ('bootstrap', 'authored_modded'), 'city-vanilla': ('structure', 'vanilla_core'),
        'city-authored': ('structure', 'authored_modded'), 'city-collision': ('collision', 'authored_modded'),
        'city-restart': ('restart', 'authored_modded')}


class PrerequisiteError(ValueError):
    status = 'blocked'


class UnsupportedProfile(PrerequisiteError):
    status = 'unsupported'


class ArtifactDrift(Exception):
    """Unsafe to continue executing; keep completed receipts and interrupt the attempt."""


def failure_first(records, order):
    """Use only the latest actual RC result per suite, never diagnostic credit."""
    if order[:2] != ['server-kit', 'smoke'] or len(set(order)) != len(order):
        raise ValueError('invalid PT gate order or duplicate suite')
    pending = set(order[2:])
    priority = set()
    attempts = (p for p in (records.root / 'attempts').glob('[0-9]*') if p.name.isdigit())
    for attempt in sorted(attempts, key=lambda p: int(p.name), reverse=True):
        if not pending:
            break
        for name in list(pending):
            path = attempt / name / 'result.json'
            if not path.is_file():
                continue
            state = records.get(path.relative_to(records.root))['status']
            if state in ('interrupted', 'inherited'):
                continue
            pending.remove(name)
            if state != 'passed':
                priority.add(name)
                if name.startswith('repo-'):
                    priority.update(prefix + name[5:] for prefix in ('unit-', 'compile-'))
                if name in CITY:
                    priority.add('city-bootstrap')
    # Stable partition retains the unit-before-native and city startup prerequisites.
    return order[:2] + sorted(order[2:], key=lambda name: name not in priority)


def suites(graph, policy=None, records=None):
    reviews = policy['reviewed'] if policy else {}
    repositories = ['repo-' + m['modId'] for m in graph.values()]
    native = [n for n in repositories if reviews.get(n, {}).get('native')]
    # Native aggregate tasks can depend on the JVM tests. Run an independent unit
    # lane first so a failed fixture never erases the completed deterministic evidence.
    early = [('compile-' if reviews[n].get('pre_native') == 'compileJava' else 'unit-') + n[5:] for n in native]
    order = (['server-kit', 'smoke', 'pack-unit', 'recipes'] + early +
             [n for n in repositories if n not in native] + native + list(CITY) + list(RUNTIME[1:]))
    return failure_first(records, order) if records else order


def inputs_for(name, graph, commits, hashes, pair, environment_key, policy):
    # All unresolved dependencies expand to the entire cohort. A reviewed mapping
    # can narrow repository suites, never runtime distribution identity by default.
    by_id = {m['modId']: n for n, m in graph.items()}
    selected = set(graph)
    # The full policy remains authenticated by the attempt summary. Invalidate a
    # lane on changes to its own contract or resolved closure, not unrelated reviews.
    # Unknown future policy fields are global until explicitly classified.
    contract = {k: v for k, v in policy.items() if k not in ('reviewed', 'reviewed_language_only', 'resolutions')}
    if name.startswith(('unit-', 'compile-', 'repo-')):
        mid = name.split('-', 1)[1]
        selected = dependencies(by_id[mid], graph, commits, policy)
        contract['owner'] = policy['reviewed'].get('repo-' + mid)
    inputs = {'suite': name, 'policy': key(contract), 'environment': environment_key,
              'dependencies': {n: [commits[n], hashes[n]] for n in sorted(selected)}}
    if name in RUNTIME or name == 'server-kit':
        inputs['distribution'] = [pair['client_sha256'], pair['server_sha256']]
    return inputs


def run(command, cwd, env, log, *, watch=None):
    with log.open('xb') as stream, subprocess.Popen(
            command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT) as process:
        try:
            rc = wait_native(process, *watch, log.parent) if watch else process.wait()
        except BaseException:
            process.kill()
            raise
    if rc < 0 or rc in (130, 143):
        raise KeyboardInterrupt
    if rc:
        raise ValueError(f'command failed ({rc}): {log}')


def gradle(env, offline):
    init = env.get('GC_PT_GRADLE_INIT')
    owner = (['python3', '-B', str(Path(env['GC_PT_RELEASE_ROOT']) / 'scripts/pt_workers.py')]
             if env.get('GC_PT_WORKERS') else
             ['flock', '--wait', '1800', str(Path.home() / '.tmp/better-content-gradle.lock')])
    return [*owner, './gradlew',
            '--no-daemon', '--max-workers=2', '-Pkotlin.compiler.execution.strategy=in-process',
            '--continue', *(['--build-cache'] if env.get('GC_PT_COMPILE_CACHE') else ['--no-build-cache', '--rerun-tasks']),
            *(['--offline'] if offline else []), *(['-I', init] if init else [])]


# This project's test source sets contain JavaExec entry points, not JUnit cases.
# Bind each program to its own completion witness; :test and verifyGeneration alone
# can both succeed without any JUnit XML or native acceptance.
CITY_PROGRAMS = {
    'planner:plannerSafetyUnits': r'Planner safety units: 5 passed',
    'runFixtureCellsTest': r'Fixture cell units: 3 passed',
    'runFixtureTemplateBoundsUnit': r'Fixture rotated-corner bounds unit passed',
    'runMetropolisScenesUnit': r'All 32 seed-bound camera poses are distinct, excluding ID and kind',
    'runWalkTransitionsTest': r'Walk transition units: 4 passed',
    'planner:contracts': r'PASS planner contracts: [1-9]\d* assertions; 32 seeds;',
    'planner:fluidInterfaceContracts': r'PASS fluid-interface selection: [1-9]\d* assertions;',
    'planner:hullContracts': r'PASS complete dry-envelope adjacency: [1-9]\d* air cells, six faces;',
    'planner:metropolisContracts': r'PASS metropolis candidate: [1-9]\d* assertions, 40 seeds x 3 regions;',
    'planner:metropolisJourneyContracts': r'PASS pure metropolis journey intentions checks=[1-9]\d* native_traversal=false',
    'planner:metropolisSupportContracts': r'MetropolisSupportContracts PASS checks=[1-9]\d* cells=',
    'authoredPaletteContracts': r'PASS AuthoredPaletteContracts: [1-9]\d* pure checks; native registry/physics NOT RUN',
}


def city_programs(repo, text):
    sources = {str(p.relative_to(repo / 'src/test')) for p in (repo / 'src/test').rglob('*') if p.is_file()}
    programs = {'AuthoredPaletteContracts'} | {task[3:] for task in CITY_PROGRAMS if task.startswith('run')}
    if sources != {f'java/com/goodcontent/underwatercity/{name}.java' for name in programs}:
        raise UnsupportedProfile('review changed Underwater City test source population')
    for task, witness in CITY_PROGRAMS.items():
        if (not re.search(rf'^> Task :{task}\s*$', text, re.M) or
                not re.search('^' + witness, text, re.M)):
            raise ValueError(f'missing executed Underwater City contract: {task}')


def city_planner_evidence(prior, native_logs=()):
    # Only actual repository execution in this Checks instance can supply prior.
    # Never turn an inherited pass, a standalone invocation or a failed program
    # into eligibility for a later native run.
    log, digest = prior
    if not log.is_file() or jar_hash(log) != digest:
        raise ArtifactDrift('City planner repository evidence changed')
    for path in native_logs:
        text = path.read_text(errors='replace')
        for task, witness in CITY_PROGRAMS.items():
            if not task.startswith('planner:'):
                continue
            outcomes = re.findall(rf'^> Task :{task}([^\n]*)$', text, re.M)
            if outcomes != [' UP-TO-DATE'] and not (outcomes == [''] and re.search('^' + witness, text, re.M)):
                raise ValueError(f'unverified City planner prerequisite: {task}')
    return log


def prepare_village_walls_fixture(repo):
    # These native cases require dry columns and an empty village search area.
    # A random ocean skips wall placement; its failure lectern then becomes a POI.
    settings = {'biome': 'minecraft:plains', 'lakes': False, 'features': False,
                'structure_overrides': [], 'layers': [
                    {'block': 'minecraft:bedrock', 'height': 1},
                    {'block': 'minecraft:dirt', 'height': 2},
                    {'block': 'minecraft:grass_block', 'height': 1}]}
    directory = repo / 'run-gametest'
    directory.mkdir(exist_ok=True)
    with (directory / 'server.properties').open('x') as stream:
        stream.write('level-type=minecraft:flat\ngenerate-structures=false\nlevel-seed=0\n')
        stream.write('generator-settings=' + json.dumps(settings, separators=(',', ':')) + '\n')


def prepare_fission_fixture(repo):
    # This isolated userdev classpath has Create and PowerGrid but not the pack's
    # Registrate transaction mixin. Serialize only Forge's construction phase to
    # keep pending callback registration and transfer from racing in this fixture.
    config = repo / 'run/gameTestServer/config/fml.toml'
    config.parent.mkdir(parents=True, exist_ok=True)
    with config.open('x') as stream:
        stream.write('maxThreads = 1\n')


def can_share_unit(native, expected, definition):
    # Coverage guards inspect this invocation's :test outcome and JaCoCo data.
    # Prior XML cannot supply either, even for identical sources.
    return bool(native) and 'test' not in expected and 'verifyCoverageInputs' not in definition


def machine_owner_evidence(unit_log, native_log):
    # Only a complete fresh chain or an exact all-four match is valid. The
    # caller rehashes the original log and XML before and after execution.
    previous = unit_log.read_text(errors='replace')
    current = native_log.read_text(errors='replace')
    verified = re.findall(r'^PT_MACHINE_OWNER_TREES_VERIFIED ([0-9a-f]{64})$', current, re.M)
    if verified and (len(verified) != 1 or verified != re.findall(
            r'^PT_MACHINE_OWNER_TREES ([0-9a-f]{64})$', previous, re.M)):
        raise ArtifactDrift('Machine Parts sibling fingerprint mismatch')
    for owner in ('SpiceApi', 'WaterApi', 'IndustrialHeat', 'RailBeetle'):
        pattern = rf'^> Task :compile{owner}Owner([^\n]*)$'
        if (re.findall(pattern, previous, re.M) != [''] or
                re.findall(pattern, current, re.M) != ([' SKIPPED'] if verified else [''])):
            raise ValueError(f'unverified Machine Parts owner: {owner}')


def results(repo, log, native, expected, *, compile_only=False, unit_proofs=None):
    text = log.read_text(errors='replace')
    if 'BUILD SUCCESSFUL' not in text or 'Failed to start the minecraft server' in text:
        raise ValueError('missing completed build or server failed to start')
    if compile_only and 'ptVerifyCompiledMain' in expected:
        # A cached status alone is not evidence. Require a fresh local check of
        # the signed class inventory, including a positive class population.
        restored = re.findall(r'^PT_MAIN_VERIFIED :compileJava$', text, re.M)
        mode = 'restored' if restored else 'executed'
        status = ' SKIPPED' if restored else ''
        witnesses = re.findall(r'^PT_COMPILE_WITNESS ([^\n]*)$', text, re.M)
        if (len(restored) > 1 or re.findall(r'^> Task :compileJava([^\n]*)$', text, re.M) != [status]
                or len(witnesses) != 1 or not re.fullmatch(rf'{mode} [1-9][0-9]*', witnesses[0])):
            raise ValueError('missing or ambiguous Java compilation witness')
    for task in expected:
        if not re.search(rf'^> Task :{re.escape(task)}\s*$', text, re.M):
            raise ValueError(f'no executed {task} task in fresh log')
    if native:
        counts = re.findall(r'All (\d+) required tests passed', text)
        profile = native if isinstance(native, dict) else {}
        if (len(counts) < profile.get('profiles', 1) or min(map(int, counts)) < profile.get('minimum', 1)
                or re.search(r'\d+ required tests failed', text)):
            raise ValueError(f'missing or incomplete required native summary: {counts}, expected {profile}')
        if second := profile.get('second_task'):
            runs = re.split(rf'^> Task :{re.escape(second)}\s*$', text, flags=re.M)
            if len(runs) != 2 or not all(re.search(r'All \d+ required tests passed', run) for run in runs):
                raise ValueError(f'missing separate native evidence before and after {second}')
    xml = list((repo / 'build/test-results').glob('*/TEST-*.xml'))
    try:
        cases = [case for path in xml for case in ElementTree.parse(path).iter('testcase')]
    except ElementTree.ParseError as error:
        raise ValueError('invalid JUnit evidence') from error
    if any(case.find('failure') is not None or case.find('error') is not None for case in cases):
        raise ValueError('JUnit failure in retained test evidence')
    witnesses = []
    if 'nativeWitnessTest' in expected:
        # The root :test reports can be from the earlier unit lane. They cannot
        # establish that the separate witness JVM started or ran its controls.
        if text.index('> Task :nativeWitnessTest\n') > text.index('> Task :runGameTestServer\n'):
            raise ValueError('Rail Beetle witness JVM must run before the native server')
        witnesses = [p for p in xml if p.parent.name == 'nativeWitnessTest']
        witness_cases = [case for path in witnesses for case in ElementTree.parse(path).iter('testcase')]
        executed = {(c.get('classname'), c.get('name')) for c in witness_cases if c.find('skipped') is None}
        if len(executed) < 59 or len(executed) != len(witness_cases):
            raise ValueError('incomplete Rail Beetle witness tests')
    if repo.name == 'underwater-city-dimension' and 'verifyGeneration' in expected:
        city_programs(repo, text)
    elif compile_only:
        # ForgeGradle creates empty test directories even in a clean Goety clone.
        if any(p.is_file() for p in (repo / 'src/test').rglob('*')) or xml:
            raise UnsupportedProfile('new JVM inputs in compile-only profile; review test coverage')
    elif unit_proofs:
        # The native lane must retain the exact earlier invocation and copied XML.
        if not re.search(r'^> Task :test SKIPPED\s*$', text, re.M):
            raise ValueError('native aggregate did not preserve the split unit task boundary')
        if any(not p.is_file() or jar_hash(p) != sha for p, sha in unit_proofs.items()):
            raise ArtifactDrift('unit evidence changed during native verification')
        return [*unit_proofs, *witnesses]
    elif (repo / 'src/test').is_dir() and (not re.search(r'^> Task :test\s*$', text, re.M)
            or not any(case.find('skipped') is None for case in cases)):
        raise ValueError('test sources present without executed JUnit evidence')
    return xml


def city_proofs(root, scenario, palette):
    receipt = root / 'metropolis-native-result.json'
    doc = json.loads(receipt.read_text())
    result = doc['result']
    if doc['schema'] != 1 or doc['human_acceptance'] is not False or result['scenario'] != scenario:
        raise ValueError('wrong metropolis scenario or evidence scope')
    profiles = [('restart-write', result['writer']), ('restart-read', result['reader'])] if scenario == 'restart' else [(scenario, result)]
    proofs = [receipt]
    for phase, row in profiles:
        log = Path(row['log'])
        if (row['scenario'] != phase or row['seed'] != '7182' or row['palette_profile'] != palette
                or row['wrapper_acceptance'] is not True or not log.resolve().is_relative_to(root.resolve())
                or log.name != f'metropolis-{phase}.log' or jar_hash(log) != row['log_sha256']):
            raise ValueError(f'unbound metropolis evidence for {phase}')
        proofs.append(log)
    return proofs


def celestial_providers(work, stage):
    # Two owners resolve the retired API from the same flatDir as their runtime
    # providers. Never put the fixture into the common stage, pack or client ZIP.
    name = 'better-celestial-events-0.1.0.jar'
    expected = json.loads((work / PACK / 'gradle/pt-inputs.json').read_text())['fixtures'][name]
    target = work / 'celestial-compile-only'
    if not target.exists():
        shutil.copytree(stage, target)
        if (target / name).exists():
            raise ArtifactDrift('compile fixture would override a runtime provider')
        shutil.copy2(work / 'inputs/fixtures' / name, target / name)
    members = {p.name: jar_hash(p) for p in stage.iterdir()}
    if {p.name: jar_hash(p) for p in target.iterdir()} != {**members, name: expected}:
        raise ArtifactDrift('Celestial compile-only provider set changed')
    return target


def require_live_grout(pack, inventory):
    # Source VM checks cannot catch a Rhino exception that leaves vanilla routes intact.
    palette = json.loads((pack / 'kubejs/data/kubejs/tags/items/grout_linings.json').read_text())['values']
    loaded = json.loads(inventory.read_bytes())
    recipes = set(loaded['recipes_network_base64'])
    tags = loaded['registries']['minecraft:item']['tags']
    prefix = 'kubejs:hand_workshop/grout/'
    expected = {prefix + 'seared_brick', prefix + 'seared_brick_blasting'}
    bits = [1 << i for i in range((len(palette) - 1).bit_length())]
    expected.update(f'{prefix}linings_{low}_{high}_{flip}' for high in bits for low in bits if low < high
                    for flip in (0, 1))
    mills = {'kubejs:grout_milling/' + rock.replace(':', '/') for rock in palette}
    if (set(tags['kubejs:grout_linings']) != set(palette) or not mills <= recipes or
            {r for r in recipes if r.startswith(prefix)} != expected or
            recipes.intersection({'tconstruct:smeltery/seared/grout', 'tconstruct:smeltery/seared/grout_multiple'})):
        raise ValueError(f'live grout recipe contract failed: {len(expected - recipes)} missing workshop routes, '
                         f'{len(mills - recipes)} missing mills')


def bind_metadata(pack, item):
    # freeze() intentionally starts with the committed baseline index. Once we
    # stage the candidate JARs, test the exact refreshed metadata, not that baseline.
    source = Path(item['work']) / PACK
    for name in ('index.toml', 'pack.toml'):
        path = source / name
        expected = item['proofs'][str(path)]
        if jar_hash(path) != expected:
            raise ValueError(f'candidate metadata drift: {name}')
        shutil.copy2(path, pack / name)
        if jar_hash(pack / name) != expected:
            raise ValueError(f'metadata changed during staging: {name}')
    index = tomllib.loads((pack / 'pack.toml').read_text())['index']
    if (index['file'], index['hash-format'], index['hash']) != ('index.toml', 'sha256', jar_hash(pack / 'index.toml')):
        raise ValueError('candidate Packwiz index hash mismatch')
    for relative, digest in pinned_jars(pack).items():
        if jar_hash(pack / relative) != digest:
            raise ValueError(f'candidate Packwiz pin mismatch: {relative}')


class Checks:
    def __init__(self, work, item, offline, test_filter=None):
        self.test_filter = test_filter
        self.work, self.item, self.offline = work, item, offline
        self.completed_units = {}
        self.city_planner = None
        self.workers = {}
        self.celestial_lock = threading.Lock()
        self.pack = work / PACK
        self.graph = manifest(self.pack)
        self.reviews = json.loads((self.pack / 'gradle/pt-policy.json').read_text())['reviewed']
        self.by_id = {m['modId']: work / 'mod_source' / n for n, m in self.graph.items()}
        self.env = environment(work)
        try:
            self.solver = stage_solver(work)
            self.solver_error = None
        except (ValueError, OSError) as error:
            self.solver_error = str(error)
            print('PowerGrid native prerequisite blocked:', error, flush=True)
        self.stage = work / 'providers'
        self.stage.mkdir()
        for n, row in self.graph.items():
            component = item['components'][n]
            file = self.stage / row['artifact']
            shutil.copy2(component['artifact'], file)
            if jar_hash(file) != component['sha256']:
                raise ValueError(f'provider drift: {n}')
            shutil.copy2(file, self.pack / 'mods' / file.name)
        bind_metadata(self.pack, item)
        self.env.update(BC_CUSTOM_MOD_JAR_DIR=str(self.stage), BC_CANONICAL_PACK_ROOT=str(self.pack))
        self.provider_key = tree(self.stage)
        for mod_id in MOD_INPUTS['typedProviders']:
            repo = self.by_id[mod_id]
            target = repo / 'build/classes/java/main'
            source = Path(item.get('typed_work', item['work'])) / 'mod_source' / repo.name / 'build/classes/java/main'
            if tree(source) != item['typed'][repo.name]:
                raise ValueError(f'typed provider changed: {mod_id}')
            dest = work / 'typed' / mod_id
            shutil.copytree(source, dest)
            if not target.exists():
                shutil.copytree(dest, target)

    def repository(self, mid, log, unit=False):
        repo = self.by_id[mid]
        env = {**self.env, **self.workers}
        review = self.reviews.get('repo-' + mid, {})
        compile_only = review.get('pre_native') == 'compileJava'
        # The Goety lane has no JUnit tests. It must freshly verify signed,
        # nonempty production classes or execute the real compiler on a miss.
        cache = getattr(self, 'compiler_cache', None)
        if unit and compile_only:
            env['GC_PT_COMPILE_WITNESS'] = str(repo.resolve())
        dest = cache.prepare(repo.name, env) if cache and not (unit and compile_only) else None
        args = gradle(env, self.offline)
        providers = self.work / 'typed'
        props = {}
        if mid in ('water_collection', 'auto_fading_survival_hud'):
            props['physiologyCompileClasses'] = providers / 'nutrition_and_metabolism'
        if mid in ('spices_and_seasoning', 'water_collection', 'machine_parts'):
            props['kaleidoscopeJar'] = self.work / '.cache/bc/packwiz-downloads/mods/kaleidoscopecookery-1.7.0-forge-mc1.20.1.jar'
        if mid in ('water_collection', 'heat_pipes', 'nutrition_and_metabolism'):
            props['typedSpiceCompileClasses'] = providers / 'spices_and_seasoning'
        if mid in ('heat_pipes', 'nutrition_and_metabolism'):
            props['typedWaterCompileClasses'] = providers / 'water_collection'
        if mid in ('water_collection', 'nutrition_and_metabolism'):
            props['gameplayNoticesRuntimeJar'] = self.stage / self.graph[self.by_id['hud_notifications'].name]['artifact']
        if mid == 'nutrition_and_metabolism':
            props['spicyFarmersProviderJar'] = self.stage / self.graph[self.by_id['spices_and_seasoning'].name]['artifact']
        if mid == 'lineage':
            fixtures = self.work / 'world-axiom-compile-only'
            fixtures.mkdir(exist_ok=True)
            for pid in MOD_INPUTS['lineageProviders']:
                shutil.copy2(self.stage / self.graph[self.by_id[pid].name]['artifact'], fixtures)
            for file in (self.work / 'inputs/fixtures').glob('*.jar'):
                shutil.copy2(file, fixtures)
            shutil.copy2(self.work / '.cache/bc/packwiz-downloads/mods/lodestone-1.20.1-1.6.4.1.jar', fixtures)
            env['BC_WORLD_AXIOM_COMPILE_JAR_DIR'] = str(fixtures)
        if mid == 'visible_foraging':
            (repo / 'run-gametest').mkdir(exist_ok=True)
            (repo / 'run-gametest/eula.txt').write_text('eula=true\n')
        if mid in ('timed_expeditions', 'spirit_shard_trading'):
            with self.celestial_lock:
                env['BC_CUSTOM_MOD_JAR_DIR'] = str(celestial_providers(self.work, self.stage))
            prop = 'celestialRuntime' if mid == 'spirit_shard_trading' else 'dimensionDrinkIncludeCelestialRuntime'
            props[prop] = 'false'
        if mid == 'timed_expeditions':
            props['dimensionDrinkGameTestSelection'] = 'all'
        if mid == 'spices_and_seasoning':
            props['acceptFixtureEula'] = 'true'
        if mid == 'ore_deposits' and not unit:
            props['artPython'] = art_python()
            env.update(ART_ENV)
        if mid == 'underwater_city':
            env['ABYSSAL_WORK_ROOT'] = str(self.work / 'city-unit')
            env['GC_PT_CITY_COHORT'] = str(self.work)
            args.extend(['-I', str(self.pack / 'scripts/pt-city.gradle')])
        if mid == 'village_walls' and not unit:
            prepare_village_walls_fixture(repo)
        if mid == 'fission_reactors' and not unit:
            prepare_fission_fixture(repo)
        if mid in ('powered_chunk_loaders', 'fission_reactors') and not unit:
            if self.solver_error:
                raise PrerequisiteError(self.solver_error)
            pin = json.loads((self.pack / 'gradle/pt-inputs.json').read_text())['powergrid']['libpowergridNative7.so']
            if jar_hash(self.solver / 'libpowergridNative7.so') != pin:
                raise ArtifactDrift('native solver changed after preflight')
            env['LD_LIBRARY_PATH'] = str(self.solver)
        definition = next(repo.glob('build.gradle*')).read_text()
        if unit:
            expected = ['ptVerifyCompiledMain' if compile_only else 'test']
        else:
            expected = [t for t in self.graph[repo.name]['tasks'] if t != 'stageRuntimeJar']
        native = None if unit else review.get('native')
        if mid == 'ore_deposits' and not unit:
            expected.append('verifyBodyArt')
        if native:
            # verifyFull is not guaranteed to run native tests (e.g. Ore Deposits).
            expected.append(native['task'])
            if mid == 'rail_beetle':
                # Start the independent witness JVM before the large world save,
                # not immediately after shutdown with all its writeback pending.
                expected.insert(0, 'nativeWitnessTest')
            args.extend(['-I', str(self.pack / 'scripts/pt-verification.gradle')])
        elif not unit and mid not in ('auto_fading_survival_hud', 'underwater_city') and any(
                word in definition for word in ('runGameTestServer', 'headlessGameTest')):
            raise UnsupportedProfile(f'unmapped native task: {mid}; review the suite before qualification')
        # Exclude only the exact root task already executed in this workspace.
        # Failed, inherited, compile-only or missing unit evidence cannot grant this.
        proofs = self.completed_units.get(mid) if can_share_unit(native, expected, definition) else None
        tasks = [] if unit else ['test', 'check']
        if proofs:
            if any(not p.is_file() or jar_hash(p) != sha for p, sha in proofs.items()):
                raise ArtifactDrift('unit evidence changed before native verification')
            env['GC_PT_COMPLETED_UNIT'] = str(repo.resolve())
            if '--rerun-tasks' in args:
                args.remove('--rerun-tasks')
        if mid == 'machine_parts' and (unit or proofs):
            args.extend(['-I', str(self.pack / 'scripts/pt-machine-owners.gradle')])
            if proofs:
                env['GC_PT_MACHINE_UNIT_LOG'] = str(next(p for p in proofs if p.name == 'execution.log'))
        selection = ['--tests', self.test_filter] if self.test_filter else []
        if selection and (not unit or compile_only):
            raise ValueError('individual tests require a JVM test lane')
        command = args + [f'-P{k}={v}' for k, v in props.items()] + list(dict.fromkeys([*tasks, *expected])) + selection
        run(command, repo, env, log, watch=(repo, log) if native else None)
        xml = results(repo, log, native, expected, compile_only=compile_only, unit_proofs=proofs)
        if 'GC_PT_MACHINE_UNIT_LOG' in env:
            machine_owner_evidence(Path(env['GC_PT_MACHINE_UNIT_LOG']), log)
        if mid == 'underwater_city' and not unit and 'verifyGeneration' in expected:
            self.city_planner = (log, jar_hash(log))
        if mid == 'fission_reactors' and not unit:
            debug = repo / 'run/gameTestServer/logs/debug.log'
            if 'Using 1 threads for parallel mod-loading' not in debug.read_text(errors='replace'):
                raise ValueError('missing serialized Forge fixture startup witness')
            xml.append(debug)
        if dest is not None:
            cache.save(repo.name, dest, log)
        if unit:
            # verifyFull may re-run :test. Keep the first lane's actual evidence immutable.
            copies = []
            for source in xml:
                copy = log.parent / source.relative_to(repo)
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, copy)
                copies.append(copy)
            if copies and not compile_only:
                self.completed_units[mid] = {p: jar_hash(p) for p in [log, *copies]}
            return copies
        return xml

    def verify_providers(self):
        if tree(self.stage) != self.provider_key:
            raise ArtifactDrift('provider directory changed')
        for mid in MOD_INPUTS['typedProviders']:
            if tree(self.work / 'typed' / mid) != self.item['typed'][self.by_id[mid].name]:
                raise ArtifactDrift(f'typed provider changed: {mid}')

    def execute(self, name, log):
        env = self.env.copy()
        self.verify_providers()
        if name.startswith(('repo-', 'unit-', 'compile-')):
            return self.repository(name.split('-', 1)[1], log, not name.startswith('repo-'))
        if name == 'pack-unit':
            # The mod-only Gradle init is not an implicit input to the pack's
            # subprocess command contract tests, even when the outer run is offline.
            env.pop('GC_PT_GRADLE_INIT')
            selection = ['--tests', self.test_filter] if self.test_filter else []
            run(gradle(env, self.offline) + ['test', *selection], self.pack, env, log)
            return results(self.pack, log, False, ['test'])
        if name == 'recipes':
            run(['node', 'scripts/test_tacz_machine_recipes.js'], self.pack, env, log)
            return []
        if name in CITY:
            scenario, palette = CITY[name]
            root = self.work / name
            env.update(ABYSSAL_WORK_ROOT=str(root), ABYSSAL_ACCEPT_EULA='true', ABYSSAL_SHARED_GRADLE_CACHE='true')
            city = self.by_id['underwater_city']
            cache = getattr(self, 'compiler_cache', None)
            dest = cache.prepare(city.name, env) if cache else None
            # The existing City launcher selects pt-city.gradle via the cohort.
            # Without a verified planner proof, use a distinct, non-reusable cohort.
            env['GC_PT_CITY_COHORT'] = str(root)
            planner = self.city_planner if scenario != 'bootstrap' else None
            if planner:
                city_planner_evidence(planner)
                env['GC_PT_CITY_COHORT'] = str(self.work)
                env['GC_PT_CITY_VERIFIED'] = '1'
            run(['python3', 'scripts/run_metropolis_native.py', '--scenario', scenario, '--seed', '7182',
                 '--palette-profile', palette], self.by_id['underwater_city'], env, log,
                watch=(root, root / 'metropolis-structure.log') if scenario == 'structure' else None)
            proofs = city_proofs(root, scenario, palette)
            native_logs = proofs[1:]
            if planner:
                proofs.append(city_planner_evidence(planner, native_logs))
            if dest is not None:
                cache.save(city.name, dest, *native_logs)
            return proofs
        if name not in RUNTIME and name != 'server-kit':
            raise ValueError('unknown runtime suite')
        pair = self.item['pair']
        for side in ('client', 'server'):
            file = Path(pair[side])
            if not file.is_file() or file.is_symlink() or jar_hash(file) != pair[side + '_sha256']:
                raise ArtifactDrift(f'{side} ZIP changed before {name}')
        if name == 'server-kit':
            from pt_publish import scan
            client = Path(pair['client'])
            kit = log.parent / 'server-kit.zip'
            recipe(client, Path(pair['server']), kit)
            scan(client)
            scan(kit)
            with tempfile.TemporaryDirectory(dir=self.work) as temp:
                output = Path(temp) / 'server.zip'
                install(kit, client, self.work / 'inputs', self.work / '.cache/bc/packwiz-downloads', output)
                if jar_hash(output) != pair['server_sha256']:
                    raise ValueError('server kit did not reconstruct the packaged server')
            log.write_text(json.dumps({'kit': jar_hash(kit), 'server': pair['server_sha256'],
                                       'client': pair['client_sha256']}) + '\n')
            return [kit]
        run_id = f'pt-{time.time_ns()}'
        env.update(BC_TEST_RUN_ID=run_id, GC_PT_VALIDATE='1')
        if name == 'industrial-heat':
            env['GC_PT_OFFLINE'] = str(int(self.offline))
        if name == 'smoke':
            env['GC_PT_DUMP'] = run_id
        folder = self.pack / 'generated/test-evidence' / run_id / name
        try:
            run(['./test.main.kts', name, '--client', pair['client'], '--server', pair['server']], self.pack, env, log)
        finally:
            # Retain the real raw run identity even when the JVM failed before a final receipt.
            log.with_suffix('.session').write_text(str(folder))
        result = json.loads((folder / 'run.json').read_text())
        if (result['schema'], result['tier'], result['run_id'], result['status'], result['candidates']) != (
                'bc.session_run.v2', name, run_id, 'passed', pair):
            raise ValueError('invalid runtime receipt')
        if result.get('diagnostic') or result.get('acceptance_eligible') is not True:
            raise ValueError('diagnostic or ineligible result')
        if list((folder / 'tick-stalls').glob('*.error')):
            raise ValueError('tick observer failed')
        proofs = [folder / f for f in ('run.json', 'events.jsonl', 'client.log', 'server.log')]
        if name == 'smoke':
            for side in ('client', 'server'):
                dump = folder / f'pt-{side}.json'
                validate_inventory(dump, side, run_id)
                if side == 'server':
                    require_live_grout(self.pack, dump)
                proofs.append(dump)
        if name == 'industrial-heat':
            proofs += list(folder.rglob('heat-results.json'))
            if len(proofs) != 5:
                raise ValueError('missing or ambiguous Industrial Heat result')
        return proofs
