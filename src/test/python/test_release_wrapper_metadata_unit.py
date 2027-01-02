"""Pure release argument/owner metadata checks; no Gradle task or package execution."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

PACK = Path(__file__).resolve().parents[3]


class ReleaseWrapperMetadataUnit(TestCase):
    def test_owner_codec_can_round_trip_controls_and_lost_file_is_unavailable(self):
        text = (PACK / 'pack-test-lock.main.kts').read_text()
        imports = '\n'.join(line for line in text.splitlines() if line.startswith('import '))
        functions = text[text.index('fun json('):text.index('fun ownerIsAncestor(')]
        fixture = r'''
val temporary = Path.of(args.single())
val owner = Files.writeString(temporary.resolve("owner.json"), "retired bytes")
check(readOwner(owner) { path -> Files.delete(path); readOwnerBytes(path) } == null)
check(!Files.exists(owner))
val start = Instant.EPOCH
val standard = listOf("package-only", "smoke,tele-soak", "visual-tier", "finalize-visual")
for (selector in standard) check(safeReleaseSelector(OwnerIdentity("token", 3, start, "release", selector)) == selector)
check(safeReleaseSelector(OwnerIdentity("t", 3, start, "test", "visual-tier")) == null)
check(safeReleaseSelector(OwnerIdentity("t", 3, start, "release", "untrusted raw args")) == null)
val value = "tabs\t\r\n quote\" backslash\\ other\u0001 \u0000\b\u000c"
println("{\"agent\":\"${json(value)}\",\"command\":\"${json(value)}\"}")
'''
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'metadata.kts'
            path.write_text(imports + '\n' + functions + '\n' + fixture)
            proc = subprocess.run(['kotlinc', '-script', path, tmp], text=True, capture_output=True, timeout=65, check=True)
        original = 'tabs\t\r\n quote" backslash\\ other\x01 \0\b\f'
        self.assertEqual({'agent':original, 'command':original}, json.loads(proc.stdout))

    def test_release_lock_entry_uses_only_the_validated_operation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            release = root / 'release.main.kts'
            release.write_text((PACK / release.name).read_text())
            lock = root / 'pack-test-lock.main.kts'
            lock.write_text('#!/bin/bash\n[[ "$1" = run && "$2" = release && "$4" = -- ]] || exit 78\nprintf "%s\\n" "$3"\n')
            lock.chmod(0o700)
            cases = [(['--runtime-tiers', 'none'], 'package-only'), (['--runtime-tiers', 'smoke,tele-soak'], 'smoke,tele-soak'),
                     (['--visual-tier','unopened.json','--visual-review','unopened-review.json'], 'visual-tier'),
                     (['--finalize-visual','pending.json','--visual-review','unopened-review.json'], 'finalize-visual')]
            env = dict(os.environ, GC_PT_RELEASE_ROOT=tmp, KOTLIN_MAIN_KTS_COMPILED_SCRIPTS_CACHE_DIR=str(root/'scripts-cache'))
            bare = subprocess.run(['kotlin', release], text=True, capture_output=True, env=env, timeout=65, check=True)
            self.assertIn('No operation started', bare.stdout)
            self.assertNotIn('package-only', bare.stdout)
            for argv, expected in cases:
                result = subprocess.run(['kotlin', release, *argv], text=True, capture_output=True,
                                        env=env, timeout=65, check=True)
                self.assertEqual(expected, result.stdout.strip())
            self.assertFalse((root/'generated').exists())

    def test_visual_task_arguments_are_only_read_when_selected(self):
        # Execute the actual provider blocks with instrumented properties and no Gradle project.
        build = (PACK / 'build.gradle.kts').read_text()
        names = ['validateFreshVisualTier', 'finalizeFreshDist']
        bodies = []
        for name in names:
            task = build[build.index(f'tasks.register<JavaExec>("{name}")'):]
            bodies.append(task[task.index('    val marker ='):task.index('\n}', task.index('    val marker ='))])
        setup = '''
fun interface CommandLineArgumentProvider { fun asArguments(): List<String> }
val properties = mutableMapOf<String, String>()
val reads = mutableListOf<String>()
class Property(val key: String) { val orNull: String? get() { reads.add(key); return properties[key] } }
class Providers { fun gradleProperty(key: String): Property = Property(key) }
val providers = Providers()
val argumentProviders = mutableListOf<CommandLineArgumentProvider>()
class ProjectDirectory { val asFile = java.io.File("/") }
class Layout { val projectDirectory = ProjectDirectory() }
val layout = Layout()
'''
        fixture = '''
check(reads.isEmpty())
for ((index, property) in listOf("releaseVisualPackage", "releaseVisualPending").withIndex()) {
    check(runCatching { argumentProviders[index].asArguments() }.exceptionOrNull()?.message?.contains("-P$property=FILE") == true)
    properties[property] = "marker.json"
    check(runCatching { argumentProviders[index].asArguments() }.exceptionOrNull()?.message?.contains("-PreleaseVisualReview=FILE") == true)
    properties["releaseVisualReview"] = "review.json"
    check(argumentProviders[index].asArguments().drop(2) == listOf("marker.json", "review.json"))
    properties.clear()
}
'''
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'arguments.kts'
            path.write_text(setup + '\n'.join('run {\n' + body + '\n}\n' for body in bodies) + fixture)
            subprocess.run(['kotlinc', '-script', path], text=True, capture_output=True, timeout=65, check=True)
