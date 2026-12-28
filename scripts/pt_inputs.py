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
    if errors:
        raise ValueError('PT dependency preflight failed:\n' + '\n'.join(errors))
    return inputs, downloads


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
        if jar_hash(dest) != jar_hash(downloads / name):
            raise ValueError(f'changed during copy: {name}')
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
    env.update(TMPDIR=str(Path.home() / '.tmp'), BC_PACK_TEST_ROOT=str(pack), GC_PT_RELEASE_ROOT=str(pack),
               BC_PACKAGE_ARTIFACT_CACHE=str(work / '.cache/bc/packwiz-downloads'),
               BC_PACKAGE_SERVER_CACHE=str(local), BC_PACKAGE_FORGE_INSTALLER=str(local / 'installer'),
               BC_RELEASE_COMPILE_FIXTURE_DIR=str(local / 'fixtures'), GC_PT_MAVEN=str(local / 'maven'),
               GC_PT_GRADLE_INIT=str(pack / 'gradle/pt-inputs.gradle'))
    return env
