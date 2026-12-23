#!/usr/bin/env python3
"""Batch 5: the Warrens and Tanners' Reach, put straight into the stitched city (tools/city_src/core.json from tools/city_layout.py).

The city plan does not name them; they sit where it draws them (city-local world px):
  - the Warrens: the packed block of huts without streets between the south bank street and the southern street, east of
    Wheatgate. Four winding lanes with crooked alleys, houses 30-45 px apart, never the same sprite three times running,
    the lodging house on a lane corner, the poor chapel on the green at the west end where the lanes open out;
  - Tanners' Reach: the south bank past the east bridge - downstream, the river runs east to the sea. Bark store,
    tannery and drying shed along the street, the pits behind them on the river side, the glue boiler at the far (east)
    end, a wattle fence round the yard. No water and no puddles (the user).
Every sprite carries its own ground shapes ('solids', measured on the picture; footprint depth x 0.55 as the pack's guide
asks), the drying shed and the glue boiler are open to walk into, the pits are cut into three depth slices ('parts').
Buildings of the general fill that stood there are taken out; nothing else in the city moves.

    python3 tools/city_layout.py && python3 tools/warrens_layout.py && python3 tools/city_ground.py ...
"""
import json, os, random, sys
import numpy as np, cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = 'res://art/game/warrens/'
O = json.load(open(os.path.join(ROOT, 'art/game/warrens/offsets.json')))
rnd = random.Random(67)

# name: wall [a, b] (local x of the walls), fd, solids [x0, y0, x1, y1] from the front-left ground corner (y up = negative)
T = {
 'hovel': dict(s='41_warren_hovel_S', wall=(-7, 145), fd=22, solids=[(-7, -22, 145, 0), (-28, -12, -7, 0), (145, -14, 189, 0)]),
 'ten_S': dict(s='42_warren_tenement_S', wall=(-7, 128), fd=24, solids=[(-7, -24, 128, 0), (-28, -12, -7, 0), (157, -6, 182, 0)]),
 'ten_E': dict(s='43_warren_tenement_E', wall=(-2, 120), fd=24, solids=[(-2, -24, 120, 0), (120, -12, 152, 0)]),
 'lodging': dict(s='44_lodging_house_S', wall=(-9, 188), fd=28, solids=[(-9, -28, 188, 0), (-12, -4, 112, 16), (188, -12, 212, 2)]),
 'tannery': dict(s='45_tannery_S', wall=(-2, 301), fd=35, solids=[(-2, -35, 301, 0), (-51, -16, -2, 0), (313, -8, 406, 0)]),
 'shed': dict(s='46_hide_drying_shed_S', wall=(-10, 272), fd=36, solids=[(-10, -36, 272, -30), (-10, -31, 56, 0), (206, -31, 272, 0), (99, -7, 110, 0), (153, -7, 164, 0),
              (-72, -6, -18, 0), (287, -6, 355, 0)]),
 'bark': dict(s='47_bark_store_S', wall=(-4, 245), fd=26, solids=[(-4, -26, 245, 0)]),
 'pits': dict(s='48_tanning_pits_S', wall=(0, 311), fd=0, solids=[(a, -21, b, 4) for a, b in ((1, 50), (53, 101), (103, 151), (153, 202))] + [(a, -57, b, -35) for a, b in ((1, 51), (54, 101), (103, 150), (153, 202))]
              + [(-3, -80, 138, -72), (138, -80, 156, -73), (156, -80, 312, -72), (212, -14, 256, 4), (257, -24, 312, 4)],
              parts=[(-24.5, -125.5, 341.5, 54, -72), (-24.5, -71.5, 341.5, 37, -35), (-24.5, -34.5, 341.5, 54.5, 0)]),
 'glue': dict(s='49_glue_boiler_S', wall=(-2, 246), fd=40, solids=[(-2, -40, 70, 5), (-2, -40, 246, -21), (85, -24, 130, -17), (159, -24, 233, -8), (142, -4, 154, 5), (234, -4, 246, 5),
              (48, 0, 73, 7), (224, -2, 238, 7), (248, -12, 283, 5)]),
 'chapel': dict(s='50_poor_chapel_S', wall=(-11, 115), fd=31, solids=[(-11, -31, 115, -9), (-11, -10, 26, 0), (79, -10, 115, 0), (-65, -7, -47, 0), (-41, -5, -21, 0), (127, -7, 146, 0), (153, -5, 172, 0)]),
}


def bld(t, x, yb, flip=False):
    """x = where the walls start"""
    i = T[t]; o = O[i['s']]; a, b = i['wall']; ox = x - a
    x0, w, h = o['x0'], o['w'], o['h']; base = -o['y0']; R = [list(r) for r in i['solids']]
    fx = [dict(e) for e in o['effects_to_animate']]
    if flip:                                                   # mirrored about the middle of the walls
        m = a + b; x0 = m - (x0 + w); R = [[m - r[2], r[1], m - r[0], r[3]] for r in R]
        for e in fx: e['x'] = m - e['x']
    d = dict(type=t, dir='S', sprite=i['s'] + '.png', art=ART, x=round(ox, 1), y=round(yb, 1), fw=b + min(a, 0) + abs(min(a, 0)), fd=max(i['fd'], 22),
             sw=w, sh=h, base=round(base, 3), eaves=round(-x0, 2), street='The Warrens' if t in ('hovel', 'ten_S', 'ten_E', 'lodging', 'chapel') else "Tanners' Reach",
             flip=flip, solids=R, fade=[ox + a - 4, yb - base + 8, ox + b + 4, yb - 1])
    if 'parts' in i: d['parts'] = [list(p) for p in i['parts']]; d['fade'] = [ox, yb - 125, ox + 311, yb - 74]
    if fx: d['effects'] = fx
    return d


def extent(b):
    return b['x'] - b['eaves'], b['x'] - b['eaves'] + b['sw']


def main():
    D = json.load(open(os.path.join(ROOT, 'tools/city_src/core.json'))); W, H = D['size']
    M = dict(np.load('/tmp/city_masks.npz')); road = M['road']
    if any(b['art'] == ART for b in D['buildings']): sys.exit('already in; run tools/city_layout.py first')
    B, walls, walls_v = D['buildings'], [], []

    def edge(x, y, step):                                      # walk from y until the street begins
        x = int(x); y = int(y)
        while not road[y, x]: y += step
        return y

    # ================================================================= the Warrens
    X0, X1 = 4160, 7540
    up = lambda x: edge(x, 7300, -1)                           # lower edge of the south bank street
    lo = lambda x: edge(x, 8200, 1)                            # upper edge of the southern street
    keep = []
    for b in B:
        cx, cy = b['x'] + b['fw'] / 2, b['y'] - b['fd'] / 2
        inside = X0 - 20 < cx < X1 + 30 and up(min(max(cx, X0), X1)) < cy < lo(min(max(cx, X0), X1))
        if not inside: keep.append(b)
    out_w = len(B) - len(keep); B = keep
    xs = np.arange(4600, X1 + 1, 10); U = np.array([up(x) for x in xs]); L = np.array([lo(x) for x in xs])
    U = cv2.GaussianBlur(U.astype(np.float32)[None], (0, 0), 12)[0]; L = cv2.GaussianBlur(L.astype(np.float32)[None], (0, 0), 12)[0]
    LW = 50; lanes = []
    for k in range(1, 5):                                      # the winding lanes (centre lines)
        y = U + (L - U) * k / 5 + 16 * np.sin(xs / 310.0 + 0.5) + 9 * np.sin(xs / 137.0 + k * 0.9)
        lanes.append(y)
    ly = lambda k, x: float(np.interp(x, xs, lanes[k]))
    new_road = np.zeros_like(road)
    def lane_poly(p, w): cv2.polylines(new_road, [np.array(p, float).round().astype(np.int32).reshape(-1, 1, 2)], False, 1, w, cv2.LINE_8)
    for y in lanes: lane_poly(np.stack([xs, y], 1), LW)
    rows = [(k, (lambda k: (lambda x: ly(k, x) - LW / 2))(k)) for k in range(4)] + [(4, lambda x: float(np.interp(x, xs, L)))]
    lane_poly([(4622, float(np.interp(4622, xs, U)) - 20)] + [(4612 + 14 * np.sin(k * 1.7), ly(k, 4612)) for k in range(4)] + [(4606, float(np.interp(4606, xs, L)) + 20)], 52)   # the west lane, along the green
    lane_poly([(X1 - 8, float(np.interp(X1, xs, U)) - 20)] + [(X1 - 12 + 12 * np.sin(k * 2.1), ly(k, X1)) for k in range(4)] + [(X1 - 6, float(np.interp(X1, xs, L)) + 20)], 48)
    N, alleys = [], {}
    A0, A1, AW = 4660, X1 - 44, 50                             # a row's room; an alley's gap in it
    def row(k):                                                # a row of houses with 3 alleys, filled to the end
        best = None
        for _ in range(600):
            seq, x, run = [], 0.0, 0; blk = rnd.randint(3, 5)
            while True:
                opts = [t for t, n in (('hovel', 5), ('ten_S', 6), ('ten_E', 6)) for _ in range(n) if [q[0] for q in seq if q[0]][-2:] != [t, t]]
                t = rnd.choice(opts)
                if k == 1 and run == 0 and len(seq) > 3 and not any(q[0] == 'lodging' for q in seq): t = 'lodging'
                flip = rnd.random() < 0.5 and t != 'lodging'; w = O[T[t]['s']]['w']
                if x + w > A1 - A0: break
                seq.append((t, flip, x)); x += w + 6; run += 1
                if run == blk: seq.append((None, None, x)); x += AW + 6; run = 0; blk = rnd.randint(3, 5)
            if seq[-1][0] is None: seq.pop(); x -= AW + 6
            left = A1 - A0 - x + 6; al = [q[2] for q in seq if q[0] is None]
            above = [a - A0 for a in alleys.get(k - 1, [])]
            if not 3 <= len(al) <= 4 or any(abs(a - b) < 90 for a in al for b in above) or (k == 1 and not any(q[0] == 'lodging' for q in seq)): continue
            if best is None or left < best[0]: best = (left, seq)
        left, seq = best; add = left / max(1, len(seq) - 1)
        return [(t, f, A0 + x + add * n) for n, (t, f, x) in enumerate(seq)]
    for k, front in rows:
        alleys[k] = []
        for t, flip, x in row(k):
            if t is None:
                gx = x + AW / 2; alleys[k].append(x); sl = rnd.uniform(-14, 14)
                ytop = ly(k - 1, gx) if k else float(np.interp(gx, xs, U)) - 30
                ybot = ly(k, gx) if k < 4 else float(np.interp(gx, xs, L)) + 20
                lane_poly([(gx - sl, ytop), (gx + sl, ytop + 110), (gx - sl * .5, ybot - 60), (gx, ybot)], 42); continue
            b = bld(t, 0, 0, flip); a0, a1 = extent(b); w = a1 - a0; wall0 = b['x'] + T[t]['wall'][0]
            yb = min(front(q) for q in np.arange(x, x + w, 10)) - rnd.uniform(3, 12) - (17 if t == 'lodging' else 0)
            nb = bld(t, x + (wall0 - a0), yb, flip); N.append(nb)
            if t == 'hovel' and k and rnd.random() < 0.7:      # a hovel's back yard, fenced off from the lane above
                walls.append([round(x + 30, 1), round(max(ly(k - 1, q) for q in (x, x + w)) + LW / 2 + 22, 1), 150, 'fence'])
    # the chapel green, west: chapel, two hovels and a tenement round it, open ground between
    cg = [('chapel', 4350, 7760, False), ('hovel', 4210, 7290, False), ('ten_E', 4440, 7330, True), ('ten_S', 4225, 8235, False), ('hovel', 4392, 8290, True)]
    N += [bld(*c) for c in cg]
    lane_poly([(4395, 7775), (4470, 7830), (4612, ly(2, 4612))], 40)

    # south of a street: the general fill's tall houses there hid the street; low hovels, set back, leave it open
    def south_side(x0, x1, y0, street):
        nonlocal B
        def bot(x):
            y = edge(x, y0, 1)
            while road[y, int(x)]: y += 1
            return y
        gone = [b for b in B if x0 - 40 < b['x'] + b['fw'] / 2 < x1 + 40 and bot(min(max(b['x'] + b['fw'] / 2, x0), x1)) - 30 < b['y'] - b['fd'] < bot(min(max(b['x'] + b['fw'] / 2, x0), x1)) + 90]
        B = [b for b in B if b not in gone]; x = x0 + 10; new = []; n = 0
        while x + 235 < x1:
            yb = max(bot(q) for q in np.arange(x, x + 235, 12)) + 166 + rnd.uniform(0, 14); b = bld('hovel', 0, 0, rnd.random() < .5)
            nb = bld('hovel', x + b['x'] - 7 - extent(b)[0], yb, b['flip']); r = (x, yb - 150, x + 235, yb + 8)
            clash = any(extent(q)[0] + 8 < r[2] and extent(q)[1] - 8 > r[0] and q['y'] > yb - 120 and q['y'] - q['base'] < yb - 40 for q in B + new)
            if not road[int(r[1]):int(r[3]), int(r[0]):int(r[2])].any() and not clash:
                nb['street'] = street; new.append(nb); n += 1; x += 235 + (rnd.uniform(90, 170) if n % 2 == 0 else rnd.uniform(4, 14))
            else: x += 20
        return new, len(gone)
    s1, g1 = south_side(4200, 7540, 8200, 'The Warrens'); N += s1

    # ================================================================= Tanners' Reach
    st = lambda x: edge(x, 6150, 1)                            # upper edge of the street along the south bank
    A, Z = 8590, 10660
    n0 = len(B)
    B = [b for b in B if not (A - 60 < b['x'] + b['fw'] and b['x'] < Z + 40 and 5700 < b['y'] < st(min(max(b['x'] + b['fw'] / 2, A), Z)) + 4)]
    out_t = n0 - len(B)
    fy = lambda x0, x1: min(st(q) for q in range(int(x0), int(x1), 10)) - 12
    Y, g2 = south_side(8480, 10940, 6150, "Tanners' Reach")
    def on_street(t, x):
        b = bld(t, x, 0); a0, a1 = extent(b); b = bld(t, x, fy(a0, a1) - 4); Y.append(b); return b
    bark = on_street('bark', 8640); tan = on_street('tannery', 8985); shed = on_street('shed', 9560); glue = on_street('glue', 10350)
    # behind them, on the river side
    Y += [bld('pits', 9010, tan['y'] - 330), bld('pits', 9440, shed['y'] - 268), bld('shed', 9985, 6165), bld('pits', 10015, 6372), bld('hovel', 8680, bark['y'] - 235)]
    back = [(A, 6075), (9400, 6030), (9880, 5925), (Z, 5925)]    # the yard's river side: fence pieces stepping east
    for (x0, y0), (x1, y1) in zip(back, back[1:]):
        walls.append([x0, y0, x1 - x0, 'fence'])
        if y1 != y0: walls_v.append([x1, min(y0, y1), abs(y1 - y0), 'fence'])
    walls_v += [[A, 6075, fy(A, A + 40) - 6075, 'fence'], [Z, 5925, fy(Z - 40, Z) - 5925, 'fence']]
    # along the street: the buildings are the front, fence between them, two gateways
    def ex(b): i = T[b['type']]; return b['x'] + min(r[0] for r in b['solids']), b['x'] + max(r[2] for r in b['solids'])
    F = [(A, ex(bark)[0], 0), (ex(bark)[1], ex(tan)[0], 0), (ex(tan)[1], ex(shed)[0], 84), (ex(shed)[1], ex(glue)[0], 90), (ex(glue)[1], Z, 0)]
    for a, b_, gate in F:
        n = max(1, int((b_ - a) // 110)); c = np.linspace(a, b_, n + 1) if not gate else None
        if gate:
            g0 = (a + b_) / 2 - gate / 2; spans = [(a, g0), (g0 + gate, b_)]
        else: spans = list(zip(c[:-1], c[1:]))
        for p, q in spans:
            while q - p > 14:
                e = min(q, p + 130); walls.append([round(p, 1), fy(p, e + 1) - 2, round(e - p, 1), 'fence']); p = e
    yards = [[[A, 6072], [9400, 6072], [9400, 6027], [9880, 6027], [9880, 5922], [Z, 5922], [Z, st(Z)], [9600, st(9600)], [A, st(A)]]]

    # ----------------------------------------------------------------- write
    for b in N:                                                # nothing on a lane
        for r in b['solids']:
            if new_road[int(b['y'] + r[1]):int(b['y'] + r[3]) + 1, int(b['x'] + r[0]):int(b['x'] + r[2]) + 1].any(): print('on a lane:', b['type'], b['x'], b['y'])
    road = np.maximum(road, new_road); M['road'] = road
    D['buildings'] = sorted(B + N + Y, key=lambda b: b['y'])
    D['walls'] += walls; D['walls_v'] += walls_v; D['yards'] = yards
    D['districts'].update(warrens=[X0, 6850, X1, 8600], tanners_reach=[A, 5890, Z, 6700])
    json.dump(D, open(os.path.join(ROOT, 'tools/city_src/core.json'), 'w'), indent=1, default=float)
    np.savez_compressed('/tmp/city_masks.npz', **M)
    Image.fromarray(((M['road'] > 0) * 255).astype(np.uint8)).convert('1').save(os.path.join(ROOT, 'tools/city_src/core_road.png'))
    from collections import Counter
    print('Warrens: out', out_w, 'in', Counter(b['type'] for b in N)); print("Tanners' Reach: out", out_t, 'in', Counter(b['type'] for b in Y))


if __name__ == '__main__':
    main()
