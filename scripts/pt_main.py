"""Authenticated, owner-local development class outputs; never test reports or runtime JARs."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

from pt_inputs import key
from pt_plan import git
from pt_providers import production_key
from pt_records import Records
from pt_snapshot import jar_hash


CAVE_REFMAP = 'generated/authoritative/depth_scaled_cave_encounters.refmap.json'


def inventory(base, language, source_set='main'):
    classes = Path('classes') / language / source_set
    roots = [classes, Path('generated/sources/annotationProcessor') / language / source_set]
    paths = [p for sub in roots for p in (base / sub).rglob('*') if not p.is_dir() or p.is_symlink()]
    if language == 'java':
        # Forge Mixin AP writes mappings and refmaps outside the classes directory.
        part = '' if source_set == 'main' else source_set[0].upper() + source_set[1:]
        paths.extend(p for p in (base / f'tmp/compile{part}Java').glob('*') if p.suffix in ('.json', '.srg', '.tsrg'))
    # Depth's compileJava doLast validates and publishes this copy. Its jar
    # guard requires both the processor output and the authoritative file.
    if language == 'java' and source_set == 'main':
        authoritative = base / CAVE_REFMAP
        if authoritative.exists():
            paths.append(authoritative)
    result = {}
    for file in paths:
        if file.resolve() != file:
            raise ValueError(f'linked compiler output: {file}')
        result[str(file.relative_to(base))] = jar_hash(file)
    if not any(p.startswith(str(classes) + '/') and p.endswith('.class') for p in result):
        raise ValueError('empty production classes')
    return result


def copy(files, source, target):
    for name, digest in files.items():
        out = target / name
        if out.resolve() != out or not out.is_relative_to(target):
            raise ValueError('unsafe compiler destination')
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists() and jar_hash(out) == digest:
            continue
        # Only inside the frozen, task-owned build tree. Do not follow links or
        # overwrite a hard-linked input in place.
        with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as handle:
            temp = Path(handle.name)
            with (source / name).open('rb') as src:
                shutil.copyfileobj(src, handle)
        if jar_hash(temp) != digest:
            raise ValueError('compiler output drift')
        temp.replace(out)


def receipts(records, category, identity, upstream):
    # A developer can read signed PT compiler products. This flow is deliberately
    # one way: frozen builds never read local, portable or GitHub Action products.
    for authority in (records, upstream):
        if authority is None:
            continue
        slot = authority.root / category / key(identity)
        if slot.resolve() != slot:
            raise ValueError('linked compiler store')
        for file in sorted(slot.glob('*/receipt.json'), key=lambda p: p.lstat().st_mtime_ns, reverse=True):
            if file.resolve() != file:
                continue
            try:
                row = authority.get(file.relative_to(authority.root))
                if row['identity'] == identity:
                    yield file, row
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f'Ignoring invalid disposable compiler receipt: {exc}', file=sys.stderr)


def signed_upstream():
    state = Path.home() / '.local/state/good-content/pt'
    return Records(state) if (state / '.receipt-key').is_file() else None


def resolve(records, repo, project, language, sources, action, source_set='main', *, scratch=None, upstream=None):
    if source_set != 'main' and not (repo.name == 'cross-mod-fixes-and-tweaks' and language == 'java'
            and source_set in ('choppingMixins', 'caravanMixins', 'urnMixins', 'chunkIoMixins')):
        raise ValueError('unreviewed production source set')
    if (language not in ('java', 'kotlin') or project.resolve() != project or not project.is_relative_to(repo)
            or repo.resolve() != repo or not (repo / '.git').exists() or
            Path(git(repo, 'rev-parse', '--show-toplevel')).resolve() != repo):
        raise ValueError('invalid production compilation scope')
    committed = git(repo, 'rev-parse', 'HEAD')
    identity = [repo.name, str(project.relative_to(repo)), source_set, language, production_key(repo, committed), sources]
    slot = records.root / 'main-classes' / key(identity)
    build = scratch if scratch is not None else project / 'build'
    if slot.resolve() != slot or build.resolve() != build:
        raise ValueError('unsafe class cache')
    def products(folder):
        files = inventory(folder, language, source_set)
        if (repo.name == 'depth-scaled-cave-encounters' and repo == project and language == 'java'
                and CAVE_REFMAP not in files):
            raise ValueError('missing authoritative cave refmap')
        return files

    if action == 'save':
        files = products(build)
        slot.mkdir(exist_ok=True, parents=True)
        folder = Path(tempfile.mkdtemp(dir=slot))
        copy(files, build, folder)
        records.put((folder / 'receipt.json').relative_to(records.root),
                    dict(identity=identity, commit=committed, files=files))
        return 'saved'
    if action not in ('restore', 'verify'):
        raise ValueError('unknown class cache action')
    for receipt, row in receipts(records, 'main-classes', identity, upstream):
        try:
            if products(receipt.parent) != row['files']:
                raise ValueError('compiler source or product mismatch')
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f'{repo.name}: invalid disposable {language} classes: {error}', file=sys.stderr)
            continue
        if action == 'restore':
            copy(row['files'], receipt.parent, build)
        if products(build) != row['files']:
            raise ValueError(f'{repo.name}: conflicting or changed production class outputs')
        return 'verified'
    if action == 'verify':
        raise ValueError('missing signed compilation proof')
    print(f'{repo.name}: no verified {language} classes for these production sources; compiling owner only', file=sys.stderr)
    return 'miss'


def archive(records, repo, spec, *, upstream=None):
    """Raw Jar/Forge transform outputs only. Stage checks and qualification are never cached."""
    project = Path(spec['project'])
    task, names = spec['archive'], spec['outputs']
    base = project / 'build'
    if (task not in ('jar', 'jarJar', 'mappedDevJar', 'reobfJar', 'reobfJarJar') or not project.is_relative_to(repo)
            or project.resolve() != project or repo.resolve() != repo or base.resolve() != base
            or not 1 <= len(names) <= 2 or len(set(names)) != len(names)
            or any(Path(name).is_absolute() or not name.endswith('.jar') or (base / name).resolve() != base / name
            or not (base / name).is_relative_to(base) for name in names)):
        raise ValueError('invalid archive output scope')
    identity = [repo.name, str(project.relative_to(repo)), production_key(repo, git(repo, 'rev-parse', 'HEAD')),
                task, spec['inputs'], names]
    slot = records.root / 'compiler-archives' / key(identity)
    if slot.resolve() != slot:
        raise ValueError('linked archive cache')
    if spec['action'] == 'save':
        files = {n: jar_hash(base / n) for n in names}
        slot.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=slot))
        copy(files, base, folder)
        records.put((folder / 'receipt.json').relative_to(records.root), dict(identity=identity, files=files))
        return 'saved'
    if spec['action'] != 'restore':
        raise ValueError('unknown archive action')
    for receipt, row in receipts(records, 'compiler-archives', identity, upstream):
        try:
            if (set(row['files']) != set(names)
                    or any((receipt.parent / n).resolve() != receipt.parent / n or
                           jar_hash(receipt.parent / n) != row['files'][n] for n in names)):
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        copy(row['files'], receipt.parent, base)
        return 'verified'
    print(f'{repo.name}: no verified {task} archive for these inputs; producing owner only', file=sys.stderr)
    return 'miss'


def frozen_records(root, repo):
    work = root.parent
    state = Path.home() / '.local/state/good-content/pt'
    if repo.parent != work / 'mod_source' or not (state / '.receipt-key').is_file():
        raise ValueError('missing frozen PT compiler scope')
    records = Records(state)
    snapshot = records.get(f'preparations/{work.name}.json')
    if (snapshot['work'] != str(work) or snapshot['owned'] != [work.stat().st_dev, work.stat().st_ino]
            or snapshot['commits'][repo.name] != git(repo, 'rev-parse', 'HEAD')):
        raise ValueError('unbound PT compiler')
    return records


def main():
    spec = json.load(sys.stdin)
    root = Path(__file__).resolve().parents[1]
    repo = Path(spec['repo'])
    if repo.parent != root.parent / 'mod_source':
        raise ValueError('compiler outside the PT workspace')
    state = Path.home() / '.local/state/good-content'
    upstream = None
    if sys.argv[1:] == ['local']:
        from pt_provider_io import clean_revision
        clean_revision(repo)
        records = Records(state / 'standalone-classes')
        if spec['action'] != 'save':
            upstream = signed_upstream()
    elif sys.argv[1:] == ['pt']:
        records = frozen_records(root, repo)
    else:
        raise ValueError('unknown compiler trust scope')
    if 'archive' in spec:
        print(archive(records, repo, spec, upstream=upstream))
    else:
        print(resolve(records, repo, Path(spec['project']), spec['language'], spec['sources'], spec['action'],
                      spec['sourceSet'], upstream=upstream))


if __name__ == '__main__':
    main()
