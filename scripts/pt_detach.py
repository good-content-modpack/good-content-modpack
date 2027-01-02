#!/usr/bin/env python3
"""Launch one PT check invocation independently of a time-limited observer."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main(args):
    if args != ['test', '--force-test'] and not (
            len(args) == 5 and args[:2] == ['retry', '--suite'] and args[2] and not args[2].startswith('-')
            and args[3] == '--attempt' and args[4].isdecimal()):
        raise SystemExit('expected test --force-test or retry --suite NAME --attempt ID')
    root = Path(__file__).resolve().parents[1]
    if os.getenv('GC_PT_RELEASE_ROOT') or os.getenv('GC_PT_QUEUE'):
        raise SystemExit('launch from the operator checkout, not a nested PT process')
    logs = Path.home() / '.tmp'
    logs.mkdir(mode=0o700, exist_ok=True)
    # nohup alone does not protect the launcher from process-group termination
    # when a log follower times out. Give it its own session and no shared pipes.
    with tempfile.NamedTemporaryFile(dir=logs, prefix='pt-' + args[0] + '-', suffix='.log', delete=False) as log:
        child = subprocess.Popen(['./release.main.kts', *args], cwd=root, start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        print(f'Launched PID {child.pid}, log {log.name}; check signed runner status for the result')


if __name__ == '__main__':
    main(sys.argv[1:])
