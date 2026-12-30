"""Bounded diagnostics for native bottlenecks. Never supply a test outcome."""
import os
from pathlib import Path
import subprocess
import time


class SlowPhase:
    def __init__(self):
        self.phase = None
        self.sequence = 0

    def feed(self, line, now):
        if 'Saving chunks for level ' in line:
            phase = 'overworld-save' if line.rstrip().endswith('/minecraft:overworld') else None
        elif 'ABYSSAL_METROPOLIS stage=structure-progress phase=0 columns=' in line:
            phase = 'city-physics' if 'columns=800/' in line else None
        elif any(s in line for s in ('All dimensions are saved', 'Game test server shutting down',
                                     'ModLauncher running:', 'stage=structure-settle')):
            phase = None
        else:
            return
        if phase and phase != self.phase:
            self.sequence += 1
            self.start = now
            self.thresholds = [15, 60, 100] if phase == 'city-physics' else [15, 60]
        self.phase = phase

    def due(self, now):
        if self.phase and self.thresholds and now - self.start >= self.thresholds[0]:
            return f'{self.phase}-{self.sequence}-{self.thresholds.pop(0)}s'


def game_jvms(pid, root):
    # Only descendants of this invocation, in its own fixture, with the reviewed
    # Forge GameTest launch target. No global Java process search or signals.
    pending, seen = [str(pid)], set()
    while pending:
        child = pending.pop()
        if child in seen:
            continue
        seen.add(child)
        proc = Path('/proc') / child
        try:
            for children in (proc / 'task').glob('*/children'):
                pending.extend(children.read_text().split())
            args = (proc / 'cmdline').read_bytes().split(b'\0')
            if (b'forgegametestserveruserdev' in args and (proc / 'exe').readlink().name == 'java'
                    and (proc / 'cwd').readlink().is_relative_to(root)):
                yield proc
        except OSError:
            continue  # Child or thread exited.


def capture(pid, root, output):
    dev = root.stat().st_dev
    with output.open('xb') as stream:
        targets = list(game_jvms(pid, root))
        files = [Path('/proc/pressure/io'), Path(f'/sys/dev/block/{os.major(dev)}:{os.minor(dev)}/stat')]
        if len(targets) == 1:
            files.append(targets[0] / 'io')
        for path in files:
            if path.is_file():
                stream.write(f'{path}\n'.encode() + path.read_bytes())
        if len(targets) != 1:
            stream.write(b'No unambiguous owned GameTest JVM; no attach.\n')
            return
        proc, = targets
        stream.flush()
        jcmd = proc.joinpath('exe').readlink().with_name('jcmd')
        subprocess.run([jcmd, proc.name, 'Thread.print'], stdout=stream, stderr=subprocess.STDOUT,
                       timeout=3, check=True)


def wait_native(process, root, source, directory):
    # Follow only complete appended lines. No observer thread or detached probe
    # can outlive the command. Missing diagnostics never change its exit status.
    phase, offset = SlowPhase(), 0
    while True:
        try:
            return process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        try:
            if not source.is_file():
                continue
            with source.open('rb') as stream:
                stream.seek(offset)
                for line in stream:
                    if not line.endswith(b'\n'):
                        break
                    offset += len(line)
                    phase.feed(line.decode(errors='replace'), time.monotonic())
            if (tag := phase.due(time.monotonic())) and process.poll() is None:
                capture(process.pid, root, directory / (tag + '.txt'))
        except (OSError, subprocess.SubprocessError) as error:
            print(f'PT native timing unavailable: {error}', flush=True)
            return process.wait()
