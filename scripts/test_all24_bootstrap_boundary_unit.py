import json
import os
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import all24_bootstrap_main as bootstrap
import all24_materialize_main as materializer


class BootstrapBoundaryUnit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runtime = Path(tmp.name)
        (self.runtime / 'mods').mkdir()
        self.jar = self.runtime / 'mods/fixture.jar'
        with ZipFile(self.jar, 'w') as archive:
            for cls in ('PrestigeContracts', 'PrestigeActivePerksContract'):
                archive.writestr(f'com/goodcontent/lineage/{cls}.class', b'dummy-not-native')
        self.material = {'final_files': bootstrap.inventory(self.runtime), 'overrides': [{
            'repository': 'lineage-world-succession-and-inheritance', 'path': 'mods/fixture.jar'}]}
        self.material_path = self.runtime / 'runtime-inputs-v1.json'
        self.material_path.write_text(json.dumps(self.material))
        self.material_sha = bootstrap.sha(self.material_path)
        self.receipt = self.runtime / bootstrap.RECEIPT

    def fake_public_writer(self, command, cwd, log, deadline):
        if 'create' in command:
            idx = command.index('create')
            for path, data in zip(command[idx + 1:idx + 3], bootstrap.expected_bytes()):
                path.write_bytes(data)
        log.write_text('synthetic public writer call')
        return f'{bootstrap.LINEAGE}\t23\t23\tneutral:-\n'

    def test_late_forbidden_empty_directory_leaves_no_success_receipt(self):
        def response(command, cwd, log, deadline):
            if 'read' in command:
                # Invisible in a file-only inventory, but still forbidden.
                (self.runtime / 'logs').mkdir()
            return self.fake_public_writer(command, cwd, log, deadline)
        with patch.object(bootstrap.parent, 'validate_runtime', return_value=self.material), \
                patch.object(bootstrap, 'run_owned', side_effect=response), \
                self.assertRaisesRegex(ValueError, 'must not exist'):
            bootstrap.bootstrap(self.runtime, self.material_sha, allow_synthetic_source=True)
        self.assertFalse(self.receipt.exists())
        self.assertEqual('FAILED_RETAINED_DO_NOT_REUSE', json.loads(self.receipt.with_name('failed-retained.json').read_text())['status'])

    def test_exact_receipt_hash_does_not_authorize_contradictory_semantic_claims(self):
        with patch.object(bootstrap.parent, 'validate_runtime', return_value=self.material), \
                patch.object(bootstrap, 'run_owned', side_effect=self.fake_public_writer):
            accepted = bootstrap.bootstrap(self.runtime, self.material_sha, allow_synthetic_source=True)
        self.assertEqual(accepted, bootstrap.validate(self.runtime, self.material_sha, bootstrap.sha(self.receipt)))
        for key, wrong in [('public_readback', False), ('generation', 23.0), ('total_prestiges', 22),
                           ('initialization', '23_REAL_RESETS'), ('production_jar_sha256', 'b' * 64), ('added_files', [])]:
            with self.subTest(key=key):
                self.receipt.write_text(json.dumps({**accepted, key: wrong}))
                with self.assertRaises(ValueError):
                    bootstrap.validate(self.runtime, self.material_sha, bootstrap.sha(self.receipt))

    def test_repeated_pipe_and_wait_timeouts_preserve_primary_and_last_partial(self):
        leader = Mock(pid=76543)
        first = subprocess.TimeoutExpired('fixture', 1, output=b'first\n')
        leader.communicate.side_effect = [first, subprocess.TimeoutExpired('fixture', 3, output=b'second\n'),
                                          subprocess.TimeoutExpired('fixture', 3, output=b'latest\n')]
        leader.wait.side_effect = subprocess.TimeoutExpired('fixture', 2)
        with patch.object(bootstrap.subprocess, 'Popen', return_value=leader), patch.object(bootstrap.os, 'killpg'), \
                self.assertRaises(subprocess.TimeoutExpired) as raised:
            bootstrap.run_owned(['unit-no-process'], self.runtime, self.runtime / 'helper.log', time.monotonic()+10)
        self.assertIs(raised.exception, first)
        self.assertEqual((self.runtime / 'helper-timeout.log').read_bytes(), b'latest\n')
        self.assertIn('wait for helper leader', (self.runtime / 'helper-timeout-cleanup.log').read_text())
        leader.stdout.close.assert_called_once()
        self.assertFalse((self.runtime / 'helper.log').exists())

    def test_parent_rejects_stray_empty_or_dangling_native_results_before_bootstrap(self):
        lab = self.runtime / 'lab'
        runtime = lab / 'generated/world-axiom-runtimes/fixture'
        runtime.mkdir(parents=True)
        entry = runtime / 'axiom-native-results'
        for kind in ('directory','dangling'):
            if kind == 'directory': entry.mkdir()
            else: entry.symlink_to('nowhere', target_is_directory=True)
            with patch.object(bootstrap.parent, 'ROOT', lab), patch.object(bootstrap.parent, 'materializer') as admit, \
                    self.assertRaisesRegex(ValueError, 'axiom-native-results'):
                bootstrap.parent.validate_runtime(runtime, '0'*64, lab=lab)
            admit.assert_not_called()
            self.assertEqual([entry], list(runtime.iterdir()))
            if kind == 'directory': entry.rmdir()
            else: entry.unlink()

    def test_materializer_receipt_records_standing_disposable_acceptance(self):
        # Tiny synthetic inputs only. No release archive, real world or launcher executes.
        lab = self.runtime / 'simulated'
        lab.mkdir()
        server, client = lab / 'server.zip', lab / 'client.zip'
        client.write_bytes(b'unit-client')
        names = ['run.sh','run-forge.sh','lineage-world-succession-and-inheritance-server.sh', 'world-axioms.py',
                 'server.properties','user_jvm_args.txt','kubejs/config/crafting_policy.json','eula.txt']
        with ZipFile(server,'w') as archive:
            for name in names:
                archive.writestr('good-content-server/'+name, b'eula=false\n' if name=='eula.txt' else b'unit-fixture')
        runtimes = lab / 'runtimes'
        runtime = runtimes / 'fixture'
        with patch.multiple(materializer, RUNTIMES=runtimes, SERVER=server, CLIENT=client, FEATURES={},
                            SERVER_SHA=materializer.sha(server), CLIENT_SHA=materializer.sha(client)), \
                patch.object(materializer, 'admit', return_value={'source_build_sha256':{}}):
            materializer.materialize(runtime)
            with self.assertRaisesRegex(ValueError,'fresh direct nonce'):
                materializer.materialize(lab / 'elsewhere')
        report = json.loads((runtime / 'runtime-inputs-v1.json').read_bytes())
        self.assertEqual(report['eula'],'standing_good_content_disposable_server_acceptance')
        bootstrap.parent.validate_eula_claim(materializer, report, report['final_files'])
        with self.assertRaisesRegex(ValueError,'EULA'):
            bootstrap.parent.validate_eula_claim(materializer, {**report,'eula':'explicit_user_permission_flag'},report['final_files'])
        self.assertEqual((runtime / 'eula.txt').read_bytes(),b'eula=true\n')
        with ZipFile(server) as archive:
            self.assertEqual(archive.read('good-content-server/eula.txt'),b'eula=false\n')

    def test_inaccessible_bootstrap_runtime_subtree_refuses_inventory(self):
        original = Path.iterdir
        def walk(path):
            if path.name == 'mods': raise PermissionError('fixture inventory denied')
            return original(path)
        with patch.object(Path, 'iterdir', walk), self.assertRaisesRegex(PermissionError, 'fixture inventory denied'):
            bootstrap.inventory(self.runtime)

    def test_eula_boundary_refuses_nonregular_hardlink_and_oversize_without_reading(self):
        eula = self.runtime / 'eula.txt'
        for prepare in (lambda: os.mkfifo(eula), lambda: eula.write_bytes(b'eula=true\n' + b'x' * 65536)):
            prepare()
            with patch.object(bootstrap.parent.os, 'read', side_effect=AssertionError('unexpected read')), \
                    self.assertRaisesRegex(ValueError, 'exact-size regular file'):
                bootstrap.parent.require_eula(self.runtime)
            eula.unlink()
        eula.write_bytes(b'eula=true\n')
        alias = self.runtime / 'alias'
        os.link(eula, alias)
        with patch.object(bootstrap.parent.os, 'read', side_effect=AssertionError('unexpected read')), \
                self.assertRaisesRegex(ValueError, 'exact-size regular file'):
            bootstrap.parent.require_eula(self.runtime)
        alias.unlink()
        bootstrap.parent.require_eula(self.runtime)
        eula.write_bytes(b'eula=nooo\n')
        with self.assertRaisesRegex(ValueError, 'binding changed'):
            bootstrap.parent.require_eula(self.runtime)


if __name__ == '__main__':
    unittest.main()
