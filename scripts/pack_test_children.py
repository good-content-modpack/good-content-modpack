#!/usr/bin/env python3
"""Own the lock runner's workload, including descendants orphaned after setsid."""
import ctypes
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


# Single-use Gradle VMs can take more than a second to close their caches
# under a full rebuild. Cancellation still interrupts this success-only wait.
DRAIN_SECONDS = 5
GRADLE_DRAIN_SECONDS = 30
GRACE_SECONDS = 3
FORCE_SECONDS = 5
POLL_SECONDS = .025
PR_SET_CHILD_SUBREAPER = 36


def become_subreaper():
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    if not hasattr(os, 'pidfd_open') or not hasattr(signal, 'pidfd_send_signal'):
        raise RuntimeError('pidfd support is required for pack-test child ownership')
    return Path(f'/proc/self/task/{os.getpid()}/children')


class Workload:
    def __init__(self, children):
        self.children = children
        self.leader = None
        self.signal = None
        self.signaled = set()

    def cancel(self, signum, _frame):
        if self.signal is None:
            self.signal = signum

    def reap(self):
        while True:
            try:
                pid, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                return False  # Kernel proves no children, including adopted grandchildren.
            if pid == 0:
                return True
            self.signaled.discard(pid)
            if self.leader is not None and pid == self.leader.pid:
                self.leader.returncode = os.waitstatus_to_exitcode(status)

    def stop(self):
        began = time.monotonic()
        force = False
        warned = False
        while self.reap():
            elapsed = time.monotonic() - began
            if not force and elapsed >= GRACE_SECONDS:
                self.signaled.clear()
                force = True
            if not warned and elapsed >= GRACE_SECONDS + FORCE_SECONDS:
                print('pack-test cleanup unresolved; retaining the lock until owned children are reaped', file=sys.stderr, flush=True)
                warned = True
            try:
                children = self.children.read_text().split()
            except OSError:
                children = []  # Incomplete census; only waitpid's ECHILD releases it.
            # No other thread reaps children between this snapshot and pidfd
            # acquisition. PID reuse cannot redirect these signals.
            for pid in map(int, children):
                if pid in self.signaled:
                    continue
                try:
                    fd = os.pidfd_open(pid, 0)
                    try:
                        signal.pidfd_send_signal(fd, signal.SIGKILL if force else signal.SIGTERM)
                        self.signaled.add(pid)
                    finally:
                        os.close(fd)
                except OSError:
                    continue  # Do not skip other children or mistake this one for dead.
            time.sleep(POLL_SECONDS)
        return warned

    def draining_gradle(self, command):
        # A successful wrapper can disconnect before the single-use VM finishes
        # its periodic cache sweep. Never grant extra time to unrelated children.
        if Path(command[0]).name != 'gradlew' or '--no-daemon' not in command:
            return False
        try:
            pid, = self.children.read_text().split()
            args = Path(f'/proc/{int(pid)}/cmdline').read_bytes().split(b'\0')
            return b'org.gradle.launcher.daemon.bootstrap.GradleDaemon' in args
        except (OSError, ValueError):
            return False

    def run(self, command):
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(signum, self.cancel)
        orphaned = False
        unresolved = False
        try:
            if self.signal is None:
                self.leader = subprocess.Popen(command)
                while self.signal is None and self.leader.returncode is None:
                    self.reap()
                    if self.leader.returncode is None:
                        time.sleep(POLL_SECONDS)
                # A single-use Gradle daemon may still be exiting after its
                # launcher succeeds. Keep ownership until ECHILD or cleanup.
                if self.leader.returncode == 0:
                    started = time.monotonic()
                    while self.signal is None and self.reap():
                        elapsed = time.monotonic() - started
                        if elapsed >= DRAIN_SECONDS and (elapsed >= GRADLE_DRAIN_SECONDS or
                                                        not self.draining_gradle(command)):
                            break
                        time.sleep(POLL_SECONDS)
        finally:
            orphaned = self.reap()
            if orphaned:
                unresolved = self.stop()
        if self.signal is not None:
            return 128 + self.signal
        status = self.leader.returncode
        if orphaned and status == 0:
            print('pack-test command exited with outstanding children; stopped before releasing the lock', file=sys.stderr)
            return 75
        return 75 if unresolved else status if status >= 0 else 128 - status


def main(args):
    if not args:
        return 2
    return Workload(become_subreaper()).run(args)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
