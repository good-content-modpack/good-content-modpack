import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch


PACK = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('world_axiom_admission', PACK / 'world-axioms.py')
AXIOMS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AXIOMS)


class WorldAxiomAdmissionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root / '.lineage'
        self.state.mkdir()
        self.world = self.root / 'world'
        self.world.mkdir()
        self.level = self.world / 'level.dat'
        self.level.write_bytes(b'unit fixture level file')
        self.snapshot = self.world / AXIOMS.SNAPSHOT
        self.snapshot.parent.mkdir(parents=True)
        self.promoted = self.state / 'world-axioms-v1.json'
        self.set_generation(1)
        self.build = dict(schema='world_axioms_v1', phase='committed', lineage='lineage-unit', base_generation=0,
                          revision=0, transaction='tx-unit', source_world='world', selected=[], configuration={},
                          payloads={}, nominators={})
        self.build['sha256'] = hashlib.sha256(AXIOMS.compact(self.build)).hexdigest()

    def set_generation(self, number):
        (self.state / 'lineage-v5.tsv').write_text(
            f'BC_PRESTIGE_LINEAGE_V5\nlineage\tlineage-unit\ntotal_prestiges\t{number}\ngeneration\t{number}\n')

    def rejected_before_projection(self, message):
        with patch.object(AXIOMS, 'project') as project:
            with self.assertRaisesRegex(ValueError, message):
                AXIOMS.run('normal', self.root, self.world)
            project.assert_not_called()

    def test_established_world_requires_both_identical_snapshots(self):
        self.rejected_before_projection('matching world and promoted')
        raw = AXIOMS.encoded(self.build)
        self.snapshot.write_bytes(raw)
        self.rejected_before_projection('matching world and promoted')
        altered = dict(self.build, transaction='tx-mismatch')
        altered.pop('sha256')
        altered['sha256'] = hashlib.sha256(AXIOMS.compact(altered)).hexdigest()
        self.promoted.write_bytes(AXIOMS.encoded(altered))
        self.rejected_before_projection('differs from canonical save')
        self.promoted.write_bytes(raw)
        with patch.object(AXIOMS, 'project') as project:
            AXIOMS.run('normal', self.root, self.world)
            project.assert_called_once_with(self.root, self.world, self.build)

    def test_recovery_marker_and_nonworld_path_reject_before_projection(self):
        self.set_generation(0)
        marker = self.state / 'initial-spawn/active-v2.tsv'
        marker.parent.mkdir()
        marker.write_bytes(b'interrupted')
        self.rejected_before_projection('Interrupted initial-spawn')
        marker.unlink()
        self.level.unlink()
        self.rejected_before_projection('regular level.dat')

    def test_generator_projection_understands_whitespace_and_preserves_other_lines(self):
        props = self.root / 'server.properties'
        before = b'# Forge settings\r\nlevel-name=world\r\n\tlevel-type\tminecraft:large_biomes\r\nmotd=world'
        props.write_bytes(before)
        projected = AXIOMS.preset(self.root, None)
        self.assertEqual(b'# Forge settings\r\nlevel-name=world\r\nlevel-type=minecraft:normal\r\nmotd=world', projected)
        self.assertEqual(before, props.read_bytes())
        runtime = self.root / AXIOMS.RUNTIME
        runtime.parent.mkdir(parents=True)
        runtime.write_bytes(AXIOMS.encoded({'schema': 'world_axioms_runtime_v1', 'lineage': self.build['lineage'],
                                            'generation': 1, 'transaction': self.build['transaction'],
                                            'selected': [], 'configuration': {}, 'build_sha256': self.build['sha256']}))
        props.write_bytes(b'level-type : minecraft\\:normal\r')
        AXIOMS.validate_projection(self.root, self.world, self.build)
        props.write_bytes(b'level-type minecraft:large_biomes\r')
        with self.assertRaisesRegex(ValueError, 'Native generator preset'):
            AXIOMS.validate_projection(self.root, self.world, self.build)

    def test_duplicate_and_ambiguous_generator_properties_abort_before_writes(self):
        props = self.root / 'server.properties'
        for bad in (b'level-type=minecraft:normal\nlevel-type minecraft:normal\n',
                    b'level-type=minecraft:' + b'\\' + b'\n normal\n',
                    b'mo\\td=unit fixture\nlevel-type=minecraft:normal\n'):
            with self.subTest(properties=bad):
                props.write_bytes(bad)
                with patch.object(AXIOMS, 'write_pack') as pack, patch.object(AXIOMS, 'atomic') as atomic:
                    with self.assertRaises(ValueError):
                        AXIOMS.project(self.root, self.world, None)
                    pack.assert_not_called()
                    atomic.assert_not_called()
                self.assertEqual(bad, props.read_bytes())

    def test_expanding_max_size_native_feature_rejected_before_projection_writes(self):
        mods = self.root / 'mods'
        mods.mkdir()
        raw = (b'{"placement":[{"type":"minecraft:height_range","height":{"type":"minecraft:uniform",'
               b'"min_inclusive":{"absolute":0},"max_inclusive":{"absolute":16}}}]}').ljust(65536)
        with zipfile.ZipFile(mods / 'ore-deposits-and-surface-samples-unit.jar', 'w') as jar:
            for variant in ('home', 'echo'):
                jar.writestr(f'data/ore_deposits/worldgen/placed_feature/copper_bloom_{variant}.json', raw)
        (self.root / 'server.properties').write_bytes(b'level-type=minecraft:normal\n')
        build = dict(self.build, selected=['deep_compact'],
                     configuration={'deep_compact': {'band': 'deep', 'deposit': 'copper_bloom'}})
        with patch.object(AXIOMS, 'write_pack') as pack, patch.object(AXIOMS, 'atomic') as atomic:
            with self.assertRaisesRegex(ValueError, 'exceeds validation size limit'):
                AXIOMS.project(self.root, self.world, build)
            pack.assert_not_called()
            atomic.assert_not_called()
        build['configuration']['deep_compact']['band'] = 'shallow'
        self.assertEqual(3, len(AXIOMS.ore_projection(self.root, build)))

    def test_interrupted_cleanup_leaves_active_and_recovery_names_usable(self):
        def interrupt(retired):
            (retired / 'pack' / '.world-axioms-owned.json').unlink()
            raise OSError('interrupted after marker removal')

        target = self.world / AXIOMS.PACK
        work = self.world / '.world-axioms-projection'
        original = {'pack.mcmeta': b'original'}
        replacement = {'pack.mcmeta': b'replacement'}
        for mode in ('replace', 'resume', 'neutral'):
            with self.subTest(mode=mode):
                AXIOMS.write_pack(self.world, original, self.build)
                if mode == 'resume':
                    # Model a collision-free swap which exposed a completed new pack
                    # before deleting the old one.
                    target.rename(work / 'previous')
                    AXIOMS.owned_pack(self.world, work / 'previous')
                    target.mkdir()
                    (target / 'pack.mcmeta').write_bytes(replacement['pack.mcmeta'])
                    (target / '.world-axioms-owned.json').write_bytes(
                        (work / 'previous' / '.world-axioms-owned.json').read_bytes())
                next_files = {} if mode == 'neutral' else replacement
                with patch.object(AXIOMS.shutil, 'rmtree', side_effect=interrupt):
                    with self.assertRaisesRegex(OSError, 'interrupted after marker removal'):
                        AXIOMS.write_pack(self.world, next_files, self.build)
                self.assertFalse((work / 'previous').exists())
                self.assertEqual(mode != 'neutral', target.exists())
                AXIOMS.write_pack(self.world, next_files, self.build)
                if mode != 'neutral':
                    self.assertEqual(replacement['pack.mcmeta'], (target / 'pack.mcmeta').read_bytes())
                else:
                    self.assertFalse(target.exists())

    def test_retained_health_not_substituted_for_live_file(self):
        raw = AXIOMS.encoded(self.build)
        self.snapshot.write_bytes(raw)
        control = self.state / 'control'
        control.mkdir()
        (control / 'world-axiom-reset-v1.json').write_bytes(raw)
        health = dict(schema='world_axiom_health_v1', status='healthy', lineage='lineage-unit', transaction='tx-unit',
                      generation=1, build_sha256=self.build['sha256'])
        live = control / 'world-axiom-health-v1.json'
        live.write_bytes(AXIOMS.encoded(health))
        retained = self.state / 'retained-health.json'
        retained.write_bytes(AXIOMS.encoded(dict(health, transaction='tx-mismatch')))
        with patch.object(AXIOMS, 'reset_identity'), patch.object(AXIOMS, 'validate_projection'):
            self.assertEqual(AXIOMS.health(self.root, self.world), self.build)
            with self.assertRaisesRegex(ValueError, 'health identity/digest mismatch'):
                AXIOMS.run('health', self.root, self.world, retained)
            retained.write_bytes(live.read_bytes())
            AXIOMS.run('health', self.root, self.world, retained)
