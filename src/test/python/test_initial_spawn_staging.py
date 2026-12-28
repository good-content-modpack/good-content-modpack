"""Policy and saved-state fixtures for the closed dedicated initial-spawn transaction.

Do not run without the project owner's explicit testing approval.
"""
import gzip
import importlib.util
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zipfile
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[3] / 'lineage-world-succession-and-inheritance-initial-spawn.py'
spec = importlib.util.spec_from_file_location('initial_spawn_staging', SCRIPT)
spawn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spawn)


def tag(tag_id, name, payload):
    encoded = name.encode('utf-8')
    return struct.pack('>BH', tag_id, len(encoded)) + encoded + payload


def compound(*entries):
    return b''.join(entries) + b'\0'


def number(name, value, tag_id=3):
    return tag(tag_id, name, struct.pack('>q' if tag_id == 4 else '>i', value))


class DedicatedSpawnStageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[3])
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'candidate'
        (self.root / spawn.RECEIPT.parent).mkdir(parents=True)
        (self.root / spawn.STATUS).write_text('pending\n')
        nbt = tag(10, '', compound(tag(10, 'Data', compound(
            number('SpawnX', 128), number('SpawnY', 72), number('SpawnZ', 128),
            tag(10, 'WorldGenSettings', compound(number('seed', 17, 4)))))))
        (self.root / 'level.dat').write_bytes(gzip.compress(nbt))
        self.receipt = (self.root / spawn.RECEIPT)
        self.receipt.write_text('\n'.join((
            'BC_INITIAL_SPAWN_ATTEMPT_V3', 'attempt\trun-1', 'target\tlineage',
            'number\t1', 'seed\t17', 'status\tresolved', 'provenance\trandom',
            'spawn\t128\t72\t128', 'biome\tminecraft:plains',
            'base_temp_mc\t0.6', 'min_temp_mc\t0.3', 'max_temp_mc\t0.8', '')))

    def test_fresh_world_requires_a_companion_mod_with_the_pre_entry_gate(self):
        (self.root / 'mods').mkdir()
        with self.assertRaisesRegex(RuntimeError, 'exactly one'):
            spawn.require_companion_admission_gate(self.root)
        with zipfile.ZipFile(self.root / 'mods' / 'lineage-world-succession-and-inheritance-0.1.0.jar', 'w') as compiled:
            compiled.writestr('com/goodcontent/lineage/InitialSpawnCreation.class', b'')
        with self.assertRaisesRegex(RuntimeError, 'lacks the pre-entry admission gate'):
            spawn.require_companion_admission_gate(self.root)

    def test_raw_seed_provenance_is_conservative(self):
        self.assertEqual('random', spawn.seed_mode(''))
        self.assertEqual('random', spawn.seed_mode(' \t '))
        self.assertEqual('explicit', spawn.seed_mode('0'))
        self.assertEqual('explicit', spawn.seed_mode('custom text'))
        self.assertEqual('unknown', spawn.seed_mode(None))

    def test_random_seed_retry_cannot_repeat_a_candidate_seed(self):
        used = {17}
        with patch.object(spawn.secrets, 'token_bytes', side_effect=[
                (17).to_bytes(8, 'big', signed=True), (19).to_bytes(8, 'big', signed=True)]):
            self.assertEqual(19, spawn.new_seed(used))
        self.assertEqual({17, 19}, used)

    def test_server_properties_preserve_explicit_input_and_close_all_public_listeners(self):
        raw = b'# original settings\nlevel-name=lineage\nlevel-seed=My Seed\nserver-ip=\nserver-port=25565\n'
        result = spawn.properties(spawn.staged_properties(raw, 'bc-initial-one', 'My Seed'))
        self.assertEqual('My Seed', result['level-seed'])
        self.assertEqual('127.0.0.1', result['server-ip'])
        self.assertEqual('0', result['server-port'])
        self.assertEqual('false', result['enable-rcon'])
        self.assertEqual('false', result['enable-query'])
        self.assertEqual('bc-initial-one', result['level-name'])
        self.assertNotIn('level-seed', spawn.properties(spawn.staged_properties(b'level-name=lineage\n', 'stage', None)))
        for ambiguous in (b'level-seed:My Seed\n', b' level-seed=My Seed\n',
                          b'level-seed=\nlevel-seed:Hidden Explicit\n'):
            with self.subTest(ambiguous=ambiguous), self.assertRaisesRegex(RuntimeError, 'ambiguous'):
                spawn.properties(ambiguous)

    def test_generator_settings_are_preserved_or_ambiguous_properties_refused(self):
        raw = (b'# selected\r\nlevel-name=lineage\r\nlevel-type=minecraft\\:large_biomes\r\n'
               b'generator-settings={"layers"\\:[1]}\r\nenable-rcon=true\r\n')
        staged = spawn.staged_properties(raw, 'stage-unit', None)
        self.assertIn(b'level-type=minecraft\\:large_biomes\n', staged)
        self.assertIn(b'generator-settings={"layers"\\:[1]}\n', staged)
        settings = spawn.properties(staged)
        self.assertEqual(('127.0.0.1', '0', 'false', 'false', 'false'), tuple(
            settings[key] for key in ('server-ip', 'server-port', 'enable-rcon', 'enable-query', 'enable-status')))
        for ambiguous in (b'enable-rcon:true\n', b'level-type minecraft:flat\n', b'enable\\-query=true\n',
                          b'motd=prefix' + b'\\' + b'\n continuation\n'):
            with self.subTest(properties=ambiguous), self.assertRaisesRegex(RuntimeError, 'ambiguous'):
                spawn.staged_properties(raw + ambiguous, 'stage-unit', None)

    def test_native_seed_contract_covers_numeric_text_and_boundary_provenance(self):
        self.assertEqual(17, spawn.expected_world_seed('random', '17'))
        self.assertEqual(17, spawn.expected_world_seed('explicit', ' \t+00017 '))
        self.assertEqual(96354, spawn.expected_world_seed('explicit', 'abc'))
        self.assertEqual(-(2**63), spawn.expected_world_seed('explicit', '-9223372036854775808'))
        self.assertEqual(2**63 - 1, spawn.expected_world_seed('explicit', '9223372036854775807'))
        self.assertEqual(-1773151197, spawn.expected_world_seed('explicit', '9223372036854775808'))
        self.assertIsNone(spawn.expected_world_seed('unknown', None))
        with self.assertRaisesRegex(RuntimeError, 'signed long'):
            spawn.expected_world_seed('random', '9223372036854775808')

    def test_matching_receipt_and_level_data_do_not_prove_the_chosen_seed(self):
        with self.assertRaisesRegex(RuntimeError, 'staged effective seed'):
            spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1, expected_seed=18)
        self.assertEqual('resolved', spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1, expected_seed=17))

    def test_zero_after_escalation_never_returns_verified_stage(self):
        process = Mock()
        process.poll.side_effect = [None, None, 0]
        process.wait.side_effect = [subprocess.TimeoutExpired('fake Forge process', 60), 0]
        with patch.object(spawn.subprocess, 'Popen', return_value=process):
            with self.assertRaisesRegex(RuntimeError, 'required shutdown escalation'):
                spawn.run_stage(self.root, self.root, 'random', 'lineage', 'run-1', 1, 600_000,
                                self.root.parent, [], None)
        process.terminate.assert_called_once()
        self.assertEqual('pending', (self.root / spawn.STATUS).read_text().strip())

    def test_receipt_or_retry_does_not_admit_a_late_or_missing_start_marker(self):
        marker = self.root / spawn.START
        for result in ('verified', 'retry'):
            if result == 'retry':
                self.receipt.unlink()
                (self.root / spawn.OUTCOME).write_text('BC_INITIAL_SPAWN_OUTCOME_V2\nkind\tretry\nreason\tno safe site\n')
            for inherited in (None, 800.0):
                with self.subTest(result=result, inherited=inherited):
                    marker.unlink(missing_ok=True)
                    process = Mock()
                    process.poll.side_effect = [None, 0]
                    def late_marker(_):
                        marker.write_bytes(spawn.START_RECORD)
                        return (0, True)
                    with patch.object(spawn.subprocess, 'Popen', return_value=process), \
                            patch.object(spawn, 'stopped', side_effect=late_marker), \
                            patch.object(spawn.time, 'monotonic', return_value=700.0):
                        with self.assertRaisesRegex(RuntimeError, 'observed native start marker'):
                            spawn.run_stage(self.root, self.root, 'random', 'lineage', 'run-1', 1, 600_000,
                                            self.root.parent, [], inherited)

    def test_observed_start_requires_complete_regular_record_and_keeps_prior_budget(self):
        marker = self.root / spawn.START
        marker.write_bytes(spawn.START_RECORD[:6])
        self.assertFalse(spawn.stage_started(marker))
        marker.unlink()
        marker.symlink_to(self.receipt)
        with self.assertRaisesRegex(RuntimeError, 'symlink'):
            spawn.stage_started(marker)
        marker.unlink()
        marker.write_bytes(spawn.START_RECORD)
        process = Mock()
        process.poll.side_effect = [None, 0]
        with patch.object(spawn.subprocess, 'Popen', return_value=process), \
                patch.object(spawn, 'stopped', return_value=(0, True)), \
                patch.object(spawn.time, 'monotonic', return_value=700.0):
            self.assertEqual(('verified', 720.0), spawn.run_stage(self.root, self.root, 'random', 'lineage',
                             'run-2', 2, 20_000, self.root.parent, [], 720.0))

    def test_expiry_at_final_stage_sync_leaves_target_absent_and_pending_evidence(self):
        target = self.root.parent / 'canonical'
        now = [99.0]
        sync = spawn.sync_directory
        def reach_deadline(path):
            sync(path)
            if path == self.root:
                now[0] = 100.0
        with patch.object(spawn, 'sync_directory', side_effect=reach_deadline), \
                patch.object(spawn.time, 'monotonic', side_effect=lambda: now[0]), \
                patch.object(spawn, 'rename_noreplace') as rename:
            with self.assertRaisesRegex(RuntimeError, 'expired before publication'):
                spawn.publish_verified_stage(self.root, target, 'resolved', 100.0)
            rename.assert_not_called()
        self.assertFalse(target.exists())
        self.assertTrue(self.receipt.is_file())
        self.assertTrue((self.root / 'level.dat').is_file())
        self.assertEqual('pending\n', (self.root / spawn.STATUS).read_text())

    def test_post_rename_errors_report_visible_world_and_keep_recovery_latch(self):
        original = b'level-name=lineage\nlevel-seed=17\n'
        sync, atomic = spawn.sync_directory, spawn.atomic_bytes
        for failure in ('root sync', 'property restore'):
            with self.subTest(failure=failure):
                pack = self.root.parent / failure
                pack.mkdir()
                final = pack / 'lineage'
                props = pack / 'server.properties'
                props.write_bytes(original)

                def fake_stage(root, stage, *args):
                    stage.mkdir()
                    (stage / spawn.RECEIPT.parent).mkdir(parents=True)
                    (stage / spawn.RECEIPT).write_bytes(self.receipt.read_bytes())
                    (stage / 'level.dat').write_bytes((self.root / 'level.dat').read_bytes())
                    return 'verified', spawn.time.monotonic() + 600

                sync_failed = False

                def checked_sync(path):
                    nonlocal sync_failed
                    if failure == 'root sync' and not sync_failed and path == pack and final.exists():
                        sync_failed = True
                        raise OSError('simulated sync failure')
                    sync(path)

                def checked_atomic(path, raw):
                    if failure == 'property restore' and path == props and raw == original:
                        raise OSError('simulated restore failure')
                    atomic(path, raw)

                with patch.object(spawn, 'require_companion_admission_gate'), \
                        patch.object(spawn, 'run_stage', side_effect=fake_stage), \
                        patch.object(spawn, 'receipt_info', return_value='resolved'), \
                        patch.object(spawn, 'sync_directory', side_effect=checked_sync), \
                        patch.object(spawn, 'atomic_bytes', side_effect=checked_atomic), \
                        patch.object(spawn, 'log') as log, \
                        patch.object(spawn.sys, 'argv', [str(SCRIPT), '--root', str(pack), '--world', 'lineage']):
                    self.assertEqual(1, spawn.main())
                self.assertIn('The final world exists', log.call_args.args[0])
                self.assertNotIn('no staged candidate was admitted', log.call_args.args[0])
                self.assertTrue((pack / '.lineage/initial-spawn/active-v2.tsv').is_file())
                self.assertTrue((final / 'level.dat').is_file())
                if failure == 'root sync':
                    self.assertEqual(original, props.read_bytes())
                    self.assertIn('could not be confirmed durable', log.call_args.args[0])
                else:
                    self.assertIn('restoration incomplete', log.call_args.args[0])

    def test_v3_receipt_matches_saved_state_without_a_biome_whitelist(self):
        # No config/lineage-biomes.txt exists in this fixture.
        self.assertEqual('resolved', spawn.receipt_info(
            self.root, 'run-1', 'lineage', 'random', 1))
        self.assertEqual('pending', (self.root / spawn.STATUS).read_text().strip())

    def test_v4_requires_nine_distinct_chunk_samples_and_matching_center(self):
        rows = self.receipt.read_text().splitlines()
        rows[0] = 'BC_INITIAL_SPAWN_ATTEMPT_V4'
        for index in range(9):
            x = (128 // 16 + index % 3 - 1) * 16 + 8
            z = (128 // 16 + index // 3 - 1) * 16 + 8
            if index == 4:
                x, z = 128, 128
            rows.append(f'sample\t{index}\t{x}\t72\t{z}\tminecraft:plains\t0.6')
        valid = '\n'.join(rows) + '\n'
        self.receipt.write_text(valid)
        self.assertEqual('resolved', spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1))
        for changed, message in (
                (valid.replace('sample\t0\t120', 'sample\t0\t128'), 'outside its chunk'),
                (valid.replace('sample\t8\t152', 'sample\t8\t120'), 'outside its chunk'),
                (valid.replace('sample\t8\t152', 'sample\t7\t152'), 'malformed'),
                (valid.replace('sample\t4\t128\t72', 'sample\t4\t128\t73'), 'outside its chunk'),
                (valid.replace('sample\t8\t152\t72\t152\tminecraft:plains\t0.6',
                               'sample\t8\t152\t72\t152\tminecraft:plains\t0.2'), 'climate bounds'),
                (valid.rsplit('sample\t8', 1)[0].rstrip() + '\n', 'line count')):
            with self.subTest(message=message):
                self.receipt.write_text(changed)
                with self.assertRaisesRegex(RuntimeError, message):
                    spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1)

    def test_v3_receipt_requires_exact_identity_saved_state_and_resolved_status(self):
        original = self.receipt.read_text()
        for before, after, error in (
                ('spawn\t128\t72\t128', 'spawn\t0\t72\t128', 'differs'),
                ('seed\t17', 'seed\t18', 'differs'),
                ('attempt\trun-1', 'attempt\tother', 'identity'),
                ('biome\tminecraft:plains', 'biome\tinvalid\tbiome', 'biome is malformed'),
                ('status\tresolved', 'status\tfallback', 'resolved V3 status'),
                ('number\t1', 'number\t1\textra', 'identity'),
                ('seed\t17', 'seed\t17\textra', 'seed is malformed')):
            with self.subTest(after=after):
                self.receipt.write_text(original.replace(before, after))
                with self.assertRaisesRegex(RuntimeError, error):
                    spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1)
        self.receipt.write_text(original.replace('provenance\trandom', 'provenance\texplicit')
                                .replace('status\tresolved', 'status\tfallback'))
        with self.assertRaisesRegex(RuntimeError, 'resolved V3 status'):
            spawn.receipt_info(self.root, 'run-1', 'lineage', 'explicit', 1)
        self.receipt.write_text(original + 'extra\tline\n')
        with self.assertRaisesRegex(RuntimeError, 'line count'):
            spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1)

    def test_v3_temperature_fields_are_finite_ordered_and_inclusive(self):
        original = self.receipt.read_text()
        for base in ('0.3', '0.8', '6.0E-1'):
            with self.subTest(base=base):
                self.receipt.write_text(original.replace('base_temp_mc\t0.6', 'base_temp_mc\t' + base))
                self.assertEqual('resolved', spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1))
        for before, after, error in (
                ('base_temp_mc\t0.6', 'base_temp_mc\t0.2', 'inclusive range'),
                ('max_temp_mc\t0.8', 'max_temp_mc\t0.4', 'inclusive range'),
                ('min_temp_mc\t0.3', 'min_temp_mc\t0.9', 'inclusive range'),
                ('base_temp_mc\t0.6', 'base_temp_mc\tNaN', 'malformed'),
                ('base_temp_mc\t0.6', 'base_temp_mc\t1e999', 'not finite'),
                ('min_temp_mc\t0.3', 'min_temp_mc\tInfinity', 'malformed'),
                ('max_temp_mc\t0.8', 'max_temp_mc\t-1e999', 'not finite'),
                ('base_temp_mc\t0.6', 'min_temp_mc\t0.6', 'base_temp_mc is malformed'),
                ('max_temp_mc\t0.8', 'max_temp_mc\t0.8\t0.9', 'max_temp_mc is malformed')):
            with self.subTest(after=after):
                self.receipt.write_text(original.replace(before, after))
                with self.assertRaisesRegex(RuntimeError, error):
                    spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1)

    def test_historical_v2_is_opt_in_and_never_accepted_for_new_candidates(self):
        old = self.receipt.read_text().splitlines()[:9]
        old[0] = 'BC_INITIAL_SPAWN_ATTEMPT_V2'
        self.receipt.write_text('\n'.join(old) + '\n')
        with self.assertRaisesRegex(RuntimeError, 'requires a V3'):
            spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1)
        self.assertEqual('resolved', spawn.receipt_info(
            self.root, 'run-1', 'lineage', 'random', 1, legacy_v2=True))
        old[5] = 'status\tfallback'
        self.receipt.write_text('\n'.join(old) + '\n')
        with self.assertRaisesRegex(RuntimeError, 'unsafe fallback'):
            spawn.receipt_info(self.root, 'run-1', 'lineage', 'random', 1, legacy_v2=True)
        old[6] = 'provenance\texplicit'
        self.receipt.write_text('\n'.join(old) + '\n')
        self.assertEqual('fallback', spawn.receipt_info(
            self.root, 'run-1', 'lineage', 'explicit', 1, legacy_v2=True))

    def test_publication_never_replaces_an_occupied_world_name(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[3]) as temp:
            source, target = Path(temp) / 'closed-candidate', Path(temp) / 'player-world'
            source.mkdir()
            target.mkdir()
            (source / 'level.dat').write_bytes(b'candidate')
            (target / 'level.dat').write_bytes(b'keep this world')
            with self.assertRaises(FileExistsError):
                spawn.rename_noreplace(source, target)
            self.assertEqual(b'candidate', (source / 'level.dat').read_bytes())
            self.assertEqual(b'keep this world', (target / 'level.dat').read_bytes())

    def test_login_marker_or_player_data_forbids_candidate_promotion(self):
        (self.root / spawn.LOGIN).write_text('BC_INITIAL_SPAWN_LOGIN_V1\n')
        with self.assertRaisesRegex(RuntimeError, 'login marker'):
            spawn.ensure_uninhabited(self.root)
        (self.root / spawn.LOGIN).unlink()
        (self.root / 'playerdata').mkdir()
        (self.root / 'playerdata' / 'someone.dat').write_bytes(b'')
        with self.assertRaisesRegex(RuntimeError, 'player data'):
            spawn.ensure_uninhabited(self.root)


if __name__ == '__main__':
    unittest.main()
