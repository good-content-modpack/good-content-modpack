"""Normalize distribution ZIP headers, preserving member content and Unix permissions."""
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
            entry.file_size = old.file_size
            with source.open(old) as src, target.open(entry, 'w') as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
    os.replace(out, path)


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        normalize(Path(arg))
