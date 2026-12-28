#!/usr/bin/env python3
"""Negative gates for the nonshipping one-shot Build22 controller; no JVM launch."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import os

SOURCE = Path(__file__).with_name('all24_launch_main.py')
spec = importlib.util.spec_from_file_location('all24_launch_main_tested', SOURCE)
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


class GateTests(unittest.TestCase):
    def test_phase_alarm_escapes_owner_read_and_retry_and_runs_cleanup(self):
        for first_read_times_out in (True, False):
            with self.subTest(first_read_times_out=first_read_times_out), tempfile.TemporaryDirectory() as temp:
                sandbox = Path(temp)
                runtime = sandbox / 'runtime'; runtime.mkdir()
                proc = sandbox / 'proc'; proc.mkdir()
                entry = proc / '700001'; entry.mkdir()
                (entry / 'status').write_text(f'State:\tS (sleeping)\nUid:\t{os.getuid()} 0 0 0\n')
                token = 'fixture-phase-token'
                args = SimpleNamespace(phase='source', seconds=180, bootstrap_sha256='bootstrap',
                                       materialization_sha256='material', source_result_sha256=None, target_result_sha256=None)
                original = Path.read_bytes
                reads = 0
                def env(path):
                    nonlocal reads
                    if path.name == 'environ':
                        reads += 1
                        if first_read_times_out or reads == 2:
                            launch.interrupt_phase(launch.signal.SIGALRM, None)
                        raise PermissionError('fixture first read enters retry')
                    return original(path)
                def scan(_paths):
                    launch.owned(token)
                with patch.dict(launch.TOKEN_START, {token: 0}), patch.dict(launch.TOKEN_SEEN_PIDS, {token: {}}), \
                        patch.dict(launch.TOKEN_EXTERNAL_ZOMBIES, {token: {}}), patch.object(launch.uuid, 'uuid4', return_value=token), \
                        patch.object(launch, 'Path', side_effect=lambda p: proc if p == '/proc' else Path(p)), \
                        patch.object(launch, 'mark_token'), patch.object(launch, 'process_start_ticks', return_value=123), \
                        patch.object(Path, 'read_bytes', env), patch.object(launch.time, 'sleep'), \
                        patch.object(launch, 'snapshot', side_effect=[None, {}]) as snap, \
                        patch.object(launch.signal, 'signal'), patch.object(launch.signal, 'alarm'), \
                        patch.object(launch, 'cleanup', return_value={}) as cleanup, \
                        patch.object(launch.subprocess, 'Popen') as launch_process:
                    snap.side_effect = lambda paths: scan(paths) if snap.call_count == 1 else {}
                    self.assertEqual(1, launch.run_phase(args, runtime, {}, None))
                cleanup.assert_called_once_with(token, None)
                launch_process.assert_not_called()
                report = json.loads((runtime / launch.OUT / 'source/result.json').read_text())
                self.assertIn('PhaseInterrupted', report['error'])
                self.assertEqual(1 if first_read_times_out else 2, reads)
        with patch.object(launch.time, 'monotonic', return_value=100):
            self.assertEqual(1, launch.phase_time_remaining(101))
            with self.assertRaisesRegex(launch.PhaseInterrupted, 'Monotonic phase deadline'):
                launch.phase_time_remaining(100)

    def test_owned_command_retains_forge_after_exec_and_rejects_pid_reuse(self):
        evidence = {}
        pid = 42
        java = ['/fixture/bin/java', '@user_jvm_args.txt', 'nogui']
        launch.retain_owned_commands(evidence, {pid: ['bash', './run-forge.sh']}, {pid: 7})
        launch.retain_owned_commands(evidence, {pid: java}, {pid: 7})
        launch.retain_owned_commands(evidence, {pid: ['OWNED_ZOMBIE_AWAIT_REAP']}, {pid: 7})
        self.assertEqual(java, evidence['observed_owned_commands'][pid])
        self.assertFalse(launch.forge_command(['bash', '@user_jvm_args.txt']))
        with self.assertRaisesRegex(ValueError, 'Reused owned PID'):
            launch.retain_owned_commands(evidence, {pid: ['new', 'command']}, {pid: 9})
        self.assertEqual(7, evidence['observed_owned_start_ticks'][pid])

    def test_perk_health_rejects_same_size_conflicting_biome_and_spawn_fields(self):
        health = dict(lineage='test', base_generation='23', target_generation='24', transaction='tx',
                      attempt='1', resolved_biome='minecraft:plains')
        perk = dict(health, spawn_x='-42', spawn_y='73', spawn_z='0')
        launch.require_matching_perk_health(perk, health)
        bad_key = dict(perk, unknown=perk['spawn_y']); del bad_key['spawn_y']
        for changed in (dict(perk, resolved_biome='minecraft:forest'), dict(perk, spawn_x='left'), bad_key):
            with self.assertRaisesRegex(ValueError, 'perk health'):
                launch.require_matching_perk_health(changed, health)

    def test_duplicate_json_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            launch.strict(b'{"phase":"source","phase":"target"}')

    def test_nonfinite_json_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Nonfinite'):
            launch.strict(b'{"accepted":NaN}')

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp)
            (root / 'actual').write_text('x')
            (root / 'link').symlink_to(root / 'actual')
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                launch.safe(root / 'link')

    def test_phase_log_retains_split_fatal_markers_between_polls(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'phase.log'
            for marker in (b'phase=attempt-2-prepared', b'phase=rolled-back',
                           b'did not pass health verification; retrying', b'MixinApplyError'):
                with self.subTest(marker=marker):
                    split = len(marker) // 2
                    path.write_bytes(b'good startup\n' + marker[:split])
                    scan = launch.PhaseLogScan()
                    scan.read(path)
                    with path.open('ab') as stream:
                        stream.write(marker[split:])
                    with self.assertRaisesRegex(ValueError, 'retry/rollback/startup fatal'):
                        scan.read(path)

    def test_closed_phase_rescans_final_output_and_requires_post_command_save(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'phase.log'
            saved = b'Stopping server\nSaving players\n'
            path.write_bytes(saved)
            launch.require_closed_phase_log(path, 0)
            with self.assertRaisesRegex(ValueError, 'No normal native server stop/save'):
                launch.require_closed_phase_log(path, len(saved))
            scan = launch.PhaseLogScan(); scan.read(path)
            # Append after the last simulated live poll, with the fatal split across
            # the final scan's 64 KiB reads and no trailing newline.
            with path.open('ab') as stream:
                stream.write(b' ' * (64 * 1024 - len(saved) - 3) + b'Exception in server tick loop')
            with self.assertRaisesRegex(ValueError, 'retry/rollback/startup fatal'):
                launch.require_closed_phase_log(path, 0)

    def test_wrong_contract_generation_rejected(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp)
            state = root / '.lineage'
            state.mkdir()
            (state / 'lineage-v5.tsv').write_text('BC_PRESTIGE_LINEAGE_V5\nlineage\tlineage-' + 'a'*32 +
                                                   '\ngeneration\t23\ntotal_prestiges\t24\n')
            with patch.object(launch, 'bootstrap_module', return_value=SimpleNamespace(LINEAGE='lineage-all24-main22')):
                with self.assertRaisesRegex(ValueError, 'Wrong native lineage'):
                    launch.lineage(root, 24)

    def test_fresh_nonce_requires_explicit_matching_name(self):
        root = launch.RUNTIMES / 'new-one-shot'
        with self.assertRaisesRegex(ValueError, 'Explicit fresh nonce'):
            launch.runtime_identity(root, 'a'*64, 'b'*64, None)
        with self.assertRaisesRegex(ValueError, 'Explicit fresh nonce'):
            launch.runtime_identity(root, 'a'*64, 'b'*64, 'different')

    def test_target_rechecks_live_release_and_source_build_admission(self):
        runtime = launch.RUNTIMES / 'fresh-nonce'
        material = {'schema': 'world_axioms_main_build26_materialization_v1',
                    'status': 'materialized_unaccepted', 'destination': str(runtime),
                    'accepted_zip_expected_sha256':
                        'c18aebc94e5b5d14860c5ef72725f65003d6f313c37295f7833216ec40d0c6fa',
                    'client_zip_expected_sha256':
                        'e6bad4c0e1598dfd917e8494d3640a18b11d8268e7dcf26687c7743596145af9',
                    'pinned_release': {'ready_sha256': 'old'}}
        live = SimpleNamespace(parent=SimpleNamespace(materializer=lambda:
                SimpleNamespace(admit=lambda: {'ready_sha256': 'changed'})))
        def digest(path):
            name = str(path)
            if name.endswith('runtime-inputs-v1.json'): return 'a'*64
            if name.endswith('all24-source-bootstrap-v1/result.json'): return 'b'*64
            if name.endswith('native-fixtures.jar'): return launch.FIXTURE_SHA
            raise AssertionError('Unexpected digest path: ' + name)
        with patch.object(launch, 'runtime_identity'), patch.object(launch, 'bootstrap_module', return_value=live), \
             patch.object(launch, 'sha', side_effect=digest), patch.object(launch, 'read', return_value=material):
            with self.assertRaisesRegex(ValueError, 'Live ready/Smoke/49-mod/source-build admission changed'):
                launch.validate_pins(runtime, 'a'*64, 'b'*64, 'fresh-nonce')

    def test_health_rejects_unrequested_or_inconsistent_biome(self):
        choices = ('minecraft:plains', 'minecraft:forest', 'minecraft:meadow')
        reset = {'biome_' + str(i): choice for i, choice in enumerate(choices, 1)}
        successor = dict(reset)
        health = {'requested_biome_' + str(i): choice for i, choice in enumerate(choices, 1)}
        health.update(resolved_biome='minecraft:desert', actual_biome='minecraft:desert')
        with self.assertRaisesRegex(ValueError, 'actually requested'):
            launch.health_preferences(health, reset, successor, {})
        health.update(resolved_biome='minecraft:forest', actual_biome='minecraft:plains')
        with self.assertRaisesRegex(ValueError, 'actually requested'):
            launch.health_preferences(health, reset, successor, {})

    def test_target_requires_native_selected_biome_arrival(self):
        proof = {'fixture': {'target_phase': 'claims_and_disk_proof_pass',
                  'target_process': '2@2026-10-31T00:00:00Z',
                  'source_process': '1@2026-10-31T00:00:00Z'},
                 'health': {'resolved_biome': 'minecraft:forest'}}
        with self.assertRaisesRegex(ValueError, 'selected-biome arrival'):
            launch.target_disk(Path('/home/dev/.tmp'), proof)

    def test_config_paths_are_attested_separately_not_misreported_immutable(self):
        runtime = launch.RUNTIMES / 'unstarted-attestation-test'
        material = {'final_files': {'config/TFTH.toml': {}, 'mods/better-celestial-events-0.1.0.jar': {},
                                    'mods/lineage-world-succession-and-inheritance-0.1.0.jar': {},
                                    'kubejs/config/crafting_policy.json': {}, 'user_jvm_args.txt': {}, 'server.properties': {}}}
        paths = launch.immutable_paths(runtime, material, 'source', runtime / launch.OUT / 'source')
        self.assertNotIn(runtime / 'config/TFTH.toml', paths)
        self.assertNotIn(runtime / 'server.properties', paths)
        for name in ('mods/better-celestial-events-0.1.0.jar', 'user_jvm_args.txt', 'kubejs/config/crafting_policy.json',
                     'mods/lineage-world-succession-and-inheritance-0.1.0.jar'):
            self.assertIn(runtime / name, paths)
        self.assertIn(launch.ROOT / 'scripts/all24_config_attestation_main.py', paths)

    def test_inherited_jvm_flags_must_equal_the_pinned_source_baseline(self):
        import hashlib
        before = b'-Xmx8G\n-Denv=source\n'
        digest = hashlib.sha256(before).hexdigest()
        self.assertEqual(launch.validate_inherited_jvm(b'-Xmx6G\n-Denv=source\n-Dworld_axioms.test=test\n', before, digest),
                         ['-Denv=source'])
        with self.assertRaisesRegex(ValueError, 'Inherited non-overlay JVM arguments changed'):
            launch.validate_inherited_jvm(b'-Xmx6G\n-Denv=different\n', before, digest)
        with self.assertRaisesRegex(ValueError, 'baseline changed'):
            launch.validate_inherited_jvm(b'-Denv=different\n', b'-Denv=different\n', digest)

    def test_phase_properties_prove_effective_listener_and_successor_generator(self):
        intent = {'server-ip': '127.0.0.1', 'server-port': '25123', 'enable-query': 'false'}
        promotion = {'health': {'actual_seed': '-17'}, 'generator_preset': 'minecraft:large_biomes'}
        good = b'server-ip=127.0.0.1\nserver-port=25123\nenable-query=false\nlevel-seed=-17\nlevel-type=minecraft\\:large_biomes\n'
        self.assertEqual(launch.attest_effective_properties(good, intent, promotion)['effective'],
                         {**intent, 'level-seed': '-17', 'level-type': 'minecraft:large_biomes'})
        for bad in (good.replace(b'127.0.0.1', b'0.0.0.0'), good.replace(b'-17', b'-18'),
                    good.replace(b'large_biomes', b'normal'), good + b'server-port 25565\n'):
            with self.assertRaises(ValueError):
                launch.attest_effective_properties(bad, intent, promotion)

    def test_unknown_cleanup_still_signals_only_exact_tagged_pidfd(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp); entry = root / '700020'; entry.mkdir()
            (entry / 'stat').write_text('700020 (java) S ' + '0 '*18 + '123\n')
            (entry / 'environ').write_bytes((launch.OWNER_KEY + '=exact-tag\0').encode())
            launch.TOKEN_SEEN_PIDS['exact-tag'] = {}
            original_exists = Path.exists
            with patch.object(launch, 'Path', side_effect=lambda p: root if p == '/proc' else Path(p)), \
                 patch.object(Path, 'exists', lambda p: False if p == entry else original_exists(p)), \
                 patch.object(launch.os, 'pidfd_open', return_value=42) as open_fd, \
                 patch.object(launch.os, 'close'), \
                 patch.object(launch.signal, 'pidfd_send_signal') as sent:
                result = launch.cleanup_known_tagged_after_unknown('exact-tag')
            self.assertEqual(result['exact_owner_identities'], [{'pid': 700020, 'start_tick': 123}])
            self.assertFalse(result['clean_census_claimed'])
            self.assertEqual(open_fd.call_count, 2)
            self.assertEqual(sent.call_count, 2)

    def test_census_and_cleanup_require_the_same_complete_environment_entry(self):
        token, exact_pid = 'exact-env-unit', 704001
        marker = (launch.OWNER_KEY + '=' + token).encode()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            samples = (b'OTHER=a\0' + marker + b'\0AFTER=b\0',
                       b'X_' + marker + b'\0', b'OTHER=' + marker + b'\0',
                       marker + b'-suffix\0', marker)
            for pid, environ in enumerate(samples, exact_pid):
                entry = root / str(pid); entry.mkdir()
                (entry / 'status').write_text(f'Name:\tp\nState:\tS (sleeping)\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
                (entry / 'environ').write_bytes(environ)
                (entry / 'cmdline').write_bytes(b'unit-fixture\0')
            original_exists = Path.exists
            with patch.dict(launch.TOKEN_START, {token: 100}), patch.dict(launch.TOKEN_SEEN_PIDS, {token: {}}), \
                 patch.object(launch, 'Path', side_effect=lambda p: root if p == '/proc' else Path(p)), \
                 patch.object(launch, 'process_start_ticks', return_value=123), \
                 patch.object(Path, 'exists', lambda p: False if p == root / str(exact_pid) else original_exists(p)), \
                 patch.object(launch.os, 'pidfd_open', return_value=42) as opened, \
                 patch.object(launch.os, 'close'), patch.object(launch.signal, 'pidfd_send_signal') as sent:
                self.assertEqual(launch.owned(token), {exact_pid: ['unit-fixture']})
                self.assertEqual(launch.TOKEN_SEEN_PIDS[token], {exact_pid: 123})
                launch.TOKEN_SEEN_PIDS[token].clear()  # Independently exercise the fallback census.
                fallback = launch.cleanup_known_tagged_after_unknown(token)
            self.assertEqual(fallback['exact_owner_identities'], [{'pid': exact_pid, 'start_tick': 123}])
            self.assertEqual([call.args for call in opened.call_args_list], [(exact_pid, 0), (exact_pid, 0)])
            self.assertEqual(sent.call_count, 2)

    def test_census_never_attaches_an_owner_marker_to_a_replaced_pid(self):
        token = 'census-lifetime-change'
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp); entry = root / '700021'; entry.mkdir()
            (entry / 'status').write_text(f'Name:\tp\nState:\tS (sleeping)\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (entry / 'environ').write_bytes((launch.OWNER_KEY + '=' + token + '\0').encode())
            (entry / 'cmdline').write_bytes(b'unit-fixture\0')
            with patch.dict(launch.TOKEN_START, {token: 100}), patch.dict(launch.TOKEN_SEEN_PIDS, {token: {}}), \
                 patch.object(launch, 'Path', side_effect=lambda p: root if p == '/proc' else Path(p)), \
                 patch.object(launch, 'process_start_ticks', side_effect=[123, 123, 124]):
                with self.assertRaisesRegex(RuntimeError, 'UNKNOWN: PID lifetime changed'):
                    launch.owned(token)
                self.assertEqual(launch.TOKEN_SEEN_PIDS[token], {})

    def test_fallback_does_not_signal_after_environment_identity_changes(self):
        token = 'fallback-lifetime-change'
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp); entry = root / '700022'; entry.mkdir()
            (entry / 'environ').write_bytes((launch.OWNER_KEY + '=' + token + '\0').encode())
            with patch.dict(launch.TOKEN_SEEN_PIDS, {token: {}}), \
                 patch.object(launch, 'Path', side_effect=lambda p: root if p == '/proc' else Path(p)), \
                 patch.object(launch, 'process_start_ticks', side_effect=[123, 124]), \
                 patch.object(launch.os, 'pidfd_open') as open_fd, \
                 patch.object(launch.signal, 'pidfd_send_signal') as signal_fd:
                observed = launch.cleanup_known_tagged_after_unknown(token)
            self.assertEqual(observed['exact_owner_identities'], [])
            self.assertFalse(observed['clean_census_claimed'])
            open_fd.assert_not_called()
            signal_fd.assert_not_called()

    def test_cleanup_checks_lifetime_on_both_sides_of_pidfd_open(self):
        token, pid = 'pidfd-lifetime-change', 700023
        with patch.dict(launch.TOKEN_SEEN_PIDS, {token: {pid: 123}}), \
             patch.object(launch, 'owned', return_value={pid: ['unit-fixture']}), \
             patch.object(launch, 'process_start_ticks', side_effect=[123, 124]), \
             patch.object(launch.os, 'pidfd_open', return_value=42) as open_fd, \
             patch.object(launch.os, 'close') as close_fd, \
             patch.object(launch.signal, 'pidfd_send_signal') as signal_fd:
            with self.assertRaisesRegex(RuntimeError, 'UNKNOWN: PID lifetime changed'):
                launch.cleanup(token)
            open_fd.assert_called_once_with(pid, 0)
            close_fd.assert_called_once_with(42)
            signal_fd.assert_not_called()

    def test_owned_readable_empty_zombie_is_not_clean(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            proc = Path(temp); entry = proc / '700001'; entry.mkdir()
            (entry / 'status').write_text(f'Name:\tz\nState:\tZ (zombie)\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (entry / 'environ').write_bytes(b'')
            (entry / 'stat').write_text('700001 (z) Z ' + '0 '*18 + '123\n')
            token = 'zombie-token'
            launch.TOKEN_START[token] = 0
            launch.TOKEN_SEEN_PIDS[token] = {700001: 123}
            with patch.object(launch, 'Path', side_effect=lambda p: proc if p == '/proc' else Path(p)):
                self.assertIn(700001, launch.owned(token))

    def test_owned_unreadable_same_uid_post_token_is_unknown(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            proc = Path(temp); entry = proc / '700002'; entry.mkdir()
            (entry / 'status').write_text(f'Name:\tp\nState:\tS (sleeping)\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (entry / 'environ').write_bytes(b'')
            (entry / 'stat').write_text('700002 (p) S ' + '0 '*18 + '123\n')
            token = 'unreadable-token'
            launch.TOKEN_START[token] = 0
            launch.TOKEN_SEEN_PIDS[token] = {}
            original = Path.read_bytes
            def refuse(path):
                if path.name == 'environ': raise PermissionError('test denied')
                return original(path)
            with patch.object(launch, 'Path', side_effect=lambda p: proc if p == '/proc' else Path(p)), \
                 patch.object(Path, 'read_bytes', refuse):
                with self.assertRaisesRegex(RuntimeError, 'UNKNOWN: post-token same-UID'):
                    launch.owned(token)

    def test_prior_owner_requires_exact_recorded_mint_tick_not_wall_time(self):
        from datetime import datetime, timezone
        started = datetime.now(timezone.utc).isoformat()
        with self.assertRaisesRegex(ValueError, 'Exact prior owner monotonic mint tick required'):
            launch.mark_token('missing-mint-probe', started)
        token = 'exact-mint-probe'
        now = int(float(Path('/proc/uptime').read_text().split()[0]) * launch.CLOCK_TICKS)
        launch.mark_token(token, started, now - 10)
        self.assertEqual(launch.TOKEN_START[token], now - 10)
        with self.assertRaisesRegex(ValueError, 'Owner token mint time cannot be rebound'):
            launch.mark_token(token, started, now - 5)
        with self.assertRaisesRegex(ValueError, 'Exact prior owner monotonic mint tick required'):
            launch.mark_token('future-mint-probe', started, now + 5000)

    def test_unreadable_short_lived_process_exits_before_identity_recheck(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            proc = Path(temp); entry = proc / '700004'; entry.mkdir()
            (entry / 'status').write_text(f'Name:\tgit\nState:\tR (running)\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (entry / 'environ').write_bytes(b'')
            token = 'transient-token'
            launch.TOKEN_START[token] = 120
            launch.TOKEN_SEEN_PIDS[token] = {}
            original = Path.read_bytes
            def refuse(path):
                if path.name == 'environ': raise PermissionError('process exited')
                return original(path)
            with patch.object(launch, 'Path', side_effect=lambda p: proc if p == '/proc' else Path(p)), \
                 patch.object(Path, 'read_bytes', refuse), \
                 patch.object(launch, 'process_start_ticks', side_effect=[123, 123, FileNotFoundError()]):
                self.assertEqual(launch.owned(token), {})

    def test_unreadable_zombie_only_exempt_with_exact_older_untagged_parent(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp); parent = root / '700010'; child = root / '700011'
            parent.mkdir(); child.mkdir()
            (parent / 'stat').write_text('700010 (pi) S ' + '0 '*18 + '100\n')
            (parent / 'status').write_text(f'Name:\tpi\nState:\tS (sleeping)\nPPid:\t0\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (parent / 'environ').write_bytes(b'PI_SESSION=test\0')
            (child / 'stat').write_text('700011 (rg) Z ' + '700010 ' + '0 '*17 + '123\n')
            (child / 'status').write_text(f'Name:\trg\nState:\tZ (zombie)\nPPid:\t700010\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n')
            (child / 'environ').write_bytes(b'')
            token = 'external-zombie-token'
            launch.TOKEN_START[token] = 120
            launch.TOKEN_SEEN_PIDS[token] = {}
            launch.TOKEN_EXTERNAL_ZOMBIES[token] = {}
            original = Path.read_bytes
            def refuse(path):
                if path == child / 'environ': raise PermissionError('zombie env cleared')
                return original(path)
            with patch.object(launch, 'Path', side_effect=lambda p: root if p == '/proc' else Path(p)), \
                 patch.object(Path, 'read_bytes', refuse):
                self.assertEqual(launch.owned(token), {})
                self.assertEqual(launch.TOKEN_EXTERNAL_ZOMBIES[token][700011]['parent_start_tick'], 100)
                (parent / 'environ').write_bytes((launch.OWNER_KEY + '=other-owner\0').encode())
                with self.assertRaisesRegex(RuntimeError, 'UNKNOWN: post-token same-UID'):
                    launch.owned(token)
                (parent / 'environ').write_bytes(b'PI_SESSION=test\0')
                launch.TOKEN_SEEN_PIDS[token][700011] = 123
                self.assertIn(700011, launch.owned(token))

    def test_refused_protected_process_diagnostic_never_includes_environ(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            proc = Path(temp) / '700003'; proc.mkdir()
            (proc / 'stat').write_text('700003 (diagnostic) S ' + '0 '*18 + '123\n')
            (proc / 'cmdline').write_bytes(b'/usr/lib/systemd/systemd\0--user\0')
            (proc / 'cgroup').write_text('0::/user.slice/user-1001.slice\n')
            status = f'Name:\tdiagnostic\nState:\tS (sleeping)\nPPid:\t1\nUid:\t{os.getuid()} {os.getuid()} {os.getuid()} {os.getuid()}\n'
            launch.TOKEN_START['diagnostic-token'] = 120
            proof = launch.protected_process_identity(proc, status, 'diagnostic-token')
            self.assertEqual(proof['process']['start_tick'], 123)
            self.assertEqual(proof['ppid'], '1')
            self.assertNotIn('environ', json.dumps(proof))
            self.assertEqual(proof['process']['command0'], '/usr/lib/systemd/systemd')

    def test_native_false_save_rejected(self):
        row = {'schema': 'world_axioms_native_fixtures_v1', 'status': 'PASS',
               'actual_dedicated': True, 'world_saved': False,
               'forge_gametest_enabled': False, 'save_mode': 'normal_shutdown',
               'classes': [launch.CLASS], 'cases': [{'name': launch.TESTS['target'],
               'required': True, 'completed': True, 'passed': True, 'failed': False}],
               'expected': 1, 'completed': 1, 'required': 1, 'failed': 0, 'process_id': 1,
               'process_started_at': '2026-10-31T00:00:00Z',
               'last_case_completed_at': '2026-10-31T00:00:01Z'}
        with self.assertRaisesRegex(ValueError, 'normal-save'):
            launch.native_pass(row, launch.TESTS['target'])

    def test_native_wrong_case_rejected(self):
        row = {'schema': 'world_axioms_native_fixtures_v1', 'status': 'PASS',
               'actual_dedicated': True, 'world_saved': True,
               'forge_gametest_enabled': False, 'save_mode': 'normal_shutdown',
               'classes': [launch.CLASS], 'cases': [{'name': launch.TESTS['source'],
               'required': True, 'completed': True, 'passed': True, 'failed': False}],
               'expected': 1, 'completed': 1, 'required': 1, 'failed': 0, 'process_id': 1,
               'process_started_at': '2026-10-31T00:00:00Z',
               'last_case_completed_at': '2026-10-31T00:00:01Z'}
        with self.assertRaisesRegex(ValueError, 'Wrong, incomplete'):
            launch.native_pass(row, launch.TESTS['target'])

    def test_bundle_rejects_fixture_class_collision_before_install(self):
        import zipfile
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp)
            main, fixture, out = root / 'main.jar', root / 'fixture.jar', root / 'out'
            out.mkdir()
            base = b'modLoader="javafml"\nloaderVersion="[47,)"\nlicense="MIT"\n[[mods]]\nmodId="lineage"\n'
            test = b'modLoader="javafml"\nloaderVersion="[47,)"\nlicense="MIT"\n[[mods]]\nmodId="lineage_feasibility"\n[[dependencies.lineage_feasibility]]\nmodId="lineage"\n'
            with zipfile.ZipFile(main, 'w') as z:
                z.writestr('META-INF/mods.toml', base)
                z.writestr('com/example/Collide.class', b'A')
            with zipfile.ZipFile(fixture, 'w') as z:
                z.writestr('META-INF/mods.toml', test)
                z.writestr('com/example/Collide.class', b'B')
            original = main.read_bytes()
            with patch.object(launch, 'PRODUCTION_SHA', launch.sha(main)), patch.object(launch, 'FIXTURE_SHA', launch.sha(fixture)):
                with self.assertRaisesRegex(ValueError, 'overrides production'):
                    launch.bundle(main, fixture, out)
            self.assertEqual(main.read_bytes(), original)

    def test_checkpoint_rejects_failed_result_before_reading_world(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp)
            path = root / launch.OUT / 'source/result.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'schema': launch.SCHEMA, 'phase': 'source',
                                        'status': 'FAILED', 'phase_accepted': False,
                                        'runtime': str(root), 'exit_code': 0}))
            with self.assertRaisesRegex(ValueError, 'not an accepted'):
                launch.checkpoint(root, 'target', launch.sha(path))

    def test_postlaunch_promotion_requires_the_same_archive_and_frozen_health(self):
        prior = {'lineage': 'lineage-unit', 'transaction': 'tx', 'archive': '/fixture/tx.zip', 'archive_sha256': 'a'*64,
                 'health': {'resolved_biome': 'minecraft:plains'}, 'build_sha256': 'b'*64,
                 'frozen_evidence_sha256': {'/fixture/health': 'c'*64}, 'fixture': {'source_seed': 1}}
        target = dict(prior, fixture={'source_seed': 1, 'target_seed': 2, 'target_phase': 'claims_and_disk_proof_pass',
                                      'paid_survey_phase': 'actual_native_positive_occlusion_no_spyglass_forecast_pass'})
        launch.verify_promotion_continuity(prior, target, 'target')
        for changed in (dict(target, archive_sha256='d'*64), dict(target, archive='/fixture/other.zip'),
                        dict(target, frozen_evidence_sha256={'/fixture/health': 'e'*64}),
                        dict(target, health={'resolved_biome': 'minecraft:forest'})):
            with self.assertRaisesRegex(ValueError, 'archive or retained health changed'):
                launch.verify_promotion_continuity(prior, changed, 'target')
        with self.assertRaisesRegex(ValueError, 'fixture unexpectedly changed'):
            launch.verify_promotion_continuity(prior, dict(target, fixture={'source_seed': 9, 'target_seed': 2}), 'target')
        with self.assertRaisesRegex(ValueError, 'fixture unexpectedly changed'):
            launch.verify_promotion_continuity(target, dict(target, fixture={**target['fixture'], 'new_field': True}), 'postclaim-restart')
        launch.verify_promotion_continuity(target, dict(target), 'postclaim-restart')

    def test_override_declaration_does_not_authorize_a_different_inventory_digest(self):
        source = Path(__file__).with_name('all24_parent_preflight_main.py')
        parent_spec = importlib.util.spec_from_file_location('all24_preflight_tested', source)
        parent = importlib.util.module_from_spec(parent_spec)
        parent_spec.loader.exec_module(parent)
        row = {'repository': 'unit', 'path': 'mods/unit.jar', 'sha256': 'a'*64,
               'mode': 'already_packaged_exact_source_build_no_replacement'}
        features = {'unit': 'unit.jar'}
        pins = {'unit': 'a'*64}
        parent.validate_overrides([row], {'mods/unit.jar': {'sha256': 'a'*64}}, features, pins)
        with self.assertRaisesRegex(ValueError, 'Copied JAR inventory differs'):
            parent.validate_overrides([row], {'mods/unit.jar': {'sha256': 'b'*64}}, features, pins)
        with self.assertRaisesRegex(ValueError, 'Copied JAR inventory differs'):
            parent.validate_overrides([row], {}, features, pins)

    def test_restart_rejects_changed_journal(self):
        with tempfile.TemporaryDirectory(dir='/home/dev/.tmp') as temp:
            root = Path(temp)
            (root / 'postclaim-restart-observation-v1.json').write_text(json.dumps({
                'schema': 'world_axiom_postclaim_restart_observation_v1', 'manifest_sha256': 'a'*64,
                'transaction': 'tx', 'journal_sha256': 'b'*64,
                'prior_target_process': '2@2026-10-31T00:00:00Z',
                'process': '3@2026-10-31T00:00:00Z',
                'case_observation': 'PASS_AWAITING_NORMAL_SHUTDOWN_AND_POSTEXIT_SAVE_VERIFICATION'}))
            (root / 'world/data/lineage').mkdir(parents=True)
            (root / 'world/data/lineage/world-axiom-journal-v1.json').write_text('{}')
            proof = {'transaction': 'tx', 'fixture': {'source_process': '1@2026-10-31T00:00:00Z',
                     'target_process': '2@2026-10-31T00:00:00Z'}}
            target = {'target_native_disk_proof': {'journal_sha256': 'b'*64}, 'promotion': proof}
            result = {'native_results': {'report': {'evidence': {'process_id': 3,
                      'process_started_at': '2026-10-31T00:00:00Z'}}}}
            with self.assertRaisesRegex(ValueError, 'released claim journal'):
                launch.verify_restart(root, target, proof, result, 'a'*64)


if __name__ == '__main__':
    unittest.main()
