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
            if any(root.glob('**/*.json')) and not secret.exists():
                raise ValueError('missing local receipt key; restore state from backup')
            try:
                store(secret, secrets.token_hex(32))
            except FileExistsError:
                # Another independent owner may have initialized this store first.
                # store() links the complete file atomically; validate the winner below.
                if not secret.is_file():
                    raise
        if secret.is_symlink() or secret.stat().st_mode & 0o077:
            raise ValueError('receipt key must be private')
        self.secret = bytes.fromhex(json.loads(secret.read_text()))

    def sign(self, relative, value):
        return hmac.digest(self.secret, key([str(relative), value]).encode(), 'sha256').hex()

    def put(self, relative, value):
        store(self.root / relative, {'data': value, 'mac': self.sign(relative, value)})
        if Path(relative).parent == Path('packages'):
            self.seal(value)

    def seal(self, item):
        # A chain alone cannot distinguish loss of its tail from a shorter history.
        name = f"consumed/{item['serial']:08}.json"
        if not (self.root / name).exists():
            self.put(name, key(item))
        elif self.get(name) != key(item):
            raise ValueError('packaged serial conflicts with consumption record')

    def get(self, relative):
        doc = json.loads((self.root / relative).read_text())
        if not hmac.compare_digest(doc['mac'], self.sign(relative, doc['data'])):
            raise ValueError(f'changed record: {relative}')
        return doc['data']

    def history(self):
        prior = None
        files = sorted((self.root / 'packages').glob('*.json'))
        seals = {p.name for p in (self.root / 'consumed').glob('*.json')}
        if seals.difference(p.name for p in files):
            raise ValueError('missing consumed package; restore the ledger from backup')
        for i, file in enumerate(files, 1):
            item = self.get(file.relative_to(self.root))
            if file.name != f'{i:08}.json' or item['serial'] != i or item['previous'] != prior:
                raise ValueError('incomplete package ledger; restore missing records')
            prior = key(item)
            if file.name in seals:
                if self.get(Path('consumed') / file.name) != prior:
                    raise ValueError('packaged serial conflicts with consumption record')
            elif not (i == len(files) and (self.root / 'pending.json').is_file()
                      and self.get('pending.json')['work'] == item['work']):
                raise ValueError('missing consumption record; restore the ledger from backup')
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
