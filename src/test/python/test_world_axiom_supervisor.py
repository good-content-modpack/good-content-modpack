"""Pure full-wrapper regressions: real shell + projector, fake Forge/archive processes. NOT native acceptance."""
from contextvars import ContextVar
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

PACK = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('axiom_projection', PACK / 'world-axioms.py')
AXIOMS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AXIOMS)
TEMP = Path('/home/dev/.tmp')
TEMP.mkdir(exist_ok=True)
# Every fixture in a test is nested below a root owned by that TestCase.
FIXTURE_WORKSPACE = ContextVar('world_axiom_supervisor_fixture_workspace')


def await_fixture_io():
    """Admission only. The JVM bounds the entire probe, including blocked sync calls."""
    subprocess.run(['sync', '-f', '--', TEMP], check=True)
    device = TEMP.stat().st_dev
    stats = Path(f'/sys/dev/block/{os.major(device)}:{os.minor(device)}/stat')
    # Weighted milliseconds include queued requests. Observe the fixture volume,
    # not unrelated drives, without forcing more global journal commits.
    if not stats.is_file():
        print('No block statistics for fixture volume; preflush only', flush=True)
        return
    previous = int(stats.read_text().split()[10])
    ready = 0
    while ready < 3:
        start = time.monotonic()
        time.sleep(1)
        current = int(stats.read_text().split()[10])
        depth = (current - previous) / (1000 * (time.monotonic() - start))
        previous = current
        ready = ready + 1 if 0 <= depth < 1 else 0
        print(f'fixture device mean queue: {depth:.2f}; ready {ready}/3', flush=True)


def run_isolated_fixture(command, *, env, cwd, output, timeout=120):
    """Stop only this disposable process group, including children of an exited supervisor."""
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, text=True, stdout=output, stderr=output,
                               env=env, cwd=cwd, start_new_session=True)
    try:
        deadline = time.monotonic() + timeout
        # Observe exit without reaping; the leader PID still reserves the
        # group identity while cleanup signals any abandoned mock children.
        while os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG) is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(command, timeout)
            time.sleep(min(0.02, remaining))
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        finally:
            process.wait(timeout=5)
    return subprocess.CompletedProcess(command, process.returncode)


class SupervisorFixture:
    def __init__(self, mode='success', laws=True, deep=False):
        self.root = Path(tempfile.mkdtemp(prefix='fixture-', dir=FIXTURE_WORKSPACE.get()))
        self.mode = mode
        self.control = self.root / '.lineage/control'
        self.control.mkdir(parents=True)
        for directory in ('mods', 'config', 'world/data/lineage'):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        for name in ('lineage-world-succession-and-inheritance-server.sh', 'world-axioms.py'):
            shutil.copy2(PACK / name, self.root / name)
        (self.root / 'mods/lineage-world-succession-and-inheritance-fixture.jar').write_bytes(b'PROCESS MOCK ONLY')
        (self.root / 'config/lineage-biomes.txt').write_text('minecraft:plains\n')
        (self.root / 'server.properties').write_text('level-name=world\nlevel-seed=7\nlevel-type=minecraft:normal\n')
        (self.root / 'world/level.dat').write_bytes(b'MOCK OLD LEVEL DATA')
        self.tsv(self.root / '.lineage/lineage-v5.tsv', 'BC_PRESTIGE_LINEAGE_V5',
                 lineage='lineage-test', total_prestiges=0, generation=0)
        identity = dict(lineage='lineage-test', base_generation=0, transaction='tx-test', world='world', old_seed=7,
                        biome_1='minecraft:plains', biome_2='-', biome_3='-')
        reset = self.control / 'reset-request-v5.tsv'
        self.tsv(reset, 'BC_PRESTIGE_RESET_V5', state='committed', **identity, seed_mode='random')
        # Most scenarios begin after an already stopped mock source. The tests
        # exercising the source process itself invalidate this synthetic proof.
        nonce = 'a' * 32
        self.tsv(self.control / 'source-forge-run-v1.tsv', 'BC_PRESTIGE_SOURCE_FORGE_RUN_V1',
                 nonce=nonce, lineage='lineage-test', generation=0, world='world')
        self.tsv(self.control / 'source-clean-reset-exit-v1.tsv', 'BC_PRESTIGE_CLEAN_SOURCE_EXIT_V1',
                 nonce=nonce, reset_sha256=hashlib.sha256(reset.read_bytes()).hexdigest())
        self.tsv(self.root / 'world/data/lineage/reset-binding-v5.tsv', 'BC_PRESTIGE_WORLD_BINDING_V5', **identity)
        self.tsv(self.control / 'reset-perks-v2.tsv', 'BC_PRESTIGE_RESET_PERKS_V2', lineage='lineage-test', base_generation=0,
                 target_generation=1, transaction='tx-test', perks='biome_selection', biome_1='minecraft:plains', biome_2='-', biome_3='-')
        build = dict(schema='world_axioms_v1', phase='committed', lineage='lineage-test', base_generation=0, revision=0,
                     transaction='tx-test', source_world='world', selected=[], configuration={}, payloads={}, nominators={})
        if deep:
            build['selected'] = ['deep_compact']
            build['configuration'] = {'deep_compact': AXIOMS.config('deep_compact', {'band': 'shallow'})}
            # Synthetic owner-jar input exercises the REAL projection CLI, not native ore generation.
            native = {'feature': 'ore_deposits:copper_bloom', 'placement': [
                {'type': 'minecraft:count', 'count': 3},
                {'type': 'minecraft:height_range', 'height': {'type': 'minecraft:uniform',
                 'min_inclusive': {'absolute': -48}, 'max_inclusive': {'absolute': 16}}}]}
            with zipfile.ZipFile(self.root / 'mods/ore-deposits-and-surface-samples-fixture.jar', 'w') as jar:
                for variant in ('home', 'echo'):
                    jar.writestr('data/ore_deposits/worldgen/placed_feature/copper_bloom_' + variant + '.json', json.dumps(native))
        build['sha256'] = hashlib.sha256(AXIOMS.compact(build)).hexdigest()
        self.build = build
        if laws:
            (self.control / 'world-axiom-reset-v1.json').write_bytes(AXIOMS.encoded(build))
        for name in ('world-axiom-draft-v1.json', 'world-axiom-staged-v1.json'):
            (self.control / name).write_text('draft evidence\n')
        self.java = self.root / 'java-mock'
        self.java.write_text('''#!/usr/bin/env python3
import pathlib,sys,zipfile
args=sys.argv[1:]
if args==['-version']:
 print('openjdk version "17.0.17"',file=sys.stderr)
elif len(args)>5 and args[3]=='manifest':
 pathlib.Path(args[5]).write_text('MOCK ARCHIVE MANIFEST - NOT NATIVE VERIFICATION\\n')
elif len(args)>4 and args[3]=='verify-against' and not zipfile.is_zipfile(args[4]):
 raise SystemExit('mock archive verification rejected non-ZIP input')
''')
        self.java.chmod(0o755)
        launcher = self.root / 'run-forge.sh'
        launcher.write_text('''#!/usr/bin/env python3
import json,os,pathlib,time
root=pathlib.Path(__file__).parent
control=root/'.lineage/control'
request=control/'successor-request-v5.tsv'
with (root/'boots.jsonl').open('a') as out:
 out.write(json.dumps({'successor':request.exists(),'cwd':str(pathlib.Path.cwd()),'runtime':json.loads((root/'kubejs/config/world_axioms_runtime.json').read_text())})+'\\n')
if not request.exists():
 held=control/'held-source-reset'
 if held.is_file(): held.replace(control/'reset-request-v5.tsv')
 raise SystemExit(0)
values=dict(line.split('\\t',1) for line in request.read_text().splitlines()[1:])
def publish(path,text):
 partial=path.with_suffix(path.suffix+'.mock-partial')
 partial.write_text(text)
 partial.replace(path)
def tsv(path,magic,pairs): publish(path,magic+'\\n'+''.join(k+'\\t'+str(v)+'\\n' for k,v in pairs))
world=root/'world'
assert (world/'data/lineage/world-axioms-v1.json').is_file(), 'prepare must precede Forge boot'
(world/'level.dat').write_bytes(b'MOCK NEW LEVEL DATA')
mode=os.environ.get('MOCK_MODE','success')
pairs=[('lineage',values['lineage']),('base_generation',values['base_generation']),('target_generation',values['target_generation']),
 ('transaction',values['transaction']),('successor_seed',values['successor_seed']),('actual_seed',values['successor_seed']),
 ('requested_biome_1',values['biome_1']),('requested_biome_2',values['biome_2']),('requested_biome_3',values['biome_3']),
 ('resolved_biome',values['biome_1']),('actual_biome',values['biome_1']),('attempt',values['attempt']),('world','world'),
 ('level_dat','true'),('fresh_players','true'),('status','healthy')]
if mode!='missing_legacy_health': tsv(control/'health-result-v5.tsv','BC_PRESTIGE_HEALTH_V5',pairs)
tsv(control/'perk-health-v3.tsv','BC_PRESTIGE_PERK_HEALTH_V3',[
 ('lineage',values['lineage']),('base_generation',values['base_generation']),('target_generation',values['target_generation']),
 ('transaction',values['transaction']),('attempt',values['attempt']),('resolved_biome',values['biome_1']),('spawn_x',0),('spawn_y',80),('spawn_z',0)])
build=json.loads((world/'data/lineage/world-axioms-v1.json').read_text())
health=dict(schema='world_axiom_health_v1',status='healthy',lineage=build['lineage'],transaction=build['transaction'],
 generation=build['base_generation']+1,build_sha256=build['sha256'])
if mode=='bad_axiom_digest': health['build_sha256']='0'*64
if mode!='missing_axiom_health' and not (mode=='retry_success' and values['attempt']=='1'): publish(control/'world-axiom-health-v1.json', json.dumps(health)+'\\n')
if values['attempt']=='1' and mode in ('change_health_during_dwell', 'remove_level_during_dwell'):
 time.sleep(2)
 if mode=='change_health_during_dwell':
  perk=control/'perk-health-v3.tsv'
  publish(perk,perk.read_text().replace('spawn_y\\t80', 'spawn_y\\t81'))
 else: (world/'level.dat').unlink()
while request.exists() and not (control/'shutdown-request-v5.tsv').exists(): time.sleep(0.02)
''')
        launcher.chmod(0o755)

    @staticmethod
    def tsv(path, magic, **values):
        path.write_text(magic + '\n' + ''.join(str(k) + '\t' + str(v) + '\n' for k, v in values.items()))

    def environment(self, interrupt=None, **overrides):
        env = os.environ.copy()
        env.update(BC_JAVA=str(self.java), PRESTIGE_HEALTH_TIMEOUT_SECONDS='3', PRESTIGE_HEALTH_STABILITY_SECONDS='0',
                   PRESTIGE_MIN_FREE_RESERVE_BYTES='1', MOCK_MODE=self.mode, TMPDIR=str(TEMP))
        if interrupt:
            env['PRESTIGE_TEST_INTERRUPT_AT'] = interrupt
        else:
            env.pop('PRESTIGE_TEST_INTERRUPT_AT', None)
        env.update(overrides)
        return env

    @property
    def command(self):
        return ['bash', str(self.root / 'lineage-world-succession-and-inheritance-server.sh')]

    def run(self, interrupt=None, *, cwd=None, **env):
        invocation = self.root / ('invocation-' + str(len(list(self.root.glob('invocation-*.log')))) + '.log')
        started = time.monotonic()
        try:
            with invocation.open('w') as output:
                result = run_isolated_fixture(self.command, env=self.environment(interrupt, **env), cwd=cwd, output=output)
        except subprocess.TimeoutExpired as error:
            # The test owner cleans its temporary root, and the batch watchdog
            # can fire before unittest prints its final traceback. Emit now.
            print(f'{self.mode}: {error}\n{invocation.read_text(errors="replace")[-2048:]}',
                  file=sys.stderr, flush=True)
            raise
        print(f'{self.mode}: supervisor exit {result.returncode} after {time.monotonic()-started:.2f}s',
              file=sys.stderr, flush=True)
        result.stdout = ''
        result.stderr = invocation.read_text()
        with (self.root / 'test-invocations.log').open('a') as log:
            log.write(f'EXIT {result.returncode} INTERRUPT {interrupt}\n{result.stdout}\n{result.stderr}\n')
        return result

    @property
    def tx(self):
        return self.root / '.lineage/transactions/tx-test'

    def generation(self):
        return (self.root / '.lineage/lineage-v5.tsv').read_text().splitlines()[-1]


class WorldAxiomSupervisorTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(prefix='world-axiom-supervisor-', dir=TEMP))
        token = FIXTURE_WORKSPACE.set(root)
        self.addCleanup(FIXTURE_WORKSPACE.reset, token)

    def test_corrupt_archive_never_displaces_an_occupied_canonical_path(self):
        for phase, occupant in (('world-staged', 'directory'), ('world-staged', 'dangling-link'),
                                ('attempt-8-running', 'inhabited-successor')):
            with self.subTest(phase=phase, occupant=occupant):
                fixture = SupervisorFixture()
                self.addCleanup(shutil.rmtree, fixture.root)
                setup = fixture.run('world-staged')
                self.assertEqual(86, setup.returncode, setup.stderr)
                journal = fixture.tx / 'phase-v2.tsv'
                fixture.tsv(journal, 'BC_PRESTIGE_TRANSACTION_PHASE_V2', transaction='tx-test', phase=phase)
                archive = fixture.root / '.lineage/archives/lineage-test-p000001-tx-test.zip'
                archive.write_bytes(b'corrupt ZIP fixture')
                canonical = fixture.root / 'world'
                if occupant == 'dangling-link':
                    canonical.symlink_to(fixture.root / 'missing-world')
                else:
                    canonical.mkdir()
                    (canonical / 'level.dat').write_bytes(b'CANONICAL SAVE, DO NOT MOVE')
                    if occupant == 'inhabited-successor':
                        (canonical / 'playerdata').mkdir()
                        (canonical / 'playerdata/player.dat').write_bytes(b'PLAYER PROGRESS')
                props = fixture.root / 'server.properties'
                props.write_text('level-name=world\nlevel-seed=999\nlevel-type=minecraft:normal\n')
                previous = {path: path.read_bytes() for path in (props, journal, archive,
                            fixture.tx / 'archive-input/world/level.dat', fixture.control / 'reset-request-v5.tsv')}
                result = fixture.run()
                self.assertEqual(1, result.returncode, result.stderr)
                if occupant == 'dangling-link':
                    self.assertIn('Symlink path forbidden', result.stderr)
                else:
                    self.assertIn('archive failed strict production verification', result.stderr)
                    self.assertIn('canonical world path is occupied' if phase == 'world-staged'
                                  else 'preserving both worlds for recovery', result.stderr)
                self.assertEqual(previous, {path: path.read_bytes() for path in previous})
                if occupant == 'dangling-link':
                    self.assertEqual(fixture.root / 'missing-world', canonical.readlink())
                else:
                    self.assertEqual(b'CANONICAL SAVE, DO NOT MOVE', (canonical / 'level.dat').read_bytes())
                    if occupant == 'inhabited-successor':
                        self.assertEqual(b'PLAYER PROGRESS', (canonical / 'playerdata/player.dat').read_bytes())
                self.assertFalse(list(fixture.tx.glob('unexpected-world-before-archive-rollback-*')))
                self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_corrupt_archive_restores_staged_source_only_into_vacant_path(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        setup = fixture.run('world-staged')
        self.assertEqual(86, setup.returncode, setup.stderr)
        (fixture.root / '.lineage/archives/lineage-test-p000001-tx-test.zip').write_bytes(b'bad archive')
        result = fixture.run('rolled-back')
        self.assertEqual(86, result.returncode, result.stderr)
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())
        self.assertFalse((fixture.tx / 'archive-input/world').exists())
        self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_rollback_resumes_on_either_side_of_rename_without_restaging(self):
        for reason in ('corrupt-archive', 'exhausted-attempts'):
            for interruption in ('rollback-pending', 'rollback-world-restored'):
                with self.subTest(reason=reason, interruption=interruption):
                    fixture = SupervisorFixture()
                    self.addCleanup(shutil.rmtree, fixture.root)
                    setup = fixture.run('world-staged' if reason == 'corrupt-archive' else 'archive-verified')
                    self.assertEqual(86, setup.returncode, setup.stderr)
                    if reason == 'corrupt-archive':
                        (fixture.root / '.lineage/archives/lineage-test-p000001-tx-test.zip').write_bytes(b'bad archive')
                    else:
                        # Model recovery after the last native attempt has already stopped.
                        fixture.tsv(fixture.tx / 'phase-v2.tsv', 'BC_PRESTIGE_TRANSACTION_PHASE_V2',
                                    transaction='tx-test', phase='attempt-8-running')
                    properties = fixture.root / 'server.properties'
                    properties.write_text('level-name=world\nlevel-seed=999\nlevel-type=minecraft:normal\n')
                    staged, active = fixture.tx / 'archive-input/world', fixture.root / 'world'
                    source_id = staged.stat().st_ino
                    result = fixture.run(interruption)
                    self.assertEqual(86, result.returncode, result.stderr)
                    self.assertIn('rollback-pending', (fixture.tx / 'phase-v2.tsv').read_text())
                    self.assertEqual(interruption == 'rollback-pending', staged.exists())
                    self.assertEqual(interruption == 'rollback-world-restored', active.exists())
                    result = fixture.run('rolled-back')
                    self.assertEqual(86, result.returncode, result.stderr)
                    self.assertEqual(source_id, active.stat().st_ino)
                    self.assertEqual(b'MOCK OLD LEVEL DATA', (active / 'level.dat').read_bytes())
                    self.assertFalse(staged.exists())
                    self.assertIn('level-seed=7\n', properties.read_text())
                    self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_rollback_does_not_accept_replacement_after_restore_rename(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        setup = fixture.run('world-staged')
        self.assertEqual(86, setup.returncode, setup.stderr)
        (fixture.root / '.lineage/archives/lineage-test-p000001-tx-test.zip').write_bytes(b'bad archive')
        result = fixture.run('rollback-world-restored')
        self.assertEqual(86, result.returncode, result.stderr)
        canonical = fixture.root / 'world'
        retained = fixture.root / 'retained-source'
        canonical.rename(retained)
        shutil.copytree(retained, canonical)  # Even with the copied reset binding, this is a different world path identity.
        (canonical / 'level.dat').write_bytes(b'REPLACEMENT')
        result = fixture.run()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('canonical world does not match the restored rollback source', result.stderr)
        self.assertEqual(b'REPLACEMENT', (canonical / 'level.dat').read_bytes())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (retained / 'level.dat').read_bytes())
        self.assertFalse((fixture.tx / 'archive-input/world').exists())

    def test_interrupted_supervisor_child_owns_lock_until_publication(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        # Stage and verify the real source archive before timing child publication.
        # Resume still revalidates it and performs every successor launch write.
        setup = fixture.run('archive-verified')
        self.assertEqual(86, setup.returncode, setup.stderr)
        self.assertIn('phase\tarchive-verified', (fixture.tx / 'phase-v2.tsv').read_text().splitlines())
        self.assertFalse((fixture.control / 'active-successor-process-v2.tsv').exists())
        bin_dir = fixture.root / 'bin'
        bin_dir.mkdir()
        sync = bin_dir / 'sync'
        sync.write_text('''#!/usr/bin/env python3
import os,pathlib,sys,time
root=pathlib.Path(__file__).resolve().parents[1]
if pathlib.Path(sys.argv[-1]).name.startswith('active-successor-process-v2.tsv.partial.'):
 (root/'publication-paused').touch()
 deadline=time.monotonic()+20
 while not (root/'publication-resume').exists():
  if time.monotonic()>deadline: raise SystemExit(92)
  time.sleep(0.01)
os.execv(os.environ['FIXTURE_REAL_SYNC'], ['sync', *sys.argv[1:]])
''')
        sync.chmod(0o755)
        launcher = fixture.root / 'run-forge.sh'
        launcher.write_text('''#!/usr/bin/env python3
import errno,fcntl,os,pathlib,time
root=pathlib.Path(__file__).resolve().parent
contract=root/'.lineage/control/active-successor-process-v2.tsv'
assert f'pid\\t{os.getpid()}\\n' in contract.read_text()
try: os.fstat(9)
except OSError as error: assert error.errno==errno.EBADF
else: raise AssertionError('Forge inherited the supervisor lock descriptor')
with (root/'.lineage/supervisor.lock').open('rb') as lock:
 deadline=time.monotonic()+4
 while True:
  try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
  except BlockingIOError:
   if time.monotonic()>deadline: raise
   time.sleep(0.02)
 (root/'launcher-confirmed-handoff').touch()
''')
        launcher.chmod(0o755)
        with (fixture.root / 'first-supervisor.log').open('w') as output:
            process = subprocess.Popen(fixture.command, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                       start_new_session=True, env=fixture.environment(
                                           PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                                           FIXTURE_REAL_SYNC=shutil.which('sync')))
            try:
                deadline = time.monotonic() + 10
                while not (fixture.root / 'publication-paused').exists():
                    self.assertIsNone(process.poll(), (fixture.root / 'first-supervisor.log').read_text())
                    if time.monotonic() >= deadline:
                        self.fail('child did not reach publication sync: ' +
                                  (fixture.root / 'first-supervisor.log').read_text()[-2048:])
                    time.sleep(0.01)
                process.kill()
                process.wait(timeout=5)
                self.assertFalse((fixture.control / 'active-successor-process-v2.tsv').exists())
                competitor = fixture.run()
                self.assertEqual(1, competitor.returncode, competitor.stderr)
                self.assertIn('another prestige supervisor owns', competitor.stderr)
                (fixture.root / 'publication-resume').touch()
                deadline = time.monotonic() + 10
                while not (fixture.root / 'launcher-confirmed-handoff').exists():
                    self.assertLess(time.monotonic(), deadline, (fixture.root / 'first-supervisor.log').read_text())
                    time.sleep(0.01)
            finally:
                # The mock child can outlive its killed parent; bound cleanup to
                # this test's private process group, never a real launcher.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)

    def test_failed_process_contract_sync_does_not_run_successor(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        bin_dir = fixture.root / 'bin'
        bin_dir.mkdir()
        sync = bin_dir / 'sync'
        sync.write_text('''#!/usr/bin/env bash
for arg; do
  if [[ "$arg" == */active-successor-process-v2.tsv.partial.* ]]; then exit 92; fi
done
exec "$FIXTURE_REAL_SYNC" "$@"
''')
        sync.chmod(0o755)
        result = fixture.run(PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}', FIXTURE_REAL_SYNC=shutil.which('sync'))
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('cannot publish successor process contract; Forge was not started', result.stderr)
        self.assertIn('transaction retained for recovery', result.stderr)
        self.assertFalse((fixture.root / 'boots.jsonl').exists())
        self.assertFalse((fixture.control / 'active-successor-process-v2.tsv').exists())
        self.assertFalse((fixture.control / 'successor-launch-intent-v1.tsv').exists())
        self.assertIn('attempt-1-prepared', (fixture.tx / 'phase-v2.tsv').read_text())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.tx / 'archive-input/world/level.dat').read_bytes())

    def test_archive_publish_failure_does_not_authorize_forge(self):
        for blocked in ('rename', 'directory-sync'):
            with self.subTest(blocked=blocked):
                fixture = SupervisorFixture()
                self.addCleanup(shutil.rmtree, fixture.root)
                bin_dir = fixture.root / 'bin'
                bin_dir.mkdir()
                tool = 'mv' if blocked == 'rename' else 'sync'
                shim = bin_dir / tool
                shim.write_text('''#!/usr/bin/env python3
import os,pathlib,sys
last=pathlib.Path(sys.argv[-1]); tool=pathlib.Path(sys.argv[0]).name
if tool=='mv' and last.name=='lineage-test-p000001-tx-test.zip': raise SystemExit(91)
if tool=='sync' and last.name=='archives' and any(last.glob('*.zip')): raise SystemExit(92)
os.execv(os.environ['FIXTURE_REAL_TOOL'], [tool, *sys.argv[1:]])
''')
                shim.chmod(0o755)
                result = fixture.run('rolled-back', PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                                     FIXTURE_REAL_TOOL=shutil.which(tool))
                self.assertEqual(86, result.returncode, result.stderr)
                self.assertIn('could not publish verified archive' if blocked == 'rename' else
                              'could not durably publish the archive and its checksum', result.stderr)
                self.assertNotIn('phase=archive-verified', result.stderr)
                self.assertFalse((fixture.root / 'boots.jsonl').exists())
                self.assertFalse(list((fixture.root / '.lineage/archives').glob('*.sha256')))
                self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())

    def test_live_successor_health_dwell_rejects_evidence_or_save_drift(self):
        for mode in ('change_health_during_dwell', 'remove_level_during_dwell'):
            with self.subTest(mode=mode):
                fixture = SupervisorFixture(mode=mode)
                self.addCleanup(shutil.rmtree, fixture.root)
                result = fixture.run('lineage-written', PRESTIGE_HEALTH_STABILITY_SECONDS='5')
                self.assertEqual(86, result.returncode, result.stderr)
                self.assertTrue((fixture.tx / 'failed-attempt-1').is_dir(), result.stderr)
                self.assertIn('attempt\t2\n', (fixture.tx / 'health-result-v5.tsv').read_text(), result.stderr)

    def test_committed_resume_without_level_dat_retains_source_and_controls(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        result = fixture.run('lineage-committed')
        self.assertEqual(86, result.returncode, result.stderr)
        (fixture.root / 'world/level.dat').unlink()
        controls = [fixture.control / name for name in ('successor-request-v5.tsv', 'health-result-v5.tsv',
                    'reset-request-v5.tsv', 'world-axiom-reset-v1.json')]
        original = {p: p.read_bytes() for p in controls}
        result = fixture.run()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('lacks a regular canonical successor level.dat', result.stderr)
        self.assertEqual(original, {p: p.read_bytes() for p in controls})
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.tx / 'archive-input/world/level.dat').read_bytes())
        self.assertEqual('generation\t1', fixture.generation())

    def test_both_launch_paths_use_the_supervised_root_as_working_directory(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        other = fixture.root / 'different-install'
        other.mkdir()
        result = fixture.run(cwd=other)
        self.assertEqual(0, result.returncode, result.stderr)
        boots = [json.loads(line) for line in (fixture.root / 'boots.jsonl').read_text().splitlines()]
        self.assertEqual([True], [boot['successor'] for boot in boots])
        result = fixture.run(cwd=other)
        self.assertEqual(0, result.returncode, result.stderr)
        boots = [json.loads(line) for line in (fixture.root / 'boots.jsonl').read_text().splitlines()]
        self.assertEqual([True, False], [boot['successor'] for boot in boots])
        self.assertEqual([str(fixture.root)] * 2, [boot['cwd'] for boot in boots])
        self.assertFalse(list(other.iterdir()))

    def test_required_successor_setup_write_failure_does_not_launch_or_retry(self):
        for blocked, message in (('successor-request-v5.tsv', 'could not durably publish successor request'),
                                 ('server.properties', 'could not durably publish level-seed'),
                                 ('phase-v2.tsv', 'could not durably publish transaction phase: attempt-1-prepared')):
            with self.subTest(blocked=blocked):
                fixture = SupervisorFixture()
                self.addCleanup(shutil.rmtree, fixture.root)
                bin_dir = fixture.root / 'bin'
                bin_dir.mkdir()
                mv = bin_dir / 'mv'
                mv.write_text('''#!/usr/bin/env python3
import os,pathlib,sys
source,target = map(pathlib.Path, sys.argv[-2:])
if target.name==os.environ['FIXTURE_BLOCKED_RENAME']:
 if target.name!='phase-v2.tsv' or 'attempt-1-prepared' in source.read_text():
  raise SystemExit(92)
os.execv(os.environ['FIXTURE_REAL_MV'], ['mv', *sys.argv[1:]])
''')
                mv.chmod(0o755)
                result = fixture.run(PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                                     FIXTURE_REAL_MV=shutil.which('mv'), FIXTURE_BLOCKED_RENAME=blocked)
                self.assertEqual(1, result.returncode, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertNotIn('attempt=2', result.stderr)
                self.assertFalse((fixture.root / 'boots.jsonl').exists())
                self.assertFalse((fixture.control / 'successor-launch-intent-v1.tsv').exists())
                self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.tx / 'archive-input/world/level.dat').read_bytes())

    def test_writer_contract_lost_after_open_never_authorizes_recovery(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        contract = fixture.control / 'active-successor-process-v2.tsv'
        intent = fixture.control / 'successor-launch-intent-v1.tsv'
        intent.write_bytes(b'retain launch evidence')
        fixture.tsv(contract, 'BC_PRESTIGE_ACTIVE_SUCCESSOR_V2', pid=999999999, start_ticks=1,
                    lineage='lineage-test', transaction='tx-test', attempt=1)
        # Delete only the disposable fixture's path after Bash has opened it.
        # mapfile can still read the complete, now stale, process identity.
        hook = fixture.root / 'unlink-open-contract.bash'
        hook.write_text('''mapfile() {
  if [[ "${path:-}" == "$FIXTURE_CONTRACT" ]]; then rm -- "$FIXTURE_CONTRACT" || exit 93; fi
  builtin mapfile "$@"
}
''')
        result = fixture.run(BASH_ENV=str(hook), FIXTURE_CONTRACT=str(contract))
        self.assertFalse(contract.exists())
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('successor writer status unknown: missing active process contract', result.stderr)
        self.assertEqual(b'retain launch evidence', intent.read_bytes())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())
        self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_lost_successor_contract_keeps_candidate_and_blocks_resume(self):
        for fault in ('health-missing', 'shutdown-missing', 'shutdown-wrong-type'):
            with self.subTest(fault=fault):
                fixture = SupervisorFixture()
                self.addCleanup(shutil.rmtree, fixture.root)
                launcher = fixture.root / 'run-forge.sh'
                launcher.write_text('''#!/usr/bin/env python3
import os,pathlib,time
root=pathlib.Path(__file__).resolve().parent
control=root/'.lineage/control'
phase=root/'.lineage/transactions/tx-test/phase-v2.tsv'
(root/'world/level.dat').write_bytes(b'LIVE CANDIDATE, DO NOT MOVE')
fault=os.environ['MOCK_MODE']
deadline=time.monotonic()+12
while ('attempt-1-running' not in phase.read_text() or
       (fault.startswith('shutdown') and not (control/'shutdown-request-v5.tsv').exists())):
 if time.monotonic()>deadline: raise SystemExit(91)
 time.sleep(0.01)
contract=control/'active-successor-process-v2.tsv'
if fault.endswith('wrong-type'):
 # Atomically exchange the file and an empty directory on Linux. Unlink + mkdir
 # briefly injects the separate missing-contract fault into the supervisor poll.
 import ctypes
 directory=root/'wrong-type'
 directory.mkdir()
 libc=ctypes.CDLL(None,use_errno=True)
 AT_FDCWD,RENAME_EXCHANGE=-100,2
 if libc.renameat2(AT_FDCWD,os.fsencode(contract),AT_FDCWD,os.fsencode(directory),RENAME_EXCHANGE):
  raise OSError(ctypes.get_errno(), 'cannot exchange fixture contract')
 assert contract.is_dir() and directory.is_file()
else:
 contract.unlink()
(root/'writer-still-running').write_text(str(os.getpid()))
while time.monotonic()<deadline: time.sleep(0.05)
''')
                launcher.chmod(0o755)
                with (fixture.root / 'fault-supervisor.log').open('w') as output:
                    process = subprocess.Popen(fixture.command, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                               start_new_session=True, env=fixture.environment(
                                                   MOCK_MODE=fault, PRESTIGE_HEALTH_TIMEOUT_SECONDS='3'))
                    try:
                        self.assertEqual(1, process.wait(timeout=10))
                        pid = int((fixture.root / 'writer-still-running').read_text())
                        os.kill(pid, 0)
                        diagnostic = ('contract is not a regular file' if fault.endswith('wrong-type') else
                                      'successor writer status unknown: missing active process contract')
                        self.assertIn(diagnostic, (fixture.root / 'fault-supervisor.log').read_text())
                        result = fixture.run()
                        self.assertEqual(1, result.returncode, result.stderr)
                        self.assertIn(diagnostic, result.stderr)
                        self.assertTrue((fixture.control / 'successor-launch-intent-v1.tsv').is_file())
                        self.assertEqual(b'LIVE CANDIDATE, DO NOT MOVE', (fixture.root / 'world/level.dat').read_bytes())
                        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.tx / 'archive-input/world/level.dat').read_bytes())
                        self.assertIn('attempt-1-running', (fixture.tx / 'phase-v2.tsv').read_text())
                        self.assertFalse(list(fixture.tx.glob('failed-attempt-1/level.dat')))
                    finally:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait(timeout=5)

    def test_killed_source_and_supervisor_cannot_resume_a_pending_reset(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        reset = fixture.control / 'reset-request-v5.tsv'
        reset.rename(fixture.control / 'held-source-reset')
        launcher = fixture.root / 'run-forge.sh'
        launcher.write_text('''#!/usr/bin/env python3
import pathlib,time
control=pathlib.Path.cwd()/'.lineage/control'
(control/'held-source-reset').replace(control/'reset-request-v5.tsv')
time.sleep(20)
''')
        launcher.chmod(0o755)
        with (fixture.root / 'source-supervisor.log').open('w') as output:
            process = subprocess.Popen(fixture.command, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                       start_new_session=True, env=fixture.environment())
            try:
                deadline = time.monotonic() + 8
                while not reset.exists():
                    self.assertIsNone(process.poll(), (fixture.root / 'source-supervisor.log').read_text())
                    self.assertLess(time.monotonic(), deadline, 'mock source did not commit reset')
                    time.sleep(0.01)
                original_reset = reset.read_bytes()
            finally:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)
        result = fixture.run()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('pending reset has no durable clean source Forge exit', result.stderr)
        self.assertFalse(fixture.tx.exists())
        self.assertEqual(original_reset, reset.read_bytes())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())

    def test_initial_phase_failure_leaves_source_untouched_and_allows_retry(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        bin_dir = fixture.root / 'bin'
        bin_dir.mkdir()
        sync = bin_dir / 'sync'
        sync.write_text('''#!/usr/bin/env bash
for arg; do
  if [[ "$arg" == */.init-*/phase-v2.tsv.partial.* ]]; then exit 92; fi
done
exec "$FIXTURE_REAL_SYNC" "$@"
''')
        sync.chmod(0o755)
        failed = fixture.run(PATH=f'{bin_dir}{os.pathsep}{os.environ["PATH"]}', FIXTURE_REAL_SYNC=shutil.which('sync'))
        self.assertEqual(1, failed.returncode, failed.stderr)
        self.assertIn('could not durably publish transaction phase: request-recorded', failed.stderr)
        self.assertFalse(fixture.tx.exists())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())
        self.assertFalse((fixture.root / 'boots.jsonl').exists())
        retry = fixture.run('request-recorded')
        self.assertEqual(86, retry.returncode, retry.stderr)
        self.assertIn('request-recorded', (fixture.tx / 'phase-v2.tsv').read_text())
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())

    def test_observed_clean_source_exit_authorizes_only_the_exact_reset(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        reset = fixture.control / 'reset-request-v5.tsv'
        reset.rename(fixture.control / 'held-source-reset')
        result = fixture.run('request-recorded')
        self.assertEqual(86, result.returncode, result.stderr)
        original = reset.read_bytes()
        proof = (fixture.tx / 'source-clean-reset-exit-v1.tsv').read_text()
        self.assertIn(f'reset_sha256\t{hashlib.sha256(original).hexdigest()}', proof)
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())
        # Even a structurally valid, same-transaction request is no longer
        # authorized if it differs from the one observed at clean exit.
        changed = original.replace(b'old_seed\t7', b'old_seed\t8')
        self.assertNotEqual(original, changed)
        reset.write_bytes(changed)
        (fixture.tx / 'reset-request-v5.tsv').write_bytes(changed)
        result = fixture.run()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn('clean source Forge exit does not match the run and exact reset request', result.stderr)
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.root / 'world/level.dat').read_bytes())
        self.assertFalse((fixture.tx / 'archive-input/world').exists())
        reset.write_bytes(original)
        (fixture.tx / 'reset-request-v5.tsv').write_bytes(original)
        result = fixture.run('world-staged')
        self.assertEqual(86, result.returncode, result.stderr)
        self.assertEqual(b'MOCK OLD LEVEL DATA', (fixture.tx / 'archive-input/world/level.dat').read_bytes())

    def test_failed_forge_exit_blocks_pending_reset_across_restart(self):
        fixture = SupervisorFixture()
        reset = fixture.control / 'reset-request-v5.tsv'
        reset.rename(fixture.control / 'held-request')
        launcher = fixture.root / 'run-forge.sh'
        launcher.write_text('#!/bin/bash\ncd "$(dirname "$0")/.lineage/control" || exit 2\n'
                            'mv held-request reset-request-v5.tsv || exit 3\nexit 17\n')
        for _ in range(2):
            result = fixture.run()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('failed-reset-exit', result.stderr)
            self.assertEqual('17', (fixture.control / 'failed-reset-exit').read_text().strip())
            self.assertTrue((fixture.root / 'world/level.dat').exists())
            self.assertFalse(fixture.tx.exists())

    def test_ordinary_boot_restores_projection_before_launcher(self):
        fixture = SupervisorFixture()
        for name in ('reset-request-v5.tsv', 'reset-perks-v2.tsv', 'world-axiom-reset-v1.json'):
            (fixture.control / name).unlink()
        (fixture.root / 'kubejs/config').mkdir(parents=True)
        (fixture.root / AXIOMS.RUNTIME).write_text('{"selected":["iron_law"],"generation":99}')
        (fixture.root / 'server.properties').write_text('level-name=world\nlevel-seed=7\nlevel-type=minecraft:large_biomes\n')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        boot = json.loads((fixture.root / 'boots.jsonl').read_text())
        self.assertFalse(boot['successor'])
        self.assertEqual(boot['runtime']['generation'], 0)
        self.assertEqual(boot['runtime']['selected'], [])
        self.assertIn('level-type=minecraft:normal', (fixture.root / 'server.properties').read_text())

    def test_generation_zero_launches_without_initial_spawn_candidate_script(self):
        fixture = SupervisorFixture()
        self.addCleanup(shutil.rmtree, fixture.root)
        for name in ('reset-request-v5.tsv', 'reset-perks-v2.tsv', 'world-axiom-reset-v1.json'):
            (fixture.control / name).unlink()
        shutil.rmtree(fixture.root / 'world')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        boot = json.loads((fixture.root / 'boots.jsonl').read_text())
        self.assertFalse(boot['successor'])
        self.assertFalse((fixture.root / '.lineage/initial-spawn').exists())

    def test_legacy_extra_line_still_rejected(self):
        fixture = SupervisorFixture()
        with (fixture.control / 'reset-request-v5.tsv').open('a') as stream:
            stream.write('extra\tforbidden\n')
        result = fixture.run()
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertIn('wrong line count', result.stderr)
        self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_retry_prepares_same_frozen_laws_for_new_seed(self):
        fixture = SupervisorFixture(mode='retry_success')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        self.assertTrue((fixture.tx / 'failed-attempt-1/level.dat').exists())
        self.assertTrue((fixture.tx / 'failed-attempt-1-world-axiom-runtime-v1.json').exists())
        boots = [json.loads(line) for line in (fixture.root / 'boots.jsonl').read_text().splitlines()]
        self.assertEqual(len(boots), 2)
        self.assertTrue(all(boot['runtime']['build_sha256'] == fixture.build['sha256'] for boot in boots))

    def test_lineage_written_resume_promotes_without_double_generation(self):
        fixture = SupervisorFixture()
        interrupted = fixture.run('lineage-written')
        self.assertEqual(interrupted.returncode, 86, interrupted.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        self.assertFalse((fixture.control / 'world-axiom-reset-v1.json').exists())

    def test_committed_cleanup_resume_without_control_health(self):
        fixture = SupervisorFixture()
        interrupted = fixture.run('committed-cleanup-before-reset-release')
        self.assertEqual(interrupted.returncode, 86, interrupted.stderr)
        self.assertFalse((fixture.control / 'world-axiom-health-v1.json').exists())
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        self.assertFalse((fixture.control / 'world-axiom-reset-v1.json').exists())

    def test_terminal_reset_release_resumes_after_each_durable_unlink(self):
        order = ('reset-request-v5.tsv.partial', 'reset-perks-v2.tsv', 'reset-perks-v2.tsv.partial',
                 'world-axiom-reset-v1.json', 'world-axiom-reset-v1.json.partial', 'reset-request-v5.tsv')
        for terminal, phase, generation, level in (
                ('committed', 'lineage-committed', 1, b'MOCK NEW LEVEL DATA'),
                ('rolled-back', 'rolled-back', 0, b'MOCK OLD LEVEL DATA')):
            with self.subTest(terminal=terminal):
                fixture = SupervisorFixture()
                self.addCleanup(shutil.rmtree, fixture.root)
                if terminal == 'rolled-back':
                    setup = fixture.run('world-staged')
                    self.assertEqual(86, setup.returncode, setup.stderr)
                    (fixture.root / '.lineage/archives/lineage-test-p000001-tx-test.zip').write_bytes(b'bad archive')
                setup = fixture.run(phase)
                self.assertEqual(86, setup.returncode, setup.stderr)
                for partial in (name for name in order if name.endswith('.partial')):
                    (fixture.control / partial).write_text('abandoned transient write\n')
                canonical = fixture.root / 'world/level.dat'
                world_inode = canonical.parent.stat().st_ino
                for index, removed in enumerate(order):
                    with self.subTest(removed=removed):
                        result = fixture.run(f'{terminal}-cleanup-after-{removed}')
                        self.assertEqual(86, result.returncode, result.stderr)
                        self.assertEqual([name for name in order if (fixture.control / name).exists()], list(order[index + 1:]))
                        self.assertEqual(f'generation\t{generation}', fixture.generation())
                        self.assertEqual(level, canonical.read_bytes())
                        self.assertEqual(world_inode, canonical.parent.stat().st_ino)
                result = fixture.run()
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual(f'generation\t{generation}', fixture.generation())
                self.assertEqual(level, canonical.read_bytes())
                self.assertEqual(world_inode, canonical.parent.stat().st_ino)

    def test_health_verified_tampered_projection_is_rejected(self):
        fixture = SupervisorFixture()
        interrupted = fixture.run('health-verified')
        self.assertEqual(interrupted.returncode, 86, interrupted.stderr)
        (fixture.root / AXIOMS.RUNTIME).write_text('{"schema":"world_axioms_runtime_v1","selected":["unknown"]}')
        result = fixture.run()
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')

    def test_unknown_or_wrong_identity_laws_fail_before_staging(self):
        for mutation in ('unknown', 'lineage', 'transaction', 'world', 'checksum'):
            with self.subTest(mutation=mutation):
                fixture = SupervisorFixture()
                build = dict(fixture.build)
                if mutation == 'unknown': build['selected'] = ['unapproved_world_law']
                elif mutation == 'lineage': build['lineage'] = 'wrong-lineage'
                elif mutation == 'transaction': build['transaction'] = 'wrong-tx'
                elif mutation == 'world': build['source_world'] = 'otherworld'
                del build['sha256']
                build['sha256'] = hashlib.sha256(AXIOMS.compact(build)).hexdigest() if mutation != 'checksum' else '0' * 64
                (fixture.control / 'world-axiom-reset-v1.json').write_bytes(AXIOMS.encoded(build))
                result = fixture.run()
                self.assertNotEqual(result.returncode, 0, result.stderr)
                self.assertTrue((fixture.root / 'world/level.dat').is_file())
                self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_legacy_health_still_mandatory(self):
        fixture = SupervisorFixture(mode='missing_legacy_health')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')
        self.assertEqual((fixture.root / 'world/level.dat').read_bytes(), b'MOCK OLD LEVEL DATA')
        self.assertEqual(len(list(fixture.tx.glob('failed-attempt-*-world-axiom-health-v1.json'))), 8)

    def test_missing_laws_fail_before_world_staging(self):
        fixture = SupervisorFixture(laws=False)
        result = fixture.run()
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertTrue((fixture.root / 'world/level.dat').is_file())
        self.assertFalse((fixture.tx / 'archive-input/world').exists())
        self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_success_projects_promotes_and_cleans_controls(self):
        fixture = SupervisorFixture()
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        frozen = fixture.tx / 'world-axiom-reset-v1.json'
        self.assertEqual(frozen.read_bytes(), (fixture.root / 'world' / AXIOMS.SNAPSHOT).read_bytes())
        self.assertEqual(frozen.read_bytes(), (fixture.root / '.lineage/world-axioms-v1.json').read_bytes())
        self.assertTrue((fixture.tx / 'world-axiom-health-v1.json').is_file())
        self.assertFalse(list(fixture.control.glob('world-axiom-*.json')))
        self.assertEqual(json.loads((fixture.root / AXIOMS.RUNTIME).read_text())['generation'], 1)

    def test_health_verified_resume_repromotes_idempotently(self):
        fixture = SupervisorFixture()
        interrupted = fixture.run('health-verified')
        self.assertEqual(interrupted.returncode, 86, interrupted.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t1')
        self.assertTrue((fixture.root / '.lineage/world-axioms-v1.json').is_file())

    def test_changed_frozen_snapshot_is_rejected_on_resume(self):
        fixture = SupervisorFixture()
        interrupted = fixture.run('request-recorded')
        self.assertEqual(interrupted.returncode, 86, interrupted.stderr)
        (fixture.tx / 'world-axiom-reset-v1.json').write_text('{}\n')
        result = fixture.run()
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')
        self.assertFalse((fixture.root / 'boots.jsonl').exists())

    def test_missing_world_health_rolls_back_and_restores_normal_projection(self):
        fixture = SupervisorFixture(mode='missing_axiom_health', deep=True)
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')
        self.assertEqual((fixture.root / 'world/level.dat').read_bytes(), b'MOCK OLD LEVEL DATA')
        runtime = json.loads((fixture.root / AXIOMS.RUNTIME).read_text())
        self.assertEqual(runtime['generation'], 0)
        self.assertEqual(runtime['selected'], [])
        self.assertFalse((fixture.root / 'world' / AXIOMS.PACK).exists())
        self.assertEqual(len(list(fixture.tx.glob('failed-attempt-*/datapacks/world_axioms_v1/pack.mcmeta'))), 8)
        for variant in ('home', 'echo'):
            path = f'failed-attempt-*/{AXIOMS.PACK}/data/ore_deposits/worldgen/placed_feature/copper_bloom_{variant}.json'
            self.assertEqual(len(list(fixture.tx.glob(path))), 8)
        self.assertEqual(len(list(fixture.tx.glob('failed-attempt-*-world-axiom-runtime-v1.json'))), 8)
        self.assertFalse((fixture.control / 'world-axiom-reset-v1.json').exists())

    def test_bad_health_is_retained_for_each_failed_attempt(self):
        fixture = SupervisorFixture(mode='bad_axiom_digest')
        result = fixture.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(fixture.generation(), 'generation\t0')
        failures = list(fixture.tx.glob('failed-attempt-*-world-axiom-health-v1.json'))
        self.assertEqual(len(failures), 8)
        self.assertTrue(all(json.loads(path.read_text())['build_sha256'] == '0' * 64 for path in failures))


if __name__ == '__main__':
    unittest.main()
