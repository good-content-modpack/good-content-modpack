"""Publish only exact, reviewed PT assets. No visibility changes, force pushes or asset replacement."""
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import shutil
import zipfile

from pt_candidate import manifest, validate_files
from pt_checks import suites
from pt_inputs import key
from pt_plan import PACK, git
from pt_records import store
from pt_snapshot import jar_hash


SECRET = re.compile(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}')
FORBIDDEN = {'world', 'saves', 'playerdata', 'level.dat', 'session.lock', 'logs', 'crash-reports',
             'usercache.json', 'ops.json', 'whitelist.json', 'servers.dat', '.git', '.env', 'eula.txt',
             'launcher_accounts.json', 'bc-playtest-support.json'}


def scan(file, depth=0):
    if depth > 5:
        raise ValueError('excessive archive nesting')
    with zipfile.ZipFile(file) as archive:
        seen = set()
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename.lower().replace('\\', '/'))
            denied = FORBIDDEN.intersection(path.parts)
            # Village Walls and Lineage have a Java package named world. Never
            # extend this exception to save data or to arbitrary resources.
            java = path.parts[:2] == ('com', 'goodcontent') and path.suffix == '.class'
            if path.parts[:2] == ('com', 'goodcontent') and (entry.is_dir() or java):
                denied.discard('world')
            if (path.is_absolute() or '..' in path.parts or denied or path in seen
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError(f'prohibited release entry: {path}')
            seen.add(path)
            nested = path.suffix in ('.jar', '.zip')
            if nested and entry.file_size > 256 * 1024 * 1024:
                raise ValueError(f'oversized nested archive: {path}')
            with archive.open(entry) as stream:
                previous = b''
                payload = io.BytesIO() if nested else None
                while data := stream.read(1024 * 1024):
                    if java and not previous and not data.startswith(b'\xca\xfe\xba\xbe'):
                        raise ValueError(f'invalid class: {path}')
                    if SECRET.search(previous + data):
                        raise ValueError(f'possible secret in {path}')
                    if nested:
                        payload.write(data)
                    previous = data[-256:]
                if nested:
                    scan(payload, depth + 1)


def gate(records, item, summary, policy):
    if policy['mode'] != 'validated' or policy['publication'] is not True:
        raise ValueError('publication disabled')
    if (summary['status'] != 'qualified' or summary['failures'] or summary['identity'] != key(item)
            or summary['policy'] != key(policy) or summary != records.get(f"attempts/{summary['attempt']}/summary.json")):
        raise ValueError('missing authenticated qualification')
    validate_files(item)
    expected = suites(manifest(Path(item['work']) / PACK), policy)
    if set(summary['results']) != set(expected):
        raise ValueError('incomplete qualification')
    for name, result in summary['results'].items():
        receipt = records.receipt(name, result['fingerprint'])
        if not receipt or receipt['attempt'] != result['attempt']:
            raise ValueError(f'unverified or superseded evidence: {name}')


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def send(repo, head, tag, title, notes, assets):
    # Listing by tag through the authenticated releases API includes draft retries.
    releases = gh('api', '--paginate', f'repos/{repo}/releases?per_page=100', '--jq',
                  f'.[] | select(.tag_name=="{tag}") | .id').splitlines()
    if len(releases) > 1:
        raise ValueError('ambiguous matching GitHub releases')
    if not releases:
        gh('release', 'create', tag, '--repo', repo, '--verify-tag', '--draft', '--prerelease',
           '--title', title, '--notes-file', str(notes))
    def view():
        data = json.loads(gh('release', 'view', tag, '--repo', repo, '--json', 'assets,isDraft,isPrerelease,name,body'))
        if not data['isPrerelease'] or data['name'] != title or data['body'].strip() != notes.read_text().strip():
            raise ValueError('existing release metadata differs')
        remote = {asset['name']: asset['digest'] for asset in data['assets']}
        local = {file.name: 'sha256:' + jar_hash(file) for file in assets}
        if len(remote) != len(data['assets']) or len(local) != len(assets) or not remote.items() <= local.items():
            raise ValueError('unexpected or mismatched remote asset')
        return data['isDraft'], set(local) - set(remote)
    draft, missing = view()
    if missing and not draft:
        raise ValueError('refusing to modify a public release')
    for file in assets:
        if file.name in missing:
            gh('release', 'upload', tag, str(file), '--repo', repo)
    if view()[1]:
        raise ValueError('missing uploads')
    if draft:
        gh('release', 'edit', tag, '--repo', repo, '--draft=false', '--prerelease')
    if view() != (False, set()) or gh('api', f'repos/{repo}/git/ref/tags/{tag}', '--jq', '.object.sha') != head:
        raise ValueError('post-publication verification failed')


def tested_kit(summary, pair):
    receipt = summary['results']['server-kit']
    matches = [(Path(p), sha) for p, sha in receipt['proofs'].items() if Path(p).name == 'server-kit.zip']
    if receipt['status'] not in ('passed', 'inherited') or len(matches) != 1:
        raise ValueError('missing tested server kit')
    path, digest = matches[0]
    if jar_hash(path) != digest:
        raise ValueError('tested server kit changed')
    with zipfile.ZipFile(path) as bundle:
        index = json.loads(bundle.read('manifest.json'))
        if index['schema'] != 'gc.server-kit.v1' or any(index[s] != pair[s + '_sha256'] for s in ('client', 'server')):
            raise ValueError('tested server kit belongs to a different candidate')
    return path


def changes_for(records, history, name):
    changes = {}
    for previous in reversed(history):
        component = previous['components'][name]
        published = f"published/{name}/pt-{component['version']}.json"
        if (records.root / published).exists():
            records.get(published)  # Never truncate the changelog at an unauthenticated marker.
            break
        for change in component['changes']:
            changes.setdefault(change['commit'], change)
    return list(changes.values())


def review_inventory(records, history):
    """Read-only inputs for the rights reviewer. Never create or infer approval."""
    item = history[-1]
    validate_files(item)
    pair = item['pair']
    kit = None
    for path in sorted((records.root / 'attempts').glob('*/server-kit/result.json'), reverse=True):
        result = records.get(path.relative_to(records.root))
        if result['serial'] != item['serial']:
            continue
        if result['status'] == 'passed' and records.receipt('server-kit', result['fingerprint']) == result:
            kit = tested_kit({'results': {'server-kit': result}}, pair)
        break
    components = {}
    for name, row in item['components'].items():
        tag = 'pt-' + row['version']
        source = Path(item['work']) / (PACK if name == PACK else 'mod_source/' + name)
        head = row.get('compiled_commit', row['commit'])
        texts = git(source, 'ls-tree', '--name-only', head).splitlines()
        changes = changes_for(records, history, name)
        assets = ({'client.zip': pair['client_sha256'], 'server-kit.zip': jar_hash(kit) if kit else None}
                  if name == PACK else {Path(row['artifact']).name: row['sha256']})
        components[name] = {'tag': tag, 'source_commit': head, 'origin': row['origin'],
                            'upstream': row.get('upstream'), 'forge_version': row.get('forge_version'),
                            'declared_license': row.get('declared_license'), 'notices': row.get('notices', []),
                            'source_notices': [t for t in texts if re.match(r'(?i)(license|copying|notice)', t)],
                            'assets': assets, 'changelog': changes, 'changelog_digest': key(changes),
                            'needs_migration_notes': any(c['impact'] == 'breaking' for c in changes),
                            'rights_record': f'rights/{name}/{tag}.json'}
    return {'schema': 'gc.pt.review.v1', 'serial': item['serial'], 'components': components}


def reviewed_notes(review, changes):
    if review.get('changelog_digest') != key(changes):
        raise ValueError('unreviewed changelog')
    migration = review.get('migration', '').strip()
    if any(c['impact'] == 'breaking' for c in changes) and not migration:
        raise ValueError('breaking change without reviewed migration notes')
    lines = [f"- {c['impact']}: {c['subject']} ({c['commit'][:12]})" for c in changes]
    if migration:
        lines.extend(['', '## Compatibility and migration', '', migration])
    return '\n'.join(lines)


def publish(records, item, summary, policy):
    gate(records, item, summary, policy)
    history = list(records.history())
    jobs = []
    for name in sorted(item['components'], key=lambda n: (n == PACK, n)):
        row = item['components'][name]
        tag = 'pt-' + row['version']
        receipt = f'published/{name}/{tag}.json'
        if (records.root / receipt).exists():
            old = records.get(receipt)
            if old['sha256'] != row.get('sha256', item['pair']['client_sha256']):
                raise ValueError('published version is immutable')
            continue
        repo = f'good-content-modpack/{name}'
        source = Path(item['work']) / (PACK if name == PACK else 'mod_source/' + name)
        head = row.get('compiled_commit', row['commit'])
        # Exact-asset approvals cannot be part of the commit whose SHA they bind.
        review = records.get(f'rights/{name}/{tag}.json')
        if not review.get('license') or not review.get('notices') or review.get('source_reviewed') is not True:
            raise ValueError(f'{name}: missing rights, attribution or corresponding-source review')
        folder = records.root / 'publication' / summary['attempt'] / name
        folder.mkdir(parents=True)
        if name == PACK:
            # Never publish the complete Forge server or regenerate an installer at upload time.
            files = {'client.zip': Path(item['pair']['client']), 'server-kit.zip': tested_kit(summary, item['pair'])}
        else:
            file = Path(row['artifact'])
            files = {file.name: file}
        hashes = {alias: jar_hash(f) for alias, f in files.items()}
        if hashes != review.get('approved_assets') or review.get('source_commit') != head:
            raise ValueError(f'{name}: unreviewed assets or source')
        assets = []
        for alias, file in files.items():
            scan(file)
            target = folder / alias
            if file != target:
                shutil.copy2(file, target)
            if jar_hash(target) != hashes[alias]:
                raise ValueError('publication copy changed')
            assets.append(target)
        title = f'{name} PT {row["version"]}'
        notes = folder / 'CHANGELOG.md'
        changes = changes_for(records, history, name)
        notes.write_text(f'# {title}\n\nSource: https://github.com/{repo}/tree/{head}\n\n'
                         + review['license'] + '\n\n' + review['notices'] + '\n\n' + reviewed_notes(review, changes))
        public = {k: {f: v for f, v in c.items() if f in ('commit', 'version', 'compiled_commit', 'upstream', 'sha256',
                                                                          'forge_version', 'declared_license', 'notices')}
                  for k, c in item['components'].items()}
        store(folder / 'provenance.json', {'components': public, 'assets': hashes})
        assets.extend([notes, folder / 'provenance.json'])
        for file in assets[-2:]:
            if SECRET.search(file.read_bytes()):
                raise ValueError('possible secret in release metadata')
        sums = folder / 'SHA256SUMS'
        sums.write_text(''.join(f'{jar_hash(file)}  {file.name}\n' for file in assets))
        assets.append(sums)
        if (git(source, 'remote', 'get-url', '--push', 'origin') != row['origin'] or
                git(source, 'remote', 'get-url', 'origin') != row['origin'] or
                gh('api', f'repos/{repo}', '--jq', '.visibility') != 'public' or
                gh('api', f'repos/{repo}/commits/{head}', '--jq', '.sha') != head):
            raise ValueError(f'{name}: source unavailable or repository not public')
        ref = f'refs/tags/{tag}'
        current = git(source, 'ls-remote', 'origin', ref)
        if current and current.split()[0] != head:
            raise ValueError('conflicting remote tag')
        jobs.append((source, repo, ref, current, head, tag, title, notes, assets, receipt, row))
    # Finish every local and remote preflight before creating the first tag.
    for source, repo, ref, current, head, tag, title, notes, assets, receipt, row in jobs:
        if not current:
            git(source, 'push', 'origin', f'{head}:{ref}')
        send(repo, head, tag, title, notes, assets)
        records.put(receipt, {'attempt': summary['attempt'], 'sha256': row.get('sha256', item['pair']['client_sha256'])})
