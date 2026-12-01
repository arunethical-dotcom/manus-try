#!/usr/bin/env python3
"""Holdfast kennels: the user's five-stall lean-to kennel against its own stone back wall
(art/source/keep/kennels/kennels_joined.png, 1641 x 748): half-doors with strap hinges and bolts, straw bedding.

Placed against the inside of the north curtain wall, east of the Holdfast and north of its drawbridge landing, so the
hounds are kept by the Holdfast's gate (the master plan keeps hounds by the north gate) and the lean-to has a wall
behind it, as a lean-to should.
Scale: 345 px wide -> each half-door is ~32 px tall (a hound's gate, a little over half Kael), the eaves ~84 px.
Collision: the ground footprint (bottom 30 px); z_line: its middle.

    python3 tools/kennels_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/kennels/kennels_joined.png')
W_GAME = 520                             # x1.5
BASE_X, BASE_Y = 4420, 1497            # inside the north wall, east of the Holdfast
FOOT = 30


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'kennels.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': 'Kennels', 'image': 'res://art/game/keep/kennels.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'kennels')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['kennels'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['kennels']
    print('kennels', k['pos'], k['size'], 'z_line', k['z_line'])
