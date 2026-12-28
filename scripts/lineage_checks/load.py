"""Synthetic, force-loaded workshop. Separate quiet server and stationary software client windows."""
import json, math, statistics, subprocess, sys, time
from dataclasses import dataclass
from pathlib import Path
from clients import client, instrument, expect, ask
from session import JAVA, Run, require


def setup(c):
    c.load(320,448,4)
    c.send('fill 321 238 449 381 238 509 minecraft:bedrock')
    c.send('fill 321 239 449 381 239 509 minecraft:stone')
    # A horizontal motor floats 3/16 above the floor. RBP dropped nine
    # even with a rear wall. Seat each motor vertically on the foundation
    # and use a gearbox to drive the same 15-block shaft at +16 RPM.
    c.send('fill 321 239 450 321 240 482 minecraft:bedrock')
    for z in range(451,483,2):
        c.send(f'setblock 322 239 {z} create:creative_motor[facing=up]')
        c.send(f'setblock 322 240 {z} create:gearbox[axis=z]')
        c.send(f'fill 323 240 {z} 337 240 {z} create:shaft[axis=x]')
        c.send(f'setblock 340 240 {z} minecraft:hopper[facing=east]{{Items:[{{Slot:0b,id:"minecraft:iron_ingot",Count:32b}}]}}')
        c.send(f'setblock 341 240 {z} minecraft:hopper[facing=west]')
    for x in (349,358,367):
        c.send(f'fill {x} 239 452 {x+8} 239 478 minecraft:farmland[moisture=7]')
        c.send(f'fill {x+4} 239 452 {x+4} 239 478 minecraft:water')
        c.send(f'fill {x} 240 452 {x+3} 240 478 minecraft:wheat')
        c.send(f'fill {x+5} 240 452 {x+8} 240 478 minecraft:carrots')
    c.send('fill 323 240 488 338 242 504 minecraft:glass outline')
    c.send('fill 324 242 489 337 242 503 minecraft:air')
    c.send('scoreboard objectives add loadPen dummy')
    for i in range(24):
        c.send(f'summon minecraft:cow {325+i%6*2} 240 {490+i//6*3} {{PersistenceRequired:1b,Tags:["load_cow"]}}')
    c.send('season set mid_summer')
    c.send('time set noon');c.send('gamerule doDaylightCycle false')
    c.check('if block 349 240 452 minecraft:wheat if block 357 240 452 minecraft:carrots')
    c.check('if data block 341 240 451 Items[0]')
    verify(c)


def verify(c):
    # Enhanced Animals replaces the summoned cows and drops their command tags.
    # Check all 24 replacements in the enclosed pen, not just one tagged entity.
    pen='x=323,y=239,z=488,dx=15,dy=5,dz=16'
    c.check('if data block 337 240 481 Network')
    # Forge restores entities after blocks. Both pen chunks must be visible,
    # and a retry must actually recount rather than re-read a stale zero.
    deadline=time.monotonic()+30
    while True:
        c.send(f'execute store result score #herd loadPen if entity @e[type=eanimod:enhanced_cow,{pen}]')
        try:
            c.check(f'if score #herd loadPen matches 24 unless entity @e[type=minecraft:cow,{pen}]',2)
            break
        except RuntimeError:
            if c.proc.poll() is not None or time.monotonic()>=deadline:raise
    c.check('if block 340 240 481 minecraft:hopper if block 341 240 481 minecraft:hopper')
    c.check('if data block 337 240 451 Speed unless data block 337 240 451 {Speed:0.0f}')
    # Check every drive, including the far end of each shaft across the chunk
    # boundary. Two live endpoints alone do not establish the intended load.
    for z in range(451,483,2):
        c.check(f'if block 322 239 {z} create:creative_motor[facing=up] if block 322 240 {z} create:gearbox[axis=z] '
                f'if block 337 240 {z} create:shaft '
                f'if data block 337 240 {z} Network if data block 337 240 {z} {{Speed:16.0f}}')


def pid_at(root):
    found=[]
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if (p/'cwd').resolve(strict=True)==root and (p/'exe').resolve(strict=True).name=='java':found.append(p.name)
        except OSError:pass
    pid,=found
    return pid


def wait(c,until):
    while time.monotonic()<until:
        require(c.proc.poll() is None,'lost server')
        time.sleep(max(0,min(2,until-time.monotonic())))


MAX_BOUNDARY_SECONDS = 1.0


@dataclass(frozen=True)
class TickBoundary:
    sent: float
    received: float
    wall_sent_ms: int
    wall_received_ms: int
    tick: int


def tick_boundary(c, clock=time.monotonic, wall=time.time):
    sent, wall_sent = clock(), round(wall() * 1000)
    match = c.command('time query gametime', r'The time is ([0-9]+)\r?\n', timeout=MAX_BOUNDARY_SECONDS)
    wall_received, received = round(wall() * 1000), clock()
    require(0 <= received - sent <= MAX_BOUNDARY_SECONDS and wall_received >= wall_sent,
            'gametime query exceeded the tick boundary uncertainty')
    return TickBoundary(sent, received, wall_sent, wall_received, int(match[1]))


def tick_window(begin, end):
    earliest = end.sent - begin.received
    latest = end.received - begin.sent
    inner_ms = end.wall_sent_ms - begin.wall_received_ms
    require(earliest > 0 and latest >= earliest and end.tick >= begin.tick and inner_ms > 0
            and abs(inner_ms / 1000 - earliest) <= .5,
            'gametime and JFR windows disagree or clock moved')
    # Actual tick-to-tick elapsed time lies in [earliest, latest]. Never use
    # the shorter command-send interval to report an optimistic TPS estimate.
    return {'seconds': latest, 'min_seconds': earliest, 'tps': (end.tick - begin.tick) / latest,
            'jfr_start_ms': begin.wall_received_ms, 'jfr_end_ms': end.wall_sent_ms,
            'query_latency_seconds': [begin.received - begin.sent, end.received - end.sent]}


def server(run,c):
    start=time.monotonic();pid=pid_at(c.s);path=run.root/'load.jfr'
    wait(c,start+294)
    subprocess.run([JAVA/'jcmd',pid,'JFR.start','name=Load','settings=profile','duration=620s','filename='+str(path)],check=True,timeout=30)
    wait(c,start+300)
    begin=tick_boundary(c);offset=c.log.stat().st_size
    wait(c,begin.received+600)
    end=tick_boundary(c)
    window=tick_window(begin,end)
    with c.log.open('rb') as f:
        f.seek(offset);warnings=f.read().count(b"Can't keep up!")
    wait(c,end.received+25)
    report=json.loads(subprocess.check_output([JAVA/'java',Path(__file__).with_name('Ticks.java'),path,
        str(window['jfr_start_ms']),str(window['jfr_end_ms'])],text=True))
    run.record('workshop-server',warmup=begin.sent-start,backlogs=warnings,**window,**report)


def frame_window(timestamps, begin, end, min_coverage):
    require(begin < end and all(a < b for a, b in zip(timestamps, timestamps[1:])), 'invalid frame time order or window')
    frames = [t for t in timestamps if begin <= t < end]
    require(len(frames) > 11 and frames[-1] - frames[0] > min_coverage, 'incomplete frame window')
    intervals = sorted((min(b, end) - max(a, begin)) / 1e6
                       for a, b in zip(timestamps, timestamps[1:]) if a < end and b > begin)
    return frames, intervals, {'start_censored_ns': max(0, timestamps[0] - begin),
                               'end_censored_ns': max(0, end - timestamps[-1])}


def fps(run,c,peer):
    c.send('gamemode spectator Workshop')
    c.send('tp Workshop 345.5 248 465.5 90 25')
    expect(peer,'block 337 240 451','create:shaft')
    expect(peer,'block 322 239 451','create:creative_motor')
    # RBP evaluates player-adjacent blocks. Verify under that condition,
    # before spending the warmup and recording windows on a broken rig.
    verify(c)
    def position():return c.command('data get entity Workshop Pos',r'entity data: (\[.*\])')[1]
    before=position();start=time.monotonic();wait(c,start+300)
    begin=time.monotonic();t0=int(ask(peer,'start'));wait(c,time.monotonic()+600)
    t1=int(ask(peer,'finish'));require(position()==before,'player moved')
    require(t1-t0>=600_000_000_000,'short profile')
    expect(peer,'block 322 239 451','create:creative_motor')
    expect(peer,'block 337 240 481','create:shaft')
    timestamps = [int(t) for t in (peer/'frames.ns').read_text().splitlines()]
    frames, intervals, censoring = frame_window(timestamps, t0, t0 + 600_000_000_000, 598_000_000_000)
    run.record('workshop-client',warmup=begin-start,seconds=600,position=before,fps=len(frames)/600, **censoring,
               p95_ms=intervals[int(.95*len(intervals))],worst_ms=max(intervals),
               slowest_percent_fps=1000/statistics.mean(intervals[-math.ceil(len(intervals)*.01):]))


def main(run):
    s=run.server('workshop');instrument(run,s)
    with run.boot(s,'setup') as c:setup(c)
    with run.boot(s,'quiet') as c:verify(c);server(run,c);verify(c)
    with run.boot(s,'frames') as c:
        verify(c)
        with client(run,c,'Workshop','render') as peer:fps(run,c,peer)
        verify(c)


if __name__=='__main__':main(Run('load',sys.argv[1]))
