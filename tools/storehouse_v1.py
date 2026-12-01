#!/usr/bin/env python3
"""Storehouse: the user's three-bay cobalt storehouse (art/source/keep/storehouse/storehouse_joined.png, 1705 x 744),
three separate stores under one roof with stone firebreak ribs between them.

Placed where the master plan has the larder: north-centre, east of the service court and above the kitchens, facing
south onto the ward paths.
Scale: 680 px wide -> each door is ~92 px tall, the same as the Barracks and Armory's single doors, so the two
cobalt-roofed stone buildings read at one scale. Slate already matches the keep (no recolour).
Collision: the ground footprint (the plinth, bottom 48 px of the sprite); z_line: its middle.

    python3 tools/storehouse_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/storehouse/storehouse_joined.png')
W_GAME = 1090                            # x1.6
BASE_X, BASE_Y = 6819, 2318            # larder spot (master plan), bottom-left of the sprite
FOOT = 77


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'storehouse.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': 'Storehouse', 'image': 'res://art/game/keep/storehouse.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'storehouse')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['storehouse'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['storehouse']
    print('storehouse', k['pos'], k['size'], 'z_line', k['z_line'])
