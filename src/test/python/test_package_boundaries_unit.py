"""Run only isolated packaging guard/rename helpers, never a package entry point."""
import fcntl
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PACKER = Path(__file__).resolve().parents[3] / 'package.sh'


class PackageBoundaryUnitTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.pack = self.root / 'pack.toml'
        self.pack.write_bytes(b'version="Before Build 1"\n')

    def shell(self, body, *args):
        return subprocess.run(['bash', '--noprofile', '--norc', '-c', 'source "$1"; ROOT="$2"; shift 2\n' + body,
                               'package-unit', str(PACKER), str(self.root), *map(str, args)],
                              capture_output=True, text=True, timeout=5)

    def test_stale_loot_and_competing_lock_precede_artifact_operations(self):
        stub = '''
java(){ return 99; }; packwiz(){ return 99; }
python3(){ printf 'loot checked\\n'; return 1; }
artifact_inputs(){ printf 'artifact preflight reached\\n'; return 99; }
admit_distribution
'''
        blocked = self.shell(stub)
        self.assertEqual(blocked.returncode, 1, blocked.stderr)
        self.assertIn('loot checked', blocked.stdout)
        self.assertIn('loot source/generated validation failed', blocked.stderr)
        self.assertNotIn('artifact preflight reached', blocked.stdout)
        with (self.root / '.gradle/package-dist.lock').open('ab') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            contender = self.shell(stub)
        self.assertEqual(contender.returncode, 1, contender.stderr)
        self.assertIn('another distribution invocation', contender.stderr)
        self.assertEqual(contender.stdout, '')
        self.assertFalse((self.root / 'dist').exists())
        self.assertEqual(self.pack.read_bytes(), b'version="Before Build 1"\n')

    def test_successful_admission_keeps_lock_in_caller(self):
        success = self.shell('''
java(){ :; }; packwiz(){ :; }; python3(){ :; }; artifact_inputs(){ :; }
admit_distribution
if flock -x -n "$ROOT/.gradle/package-dist.lock" true; then exit 87; fi
''')
        self.assertEqual(success.returncode, 0, success.stderr)

    def test_final_rename_refuses_partial_pair_and_does_not_clobber(self):
        snap = self.root / 'before'
        candidate = self.root / 'candidate.toml'
        scratch, final = self.root / 'synthetic-work', self.root / 'synthetic-complete'
        snap.write_bytes(self.pack.read_bytes())
        candidate.write_bytes(b'version="After Build 2"\n')
        (scratch / 'client').mkdir(parents=True)
        (scratch / 'client/good-content.zip').write_bytes(b'inert client receipt')

        def publish():
            return self.shell('publish_distribution_paths "$@"', scratch, final, self.pack, snap, candidate)

        refused = publish()
        self.assertEqual(1, refused.returncode, refused.stderr)
        self.assertIn('both completed distribution ZIPs', refused.stderr)
        self.assertFalse(final.exists())
        self.assertEqual(snap.read_bytes(), self.pack.read_bytes())
        (scratch / 'server').mkdir()
        (scratch / 'server/good-content.zip').write_bytes(b'inert server receipt')
        final.mkdir()
        (final / 'existing.txt').write_text('keep this evidence')
        refused = publish()
        self.assertEqual(1, refused.returncode, refused.stderr)
        self.assertIn('version directory already exists', refused.stderr)
        self.assertEqual('keep this evidence', (final / 'existing.txt').read_text())
        self.assertEqual(snap.read_bytes(), self.pack.read_bytes())
        shutil.rmtree(final)
        success = publish()
        self.assertEqual(0, success.returncode, success.stderr)
        self.assertEqual(b'inert client receipt', (final / 'client/good-content.zip').read_bytes())
        self.assertEqual(b'inert server receipt', (final / 'server/good-content.zip').read_bytes())
        self.assertEqual(self.pack.read_bytes(), b'version="After Build 2"\n')

    def test_corrupt_installer_cache_and_download_never_pass_admission(self):
        cached = self.root / 'installer.jar'
        cached.write_bytes(b'wrong cached bytes')
        command = '''
curl(){
    while [[ "$1" != --output ]]; do shift; done
    printf 'wrong downloaded bytes' > "$2"
}
resolve_forge_installer "$1"
'''
        result = self.shell(command, cached)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Forge installer SHA-256 mismatch', result.stderr)
        self.assertEqual(cached.read_bytes(), b'wrong cached bytes')
        cached.unlink()
        result = self.shell(command, cached)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Forge installer SHA-256 mismatch', result.stderr)
        self.assertFalse(cached.exists())
        self.assertFalse(list(self.root.glob('.forge-installer.*')))
