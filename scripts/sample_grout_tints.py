"""Bake aggregate tints from item-model textures. Supply client.jar and the three palette mods' jars."""
from contextlib import ExitStack
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def path(id_, kind, ext):
    ns, _, name = id_.rpartition(':')
    return f'assets/{ns or "minecraft"}/{kind}/{name}.{ext}'


def model_textures(block, assets):
    model = block.replace(':', ':item/')
    textures = {}
    visited = set()
    while model:
        p = path(model, 'models', 'json')
        if p in visited:
            raise ValueError(f'{block}: cyclic model parent at {model}')
        visited.add(p)
        data = json.loads(assets[p].read(p))
        for k, v in data.get('textures', {}).items():
            textures.setdefault(k, v)
        model = data.get('parent')
        if model in ('builtin/generated', 'minecraft:builtin/generated'):
            break
    return textures


def texture_reference(block, textures, key):
    visited = set()
    while True:
        if key in visited:
            raise ValueError(f'{block}: cyclic texture alias at #{key}')
        visited.add(key)
        ref = textures[key]
        if not ref.startswith('#'):
            return ref
        key = ref[1:]


def color(block, assets):
    from PIL import Image, ImageStat

    textures = model_textures(block, assets)

    def texture(key):
        ref = texture_reference(block, textures, key)
        p = path(ref, 'textures', 'png')
        with Image.open(io.BytesIO(assets[p].read(p))) as image:
            im = image.convert('RGBA')
        return im.crop((0, 0, im.width, min(im.height, im.width)))

    for key in ('all', 'side', 'base', 'particle', 'top', 'layer0', 'end', 'texture'):
        if key not in textures:
            continue
        im = texture(key)
        if 'mask' in textures:
            im.alpha_composite(texture('mask'))
        rgb = ImageStat.Stat(im.convert('RGB'), im.getchannel('A')).mean
        return '#' + ''.join(f'{round(c):02x}' for c in rgb)
    raise ValueError((block, textures))


def main(filenames):
    root = Path(__file__).resolve().parents[1]
    assets = {}
    with ExitStack() as stack:
        for filename in filenames:
            archive = stack.enter_context(ZipFile(filename))
            assets.update((p, archive) for p in archive.namelist() if p.startswith('assets/'))
        palette = json.loads((root / 'kubejs/data/kubejs/tags/items/grout_linings.json').read_text())['values']
        out = {block: color(block, assets) for block in palette}
    (root / 'kubejs/config/grout_tints.json').write_text(json.dumps(out, indent=2) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
