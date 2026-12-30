import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location("materializer", Path(__file__).parents[2] / "main/resources/materialize_client.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def artifact(project=1, file=2, path="mods/pinned.jar", sha=None):
    return {"project_id": project, "file_id": file, "path": path, "url": "https://example.invalid/pinned",
            "hash_format": "sha256", "hash": sha or "0" * 64}


class ArtifactPlanUnitTest(unittest.TestCase):
    def plan(self, entries, artifacts):
        return module.client_artifact_plan({"files": entries}, {"schema": "bc.client_artifacts.v1", "artifacts": artifacts})

    def test_allows_only_explicitly_exported_optional_ids(self):
        required = {"projectID": 1, "fileID": 2}
        optional = {"projectID": 3, "fileID": 4, "required": False}
        second = artifact(3, 4, "mods/optional.jar")
        self.assertEqual(1, len(self.plan([required, optional], [artifact()])))
        self.assertEqual(2, len(self.plan([required, optional], [artifact(), second])))
        with self.assertRaisesRegex(ValueError, "unexpected or duplicate"):
            self.plan([required], [artifact(), second])
        with self.assertRaisesRegex(ValueError, "missing exported"):
            self.plan([required, optional], [second])
        with self.assertRaisesRegex(ValueError, "positive exported"):
            self.plan([required], [{key: val for key, val in artifact().items() if key != "project_id"}])

    def test_rejects_duplicate_destinations_after_normalization(self):
        manifest = [{"projectID": 1, "fileID": 2}, {"projectID": 3, "fileID": 4}]
        for path in ("mods/pinned.jar", "mods//pinned.jar", "mods/PINNED.jar"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "duplicate client artifact destination"):
                self.plan(manifest, [artifact(), artifact(3, 4, path)])


class MaterializerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "client.zip"
        self.client = self.root / "client"
        self.cache = self.root / "cache"
        self.env = patch.dict(os.environ, BC_SESSION_ARTIFACT_CACHE=str(self.cache))
        self.env.start()
        self.addCleanup(self.env.stop)

    def bundle(self, artifacts=None, files=None, extra=None):
        manifest = {"overrides": "overrides", "files": files or [], "minecraft": {"version": "1.20.1"}}
        lock = {"schema": "bc.client_artifacts.v1", "artifacts": artifacts or []}
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("good-content-artifacts.json", json.dumps(lock))
            archive.writestr("overrides/options.txt", "packaged setting")
            for name, content in (extra or {}).items():
                archive.writestr(name, content)

    def test_uses_packaged_overrides_not_a_live_checkout(self):
        self.bundle()
        (self.root / "options.txt").write_text("unpackaged change")
        module.materialize(self.archive, self.client)
        self.assertEqual("packaged setting", (self.client / "options.txt").read_text())
        self.assertTrue((self.root / "client-manifest.json").is_file())

    def test_will_not_reuse_an_existing_fixture(self):
        self.bundle()
        self.client.mkdir()
        with self.assertRaises(ValueError):
            module.materialize(self.archive, self.client)

    def test_required_exported_ids_must_be_in_the_lock(self):
        self.bundle(files=[{"projectID": 1, "fileID": 2, "required": True}])
        with self.assertRaisesRegex(ValueError, "missing exported"):
            module.materialize(self.archive, self.client)

    def test_matching_content_addressed_cache_needs_no_download(self):
        payload = b"pinned fixture artifact"
        digest = hashlib.sha256(payload).hexdigest()
        cached = self.cache / "sha256" / digest
        cached.parent.mkdir(parents=True)
        cached.write_bytes(payload)
        self.bundle(artifacts=[artifact(sha=digest)], files=[{"projectID": 1, "fileID": 2}])
        with patch.object(module.urllib.request, "urlopen", side_effect=AssertionError("unexpected network")):
            module.materialize(self.archive, self.client)
        self.assertEqual(payload, (self.client / "mods/pinned.jar").read_bytes())

    def test_corrupt_cache_is_replaced_before_client_files_are_accepted(self):
        payload = b'pinned' * 200000
        digest = hashlib.sha256(payload).hexdigest()
        cached = self.cache / 'sha256' / digest
        cached.parent.mkdir(parents=True)
        cached.write_bytes(payload[:-1] + b'?')
        self.bundle(artifacts=[artifact(sha=digest)], files=[{'projectID': 1, 'fileID': 2}])
        with patch.object(module.urllib.request, 'urlopen', return_value=io.BytesIO(payload)) as download:
            module.materialize(self.archive, self.client)
        download.assert_called_once()
        self.assertEqual(cached.read_bytes(), payload)
        self.assertEqual((self.client / 'mods/pinned.jar').read_bytes(), payload)
        self.assertFalse(cached.samefile(self.client / 'mods/pinned.jar'))

    def test_bad_copy_is_removed_but_existing_destination_is_never_replaced(self):
        source = self.root / 'bad'
        target = self.root / 'destination'
        source.write_bytes(b'wrong')
        self.assertFalse(module.copy_verified(source, target, 'sha256', '0' * 64))
        self.assertFalse(target.exists())
        target.write_bytes(b'preserved')
        with self.assertRaises(FileExistsError):
            module.copy_verified(source, target, 'sha256', '0' * 64)
        self.assertEqual(target.read_bytes(), b'preserved')

    def test_wrong_download_cannot_populate_cache(self):
        digest = hashlib.sha256(b"expected").hexdigest()
        self.bundle(artifacts=[artifact(sha=digest)], files=[{"projectID": 1, "fileID": 2}])
        with patch.object(module.urllib.request, "urlopen", return_value=io.BytesIO(b"wrong")):
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                module.materialize(self.archive, self.client)
        self.assertFalse((self.cache / "sha256" / digest).exists())

    def test_archive_traversal_is_rejected(self):
        self.bundle(extra={"overrides/../../escape": "unsafe"})
        with self.assertRaises(ValueError):
            module.materialize(self.archive, self.client)
        self.assertFalse((self.root / "escape").exists())

    def test_symlink_is_rejected(self):
        self.bundle()
        entry = zipfile.ZipInfo("overrides/link")
        entry.external_attr = 0o120777 << 16
        with zipfile.ZipFile(self.archive, "a") as archive:
            archive.writestr(entry, "../outside")
        with self.assertRaisesRegex(ValueError, "symlink"):
            module.materialize(self.archive, self.client)


if __name__ == "__main__":
    unittest.main()
