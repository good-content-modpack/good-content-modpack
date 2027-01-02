"""Checkout retirement controls using disposable Git repositories and signed receipts."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pt_retention
from pt_candidate import record_reproduction
from pt_control import Control, mutex
from pt_inputs import key
from pt_operator import storage_summary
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
        self.records.put('packages/00000001.json', dict(serial=1, previous=None, proofs={}, work=str(self.home / 'candidate'),
                                                       components={PACK: dict(version='0.0.1', commit=self.commits[PACK])}))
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
            scan.assert_called_once_with(self.records, self.live, False, report_unmanaged=False)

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

    def package(self, *, checkout=False, rejected=False):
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
        if checkout:
            for path in self.clone.iterdir():
                if path.name not in self.metadata:
                    path.rename(work / PACK / path.name)
            item.update(components={PACK: dict(commit=self.commits[PACK], version='0.0.2')}, typed={})
        if rejected:
            item['rejected'] = {PACK: dict(commit=self.commits[PACK])}
            item['components'][PACK]['commit'] = '0' * 40
        self.records.put('packages/00000002.json', item)
        return item

    def advance(self, item):
        serial = item['serial'] + 1
        result = dict(serial=serial, previous=key(item), proofs={}, work=str(self.home / str(serial)),
                      components={PACK: dict(commit=self.commits[PACK], version=f'0.0.{serial}')})
        self.records.put(f'packages/{serial:08}.json', result)
        return result

    def test_rollback_retains_proofs_without_duplicate_checkout_then_expires(self):
        item = self.package(checkout=True)
        work = Path(item['work'])
        repo = work / PACK
        self.sweep()
        self.assertTrue((repo / '.git').exists())
        newer = self.advance(item)
        pin = self.records.root / 'pins/2'
        pin.parent.mkdir()
        pin.touch()
        self.sweep()
        self.assertTrue((repo / '.git').exists())
        pin.unlink()
        self.assertEqual(self.sweep(False)[str(work)]['checkouts'], 1)
        self.assertTrue((repo / '.git').exists())
        (repo / 'source').write_text('unmerged')
        self.assertIn('unexpected edits', self.sweep()[str(work)])
        (repo / 'source').write_text('source')
        self.assertEqual(self.sweep()[str(work)]['checkouts'], 1)
        self.assertFalse((repo / '.git').exists())
        self.assertFalse((repo / 'source').exists())
        for p, digest in item['proofs'].items():
            self.assertEqual(jar_hash(Path(p)), digest)
        self.advance(newer)
        (repo / '.git').mkdir()
        self.assertIn('retired checkout replaced', self.sweep()[str(work)])
        (repo / '.git').rmdir()
        self.assertEqual(self.sweep()[str(work)]['files'], 2)
        self.assertFalse(Path(item['pair']['server']).exists())
        self.assertEqual(len(list(self.records.history())), 4)

    def test_rejected_pair_never_expires_with_checkout(self):
        item = self.package(checkout=True, rejected=True)
        self.advance(self.advance(item))
        self.assertEqual(self.sweep()[item['work']]['checkouts'], 1)
        self.sweep()
        for p, digest in item['proofs'].items():
            self.assertEqual(jar_hash(Path(p)), digest)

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

    def dependency(self, work, name='input'):
        for prefix in (self.home, work):
            jar = prefix / f'.cache/bc/packwiz-downloads/mods/{name}.jar'
            jar.parent.mkdir(exist_ok=True, parents=True)
            jar.write_bytes(b'dependency')
        return jar

    def test_failed_summary_releases_only_matching_preexisting_dependency(self):
        jar = self.dependency(self.work)
        protected = self.dependency(self.work, 'proof')
        self.result['proofs'][str(protected)] = jar_hash(protected)
        self.result['status'] = 'failed'
        self.seal('failed')
        self.records.put(self.base / 'summary.json', dict(status='failed', attempt='1', serial=1))
        late = self.dependency(self.work, 'late')
        self.assertEqual(1, self.sweep(False)[str(self.work)]['files'])
        self.assertTrue(jar.exists())
        self.assertEqual('retained unresolved fixture', self.sweep()[str(self.work)]['retained'])
        self.assertFalse(jar.exists())
        self.assertTrue(protected.exists() and late.exists() and self.clone.is_dir())
        self.assertEqual('retained unresolved fixture', self.sweep()[str(self.work)])

    def test_failed_packaging_requires_signed_original_request_and_terminal_invocation(self):
        work = self.records.root / 'candidates/pt-sources-failed'
        work.mkdir(mode=0o700, parents=True)
        jar = self.dependency(work)
        self.records.put(f'preparations/{work.name}.json', dict(work=str(work), owned=identity(work)))
        self.records.put('pending.json', dict(work=str(work)))
        request = work / 'failed-request.json'
        (self.records.root / 'pending.json').rename(request)
        self.sweep()
        self.assertTrue(jar.exists())
        self.records.put('invocations/attempts/123/end.json', dict(status='failed', phase='packaging',
                         reason=f'build failed; retained {work}'))
        original = request.read_bytes()
        request.write_text('{}')
        self.sweep()
        self.assertTrue(jar.exists())
        request.write_bytes(original)
        self.assertEqual(1, self.sweep()[str(work)]['files'])
        self.assertFalse(jar.exists())
        self.assertEqual(original, request.read_bytes())

    def test_retired_provider_still_releases_private_downloads(self):
        jar = self.dependency(self.work)
        self.plan.update(provider_work=str(self.work), work=str(self.home / 'verification'))
        self.records.put('workspaces/1/provider.json', dict(role='provider', work=str(self.work),
                         owned=identity(self.work)))
        self.seal()
        self.sweep()
        self.assertTrue(jar.exists())
        self.assertEqual(1, self.sweep()[str(self.work)]['files'])
        self.assertFalse(jar.exists())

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

    def iterate(self, version='0.0.2', **changes):
        prior = list(self.records.history())[-1]
        serial = prior['serial'] + 1
        item = dict(serial=serial, previous=key(prior), proofs={}, work=str(self.home / f'pair{serial}'),
                    components={PACK: dict(version=version, commit='fixed'), 'rail': dict(commit='fixed')})
        self.records.put(f'packages/{serial:08}.json', dict(item, **changes))

    def scratch(self):
        mod = self.home / 'mod_source/rail'
        mod.parent.mkdir()
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(self.live), str(mod)], check=True)
        clone = self.work / 'mod_source/rail'
        subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(mod), str(clone)], check=True)
        git(clone, 'checkout', '-q', '--detach')
        git(clone, 'remote', 'set-url', 'origin', git(mod, 'remote', 'get-url', 'origin'))
        self.commits['rail'] = git(mod, 'rev-parse', 'HEAD')
        self.plan['graph'] = {'rail': {'modId': 'rail'}}
        self.plan['order'].append('repo-rail')
        self.plan['inputs'] = {n: {'suite': n, 'dependencies': {'rail': ['old', 'hash']}} for n in self.plan['order']}
        self.mapping = clone / 'build/createSrgToMcp/output.srg'
        self.region = clone / 'build/gametest/12345678-1234-1234-1234-123456789abc/world/region/r.0.0.mca'
        self.scratch_proof = clone / 'build/libs/protected.jar'
        self.preserve = [self.scratch_proof, clone / 'build/libs/notes.txt', clone / 'build/libs/saves/user/data.bin',
                         clone / 'run-gametest/world/region/r.0.0.mca', clone / 'build/reports/results.json']
        for path in [self.mapping, self.region, *self.preserve]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'fixture')
        self.result['proofs'][str(self.scratch_proof)] = jar_hash(self.scratch_proof)

    def rail_result(self, status):
        inputs = self.plan['inputs']['repo-rail']
        self.records.put(self.base / 'repo-rail/start.json', dict(inputs=inputs))
        self.records.put(self.base / 'repo-rail/result.json', dict(self.result, status=status, fingerprint=key(inputs)))

    def test_iteration_revisits_retired_clones_only_after_new_sealed_version(self):
        self.scratch()
        self.rail_result('passed')
        self.seal()
        self.sweep()
        self.assertFalse((self.clone / '.git').exists())
        later = self.mapping.with_name('new.srg')
        later.write_text('not part of the retired attempt')
        self.preserve.append(later)
        self.iterate('0.0.1')
        self.iterate(rejected={'rail': 'rejected'})
        self.assertFalse(self.sweep())
        self.iterate()
        pin = self.records.root / 'pins/1'
        pin.parent.mkdir()
        pin.touch()
        self.assertIn('pinned', self.sweep()[str(self.work)])
        pin.unlink()
        preview = self.sweep(False)[str(self.work)]
        self.assertEqual(preview['iteration'], {'from': 1, 'to': 4, 'files': 2, 'bytes': 14})
        totals = storage_summary(self.records, {str(self.work): preview})['eligible']
        self.assertEqual((totals['files'], totals['bytes'], totals['fixture_bytes']), (2, 14, 14))
        self.assertTrue(self.mapping.exists() and self.region.exists())
        self.assertEqual(self.sweep()[str(self.work)], preview)
        self.assertFalse(self.mapping.exists() or self.region.exists())
        self.assertTrue(all(path.is_file() for path in self.preserve))
        self.assertFalse(self.sweep())

    def test_iteration_skips_player_data_and_refuses_changed_native_proof(self):
        self.scratch()
        self.rail_result('passed')
        self.seal()
        self.iterate()
        self.proof.write_text('tampered')
        self.assertIn('changed native suite evidence', self.sweep()[str(self.work)])
        self.assertTrue(self.mapping.exists() and self.region.exists())
        self.proof.write_text('signed proof')
        data = self.region.parents[1] / 'playerdata/player.dat'
        data.parent.mkdir()
        data.write_text('keep')
        self.sweep()
        self.assertFalse(self.mapping.exists())
        self.assertTrue(self.region.exists() and data.exists())

    def test_iteration_provider_preserves_typed_classes_and_refuses_linked_cache(self):
        self.scratch()
        self.plan.update(provider_work=str(self.work), work=str(self.home / 'verification'),
                         owned=[0, 0], typed={'rail': 'digest'})
        self.records.put('workspaces/1/provider.json', dict(role='provider', work=str(self.work),
                         owned=identity(self.work), sources=jar_hash(self.work / 'sources.json')))
        self.rail_result('passed')
        self.seal()
        self.iterate()
        inputs = self.work / 'inputs'
        inputs.mkdir()
        (inputs / 'maven').symlink_to(self.live)
        self.assertIn('unsafe iteration output', self.sweep()[str(self.work)])
        self.assertTrue(self.mapping.exists())
        (inputs / 'maven').unlink()
        typed = self.work / 'mod_source/rail/build/classes/java/main/Provider.class'
        typed.parent.mkdir(parents=True)
        typed.write_text('typed provider')
        self.sweep()
        self.assertTrue(typed.exists() and self.region.exists())
        self.assertFalse(self.mapping.exists())

    def confirm(self, number):
        base = Path('diagnostics') / str(number)
        inputs = {'suite': 'repo-rail', 'dependencies': {'rail': ['fixed', 'hash']}}
        self.records.put(base / 'plan.json', dict(order=['repo-rail'], inputs={'repo-rail': inputs}, serial=1,
                         commits={PACK: 'fixed', 'rail': 'fixed'}, source='attempts/1', work=str(self.home / str(number))))
        self.records.put(base / 'repo-rail/start.json', dict(inputs=inputs))
        proof = self.records.root / base / 'repo-rail/execution.log'
        proof.write_text('pass')
        result = dict(self.result, attempt=str(number), fingerprint=key(inputs), proofs={str(proof): jar_hash(proof)})
        self.records.put(base / 'repo-rail/result.json', result)
        self.records.put(base / 'summary.json', dict(status='diagnostic-passed', attempt=str(number), serial=1,
                         failures=[], unrun=[], results={'repo-rail': result}))
        return proof

    def test_automatic_iteration_after_confirmed_repair_keeps_failed_native_world_and_proofs(self):
        self.scratch()
        self.rail_result('failed')
        self.plan['order'].insert(0, 'smoke')
        session = self.log.parent
        run = session / 'run.json'
        run.write_text('session')
        self.records.put(self.base / 'smoke/result.json', dict(self.result, proofs={str(run): jar_hash(run)}))
        paths = [session / f'fixture/{side}/mods/mod.jar' for side in ('client', 'server/good-content-server')]
        paths += [self.work / 'inputs/maven/repo/a.jar', self.work / 'inputs/libraries/b.jar']
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('copy')
        self.seal('stopped')
        self.confirm(2)
        self.iterate()
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')
        proof = self.confirm(3)
        proof.write_text('tampered')
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')
        self.assertTrue(all(p.exists() for p in [*paths, self.mapping, self.clone / '.git']))
        proof.write_text('pass')
        with patch('pathlib.Path.home', return_value=self.home), patch('pt_retention.busy', return_value=False):
            pt_retention.automatic(self.records, self.live)
        self.assertFalse(any(p.exists() for p in [*paths, self.mapping, self.clone / '.git', self.clone / 'source']))
        self.assertTrue(all(p.is_file() for p in [*self.preserve, proof, self.proof, self.log, self.region, run]))
        self.assertEqual(self.records.get(self.base / 'repo-rail/result.json')['status'], 'failed')
        self.assertFalse(self.sweep())

    def later_file(self, late):
        # A single filesystem tick can cover both sides of the simulated seal.
        # Give this one file a deterministically post-seal change time.
        lstat = Path.lstat
        def info(path):
            st = lstat(path)
            if path != late:
                return st
            return SimpleNamespace(st_ctime_ns=st.st_ctime_ns + 10**12, st_nlink=st.st_nlink,
                                   st_mode=st.st_mode, st_dev=st.st_dev, st_uid=st.st_uid)
        self.enterContext(patch.object(Path, 'lstat', info))

    def test_stopped_only_verified_pass_install_jars_not_failed_fixture_or_shared_inputs(self):
        session = self.log.parent
        package = self.package()
        run = session / 'run.json'
        run.write_text(json.dumps(dict(schema='bc.session_run.v2', tier='smoke', run_id='pt-1',
                                       fixture=str(session / 'fixture'), candidates=package['pair'], status='passed')))
        jar = session / 'fixture/client/mods/ok.jar'
        keep = [session / 'fixture/server/good-content-server/world/data.jar',
                session / 'fixture/client/mods/backups/a.jar', self.work / 'inputs/lib.jar',
                session.parent / 'emi-pages/fixture/client/mods/broken.jar']
        for file in [jar, *keep]:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b'test')
        inputs = {'suite': 'smoke'}
        self.plan.update(order=['smoke', 'emi-pages'], serial=2, inputs={'smoke': inputs})
        self.records.put(self.base / 'plan.json', self.plan)
        self.records.put(self.base / 'smoke/start.json', dict(inputs=inputs))
        self.records.put(self.base / 'smoke/result.json', dict(self.result, serial=2, fingerprint=key(inputs),
                         proofs={str(run): jar_hash(run), str(self.log): jar_hash(self.log)}))
        self.records.put(self.base / 'emi-pages/result.json', dict(self.result, serial=2, status='failed'))
        self.records.put(self.base / 'end.json', dict(attempt='1', reason='stopped'))
        self.log.write_text('changed')
        self.assertIn('unverified', self.sweep()[str(self.work)])
        self.assertTrue(jar.exists())
        self.log.write_text('log')
        late = jar.with_name('late.jar')
        late.write_bytes(b'new')
        self.later_file(late)
        os.utime(self.records.root / self.base / 'smoke/result.json', ns=(1, jar.stat().st_ctime_ns + 1))
        preview = self.sweep(False)[str(self.work)]
        self.assertEqual(preview['iteration']['files'], 1)
        self.assertEqual(preview, self.sweep()[str(self.work)])
        self.assertFalse(jar.exists())
        self.assertTrue(all(p.exists() for p in [run, self.log, late, self.clone / '.git', *keep]))
        self.assertEqual(self.sweep()[str(self.work)], 'retained unresolved fixture')

    def test_interrupted_clone_removal_requires_matching_intent(self):
        self.seal()
        with patch('pt_retention.remove_clones', side_effect=InterruptedError('shutdown')):
            self.assertIn('shutdown', self.sweep()[str(self.work)])
        pt_retention.remove_clones({self.clone: [self.clone / 'source']})
        self.assertEqual(self.sweep()[str(self.work)]['checkouts'], 0)
        self.assertTrue(self.proof.exists())
        self.assertFalse(self.sweep())

    def test_disposed_root_is_not_reclaimed_if_recreated(self):
        self.seal()
        self.records.put('workspace-disposals/pt-sources-control.json',
                         dict(work=str(self.work), owned=identity(self.work), proofs={}))
        self.assertIn('conflict', self.sweep()[str(self.work)])
        self.assertTrue((self.clone / '.git').is_dir())
        self.work.rename(self.home / 'elsewhere')
        self.assertFalse(self.sweep())

    def test_unmanaged_is_visible_to_operator_but_never_adopted(self):
        with patch('pathlib.Path.home', return_value=self.home):
            report = pt_retention.sweep(self.records, self.live, apply=True, report_unmanaged=True)
        self.assertIn('unmanaged', report[str(self.work)])
        self.assertTrue((self.clone / '.git').exists() and self.proof.exists())
        self.assertFalse((self.records.root / 'retired').exists())

    def test_pre_manifest_crash_requires_signed_identity_and_clean_git(self):
        (self.work / 'sources.json').unlink()
        self.log.unlink()
        for p in [self.log.parent, *list(self.log.parents)[1:4]]:
            p.rmdir()
        self.assertFalse(self.sweep())
        self.records.put('preparations/pt-sources-control.json', dict(work=str(self.work),
                         owned=identity(self.work), commits=self.commits))
        (self.clone / 'source').write_text('dirty')
        self.assertIn('unexpected edits', self.sweep()[str(self.work)])
        (self.clone / 'source').write_text('source')
        self.assertEqual(self.sweep(False)[str(self.work)]['checkouts'], 1)
        self.assertTrue((self.clone / '.git').exists())
        self.sweep()
        self.assertFalse((self.clone / '.git').exists())
        self.assertTrue(self.proof.exists())
        self.assertFalse(self.sweep())

    def test_older_package_compaction_keeps_typed_proofs_new_files_and_git(self):
        from pt_scratch import package_outputs
        work = self.records.root / 'candidates/pt-sources-output'
        repo = work / 'mod_source/example'
        repo.parent.mkdir(parents=True)
        self.clone.rename(repo)
        folder = repo / 'build'
        files = [folder / p for p in ('classes/main/A.class', 'libs/protected.jar', 'extractSrg/a.srg',
                                        'tmp/world/level.dat', 'libs/new.jar')]
        for p in files:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'test')
        self.later_file(files[-1])
        original = self.records.root / 'consumed/00000001.json'
        os.utime(original, ns=(1, files[2].stat().st_ctime_ns + 1))
        item = dict(serial=1, work=str(work), typed={'example': 'typed'},
                    components={PACK: dict(version='1'), 'example': dict(commit=self.commits[PACK])})
        later = dict(serial=2, components={PACK: dict(version='2')})

        def compact(pair, apply=True):
            return package_outputs(self.records, item, {files[1]}, pair, lambda *_: False, apply)
        self.assertIsNone(compact(item))
        self.assertEqual(compact(later, False)['files'], 1)
        self.assertTrue(files[2].exists())
        self.assertEqual(compact(later)['files'], 1)
        self.assertFalse(files[2].exists())
        self.assertTrue(all(p.exists() for p in [*files[:2], *files[3:], repo / '.git']))
        self.assertIsNone(compact(later))

    def test_reproduction_retirement_requires_prior_and_keeps_proofs(self):
        prior = self.records.get('packages/00000001.json')
        self.records = Records(self.home / 'second')
        work = self.records.root / 'candidates' / self.work.name
        work.parent.mkdir()
        self.work.rename(work)
        archive = work / PACK / 'dist/pt-1-build-1/server/good-content.zip'
        archive.parent.mkdir(parents=True)
        archive.write_bytes(b'zip')
        pair = dict(client_sha256='a', server_sha256=jar_hash(archive))
        proofs = {str(work / PACK / n): sha for n, sha in self.metadata.items()}
        proofs[str(archive)] = jar_hash(archive)
        item = dict(work=str(work), pair=pair, build=1, components=prior['components'], typed={}, proofs=proofs)
        prior.update(pair=pair, build=1)
        self.records.put('packages/00000001.json', prior)
        with self.assertRaises(ValueError):
            record_reproduction(self.records, prior, dict(item, pair=dict(pair, client_sha256='wrong')))
        record_reproduction(self.records, prior, item)
        record_reproduction(self.records, prior, item)
        archive.write_bytes(b'changed')
        self.assertIn('changed reproduction', self.sweep()[str(work)])
        archive.write_bytes(b'zip')
        self.assertEqual(self.sweep()[str(work)]['checkouts'], 1)
        self.assertFalse((work / PACK / '.git').exists())
        self.assertTrue(archive.exists() and (work / PACK / 'pack.toml').exists())
        self.assertEqual(list(self.records.history()), [prior])
        self.assertFalse(self.sweep())

    def test_open_file_blocks_sweep(self):
        with self.log.open():
            self.assertTrue(pt_retention.busy(self.work, {}))


if __name__ == '__main__':
    unittest.main()
