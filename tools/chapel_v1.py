#!/usr/bin/env python3
"""Royal Chapel (the Sept): the user's 2x2 art (art/source/keep/chapel/chapel_joined.png, 2170 x 3072) placed on
the east lawn of the outer ward, between the spine and the Kingsguard hall, its west door facing south onto the
lower street.

Scale: 760 px wide (x 0.350): the spire stands about as tall as the Kingsguard hall; the door is a grand double door.
Collision: the nave and the vestry on the ground plane; the porch steps up to the door stay walkable.
z_line: the front plinth line, so Kael passes behind the chapel north of it and in front of it south of it.

    python3 tools/chapel_v1.py      # writes art/game/keep/chapel*.png + the json entry
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/chapel/chapel_joined.png')
W_GAME = 760
CX, STEP_Y = 6900, 5195           # centre of the sprite, bottom step (world)
STEP_SRC = 2999                   # bottom step, source px
PLINTH = 2870                     # front plinth line, source px
NAVE = (170, 1560, 1650, PLINTH)  # x0, x1, y0, y1 in source px
VESTRY = (1560, 1880, 1450, 1880)
PORCH = (790, 1030, 2880, 3072)   # carved out: the lower steps (the door itself is behind the z_line)


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    s = w / src.shape[1]
    pos = [round(CX - w / 2), round(STEP_Y - STEP_SRC * s)]
    Image.fromarray(img).save(os.path.join(OUT, 'chapel.png'))
    yy, xx = np.mgrid[0:h, 0:w] / s
    def box(b): return (xx >= b[0]) & (xx < b[1]) & (yy >= b[2]) & (yy < b[3])
    mask = (box(NAVE) | box(VESTRY)) & ~box(PORCH)
    return {'name': 'Royal Chapel', 'image': 'res://art/game/keep/chapel.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': round(pos[1] + PLINTH * s),
            'shadow': bake_shadow(img, pos, 'chapel')}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['chapel'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['chapel']
    print('chapel', k['pos'], k['size'], 'z_line', k['z_line'])
