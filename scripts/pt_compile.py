"""Private, authenticated Gradle compiler cache. Contains no qualification evidence."""
from pathlib import Path
import re
import shutil
import tempfile

from pt_inputs import key
from pt_snapshot import jar_hash
from pt_workers import MACHINE, MACHINE_COMPILERS

ENTRY = re.compile('[0-9a-f]{32,64}')


class CompilerCache:
    def __init__(self, records, environment, pack):
        self.records = records
        self.pack = pack
        self.scope = key([environment, jar_hash(pack / 'scripts/pt-compile.gradle'),
                          jar_hash(pack / 'gradle/pt-inputs.gradle')])
        self.warm = {}

    def slot(self, name):
        base = self.records.root / 'compiler-cache' / self.scope / name
        if not re.fullmatch('[a-z0-9-]+', name) or base.resolve() != base:
            raise ValueError('invalid compiler cache location')
        return base

    def prepare(self, name, env):
        # Gradle computes its own task, implementation, source and classpath keys.
        # Never point Gradle at a persistent or shared writable cache directory.
        dest = self.pack.parent / 'inputs' / 'compiler-cache' / name
        if name not in self.warm:
            owners = (name, *MACHINE_COMPILERS) if name == MACHINE else (name,)
            slots = [self.slot(owner) for owner in owners]
            if dest.resolve() != dest:
                raise ValueError('linked compiler workspace')
            dest.mkdir(parents=True, exist_ok=False)
            warm = {}
            receipts = (p for slot in slots for p in slot.glob('*/receipt.json'))
            for path in sorted(receipts, reverse=True):
                try:
                    if path.resolve() != path:
                        raise ValueError('linked cache entry')
                    files = self.records.get(path.relative_to(self.records.root))['files']
                    for entry, digest in files.items():
                        if not ENTRY.fullmatch(entry) or entry in warm:
                            continue
                        source = path.parent / entry
                        if source.is_symlink() or not source.is_file():
                            continue
                        out = dest / entry
                        shutil.copyfile(source, out)
                        if jar_hash(out) != digest:
                            out.unlink()
                            continue
                        warm[entry] = digest
                except (ValueError, KeyError, OSError, TypeError) as exc:
                    print(f'{name}: ignoring invalid compiler cache: {exc}', flush=True)
            self.warm[name] = warm
        env.update(GC_PT_COMPILE_CACHE=str(dest), GC_PT_GRADLE_INIT=str(self.pack / 'scripts/pt-compile.gradle'))
        return dest

    def prepare_nested(self, env):
        # The outer provider command stays forced. Only its sibling gradlew
        # commands read this compiler cache via GC_PT_GRADLE_INIT.
        dest = self.prepare(MACHINE, {})
        env['GC_PT_MACHINE_CACHE'] = str(dest)

    def save_nested(self, env):
        logs = list(self.pack.glob(f'generated/test-evidence/*/release/mod-{MACHINE}.log'))
        if len(logs) != 1:
            raise ValueError('ambiguous Machine Parts compiler log in fresh provider workspace')
        self.save(MACHINE, Path(env['GC_PT_MACHINE_CACHE']), *logs)

    def save(self, name, dest, *logs):
        # Only store outputs from successful runs, and only cacheable Gradle
        # products. The init script forces all verification work to execute.
        if not logs:
            raise ValueError('missing Gradle execution log')
        for log in logs:
            for task in re.findall(r'^> Task (:\S+) FROM-CACHE$', log.read_text(errors='replace'), re.M):
                if not re.fullmatch('compile(?:Test)?(?:Java|Kotlin)|process(?:Test)?Resources|extractSrg|createMcpToSrg',
                                    task.split(':')[-1]):
                    raise ValueError(f'unexpected cached verification task: {task}')
        if dest.resolve() != dest:
            raise ValueError('linked compiler workspace')
        files = {p.name: jar_hash(p) for p in dest.iterdir() if ENTRY.fullmatch(p.name)}
        new = {k: v for k, v in files.items() if self.warm[name].get(k) != v}
        if not new:
            return
        slot = self.slot(name)
        slot.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=slot))
        for entry, digest in new.items():
            shutil.copyfile(dest / entry, folder / entry)
            if jar_hash(folder / entry) != digest:
                raise ValueError(f'{name}: compiler output drift')
        self.records.put((folder / 'receipt.json').relative_to(self.records.root), {'files': new})
        self.warm[name].update(new)
