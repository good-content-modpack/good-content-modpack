#!/usr/bin/env python3
"""Materialize an exported client without consulting live pack content or running a packager."""
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile
import time
import urllib.request
import zipfile


def relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(p in ("..", ".") for p in path.parts) or "\\" in name:
        raise ValueError(f"unsafe archive/artifact path: {name!r}")
    return path


def digest(path, algorithm):
    value = hashlib.new(algorithm)
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def copy_verified(cached, target, algorithm, expected_hash):
    # Hash the exact bytes being copied instead of reading every cache hit twice.
    # No client may launch until all pins have passed. Never modify a prior target.
    if not cached.is_file():
        return False
    value = hashlib.new(algorithm)
    with cached.open('rb') as source, target.open('xb') as output:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            value.update(block)
            output.write(block)
    if value.hexdigest() == expected_hash:
        return True
    target.unlink()
    return False


def client_artifact_plan(manifest, lock):
    if lock.get("schema") != "bc.client_artifacts.v1":
        raise ValueError("client artifact lock schema is unsupported")

    def identity(row, project, file):
        pair = (row.get(project), row.get(file))
        if any(type(number) is not int or number <= 0 for number in pair):
            raise ValueError("client artifact requires a positive exported project/file identity")
        return pair

    exported = {}
    for row in manifest.get("files", []):
        pair = identity(row, "projectID", "fileID")
        required = row.get("required", True)
        if type(required) is not bool or pair in exported:
            raise ValueError("duplicate or invalid exported client file ID")
        exported[pair] = required

    seen = set()
    paths = set()
    plan = []
    for item in lock["artifacts"]:
        pair = identity(item, "project_id", "file_id")
        if pair not in exported or pair in seen:
            raise ValueError(f"unexpected or duplicate locked client file ID: {pair}")
        seen.add(pair)
        target = relative(item["path"])
        if len(target.parts) != 2 or target.parts[0] not in {"mods", "resourcepacks", "shaderpacks", "tacz"}:
            raise ValueError(f"unsupported client artifact destination: {target}")
        key = str(target).casefold()
        if key in paths:
            raise ValueError(f"duplicate client artifact destination: {target}")
        paths.add(key)
        algorithm = item["hash_format"].replace("-", "").lower()
        expected_hash = item["hash"].lower()
        size = hashlib.new(algorithm).digest_size
        if size <= 0 or len(expected_hash) != size * 2 or any(c not in "0123456789abcdef" for c in expected_hash):
            raise ValueError("invalid artifact digest")
        if not item["url"].startswith("https://"):
            raise ValueError("artifacts must use pinned HTTPS URLs")
        plan.append((target, algorithm, expected_hash, item["url"]))

    missing = {key for key, is_required in exported.items() if is_required and key not in seen}
    if missing:
        raise ValueError(f"client artifact lock is missing exported file IDs: {missing}")
    return plan


def materialize(archive, destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"client fixture must be new: {destination}")
    with zipfile.ZipFile(archive) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        lock = json.loads(bundle.read("good-content-artifacts.json"))
        plan = client_artifact_plan(manifest, lock)
        prefix = str(relative(manifest.get("overrides", "overrides"))) + "/"
        locked_paths = {str(path).casefold() for path, *_ in plan}
        overrides = []
        for entry in bundle.infolist():
            relative(entry.filename.rstrip("/"))
            if not entry.filename.startswith(prefix) or entry.is_dir():
                continue
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"symlink in client archive: {entry.filename}")
            override = relative(entry.filename[len(prefix):])
            if str(override).casefold() in locked_paths:
                raise ValueError(f"client override conflicts with locked artifact: {override}")
            overrides.append((entry, override))
        destination.mkdir(parents=True)
        for entry, override in overrides:
            target = destination.joinpath(*override.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(entry) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
    # The launcher consumes only the manifest from this exact ZIP.
    (destination.parent / "client-manifest.json").write_text(json.dumps(manifest))
    cache = Path(os.environ.get("BC_SESSION_ARTIFACT_CACHE", Path.home() / ".cache/bc/session-artifacts"))
    for path, algorithm, expected_hash, url in plan:
        target = destination.joinpath(*path.parts)
        cached = cache / algorithm / expected_hash
        cached.parent.mkdir(parents=True, exist_ok=True)
        with cached.with_suffix(".lock").open("a+b") as lock_file:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not copy_verified(cached, target, algorithm, expected_hash):
                for attempt in range(3):
                    descriptor, temporary = tempfile.mkstemp(dir=cached.parent, prefix="download-")
                    os.close(descriptor)
                    temporary = Path(temporary)
                    try:
                        request = urllib.request.Request(url, headers={"User-Agent": "good-content-session/1.0"})
                        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                            shutil.copyfileobj(response, output)
                        if digest(temporary, algorithm) != expected_hash:
                            raise ValueError(f"artifact hash mismatch: {path}")
                        temporary.replace(cached)
                        break
                    except OSError:
                        if attempt == 2:
                            raise
                        time.sleep(2 ** attempt)
                    finally:
                        temporary.unlink(missing_ok=True)
                if not copy_verified(cached, target, algorithm, expected_hash):
                    raise ValueError(f"client artifact changed during copy: {path}")
        print(f"resolved {path}", flush=True)
    print(f"materialized {len(plan)} locked client artifacts", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: materialize_client.py CLIENT_ZIP NEW_DIRECTORY")
    materialize(Path(sys.argv[1]), Path(sys.argv[2]))
