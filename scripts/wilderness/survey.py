"""Run the diagnostic Forge fixture on a fresh, local copy of a trusted pack server ZIP."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import zipfile
from templates import ROOT, PACK


MAX_SAMPLES = 256  # Completing one remote find already costs at least one second.


def bounded_int(minimum, maximum, description):
    def parse(value):
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(f'{description} must be an integer') from None
        if not minimum <= number <= maximum:
            raise argparse.ArgumentTypeError(f'{description} must be in {minimum}..{maximum}')
        return number
    return parse


def verify_survey_identity(report, side, seed):
    with report.open() as rows:
        observed = rows.readline().rstrip('\n').split('\t')
    if observed != ['survey', str(side), str(seed)]:
        raise ValueError(f'survey identity mismatch in {report}: expected side={side} seed={seed}, got {observed!r}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    ap.add_argument('--seed', type=bounded_int(-(1 << 63), (1 << 63) - 1, 'Java long seed'), default=424242)
    ap.add_argument('--side', type=int, choices=range(16,257,8), default=80)
    ap.add_argument('--samples', type=bounded_int(0, MAX_SAMPLES, 'find samples'), default=24,
                    help=f'0..{MAX_SAMPLES} fully generated finds; 0 records only the grid')
    ap.add_argument('--baseline', action='store_true', help='use the archive without source overlays')
    ap.add_argument('--accept-eula', action='store_true', required=True)
    args = ap.parse_args()
    if not os.environ.get('BC_PACK_TEST_LOCK_TOKEN'):
        ap.error('use pack-test-lock.main.kts run test wilderness -- ...')
    fixture = ROOT/'test-support/forge/build/reobfWildernessFixtureJar/output.jar'
    if not fixture.is_file():
        ap.error('build reobfWildernessFixtureJar first')
    base = ROOT/'generated/test-evidence'
    base.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='wilderness-',dir=base))
    print(run, flush=True)
    with zipfile.ZipFile(args.archive) as z:
        z.extractall(run)
    server = run/'good-content-server'
    if (server/'world').exists() or not server.is_dir():
        raise ValueError('expected a clean server distribution')
    for script in server.glob('*.sh'):
        script.chmod(0o755)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    props = server/'server.properties'
    settings = {'server-ip':'127.0.0.1','server-port':port,'view-distance':4,'simulation-distance':4,
                'level-name':'world','level-seed':args.seed,'enable-rcon':'false','enable-query':'false'}
    text = props.read_text()
    for name, value in settings.items():
        text = re.sub('^'+name+'=.*$', '', text, flags=re.MULTILINE)+f'\n{name}={value}\n'
    props.write_text(text)
    (server/'eula.txt').write_text('eula=true\n')
    (server/'user_jvm_args.txt').write_text('-Xms2G\n-Xmx10G\n-XX:+UseG1GC\n-Dfile.encoding=UTF-8\n'
        f'-Dbc.disposable.range=true\n-Dbc.range.side={args.side}\n-Dbc.range.samples={args.samples}\n')
    for name, before, after in [('ftbbackups2.json','"enabled": true','"enabled": false'),
                                ('DistantHorizons.toml','enableDistantGeneration = true','enableDistantGeneration = false')]:
        path = server/'config'/name
        path.write_text(path.read_text().replace(before, after))
    policy = server/'kubejs/config/crafting_policy.json'
    data = json.loads(policy.read_text())
    data['namespaces']['bc_range_fixture'] = {'primary_role':'infrastructure','support_state':'not_applicable'}
    policy.write_text(json.dumps(data,indent=2)+'\n')
    jar = server/'mods/bc_range_fixture.jar'
    shutil.copyfile(fixture,jar)
    pack = server/'datapacks/wilderness_finds'
    config = server/'config/structurify.json'
    if not args.baseline:
        shutil.copytree(PACK,pack)
        shutil.copyfile(ROOT/'config/structurify.json',config)
    with (run/'inputs.sha256').open('w') as out:
        for path in [args.archive.resolve(),jar,config,props,policy,*sorted(pack.rglob('*'))]:
            if path.is_file():
                with path.open('rb') as f:
                    print(hashlib.file_digest(f,'sha256').hexdigest(),str(path),sep='  ',file=out)
    log = run/'console.log'
    t = time.monotonic()
    with log.open('wb') as f:
        proc = subprocess.Popen(['./run.sh','nogui'],cwd=server,stdin=subprocess.PIPE,
                                stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
    try:
        while proc.poll() is None and time.monotonic()-t < 1200:
            text = log.read_text(errors='replace')
            if any(s in text for s in ['WILD_DONE','WILD_FAILED','Failed to load datapacks']):
                break
            if time.monotonic()-t > 500 and 'WILD_BEGIN' not in text:
                break
            time.sleep(3)
    finally:
        if proc.poll() is None:
            proc.stdin.write(b'stop\n')
            proc.stdin.flush()
            try:
                proc.wait(100)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(25)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(25)
                raise
    text = log.read_text(errors='replace')
    if proc.returncode or 'WILD_DONE' not in text or 'All dimensions are saved' not in text:
        raise SystemExit('survey incomplete; see '+str(log))
    report = server/'sites.tsv'
    verify_survey_identity(report, args.side, args.seed)
    print(report)


if __name__ == '__main__':
    main()
