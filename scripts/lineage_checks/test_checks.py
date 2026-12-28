"""Offline checks of the diagnostic comparators, never a runtime qualification."""
import subprocess
import tempfile
from types import SimpleNamespace
from pathlib import Path
from unittest import TestCase, mock
import zipfile

from aquifer import mask
from clients import finish_client
from display import probe_context
from load import TickBoundary, frame_window, tick_boundary, tick_window, verify
from persistence import restore_world
from seasons import settle_transition, spring_recovery
from session import Console, Run, STATE, check_snapshot
from succession import identity


class Checks(TestCase):
    def test_client_pipe_failure_still_tears_down_both_processes(self):
        host = mock.Mock()
        host.proc.poll.return_value = None
        host.send.side_effect = BrokenPipeError('server exited just after poll')
        display, peer = mock.Mock(), mock.Mock()
        for process in display, peer: process.poll.return_value = None
        peer.wait.side_effect = subprocess.TimeoutExpired('mock guardian', 12)
        original = RuntimeError('primary test failure')
        finish_client(host, 'Fixture', [display, peer], original)
        for process in display, peer:
            process.terminate.assert_called_once()
            process.wait.assert_called_once_with(timeout=12)
        self.assertTrue(any('BrokenPipeError' in note for note in original.__notes__))
        self.assertTrue(any('TimeoutExpired' in note for note in original.__notes__))
        with self.assertRaises(BrokenPipeError):
            finish_client(host, 'Fixture', [display, peer], None)

    def test_console_timeout_requests_owned_cleanup_not_a_clean_save(self):
        run = Run.__new__(Run)
        with tempfile.TemporaryDirectory() as tmp:
            run.root = Path(tmp)
            run.record = mock.Mock()
            world_root = run.root / 'fixture' / 'server'
            world_root.mkdir(parents=True)
            console = Console.__new__(Console)
            console.proc = mock.Mock()
            console.proc.poll.return_value = None
            console.proc.wait.side_effect = [subprocess.TimeoutExpired('mock graceful stop', 360), -9]
            console.send = mock.Mock()
            console.wait = mock.Mock()
            console.command = mock.Mock()
            with mock.patch('session.Console', return_value=console), \
                    mock.patch('session.shutil.disk_usage', return_value=SimpleNamespace(free=10 * 1024**3)), \
                    self.assertRaises(subprocess.TimeoutExpired):
                with run.boot(world_root, 'fixture'):
                    pass
            console.send.assert_called_once_with('stop')
            console.proc.terminate.assert_called_once()
            self.assertEqual([mock.call(timeout=360), mock.call(timeout=12)], console.proc.wait.call_args_list)
            console.proc.stdin.close.assert_called_once()
            run.record.assert_called_once_with('ready', label='fixture')

    def test_console_drains_terminal_marker_after_observing_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            console = Console.__new__(Console)
            console.log = Path(tmp) / 'console.log'
            console.log.write_text('starting\n')
            def exit_with_marker():
                with console.log.open('a') as stream:
                    stream.write('terminal-receipt 42\n')
                return 0
            console.proc = mock.Mock()
            console.proc.poll.side_effect = exit_with_marker
            self.assertEqual('42', console.wait(r'terminal-receipt (\d+)', timeout=0)[1])
            console.proc.poll.assert_called_once()

    def test_gl_probe_refuses_null_version_or_renderer_and_cleans_up(self):
        for values in [(None, b'renderer'), (b'version', None), (b'version', b'renderer')]:
            glfw, gl = mock.Mock(), mock.Mock()
            glfw.glfwInit.return_value = 1
            glfw.glfwCreateWindow.return_value = 42
            gl.glGetString.side_effect = values
            if None in values:
                with self.assertRaisesRegex(RuntimeError, 'OpenGL version and renderer'):
                    probe_context(glfw, lambda: gl)
            else:
                self.assertEqual(values, probe_context(glfw, lambda: gl))
            glfw.glfwDestroyWindow.assert_called_once()
            glfw.glfwTerminate.assert_called_once()

    def test_frame_window_measures_observed_boundary_stalls_and_marks_censoring(self):
        begin, end = 100_000_000, 1000_000_000
        interior = list(range(110_000_000, 880_000_000, 50_000_000))
        frames, intervals, censoring = frame_window([50_000_000, *interior, 1100_000_000], begin, end, 700_000_000)
        self.assertEqual(interior, frames)
        self.assertEqual(140, intervals[-1])  # stall resumes after the end; clip to exactly the observed overlap
        self.assertEqual(10, intervals[0])
        self.assertEqual({'start_censored_ns': 0, 'end_censored_ns': 0}, censoring)
        _, intervals, censoring = frame_window(interior, begin, end, 700_000_000)
        self.assertEqual(50, intervals[-1])
        self.assertEqual({'start_censored_ns': 10_000_000, 'end_censored_ns': 140_000_000}, censoring)

    def test_tick_query_round_trip_is_bounded_and_denominator_is_conservative(self):
        console = mock.Mock()
        console.command.return_value = ['The time is 900', '900']
        with self.assertRaisesRegex(RuntimeError, 'boundary uncertainty'):
            tick_boundary(console, mock.Mock(side_effect=[60.0, 61.5]), mock.Mock(side_effect=[100.0, 101.5]))
        self.assertEqual(1, console.command.call_args.kwargs['timeout'])
        begin = TickBoundary(sent=0.0, received=.2, wall_sent_ms=100000, wall_received_ms=100200, tick=100)
        end = TickBoundary(sent=600.2, received=600.7, wall_sent_ms=700200, wall_received_ms=700700, tick=12100)
        result = tick_window(begin, end)
        self.assertAlmostEqual(600.0, result['min_seconds'])
        self.assertAlmostEqual(600.7, result['seconds'])
        self.assertLess(result['tps'], 20.0)
        self.assertEqual((100200, 700200), (result['jfr_start_ms'], result['jfr_end_ms']))
        with self.assertRaisesRegex(RuntimeError, 'clock moved'):
            tick_window(begin, TickBoundary(600.2, 600.7, 710200, 710700, 12100))

    def test_mask_reads_actual_voxels_not_stale_palette(self):
        palette=[{'Name':'minecraft:'+name} for name in ['air','water','lava']+['stone']*14]
        data=[0]*342
        data[0]=1 << (11*5)
        data[1]=2
        result=mask({'block_states':dict(palette=palette,data=data)})
        self.assertEqual(result,bytes(11)+b'\x01\x02'+bytes(4083))

    def test_archive_root_and_lineage_separation(self):
        for prefix in ('','world/'):
            with self.subTest(prefix=prefix),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);archive=root/'backup.zip'
                with zipfile.ZipFile(archive,'w') as z:
                    z.writestr(prefix+'level.dat',b'level')
                    z.writestr(prefix+'session.lock',b'lock')
                    z.writestr(STATE+'/lineage-v5.tsv',b'separate')
                self.assertTrue(restore_world(archive,root))
                self.assertEqual(list((root/'world').iterdir()),[root/'world/level.dat'])
                with self.assertRaises(RuntimeError):restore_world(archive,root)

    def test_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/'backup.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('world/level.dat',b'level')
                z.writestr('world/../outside',b'bad')
            with self.assertRaises(RuntimeError):restore_world(archive,root)
            self.assertFalse((root/'outside').exists())

    @mock.patch('session.chunk',return_value={'LastUpdate':6000})
    @mock.patch('session.nbt',return_value={'Data':{'Time':0}})
    def test_rejects_interrupted_autosave(self,level,region):
        with self.assertRaisesRegex(RuntimeError,'inconsistent snapshot'):
            check_snapshot(Path('fixture'),[(-5,-13)])
        level.return_value['Data']['Time']=6000
        self.assertEqual(check_snapshot(Path('fixture'),[(-5,-13)]),6000)

    def test_workshop_recounts_after_entity_restore_and_checks_each_drive(self):
        console=mock.Mock()
        console.proc.poll.return_value=None
        # Blocks are present on the first poll; the first entity query fails.
        console.check.side_effect=[None,RuntimeError('herd not loaded'),None]+[None]*18
        verify(console)
        self.assertEqual(console.send.call_count,2)
        for call in console.send.call_args_list:
            self.assertIn('store result score #herd loadPen if entity @e[type=eanimod:enhanced_cow,',call.args[0])
        conditions=[call.args[0] for call in console.check.call_args_list]
        self.assertEqual(sum('matches 24 unless entity @e[type=minecraft:cow,' in s for s in conditions),2)
        for z in range(451,483,2):
            self.assertTrue(any(f'322 239 {z} create:creative_motor[facing=up]' in s and
                                f'322 240 {z} create:gearbox[axis=z]' in s and
                                f'337 240 {z} Network' in s and f'337 240 {z} {{Speed:16.0f}}' in s
                                for s in conditions))

    @mock.patch('seasons.time.sleep')
    @mock.patch('seasons.ask')
    def test_spring_requires_real_regrowth_on_both_trees_within_budget(self,ask,sleep):
        run=mock.Mock()
        ask.side_effect=['10 64 64 2010 2048 5 0 true true','388 0 27','225 0 16',
                         '110 50 64 1400 2048 3 0 true false','388 0 27','225 512 16',
                         '210 30 64 1000 2048 1 0 true false','388 321 27','225 512 16']
        spring_recovery(run,None,1)
        self.assertEqual(run.record.call_count,3)
        ask.side_effect=['10 65 64 1000 2048 0 0 true false']
        with self.assertRaisesRegex(RuntimeError,'exceeded budget'):spring_recovery(run,None,1)
        ask.side_effect=['10 64 64 2010 2048 5 0 true true','388 0 27','225 0 16',
                         '6011 64 64 2010 2048 5 0 true true']
        with self.assertRaisesRegex(RuntimeError,'stalled'):spring_recovery(run,None,1)

    @mock.patch('seasons.time.sleep')
    @mock.patch('seasons.ask')
    def test_winter_checks_both_stands_while_new_chunks_arrive(self,ask,sleep):
        run=mock.Mock()
        ask.side_effect=['100 64 64 411 2048 1187 41 true true','388 248 27','225 1505 16',
                         '2100 64 64 530 2048 770 87 true true','388 0 27','225 410 16',
                         '2600 64 64 530 2048 658 103 true false','388 0 27','225 0 16']
        settle_transition(run,None,0,'EARLY_WINTER')
        self.assertEqual(run.record.call_count,3)
        ask.side_effect=['100 0 64 1 2048 0 1 true false','388 21 27','225 0 16',
                         '2501 0 64 1 2048 0 1 true false']
        with self.assertRaisesRegex(RuntimeError,'queues stalled'):
            settle_transition(run,None,0,'EARLY_WINTER')

    @mock.patch('seasons.time.sleep')
    @mock.patch('seasons.ask')
    def test_roots_enqueued_after_first_sample_can_show_later_progress(self, ask, sleep):
        run = mock.Mock()
        ask.side_effect = ['100 0 64 1 2048 0 3 true true', '388 240 27', '225 125 16',
                           '2100 64 64 101 2048 320 3 true true', '388 40 27', '225 50 16',
                           '2600 64 64 101 2048 240 3 true true', '388 0 27', '225 0 16']
        settle_transition(run, None, 0, 'EARLY_WINTER')
        self.assertEqual(3, run.record.call_count)

    @mock.patch('seasons.time.sleep')
    @mock.patch('seasons.ask')
    def test_pending_holder_does_not_replace_spawn_foliage_check(self,ask,sleep):
        for leaves in [0,1791]:
            with self.subTest(leaves=leaves):
                run=mock.Mock()
                ask.side_effect=['100 0 64 1000 2048 0 1 false false',
                                 '200 0 64 17 2048 0 1 false false',
                                 '300 0 64 1 2048 0 1 false false',f'169 {leaves} 6']
                if not leaves:
                    with self.assertRaisesRegex(RuntimeError,'no spring canopy'):
                        settle_transition(run,None,0,'LATE_SPRING')
                else:
                    settle_transition(run,None,0,'LATE_SPRING')
                    run.record.assert_called_with('spawn-canopy',wood=169,leaves=leaves,ground=6)

    def test_generation_and_total_both_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp);path=state/'lineage-v5.tsv'
            for total in (1,2):
                path.write_text(f'BC_PRESTIGE_LINEAGE_V5\nlineage\tfixture\ntotal_prestiges\t{total}\ngeneration\t2\n')
                if total==1:
                    with self.assertRaises(RuntimeError):identity(state,2)
                else:self.assertEqual(identity(state,2),'fixture')
