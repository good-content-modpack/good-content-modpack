"""Two real clients, disposable server with the checkout's Lootr conversion policy."""
import time

from clients import ask, client, expect, instrument
from session import PACK, require, sha


# Keep both halves of the comparison on the same chunk load. No test loot tables.
CASES = (
    ('324 240 450', 'barrel', 'artifacts:chests/campsite_barrel', False),
    ('326 240 450', 'chest', 'minecraft:chests/shipwreck_supply', False),
    ('328 240 450', 'chest', 'minecraft:chests/shipwreck_treasure', True),
    ('330 240 450', 'chest', 'minecraft:chests/simple_dungeon', True),
)


def open_loot(peer, pos, stocked):
    ask(peer, 'open ' + pos)
    deadline = time.monotonic() + 30
    while True:
        slots = ask(peer, 'loot-slots')
        if slots.isdigit() and (int(slots) > 0) == stocked:
            break
        require(time.monotonic() < deadline, f'{pos}: expected stocked={stocked}, got {slots}')
        time.sleep(.25)
    # The fixture already requires native full-content sync; recheck stability after it.
    time.sleep(1)
    expect(peer, 'loot-slots', slots)
    return int(slots)


def main(run):
    server = run.server('original')
    instrument(run, server)
    policy = server / 'config/lootr-common.toml'
    original = sha(policy)
    policy.write_bytes((PACK / 'config/lootr-common.toml').read_bytes())
    run.record('server-config-overlay', original=original, policy=sha(policy))
    with run.boot(server, 'server') as c:
        c.send('difficulty peaceful')
        c.load(320, 448, 3)
        c.send('fill 321 239 449 335 239 456 minecraft:bedrock')
        for pos, block, table, _ in CASES:
            c.send(f'setblock {pos} minecraft:{block}{{LootTable:"{table}",LootTableSeed:314159L}}')
            c.check(f'if data block {pos} LootTable')
        # Load the placed containers from disk so Lootr sees the normal chunk event.
        c.send('forceload remove 320 448 367 495')
        c.check('unless loaded 326 240 450', 120)
        c.load(304, 432, 3)
        for pos, block, _, personal in CASES:
            if personal:
                c.check(f'if block {pos} lootr:lootr_{block}', 90)
        with client(run, c, 'LootFirst', 'first') as a, client(run, c, 'LootSecond', 'second') as b:
            for name in ('LootFirst', 'LootSecond'):
                c.send('gamemode survival ' + name)
            for pos, block, table, personal in CASES:
                expected = ('lootr:lootr_' if personal else 'minecraft:') + block
                for name, peer, dz in [('LootFirst', a, 2), ('LootSecond', b, 3)]:
                    c.send('clear ' + name)
                    c.send(f'tp {name} {pos.split()[0]}.5 240 {450 + dz}.5')
                    expect(peer, 'block ' + pos, expected, 120)
                first = open_loot(a, pos, True)
                require(ask(a, 'take-loot') == str(first), 'unexpected slot count')
                expect(a, 'loot-slots', '0')
                ask(a, 'close')
                c.check('if data entity LootFirst Inventory[0]')
                second = open_loot(b, pos, personal)
                ask(b, 'close')
                open_loot(a, pos, False)
                ask(a, 'close')
                run.record('loot-access', table=table, block=expected, first=first, second=second, reopened=0)
