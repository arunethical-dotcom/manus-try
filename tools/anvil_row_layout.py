#!/usr/bin/env python3
"""Anvil Row test map: streets and river from the city plan, buildings placed along the streets.

Source: art/source/anvil_row/city_plan.png (1 plan px = 10 world px) and the placement guide next to it. The test map
covers plan px x 1745-2240, y 1285-1605, i.e. city world (17450, 12850) + 4950 x 3200. All coordinates written are
local to the test map (0, 0 = its top-left); CITY_OFFSET turns them into city coordinates.

Streets are read off the plan's road colour and split into east-west streets and north-south lanes by their run
lengths. Buildings are then placed along each side of each street, as the guide asks:
  - facing: north of an E-W street -> _S, south of it -> _N, west of a N-S lane -> _E, east of it -> _W;
  - mix about 50 % medium (house, smithy, ironmonger), 30 % small, 20 % large; never the same sprite twice in a row;
  - a 32-48 px alley every 2-4 houses, setback 0-24 px from the street edge;
  - a coal store in the back yard of about one house in five or six.
Kael's plot comes first, on the north side of Strand Road (guide section 2).

Footprints: S/N width = sprite width - 28 (the eaves stick out 14 px each side), depth on screen = 0.7 x the E/W
footprint width of the same building, and the other way round for E/W (the 3/4 view shows ground depth at 2/3).

Writes data/anvil_row.json and /tmp/anvil_row_masks.npz (world-scale road / river masks for the ground painter).

    python3 tools/anvil_row_layout.py
"""
import json, os, random
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, 'art/source/anvil_row/city_plan.png')
SPR = os.path.join(ROOT, 'art/game/anvil_row')
OUT = os.path.join(ROOT, 'data/anvil_row.json')
PX0, PY0, PX1, PY1 = 1745, 1285, 2240, 1605          # plan px
K = 10                                                # world px per plan px
W, H = (PX1 - PX0) * K, (PY1 - PY0) * K
CITY_OFFSET = (PX0 * K, PY0 * K)
KAEL_PLOT_X = 20750 - CITY_OFFSET[0]                  # guide: plot's street-edge west end, city (20750, 15300)
PLOT_W, PLOT_D = 760, 227
random.seed(7)

TYPES = {   # type: S, N, E, W file stems
    'medium': ['02_house_medium_S', '03_house_medium_N', '04_house_medium_E', '05_house_medium_W'],
    'smithy': ['11_smithy_S', '11_smithy_N', '11_smithy_E', '11_smithy_W'],
    'ironmonger': ['12_ironmonger_shop_S', '12_ironmonger_shop_N', '12_ironmonger_shop_E', '12_ironmonger_shop_W'],
    'small': ['06_house_small_S', '07_house_small_N', '06_house_small_E', '06_house_small_W'],
    'large': ['08_house_large_S', '08_house_large_N', '09_house_large_E', '08_house_large_W'],
    'coal': ['10_coal_iron_store_S', '10_coal_iron_store_N', '10_coal_iron_store_E', '10_coal_iron_store_W'],
    'kael_house': ['01a_kael_house_S', '01a_kael_house_N', '01a_kael_house_E', '01a_kael_house_W'],
    'kael_smithy': ['01b_kael_smithy_S', '01b_kael_smithy_N', '01b_kael_smithy_E', '01b_kael_smithy_W'],
}
WIDTH = {'Tradeway': 170, 'Strand Road': 140, 'Smiths Lane': 96, 'Hammer Lane': 84, 'Anvil Lane': 84, 'Bridge Street': 110}
MIX = [('medium', .25), ('smithy', .15), ('ironmonger', .10), ('small', .30), ('large', .20)]
FACE = {'S': 0, 'N': 1, 'E': 2, 'W': 3}


def sprite_info():
    meta = {s['file'][:-4]: s for s in json.load(open(os.path.join(SPR, 'sprites.json')))['sprites']}
    info = {}
    for t, stems in TYPES.items():
        ws = meta[stems[0]]['size'][0] / 2 - 28          # S footprint width
        we = meta[stems[2]]['size'][0] / 2 - 28          # E footprint width
        for d, st in zip('SNEW', stems):
            m = meta[st]
            fw, fd = (ws, 0.7 * we) if d in 'SN' else (we, 0.7 * ws)
            info[(t, d)] = dict(stem=st, w=m['size'][0] / 2, h=m['size'][1] / 2, base=m['base_y'] / 2,
                                fw=round(fw), fd=round(fd))
    return info


INFO = sprite_info()


# ------------------------------------------------------------------ the plan
def plan_masks():
    P = np.asarray(Image.open(PLAN).convert('RGB'))[PY0:PY1, PX0:PX1].astype(np.int32)
    r, g, b = P[..., 0], P[..., 1], P[..., 2]
    river = (b > r + 25) & (b > g - 10)
    road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18) & ~river
    road = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    trees = (g > r + 12) & (g > b) & ~river
    return road, river.astype(np.uint8), trees.astype(np.uint8)


def runs(m):
    out = np.zeros(m.shape, np.int32)
    for y in range(m.shape[0]):
        row = m[y]; x = 0
        while x < len(row):
            if row[x]:
                s = x
                while x < len(row) and row[x]: x += 1
                out[y, s:x] = x - s
            else:
                x += 1
    return out


def streets(road):
    """E-W streets as {x: (y_top, y_bottom)} and N-S lanes as {y: (x_left, x_right)}, in world px, smoothed"""
    rh, rv = runs(road), runs(road.T).T
    ew = (road > 0) & (rh > rv); ns = (road > 0) & (rv >= rh)
    out = []
    for kind, m in (('ew', ew), ('ns', ns)):
        n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        for i in range(1, n):
            if st[i][4] < 300: continue
            mm = lab == i
            if kind == 'ns': mm = mm.T
            cols = np.nonzero(mm.any(0))[0]
            a = np.array([[c, np.nonzero(mm[:, c])[0].min(), np.nonzero(mm[:, c])[0].max() + 1] for c in cols], float)
            k = 15; pad = np.pad(a[:, 1:], ((k, k), (0, 0)), mode='edge')
            sm = np.stack([np.convolve(pad[:, j], np.ones(2 * k + 1) / (2 * k + 1), 'valid') for j in (0, 1)], 1)
            out.append(dict(kind=kind, c0=float(a[0, 0]) * K, c1=float(a[-1, 0] + 1) * K,
                            pts=[[float(c) * K + K / 2, float(e0) * K, float(e1) * K] for c, (e0, e1) in zip(a[:, 0], sm)]))
    return out


def edge_fn(s):
    p = np.array(s['pts'])
    return lambda q: (np.interp(q, p[:, 0], p[:, 1]), np.interp(q, p[:, 0], p[:, 2]))


# ------------------------------------------------------------------ placement
class Occ:
    def __init__(self, road_w, river_w):
        self.block = np.zeros((H // 4 + 1, W // 4 + 1), bool)            # 4 px cells
        self.block |= cv2.resize(road_w, (W // 4 + 1, H // 4 + 1), interpolation=cv2.INTER_NEAREST) > 0
        rv = cv2.dilate(river_w, np.ones((41, 41), np.uint8))           # keep 40 px off the river
        self.block |= cv2.resize(rv, (W // 4 + 1, H // 4 + 1), interpolation=cv2.INTER_NEAREST) > 0

    def free(self, r, m=6):
        x0, y0, x1, y1 = r
        if x0 < 20 or y0 < 20 or x1 > W - 20 or y1 > H - 20: return False
        return not self.block[int(y0 - m) // 4:int(y1 + m) // 4 + 1, int(x0 - m) // 4:int(x1 + m) // 4 + 1].any()

    def take(self, r):
        x0, y0, x1, y1 = r
        self.block[int(y0) // 4:int(y1) // 4 + 1, int(x0) // 4:int(x1) // 4 + 1] = True


def building(t, d, x, yb, street=None):
    i = INFO[(t, d)]
    return dict(type=t, dir=d, sprite=i['stem'] + '.png', x=round(x, 1), y=round(yb, 1), fw=i['fw'], fd=i['fd'],
                sw=i['w'], sh=i['h'], base=i['base'], street=street)


def pick(last):
    while True:
        r = random.random(); acc = 0
        for t, p in MIX:
            acc += p
            if r <= acc: break
        if t != last: return t


def kael_plot(occ, B, extra, strand):
    f = edge_fn(strand)
    xs = np.arange(KAEL_PLOT_X, KAEL_PLOT_X + PLOT_W, 4)
    y0 = float(f(xs)[0].min()) - 8                       # street edge (north side of Strand Road), 8 px setback
    px, py = KAEL_PLOT_X, y0
    for t, (dx, dy) in (('kael_smithy', (20, -20)), ('kael_house', (520, -69)), ('coal', (262, -146))):
        b = building(t, 'S', px + dx, py + dy, 'Strand Road'); b['kael'] = True; B.append(b)
    occ.take((px - 30, py - PLOT_D - 30, px + PLOT_W + 30, py + 4))
    extra['kael_plot'] = dict(x=px, y=py, w=PLOT_W, d=PLOT_D, gate=[368, 414], well=[330, -48],
                              house_door=[520 + 74, -69], smithy_side_door=[20 + 200, -20])


def along(occ, B, s, side, name):
    """one side of a street: E-W street sides 'north'/'south', N-S lane sides 'west'/'east'"""
    f = edge_fn(s); lo, hi = s['c0'] + 30, s['c1'] - 30
    d = {'north': 'S', 'south': 'N', 'west': 'E', 'east': 'W'}[side]
    c = lo + random.uniform(0, 40); last = None; run = 0; alley_at = random.randint(2, 4)
    placed = []
    while c < hi:
        t = pick(last); i = INFO[(t, d)]; sb = random.uniform(0, 24)
        span = np.arange(c, c + i['fw'] + 1, 4)
        if span[-1] > hi: break
        e0, e1 = f(span)
        if s['kind'] == 'ew':
            if side == 'north':
                yb = float(e0.min()) - sb; r = (c, yb - i['fd'], c + i['fw'], yb)
            else:
                yt = float(e1.max()) + sb; yb = yt + i['fd']; r = (c, yt, c + i['fw'], yb)
            x = c
        else:
            if side == 'west':
                xr = float(e0.min()) - sb; x = xr - i['fw']
            else:
                x = float(e1.max()) + sb
            yb = c + i['fw']                        # along a lane c runs in y; the footprint's screen depth is fd
            yb = c + i['fd']; r = (x, c, x + i['fw'], yb)
        if occ.free(r) and r[3] - i['base'] >= 0:      # the whole sprite inside the map
            occ.take(r); b = building(t, d, r[0], r[3], name); B.append(b); placed.append(b)
            last = t; run += 1
            step = (r[2] - r[0]) if s['kind'] == 'ew' else (r[3] - r[1])
            if run >= alley_at:
                gap = random.uniform(32, 48); run = 0; alley_at = random.randint(2, 4)
            else:
                gap = random.uniform(2, 8)
            c += step + gap
        else:
            c += 16
    return placed


def coal_stores(occ, B, fronts):
    n = 0
    for k, b in enumerate(fronts):
        if b['type'] == 'coal' or k % random.randint(5, 6): continue
        d = b['dir']; i = INFO[('coal', d)]; g = random.uniform(30, 60)
        # keep the store where it can be seen: behind a south-facing house it stands clear of that house's roof, and
        # south of a north-facing house its own roof stays clear of the house's wall
        if d == 'S': g = b['base'] - b['fd'] + random.uniform(10, 30)
        if d == 'N': g = i['base'] - i['fd'] + random.uniform(10, 30)
        if d == 'S':   r = (b['x'] + 10, b['y'] - b['fd'] - g - i['fd'], b['x'] + 10 + i['fw'], b['y'] - b['fd'] - g)
        elif d == 'N': r = (b['x'] + 10, b['y'] + g, b['x'] + 10 + i['fw'], b['y'] + g + i['fd'])
        elif d == 'E': r = (b['x'] - g - i['fw'], b['y'] - i['fd'], b['x'] - g, b['y'])
        else:          r = (b['x'] + b['fw'] + g, b['y'] - i['fd'], b['x'] + b['fw'] + g + i['fw'], b['y'])
        if occ.free(r, 10):
            occ.take(r); B.append(building('coal', d, r[0], r[3], b['street'])); n += 1
    return n


def main():
    road, river, trees = plan_masks()
    river_w = cv2.resize(river, (W, H), interpolation=cv2.INTER_LINEAR)
    river_w = (cv2.GaussianBlur(river_w.astype(np.float32), (0, 0), 8) > 0.5).astype(np.uint8)
    S = streets(road)
    ew = sorted([s for s in S if s['kind'] == 'ew'], key=lambda s: np.mean([p[1] for p in s['pts']]))
    ns = sorted([s for s in S if s['kind'] == 'ns'], key=lambda s: np.mean([p[1] for p in s['pts']]))
    strand = max(ew, key=lambda s: np.mean([p[1] for p in s['pts']]) if s['c1'] - s['c0'] > 3000 else -1)
    names = {}
    for s in ew:
        my = np.mean([p[1] for p in s['pts']])
        names[id(s)] = 'Strand Road' if s is strand else ('Tradeway' if my < 500 else 'Smiths Lane')
    for s in ns:
        names[id(s)] = 'Bridge Street' if s['c0'] > 2000 else ('Anvil Lane' if np.mean([p[1] for p in s['pts']]) > 2000 else 'Hammer Lane')
    # the plan draws its streets narrow next to its houses: give each street a real width round its centre line, and
    # draw the road mask from these (clean edges) instead of the plan's pixels
    road_w = np.zeros((H, W), np.uint8)
    for s in S:
        wd = WIDTH[names[id(s)]] / 2
        for p in s['pts']:
            c = (p[1] + p[2]) / 2; p[1], p[2] = c - wd, c + wd
        p = np.array(s['pts'])
        ext = 60 if s['kind'] == 'ns' else 0                 # lanes run into the street they meet
        a = np.concatenate([np.stack([p[:, 0], p[:, 1]], 1), np.stack([p[:, 0], p[:, 2]], 1)[::-1]])
        a[0, 0] -= ext; a[-1, 0] -= ext; a[len(p) - 1, 0] += ext; a[len(p), 0] += ext
        if s['kind'] == 'ns': a = a[:, ::-1]
        cv2.fillPoly(road_w, [a.round().astype(np.int32)], 1, lineType=cv2.LINE_8)
    occ = Occ(road_w, river_w); B = []; extra = {}
    kael_plot(occ, B, extra, strand)
    fronts = []
    order = [(strand, 'north'), (strand, 'south')] + [(s, sd) for s in ew if s is not strand for sd in ('south', 'north')] \
        + [(s, sd) for s in ns for sd in ('west', 'east')]
    for s, sd in order:
        fronts += along(occ, B, s, sd, names[id(s)])
    nc = coal_stores(occ, B, fronts)
    for b in B:
        b['fade'] = [b['x'] - 14, b['y'] - b['base'], b['x'] - 14 + b['sw'], b['y'] - b['fd']]   # sprite top .. footprint back
    # river as polygons (collision), trees from the plan (positions only, for later)
    cs, _ = cv2.findContours(river_w, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    river_polys = [cv2.approxPolyDP(c, 3, True)[:, 0].tolist() for c in cs if cv2.contourArea(c) > 5000]
    n, lab, st, cen = cv2.connectedComponentsWithStats(trees, 8)
    tree_pts = [[round(float(cen[i][0]) * K, 1), round(float(cen[i][1]) * K, 1)] for i in range(1, n) if st[i][4] >= 6]
    streets_out = [dict(name=names[id(s)], kind=s['kind'], pts=s['pts'][::2]) for s in S]
    data = dict(size=[W, H], city_offset=list(CITY_OFFSET), plan_box=[PX0, PY0, PX1, PY1], streets=streets_out,
                river=river_polys, plan_trees=tree_pts, buildings=sorted(B, key=lambda b: b['y']), **extra)
    json.dump(data, open(OUT, 'w'), indent=1)
    np.savez_compressed('/tmp/anvil_row_masks.npz', road=road_w, river=river_w)
    from collections import Counter
    print('buildings', len(B), 'coal stores', nc, Counter(b['type'] for b in B), Counter(b['dir'] for b in B))
    print('streets', [(names[id(s)], s['kind'], int(s['c0']), int(s['c1'])) for s in S])


if __name__ == '__main__':
    main()
