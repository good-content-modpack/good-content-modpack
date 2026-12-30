"""Only disposable records and files; never inspect the developer's home."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pt_disposal
import pt_lifecycle as lifecycle
from pt_inputs import key
from pt_plan import PACK
from pt_records import Records
from pt_snapshot import jar_hash


class StorageLifecycle(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.records = Records(self.root / 'state')
        self.attempt('attempts/1', 'failed')

    def attempt(self, base, status='passed', tests=None, *, finalized=True, revision=None):
        base = Path(base)
        inputs = {'suite': 'repo-example', 'revision': revision or base.name}
        plan = dict(order=['repo-example'], serial=1, commits={PACK: inputs['revision']},
                    work=str(self.root / '.tmp' / ('pt-sources-' + base.name)), owned=[1, 2],
                    inputs={'repo-example': inputs}, tests=tests)
        self.records.put(base / 'plan.json', plan)
        suite = base / 'repo-example'
        self.records.put(suite / 'start.json', dict(inputs=inputs))
        if status is None:
            return
        proof = self.records.root / suite / 'execution.log'
        proof.write_text('evidence')
        row = dict(attempt=base.name, status=status, serial=1, fingerprint=key(inputs), proofs={str(proof): jar_hash(proof)})
        self.records.put(suite / 'result.json', row)
        if finalized:
            self.records.put(base / 'summary.json', dict(attempt=base.name, serial=1, results={'repo-example': row},
                status='diagnostic-passed' if status == 'passed' else 'failed', unrun=[],
                failures=[] if status == 'passed' else ['repo-example']))
        return proof

    def review(self, **kwargs):
        return lifecycle.review(self.records, 'attempts/1', 'case reviewed against fix revision 2', **kwargs)

    def test_storage_repair_is_explicit_and_cannot_change_qualification(self):
        proof = self.attempt('diagnostics/2')
        base = Path('attempts/1')
        plan = self.records.get(base / 'plan.json')
        self.assertEqual(self.review()['verified']['repo-example']['execution'], 'diagnostics/2')
        self.assertFalse(lifecycle.reviewed(self.records, base, plan))
        self.review(apply=True)
        self.assertTrue(lifecycle.reviewed(self.records, base, plan))
        self.assertEqual(self.records.get(base / 'repo-example/result.json')['status'], 'failed')
        self.assertFalse((self.records.root / 'promotions').exists())
        proof.write_text('not evidence')
        with self.assertRaises(ValueError):
            lifecycle.reviewed(self.records, base, plan)

    def test_disposed_proof_only_verifies_prior_storage_decisions(self):
        work = self.root / '.tmp/pt-sources-reviewed'
        path = work / 'test.xml'
        store = self.records.root / 'storage-proofs'
        store.mkdir()
        blob = store / jar_hash(self.records.root / 'attempts/1/repo-example/execution.log')
        blob.write_text('evidence')
        with patch('pathlib.Path.home', return_value=self.root):
            self.assertFalse(lifecycle.storage_proof(self.records, path, blob.name))
            self.records.put('workspace-disposals/pt-sources-reviewed.json',
                             dict(work=str(work), proofs={str(path): blob.name}))
            self.assertTrue(lifecycle.storage_proof(self.records, path, blob.name))
            self.assertFalse(lifecycle.storage_proof(self.records, work / 'other.xml', blob.name))
            work.mkdir(parents=True)
            self.assertFalse(lifecycle.storage_proof(self.records, path, blob.name))
            work.rmdir()
            blob.write_text('tampered')
            self.assertFalse(lifecycle.storage_proof(self.records, path, blob.name))

    def test_no_search_past_failed_partial_filtered_interrupted_or_unchanged_execution(self):
        self.attempt('diagnostics/2')
        for n, options in enumerate([dict(status='failed'), dict(finalized=False), dict(tests='one'),
                                     dict(status=None), dict(revision='1')], 3):
            self.attempt('diagnostics/' + str(n), **options)
            with self.assertRaises(ValueError):
                self.review()

    def test_manual_impossibility_requires_specific_incident_and_reason(self):
        for ref, reason in [('attempts/1', ' '), ('../1', 'removed')]:
            with self.assertRaises(ValueError):
                lifecycle.review(self.records, ref, reason, unreproducible=True)
        self.assertFalse(self.review(unreproducible=True)['verified'])

    def test_consumer_release_requires_separate_operator_binding_and_is_not_a_repair(self):
        history = [dict(serial=i) for i in range(1, 4)]
        base = Path('attempts/1')
        plan = self.records.get(base / 'plan.json')
        retired = dict(work=plan['work'], owned=plan['owned'])
        self.records.put('workspace-disposals/pt-sources-1.json', retired)
        with patch('pathlib.Path.home', return_value=self.root):
            self.assertEqual(lifecycle.keep_pairs(self.records, history), {1, 2, 3})
            self.records.put('retired-consumers/attempts/1/release.json', dict(
                package=key(history[0]), workspace=key(retired), execution=str(base),
                reason='retire obsolete distribution', incident=lifecycle.incident(self.records, base, plan)))
            self.assertEqual(lifecycle.keep_pairs(self.records, history), {2, 3})
            self.assertFalse(lifecycle.reviewed(self.records, base, plan))
            self.assertEqual(self.records.get(base / 'repo-example/result.json')['status'], 'failed')
            with self.assertRaises(ValueError):
                lifecycle.keep_pairs(self.records, [dict(serial=1, build=9), *history[1:]])
            self.attempt('attempts/2', 'failed')
            self.assertEqual(lifecycle.keep_pairs(self.records, history), {1, 2, 3})
            Path(plan['work']).mkdir(parents=True)
            with self.assertRaises(ValueError):
                lifecycle.retired_consumer(self.records, base, plan, history[0])

    def test_rolling_pins_and_distinct_promoted_rollback(self):
        history = [dict(serial=i, build=i+199) for i in range(1, 17)]
        pins = self.records.root / 'pins'
        pins.mkdir()
        (pins / '3').touch()
        self.assertEqual(lifecycle.keep_pairs(self.records, history), {1, 3, 13, 14, 15, 16})
        for attempt, serial in [('4', 6), ('5', 8), ('6', 9), ('7', 9)]:
            doc = dict(attempt=attempt, serial=serial, identity=key(history[serial-1]))
            self.records.put('canonical/' + attempt + '/manifest.json', doc)
            self.records.put('promotions/' + attempt + '.json', key(doc))
        self.assertEqual(lifecycle.keep_pairs(self.records, history), {1, 3, 8, 9, 16})

    def test_pair_requires_both_archives_and_independent_proofs_and_resumes(self):
        work = self.records.root / 'candidates/pt-sources-example'
        work.mkdir(mode=0o700, parents=True)
        folder = work / PACK / 'dist/pt-one'
        folder.mkdir(parents=True)
        proofs, pair = {}, {}
        for p in (folder / 'package-ready.json', work / PACK / 'pack.toml', work / PACK / 'index.toml'):
            p.write_text('proof')
            proofs[str(p)] = jar_hash(p)
        for side in ('client', 'server'):
            p = folder / side / 'good-content.zip'
            p.parent.mkdir()
            p.write_text(side)
            pair[side] = str(p)
            proofs[str(p)] = pair[side + '_sha256'] = jar_hash(p)
        item = dict(schema='gc.pt.packaged.v1', serial=1, previous=None, work=str(work), pair=pair,
                    proofs=proofs, components={}, typed={})
        self.records.put('packages/00000001.json', item)

        def expire(apply=True, consumers=()):
            return pt_disposal.expire(self.records, item, self.root, set(), consumers, apply=apply,
                                       busy=lambda *a: False, inspect_clone=None, relative=None)

        client = Path(pair['client'])
        with self.assertRaises(ValueError):
            expire(consumers={client})
        p.write_text('tampered')
        with self.assertRaises(ValueError):
            expire()
        p.write_text('server')
        self.assertEqual(expire(False)['files'], 2)
        self.assertTrue(client.exists())
        unlink = Path.unlink
        def interrupt(path):
            if path == p:
                raise KeyboardInterrupt
            unlink(path)
        with patch.object(Path, 'unlink', interrupt), self.assertRaises(KeyboardInterrupt):
            expire()
        self.assertEqual(expire()['files'], 1)
        self.assertEqual(expire()['bytes'], 0)
        self.assertEqual(list(self.records.history()), [item])
        self.assertTrue((folder / 'package-ready.json').exists())

    def test_decimal_budget_counts_home_once(self):
        with patch('pt_lifecycle.subprocess.check_output', return_value=b'300000000000\t/home/example\n') as du:
            self.assertTrue(lifecycle.allocation()['review_required'])
            du.assert_called_once_with(['du', '-sx', '-B1', '--', str(Path.home())])
