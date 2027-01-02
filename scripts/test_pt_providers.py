"""Small disposable Git/JAR fixtures, never an invocation of the release launcher."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from pt_compile import CompilerCache
from pt_workers import MACHINE, MACHINE_COMPILERS
from pt_inputs import key, tree
from pt_plan import git, PACK
from pt_providers import (bind_reproductions, builds, CLASSES, decisions, missing_typed, payload_digest,
                          remember, stage, STAMP, verification_only)
from pt_records import Records
from pt_snapshot import jar_hash


class ProviderDecisions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.pack = self.home / PACK
        (self.pack / 'mods').mkdir(parents=True)
        self.r = Records(self.home / 'state')
        self.graph = {'owner': {'modId': 'owner', 'artifact': 'owner.jar'},
                      'leaf': {'modId': 'leaf', 'artifact': 'leaf.jar', 'dependsOn': ['owner']},
                      'typed': {'modId': 'water_collection', 'artifact': 'typed.jar'}}
        self.old = {'work': str(self.home / 'prior'), 'components': {}, 'typed': {}}
        self.report = {'components': {}}
        for name in self.graph:
            repo = self.home / 'mod_source' / name
            repo.mkdir(parents=True)
            git(repo, 'init', '-q')
            source = self.change(name, 'src/main/java/Example.java')
            jar = self.jar(name + '.jar', source)
            self.old['components'][name] = dict(compiled_commit=source, artifact=str(jar), sha256=jar_hash(jar))
        self.classes = self.home / 'prior/mod_source/typed' / CLASSES
        self.classes.mkdir(parents=True)
        (self.classes / 'API.class').write_bytes(b'original')
        self.old['typed']['typed'] = tree(self.classes)

    def jar(self, filename, stamp, data=b'class'):
        file = self.home / filename
        with ZipFile(file, 'w') as jar:
            jar.writestr(STAMP, f'commit={stamp}\n')
            jar.writestr('Example.class', data)
        return file

    def change(self, name, path):
        repo = self.home / 'mod_source' / name
        file = repo / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text('updated' if file.exists() else 'original')
        git(repo, 'add', '.')
        git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@localhost', 'commit', '-qm', 'fixture')
        commit = git(repo, 'rev-parse', 'HEAD')
        self.report['components'][name] = dict(commit=commit)
        return commit

    def select(self, force=False):
        return decisions(self.r, self.pack, self.graph, self.report, self.old, force=force)

    def test_commit_scope_typed_and_two_changes(self):
        self.assertEqual(builds(self.select()), [])
        self.change('owner', 'src/main/java/Example.java')
        self.assertEqual(builds(self.select()), ['owner'])
        self.change('leaf', 'src/main/resources/guide.md')
        self.assertEqual(builds(self.select()), ['leaf', 'owner'])
        self.assertEqual(builds(self.select(force=True)), sorted(self.graph))
        self.assertEqual(self.select()['typed']['mode'], 'sealed')

    def test_nonshipping_changes_and_runtime_guard(self):
        self.change('owner', 'src/test/java/Unit.java')
        self.change('leaf', 'docs/readme.md')
        self.assertEqual(builds(self.select()), [])
        self.change('leaf', 'src/test/java/Example.java')  # name already in the actual runtime
        self.assertEqual(builds(self.select()), ['leaf'])
        self.change('owner', 'src/main/kotlin/GameTests.kt')
        self.assertEqual(builds(self.select()), ['leaf', 'owner'])
        self.assertFalse(verification_only('owner', 'LICENSE'))
        self.assertFalse(verification_only('owner', 'docs/compile.sha256'))
        self.assertFalse(verification_only('nuclearcraft-neohaul-fork-create-fission-reactors-and-turbines',
                                           'src/gameTest/resources/reference/reactor-grids.json'))
        self.assertTrue(verification_only('cross-mod-fixes-and-tweaks', 'src/upstreamRuntime/overrides-v3.json'))

    def test_diagnostic_cache_reused_across_confirmation_and_package_then_invalidated(self):
        commit = self.change('owner', 'build.gradle')
        decision = self.select()['owner']
        output = self.jar('new.jar', commit)
        remember(self.r, self.home, self.graph['owner'], 'owner', decision,
                 dict(artifact=str(output), sha256=jar_hash(output), commit=commit), {})
        self.assertEqual(builds(self.select()), [])
        self.change('owner', 'src/test/java/Unit.java')
        hit = self.select()
        self.assertEqual(hit['owner']['mode'], 'cached')
        self.assertEqual(hit['owner']['commit'], commit)
        env = {}
        stage(self.home, self.graph, hit, self.old, env)
        self.assertEqual(json.loads(Path(env['GC_PT_SELECTION']).read_text())['owner']['sha256'], jar_hash(output))
        self.assertEqual(tree(self.home / 'mod_source/typed' / CLASSES), tree(self.classes))
        path = Path(hit['owner']['artifact'])
        path.write_bytes(b'wrong')
        self.assertEqual(builds(self.select()), ['owner'])
        path.unlink()
        self.assertEqual(builds(self.select()), ['owner'])

    def test_cold_cache_accepts_only_signed_finalized_matching_diagnostic_output(self):
        commit = self.change('owner', 'build.gradle')
        self.old['serial'] = 1
        work = self.home / 'diagnostic'
        mods = work / PACK / 'mods'
        mods.mkdir(parents=True)
        file = self.jar(str(mods / 'owner.jar'), commit)
        row = dict(commit=commit, artifact=str(file), sha256=jar_hash(file), mode='rebuilt')
        base = Path('diagnostics/100')
        self.r.put(base / 'plan.json', dict(serial=1, provider_work=str(work), commits={'owner': commit},
                                           providers={'owner': row}, tests=None, incident=False, flake=False))
        self.assertEqual(builds(self.select()), ['owner'])
        self.r.put(base / 'summary.json', dict(serial=1, attempt='100', status='diagnostic-passed',
                                              failures=[], unrun=[], identity=key(self.old)))
        self.assertEqual(self.select()['owner']['mode'], 'cached')
        self.assertEqual(builds(self.select()), [])
        self.change('owner', '.github/workflows/ci.yml')
        self.assertEqual(self.select()['owner']['commit'], commit)
        self.assertEqual(builds(self.select()), [])
        original = file.read_bytes()
        file.write_bytes(b'corrupt')
        self.assertEqual(builds(self.select()), ['owner'])
        file.write_bytes(original)
        self.r.put(base / 'end.json', {'status': 'interrupted'})
        self.assertEqual(builds(self.select()), ['owner'])

    def test_repair_reuses_only_matching_classes_and_preserves_sealed_version(self):
        self.assertFalse(missing_typed(self.old))
        copy = self.home / 'mod_source/typed' / CLASSES
        copy.mkdir(parents=True)
        (self.classes / 'API.class').rename(copy / 'API.class')
        self.assertEqual(missing_typed(self.old), {'typed'})
        selection = self.select()
        decision = selection['typed']
        old = self.old['components']['typed']
        old['version'] = '0.0.1'
        for name in ('owner', 'leaf'):
            self.old['components'][name]['version'] = '0.0.1'
        bind_reproductions(selection, self.old, dict.fromkeys(self.graph, '0.0.1'))
        self.assertEqual(decision['reproduce'], old['sha256'])
        self.assertEqual(decision['typed'], self.old['typed']['typed'])
        output = self.jar('non-pt.jar', decision['commit'] + '\nextra=diagnostic')
        remember(self.r, self.home, self.graph['typed'], 'typed', decision,
                 dict(artifact=str(output), sha256=jar_hash(output), commit=decision['commit']), self.old['typed'])
        hit = self.select()['typed']
        self.assertEqual(hit['mode'], 'sealed')
        self.assertEqual(hit['artifact'], old['artifact'])
        self.assertEqual(tree(Path(hit['classes'])), decision['typed'])
        self.assertFalse(builds(self.select()))

    def test_typed_miss_repairs_owner_only_and_label_cannot_change_payload(self):
        (self.classes / 'API.class').unlink()
        self.assertEqual(builds(self.select()), ['typed'])
        old = payload_digest(self.home / 'owner.jar')
        self.assertEqual(old, payload_digest(self.jar('label.jar', 'new')))
        self.assertNotEqual(old, payload_digest(self.jar('bad.jar', 'new', b'new payload')))

    def workspace(self, name):
        pack = self.home / name / PACK
        for path in ('scripts/pt-compile.gradle', 'gradle/pt-inputs.gradle'):
            (pack / path).parent.mkdir(parents=True)
            (pack / path).write_text('init')
        return CompilerCache(self.r, 'java17', pack)

    def test_machine_only_shares_verified_sibling_compiles_not_parent_flags(self):
        older = self.workspace('prior-compiler')
        log = self.home / 'compile.log'
        log.write_text('> Task :compileJava\n')
        for i, owner in enumerate(MACHINE_COMPILERS):
            folder = older.prepare(owner, {})
            (folder / (str(i) * 32)).write_text(owner)
            older.save(owner, folder, log)
        nested = self.workspace('machine')
        env = {'GC_PT_GRADLE_INIT': 'parent-init'}
        nested.prepare_nested(env)
        self.assertEqual(env['GC_PT_GRADLE_INIT'], 'parent-init')
        self.assertNotIn('GC_PT_COMPILE_CACHE', env)
        dest = Path(env['GC_PT_MACHINE_CACHE'])
        self.assertEqual({p.read_text() for p in dest.iterdir()}, set(MACHINE_COMPILERS))
        (dest / ('f' * 32)).write_text('new nested output')
        log = nested.pack / f'generated/test-evidence/id/release/mod-{MACHINE}.log'
        log.parent.mkdir(parents=True)
        log.write_text('> Task :compileJava FROM-CACHE\n> Task :stageRuntimeJar\n')
        nested.save_nested(env)
        again = self.workspace('machine-again')
        self.assertEqual((again.prepare(MACHINE, {}) / ('f' * 32)).read_text(), 'new nested output')
        self.assertFalse(list(again.prepare('unrelated', {}).iterdir()))

    def test_compiler_cache_is_authenticated_and_never_accepts_test_hits(self):
        cache = self.workspace('first')
        entry = 'a' * 32
        folder = cache.prepare('owner', {})
        (folder / entry).write_bytes(b'compiled')
        log = self.home / 'execution.log'
        log.write_text('> Task :test FROM-CACHE\n')
        with self.assertRaisesRegex(ValueError, 'cached verification'):
            cache.save('owner', folder, log)
        log.write_text('> Task :compileJava\n> Task :test\n')
        reader = self.home / 'native-reader.log'
        reader.write_text('> Task :verifyMetropolis FROM-CACHE\n')
        with self.assertRaisesRegex(ValueError, 'cached verification'):
            cache.save('owner', folder, log, reader)
        reader.write_text('> Task :jar FROM-CACHE\n')
        with self.assertRaisesRegex(ValueError, 'cached verification'):
            cache.save('owner', folder, reader)
        cache.save('owner', folder, log)
        hit = self.workspace('second').prepare('owner', {})
        self.assertEqual((hit / entry).read_bytes(), b'compiled')
        next(cache.slot('owner').glob('*/' + entry)).write_bytes(b'drift')
        self.assertFalse((self.workspace('third').prepare('owner', {}) / entry).exists())
