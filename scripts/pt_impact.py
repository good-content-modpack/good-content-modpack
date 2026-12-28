"""Conservative suite inputs. Ignore only positively recognized, reviewed non-behavioural data."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from pt_inputs import key
from pt_plan import PACK

SOAKS = ('overworld-tele-soak', 'tele-soak')
LANG = re.compile(r'assets/[a-z0-9_.-]+/lang/[a-z0-9_]+\.json')


def harness_keys(pack, head):
    # Git objects rather than a mutable worktree. Any unclassified harness file invalidates all.
    lines = subprocess.check_output(['git', '-C', str(pack), 'ls-tree', '-rz', head]).split(b'\0')
    common, heat = {}, {}
    for line in filter(None, lines):
        record, path = line.decode().split('\t', 1)
        if path.startswith(('docs/', 'src/test/')):
            continue
        if path.startswith('test-support/forge/src/heatFixture/'):
            heat[path] = record
        else:
            common[path] = record
    return {'common': key(common), 'industrial-heat': key(heat)}


def jar_domains(artifact):
    # Keep all bytecode, mixin config, dependencies and unknown resources. Only the
    # injected identity and validated JSON string dictionaries are separately classified.
    members = {}
    with zipfile.ZipFile(artifact) as jar:
        if len(set(jar.namelist())) != len(jar.infolist()):
            raise ValueError('ambiguous mod entries')
        for entry in jar.infolist():
            name = entry.filename
            if name == 'META-INF/better-content-source.properties':
                continue
            if LANG.fullmatch(name):
                try:
                    dictionary = json.loads(jar.read(entry))
                    if isinstance(dictionary, dict) and all(isinstance(v, str) for v in dictionary.values()):
                        continue
                except (UnicodeError, ValueError):
                    pass
            with jar.open(entry) as stream:
                members[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return key(members)


def gameplay_key(item, graph):
    inventory = json.loads((Path(item['evidence']) / 'archive-members.json').read_text())
    if inventory['candidates'] != item['pair'] or inventory['schema'] != 'bc.archive_members.v1':
        raise ValueError('unbound gameplay inventory')
    jars = {}
    for name, mod in graph.items():
        component = item['components'][name]
        jars[mod['artifact']] = (component['sha256'], jar_domains(component['artifact']))
    with zipfile.ZipFile(item['pair']['client']) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        del manifest['version']
    members = {}
    for member in inventory['members']:
        side, path = member['side'], member['path']
        prefix = 'overrides/mods/' if side == 'client' else 'good-content-server/mods/'
        digest = member['sha256']
        if path.startswith(prefix) and path[len(prefix):] in jars:
            expected, projected = jars[path[len(prefix):]]
            if digest != expected:
                raise ValueError(f'wrong embedded mod {path}')
            digest = projected
        elif side == 'client' and path == 'manifest.json':
            digest = key(manifest)
        members[side + ':' + path] = digest
    return key(members)


def runtime_inputs(name, inputs, item, harness, gameplay, policy):
    # Smoke always retains the exact pair. Heat fixture changes never affect another
    # suite. Source-only test edits cannot affect an already packaged distribution.
    result = dict(inputs, harness=[harness['common'], harness.get(name)])
    result.pop('dependencies')
    if name in SOAKS and policy.get('reviewed_language_only') is True:
        result['distribution'] = {'gameplay': gameplay}
    return result
