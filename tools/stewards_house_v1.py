#!/usr/bin/env python3
"""Steward's house: the user's two-storey jettied townhouse (art/source/keep/stewards_house/stewards_house_joined.png,
1186 x 1102): stone door surround with a lock and strap hinges, outside chimney stack on the east gable.

The master plan's steward's room sits west of the laundry/servants' row below the service court; the steward holds
the supply-gate key, so his house stands at the west end of that row, beside the servants' hall, facing south.
Scale: 445 px wide -> the door leaf is ~90 px tall, the same as the servants' hall, washhouse and storehouse doors.
Collision: the ground footprint (the plinth, bottom 40 px); z_line: its middle.

    python3 tools/stewards_house_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/stewards_house/stewards_house_joined.png')
W_GAME = 665                             # x1.5
BASE_X, BASE_Y = 4165, 2495            # west end of the servants' row (master plan: steward)
FOOT = 60


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'stewards_house.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': "Steward's House", 'image': 'res://art/game/keep/stewards_house.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'stewards_house')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['stewards_house'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['stewards_house']
    print('stewards_house', k['pos'], k['size'], 'z_line', k['z_line'])
