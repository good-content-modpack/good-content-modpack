from hashlib import sha512
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import patch_mellow as mellow  # noqa: E402


class HistoricalShaderOutputUnit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.active = self.root / 'shaderpacks'
        self.active.mkdir()
        self.selected = self.active / mellow.ACTIVE_SHADER
        self.settings = self.selected.with_suffix('.zip.txt')
        self.selected.write_bytes(b'live shader')
        self.settings.write_bytes(b'live settings')
        self.source = self.root / 'upstream.zip'
        program = 'bool transition_to_dh(\nif (transition_to_dh(PlayerPos, true, Dither)) {\n    discard;\n}'
        with ZipFile(self.source, 'w') as out:
            for name in mellow.PROGRAMS:
                out.writestr(f'shaders/program/{name}.fsh', program)
            out.writestr('shaders/lib/distant_horizons.glsl', 'bool transition_to_dh(')
            for name in ('dh_terrain', 'dh_water'):
                out.writestr(f'shaders/program/{name}.vsh', 'void main() {\n    init_generic();\n}')
            for ext in ('vsh', 'fsh'):
                out.writestr(f'shaders/world0/gbuffers_textured_lit.{ext}', '#include something')
        self.original = self.source.read_bytes()
        self.enterContext(patch.multiple(mellow, ACTIVE_SHADER_DIR=self.active, UPSTREAM=sha512(self.original).hexdigest()))
        self.output = self.root / 'historical.zip'

    def test_publish_replaces_only_explicit_offline_archive(self):
        self.output.write_bytes(b'old historical shader')
        mellow.build(self.source, self.output)
        with ZipFile(self.output) as out:
            self.assertIsNone(out.testzip())
            self.assertIn(b'MELLOW_PARTICLE_PASS', out.read('shaders/world0/gbuffers_particles.fsh'))
        self.assertEqual(b'live shader', self.selected.read_bytes())
        self.assertEqual(b'live settings', self.settings.read_bytes())
        self.assertEqual(self.original, self.source.read_bytes())

    def test_reject_same_file_symlink_hardlink_and_live_directory(self):
        symlink = self.root / 'sym.zip'
        symlink.symlink_to(self.source)
        hard_source = self.root / 'hard-source.zip'
        hard_active = self.root / 'hard-live.zip'
        hard_options = self.root / 'hard-options.zip'
        for path, original in [(hard_source, self.source), (hard_active, self.selected), (hard_options, self.settings)]:
            os.link(original, path)
        active_alias = self.root / 'shaderpacks-alias'
        active_alias.symlink_to(self.active, target_is_directory=True)
        for target in (self.source, symlink, hard_source, hard_active, hard_options, self.selected, active_alias / 'nested.zip'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                mellow.build(self.source, target)
        self.assertEqual(self.original, self.source.read_bytes())
        self.assertEqual(b'live shader', self.selected.read_bytes())
        self.assertEqual(b'live settings', self.settings.read_bytes())

    def test_patch_and_validation_failures_leave_preexisting_output_unchanged(self):
        self.output.write_bytes(b'existing destination')
        faults = [
            (patch.object(mellow, 'patch', side_effect=ValueError('failed to patch')), ValueError, 'failed to patch'),
            (patch.object(ZipFile, 'testzip', return_value='failed entry'), ValueError, 'archive failed validation'),
            (patch.object(mellow.os, 'replace', side_effect=OSError('failed to publish')), OSError, 'failed to publish'),
        ]
        for fault, error, message in faults:
            with self.subTest(phase=message):
                with fault, self.assertRaisesRegex(error, message):
                    mellow.build(self.source, self.output)
                self.assertEqual(b'existing destination', self.output.read_bytes())
                self.assertEqual(self.original, self.source.read_bytes())
                self.assertEqual([], list(self.root.glob('.*.tmp')))


if __name__ == '__main__':
    unittest.main()
