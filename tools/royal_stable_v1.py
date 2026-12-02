#!/usr/bin/env python3
"""Royal Stable: the user's dutch-door stable (art/source/keep/royal_stable/royal_stable_joined.png, 2134 x 694)
placed in the lower ward on the grass block east of the main gate road, facing south onto the ward path, near the
gate as a stable should be.

Scale: 0.42 -> 900 x 293 (matches the waiting gallery); a stall door is ~78 px (3 x Kael): a horse stands taller and wider than a man, so the
stall doors are larger than the Kingsguard hall's man-sized door.
Collision: the building's ground footprint (bottom 36 px of the sprite, between the end walls); the path in front
stays free. z_line: the footprint's middle.

    python3 tools/royal_stable_v1.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/royal_stable/royal_stable_joined.png')
W_GAME = 1440                            # x1.6: storeys match the big halls (~160 px)
BASE_X, BASE_Y = 1160, 4200            # west ward, north of the barracks row, clear of the west wall
FOOT = 100


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [BASE_X, BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'royal_stable.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 2, 6:w - 6] = True
    return {'name': 'Royal Stable', 'image': 'res://art/game/keep/royal_stable.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'royal_stable')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['royal_stable'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['royal_stable']
    print('royal_stable', k['pos'], k['size'], 'z_line', k['z_line'])
