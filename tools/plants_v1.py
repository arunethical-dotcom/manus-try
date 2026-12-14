#!/usr/bin/env python3
"""Dress the world with the fantasy bushes and flowers, the way a level designer does it: by habitat, in groups.

Habitats (worked out from the map, the trees and the paths):
  floor       under a tree's crown: shade plants - ferns, glowcaps in the roots, starbells
  edge        the ring just outside a crown: the shrub layer - moonberry, emberleaf, thornbloom, ferns
  meadow      open grass away from trees: drifts of wildflowers and daisies, the odd lantern or lily
  border      a strip along each path, kept clear of the walkway: low flowers with gaps, never a hedge
  foundation  a strip round each building's foot: shrubs that soften corners, never in front of a door
  door pairs  two clipped box balls flanking the approach to the main doors

Composition: plants come in groups, not one by one - odd numbers (3, 5, 7), laid out as a drift (a stretched
group following the path, the tree, or the lie of the land), dense near what they belong to and thinning out.
The same few kinds repeat across an area so it reads as one place. Gameplay first: walkways, door approaches
and gates stay clear; only bushes block Kael; nothing is hidden behind a wall or building.

    python3 tools/plants_v1.py [--glimpse]
"""
import json, math, os, sys, random
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trees_v1 as TV
Image.MAX_IMAGE_PIXELS = None

ROOT = TV.ROOT
Q = TV.Q
SEED = 20261215
ART = os.path.join(ROOT, 'art/game/plants')
SPECIES = {   # variants, drawing scale (sprites are 4 px per world px), bush = blocks Kael, group size
    'moonberry': dict(v=3, scale=1.15, bush=True, n=(1, 2)),
    'thornbloom': dict(v=2, scale=1.1, bush=True, n=(1, 2)),
    'emberleaf': dict(v=2, scale=1.1, bush=True, n=(1, 3)),
    'boxball': dict(v=1, scale=1.1, bush=True, n=(1, 1)),
    'fern': dict(v=2, scale=1.0, bush=False, n=(3, 5)),
    'wispgrass': dict(v=1, scale=1.0, bush=False, n=(1, 3)),
    'starbell': dict(v=2, scale=1.0, bush=False, n=(3, 5)),
    'lanternbloom': dict(v=1, scale=1.0, bush=False, n=(2, 3)),
    'skylily': dict(v=1, scale=1.0, bush=False, n=(3, 5)),
    'sunpetal': dict(v=2, scale=1.0, bush=False, n=(4, 8)),
    'wildtuft': dict(v=2, scale=1.0, bush=False, n=(5, 11)),
    'glowcaps': dict(v=1, scale=1.0, bush=False, n=(1, 2)),
}
HABITATS = {  # palette (kind: weight), groups per hectare of habitat, inside / outside the walls
    'floor': dict(pal={'fern': 5, 'starbell': 2, 'moonberry': 1, 'glowcaps': 1}, dens=(150, 90)),
    'edge': dict(pal={'moonberry': 3, 'emberleaf': 2, 'thornbloom': 2, 'fern': 2, 'starbell': 2, 'wispgrass': 1, 'lanternbloom': 1}, dens=(110, 55)),
    'meadow': dict(pal={'wildtuft': 5, 'sunpetal': 4, 'skylily': 1, 'lanternbloom': 1, 'starbell': 1, 'wispgrass': 1}, dens=(40, 16)),
    'border': dict(pal={'sunpetal': 3, 'wildtuft': 3, 'skylily': 2, 'starbell': 1, 'lanternbloom': 1}, dens=(120, 0)),
    'foundation': dict(pal={'moonberry': 2, 'emberleaf': 2, 'fern': 2, 'thornbloom': 1, 'wispgrass': 1, 'starbell': 1, 'skylily': 1}, dens=(140, 0)),
    'wallfoot': dict(pal={'fern': 3, 'wispgrass': 2, 'wildtuft': 2, 'starbell': 2, 'emberleaf': 1}, dens=(90, 40)),
}
DOOR_PAIRS = ['chapel door', 'kingsguard door', 'council porch', 'great hall', 'throne steps', 'rookery']


def sprites():
    S = {}
    for kind, K in SPECIES.items():
        for v in range(1, K['v'] + 1):
            nm = '%s_%d' % (kind, v)
            al = None
            for k in ('stems', 'leaves', 'flowers'):
                p = os.path.join(ART, '%s_%s.png' % (nm, k))
                if os.path.exists(p):
                    a = np.array(Image.open(p))[..., 3] > 0
                    al = a if al is None else (al | a)
            H, W = al.shape
            m = cv2.resize(al.astype(np.uint8) * 255, (max(1, W // (4 * Q)), max(1, H // (4 * Q))), interpolation=cv2.INTER_AREA) > 60
            ys, xs = np.nonzero(al)
            S[nm] = dict(kind=kind, W=W, H=H, mask=m, box=(int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1), ax=W / (8 * Q), ay=(H - 8) / (4 * Q),
                         half=(xs.max() - xs.min()) / 8.0, layers=[k for k in ('stems', 'leaves', 'flowers')
                                                                    if os.path.exists(os.path.join(ART, '%s_%s.png' % (nm, k)))])
    return S


def habitat_masks(M, trees, TS):
    h, w = M['h'], M['w']
    P = json.load(open(os.path.join(ROOT, 'data/paths.json')))
    canopy = np.zeros((h, w), np.uint8); edge = np.zeros((h, w), np.uint8); trunks = np.zeros((h, w), np.uint8)
    for t in trees:
        half = TS[t['name']]['half'] * t['scale']
        c = (int(t['x'] / Q), int(t['y'] / Q))
        cv2.ellipse(edge, c, (int(half * 1.35 / Q), int(half * 1.35 * 0.6 / Q)), 0, 0, 360, 1, -1)
        cv2.ellipse(canopy, c, (int(half * 0.8 / Q), int(half * 0.8 * 0.6 / Q)), 0, 0, 360, 1, -1)
        # keep the painted roots clear (only glowcaps nestle in them): the root spread, and how far they come forward
        ts = TS[t['name']]; sc = t['scale'] * 0.5; fx = -1 if t.get('flip') else 1
        rs = ts['roots']['span']; below = max(0, max(e[1] for e in ts['roots']['edge']) - ts['base']) * sc
        rcx = t['x'] + ((rs[0] + rs[1]) / 2 - ts['W'] / 2) * sc * fx
        rx = (rs[1] - rs[0]) / 2 * sc + 8; ry = below * 0.75 + 10
        cv2.ellipse(trunks, (int(rcx / Q), int((t['y'] + below * 0.25) / Q)), (max(1, int(rx / Q)), max(1, int(ry / Q))), 0, 0, 360, 1, -1)
    edge &= 1 - canopy
    walk = np.zeros((h, w), np.uint8); band = np.zeros((h, w), np.uint8)
    for p in P:
        pts = np.round(np.array(p['points']) / Q).astype(np.int32)
        cv2.polylines(walk, [pts], False, 1, thickness=max(1, int((p['width'] + 12) / Q)))
        cv2.polylines(band, [pts], False, 1, thickness=max(1, int((p['width'] + 120) / Q)))
    band &= 1 - walk
    foot = np.zeros((h, w), np.uint8)
    for b in M['B'].values():
        for poly in b['collision']:
            cv2.fillPoly(foot, [np.round(np.array(poly) / Q).astype(np.int32)], 1)
    def dil(m, rx, ry):
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * max(1, int(rx / Q)) + 1, 2 * max(1, int(ry / Q)) + 1))
        return cv2.dilate(m, k)
    found = dil(foot, 90, 60) & (1 - dil(foot, 14, 10))
    wl = np.zeros((h, w), np.uint8)
    for sec in json.load(open(os.path.join(ROOT, 'data/layout.json')))['colliders']['ground']:
        cv2.fillPoly(wl, [np.round(np.array(sec['poly']) / Q).astype(np.int32)], 1)
    wallfoot = dil(wl, 150, 100) & (1 - dil(wl, 36, 26))
    # where a plant may stand at all: on grass, off walkways, buildings, walls, doors, trunks, the Hand's Garden
    walls = np.zeros((h, w), np.uint8)
    for sec in json.load(open(os.path.join(ROOT, 'data/layout.json')))['colliders']['ground']:
        cv2.fillPoly(walls, [np.round(np.array(sec['poly']) / Q).astype(np.int32)], 1)
    bad = walk | dil(foot, 12, 8) | dil(walls, 34, 24)
    if os.path.exists('/tmp/g.npz'):
        paved = np.load('/tmp/g.npz')['paved']
        bad |= dil(paved[:h * Q, :w * Q].reshape(h, Q, w, Q).any(axis=(1, 3)).astype(np.uint8), 8, 6)
    for d in M['doors']:
        cv2.ellipse(bad, (int(d[0] / Q), int(d[1] / Q)), (int(70 / Q), int(50 / Q)), 0, 0, 360, 1, -1)
    gx0, gy0, gx1, gy1 = [int(v / Q) for v in TV.GARDEN]
    bad[gy0:gy1, gx0:gx1] = 1
    road = M['road']
    hab = {'floor': canopy, 'edge': edge, 'border': band, 'foundation': found & (1 - band), 'wallfoot': wallfoot & (1 - band) & (1 - found)}
    meadow = np.ones((h, w), np.uint8) & (1 - dil(edge | canopy, 60, 40)) & (1 - band) & (1 - found) & (1 - wallfoot)
    hab['meadow'] = meadow
    return hab, bad | road, P, trunks


def plant():
    M = TV.load_masks()
    TD = json.load(open(os.path.join(ROOT, 'data/trees.json')))
    trees = TD['trees']
    TS = TV.sprites()
    S = sprites()
    hab, bad, paths, roots = habitat_masks(M, trees, TS)
    R = random.Random(SEED); rs = np.random.RandomState(SEED)
    placed = []
    occ = np.zeros((M['h'], M['w']), np.uint8)          # ground taken by plants already

    def fits(nm, x, y, sc, flip):
        s = S[nm]
        m = s['mask'][:, ::-1] if flip else s['mask']
        m = cv2.resize(m.astype(np.uint8), (max(1, int(round(m.shape[1] * sc))), max(1, int(round(m.shape[0] * sc)))), interpolation=cv2.INTER_NEAREST) > 0
        mh, mw = m.shape
        x0, y0 = int(round(x / Q - s['ax'] * sc)), int(round(y / Q - s['ay'] * sc))
        if x0 < 0 or y0 < 0 or x0 + mw > M['w'] or y0 + mh > M['h']:
            return False
        oc = M['occ'][y0:y0 + mh, x0:x0 + mw]
        return not (oc[m] > y + 4).any()

    def free(nm, x, y, sc):
        cx, cy = int(x / Q), int(y / Q)
        if not (0 <= cx < M['w'] and 0 <= cy < M['h']) or bad[cy, cx]:
            return False
        r = S[nm]['half'] * sc * 0.62
        for p in placed[-400:]:
            pr = S[p['name']]['half'] * p['scale'] * 0.62
            if abs(p['x'] - x) < r + pr and abs(p['y'] - y) * 1.6 < r + pr:
                if math.hypot(p['x'] - x, (p['y'] - y) * 1.6) < (r + pr) * 0.9:
                    return False
        return True

    def put(kind, x, y, habitat, sc=None, flip=None, nm=None):
        nm = nm or '%s_%d' % (kind, R.randint(1, SPECIES[kind]['v']))
        sc = sc or round(SPECIES[kind]['scale'] * R.uniform(0.86, 1.14), 3)
        flip = R.random() < 0.5 if flip is None else flip
        if not free(nm, x, y, sc) or not fits(nm, x, y, sc, flip):
            return False
        if kind != 'glowcaps':
            hw = S[nm]['half'] * sc * 0.7
            for px_ in (x - hw, x, x + hw):
                cx, cy = int(px_ / Q), int(y / Q)
                if 0 <= cx < roots.shape[1] and roots[cy, cx]:
                    return False
        placed.append(dict(name=nm, kind=kind, x=int(round(x)), y=int(round(y)), scale=sc, flip=flip, hab=habitat,
                           bush=SPECIES[kind]['bush'], seed=R.randint(0, 99999)))
        return True

    # 1) door pairs: clipped box balls flanking the approach
    for p in paths:
        if not any(p['name'].startswith(n) for n in DOOR_PAIRS):
            continue
        a, b = np.array(p['points'][-2], float), np.array(p['points'][-1], float)
        u = (b - a) / (np.linalg.norm(b - a) + 1e-6); n = np.array([-u[1], u[0]])
        for back in (60, 110, 160):
            c = b - u * back
            off = p['width'] / 2 + 26
            l, r_ = c + n * off, c - n * off
            sc = 1.1
            if free('boxball_1', *l, sc) and free('boxball_1', *r_, sc) and fits('boxball_1', *l, sc, False) and fits('boxball_1', *r_, sc, False):
                put('boxball', *l, 'door', sc, False, 'boxball_1'); put('boxball', *r_, 'door', sc, True, 'boxball_1')
                break
    # 2) glowcaps nestle in the roots of some trees
    for t in trees:
        if R.random() < 0.45:
            ang = R.uniform(0.2, 2.9)                     # in front of the trunk, left or right
            r = 16 * t['scale'] + R.uniform(18, 34)
            put('glowcaps', t['x'] + math.cos(ang) * r * 1.4, t['y'] + abs(math.sin(ang)) * r * 0.5 + 6, 'roots')
    # 3) groups by habitat
    dirfield = cv2.GaussianBlur(rs.rand(40, 66).astype(np.float32), (0, 0), 3)
    for H, D in HABITATS.items():
        for outside in (False, True):
            dens = D['dens'][1 if outside else 0]
            if dens <= 0:
                continue
            zm = hab[H].astype(bool) & (bad == 0)
            zm &= (M['inside'] == 0) if outside else (M['inside'] == 1)
            if outside and H != 'wallfoot':
                zm &= M['field'] == 0
            area_ha = zm.sum() * (Q / 15.0) * (Q / 10.0) / 10000.0
            target = int(round(dens * area_ha))
            ys, xs = np.nonzero(zm)
            if not len(xs):
                continue
            made = 0; tries = 0
            for i in rs.permutation(len(xs)):
                if made >= target or tries > target * 30:
                    break
                tries += 1
                sx, sy = xs[i] * Q, ys[i] * Q
                kinds = list(D['pal']); kind = R.choices(kinds, [D['pal'][k] for k in kinds])[0]
                lo, hi = SPECIES[kind]['n']
                cnt = R.randint(lo, hi)
                if cnt > 2 and cnt % 2 == 0:
                    cnt += 1                                  # odd numbers read as natural
                # drift direction: along the nearest path for borders, round the tree for floor/edge, the land's lie otherwise
                ang = dirfield[min(39, int(sy / 6640 * 40)), min(65, int(sx / 11072 * 66))] * 6.283
                if H in ('floor', 'edge'):
                    near = min(trees, key=lambda t: (t['x'] - sx) ** 2 + ((t['y'] - sy) * 1.6) ** 2)
                    ang = math.atan2(sy - near['y'], sx - near['x']) + math.pi / 2
                step = S['%s_1' % kind]['half'] * SPECIES[kind]['scale'] * (0.8 if kind in ('wildtuft', 'sunpetal') else 1.05)
                ok = 0
                for k in range(cnt):
                    t_ = (k - (cnt - 1) / 2) * step
                    jx, jy = R.gauss(0, step * 0.3), R.gauss(0, step * 0.25)
                    x = sx + math.cos(ang) * t_ + jx
                    y = sy + math.sin(ang) * t_ * 0.6 + jy
                    if put(kind, x, y, H):
                        ok += 1
                if ok:
                    made += 1
            print('%-10s %-7s area %6.2f ha  groups %4d / %4d' % (H, 'outside' if outside else 'inside', area_ha, made, target))
    placed.sort(key=lambda p: (p['y'], p['x']))
    draw_order(placed, S, M, trees, TS)
    out = dict(sprites={nm: dict(size=[s['W'], s['H']], layers=s['layers']) for nm, s in S.items()}, plants=placed,
               tree_front=draw_order.tree_front)
    json.dump(out, open(os.path.join(ROOT, 'data/plants.json'), 'w'), separators=(',', ':'))
    from collections import Counter
    print('plants:', len(placed), dict(Counter(p['kind'] for p in placed)))
    return out, TD


def draw_order(placed, S, M, trees, TS):
    """What the game needs to draw each plant in the right order against Kael, the trees, walls and buildings.

    Plants are drawn under Kael and lifted over him when he is behind them (Plants.gd). Whatever a lifted plant
    overlaps in front of it must be lifted too, so each plant gets:
      rect  its drawn box in world px
      zb    the ground line of the wall / building drawn behind it (0 = none): those are redrawn over the ground
            layer while Kael stands north of that line, so the plant is lifted then too
      fr    the plants in front of it that overlap it
    and tree_front[i] lists the plants in front of tree i that overlap it (lifted while the tree is).
    """
    occ = M['occ']
    for p in placed:
        s = S[p['name']]; f = 0.25 * p['scale']
        bx0, by0, bx1, by1 = s['box']
        if p['flip']:
            bx0, bx1 = s['W'] - bx1, s['W'] - bx0
        x0 = p['x'] + (bx0 - s['W'] / 2) * f; x1 = p['x'] + (bx1 - s['W'] / 2) * f
        y0 = p['y'] + (by0 - (s['H'] - 8)) * f; y1 = p['y'] + (by1 - (s['H'] - 8)) * f
        p['rect'] = [int(math.floor(x0)), int(math.floor(y0)), int(math.ceil(x1)), int(math.ceil(y1))]
        m = s['mask'][:, ::-1] if p['flip'] else s['mask']
        m = cv2.resize(m.astype(np.uint8), (max(1, int(round(m.shape[1] * p['scale']))), max(1, int(round(m.shape[0] * p['scale'])))), interpolation=cv2.INTER_NEAREST) > 0
        mh, mw = m.shape
        qx, qy = int(round(p['x'] / Q - s['ax'] * p['scale'])), int(round(p['y'] / Q - s['ay'] * p['scale']))
        oc = occ[max(0, qy):qy + mh, max(0, qx):qx + mw]
        mm = m[max(0, -qy):max(0, -qy) + oc.shape[0], max(0, -qx):max(0, -qx) + oc.shape[1]]
        v = oc[mm] if oc.size else np.zeros(0)
        p['zb'] = int(v.max()) if v.size and v.max() > 0 else 0
    # plants in front that overlap: a coarse grid keeps it quick
    G = 64
    grid = {}
    for i, p in enumerate(placed):
        r = p['rect']
        for gx in range(r[0] // G, r[2] // G + 1):
            for gy in range(r[1] // G, r[3] // G + 1):
                grid.setdefault((gx, gy), []).append(i)
    hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    for i, p in enumerate(placed):
        r = p['rect']; fr = set()
        for gx in range(r[0] // G, r[2] // G + 1):
            for gy in range(r[1] // G, r[3] // G + 1):
                for j in grid.get((gx, gy), ()):
                    if j > i and placed[j]['y'] >= p['y'] and hit(r, placed[j]['rect']):
                        fr.add(j)
        p['fr'] = sorted(fr)
    tf = {}
    for ti, t in enumerate(trees):
        ts = TS[t['name']]; sc = t['scale'] * 0.5
        W, H = ts['W'], ts['H']
        tr = [t['x'] - W * sc / 2, t['y'] - ts['base'] * sc, t['x'] + W * sc / 2, t['y'] + (H - ts['base']) * sc]
        lst = set()
        for gx in range(int(tr[0]) // G, int(tr[2]) // G + 1):
            for gy in range(int(tr[1]) // G, int(tr[3]) // G + 1):
                for j in grid.get((gx, gy), ()):
                    if placed[j]['y'] > t['y'] and hit(tr, placed[j]['rect']):
                        lst.add(j)
        if lst:
            tf[str(ti)] = sorted(lst)
    draw_order.tree_front = tf


def glimpse(out, TD, box, path, kael=None, scale=1.0):
    """render a piece of the world with trees and plants, back to front, like the game will."""
    x0, y0, x1, y1 = box
    base = Image.open('/tmp/world_full.png').crop(box).convert('RGBA')
    items = []
    for t in TD['trees']:
        if x0 - 400 < t['x'] < x1 + 400 and y0 - 50 < t['y'] < y1 + 500:
            items.append((t['y'], 't', t))
    for p in out['plants']:
        if x0 - 120 < p['x'] < x1 + 120 and y0 - 10 < p['y'] < y1 + 200:
            items.append((p['y'], 'p', p))
    if kael:
        items.append((kael[1], 'k', kael))
    cache = {}
    for _, kind, o in sorted(items, key=lambda i: i[0]):
        if kind == 'k':
            k = Image.open('/home/claude/tree_demo/img/kael.webp').convert('RGBA')
            k = k.resize((k.width // 2, k.height // 2), Image.LANCZOS)
            base.alpha_composite(k, (int(o[0] - x0 - k.width / 2), int(o[1] - y0 - k.height)))
            continue
        nm = o['name']
        if (kind, nm) not in cache:
            if kind == 't':
                im = Image.open(os.path.join(ROOT, 'art/game/trees/%s_branches.png' % nm)).convert('RGBA')
                im.alpha_composite(Image.open(os.path.join(ROOT, 'art/game/trees/%s_crown.png' % nm)).convert('RGBA'))
            else:
                im = None
                for k in out['sprites'][nm]['layers']:
                    l = Image.open(os.path.join(ART, '%s_%s.png' % (nm, k))).convert('RGBA')
                    im = l if im is None else (im.alpha_composite(l) or im)
            cache[(kind, nm)] = im
        im = cache[(kind, nm)]
        if o['flip']:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        f = (0.5 if kind == 't' else 0.25) * o['scale']
        im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.LANCZOS)
        base.alpha_composite(im, (int(o['x'] - x0 - im.width / 2), int(o['y'] - y0 - (im.height - 8 * f))))
    if scale != 1.0:
        base = base.resize((int(base.width * scale), int(base.height * scale)), Image.LANCZOS)
    base.convert('RGB').save(path, quality=92)


if __name__ == '__main__':
    out, TD = plant()
    if '--glimpse' in sys.argv:
        glimpse(out, TD, (1150, 1500, 2550, 2300), '/tmp/glimpse_grove.jpg', kael=(1880, 2120))
        glimpse(out, TD, (5300, 4250, 7400, 5250), '/tmp/glimpse_avenue.jpg', kael=(6050, 4700))
        glimpse(out, TD, (2000, 5800, 3400, 6600), '/tmp/glimpse_woods.jpg', kael=(2700, 6300))
        print('glimpses written')
