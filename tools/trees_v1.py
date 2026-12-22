#!/usr/bin/env python3
"""Plant the fantasy trees: picks a spot, a kind and a variant for every tree and writes data/trees.json.

Art: art/game/trees/<kind>_<n>_branches.png + _crown.png (HD, 2 px per world px, trunk base at the bottom centre,
8 px up).  Each tree is drawn in the game as two bending meshes (scripts/Trees.gd, shaders/tree.gdshader).

Rules (all in world px; ground depth counts 1.5x, since 10 px is 1 m north-south and 15 px is 1 m across):
  * the trunk stands on grass: off paving, 34+ px off every path edge, 50+ px off every building and wall footprint,
    120+ px from every door (path end), out of the Hand's Garden;
  * nothing stands in front of the tree in the picture: no wall or building whose ground line is south of the
    trunk may overlap it (so the draw order is always right), and the crown never covers a door;
  * a tree keeps its whole picture clear of buildings and walls (at most a touch at the very edge): no tree is
    drawn over a roof or a facade, none is hidden behind one;
  * a tree in front of another never covers the other's trunk foot and roots (lawns: its whole lower trunk), so
    every trunk can be seen standing on the ground;
  * outside the ring a 30 m field is kept clear round the walls, then the woods begin;
  * spacing: trunks at least <spacing> x the two crown half-widths apart (groves closer, lawn trees wider).
Zones set how dense each place is and which kinds grow there.  The same seed always gives the same planting.

    python3 tools/trees_v1.py [--preview /tmp/trees_map.png]
"""
import json, math, os, sys, random
import numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = 4                                     # mask cell = 4 world px
SEED = 20261214
KINDS = {                                 # trunk radius at scale 1 (world px), variants, drawing scale
    'elder_oak': dict(r=15, n=3, scale=1.65),     # giant fantasy oaks: about 22 m tall
    'silverbark': dict(r=8, n=3, scale=1.5),
    'weeping_heart': dict(r=11, n=3, scale=1.55),
}
GARDEN = (6340, 1340, 8500, 2540)          # the Hand's Garden: has its own planting
# zone: rect(s), density (trees per 100x100 m of free ground), kind weights, spacing factor, clumping
ZONES = [
    dict(name='old grove', rects=[(1000, 1150, 2370, 2420)], dens=16.0, kinds={'elder_oak': 6, 'weeping_heart': 2}, sp=0.62),
    dict(name='west lawn', rects=[(1000, 2420, 4050, 3700)], dens=4.0, kinds={'elder_oak': 3, 'weeping_heart': 3, 'silverbark': 1}, sp=0.95),
    dict(name='south-west lawn', rects=[(1000, 4400, 2380, 5150)], dens=10.0, kinds={'elder_oak': 3, 'weeping_heart': 2, 'silverbark': 1}, sp=0.7),
    dict(name='south lawns', rects=[(4450, 4400, 5470, 5150), (5750, 4400, 6470, 5150)], dens=4.0, kinds={'weeping_heart': 2, 'elder_oak': 1}, sp=0.95),
    dict(name='east lawns', rects=[(7300, 4400, 8000, 5150), (8550, 3950, 10300, 5150), (9050, 1100, 10300, 2560), (9900, 2560, 10300, 3950)],
         dens=6.0, kinds={'elder_oak': 2, 'silverbark': 2, 'weeping_heart': 2}, sp=0.85),
    dict(name='inner courts', rects=[(2350, 960, 10300, 4400)], dens=1.5, kinds={'silverbark': 3, 'weeping_heart': 2, 'elder_oak': 1}, sp=1.0),
    dict(name='woods', rects=[(0, 0, 11072, 6640)], dens=13.0, kinds={'elder_oak': 5, 'silverbark': 3, 'weeping_heart': 1}, sp=0.55,
         outside=True, clump=True),
]
# no avenue on the short lawn between the main street and the south gate: a tree there reaches over the street
# and the cathedral steps (its crown) or stands behind the gate towers
AVENUE = []


def load_masks():
    W, H = 11072, 6640
    w, h = W // Q, H // Q
    B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    P = json.load(open(os.path.join(ROOT, 'data/paths.json')))
    paved = np.load('/tmp/g.npz')['paved'] if os.path.exists('/tmp/g.npz') else None
    # occluder ground line: the largest z_line / wall ground line of anything drawn on each cell (0 = nothing)
    occ = np.zeros((h, w), np.float32)
    om = np.array(Image.open(os.path.join(ROOT, 'data/objmap.bin')).convert('RGB')).astype(np.int32)   # 1/2 res
    gl = (om[..., 0] * 256 + om[..., 1]) * 2
    gl[om[..., 2] == 0] = 0
    gl4 = gl[:h * 2, :w * 2].reshape(h, 2, w, 2).max(axis=(1, 3)).astype(np.float32)
    occ = np.maximum(occ, gl4)
    walls = np.zeros((h, w), np.uint8)
    for sec in L['colliders']['ground']:
        cv2.fillPoly(walls, [np.round(np.array(sec['poly']) / Q).astype(np.int32)], 1)
    foot = np.zeros((h, w), np.uint8)
    for k, b in B.items():
        for poly in b['collision']:
            cv2.fillPoly(foot, [np.round(np.array(poly) / Q).astype(np.int32)], 1)
        im = Image.open(os.path.join(ROOT, b['image'].replace('res://', ''))).convert('RGBA')
        bw, bh = int(round(b['size'][0] / Q)), int(round(b['size'][1] / Q))
        a = np.array(im.resize((max(1, bw), max(1, bh)), Image.BILINEAR))[..., 3] > 40
        x0, y0 = int(round(b['pos'][0] / Q)), int(round(b['pos'][1] / Q))
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(w, x0 + bw), min(h, y0 + bh)
        sub = a[ya - y0:yb - y0, xa - x0:xb - x0]
        reg = occ[ya:yb, xa:xb]
        reg[sub] = np.maximum(reg[sub], float(b['z_line']))
    # where a trunk may stand
    bad = np.zeros((h, w), np.uint8)
    def dil(m, rx, ry):
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(rx / Q) + 1, 2 * int(ry / Q) + 1))
        return cv2.dilate(m, k)
    bad |= dil(foot, 50, 34)
    bad |= dil(walls, 70, 48)
    if paved is not None:
        p4 = paved[:h * Q, :w * Q].reshape(h, Q, w, Q).any(axis=(1, 3)).astype(np.uint8)
        bad |= dil(p4, 26, 18)
    pm = np.zeros((h, w), np.uint8)
    doors = []
    for p in P:
        pts = np.round(np.array(p['points']) / Q).astype(np.int32)
        cv2.polylines(pm, [pts], False, 1, thickness=max(1, int((p['width'] + 2 * 34) / Q)))
        doors.append(p['points'][-1])
    bad |= pm
    for d in doors:
        cv2.ellipse(bad, (int(d[0] / Q), int(d[1] / Q)), (int(120 / Q), int(80 / Q)), 0, 0, 360, 1, -1)
    gx0, gy0, gx1, gy1 = [int(v / Q) for v in GARDEN]
    bad[gy0:gy1, gx0:gx1] = 1
    # inside the ring: flood from the plaza with the gates closed
    closed = dil(walls, 90, 60)
    ff = (closed == 0).astype(np.uint8)
    mask = np.zeros((h + 2, w + 2), np.uint8)
    px, py = [int(v / Q) for v in L['plaza']]
    cv2.floodFill(ff, mask, (px, py), 2)
    inside = dil((ff == 2).astype(np.uint8), 90, 60) & (walls == 0)
    # outside: a 30 m field round the walls is kept clear, the road south too
    field = dil(walls, 450, 300)
    sx = int(5608 / Q)
    road = np.zeros((h, w), np.uint8); road[int(5600 / Q):, sx - int(260 / Q):sx + int(260 / Q)] = 1
    return dict(w=w, h=h, occ=occ, bad=bad, inside=inside, field=field, road=road, doors=doors, B=B)


def sprites():
    S = {}
    BASES = json.load(open(os.path.join(ROOT, 'art/source/trees/bases.json')))
    for kind, K in KINDS.items():
        for v in range(1, K['n'] + 1):
            nm = '%s_%d' % (kind, v)
            a = np.array(Image.open(os.path.join(ROOT, 'art/game/trees/%s_branches.png' % nm)))[..., 3]
            c = np.array(Image.open(os.path.join(ROOT, 'art/game/trees/%s_crown.png' % nm)))[..., 3]
            H, W = a.shape
            u = ((a > 0) | (c > 0)).astype(np.uint8) * 255
            m = cv2.resize(u, (max(1, W // (2 * Q)), max(1, H // (2 * Q))), interpolation=cv2.INTER_AREA) > 60
            ys, xs = np.nonzero(c > 0)
            pr = np.random.RandomState(len(S) + 7).choice(len(xs), 160, replace=False)
            # where the roots meet the ground: the lowest opaque pixel of each column near the base
            bot = a[H - 60:] > 0
            cols = np.nonzero(bot.any(axis=0))[0]
            edge = [[int(x), int(H - 60 + np.nonzero(bot[:, x])[0].max())] for x in cols[::max(1, len(cols) // 24)]]
            S[nm] = dict(kind=kind, W=W, H=H, mask=m, ax=W / (4 * Q), ay=BASES[nm][1] / (2 * Q), base=BASES[nm][1],
                         roots=dict(span=[int(cols.min()), int(cols.max())], edge=edge),
                         half=(xs.max() - xs.min()) / 4.0, crown=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                         pts=[[int(xs[k]), int(ys[k])] for k in pr])
    return S


def placed_mask(s, x, y, flip, sc):
    m = s['mask'][:, ::-1] if flip else s['mask']
    m = cv2.resize(m.astype(np.uint8), (max(1, int(round(m.shape[1] * sc))), max(1, int(round(m.shape[0] * sc)))), interpolation=cv2.INTER_NEAREST) > 0
    return m, int(round(x / Q - s['ax'] * sc)), int(round(y / Q - s['ay'] * sc))


def trunk_box(s, x, y, flip, sc, part):
    """the trunk foot (and roots) of a tree in world px; part = share of the visible trunk counted from the ground"""
    k = sc * 0.5                                  # sprite px -> world px
    rs = s['roots']['span']; fx = -1 if flip else 1
    cx = x + ((rs[0] + rs[1]) / 2 - s['W'] / 2) * k * fx
    hw = max(10.0, (rs[1] - rs[0]) / 2 * k * 0.75)
    trunk_h = (s['base'] - s['crown'][3]) * k
    below = max(0, max(e[1] for e in s['roots']['edge']) - s['base']) * k
    return cx - hw, y - max(18.0, trunk_h * part), cx + hw, y + below * 0.6


def covers(A, B, limit=0.04):
    """does tree A (in front) cover the trunk foot of tree B (behind)? (planting uses a stricter limit than the check)"""
    m, x0, y0 = A['pm']
    bx0, by0, bx1, by1 = [v / Q for v in B['tb']]
    xa, ya, xb, yb = max(x0, int(bx0)), max(y0, int(by0)), min(x0 + m.shape[1], int(math.ceil(bx1))), min(y0 + m.shape[0], int(math.ceil(by1)))
    if xb <= xa or yb <= ya:
        return False
    return m[ya - y0:yb - y0, xa - x0:xb - x0].mean() > limit


def fits(M, s, x, y, flip=False, sc=1.0, allow_behind=0.03):
    """the tree's picture against everything drawn: nothing in front of it, not too much of it behind a building."""
    m = s['mask'][:, ::-1] if flip else s['mask']
    m = cv2.resize(m.astype(np.uint8), (max(1, int(round(m.shape[1] * sc))), max(1, int(round(m.shape[0] * sc)))), interpolation=cv2.INTER_NEAREST) > 0
    mh, mw = m.shape
    x0, y0 = int(round(x / Q - s['ax'] * sc)), int(round(y / Q - s['ay'] * sc))
    if x0 < 0 or x0 + mw > M['w'] or y0 + mh > M['h']:
        return False
    ya = max(0, y0)
    sub = m[ya - y0:, :]
    oc = M['occ'][ya:y0 + mh, x0:x0 + mw]
    if (oc[sub] > y + 6).any():
        return False                        # a wall or building in front would cover it
    behind = (oc[sub] > 0).mean() if sub.any() else 0
    if behind > allow_behind:
        return False
    for d in M['doors']:                    # never over a door (3 cells round it)
        dx, dy = int(d[0] / Q) - x0, int(d[1] / Q) - y0
        if -3 <= dx < mw + 3 and -3 <= dy < mh + 3:
            if m[max(0, dy - 3):dy + 4, max(0, dx - 3):dx + 4].any():
                return False
    return True


def plant():
    M, S = load_masks(), sprites()
    R = random.Random(SEED)
    rs = np.random.RandomState(SEED)
    trees = []

    def ok_base(x, y):
        if y < 170 or y > 6640 - 12 or x < 60 or x > 11072 - 60:
            return False                    # trunks stay on the map, where the camera can see them
        cx, cy = int(x / Q), int(y / Q)
        if not (0 <= cx < M['w'] and 0 <= cy < M['h']):
            return False
        return M['bad'][cy, cx] == 0

    def spaced(x, y, s, f, sc, flip=False, part=0.6):
        me = dict(pm=placed_mask(s, x, y, flip, sc), tb=trunk_box(s, x, y, flip, sc, part))
        for t in trees:
            dx, dy = (t['x'] - x), (t['y'] - y) * 1.5
            if math.hypot(dx, dy) < f * (s['half'] * sc + S[t['name']]['half'] * t['scale']):
                return False
            if abs(t['x'] - x) < 700 and abs(t['y'] - y) < 900:
                other = t['_v']
                if y >= t['y'] and covers(me, dict(pm=other['pm'], tb=trunk_box(S[t['name']], t['x'], t['y'], t['flip'], t['scale'], part)), 0.015):
                    return False
                if y < t['y'] and covers(other, me, 0.015):
                    return False
        return True

    def scale_of(nm):
        return round(KINDS[S[nm]['kind']]['scale'] * R.uniform(0.86, 1.12), 3)

    def pick(kinds):
        ks = list(kinds); ws = [kinds[k] for k in ks]
        k = R.choices(ks, ws)[0]
        return '%s_%d' % (k, R.randint(1, KINDS[k]['n']))

    def add(nm, x, y, zone, flip, sc):
        trees.append(dict(name=nm, kind=S[nm]['kind'], x=int(round(x)), y=int(round(y)), zone=zone,
                          flip=flip, scale=sc, seed=R.randint(0, 99999),
                          _v=dict(pm=placed_mask(S[nm], int(round(x)), int(round(y)), flip, sc))))

    # 1) avenue silverbarks (fixed spots, checked like any other)
    for i, (x, y) in enumerate(AVENUE):
        nm = 'silverbark_%d' % (1 + i % 3)
        flip = x > 5608; sc = KINDS['silverbark']['scale']
        if ok_base(x, y) and fits(M, S[nm], x, y, flip, sc) and spaced(x, y, S[nm], 0.5, sc, flip, 0.75):
            add(nm, x, y, 'spine avenue', flip, sc)
        else:
            print('avenue spot skipped', x, y)
    # 2) zones, most specific first; each point belongs to the first zone that holds it
    clump = cv2.resize(rs.rand(30, 50).astype(np.float32), (M['w'], M['h']), interpolation=cv2.INTER_CUBIC)
    clump = cv2.GaussianBlur(clump, (0, 0), 18)
    clump = (clump - clump.min()) / (clump.max() - clump.min())
    taken = np.zeros((M['h'], M['w']), bool)
    for Z in ZONES:
        zm = np.zeros((M['h'], M['w']), bool)
        for r in Z['rects']:
            x0, y0, x1, y1 = [int(v / Q) for v in r]
            zm[y0:y1, x0:x1] = True
        zm &= ~taken
        if Z.get('outside'):
            zm &= (M['inside'] == 0) & (M['field'] == 0) & (M['road'] == 0)
        else:
            zm &= M['inside'] == 1
        taken |= zm
        free = zm & (M['bad'] == 0)
        area_m2 = free.sum() * (Q / 15.0) * (Q / 10.0)
        target = int(round(Z['dens'] * area_m2 / 10000.0))
        ys, xs = np.nonzero(free)
        if len(xs) == 0 or target == 0:
            print('%-16s free %6.0f m2  target %3d  planted   0' % (Z['name'], area_m2, target)); continue
        order = rs.permutation(len(xs))
        n0 = len(trees); tries = 0
        for i in order:
            if len(trees) - n0 >= target or tries > 40000:
                break
            tries += 1
            x, y = xs[i] * Q + R.uniform(0, Q), ys[i] * Q + R.uniform(0, Q)
            if not ok_base(x, y):
                continue
            if Z.get('clump'):                  # woods grow in clumps with open meadow between
                cv_ = clump[ys[i], xs[i]]
                if cv_ < 0.42 or R.random() > ((cv_ - 0.42) / 0.58) ** 0.6:
                    continue
            nm = pick(Z['kinds']); sc = scale_of(nm)
            flip = R.random() < 0.5
            # woods: only the trunk foot must show; lawns and courts: the whole lower trunk
            if not spaced(x, y, S[nm], Z['sp'] * R.uniform(0.9, 1.15), sc, flip, 0.25 if Z.get('outside') else 0.75):
                continue
            if not fits(M, S[nm], x, y, flip, sc):
                continue
            add(nm, x, y, Z['name'], flip, sc)
        print('%-16s free %6.0f m2  target %3d  planted %3d' % (Z['name'], area_m2, target, len(trees) - n0))
    for t in trees:
        t.pop('_v', None)
    trees.sort(key=lambda t: (t['y'], t['x']))
    for i, t in enumerate(trees):
        t['id'] = i
    old = os.path.join(ROOT, 'data/trees.json')                # the garden's own trees belong to tools/garden_v3.py: keep them
    trees += [dict(t, id=len(trees) + i) for i, t in enumerate(q for q in json.load(open(old))['trees'] if q.get('zone') == 'garden')] if os.path.exists(old) else []
    out = dict(kinds={k: dict(trunk_r=v['r'], scale=v['scale']) for k, v in KINDS.items()},
               sprites={nm: dict(size=[s['W'], s['H']], base=s['base'], crown=s['crown'], pts=s['pts'], roots=s['roots'],
                                 branches='res://art/game/trees/%s_branches.png' % nm,
                                 crown_image='res://art/game/trees/%s_crown.png' % nm) for nm, s in S.items()},
               trees=trees)
    json.dump(out, open(os.path.join(ROOT, 'data/trees.json'), 'w'), indent=1)
    print('trees:', len(trees), {k: sum(1 for t in trees if t['kind'] == k) for k in KINDS})
    return out, M


def preview(out, path, scale=4):
    base = Image.open('/tmp/world_full.png').convert('RGBA')
    for t in out['trees']:                      # back to front
        nm = t['name']
        b = Image.open(os.path.join(ROOT, 'art/game/trees/%s_branches.png' % nm)).convert('RGBA')
        c = Image.open(os.path.join(ROOT, 'art/game/trees/%s_crown.png' % nm)).convert('RGBA')
        im = b.copy(); im.alpha_composite(c)
        if t['flip']:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        im = im.resize((int(im.width / 2 * t['scale']), int(im.height / 2 * t['scale'])), Image.LANCZOS)
        base.alpha_composite(im, (int(t['x'] - im.width / 2), int(t['y'] - out['sprites'][nm]['base'] * 0.5 * t['scale'])))
    # buildings / walls in front of trees are drawn again (they never overlap: the planting rule)
    base.resize((base.width // scale, base.height // scale), Image.LANCZOS).convert('RGB').save(path)
    return base


if __name__ == '__main__':
    out, M = plant()
    if '--preview' in sys.argv:
        p = sys.argv[sys.argv.index('--preview') + 1]
        full = preview(out, p)
        full.convert('RGB').save('/tmp/trees_full.jpg', quality=90)
        print('preview', p)
