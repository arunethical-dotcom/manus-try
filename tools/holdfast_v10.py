#!/usr/bin/env python3
"""The Holdfast, v10: the user's detailed redraw of the plan-built prototype (tools/holdfast_proto.py), four
seamless quarters joined edge to edge (art/source/keep/v10/{top,bottom}-{left,right}.png, 1501 x 1047 each) and
keyed off magenta -> art/source/keep/v10/holdfast_v10_src.png (2833 x 1947, trimmed).

Scale: the corner towers span 2225 px in the source; the ground-floor interior measures 1536 px across them, so the
art is drawn at 1536 / 2225 (inside == outside, Kael 26 px).
Ground footprint: the whole moat rectangle (source x 5..2760, y 460..1945) is solid; the way in is the drawbridge
on the east side, which sticks out past the moat. 'enter' is the bridge's outer end.
Place: base line y 2445 (same as before, just north of the Sister's manor); x is the westernmost spot where the moat
clears the ring wall's diagonal NW corner and every other collider.

Used by tools/build_keep_buildings.py (holdfast entry) and runnable alone:
    python3 tools/holdfast_v10.py      # rewrites art/game/keep/holdfast*.png and the holdfast entry only
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# v11: the upright Holdfast (art/source/keep/holdfast_upright, taller storeys), 1600 px wide (option 2), moat just
# inside the north wall, Sister's Apartment unmoved
# v12: the user's 2x redraw, unlit (art/source/keep/holdfast_upright/2x_unlit: 9 pieces, joined 3200 x 3800 and keyed
# off magenta), exactly 2 px per world px at 1600 wide; the points below are in the old 2116 x 2512 art's px
SRC = os.path.join(ROOT, 'art/source/keep/holdfast_upright/holdfast_upright_2x_unlit.png')
W_GAME = 1600
OLD = (2116, 2512)                     # the size the points below were measured on
MOAT = (10, 600, 2060, 2505)           # x0, y0, x1, y1 in old source px
BRIDGE_END = (2110, 1410)              # outer end of the drawbridge, old source px
BEACON = (986, 170)                    # iron fire basket on the great tower, old source px
X0, BASE = 2390, 2790
# Kael's feet stop exactly on the moat's north edge; with the draw line on that edge too he tied with the building and
# was drawn in front of it, standing on the great tower. The line sits a little inside the moat, so anyone touching
# the north edge is behind the Holdfast.
ZBACK = 8


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(SRC).convert('RGBA'))
    src[..., 3] = np.where(src[..., 3] > 128, 255, 0)
    w = W_GAME
    s = w / OLD[0]                     # world px per old source px
    img = scaled(src, w)
    h = img.shape[0]
    pos = [X0, BASE - h]
    Image.fromarray(img).save(os.path.join(OUT, 'holdfast.png'))
    mx0, my0, mx1, my1 = [round(v * s) for v in MOAT]
    mask = np.zeros((h, w), bool)
    mask[my0:min(my1, h), mx0:mx1] = True
    enter = [round(pos[0] + BRIDGE_END[0] * s), round(pos[1] + BRIDGE_END[1] * s)]
    flames = [[round(pos[0] + BEACON[0] * s), round(pos[1] + BEACON[1] * s), 1.4, 'glow']]
    return {'name': 'The Holdfast', 'image': 'res://art/game/keep/holdfast.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': pos[1] + my0 + ZBACK, 'enter': enter,
            'shadow': bake_shadow(img, pos, 'holdfast'), 'flames': flames}


if __name__ == '__main__':
    # borrow the helpers from build_keep_buildings.py without running its building sections
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['holdfast'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    hf = data['holdfast']
    print('holdfast', hf['pos'], hf['size'], 'z_line', hf['z_line'], 'enter', hf['enter'])
