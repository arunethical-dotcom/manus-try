#!/usr/bin/env python3
"""The Hand's Garden in the game, from the user's HD parts (art/source/keep/garden_hd, 4320 x 2400 = 2 px per world px,
top-left at world GX, GY).

Entries ('hg_*') in data/keep_buildings.json:
  hg_floor_<i>   the whole garden as it is painted (ground, paving, kerbs, beds, every piece) plus the grass fringe and
                 contact shade where pieces meet the lawn - 4 chunks (<= 2160 px, phone-safe), always under Kael
  hg_<n>         every standing piece again, y-sorted, so Kael walks behind / in front correctly; repeated pieces share
                 one texture (art/game/keep/garden/<sprite>.png), mirrored ones a flipped copy
  hg_tall_<i>    collision of each bed (its plants are y-sorted one by one as hg_<n>)
  hg_fringe_<i>  grass tufts over the foot of pieces standing on the lawn, drawn just in front of their piece
Collision: walls, piers, fountain, pavilion back and balustrades, tables, urns, beds; the gate and walks are open.

  python3 tools/garden_hd_build.py          (needs /home/claude/work/hd_rebuilt.png-style render: it renders itself)
"""
import json, math, os, random
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/garden_hd')
OUT = os.path.join(ROOT, 'art/game/keep/garden')
GX, GY = 6340, 1340
K = 0.5                                     # world px per HD px

STRUCT = {'pavilion', 'wall_straight', 'wall_side', 'pier_plain', 'pier_shield', 'pier_shield_small', 'urn_flowers',
          'fountain', 'arbor_red_roses', 'arbor_wisteria', 'arbor_white_roses', 'bench', 'table_with_cloth',
          'topiary_cone', 'gate_left_leaf', 'chair_blue', 'boxwood_ball'}
FRINGE = STRUCT - {'chair_blue', 'boxwood_ball', 'bench'}   # the pavilion benches stand on stone, no grass
PAV_X0 = 1749                            # left edge of the terrace pavilion (1610 x 975, bottom at y 849)
SPRITE_FILE = {'pavilion': 'pavilion_terrace'}
SOLID = {'wall_straight': 7, 'wall_side': 0, 'pier_plain': 8, 'pier_shield': 14, 'pier_shield_small': 8,
         'urn_flowers': 9, 'table_with_cloth': 20, 'topiary_cone': 7, 'boxwood_ball': 8}


def render():
    L = json.load(open(os.path.join(SRC, 'layout.json'))); W, H = L['source_image_size']; G = L['ground']
    L['placements'] = [q for q in L['placements'] if not (q['sprite'] == 'urn_flowers' and q['y'] == 596)]   # no urns by the pavilion
    L['placements'] = walls(L['placements'])
    for q in L['placements']:
        if q['sprite'] == 'pavilion':                   # the user's restored three-bay pavilion on its stone terrace
            q['x'], q['y'] = PAV_X0 + 805, 850
        if q['sprite'] == 'bench':                      # on the terrace, between the corner and the big front columns
            q['x'], q['y'] = (PAV_X0 + 430, -125 + 685) if q['x'] < 2552 else (PAV_X0 + 1180, -125 + 685)
    lawn = np.asarray(Image.open(os.path.join(SRC, G['lawn'])).convert('RGBA'))
    pav = np.asarray(Image.open(os.path.join(SRC, G['paving'])).convert('RGBA'))
    g = np.tile(lawn, (H // 512 + 1, W // 512 + 1, 1))[:H, :W].copy()
    p = np.tile(pav, (H // 512 + 1, W // 512 + 1, 1))[:H, :W]
    pm = np.asarray(Image.open(os.path.join(SRC, G['paving_mask']))) > 127
    g[pm] = p[pm]; g[..., 3] = np.asarray(Image.open(os.path.join(SRC, G['garden_mask'])))
    out = Image.fromarray(g); out.alpha_composite(Image.open(os.path.join(SRC, G['kerb_layer'])).convert('RGBA'))
    items = [(b['order'], 0, ('bed', b)) for b in L['beds']] + [(q['order'], 1, ('spr', q)) for q in L['placements'] if 'bed' not in q]   # bed plants are in the bed image
    items.sort(key=lambda t: (t[0], t[1]))
    for _, _, (k, q) in items:
        if k == 'bed':
            out.alpha_composite(Image.open(os.path.join(SRC, q['image'])).convert('RGBA'), (int(q['x']), int(q['y'])))
            continue
        im = sprite(q); px, py = int(round(q['x'] - im.width / 2)), int(round(q['y'] - im.height))
        if py < 0: im = im.crop((0, -py, im.width, im.height)); py = 0       # the pavilion roof rises above the garden
        out.alpha_composite(im, (px, py))
    return L, out


WALL_W, SIDE_H = 177, 160


def walls(P):
    """the garden wall again, built run by run so every run starts and ends on a pier and the piers are evenly spaced"""
    keep = [q for q in P if q['sprite'] not in ('wall_straight', 'wall_side', 'pier_plain', 'pier_shield_small')]
    out = []
    def hrun(x0, x1, y, order, shield_mid=False, ends=(True, True)):
        n = max(1, round((x1 - x0) / 400)); xs = [x0 + (x1 - x0) * k / n for k in range(n + 1)]
        x = x0
        while x < x1 - 1:
            w = min(WALL_W, x1 - x)
            q = dict(sprite='wall_straight', x=x + WALL_W / 2, y=y, flip=False, scale=1.0, order=order)
            if w < WALL_W: q['clip_rect'] = [0, 0, int(round(w)), 100]
            out.append(q); x += WALL_W
        for k, px in enumerate(xs):
            if (k == 0 and not ends[0]) or (k == n and not ends[1]): continue
            sp = 'pier_shield_small' if shield_mid and k == n // 2 and 0 < k < n else 'pier_plain'
            out.append(dict(sprite=sp, x=round(px * 2) / 2, y=y + 3, flip=False, scale=1.0, order=order + 1 + (0.5 if sp != 'pier_plain' else 0)))
    def vrun(x, y0, y1, order):
        n = max(1, round((y1 - y0) / 400)); ys = [y0 + (y1 - y0) * k / n for k in range(1, n)]
        y = y0 - 9
        while y < y1 - 1:
            h = min(SIDE_H, y1 - y)
            q = dict(sprite='wall_side', x=x - 0.5, y=y + SIDE_H, flip=False, scale=1.0, order=order)
            if h < SIDE_H: q['clip_rect'] = [0, 0, 55, int(round(h))]
            out.append(q); y += SIDE_H
        for py in ys:
            out.append(dict(sprite='pier_plain', x=x, y=round(py), flip=False, scale=1.0, order=order + 8))
    TOP, MID, BOT = 289, 1143, 2344
    L_, M_, R_ = 36, 1041, 4284
    PL, PR = 1890, 3218                                   # where the top wall runs into the pavilion
    hrun(L_, PL, TOP, 10, shield_mid=True); hrun(PR, R_, TOP, 10, shield_mid=True)
    vrun(L_, TOP + 3, MID, 70); hrun(L_, M_, MID, 70, ends=(True, True))
    vrun(M_, MID + 6, BOT, 70); vrun(R_, TOP + 3, BOT, 70)
    hrun(M_, 2282.5, BOT, 75, ends=(True, False)); hrun(2826.5, R_, BOT, 75, ends=(False, True))
    return keep + out


_cache = {}
def sprite(q):
    key = (q['sprite'], bool(q.get('flip')), tuple(q.get('clip_rect') or ()))
    if key not in _cache:
        im = Image.open(os.path.join(SRC, 'sprites', SPRITE_FILE.get(q['sprite'], q['sprite']) + '.png')).convert('RGBA')
        if q.get('flip'):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if q.get('clip_rect'):
            l, t, w, h = q['clip_rect']; im2 = Image.new('RGBA', im.size); im2.paste(im.crop((l, t, l + w, t + h)), (l, t)); im = im2
        _cache[key] = im
    return _cache[key]


def fringe(L, base):
    """contact shade + painted grass tufts where standing pieces meet the lawn; returns (floor, tuft layer, runs)"""
    R = random.Random(33); W, H = base.size; A = np.asarray(base).astype(int)
    def grass(x, y):
        if not (0 <= x < W and 0 <= y < H): return False
        r, g, b = A[y, x, :3]; return g > r + 10 and g > b and g < 215
    runs = []
    for p in L['placements']:
        if p['sprite'] not in FRINGE: continue
        sp = np.asarray(sprite({'sprite': p['sprite'], 'flip': p.get('flip')}))[..., 3] > 128   # whole piece, as approved
        x0 = int(round(p['x'] - sp.shape[1] / 2)); y0 = int(round(p['y'] - sp.shape[0])); cur = None
        for cx in range(sp.shape[1]):
            ys = np.nonzero(sp[:, cx])[0]; hit = None
            if len(ys):
                yb = y0 + ys.max()
                if abs(yb - p['y']) <= 40 and grass(x0 + cx, yb + 3) and grass(x0 + cx, yb + 8): hit = yb
            if hit is not None:
                if cur and abs(cur[2] - hit) <= 3 and cx - cur[1] <= 2: cur[1] = x0 + cx
                else:
                    if cur: runs.append(cur)
                    cur = [x0 + cx, x0 + cx, hit]
            elif cur: runs.append(cur); cur = None
        if cur: runs.append(cur)
    runs = [(a, b + 1, int(y)) for a, b, y in runs if b - a >= 6]
    o = np.asarray(base).astype(np.float32)
    for x0, x1, yb in runs:
        for x in range(x0, x1):
            for k in range(8): o[yb - k, x, :3] *= 1 - 0.26 * (1 - k / 8) ** 1.3
            for k in range(20):
                if yb + 1 + k < H: o[yb + 1 + k, x, :3] *= 1 - 0.42 * (1 - k / 20) ** 1.4
    floor = Image.fromarray(o.clip(0, 255).astype(np.uint8))
    tufts = Image.new('RGBA', (W, H))
    S = 4; pal = [(38, 84, 22), (58, 118, 28), (88, 156, 38), (128, 190, 52), (176, 222, 88)]
    def blade(d, cx, gy, h, ang, bend, w, shade):
        pts = [(cx + math.sin(ang + bend * t * t) * h * t, gy - math.cos(ang + bend * t * t) * h * t) for t in np.linspace(0, 1, 10)]
        left, right = [], []
        for i, (px, py) in enumerate(pts):
            t = i / 9; ww = w * (1 - t) ** 0.9 + 0.3 * S; nx, ny = math.cos(ang + bend * t * t), math.sin(ang + bend * t * t)
            left.append((px - nx * ww / 2, py - ny * ww / 2)); right.append((px + nx * ww / 2, py + ny * ww / 2))
        d.polygon(left + right[::-1], fill=pal[0] + (255,))
        for i in range(3, 9):
            t = i / 9; d.line([pts[i], pts[i + 1]], fill=pal[min(4, 1 + int(t * 4 * shade))] + (255,), width=max(1, int(w * (1 - t) * 0.55)))
    for x0, x1, yb in runs:
        pad = 30; Ly = Image.new('RGBA', ((x1 - x0 + 2 * pad) * S, 60 * S)); d = ImageDraw.Draw(Ly); oy = 46
        x = x0 - 4 + R.uniform(0, 6); tx = []
        while x < x1 + 2:
            if grass(int(x), yb + 6): tx.append(x)
            x += R.uniform(7, 13)
        for x in tx:
            cx = (x - x0 + pad) * S; gy = (oy + R.uniform(2, 6)) * S; n = R.randint(6, 10); hmax = R.uniform(12, 22) * S; sh = R.uniform(0.7, 1.0)
            for b in sorted([R.uniform(-1, 1) for _ in range(n)], key=abs, reverse=True):
                blade(d, cx + b * 3 * S, gy, hmax * (1 - 0.5 * abs(b)) * R.uniform(0.75, 1.0), b * 0.85,
                      R.uniform(-0.35, 0.35) + b * 0.3, R.uniform(2.4, 3.6) * S, sh * (1 - 0.4 * abs(b)))
        if x1 - x0 > 40:
            for _ in range(int((x1 - x0) / 45)):
                cx = (R.uniform(x0, x1) - x0 + pad) * S; gy = (oy + R.uniform(3, 7)) * S
                for k in range(R.randint(3, 5)):
                    a = R.uniform(-1.3, 1.3); r = R.uniform(4, 6) * S; px, py = cx + math.sin(a) * r, gy - math.cos(a) * r * 0.7
                    d.ellipse([px - r * .55, py - r * .4, px + r * .55, py + r * .4], fill=pal[2] + (255,), outline=pal[0] + (255,), width=S)
                    d.ellipse([px - r * .25, py - r * .3, px + r * .15, py - r * .05], fill=pal[4] + (255,))
        Ly = Ly.resize((Ly.width // S, Ly.height // S), Image.LANCZOS); tufts.alpha_composite(Ly, (x0 - pad, yb - oy))
    floor.alpha_composite(tufts)
    return floor, tufts, runs


def build():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.png'): os.remove(os.path.join(OUT, f))
    L, base = render()
    floor, tufts, runs = fringe(L, base)
    W, H = floor.size
    E = {}
    w2 = lambda v: GX + v * K
    h2 = lambda v: GY + v * K
    # floor chunks
    i = 0
    for cy in range(0, H, 1200):
        for cx in range(0, W, 2160):
            c = floor.crop((cx, cy, min(W, cx + 2160), min(H, cy + 1200)))
            n = 'floor_%d.png' % i; c.save(os.path.join(OUT, n))
            E['hg_floor_%d' % i] = dict(name="Hand's Garden", image='res://art/game/keep/garden/' + n,
                                       pos=[w2(cx), h2(cy)], size=[c.width * K, c.height * K], z_line=-100000, collision=[], floor=True)
            i += 1
    # standing pieces, y-sorted (one texture per sprite / flip)
    saved = set()
    for j, p in enumerate(L['placements']):
        if p['sprite'] not in STRUCT and not ('bed' in p and p['sprite'] != 'groundcover_leaves'): continue   # bed plants sort one by one
        im = sprite(p); fl = bool(p.get('flip')); n = p['sprite'] + ('_flip' if fl else '') + ('_clip%d' % j if p.get('clip_rect') else '') + '.png'
        if n not in saved: im.save(os.path.join(OUT, n)); saved.add(n)
        x0 = p['x'] - im.width / 2; y0 = p['y'] - im.height
        col = []
        a = np.asarray(im)[..., 3] > 128; xs = np.nonzero(a.any(0))[0]
        if p['sprite'] in SOLID and len(xs):
            hh = SOLID[p['sprite']]
            if hh:
                l, r = w2(x0 + xs.min()), w2(x0 + xs.max()); yb = h2(p['y'])
                col = [[[l, yb - hh], [r, yb - hh], [r, yb], [l, yb]]]
        elif p['sprite'] == 'wall_side':
            l, r = w2(x0 + xs.min()), w2(x0 + xs.max()); col = [[[l, h2(y0)], [r, h2(y0)], [r, h2(p['y'])], [l, h2(p['y'])]]]
        elif p['sprite'] == 'fountain':
            cxw, yb = w2(p['x']), h2(p['y']); rx = im.width * K * 0.46; ry = im.height * K * 0.26
            col = [[[cxw + rx * math.cos(t), yb - ry - 6 + ry * math.sin(t)] for t in np.linspace(0, 2 * math.pi, 20)[:-1]]]
        elif p['sprite'] == 'pavilion':
            l, r = w2(x0), w2(x0 + im.width)
            col = [[[w2(1946), h2(300)], [w2(3156), h2(300)], [w2(3156), h2(585)], [w2(1946), h2(585)]],     # back of the pavilion
                   [[w2(1741), h2(600)], [w2(2010), h2(600)], [w2(2010), h2(820)], [w2(1741), h2(820)]],     # balustrades
                   [[w2(3100), h2(600)], [w2(3366), h2(600)], [w2(3366), h2(820)], [w2(3100), h2(820)]]]
        if p['sprite'] == 'pavilion':
            # terrace floor and steps are in the floor layer (Kael walks on them); the rest is cut in parts that sort on their own
            A = np.asarray(im).copy()
            cols = [('outerL', (155, 400, 260, 694), 694), ('frontL', (548, 380, 652, 704), 704),
                    ('frontR', (958, 380, 1068, 704), 704), ('outerR', (1350, 400, 1455, 694), 694)]
            top = A.copy(); top[612:] = 0
            for _, (l, t, r, bb), _z in cols: top[t:bb, l:r] = 0
            pieces = [('top', top, (0, 0), 612)] + [(nm, A[t:bb, l:r].copy(), (l, t), z) for nm, (l, t, r, bb), z in cols]
            for nm, (l, r, posts) in (('balL', (0, 335, [(10, 105), (262, 335)])), ('balR', (1275, 1610, [(1275, 1348), (1505, 1600)]))):
                c = A[640:965, l:r].copy(); keep = np.zeros(c.shape[:2], bool); keep[60:] = True
                for a0, a1 in posts: keep[:60, a0 - l:a1 - l] = True
                c[~keep] = 0; pieces.append((nm, c, (l, 640), 955))
            for nm, c, (l, t), z in pieces:
                fn = 'pavilion_%s.png' % nm; Image.fromarray(c).save(os.path.join(OUT, fn))
                E['hg_%d_%s' % (j, nm)] = dict(name="Hand's Garden", image='res://art/game/keep/garden/' + fn,
                                               pos=[w2(x0 + l), h2(y0 + t)], size=[c.shape[1] * K, c.shape[0] * K],
                                               z_line=h2(y0 + z), collision=[])
            R = lambda l, t, r, b: [[w2(x0 + l), h2(y0 + t)], [w2(x0 + r), h2(y0 + t)], [w2(x0 + r), h2(y0 + b)], [w2(x0 + l), h2(y0 + b)]]
            P = lambda pts: [[w2(x0 + u), h2(y0 + v)] for u, v in pts]
            col = [R(140, 0, 1470, 608),                                                   # behind the terrace
                   R(165, 665, 250, 692), R(555, 672, 645, 702), R(968, 672, 1062, 702), R(1360, 665, 1445, 692),   # columns
                   R(5, 690, 335, 950), R(1275, 690, 1605, 950),                                # balustrades
                   P([(0, 560), (150, 560), (20, 700), (0, 700)]), P([(1610, 560), (1460, 560), (1590, 700), (1610, 700)])]  # terrace sides
            E['hg_%d_top' % j]['collision'] = col
            continue
        E['hg_%d' % j] = dict(name="Hand's Garden", image='res://art/game/keep/garden/' + n,
                              pos=[w2(x0), h2(y0)], size=[im.width * K, im.height * K], z_line=h2(p['y']), collision=col)
    # tall plants of each bed + bed collision
    for b in L['beds']:
        t = Image.new('RGBA', (2, 2)); n = 'blank.png'          # the bed only blocks; its plants are y-sorted one by one above
        t.save(os.path.join(OUT, n))
        a = np.asarray(Image.open(os.path.join(SRC, b['image'])))[..., 3] > 128
        ys, xs = np.nonzero(a); x0, y0 = b['x'], b['y']
        inset = 0.12
        bx0, bx1 = x0 + xs.min() + (xs.max() - xs.min()) * inset, x0 + xs.max() - (xs.max() - xs.min()) * inset
        by0, by1 = y0 + ys.min() + (ys.max() - ys.min()) * 0.35, y0 + ys.max() - (ys.max() - ys.min()) * 0.08
        E['hg_tall_%d' % b['index']] = dict(name="Hand's Garden", image='res://art/game/keep/garden/' + n,
                                            pos=[w2(x0), h2(y0)], size=[t.width * K, t.height * K], z_line=h2(by1),
                                            collision=[[[w2(bx0), h2(by0)], [w2(bx1), h2(by0)], [w2(bx1), h2(by1)], [w2(bx0), h2(by1)]]])
    # grass fringe pieces just in front of their piece
    for k, (x0, x1, yb) in enumerate(runs):
        c = tufts.crop((x0 - 30, yb - 46, x1 + 30, yb + 14))
        if not c.getbbox(): continue
        n = 'fringe_%d.png' % k; c.save(os.path.join(OUT, n))
        E['hg_fringe_%d' % k] = dict(name="Hand's Garden", image='res://art/game/keep/garden/' + n,
                                     pos=[w2(x0 - 30), h2(yb - 46)], size=[c.width * K, c.height * K], z_line=h2(yb) + 1, collision=[])
    # the game draws keep pieces in list order (z only flips for Kael), so list the garden's pieces back to front
    E = {k: E[k] for k in sorted(E, key=lambda k: (E[k]['z_line'], k))}
    used = {os.path.basename(v['image']) for v in E.values()}
    for f in os.listdir(OUT):
        if f.endswith('.png') and f not in used: os.remove(os.path.join(OUT, f))
    return E


if __name__ == '__main__':
    p = os.path.join(ROOT, 'data/keep_buildings.json')
    B = json.load(open(p))
    B = {k: v for k, v in B.items() if not k.startswith('hg_')}
    E = build()
    # floors first (drawn under everything), then the rest
    out = {k: v for k, v in E.items() if k.startswith('hg_floor')}
    out.update(B); out.update({k: v for k, v in E.items() if not k.startswith('hg_floor')})
    json.dump(out, open(p, 'w'), indent=1)
    print('garden entries', len(E), 'textures', len([f for f in os.listdir(OUT) if f.endswith('.png')]))
