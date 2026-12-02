#!/usr/bin/env python3
"""Kingsguard hall: the user's clean three-piece art (art/source/keep/kingsguard/kingsguard_hall_joined.png,
1358 x 3229) placed in the outer ward east of the Barracks (plan: lower ward), on the grass block between the
Barracks and the south gate.

Scale: the cobbled ring round the tower is the full image width; in the plan-built prototype that ring is 228 px
across (drum 10 tiles + 34 px apron), so the art is drawn 228 px wide (x 0.168): storeys ~80 px, the door ~2 x Kael.
Collision: the drum + stair turret foot (an ellipse on the ground plane); the steps and the ring stay walkable.
z_line: the ring's centre line, so Kael passes behind the tower north of it and in front of it south of it.

    python3 tools/kingsguard_v1.py      # writes art/game/keep/kingsguard_hall*.png + the json entry
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/kingsguard/kingsguard_hall_joined.png')
W_GAME = 493                             # height matches the Maester's Rookery (~1173 px)
RING_CY = 2645                    # centre of the cobbled ring, source px
DRUM = (104, 1279)                # drum + turret span at the foot, source px
RING_CX_WORLD, RING_CY_WORLD = 8270, 4827   # east side of the outer ward (master plan)


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    s = w / src.shape[1]
    pos = [round(RING_CX_WORLD - w / 2), round(RING_CY_WORLD - RING_CY * s)]
    Image.fromarray(img).save(os.path.join(OUT, 'kingsguard_hall.png'))
    cx, cy = (DRUM[0] + DRUM[1]) / 2 * s, RING_CY * s
    rx, ry = (DRUM[1] - DRUM[0]) / 2 * s, 26
    yy, xx = np.mgrid[0:h, 0:w]
    mask = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    return {'name': 'Kingsguard Hall', 'image': 'res://art/game/keep/kingsguard_hall.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': round(pos[1] + cy),
            'shadow': bake_shadow(img, pos, 'kingsguard_hall')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['kingsguard_hall'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['kingsguard_hall']
    print('kingsguard_hall', k['pos'], k['size'], 'z_line', k['z_line'])
