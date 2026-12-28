"""Reconstruct a verified PT server ZIP from local authorized inputs. No downloads or EULA changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

PREFIX = 'good-content-server/'
TEXT = {'SERVER_README.txt', 'run.sh', 'run-forge.sh', 'lineage-world-succession-and-inheritance-server.sh',
        'world-axioms.py', 'user_jvm_args.txt', 'server.properties', 'config/c2me.toml', 'config/fml.toml',
        'config/insanelib.toml', 'config/malum-common.toml', 'config/quark-common.toml',
        'config/sophisticatedcore-common.toml'}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def safe(name):
    if not name.startswith(PREFIX) or '\\' in name or '..' in PurePosixPath(name).parts or '//' in name:
        raise ValueError(f'invalid member: {name}')
    return name[len(PREFIX):]


def write(zip_file, name, data, permissions=0o100644 << 16, system=3):
    entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
    entry.external_attr = permissions
    entry.create_system = system
    entry.compress_type = zipfile.ZIP_STORED if name.endswith('/') else zipfile.ZIP_DEFLATED
    with zip_file.open(entry, 'w') as stream:
        stream.write(data)


def recipe(client, server, output):
    manifest = {'schema': 'gc.server-kit.v1', 'client': digest(client), 'server': digest(server), 'files': []}
    with zipfile.ZipFile(server) as src, zipfile.ZipFile(client) as overrides, zipfile.ZipFile(output, 'x') as kit:
        write(kit, 'install.py', Path(__file__).read_bytes())
        for entry in src.infolist():
            relative = safe(entry.filename)
            data = src.read(entry)
            if entry.is_dir() or (relative == 'mods/.codex' and not data):
                source = 'empty'
            elif relative == 'eula.txt' and data == b'eula=false\n':
                source = 'eula-not-accepted'
            elif relative.startswith('libraries/'):
                source = 'forge'
            elif 'overrides/' + relative in overrides.NameToInfo and overrides.read('overrides/' + relative) == data:
                source = 'client'
            elif relative in TEXT or relative.endswith('.pw.toml'):
                data.decode('utf-8')
                source = 'kit'
                write(kit, 'inputs/' + relative, data)
            elif relative.split('/')[0] in ('mods', 'tacz', 'resourcepacks', 'shaderpacks'):
                source = 'downloads'
            else:
                raise ValueError(f'unreviewed server file: {relative}')
            manifest['files'].append([entry.filename, entry.external_attr, entry.create_system,
                                      hashlib.sha256(data).hexdigest(), source])
        write(kit, 'manifest.json', json.dumps(manifest, sort_keys=True).encode())


def install(kit, client, forge, downloads, output):
    with zipfile.ZipFile(kit) as bundle, zipfile.ZipFile(client) as overrides:
        manifest = json.loads(bundle.read('manifest.json'))
        if manifest['schema'] != 'gc.server-kit.v1' or digest(client) != manifest['client']:
            raise ValueError('wrong client or manifest')
        with tempfile.TemporaryDirectory(dir=output.parent) as work:
            new = Path(work) / 'server.zip'
            with zipfile.ZipFile(new, 'x') as target:
                for name, mode, system, expected, source in manifest['files']:
                    relative = safe(name)
                    if source == 'client':
                        data = overrides.read('overrides/' + relative)
                    elif source == 'kit':
                        data = bundle.read('inputs/' + relative)
                    elif source == 'eula-not-accepted':
                        data = b'eula=false\n'
                    elif source == 'empty':
                        data = b''
                    elif source in ('forge', 'downloads'):
                        root = (forge if source == 'forge' else downloads).resolve()
                        path = (root / relative).resolve()
                        if not path.is_relative_to(root):
                            raise ValueError('unsafe external input')
                        data = path.read_bytes()
                    else:
                        raise ValueError('unknown file origin')
                    if hashlib.sha256(data).hexdigest() != expected:
                        raise ValueError(f'wrong input bytes for {relative}')
                    write(target, name, data, mode, system)
            if digest(new) != manifest['server']:
                raise ValueError('server bytes differ; verify Python and zlib versions')
            os.link(new, output)  # Never replace an existing installation.


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('kit', 'client', 'forge', 'downloads', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    options = parser.parse_args()
    install(**vars(options))
    print('Verified', options.output)
