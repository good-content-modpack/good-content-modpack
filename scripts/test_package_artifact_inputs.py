"""Unit tests of artifact admission with synthetic bytes; never run a packager."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
import zipfile

import package_artifact_inputs as pack


class ArtifactInputsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pack = self.root / 'pack'
        self.target = self.root / 'target'
        self.cache = self.root / 'cache'

    def manifest(self, id, filename='shared.jar', *, content=b'original', side='both', root=None, digest=True):
        mods = (root or self.pack) / 'mods'
        mods.mkdir(parents=True, exist_ok=True)
        path = mods / f'{id}.pw.toml'
        text = f'filename = "{filename}"\nside = "{side}"\n[download]\nurl = "https://example.invalid/{id}"\n'
        if digest:
            text += f'hash-format = "sha256"\nhash = "{hashlib.sha256(content).hexdigest()}"\n'
        path.write_text(text)
        return path

    @staticmethod
    def fetch(url, target):
        target.write_bytes(url.rsplit('/', 1)[-1].encode())

    def forbidden_fetch(self, *_):
        self.fail('artifact preflight failure started a download')

    def test_invalid_later_digest_or_destination_collision_rejects_before_any_mutation(self):
        self.manifest('a', content=b'a')
        invalid = self.manifest('z', 'broken.jar', digest=False)
        installed = self.target / 'mods/shared.jar'
        installed.parent.mkdir(parents=True)
        installed.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'must declare a supported, exact digest'):
            pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, self.forbidden_fetch)
        self.assertEqual(installed.read_bytes(), b'keep')
        self.assertFalse(self.cache.exists())
        invalid.unlink()
        self.manifest('z', 'SHARED.jar', content=b'z')
        for side in ('server', 'client'):
            with self.assertRaisesRegex(ValueError, 'conflicting artifact destination.*a.pw.toml.*z.pw.toml'):
                pack.resolve_artifacts(self.pack, self.target, side, self.cache, self.forbidden_fetch)
        self.assertEqual(installed.read_bytes(), b'keep')
        self.assertFalse(self.cache.exists())

    def test_materialized_files_never_share_a_writable_cache_inode(self):
        self.manifest('a', content=b'a')
        other = self.root / 'target2'
        self.assertEqual(pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, self.fetch), (0, 1))
        self.assertEqual(pack.resolve_artifacts(self.pack, other, 'server', self.cache, self.forbidden_fetch), (1, 0))
        relative = 'mods/shared.jar'
        (self.target / relative).write_bytes(b'changed in place')
        self.assertEqual((self.cache / relative).read_bytes(), b'a')
        self.assertEqual((other / relative).read_bytes(), b'a')

    def test_same_basename_with_different_pins_does_not_cross_contaminate_targets(self):
        other_manifest = self.root / 'pack2'
        self.manifest('a', content=b'a')
        self.manifest('b', content=b'b', root=other_manifest)
        barrier = Barrier(2)

        def resolve(root, destination):
            barrier.wait(timeout=5)
            return pack.resolve_artifacts(root, destination, 'server', self.cache, self.fetch)

        other = self.root / 'target2'
        with ThreadPoolExecutor(max_workers=2) as executor:
            jobs = [executor.submit(resolve, self.pack, self.target), executor.submit(resolve, other_manifest, other)]
            self.assertTrue(all(job.result(timeout=5) == (0, 1) for job in jobs))
        self.assertEqual((self.target / 'mods/shared.jar').read_bytes(), b'a')
        self.assertEqual((other / 'mods/shared.jar').read_bytes(), b'b')

    def test_failed_download_preserves_previous_destination_and_leaves_no_partial_bytes(self):
        self.manifest('a', content=b'a')
        existing = self.target / 'mods/shared.jar'
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b'before')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, lambda url, path: path.write_bytes(b'wrong'))
        self.assertEqual(existing.read_bytes(), b'before')
        self.assertFalse((self.cache / 'mods/shared.jar').exists())
        self.assertFalse(list(self.root.rglob('*.tmp')))

    def test_target_and_cache_links_fail_before_download_or_replacement(self):
        self.manifest('a', content=b'a')
        outside = self.root / 'outside'
        outside.mkdir()
        sentinel = outside / 'shared.jar'
        sentinel.write_bytes(b'unrelated')
        for base in (self.target, self.cache):
            base.mkdir()
            (base / 'mods').symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symbolic link'):
                pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, self.forbidden_fetch)
            self.assertEqual(sentinel.read_bytes(), b'unrelated')
            (base / 'mods').unlink()
        (self.pack / 'config').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symbolic link'):
            pack.copy_server_content(self.pack, self.target)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_server_copy_excludes_all_preinstalled_manifest_binaries_and_nonserver_descriptors(self):
        for name, side in [('graphics', 'client'), ('server', 'server'), ('shared', 'both'), ('oculus', 'both')]:
            self.manifest(name, f'{name}.jar', content=name.encode(), side=side)
            (self.pack / f'mods/{name}.jar').write_bytes(b'previous download')
        local = self.pack / 'mods/local.jar'
        local.write_bytes(b'local fixture')
        (self.pack / 'mods/first-person-particle-culling-0.1.jar').write_bytes(b'client-only fixture')
        pack.copy_server_content(self.pack, self.target)
        self.assertEqual({p.name for p in (self.target / 'mods').iterdir()}, {'server.pw.toml', 'shared.pw.toml', 'local.jar'})
        pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, self.fetch)
        self.assertEqual({p.name for p in (self.target / 'mods').glob('*.jar')}, {'local.jar', 'server.jar', 'shared.jar'})
        self.assertEqual((self.target / 'mods/local.jar').read_bytes(), local.read_bytes())

    def test_provider_members_must_match_source_bytes_on_each_side(self):
        source, server = self.root / 'provider.jar', self.root / 'server/provider.jar'
        server.parent.mkdir()
        source.write_bytes(b'pinned provider fixture')
        server.write_bytes(source.read_bytes())
        client = self.root / 'client.zip'

        def archive(member):
            with zipfile.ZipFile(client, 'w') as zip_:
                zip_.writestr('manifest.json', '{}')
                if member is not None:
                    zip_.writestr('overrides/mods/provider.jar', member)

        archive(None)
        with self.assertRaisesRegex(ValueError, 'client must contain'):
            pack.require_compatibility_provider(source, client, server)
        archive(b'wrong bytes')
        with self.assertRaisesRegex(ValueError, 'client compatibility provider bytes differ'):
            pack.require_compatibility_provider(source, client, server)
        archive(source.read_bytes())
        pack.require_compatibility_provider(source, client, server)
        server.write_bytes(b'wrong bytes')
        with self.assertRaisesRegex(ValueError, 'server does not contain'):
            pack.require_compatibility_provider(source, client, server)

    def test_hash_valid_resolved_support_archive_remains_nonshipping(self):
        test_artifact = self.root / 'fixture.jar'
        with zipfile.ZipFile(test_artifact, 'w') as jar:
            jar.writestr('META-INF/bc-playtest-support.json', '{}')
        content = test_artifact.read_bytes()
        self.manifest('fixture', 'fixture.jar', content=content)
        pack.resolve_artifacts(self.pack, self.target, 'server', self.cache, lambda url, path: path.write_bytes(content))
        with self.assertRaisesRegex(ValueError, 'nonshipping playtest support'):
            pack.check_no_test_support(self.target / 'mods')
