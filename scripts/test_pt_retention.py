"""Checkout retirement controls using disposable Git repositories and signed receipts."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pt_retention
from pt_control import Control, mutex
from pt_plan import PACK, git
from pt_records import Records
from pt_snapshot import jar_hash
from pt_storage import identity


class Retirement(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.records = Records(self.home / 'state')
        self.live = self.home / PACK
        self.live.mkdir()
        self.work = self.home / '.tmp/pt-sources-control'
        self.work.mkdir(parents=True, mode=0o700)
        (self.work / 'mod_source').mkdir()
        self.clone = self.work / PACK
        git(self.live, 'init', '-q', '-b', 'main')
        git(self.live, 'remote', 'add', 'origin', 'https://github.com/good-content-modpack/good-content-modpack.git')
        for name in ('source', 'index.toml', 'pack.toml'):
            (self.live / name).write_text(name)
        git(self.live, 'add', '.')
        git(self.live, '-c', 'user.name=fixture', '-c', 'user.email=fixture@localhost', 'commit', '-qm', 'fixture')
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(self.live), str(self.clone)], check=True)
        git(self.clone, 'remote', 'set-url', 'origin', git(self.live, 'remote', 'get-url', 'origin'))
        git(self.clone, 'checkout', '-q', '--detach')
        self.commits = {PACK: git(self.live, 'rev-parse', 'HEAD')}
        (self.work / 'sources.json').write_text(json.dumps({'sources': {'components': {PACK: {'commit': self.commits[PACK]}}}}))
        self.metadata = {name: jar_hash(self.clone / name) for name in ('pack.toml', 'index.toml')}
        self.records.put('packages/00000001.json', dict(serial=1, previous=None, proofs={}, work=str(self.home / 'candidate')))
        self.proof = self.clone / 'build/test-results/test/TEST-main.xml'
        self.proof.parent.mkdir(parents=True)
        self.proof.write_text('signed proof')
        self.log = self.clone / 'generated/test-evidence/pt-1/smoke/server.log'
        self.log.parent.mkdir(parents=True)
        self.log.write_text('log')
        self.base = Path('attempts/1')
        self.plan = dict(serial=1, work=str(self.work), commits=self.commits, owned=identity(self.work),
                         order=['pack-unit'], metadata=self.metadata)
        self.result = dict(status='passed', serial=1, attempt='1', proofs={str(self.proof): jar_hash(self.proof)})

    def seal(self, reason='superseded'):
        self.records.put(self.base / 'plan.json', self.plan)
        self.records.put(self.base / 'pack-unit/result.json', self.result)
        self.records.put(self.base / 'end.json', {'reason': reason})

    def sweep(self, apply=True):
        with patch('pathlib.Path.home', return_value=self.home), patch('pt_retention.busy', return_value=False):
            return pt_retention.sweep(self.records, self.live, apply=apply)

    def test_sweeps_do_not_scan_during_either_lane_even_before_active_json(self):
        root = self.records.root
        (root / 'diagnostics').mkdir()
        with patch('pt_retention._sweep') as scan:
            for lane in (root, root / 'diagnostics'):
                with mutex(lane / 'release.lock'):
                    for apply in (False, True):
                        with self.assertRaises(pt_retention.StorageBusy):
                            self.sweep(apply)
                    pt_retention.automatic(self.records, self.live)
            scan.assert_not_called()
            self.sweep(False)
            scan.assert_called_once_with(self.records, self.live, False)

    def test_per_run_cleanup_yields_to_peer_and_blocks_new_work_during_scan(self):
        root = self.records.root
        lane = root / 'diagnostics'
        lane.mkdir()
        with Control(root, 'test').own() as rc:
            with Control(lane, 'retry').own() as retry:
                for owner in (rc, retry):
                    with self.assertRaises(pt_retention.StorageBusy):
                        with pt_retention.maintenance(root, owner=owner):
                            self.fail('cleanup overlapped another lane')
            with pt_retention.maintenance(root, owner=rc):
                with self.assertRaises(BlockingIOError):
                    with mutex(lane / 'release.lock', wait=False):
                        self.fail('peer admitted during cleanup')
        with pt_retention.maintenance(root):
            with self.assertRaises(BlockingIOError):
                with Control(root, 'test').own():
                    self.fail('test admitted during cleanup')

    def test_superseded_is_idempotent_preserves_logs_proofs_and_untracked_content(self):
        self.seal()
        real = self.clone / 'saves/personal/level.dat'
        real.parent.mkdir(parents=True)
        real.write_text('player data')
        self.assertEqual(self.sweep(False)[str(self.work)]['checkouts'], 1)
        self.assertTrue((self.clone / '.git').is_dir())
        self.sweep()
        self.assertFalse((self.clone / '.git').exists())
        self.assertFalse((self.clone / 'source').exists())
        self.assertEqual(real.read_text(), 'player data')
        self.assertEqual(self.log.read_text(), 'log')
        self.assertEqual(jar_hash(self.proof), self.result['proofs'][str(self.proof)])
        self.assertEqual(self.sweep(), {})
        self.assertTrue((self.live / '.git').is_dir())

    def test_failure_and_interrupted_suite_are_retained(self):
        self.result['status'] = 'failed'
        self.seal()
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')
        self.assertTrue((self.clone / '.git').is_dir())

    def test_inflight_result_is_not_assumed_successful_after_owner_loss(self):
        self.records.put(self.base / 'plan.json', self.plan)
        self.records.put(self.base / 'pack-unit/start.json', {})
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_dirty_checkout_and_changed_metadata_refuse_retirement(self):
        self.seal()
        for name in ('source', 'pack.toml'):
            path = self.clone / name
            path.write_text('do not lose me')
            self.assertIn('unexpected edits', self.sweep()[str(self.work)])
            self.assertEqual(path.read_text(), 'do not lose me')
            path.write_text(name)
        git(self.clone, 'switch', '-q', '-c', 'active-development')
        self.assertIn('not an independent detached', self.sweep()[str(self.work)])

    def test_active_or_replaced_checkout_is_untouchable(self):
        self.seal()
        with patch('pt_retention.active', return_value={'id': 'active', 'work': str(self.work)}):
            self.assertEqual(self.sweep()[str(self.work)], 'active')
        self.work.rename(self.work.with_name('retained'))
        self.work.mkdir(mode=0o700)
        self.assertIn('identity', self.sweep()[str(self.work)])

    def test_abandoned_registered_snapshot_only_not_lookalike(self):
        self.assertEqual(self.sweep(), {})
        owner = dict(id='99', pid=os.getpid(), birth='fixture', action='build', work=str(self.work),
                     owned=identity(self.work), sources=jar_hash(self.work / 'sources.json'), role='verification')
        self.records.put('workspaces/99/verification.json', owner)
        self.assertEqual(self.sweep()[str(self.work)], 'retained incomplete preparation')
        (self.clone / 'generated').rename(self.home / 'other-fixture')
        self.assertEqual(self.sweep()[str(self.work)]['checkouts'], 1)

    def test_pre_registration_diagnostic_requires_matching_snapshots_and_all_provider_bytes(self):
        base = Path('diagnostics/1')
        self.records.put(base / 'summary.json', {'status': 'diagnostic-passed', 'attempt': '1', 'serial': 1})
        peer = self.home / '.tmp/pt-sources-peer'
        peer.mkdir(mode=0o700)
        folder = peer / PACK / 'mods'
        folder.mkdir(parents=True)
        jar = folder / 'fixture.jar'
        jar.write_bytes(b'fixture')
        for name in ('sources.json', f'{PACK}/pack.toml', f'{PACK}/index.toml'):
            (peer / name).write_bytes((self.work / name).read_bytes())
        plan = dict(self.plan, commits={PACK: 'head', 'fixture': 'mod'},
                    providers={'fixture': dict(artifact=str(jar), sha256=jar_hash(jar), commit='mod')})
        del plan['metadata']
        with patch('pathlib.Path.home', return_value=self.home), patch('pt_retention.pinned_jars',
                return_value={'mods/fixture.jar': jar_hash(jar)}):
            self.assertEqual(pt_retention.paired_diagnostic(self.records, base, plan)['work'], str(peer))
            jar.write_bytes(b'different')
            self.assertIsNone(pt_retention.paired_diagnostic(self.records, base, plan))
            jar.write_bytes(b'fixture')
            (peer / PACK / 'index.toml').write_text('unrelated changes')
            self.assertIsNone(pt_retention.paired_diagnostic(self.records, base, plan))

    def test_open_file_blocks_sweep(self):
        with self.log.open():
            self.assertTrue(pt_retention.busy(self.work, {}))


if __name__ == '__main__':
    unittest.main()
