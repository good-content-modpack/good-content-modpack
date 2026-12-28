import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('ci_inputs', Path(__file__).with_name('verify-ci-inputs.py'))
CI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CI)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CiInputsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / 'admitted'
        self.url = 'https://example.invalid/manifest.json'
        self.client = 'https://example.invalid/client.zip?test=private'
        self.server = 'https://example.invalid/server.zip'
        self.data = {'schema': 'bc.ci_runtime_pair.v1', 'release_id': 'reviewed-fixture',
                     'client': {'url': self.client, 'sha256': sha(b'expected client')},
                     'server': {'url': self.server, 'sha256': sha(b'expected server')}}
        self.downloads = {self.client: b'expected client', self.server: b'expected server'}
        self.fetched = []

    def fetch(self, url, destination, **_):
        self.fetched.append(url)
        destination.write_bytes(self.downloads[url])

    def admit(self, expected=None):
        raw = json.dumps(self.data).encode()
        self.downloads[self.url] = raw
        return CI.admit_pair(self.url, expected or sha(raw), self.output, self.fetch)

    def test_both_sides_match_one_trusted_manifest_and_receipt_has_no_urls(self):
        receipt = self.admit()
        self.assertEqual(self.fetched, [self.url, self.client, self.server])
        self.assertEqual((self.output / 'client.zip').read_bytes(), b'expected client')
        self.assertEqual((self.output / 'server.zip').read_bytes(), b'expected server')
        durable = (self.output / 'verified-pair.json').read_text()
        self.assertEqual(json.loads(durable), receipt)
        self.assertNotIn(self.client, durable)
        self.assertEqual(receipt['release_id'], 'reviewed-fixture')

    def test_changed_manifest_fails_before_fetching_either_archive(self):
        with self.assertRaisesRegex(ValueError, 'trusted release manifest: SHA-256 mismatch'):
            self.admit('0' * 64)
        self.assertEqual(self.fetched, [self.url])
        self.assertFalse(self.output.exists())

    def test_mixed_archive_pair_has_no_admitted_candidate(self):
        self.downloads[self.server] = b'different build server'
        with self.assertRaisesRegex(ValueError, 'server runtime ZIP: SHA-256 mismatch'):
            self.admit()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_rejects_unsafe_urls_duplicate_keys_and_nonmatching_members(self):
        for url in ['http://example.invalid/archive', 'file:///not-an-archive', 'https://user@host/file',
                    'https://example.invalid/one\r\ntwo', 'https://example.invalid/file#fragment']:
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, 'expected an HTTPS URL'):
                CI.https(url)
        with self.assertRaisesRegex(ValueError, 'duplicate release manifest key'):
            CI.parse_manifest(b'{"client":{},"client":{}}')
        self.data['server'] = dict(self.data['client'])
        with self.assertRaisesRegex(ValueError, 'distinct artifacts'):
            self.admit()
        self.assertEqual(self.fetched, [self.url])

    def test_transport_restricts_both_initial_and_redirect_protocol(self):
        with patch.object(CI.subprocess, 'run') as invoke:
            CI.download(self.server, self.output)
        command = invoke.call_args.args[0]
        for option in ('--proto', '--proto-redir'):
            self.assertEqual(command[command.index(option) + 1], '=https')
        self.assertEqual(command[-2:], ['--', self.server])

    def test_wrong_tool_archive_is_rejected_regardless_of_its_source(self):
        cached = self.root / 'cached.zip'
        downloaded = self.root / 'downloaded.zip'
        for path in (cached, downloaded):
            path.write_bytes(b'different bytes')
            with self.assertRaisesRegex(ValueError, 'tool archive: SHA-256 mismatch'):
                CI.checked_bytes(path, sha(b'reviewed tool'), 'tool archive')
            path.write_bytes(b'reviewed tool')
            CI.checked_bytes(path, sha(b'reviewed tool'), 'tool archive')
