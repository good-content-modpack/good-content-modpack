"""Detach a single-threaded PT launcher after it has reserved the operation lock."""
import os
from pathlib import Path
import sys
import tempfile


def require_operator():
    if os.getenv('GC_PT_RELEASE_ROOT') or os.getenv('GC_PT_QUEUE'):
        raise ValueError('launch from the operator checkout, not a nested PT process')


def detach():
    """Return True in the observer only. The runner inherits the same kernel lease."""
    require_operator()
    logs = Path.home() / '.tmp'
    logs.mkdir(mode=0o700, parents=True, exist_ok=True)
    sys.stdout.flush()
    sys.stderr.flush()
    with tempfile.NamedTemporaryFile(dir=logs, prefix='pt-run-', suffix='.log', delete=False) as log:
        reader, writer = os.pipe()
        pid = os.fork()
        if pid:
            os.close(writer)
            with os.fdopen(reader, 'rb') as ready:
                if ready.read(1) != b'1':
                    raise OSError(f'PT detachment failed; see {log.name}')
            print(f'Launched PID {pid}, log {log.name}; check status --brief for admission and results')
            return True
        os.close(reader)
        try:
            os.setsid()
            with open(os.devnull, 'rb') as null:
                os.dup2(null.fileno(), 0)
            for fd in (1, 2):
                os.dup2(log.fileno(), fd)
            sys.stdout.reconfigure(line_buffering=True)
            os.write(writer, b'1')
        finally:
            os.close(writer)
        return False


if __name__ == '__main__':
    # Retain the scoped helper for existing operator commands.
    args = sys.argv[1:]
    if args != ['test', '--force-test'] and not (
            len(args) == 5 and args[:2] == ['retry', '--suite'] and args[2] and not args[2].startswith('-')
            and args[3] == '--attempt' and args[4].isdecimal()):
        sys.exit('expected test --force-test or retry --suite NAME --attempt ID')
    require_operator()
    os.chdir(Path(__file__).resolve().parents[1])
    os.execv('./release.main.kts', ['./release.main.kts', *args, '--detach'])
