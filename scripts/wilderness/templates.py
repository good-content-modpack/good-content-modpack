"""Original single-piece finds. Each string is a horizontal slice, north first.
Rows separated by spaces run west to east. '.' leaves the world unchanged.
@ = visible barrel, % = inset barrel with visible lid, never a buried puzzle.
"""
from pathlib import Path
import gzip
import struct

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / 'datapacks/wilderness_finds'
DATA = PACK / 'data/good_content'

# Keep this palette cheap to salvage. No machines, live hives, lights or spawners.
PALETTE = {
    'a': 'air', 'd': 'coarse_dirt', 'g': 'grass_block', 'r': 'rooted_dirt', 'p': 'podzol',
    'k': 'cobblestone', 'm': 'mossy_cobblestone', 'i': 'andesite', 'q': 'tuff',
    'c': 'cracked_stone_bricks', 'b': 'mossy_stone_bricks', 's': 'cobblestone_slab',
    'S': 'mossy_cobblestone_slab', 'B': 'stone_brick_slab', 'M': 'moss_block',
    'h': 'moss_carpet', 'e': 'immersive_weathering:oak_leaf_pile[layers=1]',
    'f': 'fern', 'j': 'grass', 'u': 'azure_bluet', 'y': 'dandelion', 'w': 'cobweb',
    'F': 'campfire[lit=false,facing=west]', 'v': 'farmersdelight:canvas_rug',
    't': 'quark:thatch_slab', 'T': 'quark:thatch', 'P': 'quark:spruce_post[axis=y]',
    'A': 'quark:oak_post[axis=y]', 'L': 'spruce_log', 'l': 'oak_log',
    'X': 'spruce_log[axis=x]', 'Z': 'oak_log[axis=z]', 'x': 'stripped_oak_log[axis=x]',
    'D': 'dark_oak_planks', 'o': 'oak_slab', 'O': 'spruce_slab', 'E': 'dark_oak_slab',
    'R': 'spruce_trapdoor[facing=south,open=false]', 'H': 'oak_trapdoor[facing=east,open=false]',
    '<': 'spruce_trapdoor[facing=west,open=true]', '>': 'spruce_trapdoor[facing=east,open=true]',
    'I': 'oak_trapdoor[facing=north,open=true]', 'U': 'oak_trapdoor[facing=south,open=true]',
    'W': 'white_wool', 'G': 'gray_wool', 'Y': 'yellow_terracotta', 'N': 'brown_terracotta',
    'C': 'red_terracotta', 'J': 'light_gray_carpet', 'K': 'brown_carpet',
    'z': 'blackstone', 'n': 'cobbled_deepslate', 'Q': 'cobbled_deepslate_slab',
    '1': 'stone_button[face=floor,facing=east]', '2': 'oak_button[face=floor,facing=north]',
    '@': 'barrel[facing=up,open=false]',
    '!': 'red_wool', '~': 'red_carpet', '|': 'dark_oak_fence',
    '#': 'mud_bricks', '_': 'mud_brick_slab', '+': 'pointed_dripstone[thickness=tip,vertical_direction=up]',
    'V': 'spruce_leaves[persistent=true]', '3': 'hay_block[axis=y]',
    '4': 'white_terracotta', '5': 'black_wool', '6': 'polished_basalt[axis=y]',
    '7': 'dark_oak_log[axis=y]', '8': 'stripped_dark_oak_log[axis=x]',
}

# The abandoned places vary in plan, state of collapse and orientation, not just tint.
# Captions are for review only; they are not in-game labels.
DESIGNS = {
    'bivouac': [
        ('Last embers', 'LXXPj <v@>. .v.e. j1F.s ...h.', 'PWGP. w.... ..... ..... .....', 'ttot. ..... ..... ..... .....'),
        ('Torn awning', '.f... PGWL. PvvPj .%1F. ...e.', '..... P.wL. P..P. ..... .....', '..... oooo. xx.x. ..... .....'),
        ('Cold bed', '.mStf .@vL. .v.K. h..F1', '.h... ...R. ..... .....'),
    ],
    'handcart': [
        ('Split axle', '.III. <DDD> .DDD. .O.E. .O..j ..e..', '..... .Kht. .U@.. ..... ..... .....'),
        ('Overturned', '.h... .XDD. jXDDI .XDD. .O..e ...%1', '..... .w<>. ..<.. ..<>. ..... .....'),
        ('Broken shafts', '.II.. <DD>. .DD.j .O.O. .O..f', '..... .hT.. .@U.. ..... .....'),
    ],
    'woodcutters': [
        ('The sawing block', '.XXXf .XXX. .e.e. l..@L .f..h', '.XXh. .h... ..... h.... .....'),
        ('Oak rounds', 'ZZ.j. ZZl.. ZZ..L ..%2. ...e.', '..... Zw... Z.... ..... .....'),
        ('Cleft timber', 'f...L .xxx. .XXX. ..h.. @.l.e', '....e ..XX. .x.h. ..... .....'),
    ],
    'prospector': [
        ('Trial cut', 'mqni. LQQ@L .1..s ..F.j', 'sQs.. Lw..L ..... .....', '..... XX.XX ..... .....'),
        ('Spoil heap', 'iQ.n. nqns. .q%1. ..s..', '..... Qis.. ..... .....'),
        ('Survey cairn', '...s. .nki. .Qq.. .@.1.', '..... .Qi.. ..... .....', '..... ..s.. ..... .....'),
    ],
    'blind': [
        ('Fallen screen', '.XXXf PLMLP .v@O. .f..e', '..h.. PEOPP ..... .....', '..... P..wP ..... .....'),
        ('The lookout', 'PXXXA ODDDO P..%P .j.h.', 'Ph..A .vEJ. P...P .....', 'ot..t ..... ..... .....'),
    ],
    'forager': [
        ('Wilted herbs', 'f..t. .ATLA .@v.. .u.yu', '..... .AwhA ..... .....', '..... .tt.o ..... .....'),
        ('Thorn shelter', '..eh. .LXXL .v.@. .u.f.', '..... .L.hL ..... .....', '..... .toot ..... .....'),
        ('Basket trail', '.y..f .Tt.. l.v%2 .ue..', '..... .t... ..... .....'),
    ],
    'apiary': [
        ('Empty skeps', '.yyy. AXXXA ..@.. .u.y.', '..... .T.T. ..... .....', '..... .R.R. ..... .....'),
        ('Sunken hives', '.u..y .LT.L .t.h. ..%2. .y..u', '..... .Rt.w ..... ..... .....'),
    ],
    'charcoal': [
        ('Smothered kiln', '.sQ.. .nzn. LnznL .sQ@. ..1j.', '..... .QnQ. hQhQe ..... .....', '..... ..Q.. ..... ..... .....'),
        ('Ash ring', '.XnX. .zFz. .nnQ. .1%..', '...h. .Q.Q. .QQ.. .....'),
    ],
    'shrine': [
        ('The red lintel', '..fj. .bcm. .S@S. .uB..', '..... .cCb. ..... .....', '..... .BhB. ..... .....'),
        ('Wayside offering', '..m.. .mcS. ..%.. .u.j.', '..S.. .hY.. ..... .....', '..... ..B.. ..... .....'),
        ('Split idol', '.cm.b .S..S ..@.. .h1..', '.Nc.c ..... ..... .....', '.B..h ..... ..... .....'),
    ],
    'fishing': [
        ('Net mender', '.OOP. A@DPA .v.H. .e...', '...P. ..wP. ..... .....', '...O. ...O. ..... .....'),
        ('Drying rack', 'A..IA .H.O. .%2.. .j...', 'Aw.wA ..... ..... .....', 'xx.xx ..... ..... .....'),
    ],
    'supplies': [
        ('Dropped bundle', 'he. .@T ..R', '... ..K ...'),
        ('Trail marker', '.s. m%1 .e.', '... S.. ...'),
    ],
    'cellar': [
        ('Sunken threshold', 'mcbSm c..%s b.R.. S.B.h .j...', 'Shm.. B.... h.... ..... .....'),
        ('Crumbling steps', '..SS. .bckm .m.@b .B.Oc ..h.S', '..... ..BhS .S..b ....h .....'),
    ],
}

CAMP = 'takesapillage:chests/villager_campsite/'
VILLAGE = 'minecraft:chests/village/village_'
LOOT = dict(bivouac=CAMP+'tent', handcart=CAMP+'tradepost', woodcutters=CAMP+'storage',
            prospector=VILLAGE+'mason', blind=VILLAGE+'fletcher', forager='artifacts:chests/campsite_barrel',
            apiary=CAMP+'market', charcoal=CAMP+'abandoned', shrine=CAMP+'abandoned',
            fishing=VILLAGE+'fisher', supplies=CAMP+'storage', cellar=CAMP+'abandoned')


def layout(layers):
    """Sparse footprint. Supply the soil below each detail, not a square cutout."""
    blocks = {}
    for y, layer in enumerate(layers, 1):
        for z, row in enumerate(layer.split()):
            for x, char in enumerate(row):
                if char == '.':
                    continue
                if y == 1:
                    blocks[x, 0, z] = 'g' if char in 'jfuy' else 'rddp'[(3*x+z) % 4]
                if char == '%':
                    assert y == 1
                    blocks[x, 0, z] = '@'
                    char = 'a'
                blocks[x, y, z] = char
    assert list(blocks.values()).count('@') == 1
    return blocks


def state(char):
    name, _, properties = PALETTE[char].partition('[')
    result = {'Name': name if ':' in name else 'minecraft:'+name}
    if properties:
        result['Properties'] = dict(pair.split('=') for pair in properties[:-1].split(','))
    return result


class FloatTag(float):
    """Single-precision equipment drop chances, unlike double entity positions."""


# Entity positions are doubles; persistence flags are bytes (bool precedes int).
def encode(value):
    if isinstance(value, str):
        return 8, struct.pack('>H', len(value)) + value.encode('ascii')
    if isinstance(value, bool):
        return 1, struct.pack('>b', value)
    if isinstance(value, FloatTag):
        return 5, struct.pack('>f', value)
    if isinstance(value, float):
        return 6, struct.pack('>d', value)
    if isinstance(value, int):
        return 3, struct.pack('>i', value)
    if isinstance(value, list):
        elements = list(map(encode, value))
        kind = elements[0][0] if elements else 10
        assert all(tag == kind for tag, _ in elements)
        return 9, struct.pack('>Bi', kind, len(elements)) + b''.join(payload for _, payload in elements)
    out = bytearray()
    for key, item in value.items():
        tag, payload = encode(item)
        out.extend(bytes([tag])+encode(key)[1]+payload)
    return 10, bytes(out)+b'\0'


def stable_gzip(raw):
    # Python 3.11–3.12 can copy zlib's platform OS byte when mtime is zero.
    # The reviewed .nbt files identify the OS as unknown and use gzip level 9.
    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    return packed[:9] + b'\xff' + packed[10:]


def template(family, layers, guard=None):
    blocks = layout(layers)
    entities = []
    if guard:
        # A single self-contained spawn, with support and headroom even on a slope.
        for x in (2, 3):
            for z in (3, 4):
                blocks[x, 0, z] = 'd'
                for y in (1, 2, 3):
                    assert (x, y, z) not in blocks
                    blocks[x, y, z] = 'a'
        entities.append(dict(pos=[3.0, 1.0, 4.0], blockPos=[3, 1, 4],
                             nbt=dict(PersistenceRequired=True, **guard)))
    keys = sorted(set(blocks.values()))
    entries = []
    for pos, char in sorted(blocks.items(), key=lambda e: (e[0][1], e[0][0], e[0][2])):
        entry = {'pos': list(pos), 'state': keys.index(char)}
        if char == '@':
            entry['nbt'] = {'id': 'minecraft:barrel', 'LootTable': LOOT[family]}
        entries.append(entry)
    nbt = dict(DataVersion=3465, size=[max(axis)+1 for axis in zip(*blocks)],
               palette=list(map(state, keys)), blocks=entries, entities=entities)
    return stable_gzip(b'\x0a\x00\x00'+encode(nbt)[1])
