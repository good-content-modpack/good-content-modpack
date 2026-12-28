"""Packwiz input admission and verified artifact materialization, without packaging."""
import argparse
from dataclasses import dataclass
import fcntl
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import tomllib
import urllib.request
import zipfile


FOLDERS = ('mods', 'resourcepacks', 'shaderpacks', 'tacz')
SERVER_EXCLUSIONS = ('ambientsounds*', 'bettergrassify*', 'configured*', 'controlling*', 'embeddium*',
    'entityculling*', 'hold-my-items*', 'mouse-tweaks*', 'no-more-popups*', 'no-recipe-book*', 'oculus*',
    'presence-footsteps*', 'shoulder-surfing*', 'sound-physics*', 'the-one-probe*', 'true-darkness*', 'darkness*')
CONTENT = ('config', 'defaultconfigs', 'datapacks', 'defaultresources', 'globalresources', 'kubejs', 'mods',
           'resourcepacks', 'shaderpacks', 'tacz', 'trees', 'options.txt')
HASH_LENGTHS = {'sha1': 40, 'sha256': 64, 'sha512': 128}


@dataclass(frozen=True)
class Artifact:
    descriptor: Path
    folder: str
    filename: str
    url: str
    algorithm: str
    expected: str

    @property
    def relative(self):
        return Path(self.folder, self.filename)


def unlinked(path):
    path = path.absolute()
    if '..' in path.parts:
        raise ValueError('parent traversal is not supported: ' + str(path))
    for node in reversed((path, *path.parents)):
        if node.is_symlink():
            raise ValueError('symbolic link in managed input/output: ' + str(node))
        if node != path and node.exists() and not node.is_dir():
            raise ValueError('non-directory managed ancestor: ' + str(node))
    return path


def directory(path):
    path = unlinked(path)
    if path.exists() and not path.is_dir():
        raise ValueError('expected a directory: ' + str(path))
    return path


def regular(path):
    path = unlinked(path)
    if path.exists() and not path.is_file():
        raise ValueError('expected a regular file: ' + str(path))
    return path


def inspect_pack(root):
    root = directory(root)
    entries = []
    for folder in FOLDERS:
        for path in sorted(directory(root / folder).glob('*.pw.toml')):
            with regular(path).open('rb') as stream:
                data = tomllib.load(stream)
            name = data.get('filename')
            if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9()\[\]. _+@-]+', name) or name in ('.', '..'):
                raise ValueError(f'invalid artifact filename for {path}: {name!r}')
            if data.get('side', 'both') not in ('both', 'client', 'server'):
                raise ValueError(f'invalid side in {path}')
            entries.append((folder, path, name, data))
    classified = {path for _, path, _, _ in entries}
    # These exact pins are native fixture inputs, not pack distribution content.
    classified.update(root / 'test-support' / 'cave-encounters' / name
                      for name in ('cataclysm.pw.toml', 'lionfishapi.pw.toml'))
    ignored = {root / part for part in ('build', 'dist', 'generated', '.gradle', '.git')}
    unclassified = sorted(path for path in root.rglob('*.pw.toml')
                          if path not in classified and not ignored.intersection(path.parents))
    if unclassified:
        raise ValueError('unclassified Packwiz manifests: ' + ', '.join(map(str, unclassified)))
    return entries


def for_side(side, name, data):
    return data.get('side', 'both') in ('both', side) and not (side == 'server' and any(
        fnmatch.fnmatchcase(name.lower(), pattern) for pattern in SERVER_EXCLUSIONS))


def artifact_plan(entries, side):
    if side not in ('client', 'server'):
        raise ValueError('unsupported artifact side: ' + side)
    plan = []
    by_destination = {}
    for folder, path, name, data in entries:
        if not for_side(side, name, data):
            continue
        dest = (folder, name.casefold())
        if dest in by_destination:
            raise ValueError(f'conflicting artifact destination {folder}/{name}: {by_destination[dest]} and {path}')
        by_destination[dest] = path
        download = data.get('download')
        if not isinstance(download, dict):
            raise ValueError(f'missing download declaration: {path}')
        algorithm = download.get('hash-format')
        algorithm = algorithm.replace('-', '').lower() if isinstance(algorithm, str) else ''
        expected = download.get('hash')
        if algorithm not in HASH_LENGTHS or not isinstance(expected, str) or not re.fullmatch(
                rf'[a-fA-F0-9]{{{HASH_LENGTHS.get(algorithm, 0)}}}', expected):
            raise ValueError(f'manifest must declare a supported, exact digest: {path}')
        url = download.get('url')
        if not url and download.get('mode') == 'metadata:curseforge':
            cf = data.get('update', {}).get('curseforge', {})
            project, file = cf.get('project-id'), cf.get('file-id')
            if not (type(project) is int and project > 0 and type(file) is int and file > 0):
                raise ValueError(f'invalid CurseForge identity: {path}')
            url = f'https://www.curseforge.com/api/v1/mods/{project}/files/{file}/download'
        if not isinstance(url, str) or not url:
            raise ValueError(f'manifest has no resolvable download URL: {path}')
        plan.append(Artifact(path, folder, name, url, algorithm, expected.lower()))
    return plan


def file_digest(path, algorithm):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def download_artifact(url, destination):
    request = urllib.request.Request(url, headers={'User-Agent': 'good-content-packager/1.0'})
    with urllib.request.urlopen(request, timeout=120) as response, destination.open('wb') as output:
        shutil.copyfileobj(response, output, length=1024 * 1024)


def publish_verified(destination, row, produce):
    destination = regular(destination)
    descriptor, temporary = tempfile.mkstemp(prefix=f'.{destination.name}.', suffix='.tmp', dir=destination.parent)
    os.close(descriptor)
    temporary = Path(temporary)
    try:
        produce(temporary)
        actual = file_digest(temporary, row.algorithm)
        if actual != row.expected:
            raise ValueError(f'hash mismatch for {row.descriptor}: expected {row.expected}, got {actual}')
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def resolve_artifacts(root, target, side, cache_root, fetch=download_artifact):
    if side not in ('client', 'server'):
        raise ValueError('unsupported artifact side: ' + side)
    plan = artifact_plan(inspect_pack(root), side)
    target, cache_root = directory(target), directory(cache_root)
    paths = []
    for row in plan:
        destination, cache = regular(target / row.relative), regular(cache_root / row.relative)
        if destination == cache:
            raise ValueError(f'cache and install share a destination: {destination}')
        lock = regular(cache.with_name(f'.{cache.name}.lock'))
        paths.append((row, destination, cache, lock))
    hits = downloads = 0
    for row, destination, cache, lock in paths:
        cache.parent.mkdir(parents=True, exist_ok=True)
        destination.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, 'r+b') as ownership:
            if not stat.S_ISREG(os.fstat(ownership.fileno()).st_mode):
                raise ValueError(f'artifact lock is not a regular file: {lock}')
            fcntl.flock(ownership, fcntl.LOCK_EX)
            regular(cache)
            if cache.is_file() and file_digest(cache, row.algorithm) == row.expected:
                hits += 1
            else:
                publish_verified(cache, row, lambda path: fetch(row.url, path))
                downloads += 1
            # Do not release the basename lock or share the cache inode before
            # the independent verified install is atomically in place.
            publish_verified(destination, row, lambda path: shutil.copyfile(cache, path))
    return hits, downloads


def require_tree(path):
    path = unlinked(path)
    if path.exists() and not (path.is_file() or path.is_dir()):
        raise ValueError(f'unsupported pack tree entry: {path}')
    if path.is_dir():
        for folder, dirs, files in os.walk(path, followlinks=False):
            for name in dirs + files:
                entry = Path(folder, name)
                mode = entry.lstat().st_mode
                if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                    raise ValueError(f'unsupported pack tree entry: {entry}')


def copy_server_content(root, target):
    entries = inspect_pack(root)
    artifact_plan(entries, 'server')
    target = directory(target)
    if target.exists() and any(target.iterdir()):
        raise ValueError('server staging root must be empty')
    for name in CONTENT:
        require_tree(root / name)
    overlays = root / 'server-config/config-overrides'
    require_tree(overlays)
    excluded = {folder: set() for folder in FOLDERS}
    for folder, descriptor, name, data in entries:
        excluded[folder].add(name.casefold())  # resolved independently, on the intended side only
        if not for_side('server', name, data):
            excluded[folder].add(descriptor.name.casefold())
    target.mkdir(parents=True, exist_ok=True)
    for name in CONTENT:
        path = root / name
        if path.is_dir():
            def ignore(folder, names):
                if Path(folder) != path:
                    return []
                return [filename for filename in names if filename.casefold() in excluded.get(name, set()) or
                        (name == 'mods' and fnmatch.fnmatchcase(filename, 'first-person-particle-culling-*.jar'))]
            shutil.copytree(path, target / name, ignore=ignore)
        elif path.is_file():
            shutil.copy2(path, target / name)
    if overlays.is_dir():
        shutil.copytree(overlays, target / 'config', dirs_exist_ok=True)


def require_compatibility_provider(source, client, server):
    member = 'overrides/mods/' + source.name
    expected = file_digest(regular(source), 'sha256')
    if not server.is_file() or file_digest(regular(server), 'sha256') != expected:
        raise ValueError(f'server does not contain the reviewed compatibility provider: {source.name}')
    with zipfile.ZipFile(client) as archive:
        if archive.namelist().count(member) != 1:
            raise ValueError(f'client must contain the reviewed compatibility provider once: {member}')
        with archive.open(member) as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError(f'client compatibility provider bytes differ: {member}')


def check_no_test_support(mods):
    require_tree(mods)
    for artifact in mods.glob('*.jar'):
        with zipfile.ZipFile(artifact) as archive:
            if 'META-INF/bc-playtest-support.json' in archive.namelist():
                raise ValueError(f'nonshipping playtest support must not enter a distribution: {artifact}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'resolve', 'copy-server', 'check-tree', 'check-no-test-support', 'check-compatibility-provider'):
        cmd = commands.add_parser(name)
        if name == 'check-compatibility-provider':
            cmd.add_argument('source', type=Path)
            cmd.add_argument('client', type=Path)
            cmd.add_argument('server', type=Path)
            continue
        cmd.add_argument('root', type=Path)
        if name in ('resolve', 'copy-server'):
            cmd.add_argument('target', type=Path)
        if name in ('plan', 'resolve'):
            cmd.add_argument('side', choices=('client', 'server'))
        if name == 'resolve':
            cmd.add_argument('cache', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'plan':
            artifact_plan(inspect_pack(args.root), args.side)
        elif args.command == 'resolve':
            hits, downloads = resolve_artifacts(args.root, args.target, args.side, args.cache.expanduser())
            print(f'artifact cache: side={args.side} hits={hits} downloads={downloads}')
        elif args.command == 'copy-server':
            copy_server_content(args.root.absolute(), args.target)
        elif args.command == 'check-tree':
            require_tree(args.root)
        elif args.command == 'check-no-test-support':
            check_no_test_support(args.root)
        elif args.command == 'check-compatibility-provider':
            require_compatibility_provider(args.source, args.client, args.server)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f'pack artifact inputs rejected: {error}\n')


if __name__ == '__main__':
    main()
