#!/usr/bin/env python3
"""Admit only digest-pinned tools and an exact existing runtime ZIP pair to CI."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit


MANIFEST_LIMIT = 65536


def digest(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9]{64}', value):
        raise ValueError('expected a lowercase SHA-256 digest')
    return value


def checked_bytes(path, expected, purpose):
    digest(expected)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(f'{purpose}: SHA-256 mismatch')


def https(value):
    if not isinstance(value, str) or not value.isascii() or re.search(r'[\x00-\x20\x7f\\]', value):
        raise ValueError('expected an HTTPS URL without credentials or fragments')
    url = urlsplit(value)
    if url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None or url.fragment:
        raise ValueError('expected an HTTPS URL without credentials or fragments')
    return value


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate release manifest key')
        result[key] = value
    return result


def parse_manifest(raw):
    if len(raw) > MANIFEST_LIMIT:
        raise ValueError('release manifest is too large')
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict) or set(value) != {'schema', 'release_id', 'client', 'server'}:
        raise ValueError('release manifest does not describe one client/server pair')
    if value['schema'] != 'bc.ci_runtime_pair.v1' or not isinstance(value['release_id'], str) or not re.fullmatch(
            r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', value['release_id']):
        raise ValueError('invalid CI release manifest identity')
    for side in ('client', 'server'):
        row = value[side]
        if not isinstance(row, dict) or set(row) != {'url', 'sha256'}:
            raise ValueError('invalid client/server manifest member')
        https(row['url'])
        digest(row['sha256'])
    if any(value['client'][key] == value['server'][key] for key in ('url', 'sha256')):
        raise ValueError('client and server must be distinct artifacts')
    return value


def download(url, destination, *, manifest=False):
    options = ['--max-filesize', str(MANIFEST_LIMIT)] if manifest else []
    try:
        subprocess.run(['curl', '-q', '--fail', '--silent', '--show-error', '--location', '--globoff',
                        '--proto', '=https', '--proto-redir', '=https', '--retry', '3',
                        '--max-time', '60' if manifest else '1200', *options, '--output', str(destination),
                        '--', https(url)], check=True)
    except subprocess.CalledProcessError:
        raise ValueError('HTTPS download failed') from None


def admit_pair(manifest_url, manifest_sha256, output, fetch=download):
    https(manifest_url)
    digest(manifest_sha256)
    if output.exists() or output.is_symlink():
        raise ValueError('CI candidate output already exists')
    with tempfile.TemporaryDirectory(prefix='.runtime-inputs-', dir=output.parent) as temporary:
        downloaded = Path(temporary)
        raw_manifest = downloaded / 'manifest.json'
        fetch(manifest_url, raw_manifest, manifest=True)
        checked_bytes(raw_manifest, manifest_sha256, 'trusted release manifest')
        with raw_manifest.open('rb') as stream:
            manifest = parse_manifest(stream.read(MANIFEST_LIMIT + 1))
        candidate = downloaded / 'candidate'
        candidate.mkdir()
        receipt = {'manifest_sha256': manifest_sha256, 'release_id': manifest['release_id']}
        for side in ('client', 'server'):
            archive = candidate / f'{side}.zip'
            fetch(manifest[side]['url'], archive)
            checked_bytes(archive, manifest[side]['sha256'], side + ' runtime ZIP')
            receipt[side + '_sha256'] = manifest[side]['sha256']
        # Do not retain artifact URLs (which may contain signed query parameters).
        (candidate / 'verified-pair.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
        candidate.rename(output)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    verify = commands.add_parser('sha256')
    verify.add_argument('digest')
    verify.add_argument('file', type=Path)
    pair = commands.add_parser('runtime-pair')
    pair.add_argument('manifest_url')
    pair.add_argument('manifest_sha256')
    pair.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        if args.operation == 'sha256':
            checked_bytes(args.file, args.digest, 'CI tool archive')
        else:
            print(json.dumps(admit_pair(args.manifest_url, args.manifest_sha256, args.output)))
    except (OSError, ValueError) as exc:
        print(f'CI inputs rejected: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
