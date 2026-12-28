#!/usr/bin/env python3
"""Rehydrate hash-pinned native archives for Minecraft-free source inspection only."""
import hashlib
import os
from pathlib import Path
import tempfile
import tomllib
import urllib.parse
import urllib.request


# Keep this inventory explicit. Runtime/release provider qualification has its
# own inputs and is not implied by preparing these offline source-test archives.
SOURCE_TEST_PINS = {'mellarium': ('mods', 'complicated-bees.pw.toml')}


def artifact_cache():
    return Path(os.getenv('BC_PACKAGE_ARTIFACT_CACHE', Path.home() / '.cache/bc/packwiz-downloads')).expanduser()


def source_pin(root, consumer):
    domain, descriptor = SOURCE_TEST_PINS[consumer]
    with (root / domain / descriptor).open('rb') as metadata:
        return domain, tomllib.load(metadata)


def pin_target(pin, cache):
    name = pin['filename']
    if Path(name).name != name or name in {'.', '..'} or '/' in name or '\\' in name:
        raise ValueError('unsafe pinned filename')
    for parent in (cache, *cache.parents):
        if parent.is_symlink():
            raise ValueError('symbolic-link cache ancestor')
    target = cache / name
    if target.is_symlink():
        raise ValueError('symbolic-link cache target')
    return target


def matches_pin(path, download):
    algorithm = download['hash-format']
    if algorithm not in {'sha1', 'sha256', 'sha512'}:
        raise ValueError('unsupported pinned hash')
    if not path.is_file():
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest() == download['hash']


def cached_pin(pin, cache):
    target = pin_target(pin, cache)
    if not matches_pin(target, pin['download']):
        raise ValueError('missing or changed pinned native source-test archive: ' + str(target))
    return target


def ensure_pin(pin, cache, opener=urllib.request.urlopen):
    target = pin_target(pin, cache)
    name = target.name
    download = pin['download']
    if matches_pin(target, download):
        return target
    url = download.get('url')
    if not url:
        if download.get('mode') != 'metadata:curseforge':
            raise ValueError('missing pinned download URL')
        file_id = str(pin['update']['curseforge']['file-id'])
        url = f'https://edge.forgecdn.net/files/{file_id[:-3]}/{int(file_id[-3:])}/{urllib.parse.quote(name)}'
    if urllib.parse.urlsplit(url).scheme != 'https':
        raise ValueError('native dependency URL must use HTTPS')
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, prefix='.download-', delete=False) as temp:
        temporary = Path(temp.name)
        try:
            with opener(url, timeout=120) as response:
                while chunk := response.read(1024 * 1024):
                    temp.write(chunk)
            temp.flush()
            if not matches_pin(temporary, download):
                raise ValueError('pinned native JAR checksum mismatch: ' + name)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return target


def required_inputs(root):
    if not SOURCE_TEST_PINS:
        raise ValueError('no native source-test inputs configured')
    return [source_pin(root, consumer) for consumer in sorted(SOURCE_TEST_PINS)]


def main():
    root = Path(__file__).resolve().parents[1]
    inputs = required_inputs(root)
    for domain, pin in inputs:
        ensure_pin(pin, artifact_cache() / domain)
    print(f'Prepared {len(inputs)} hash-pinned native archives for source inspection; no refresh/deployment/runtime launch.')


if __name__ == '__main__':
    main()
