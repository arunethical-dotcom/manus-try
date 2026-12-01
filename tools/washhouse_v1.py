#!/usr/bin/env python3
"""Washhouse: the user's half-timbered laundry (art/source/keep/washhouse/washhouse_joined.png, 1314 x 916): copper
chimney, steam louvre over the door, drying line in front.

Placed where the master plan has the laundry: below the service court, east of its south gateway (kept clear), facing
south. The throne hall now reaches further north than the plan's box, so it sits at the box's top.
Scale: 448 px wide -> the door is ~92 px tall, the same as the storehouse and barracks doors. Slate already matches.
Collision: the ground footprint (plinth and drying-line posts, bottom 42 px); z_line: its middle.

    python3 tools/washhouse_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/washhouse/washhouse_joined.png')
W_GAME = 717                             # x1.6
BASE_X, BASE_Y = 6000, 2570            # laundry spot (master plan), bottom-left of the sprite
FOOT = 67


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'washhouse.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': 'Washhouse', 'image': 'res://art/game/keep/washhouse.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'washhouse')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['washhouse'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['washhouse']
    print('washhouse', k['pos'], k['size'], 'z_line', k['z_line'])
