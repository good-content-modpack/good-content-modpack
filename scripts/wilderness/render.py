"""Local, offline visual review of exported NBT. Requires Pillow and warm pack caches.

Resolves the blockstate/model subset used by the templates. Orthographic concept
views, not client screenshots: simulated grass tint, lighting and surrounding soil.
Textures stay local; do not ship the review images as a resource pack.
"""
import functools
import gzip
import io
import json
import math
from pathlib import Path
import sys
import tomllib
import zipfile
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageChops
from templates import ROOT, DESIGNS, DATA, state
sys.path.insert(0, str(ROOT/'scripts'))
from structure_loot_inputs import NbtReader, VANILLA

CACHE = Path.home()/'.cache/bc/packwiz-downloads'
OUT = ROOT/'build/wilderness-review'
@functools.cache
def archive(namespace):
    if namespace == 'minecraft':
        return zipfile.ZipFile(CACHE/'vanilla'/VANILLA['filename'])
    mod = {'quark': 'quark', 'farmersdelight': 'farmers-delight', 'immersive_weathering': 'immersive-weathering-forge'}[namespace]
    pin = tomllib.loads((ROOT/f'mods/{mod}.pw.toml').read_text())
    return zipfile.ZipFile(CACHE/'mods'/pin['filename'])


def read(name, kind, ext='json'):
    ns, path = name.split(':') if ':' in name else ('minecraft',name)
    raw = archive(ns).read(f'assets/{ns}/{kind}/{path}.{ext}')
    if ext == 'json':
        return json.loads(raw)
    return Image.open(io.BytesIO(raw)).convert('RGBA')


@functools.cache
def model(name):
    data = read(name,'models')
    parent = model(data['parent']) if 'parent' in data else {}
    return dict(elements=data.get('elements',parent.get('elements',[])),
                textures={**parent.get('textures',{}), **data.get('textures',{})})


def variants(block):
    definition = read(block['Name'],'blockstates')
    props = dict(type='bottom', facing='north', axis='y', half='bottom', snowy='false',
                 waterlogged='false', powered='false', open='false', lit='false',
                 north='false',south='false',west='false',east='false')
    props.update(block.get('Properties',{}))
    if 'variants' in definition:
        entries = [(dict(pair.split('=') for pair in key.split(',') if pair), value)
                   for key,value in definition['variants'].items()]
    else:
        entries = [(e.get('when',{}), e['apply']) for e in definition['multipart']]
    found = False
    for check,value in entries:
        if all(props.get(k) in str(v).lower().split('|') for k,v in check.items()):
            found = True
            yield value[0] if isinstance(value,list) else value
    if not found:
        raise ValueError(block)


def rotate(p,axis,angle,center=(8,8,8)):
    xyz = list(p)
    i,j = {'x':(1,2),'y':(2,0),'z':(0,1)}[axis]
    a,b = p[i]-center[i],p[j]-center[j]
    c,s = math.cos(math.radians(angle)),math.sin(math.radians(angle))
    xyz[i],xyz[j] = center[i]+a*c-b*s,center[j]+a*s+b*c
    return xyz


def rotate_element(point, rotation):
    axis, angle, origin = rotation['axis'], rotation['angle'], rotation['origin']
    position = rotate(point, axis, angle, origin)
    if rotation.get('rescale'):
        # FaceBakery scales the axes perpendicular to the element's rotation
        # axis about the same origin, before applying any blockstate transform.
        factor = 1 / math.cos(math.radians(22.5 if abs(angle) == 22.5 else 45))
        for coordinate in range(3):
            if coordinate != 'xyz'.index(axis):
                position[coordinate] = origin[coordinate] + (position[coordinate] - origin[coordinate]) * factor
    return position


@functools.cache
def texture(name,tint):
    img = read(name,'textures','png').crop((0,0,16,16))
    if tint:
        img = ImageChops.multiply(img,Image.new('RGBA',img.size,(148,185,93,255)))
    return img


@functools.cache
def faces(spec):
    result = []
    for variant in variants(json.loads(spec)):
        data = model(variant['model'])
        for element in data['elements']:
            a,b,c = element['from']; x,y,z = element['to']
            corners = {
                'up': ((a,y,c),(x,y,c),(a,y,z)), 'down': ((a,b,z),(x,b,z),(a,b,c)),
                'east': ((x,y,z),(x,y,c),(x,b,z)), 'west': ((a,y,c),(a,y,z),(a,b,c)),
                'south': ((a,y,z),(x,y,z),(a,b,z)), 'north': ((x,y,c),(a,y,c),(x,b,c)),
            }
            for side,face in element['faces'].items():
                t = face['texture']
                while t.startswith('#'):
                    t = data['textures'][t[1:]]
                img = texture(t,'tintindex' in face or 'leaf_pile' in spec)
                u,v,u2,v2 = face.get('uv',[0,0,16,16])
                img = img.crop((min(u,u2),min(v,v2),max(u,u2),max(v,v2)))
                if u>u2:
                    img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                if v>v2:
                    img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                img = img.rotate(-face.get('rotation',0),expand=True)
                pts = []
                for p in corners[side]:
                    if 'rotation' in element:
                        p = rotate_element(p, element['rotation'])
                    for axis in ('x','y'):
                        if axis in variant:
                            p = rotate(p,axis,-variant[axis])
                    pts.append(tuple(v/16 for v in p))
                result.append((pts,img))
    return result


def project(p,turn,elevation):
    x,y,z = rotate(p,'y',turn,(0,0,0))
    return x, z*math.sin(elevation)-y*math.cos(elevation), z*math.cos(elevation)+y*math.sin(elevation)


@functools.cache
def sprite(spec,turn,elevation):
    canvas = Image.new('RGBA',(256,256))
    layers = []
    for pts,tex in faces(spec):
        p,q,r = [project(pt,turn,elevation) for pt in pts]
        a,b = q[0]-p[0],q[1]-p[1]
        c,d = r[0]-p[0],r[1]-p[1]
        det = a*d-b*c
        if det < .00001 or not tex.width or not tex.height:
            continue
        # Map screen pixels back into the face's texture rectangle.
        x,y = 128+p[0]*80,128+p[1]*80
        u,v = tex.width/(80*det),tex.height/(80*det)
        matrix = (u*d,-u*c,u*(c*y-d*x),-v*b,v*a,v*(b*x-a*y))
        light = 1.04 if abs(b)>.001 and abs(d)>.001 else (.87 if a*d>0 and b<0 else .71)
        layers.append(((q[2]+r[2])/2,ImageEnhance.Brightness(tex).enhance(light),matrix))
    for _,img,matrix in sorted(layers,key=lambda f:f[0]):
        canvas.alpha_composite(img.transform(canvas.size,Image.Transform.AFFINE,matrix))
    return canvas


AIR = {'minecraft:air', 'minecraft:cave_air', 'minecraft:void_air'}


def view(nbt,turn=-36,pitch=28):
    blocks = {tuple(e['pos']): nbt['palette'][e['state']] for e in nbt['blocks']}
    occupied = {pos for pos, block in blocks.items() if block['Name'] not in AIR}
    w,_,l = nbt['size']
    for x in range(-1,w+1):
        for z in range(-1,l+1):
            if x in (-1,w) and z in (-1,l):
                continue
            blocks.setdefault((x,0,z),state('g'))
    angle = math.radians(pitch)
    canvas = Image.new('RGBA',(1500,1500))
    for pos in sorted(blocks,key=lambda k:project(k,turn,angle)[2]):
        block = blocks[pos]
        if block['Name'] in AIR:
            continue
        x,y,_ = project(pos,turn,angle)
        img = sprite(json.dumps(block,sort_keys=True),turn,angle)
        if pos[1]==0:
            i,_,j = pos
            shadow = sum((i+dx,1,j+dz) in occupied for dx,dz in ((1,0),(0,-1),(1,-1)))
            img = ImageEnhance.Brightness(img).enhance(1-.091*shadow)
        canvas.alpha_composite(img,(round(622+80*x),round(622+80*y)))
    return canvas.crop(canvas.getbbox())


def font(size,face='Sans-Regular'):
    return ImageFont.truetype('Liberation'+face+'.ttf',size)


def sheet(name,subtitle,tiles,cols,output):
    width=1800; cell=width//cols; height=int(cell*.76); margin=126
    canvas=Image.new('RGB',(width,margin+height*math.ceil(len(tiles)/cols)+24),'#171f20')
    draw=ImageDraw.Draw(canvas)
    draw.text((36,18),name,font=font(48,'Serif-Bold'),fill='#f1ebd4')
    draw.text((39,80),subtitle,font=font(21,'Mono-Regular'),fill='#a7c3ad')
    for i,(label,img) in enumerate(tiles):
        x,y=cell*(i%cols),margin+height*(i//cols)
        draw.rounded_rectangle((x+10,y+5,x+cell-10,y+height-6),radius=14,fill='#24302e')
        img=img.copy(); img.thumbnail((cell-52,height-65),Image.Resampling.LANCZOS)
        canvas.paste(img,(x+(cell-img.width)//2,y+8+(height-56-img.height)//2),img)
        draw.text((x+cell//2,y+height-31),label,font=font(20,'Sans-Bold'),anchor='mm',fill='#e8cb94')
    canvas.save(output)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    overview=[]; all_views=[]
    for index,(family,variants_) in enumerate(DESIGNS.items(),1):
        name=family.title(); views=[]
        for i,(title,*_) in enumerate(variants_,1):
            path=DATA/f'structures/wilderness/{family}_{i}.nbt'
            nbt=NbtReader(gzip.decompress(path.read_bytes())).root()
            image=view(nbt)
            if i==1:
                overview.append((f'{index:02}    {name}',image))
            all_views.append((title,image))
            if '--quick' not in sys.argv:
                for j,(yaw,pitch) in enumerate([(-36,28),(54,28),(144,28),(234,12)]):
                    views.append((title if j==0 else ['','Side','Reverse','Low view'][j],view(nbt,yaw,pitch)))
        if views:
            sheet(name,'GOOD CONTENT   /   WILDERNESS FINDS     +     NBT MODEL REVIEW',views,4,OUT/f'{index:02}-{family}.png')
    sheet('Wilderness finds','GOOD CONTENT    /    12 FAMILIES     +     30 VARIANTS     /     MODEL PREVIEW',overview,4,OUT/'00-index.png')
    for i in range(2):
        sheet('Field studies   /   '+str(i+1),'GOOD CONTENT    /    WILDERNESS FINDS     +     TEMPLATE VARIANTS',all_views[i*15:(i+1)*15],5,OUT/f'variants-{i+1}.png')
    print(OUT)


if __name__=='__main__':
    main()
