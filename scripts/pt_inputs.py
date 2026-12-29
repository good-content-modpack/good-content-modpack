"""Verify the PT build inputs before exposing them to isolated Gradle runs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

from pt_plan import PACK, git
from pt_snapshot import jar_hash


def key(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def tree(path):
    return key({str(f.relative_to(path)): jar_hash(f) for f in path.rglob('*') if f.is_file()})


def preflight(pack, cache):
    pins = json.loads((pack / 'gradle/pt-inputs.json').read_text())
    errors = []
    for name in ('maven', 'diet_bootstrap', 'libraries', 'installer'):
        try:
            path = cache / name
            actual = jar_hash(path) if name == 'installer' else tree(path)
            if actual != pins[name]:
                errors.append(f'{path}: missing or wrong SHA256 {actual}')
        except (ValueError, OSError) as error:
            errors.append(f'{name}: {error}')
    for name, expected in pins['fixtures'].items():
        try:
            if jar_hash(cache / 'fixtures' / name) != expected:
                errors.append(f'{name}: wrong compile-only provider')
        except (ValueError, OSError) as error:
            errors.append(f'{name}: {error}')
    downloads = Path(os.getenv('BC_PACKAGE_ARTIFACT_CACHE', Path.home() / '.cache/bc/packwiz-downloads'))
    inputs = {}
    for folder in ('mods', 'resourcepacks', 'shaderpacks', 'tacz'):
        for manifest in sorted((pack / folder).glob('*.pw.toml')):
            try:
                item = tomllib.loads(manifest.read_text())
                filename = item['filename']
                if not filename or Path(filename).name != filename:
                    raise ValueError('unsafe artifact name')
                name = f'{folder}/{filename}'
                download = item['download']
                algorithm = download['hash-format'].lower().replace('-', '')
                if name in inputs or algorithm not in ('sha1', 'sha256', 'sha512'):
                    raise ValueError('duplicate artifact or unknown digest')
                with (downloads / name).open('rb') as stream:
                    digest = hashlib.file_digest(stream, algorithm).hexdigest()
                if digest != download['hash']:
                    raise ValueError('cache content differs from reviewed pin')
                inputs[name] = digest
            except (KeyError, ValueError, OSError) as error:
                errors.append(f'{manifest.name}: {error}')
    # Cross-Mod Fixes verifies a historical startup override offline. Freeze
    # its original in the private download cache, never in the pack manifest.
    for filename, expected in pins.get('startup_contract_originals', {}).items():
        name = f'mods/{filename}'
        try:
            if Path(filename).name != filename or not filename.endswith('.jar') or name in inputs:
                raise ValueError('unsafe or duplicate startup original')
            if jar_hash(downloads / name) != expected:
                raise ValueError('startup original differs from reviewed pin')
            inputs[name] = expected
        except (ValueError, OSError) as error:
            errors.append(f'{name}: {error}')
    if errors:
        raise ValueError('PT dependency preflight failed:\n' + '\n'.join(errors))
    return inputs, downloads


def art_python():
    local = Path.home() / '.venv/gc-pt-art/bin/python'
    return os.getenv('GC_PT_ART_PYTHON', str(local) if local.is_file() else shutil.which('python3'))


# -B alone still reads shared caches. Redirect lookups to a non-directory
# for both the probe and Ore's verifyBodyArt subprocess on the Linux PT host.
ART_ENV = {'PYTHONPYCACHEPREFIX': os.devnull, 'PYTHONDONTWRITEBYTECODE': '1'}


def art_profile():
    # Only Ore's verifyBodyArt uses Pillow. A missing tool must not prevent
    # independent GameTests (Gradle --continue) or qualify using an old pass.
    python = art_python()
    try:
        probe = 'import os, sys, PIL; assert sys.pycache_prefix == os.devnull; print(PIL.__file__)'
        location = subprocess.check_output([python, '-B', '-c', probe], env={**os.environ, **ART_ENV},
                                           text=True, stderr=subprocess.PIPE, timeout=15).strip()
        package = Path(location).resolve().parent
        if package.name != 'PIL':
            raise ValueError('unexpected Pillow package path')
        files = {str(f.relative_to(package)): jar_hash(f) for f in package.rglob('*')
                 if not (f.parent.name == '__pycache__' and f.suffix == '.pyc') and f.is_file()}
        return key([python, jar_hash(Path(python).resolve()), ART_ENV, files, tree(package.parent / 'pillow.libs')])
    except (ValueError, OSError, subprocess.SubprocessError):
        print('Ore art dependency unavailable: set GC_PT_ART_PYTHON to a Python interpreter with Pillow', flush=True)
        return None


def stage_solver(work):
    name = 'libpowergridNative7.so'
    digest = json.loads((work / PACK / 'gradle/pt-inputs.json').read_text())['powergrid'][name]
    source = Path(os.getenv('GC_PT_POWERGRID', Path.home() / '.cache/good-content/pt/powergrid')) / name
    if not source.is_file() or jar_hash(source) != digest:
        raise ValueError(f'missing or changed native solver: {source}')
    # Never add a directory of unrelated, unverified native libraries to LD_LIBRARY_PATH.
    directory = work / 'inputs' / 'powergrid'
    directory.mkdir()
    shutil.copy2(source, directory / name)
    if jar_hash(directory / name) != digest:
        raise ValueError('native solver changed during staging')
    return directory


def materialize(work, cache):
    pack = work / PACK
    inputs, downloads = preflight(pack, cache)
    # Isolate the Forge library tree: package.sh hardlinks it into its staging area.
    local = work / 'inputs'
    for name in ('libraries', 'maven'):
        shutil.copytree(cache / name, local / name)
    for name in json.loads((pack / 'gradle/pt-inputs.json').read_text())['fixtures']:
        (local / 'fixtures').mkdir(exist_ok=True)
        shutil.copy2(cache / 'fixtures' / name, local / 'fixtures' / name)
    shutil.copy2(cache / 'installer', local / 'installer')
    shutil.copytree(cache / 'diet_bootstrap', local / 'diet_bootstrap')
    preflight(pack, local)
    paths = work / '.cache/bc/packwiz-downloads'
    for name in inputs:
        dest = paths / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(downloads / name, dest)
        digest = inputs[name]
        with dest.open('rb') as stream:
            algorithm = {40: 'sha1', 64: 'sha256', 128: 'sha512'}[len(digest)]
            if hashlib.file_digest(stream, algorithm).hexdigest() != digest:
                raise ValueError(f'Packwiz input changed since preflight: {name}')
    shutil.copytree(local / 'diet_bootstrap', work / 'mod_source/diet-nutrition-and-metabolism/build/classes/java/main')
    for repo in [pack, *sorted((work / 'mod_source').iterdir())]:
        wrapper = repo / 'gradle/bootstrap-wrapper.py'
        if wrapper.exists():
            subprocess.run(['python3', '-B', str(wrapper)], cwd=repo, check=True)
        if git(repo, 'status', '--porcelain=v1'):
            raise ValueError(f'{repo}: bootstrap dirtied source tree')
    return environment(work)


def environment(work):
    pack = work / PACK
    local = work / 'inputs'
    env = {k: v for k, v in os.environ.items() if not k.startswith(('BC_RELEASE_', 'BC_TEST_', 'BC_PACK_', 'GC_PT_'))}
    env.update(GC_PT_QUEUE='1', TMPDIR=str(Path.home() / '.tmp'), BC_PACK_TEST_ROOT=str(pack), GC_PT_RELEASE_ROOT=str(pack),
               BC_PACKAGE_ARTIFACT_CACHE=str(work / '.cache/bc/packwiz-downloads'),
               BC_PACKAGE_SERVER_CACHE=str(local), BC_PACKAGE_FORGE_INSTALLER=str(local / 'installer'),
               BC_RELEASE_COMPILE_FIXTURE_DIR=str(local / 'fixtures'), GC_PT_MAVEN=str(local / 'maven'),
               GC_PT_GRADLE_INIT=str(pack / 'gradle/pt-inputs.gradle'))
    return env
