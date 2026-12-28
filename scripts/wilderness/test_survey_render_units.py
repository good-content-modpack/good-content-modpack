"""Pure survey admission and synthetic visual-ring tests; no world or resource archives."""
import argparse
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
import landscape
import render
import survey
from templates import DESIGNS, LOOT, DATA, stable_gzip, template


class SurveyRenderUnit(unittest.TestCase):
    def test_seed_and_sample_limits_with_exact_report_identity(self):
        seed = survey.bounded_int(-(1 << 63), (1 << 63) - 1, 'Java long seed')
        for valid in (-(1 << 63), 0, (1 << 63) - 1):
            self.assertEqual(valid, seed(str(valid)))
        for invalid in (str(-(1 << 63) - 1), str(1 << 63), 'not a number'):
            with self.assertRaises(argparse.ArgumentTypeError):
                seed(invalid)
        samples = survey.bounded_int(0, survey.MAX_SAMPLES, 'samples')
        self.assertEqual(0, samples('0'))
        self.assertEqual(256, samples('256'))
        for invalid in ('-1', '257', '2147483648'):
            with self.assertRaises(argparse.ArgumentTypeError):
                samples(invalid)
        with TemporaryDirectory() as root:
            path = Path(root) / 'sites.tsv'
            path.write_text('survey\t80\t-9223372036854775808\nunused malformed row\n')
            survey.verify_survey_identity(path, 80, -(1 << 63))
            with self.assertRaisesRegex(ValueError, 'survey identity mismatch'):
                survey.verify_survey_identity(path, 80, 1)

    def test_native_barrel_block_and_saved_entity_are_both_required(self):
        family = next(iter(LOOT))
        position = 1, 64, 2
        row = ['cache', landscape.PREFIX + family, '1', '64', '2', 'minecraft:plains', 'Block{minecraft:barrel}[open=false]']
        entity = dict(x=1, y=64, z=2, LootTable=LOOT[family], id='minecraft:barrel')
        chunk = dict(Status='minecraft:full', block_entities=[entity])
        self.assertEqual('minecraft:barrel', landscape.verify_saved_barrel(chunk, row, position))
        entity['id'] = 'lootr:lootr_barrel'
        with self.assertRaisesRegex(ValueError, r'ordinary vanilla barrel at \(1, 64, 2\).*lootr:lootr_barrel'):
            landscape.verify_saved_barrel(chunk, row, position)
        entity['id'] = 'minecraft:barrel'
        row[6] = 'Block{other:barrel}'
        with self.assertRaisesRegex(ValueError, 'other:barrel'):
            landscape.verify_saved_barrel(chunk, row, position)

    def test_cross_rescale_restores_perpendicular_extents_about_element_origin(self):
        rotation = {'axis':'y', 'angle':45, 'origin':(8, 8, 8)}
        corners = ((1, 0, 8), (15, 0, 8), (15, 16, 8))
        plain = [render.rotate_element(point, rotation) for point in corners]
        scaled = [render.rotate_element(point, dict(rotation, rescale=True)) for point in corners]
        self.assertAlmostEqual(14, scaled[1][0] - scaled[0][0])
        self.assertAlmostEqual(14, abs(scaled[1][2] - scaled[0][2]))
        self.assertLess(plain[1][0] - plain[0][0], 10)
        self.assertEqual([0, 0, 16], [point[1] for point in scaled])

    def test_explicit_air_and_omitted_headspace_produce_identical_shadow_pixels(self):
        ground = {'pos': [0, 0, 0], 'state': 0}
        explicit = {'pos': [1, 1, 0], 'state': 1}
        palette = [{'Name':'minecraft:stone'}, {'Name':'minecraft:air'}, {'Name':'minecraft:barrel'}]
        scene = {'size':[2, 2, 1], 'palette':palette, 'blocks':[ground]}
        def sprite(spec, *_):
            return Image.new('RGBA',(6,6), (0, 0, 0, 0) if 'barrel' in spec else (210, 200, 190, 255))
        with patch.object(render, 'sprite', sprite):
            base = render.view(scene)
            air = render.view(dict(scene, blocks=[ground, explicit]))
            shaded = render.view(dict(scene, blocks=[ground, dict(explicit, state=2)]))
        self.assertEqual(base.size, air.size)
        self.assertEqual(base.tobytes(), air.tobytes())
        self.assertNotEqual(base.tobytes(), shaded.tobytes())

    def test_gzip_bytes_match_reviewed_templates_without_generating_files(self):
        self.assertEqual(b'payload', gzip.decompress(stable_gzip(b'payload')))
        self.assertEqual(255, stable_gzip(b'payload')[9])
        for family, variants in DESIGNS.items():
            for i, (_, *layers) in enumerate(variants, 1):
                self.assertEqual((DATA / f'structures/wilderness/{family}_{i}.nbt').read_bytes(), template(family, layers))


if __name__ == '__main__':
    unittest.main()
