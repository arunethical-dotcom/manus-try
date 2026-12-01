#!/usr/bin/env python3
"""Hay barn: the user's thatched hay barn with closed cart doors (art/source/keep/hay_barn/hay_barn_joined.png,
1464 x 916): loft hatch under a little thatched hood, sheaves at the base.

Not a master-plan room (the plan keeps hay in the service court): it serves the Royal Stable, so it stands just north of
the stable in the south-west, doors facing south toward the stable yard.
Scale: 366 px wide -> the cart doors are ~105 px tall, four times Kael, a size a hay cart fits through.
Collision: the ground footprint (the plinth, bottom 34 px); z_line: its middle.

    python3 tools/hay_barn_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/hay_barn/hay_barn_joined.png')
W_GAME = 550                             # x1.5: storeys match the big halls (~160 px)
BASE_X, BASE_Y = 1365, 4335            # just north of the Royal Stable, centred over it
FOOT = 34


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'hay_barn.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2] = img[h - FOOT:h - 2, :, 3] > 0
    return {'name': 'Hay Barn', 'image': 'res://art/game/keep/hay_barn.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'hay_barn')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['hay_barn'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['hay_barn']
    print('hay_barn', k['pos'], k['size'], 'z_line', k['z_line'])
