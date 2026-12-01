#!/usr/bin/env python3
"""Alarm bell tower: the user's three-piece belfry (art/source/keep/alarm_bell_tower/alarm_bell_tower_joined.png,
stone and roof recoloured to the keep's), placed in the outer ward by the main gate (plan: "in the outer ward by
the gate"), on the grass west of the gate road so the gate guards can ring it.
Scale: door ~42 px (man-sized, as the Kingsguard hall) -> sprite 82 px wide. Collision: the plinth footprint.
The bell stage's beam is left empty for a working bell to be added later."""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/alarm_bell_tower/alarm_bell_tower_joined.png')
W_GAME = 131                             # x1.6: storeys match the big halls (~160 px)
CX, BASE_Y = 4470, 5150
FOOT = 22


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    img = scaled(src, W_GAME)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h, w = img.shape[:2]
    pos = [round(CX - w / 2), BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'alarm_bell_tower.png'))
    mask = np.zeros((h, w), bool)
    mask[h - FOOT:h - 1, 3:w - 3] = True
    return {'name': 'Alarm Bell Tower', 'image': 'res://art/game/keep/alarm_bell_tower.png', 'pos': pos,
            'size': [w, h], 'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + h - FOOT // 2,
            'shadow': bake_shadow(img, pos, 'alarm_bell_tower'),
            'bell_beam': [round(pos[0] + w / 2), round(pos[1] + 715 * w / src.shape[1])]}


if __name__ == '__main__':
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['alarm_bell_tower'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['alarm_bell_tower']
    print('alarm_bell_tower', k['pos'], k['size'], 'z_line', k['z_line'])
