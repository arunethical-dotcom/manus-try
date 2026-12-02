#!/usr/bin/env python3
"""The Hand's offices round the Court of the Hand (data/east_layout.json), from the user's generated art
(art/source/keep/<name>/<name>_joined.png, keyed off magenta, alpha hardened).

Scale: each sprite is scaled so its door matches the doors already in the game (~85-92 px; Kael 26 px); the council
chamber and archive show no door to the camera (theirs face the court), so they are scaled to their plan footprint.
Place: bottom centre on the south edge of the plan spot.
Collision: the sprite's ground footprint, the bottom FOOT fraction of its height (more for the deep buildings).

    python3 tools/east_buildings_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SX, SY = 11072 / 1794, 6640 / 1066
# key: (display name, layout id, scale, footprint fraction, dx, dy)
B = {
    'hand_tower':       ("Tower of the Hand", 'hand', 0.82, 0.30, 0, 0),    # door ~87 px
    'council_chamber':  ("Small Council Chamber", 'coun', 0.62, 0.50, 0, 0),
    'spymasters_house': ("Spymaster's House", 'spy', 0.62, 0.30, -70, 0),    # door ~80 px
    'archive_vault':    ("Archive Vault", 'arch', 0.66, 0.45, -40, -90),
    'maesters_rookery': ("Maester's Rookery", 'maes', 0.80, 0.24, -30, 0),    # door ~80 px
    # kitchens: between the storehouse and the Great Hall, centred over the Great Hall so the serving door (south)
    # opens straight toward it; door ~88 px
    'kitchens':         ("Kitchens and Bakehouse", 'kitch', 0.53, 0.24, -360, -40),
}


def spot(g, shape):
    if shape == 'r':
        x, y, w, h = g
        return (x + w / 2) * SX, (y + h) * SY
    cx, cy, r = g
    return cx * SX, (cy + r * 0.75) * SY


def build_one(key, OUT, scaled, polys, bake_shadow, layout):
    name, lid, sc, foot, dx, dy = B[key]
    b = next(v for v in layout['buildings'] if v['id'] == lid)
    src = np.array(Image.open(os.path.join(ROOT, f'art/source/keep/{key}/{key}_joined.png')).convert('RGBA'))
    img = scaled(src, round(src.shape[1] * sc))
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    cx, by = spot(b['geom'], b['shape'])
    pos = [round(cx - w / 2 + dx), round(by - h + dy)]
    Image.fromarray(img).save(os.path.join(OUT, f'{key}.png'))
    F = round(h * foot)
    mask = np.zeros((h, w), bool)
    mask[h - F:h - 2] = img[h - F:h - 2, :, 3] > 0
    return {'name': name, 'image': f'res://art/game/keep/{key}.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - F // 2,
            'shadow': bake_shadow(img, pos, key)}


def build_all(data, OUT, scaled, polys, bake_shadow):
    layout = json.load(open(os.path.join(ROOT, 'data/east_layout.json')))
    for k in B:
        data[k] = build_one(k, OUT, scaled, polys, bake_shadow, layout)


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    build_all(data, g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    for k in B:
        print(k, data[k]['pos'], data[k]['size'], 'z', data[k]['z_line'])
