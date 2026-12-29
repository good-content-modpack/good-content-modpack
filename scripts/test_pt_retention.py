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
from pt_inputs import key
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

    def package(self):
        work = self.records.root / 'candidates/pt-sources-sealed'
        work.mkdir(parents=True, mode=0o700)
        dist = work / PACK / 'dist/pt-1-build-2'
        dist.mkdir(parents=True)
        self.local = work / 'inputs'
        self.cache = self.home / '.cache/good-content/pt'
        for folder in (self.local, self.cache):
            folder.mkdir(parents=True)
            for name in ('one', 'two', 'protected', 'shared', 'changed', 'missing'):
                (folder / f'{name}.jar').write_bytes(b'jar')
        (self.cache / 'changed.jar').write_bytes(b'bad')
        (self.cache / 'missing.jar').unlink()
        (self.home / 'alias').hardlink_to(self.local / 'shared.jar')
        proofs = {str(self.local / 'protected.jar'): jar_hash(self.local / 'protected.jar')}
        for path in (dist / 'package-ready.json', work / PACK / 'pack.toml', work / PACK / 'index.toml'):
            path.write_text('sealed')
            proofs[str(path)] = jar_hash(path)
        pair = {}
        for side in ('client', 'server'):
            archive = dist / side / 'good-content.zip'
            archive.parent.mkdir()
            archive.write_bytes(b'package')
            pair[side] = str(archive)
            pair[side + '_sha256'] = proofs[str(archive)] = jar_hash(archive)
        item = dict(schema='gc.pt.packaged.v1', work=str(work), serial=2, proofs=proofs, pair=pair,
                    previous=key(self.records.get('packages/00000001.json')))
        self.records.put('packages/00000002.json', item)
        return item

    def test_deferred_package_retried_from_ledger_only_when_idle(self):
        item = self.package()
        root = self.records.root
        peer = root / 'diagnostics'
        peer.mkdir()
        with Control(root, 'build').own() as owner, Control(peer, 'retry').own():
            with self.assertRaises(pt_retention.StorageBusy):
                with pt_retention.maintenance(root, owner=owner):
                    pt_retention.new_package_inputs(self.records, item)
            pt_retention.automatic(self.records, self.live)
        preview = self.sweep(False)[item['work']]
        self.assertEqual((preview['files'], preview['bytes']), (2, 6))
        self.assertEqual(preview['skipped'], {'protected': 1, 'cache missing': 1,
                                            'cache differs': 1, 'shared or unsafe input': 1})
        self.assertEqual(len(list(self.local.iterdir())), 6)
        self.assertEqual(self.sweep()[item['work']], preview)
        with patch('pt_retention.validate_files') as validate:
            self.assertEqual(self.sweep()[item['work']]['bytes'], 0)
            validate.assert_not_called()
        self.assertEqual({p.stem for p in self.local.iterdir()}, {'shared', 'changed', 'missing', 'protected'})
        self.assertEqual((self.cache / 'one.jar').read_bytes(), b'jar')

    def test_packwiz_excludes_cross_attempt_proof_and_linked_cache(self):
        item = self.package()
        downloads = self.home / 'downloads'
        local = Path(item['work']) / '.cache/bc/packwiz-downloads'
        for folder in (downloads, local):
            folder.mkdir(parents=True)
            for name in ('copy.jar', 'other-proof.jar'):
                (folder / name).write_bytes(b'copy')
        (local / 'linked.jar').write_bytes(b'copy')
        (downloads / 'linked.jar').symlink_to(downloads / 'copy.jar')
        proof = local / 'other-proof.jar'
        self.result['proofs'][str(proof)] = jar_hash(proof)
        self.seal()
        with patch.dict(os.environ, BC_PACKAGE_ARTIFACT_CACHE=str(downloads)):
            self.assertEqual(self.sweep()[item['work']]['bytes'], 10)
        self.assertEqual({p.name for p in local.iterdir()}, {'other-proof.jar', 'linked.jar'})
        self.assertEqual(jar_hash(proof), self.result['proofs'][str(proof)])

    def test_package_interruption_releases_locks_and_resumes_on_remaining_duplicates(self):
        item = self.package()
        unlink = Path.unlink
        deleted = []

        def interrupt(path):
            if deleted:
                raise KeyboardInterrupt
            unlink(path)
            deleted.append(path)

        with patch.object(Path, 'unlink', interrupt), self.assertRaises(KeyboardInterrupt):
            self.sweep()
        self.assertEqual(len(deleted), 1)
        self.assertEqual(self.sweep()[item['work']]['bytes'], 3)
        self.assertEqual(self.sweep()[item['work']]['bytes'], 0)

    def test_busy_changed_or_unauthenticated_package_retained(self):
        item = self.package()
        with patch('pathlib.Path.home', return_value=self.home), patch('pt_retention.busy', return_value=True):
            self.assertIn('in use', pt_retention.sweep(self.records, self.live, apply=True)[item['work']])
        (Path(item['work']) / PACK / 'index.toml').write_text('other')
        self.assertIn('packaged input changed', self.sweep()[item['work']])
        record = self.records.root / 'packages/00000002.json'
        record.write_text(json.dumps(dict(mac='bad', data=item)))
        with self.assertRaisesRegex(ValueError, 'changed record'):
            self.sweep()
        with pt_retention.maintenance(self.records.root):
            self.assertEqual(len(list(self.local.iterdir())), 6)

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

    def orphan(self):
        names = ['smoke', 'failed', 'interrupted', 'unrun']
        inputs = {name: {'suite': name} for name in names}
        self.plan.update(order=names, inputs=inputs)
        self.records.put(self.base / 'plan.json', self.plan)
        for name in names[:-1]:
            self.records.put(self.base / name / 'start.json', dict(inputs=inputs[name], reason='forced'))
        self.records.put(self.base / 'smoke/result.json', dict(self.result, fingerprint=key(inputs['smoke'])))
        self.records.put(self.base / 'failed/result.json', dict(self.result, status='failed', proofs={},
                                                                fingerprint=key(inputs['failed'])))

    def later(self, *, inherited=None, omit=None, diagnostic=False):
        base = Path('diagnostics' if diagnostic else 'attempts') / '2'
        order = [name for name in self.plan['order'] if name != omit]
        results = {}
        for name in order:
            inputs = self.plan['inputs'][name]
            log = self.records.root / base / name / 'execution.log'
            log.parent.mkdir(parents=True)
            log.write_text('passed')
            self.records.put(base / name / 'start.json', dict(inputs=inputs, reason='forced'))
            result = dict(self.result, attempt='2', fingerprint=key(inputs), proofs={str(log): jar_hash(log)})
            self.records.put(base / name / 'result.json', result)
            results[name] = dict(result, status='inherited') if name == inherited else result
        self.records.put(base / 'plan.json', dict(self.plan, order=order, work=str(self.home / 'later'), owned=[0, 0]))
        identity_key = key(self.records.get('packages/00000001.json'))
        summary = dict(schema='gc.pt.diagnostic.v1' if diagnostic else 'gc.pt.qualification.v1',
                       status='diagnostic-passed' if diagnostic else 'shadow', attempt='2', serial=1,
                       identity=identity_key, results=results, failures=[], unrun=[])
        self.records.put(base / 'summary.json', summary)
        if diagnostic:
            return
        canonical = self.records.root / 'canonical/2'
        canonical.mkdir(parents=True)
        files = {}
        for name in ('pt-client.json', 'pt-server.json'):
            (canonical / name).write_text('{}')
            files[name] = jar_hash(canonical / name)
        manifest = dict(serial=1, attempt='2', identity=identity_key, summary=key(summary),
                        commits=self.commits, files=files)
        self.records.put('canonical/2/manifest.json', manifest)
        self.records.put('promotions/2.json', key(manifest))

    def test_orphan_requires_promotion_not_diagnostics(self):
        self.orphan()
        with patch('pt_retention.jar_hash') as digest:
            self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')
            digest.assert_not_called()
        self.later(diagnostic=True)
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')
        self.assertTrue((self.clone / '.git').is_dir())

    def test_inherited_interruption_does_not_resolve_orphan(self):
        self.orphan()
        self.later(inherited='interrupted')
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_promotion_missing_outstanding_coverage_does_not_resolve_orphan(self):
        self.orphan()
        self.later(omit='unrun')
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_unrelated_passes_do_not_resolve_failure(self):
        self.orphan()
        self.later(omit='failed')
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_tampered_fresh_proof_does_not_resolve_orphan(self):
        self.orphan()
        self.later()
        (self.records.root / 'attempts/2/failed/execution.log').write_text('changed')
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_tampered_orphan_start_is_not_a_retirement_receipt(self):
        self.orphan()
        self.later()
        path = self.records.root / self.base / 'interrupted/start.json'
        doc = json.loads(path.read_text())
        doc['mac'] = 'bad'
        path.write_text(json.dumps(doc))
        self.assertIn('changed record', self.sweep()[str(self.work)])
        self.assertTrue((self.clone / '.git').is_dir())

    def test_pending_request_protects_orphan(self):
        self.orphan()
        self.later()
        self.records.put('pending.json', {'work': str(self.work)})
        self.assertIn('pending', self.sweep())
        self.assertTrue((self.clone / '.git').is_dir())

    def test_promoted_coverage_retires_only_orphan_checkout(self):
        self.orphan()
        self.later()
        world = self.log.parent / 'fixture/server/good-content-server/world/level.dat'
        artifact = self.work / 'inputs/provider.jar'
        for path in (world, artifact):
            path.parent.mkdir(parents=True)
            path.write_text('preserve')
        keep = [world, artifact, self.log, self.proof, *self.records.root.glob('**/*.json')]
        hashes = {p: jar_hash(p) for p in keep}
        self.assertEqual(self.sweep(False)[str(self.work)]['checkouts'], 1)
        self.assertTrue((self.clone / '.git').is_dir())
        self.assertNotIn('payloads', self.sweep()[str(self.work)])
        self.assertFalse((self.clone / '.git').exists())
        self.assertFalse((self.clone / 'source').exists())
        self.assertNotIn(str(self.work), self.sweep())
        self.assertEqual(hashes, {p: jar_hash(p) for p in keep})
        for name in ('summary.json', 'end.json', 'interrupted/result.json'):
            self.assertFalse((self.records.root / self.base / name).exists())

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

    def test_post_reboot_keeper_needs_real_user_manager_and_scope_not_workspace_age(self):
        with tempfile.TemporaryDirectory() as root:
            parent, child = Path(root) / '34', Path(root) / '38'
            uid = os.getuid()
            for proc in (parent, child):
                proc.mkdir()
                (proc / 'cgroup').write_text(f'0::/user.slice/user-{uid}.slice/user@{uid}.service/init.scope\n')
            (child / 'stat').write_text('38 ((sd-pam)) S 34 1')
            (child / 'comm').write_text('(sd-pam)\n')
            (child / 'cmdline').write_bytes(b'(sd-pam)\0\0')
            (parent / 'exe').symlink_to('/usr/lib/systemd/systemd')
            (parent / 'cmdline').write_bytes(b'/usr/lib/systemd/systemd\0--user\0')
            self.assertTrue(pt_retention.session_keeper(child))
            (parent / 'exe').unlink()
            (parent / 'exe').symlink_to('/untrusted/systemd')
            self.assertFalse(pt_retention.session_keeper(child))
            (parent / 'exe').unlink()
            (parent / 'exe').symlink_to('/usr/lib/systemd/systemd')
            (child / 'cgroup').write_text('0::/unrelated.scope')
            self.assertFalse(pt_retention.session_keeper(child))

    def test_open_file_blocks_sweep(self):
        with self.log.open():
            self.assertTrue(pt_retention.busy(self.work, {}))


if __name__ == '__main__':
    unittest.main()
