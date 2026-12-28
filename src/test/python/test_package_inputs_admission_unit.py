"""Pure command admission/cache tests; never invoke a package or stage a real artifact."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import zipfile

import wave2_recipe_other_mellarium_test as mellarium
from prepare_dev_inputs import required_inputs

PACK = Path(__file__).resolve().parents[3]


class PackageInputsAdmissionUnit(TestCase):
    def test_invalid_resolve_side_stops_before_invoking_artifact_helper(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shell = root / 'package.sh'
            shutil.copy2(PACK / 'package.sh', shell)
            (root / 'scripts').mkdir()
            (root / 'scripts/package_artifact_inputs.py').write_text('raise RuntimeError("unexpected artifact helper invocation")\n')
            target, cache = root / 'target', root / 'cache'
            proc = subprocess.run(['bash', shell, 'resolve', root, target, 'both'], text=True, capture_output=True,
                                  timeout=5, env=dict(os.environ, BC_PACKAGE_ARTIFACT_CACHE=str(cache)))
            self.assertEqual(1, proc.returncode)
            self.assertIn('side must be client or server', proc.stderr)
            self.assertNotIn('unexpected artifact helper', proc.stderr)
            self.assertFalse(target.exists())
            self.assertFalse(cache.exists())

    def test_cached_libraries_copy_is_private_from_the_pinned_tree(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / 'cache'
            (cache / 'libraries/group').mkdir(parents=True)
            source = cache / 'libraries/group/fixture.bin'
            source.write_bytes(b'read-only cache bytes')
            target = root / 'target'
            target.mkdir()
            script = 'source "$1"; copy_cached_libraries "$2" "$3"'
            subprocess.run(['bash', '-c', script, 'fixture', PACK / 'package.sh', cache, target], timeout=5, check=True)
            private = target / 'libraries/group/fixture.bin'
            self.assertFalse(source.samefile(private))
            self.assertEqual(source.read_bytes(), private.read_bytes())
            private.write_bytes(b'private copy')
            self.assertEqual(b'read-only cache bytes', source.read_bytes())

    def test_mellarium_resolves_exact_active_cache_pin_from_relocated_metadata(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'mods'
            folder.mkdir()
            cache = root / 'relocated-cache'
            actual = cache / 'mods' / 'fixture-provider.jar'
            actual.parent.mkdir(parents=True)
            path = 'data/complicated_bees/recipes/one.json'
            with zipfile.ZipFile(actual, 'w') as jar:
                jar.writestr(path, json.dumps({'recipe': 'approved bytes'}))
            digest = hashlib.sha256(actual.read_bytes()).hexdigest()
            (folder / 'complicated-bees.pw.toml').write_text(f'filename = "{actual.name}"\n[download]\nhash-format = "sha256"\nhash = "{digest}"\n')
            self.assertEqual([('mods', {'filename':actual.name,'download':{'hash-format':'sha256','hash':digest}})], required_inputs(root))
            with mock.patch.dict(os.environ, {'BC_PACKAGE_ARTIFACT_CACHE':str(cache)}):
                self.assertEqual({'recipe':'approved bytes'}, mellarium.native('one', root))
                with zipfile.ZipFile(actual, 'w') as jar:
                    jar.writestr(path, json.dumps({'recipe': 'changed bytes'}))
                with self.assertRaisesRegex(ValueError, 'changed pinned native source-test archive'):
                    mellarium.native('one', root)
