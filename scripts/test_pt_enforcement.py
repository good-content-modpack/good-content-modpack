"""Tiny Git, class and JAR fixtures; no PT runs or Minecraft processes."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from pt_checks import results
from pt_main import archive, resolve
from pt_plan import PACK, git
from pt_provider_io import checkpoint, clean_revision, standalone
from pt_providers import STAMP, builds, decisions, production_changed, production_key
from pt_records import Records
from pt_snapshot import jar_hash


class Enforcement(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.records = Records(self.work / 'state')
        self.pack = self.work / PACK
        self.repo = self.work / 'mod_source/fixture'
        self.repo.mkdir(parents=True)
        (self.pack / 'gradle').mkdir(parents=True)
        (self.pack / 'mods').mkdir()
        self.mod = {'repository': 'fixture', 'modId': 'fixture', 'artifact': 'fixture.jar'}
        (self.pack / 'gradle/active-custom-mods.json').write_text(json.dumps({'mods': [self.mod]}))
        git(self.repo, 'init', '-q')
        self.before = self.commit('src/main/java/Fixture.java', 'old')
        self.bundled = self.pack / 'mods/fixture.jar'
        self.jar(self.bundled, self.before)
        (self.pack / 'index.toml').write_text('hash-format="sha256"\n[[files]]\nfile="mods/fixture.jar"\n'
                                              f'hash="{jar_hash(self.bundled)}"\n')
        self.head = self.commit('src/main/java/Fixture.java', 'changed')

    def commit(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        git(self.repo, 'add', path)
        git(self.repo, '-c', 'user.name=Fixture', '-c', 'user.email=test@localhost', 'commit', '-qm', 'fixture')
        return git(self.repo, 'rev-parse', 'HEAD')

    @staticmethod
    def jar(file, commit):
        with ZipFile(file, 'w') as jar:
            jar.writestr(STAMP, f'schema=bc.custom_mod_source.v1\nrepository=fixture\nmod_id=fixture\ncommit={commit}\n')
            jar.writestr('META-INF/mods.toml', '[[mods]]\nmodId="fixture"')
            jar.writestr('Fixture.class', b'class')

    def test_standalone_uses_seal_before_stale_checkout_and_blocks_dirty_production(self):
        artifact = self.work / 'sealed.jar'
        self.jar(artifact, self.head)
        seal = {'components': {PACK: {}, 'fixture': dict(compiled_commit=self.head, artifact=str(artifact),
                                                        sha256=jar_hash(artifact))}}
        from unittest.mock import patch
        (self.records.root / 'packages').mkdir()
        (self.records.root / 'packages/1.json').touch()
        with patch.object(self.records, 'history', return_value=iter([seal])):
            selected = standalone(self.pack, self.work / 'private', self.records, None)
        self.assertEqual(builds(selected), [])
        self.assertEqual(jar_hash(self.work / 'private' / PACK / 'mods/fixture.jar'), jar_hash(artifact))
        self.assertNotEqual(jar_hash(self.bundled), jar_hash(artifact))
        (self.repo / 'src/main/java/Fixture.java').write_text('dirty')
        with self.assertRaisesRegex(ValueError, 'commit production'):
            clean_revision(self.repo)

    def test_standalone_without_pt_uses_index_only_as_baseline_then_local_checkpoint(self):
        work = self.work / 'initial'
        selected = standalone(self.pack, work, None, None)
        self.assertEqual(builds(selected), ['fixture'])
        self.assertEqual(jar_hash(work / PACK / 'mods/fixture.jar'), jar_hash(self.bundled))
        contract = json.loads((work / 'provider-selection.json').read_text())
        self.assertEqual(contract['fixture']['previousHash'], jar_hash(self.bundled))
        evidence = self.pack / 'evidence'
        (evidence / 'mod-wave-123').mkdir(parents=True)
        file = evidence / 'mod-wave-123/fixture.jar'
        self.jar(file, self.head)
        local = Records(self.work / 'local')
        checkpoint(self.pack, evidence, 'fixture', jar_hash(file), local, contract, 'mod-wave-123')
        retry = self.work / 'retry'
        self.assertFalse(builds(standalone(self.pack, retry, None, local)))
        self.assertEqual(jar_hash(retry / PACK / 'mods/fixture.jar'), jar_hash(file))
        self.assertEqual(json.loads((retry / 'provider-selection.json').read_text())['fixture']['previousHash'],
                         jar_hash(self.bundled))
        self.assertFalse((self.records.root / 'provider-cache').exists())

    def test_completed_owner_survives_interrupted_package_but_wrong_bytes_never_enter_cache(self):
        graph = {'fixture': self.mod}
        report = {'components': {'fixture': {'commit': self.head}}}
        def choose():
            return decisions(self.records, self.pack, graph, report, None)
        selection = choose()
        evidence = self.pack / 'evidence'
        (evidence / 'mod-wave-456').mkdir(parents=True)
        artifact = evidence / 'mod-wave-456/fixture.jar'
        self.jar(artifact, self.before)
        with self.assertRaisesRegex(ValueError, 'unbound'):
            checkpoint(self.pack, evidence, 'fixture', jar_hash(artifact), self.records, selection, 'mod-wave-456')
        self.assertEqual(builds(choose()), ['fixture'])
        self.jar(artifact, self.head)
        with self.assertRaisesRegex(ValueError, 'private provider wave'):
            checkpoint(self.pack, evidence, 'fixture', jar_hash(artifact), self.records, selection, '../mod-wave-456')
        checkpoint(self.pack, evidence, 'fixture', jar_hash(artifact), self.records, selection, 'mod-wave-456')
        self.assertFalse((evidence / 'staged-jars').exists())
        self.assertFalse(builds(choose()))
        self.assertFalse((self.records.root / 'packages').exists())
        self.assertFalse((self.records.root / 'attempts').exists())

    def test_main_cache_preserves_classes_and_refmaps_but_no_test_outputs(self):
        def call(action, inputs=None):
            return resolve(self.records, self.repo, self.repo, 'java', inputs or {'Fixture.java': 'sha'}, action)
        self.assertEqual(call('restore'), 'miss')
        file = self.repo / 'build/classes/java/main/Fixture.class'
        refmap = self.repo / 'build/tmp/compileJava/fixture.refmap.json'
        report = self.repo / 'build/test-results/test/fake.xml'
        authoritative = self.repo / 'build/generated/authoritative/depth_scaled_cave_encounters.refmap.json'
        for output in (file, refmap, authoritative, report):
            output.parent.mkdir(parents=True)
            output.write_bytes(b'fixture')
        self.assertEqual(call('save'), 'saved')
        for output in (file, refmap, authoritative, report):
            output.unlink()
        self.commit('src/test/java/Unit.java', 'tests only')
        self.assertEqual(call('restore'), 'verified')
        self.assertEqual(file.read_bytes(), b'fixture')
        self.assertEqual(refmap.read_bytes(), b'fixture')
        self.assertEqual(authoritative.read_bytes(), refmap.read_bytes())
        self.assertFalse(report.exists())
        self.assertEqual(call('restore', {'Fixture.java': 'different profile'}), 'miss')
        file.write_bytes(b'drift')
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            call('verify')
        next((self.records.root / 'main-classes').rglob('Fixture.class')).write_bytes(b'corrupt')
        self.assertEqual(call('restore'), 'miss')
        self.commit('src/main/java/Fixture.java', 'new production')
        self.assertEqual(call('restore'), 'miss')

    def test_no_vendored_guard_or_settings_exemptions_and_pack_edits_keep_identity(self):
        before = self.head
        for path in ('settings.gradle', 'settings.gradle.kts', 'gradle/gc-outputs.gradle', 'gradle/gc-javac.py'):
            production = production_key(self.repo, before)
            (self.pack / 'gradle/pt-inputs.gradle').write_text(path)
            self.assertEqual(production_key(self.repo, before), production)
            file = self.repo / path
            file.parent.mkdir(exist_ok=True)
            file.write_text('extra code')
            with self.assertRaisesRegex(ValueError, 'commit production'):
                clean_revision(self.repo)
            after = self.commit(path, file.read_text())
            self.assertTrue(production_changed(self.repo, before, after, self.bundled))
            self.assertNotEqual(production_key(self.repo, after), production)
            before = after

    def test_subproject_archive_is_separate_from_root_and_never_outside_owner(self):
        project = self.repo / 'core'
        jar = project / 'build/libs/main.jar'
        jar.parent.mkdir(parents=True)
        self.jar(jar, self.head)
        spec = dict(project=str(project), archive='jar', inputs=['classes'], outputs=['libs/main.jar'], action='save')
        archive(self.records, self.repo, spec)
        jar.unlink()
        spec['action'] = 'restore'
        self.assertEqual(archive(self.records, self.repo, dict(spec, project=str(self.repo))), 'miss')
        self.assertEqual(archive(self.records, self.repo, spec), 'verified')
        self.assertTrue(jar.is_file())
        with self.assertRaisesRegex(ValueError, 'scope'):
            archive(self.records, self.repo, dict(spec, project=str(self.pack)))

    def test_verified_archives_restore_both_forge_outputs_and_never_a_test_or_stage_task(self):
        outputs = ['libs/example.jar', 'reobfJar/output.jar']
        files = [self.repo / 'build' / name for name in outputs]
        for f in files:
            f.parent.mkdir(parents=True)
            self.jar(f, self.head)
        spec = dict(project=str(self.repo), archive='reobfJar', outputs=outputs, inputs=['jar', 'srg'])
        def call(action, **changes):
            return archive(self.records, self.repo, dict(spec, action=action, **changes))
        self.assertEqual(call('save'), 'saved')
        digest = jar_hash(files[0])
        for f in files:
            f.unlink()
        self.commit('src/test/java/Test.java', 'verification only')
        self.assertEqual(call('restore'), 'verified')
        self.assertEqual([jar_hash(f) for f in files], [digest, digest])
        self.assertEqual(call('restore', inputs=['jar', 'other-mappings']), 'miss')
        for task in ('stageRuntimeJar', 'test', 'compilePhysiologySourceCompatibility', 'runGameTestServer'):
            with self.assertRaisesRegex(ValueError, 'scope'):
                call('restore', archive=task)
        for bad in ('../escape.jar', str(files[0]), 'test-results/result.xml'):
            with self.assertRaisesRegex(ValueError, 'scope'):
                call('restore', outputs=[bad])
        next(self.records.root.rglob('output.jar')).write_bytes(b'corrupt')
        self.assertEqual(call('restore'), 'miss')
        self.assertFalse((self.records.root / 'attempts').exists())

    def test_local_can_read_pt_but_not_the_reverse_and_planner_scratch_matches_gradle(self):
        local = Records(self.work / 'developer')
        planner = self.repo / 'planner'
        scratch = self.work / 'pure-java'
        relative = Path('classes/java/main/Planner.class')
        file = planner / 'build' / relative
        file.parent.mkdir(parents=True)
        file.write_bytes(b'compiled')
        args = self.repo, planner, 'java', {'planner/src/main/java/Planner.java': 'sha'}
        self.assertEqual(resolve(local, *args, 'save'), 'saved')
        self.assertEqual(resolve(self.records, *args, 'restore', scratch=scratch), 'miss')
        self.assertEqual(resolve(self.records, *args, 'save'), 'saved')
        next(local.root.rglob('Planner.class')).write_bytes(b'invalid')
        self.assertEqual(resolve(local, *args, 'restore', scratch=scratch, upstream=self.records), 'verified')
        self.assertEqual((scratch / relative).read_bytes(), file.read_bytes())
        self.assertEqual(resolve(self.records, self.repo, self.repo, 'java', args[-1], 'restore'), 'miss')
        for profile in ('test', 'source-check', 'typed', 'pseudo', 'nativeFixture'):
            with self.assertRaisesRegex(ValueError, 'unreviewed'):
                resolve(self.records, *args, 'save', profile)

    def test_goety_requires_fresh_authenticated_class_check_not_just_a_skipped_task(self):
        log = self.work / 'gradle.log'
        def check(text):
            log.write_text(text + '\nBUILD SUCCESSFUL\n')
            return results(self.repo, log, False, ['ptVerifyCompiledMain'], compile_only=True)
        proof = '> Task :compileJava SKIPPED\nPT_MAIN_VERIFIED :compileJava\n> Task :ptVerifyCompiledMain\nPT_COMPILE_WITNESS restored 1'
        self.assertEqual(check(proof), [])
        for bad in [proof + '\nPT_COMPILE_WITNESS restored 1',
                    proof.replace('restored 1', 'restored 0'), proof.replace('PT_MAIN_VERIFIED', 'other'),
                    proof.replace('SKIPPED', 'FROM-CACHE'), proof.replace('ptVerifyCompiledMain', 'ptVerifyCompiledMain UP-TO-DATE')]:
            with self.assertRaises(ValueError):
                check(bad)
