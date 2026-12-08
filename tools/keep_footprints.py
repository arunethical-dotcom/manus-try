#!/usr/bin/env python3
"""Keep buildings: block the whole body of low and mid buildings, not only a strip at their base.

With only the base blocked, Kael could walk 'into' a building from behind: his feet ended on the roof line (he looked
like he stood on the roof) or deeper, where the roof hid him completely. Now, for every building listed here, the
ground under its whole picture is blocked plus a small margin above the roof, so Kael stops on the ground behind it.

Per building: for each column band (8 px) the opaque span of the picture -> one polygon following the roof outline,
from MARGIN px above the top of the picture down to the existing base line. Checked against data/paths.json:
a path point that would fall inside a new block is reported (and that building keeps its old collision).

  python3 tools/keep_footprints.py            (edits data/keep_buildings.json in place; safe to re-run)
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARGIN, BAND, INSET = 6, 8, 3
SKIP = {'sc_north_wall', 'sc_npost_0', 'sc_npost_1', 'sc_cart_shed',   # the north-gate tower stairs are reached between it and the ring wall
        'holdfast', 'throne_hall', 'waiting_gallery', 'council_chamber', 'archive_vault', 'barracks_armory'}  # own footprints
MAX_H = 720                         # taller buildings: walking behind them stays allowed (they hide Kael like towers)


def footprint(b):
    im = Image.open(os.path.join(ROOT, b['image'][6:])).convert('RGBA')
    x0, y0 = b['pos']; w, h = b['size']; sx = im.width / w; sy = im.height / h
    a = np.asarray(im)[..., 3] > 100
    old = [p for poly in b['collision'] for p in poly]
    base = max(p[1] for p in old) if old else y0 + h
    top_pts, bot_pts = [], []
    for bx in range(0, int(w), BAND):
        c0, c1 = int(bx * sx), int(min(w, bx + BAND) * sx)
        col = a[:, c0:max(c1, c0 + 1)].any(1)
        ys = np.nonzero(col)[0]
        if not len(ys): continue
        top = y0 + ys.min() / sy - MARGIN
        if top >= base - 4: continue
        xl, xr = x0 + bx, x0 + min(w, bx + BAND)
        top_pts += [(xl, top), (xr, top)]
    if len(top_pts) < 4: return None
    l, r = top_pts[0][0] + INSET, top_pts[-1][0] - INSET
    top_pts[0] = (l, top_pts[0][1]); top_pts[-1] = (r, top_pts[-1][1])
    pts = [(round(x, 1), round(y, 1)) for x, y in top_pts + [(r, base), (l, base)]]
    clean = []                                            # no repeated or collinear points (Godot's decomposition needs it)
    for q in pts:
        if clean and q == clean[-1]: continue
        clean.append(q)
    changed = True
    while changed and len(clean) > 3:
        changed = False
        for i in range(len(clean)):
            a, b, c = clean[i - 1], clean[i], clean[(i + 1) % len(clean)]
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1e-6:
                clean.pop(i); changed = True; break
    return [list(q) for q in clean]


def inside(pt, poly):
    x, y = pt; n = len(poly); c = False
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def main():
    p = os.path.join(ROOT, 'data/keep_buildings.json'); B = json.load(open(p))
    paths = json.load(open(os.path.join(ROOT, 'data/paths.json')))
    pts = []
    for P in paths:
        q = P['points']
        for (ax, ay), (bx, by) in zip(q, q[1:]):
            n = max(1, int(np.hypot(bx - ax, by - ay) / 4))
            pts += [(P['name'], ax + (bx - ax) * t / n, ay + (by - ay) * t / n) for t in range(n + 1)]
    for k, b in B.items():
        if k in SKIP and 'collision_base' in b:                 # back to the original if it was changed before
            b['collision'] = b.pop('collision_base')
        if k.startswith('hg_') or b.get('floor') or k in SKIP or not b['collision']: continue
        if b['size'][1] > MAX_H: continue
        b.setdefault('collision_base', b['collision'])           # remember the original (re-runs start from it)
        fp = footprint(dict(b, collision=b['collision_base']))
        if fp is None: continue
        # a path may end at the door on the base line: only points clearly inside (8 px above the base) count
        base = max(q[1] for q in fp)
        hit = [n for n, x, y in pts if inside((x, y), fp) and y < base - 8]
        if hit:
            print('%-20s kept base-only collision (paths inside: %s)' % (k, sorted(set(hit)))); continue
        b['collision'] = [fp] + [poly for poly in b['collision_base'] if not all(inside(q, fp) for q in poly)]
        print('%-20s body blocked (%d pts)' % (k, len(fp)))
    json.dump(B, open(p, 'w'), indent=1)


if __name__ == '__main__':
    main()
