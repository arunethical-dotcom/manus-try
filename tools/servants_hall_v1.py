#!/usr/bin/env python3
"""Servants' hall: the user's long half-timbered hall (art/source/keep/servants_hall/servants_hall_joined.png,
2128 x 706): bunks and the servants' table, hearth and chimney at the east end (hence the blank east bay).

The master plan puts the laundry and the servants' hall in one box below the service court; the washhouse takes its
east end, so the hall stands west of the court's south gateway (the gateway's way south is kept clear), on the
steward's side, facing south. The throne hall reaches further north than the plan's box, so the row sits higher.
Scale: 755 px wide -> the door leaf is ~88 px tall, the same as the storehouse and washhouse door leaves.
Collision: the ground footprint (the plinth, bottom 36 px); z_line: its middle.

    python3 tools/servants_hall_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/servants_hall/servants_hall_joined.png')
W_GAME = 1135                            # x1.5
BASE_X, BASE_Y = 4840, 2495            # west of the court gateway, laundry/steward row (master plan)
FOOT = 54


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'servants_hall.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': "Servants' Hall", 'image': 'res://art/game/keep/servants_hall.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'servants_hall')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['servants_hall'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['servants_hall']
    print('servants_hall', k['pos'], k['size'], 'z_line', k['z_line'])
