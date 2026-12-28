"""Review a stopped disposable survey. Never modifies the world or opens a container."""
import argparse
from collections import Counter
import csv
from itertools import combinations
import json
import math
from pathlib import Path
import sys
import zlib
from PIL import Image, ImageDraw, ImageFont
from generate import INDEX, MIDGARD, HABITAT, EXTRA, GRIDS, PREFIX, SPACING, TAG_ADDITIONS, WEIGHTS, files
from templates import ROOT, DESIGNS, LOOT
sys.path.insert(0, str(ROOT/'scripts'))
from structure_loot_inputs import NbtReader


def saved_barrel(server, row):
    x, y, z = map(int, row[2:5])
    # The disposable Forge server uses standard zlib Anvil chunks. Read only after save/stop.
    with (server/f'world/region/r.{x//512}.{z//512}.mca').open('rb') as f:
        f.seek((x//16%32 + 32*(z//16%32))*4)
        sector = int.from_bytes(f.read(3),'big')
        if sector < 2:
            raise ValueError('missing saved chunk')
        f.seek(sector*4096)
        length = int.from_bytes(f.read(4),'big')
        if f.read(1) != b'\x02':
            raise ValueError('expected inline zlib chunk')
        chunk = NbtReader(zlib.decompress(f.read(length-1))).root()
    return verify_saved_barrel(chunk, row, (x, y, z))


def verify_saved_barrel(chunk, row, position):
    observed = row[6].partition('[')[0]
    boxes = [box for box in chunk['block_entities'] if (box['x'], box['y'], box['z']) == position]
    ids = [box.get('id') for box in boxes]
    if observed != 'Block{minecraft:barrel}' or ids != ['minecraft:barrel']:
        raise ValueError(f'expected ordinary vanilla barrel at {position}: block={observed}, saved block entities={ids}')
    if chunk['Status'] != 'minecraft:full' or boxes[0].get('LootTable') != LOOT[row[1].removeprefix(PREFIX)]:
        raise ValueError(f'unexpected saved cache at {position}: {row}')
    return ids[0]


def verify_registry(rows, land, output):
    grids = {r[1]:r[2:] for r in rows if r[0]=='grid'}
    habitats = {r[1]:set(r[2].strip('[]').split(', ')) for r in rows if r[0]=='habitat'}
    templates = {r[1]:r[2:] for r in rows if r[0]=='template'}
    issues = []
    for name, values in {**SPACING, **{PREFIX+k:v[:2] for k,v in GRIDS.items()}}.items():
        if name not in grids or tuple(map(int,grids[name][:2])) != values:
            issues.append(name+' grid')
        elif name in WEIGHTS:
            weights = {name.split(':')[0]+':'+k+'='+str(v) for k,v in WEIGHTS[name].items()}
            if set(grids[name][2].strip('[]').split(', ')) != weights:
                issues.append(name+' weights')
    for path, data in files():
        if 'structure_set' not in path.parts:
            continue
        key = PREFIX+path.stem
        weights = {f"{s['structure']}={s['weight']}" for s in data['structures']}
        if key not in grids or set(grids[key][2].strip('[]').split(', ')) != weights:
            issues.append(key+' weights')
    for name, variants in DESIGNS.items():
        if habitats.get(PREFIX+name) != HABITAT[name]:
            issues.append(name+' habitat')
        for i in range(1,len(variants)+1):
            key = PREFIX+name+'_'+str(i)
            if key not in templates or templates[key][0]!='1' or LOOT[name] not in templates[key][1]:
                issues.append(key+' template')
    for name, item in land.items():
        expected = TAG_ADDITIONS.get(item['biomes'].lstrip('#'), set()) | EXTRA.get(name,set())
        if name not in habitats or not expected <= habitats[name]:
            issues.append(name+' missing habitat: '+str(sorted(expected-habitats.get(name,set()))))
    with (output/'habitats.csv').open('w') as f:
        writer = csv.writer(f)
        writer.writerow(['structure',*sorted(MIDGARD),'vanilla'])
        for name, biomes in sorted(habitats.items()):
            if name in land or name.startswith(PREFIX):
                writer.writerow([name,*[int(b in biomes) for b in sorted(MIDGARD)],
                                 ';'.join(sorted(b for b in biomes if b.startswith('minecraft:')))])
    return issues


def draw_map(output, side, seed, biomes, sites, report):
    image = Image.new('RGB',(1460,1090),'#151f20')
    draw = ImageDraw.Draw(image)
    def text(x,y,label,size=22,color='#e4e8da'):
        draw.text((x,y),str(label),font=ImageFont.truetype('LiberationSans-Regular.ttf',size),fill=color)
    text(34,15,'Wilderness   /   Overworld survey',40)
    text(36,69,f'Seed {seed}    •    {side} × {side} chunks    •    north up    •    dots are starts, not sightlines',21,'#abc9b2')
    scale = 930 / side
    def point(x,z):
        return round(36 + scale*(x+side/2+.5)),round(119 + scale*(z+side/2+.5))
    for (x,z),biome in biomes.items():
        u,v = point(x,z)
        color = '#315669' if any(s in biome for s in ['ocean','river']) and biome not in MIDGARD else (
            '#355347' if biome in MIDGARD else '#404238')
        draw.rectangle((u-scale/2,v-scale/2,u+scale/2,v+scale/2),fill=color)
    for k in range(5):
        p = round(k*930/4)
        draw.line((36,119+p,966,119+p),fill='#597061')
        draw.line((36+p,119,36+p,1049),fill='#597061')
    colors = {'new':'#f4ca76','N':'#bae4cd','H':'#ec8071','?':'#c2a8dd'}
    for x,z,kind,tier in sites:
        u,v = point(x,z)
        r = {'W':5,'C':6,'M':8,'L':11,'E':14}[tier]
        draw.ellipse((u-r,v-r,u+r,v+r),fill=colors[kind],outline='#161e1b',width=2)
    text(1005,114,'Surface starts',31)
    y=173
    for k,label in [('new','Original finds'),('N','Other neutral'),('H','Likely hostile'),('?','Uncertain')]:
        text(1007,y,f'{report["starts"].get(k,0):3d}     {label}',25,colors[k]); y+=39
    text(1008,355,'Larger dot = larger visual footprint',21)
    text(1005,429,'Find distribution',31)
    text(1008,487,f'{report["finds_per_km2"]:.1f} starts / km²')
    text(1008,528,f'{report["near_pairs"]} pairs within 96 blocks')
    text(1008,569,f'{report["sampled"]} saved barrels inspected')
    text(1008,610,f'{report["clear_above"]} clear directly above')
    text(1005,700,'Biome sample   /   Y 96',28)
    for i,(c,s) in enumerate([('#355347','Midgard'),('#404238','Other terrain'),('#315669','Ocean / river')]):
        y=758+41*i
        draw.rectangle((1009,y,1033,y+24),fill=c);text(1050,y-1,s)
    text(1008,948,'Grid interval: '+str(side*4)+' blocks')
    text(1008,995,'Disposable world • no player routes',20,'#abc9b2')
    image.save(output/'landscape.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sites',type=Path)
    parser.add_argument('--baseline',action='store_true')
    args = parser.parse_args()
    out = ROOT/'build/wilderness-review'/args.sites.resolve().parents[1].name
    out.mkdir(parents=True,exist_ok=True)
    with args.sites.open() as f:
        rows = list(csv.reader(f,delimiter='\t'))
    if not rows or rows[0][0]!='survey' or rows[-1][0]!='done':
        raise ValueError('incomplete survey')
    side,seed = map(int,rows[0][1:])
    biomes = {(int(r[1]),int(r[2])):r[3] for r in rows if r[0]=='biome'}
    if len(biomes)!=side**2 or int(rows[-1][1])!=side**2:
        raise ValueError('missing chunk samples')
    with INDEX.open() as f:
        land = {r['structure']:r for r in csv.DictReader(f) if r['scope']=='land'}
    issues = [] if args.baseline else verify_registry(rows,land,out)
    sites = []
    cache = [r for r in rows if r[0]=='cache']
    for row in rows:
        if row[0]=='found' and row[2]!='1':
            issues.append('barrel count: '+str(row))
        if row[0]!='start':
            continue
        name = row[1]
        if name.startswith(PREFIX):
            kind,tier = 'new','W'
        elif name in land:
            kind,tier = land[name]['risk'], land[name]['impact']
        else:
            continue
        sites.append((int(row[2]),int(row[3]),kind,tier))
    finds = [(x,z) for x,z,k,_ in sites if k=='new']
    if len(finds)!=int(rows[-1][2]):
        raise ValueError('missing start records')
    # Parallel east-west transects 64 blocks apart. Use chunk centres, not true sight lines.
    routes = list(range(-side//2+2,side//2,4))
    gaps = []
    passes = 0
    for z in routes:
        stops = sorted(x*16+8 for x,t in finds if abs(t-z)*16 <= 30)
        passes += len(stops)
        edges = [-side*8,*stops,side*8]
        gaps += [b-a for a,b in zip(edges,edges[1:])]
    def region(biome):
        if biome in MIDGARD:
            return 'midgard'
        if 'ocean' in biome or 'river' in biome:
            return 'water'
        return 'vanilla' if biome.startswith('minecraft:') else 'other'
    regions = Counter(region(b) for b in biomes.values())
    regional = {name:dict(chunks=count, starts=Counter(k for x,z,k,_ in sites if region(biomes[x,z])==name))
                for name,count in sorted(regions.items())}
    if not args.baseline and not cache:
        issues.append('no fully generated barrels sampled')
    if any(len(r)<6 or int(r[5])<=-64 for r in rows if r[0]=='ray'):
        issues.append('missing or invalid sightline surface')
    report = dict(seed=seed, chunks=side**2, starts=Counter(k for _,_,k,_ in sites), by_region=regional,
        tiers=Counter(t for *_,t in sites), finds_per_km2=len(finds)/(side*.016)**2,
        near_pairs=sum(math.dist(a,b)*16<=96 for a,b in combinations(finds,2)),
        transect_passes_per_km=passes/(len(routes)*side*.016), longest_transect_gap=max(gaps),
        sampled=len(cache), saved=Counter(saved_barrel(args.sites.parent,r) for r in cache),
        supported=sum(r[8] not in {'Block{minecraft:air}', 'Block{minecraft:cave_air}'} and
                      'water}' not in r[8] for r in cache),
        clear_above=sum(r[7]=='Block{minecraft:air}' for r in cache),
        sampled_biomes=Counter(r[5] for r in cache),
        direct_rays=Counter(f'{abs(int(r[2]))}:{r[3]}' for r in rows if r[0]=='ray'),issues=issues)
    print(json.dumps(report,indent=2))
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    draw_map(out,side,seed,biomes,sites,report)
    print(out)
    if issues:
        raise SystemExit('review failed; see issues')


if __name__=='__main__':
    main()
