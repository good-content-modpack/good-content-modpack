import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from pt_checks import run
import pt_native_timing as timing


class NativeTimingTest(unittest.TestCase):
    def test_normal_save_no_capture_and_separate_slow_profiles(self):
        phase = timing.SlowPhase()
        start = "[minecraft/MinecraftServer]: Saving chunks for level 'ServerLevel[world]'/minecraft:overworld\n"
        phase.feed(start, 0)
        phase.feed(start.replace('overworld', 'the_end'), 4)
        self.assertIsNone(phase.due(23))
        phase.feed(start, 25)
        self.assertIsNone(phase.due(39.9))
        self.assertEqual(phase.due(40), 'overworld-save-2-15s')
        self.assertIsNone(phase.due(41))
        self.assertEqual(phase.due(85), 'overworld-save-2-60s')
        self.assertIsNone(phase.due(1000))
        phase.feed('ThreadedAnvilChunkStorage: All dimensions are saved', 1001)
        self.assertIsNone(phase.phase)

    def test_only_city_first_scan_hotspot_is_sampled(self):
        phase = timing.SlowPhase()
        marker = 'ABYSSAL_METROPOLIS stage=structure-progress phase=0 columns=800/1664 native_checks=1108038'
        phase.feed(marker.replace('phase=0', 'phase=2'), 0)
        self.assertIsNone(phase.due(25))
        phase.feed(marker, 30)
        self.assertEqual(phase.due(45), 'city-physics-1-15s')
        phase.feed(marker.replace('800/', '900/'), 85)
        self.assertIsNone(phase.due(95))

    def test_probe_error_does_not_change_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'execution.log'
            log.write_text('Saving chunks for level test/minecraft:overworld\n')
            process = Mock(pid=123)
            process.poll.return_value = None
            process.wait.side_effect = [subprocess.TimeoutExpired('fixture', 1)] * 2 + [7]
            with patch.object(timing.time, 'monotonic', side_effect=[1, 2, 18]), \
                    patch.object(timing, 'capture', side_effect=OSError('probe unavailable')) as probe:
                self.assertEqual(timing.wait_native(process, Path(tmp), log, Path(tmp)), 7)
                probe.assert_called_once()

    def test_ambiguous_or_missing_targets_never_attach(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(timing.subprocess, 'run') as attach:
            for count in (0, 2):
                with patch.object(timing, 'game_jvms', return_value=[None] * count):
                    timing.capture(1, Path(tmp), Path(tmp) / str(count))
            attach.assert_not_called()

    def test_real_failed_command_remains_a_failure_with_unchanged_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / 'execution.log'
            with self.assertRaisesRegex(ValueError, 'command failed \\(7\\)'):
                run(['bash', '-c', 'echo original; exit 7'], root, os.environ, log, watch=(root, log))
            self.assertEqual(log.read_text(), 'original\n')
