"""Normalize distribution ZIP headers, preserving member content and Unix permissions."""
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile


def normalize(path):
    out = path.with_suffix('.normalizing')
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(out, 'x') as target:
        if len(set(source.namelist())) != len(source.infolist()):
            raise ValueError(f'duplicate archive member in {path}')
        for old in sorted(source.infolist(), key=lambda entry: entry.filename):
            entry = zipfile.ZipInfo(old.filename, (2000, 1, 1, 0, 0, 0))
            entry.external_attr = old.external_attr
            entry.create_system = old.create_system
            entry.compress_type = zipfile.ZIP_STORED if old.is_dir() else zipfile.ZIP_DEFLATED
            # Packwiz exports map iteration order into both top-level client lists.
            # Preserve every entry, including duplicates; never sort gameplay arrays.
            if old.filename == 'manifest.json':
                doc = json.loads(source.read(old))
                doc['files'].sort(key=lambda f: (f['projectID'], f['fileID'], json.dumps(f, sort_keys=True)))
                target.writestr(entry, json.dumps(doc, sort_keys=True, indent=2) + '\n')
            elif old.filename == 'modlist.html':
                lines = source.read(old).splitlines()
                if (not lines or lines[0] != b'<ul>' or lines[-1] != b'</ul>' or
                        not all(s.startswith(b'<li>') and s.endswith(b'</li>') for s in lines[1:-1])):
                    raise ValueError('unknown Packwiz modlist format')
                target.writestr(entry, b'\r\n'.join([lines[0], *sorted(lines[1:-1]), lines[-1], b'']))
            else:
                entry.file_size = old.file_size
                with source.open(old) as src, target.open(entry, 'w') as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
    os.replace(out, path)


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        normalize(Path(arg))
