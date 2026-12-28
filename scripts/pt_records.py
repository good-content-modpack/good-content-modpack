"""Local immutable PT records. Serialized by the release lock; never use Git tags as a counter."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import tempfile

from pt_inputs import key
from pt_snapshot import jar_hash


def store(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(stream.name, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        os.unlink(stream.name)


class Records:
    def __init__(self, root):
        self.root = root
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        secret = root / '.receipt-key'
        if not secret.exists():
            if list(root.glob('**/*.json')):
                raise ValueError('missing local receipt key; restore state from backup')
            store(secret, secrets.token_hex(32))
        if secret.is_symlink() or secret.stat().st_mode & 0o077:
            raise ValueError('receipt key must be private')
        self.secret = bytes.fromhex(json.loads(secret.read_text()))

    def sign(self, relative, value):
        return hmac.digest(self.secret, key([str(relative), value]).encode(), 'sha256').hex()

    def put(self, relative, value):
        store(self.root / relative, {'data': value, 'mac': self.sign(relative, value)})

    def get(self, relative):
        doc = json.loads((self.root / relative).read_text())
        if not hmac.compare_digest(doc['mac'], self.sign(relative, doc['data'])):
            raise ValueError(f'changed record: {relative}')
        return doc['data']

    def history(self):
        prior = None
        for i, file in enumerate(sorted((self.root / 'packages').glob('*.json')), 1):
            item = self.get(file.relative_to(self.root))
            if item['serial'] != i or item['previous'] != prior:
                raise ValueError('incomplete package ledger; restore missing records')
            prior = key(item)
            yield item

    def receipt(self, name, fingerprint):
        # Never search past a newer failure/interruption to find an older green run.
        for directory in sorted((self.root / 'attempts').glob('*'), reverse=True):
            location = directory / name
            if not location.exists():
                continue
            start, result = location / 'start.json', location / 'result.json'
            if not start.is_file() or not result.is_file():
                return None
            started = self.get(start.relative_to(self.root))
            item = self.get(result.relative_to(self.root))
            if (item['attempt'] != directory.name or key(started.get('inputs')) != fingerprint or
                    item['fingerprint'] != fingerprint or item['status'] != 'passed'):
                return None
            if not item['proofs'] or not all(Path(p).is_file() and jar_hash(Path(p)) == sha
                                             for p, sha in item['proofs'].items()):
                return None
            return item
        return None
