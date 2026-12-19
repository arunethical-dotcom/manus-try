#!/usr/bin/env python3
"""Market test map (batch 2): the Kingsway from just below the castle's south gate down to the Grand Market, where it
crosses the Tradeway, with the old town round it. Same method as tools/anvil_row_layout.py.

Source: art/source/anvil_row/city_plan.png (1 plan px = 10 world px), plan px x 1430-1800, y 1015-1525, i.e. city
world (14300, 10150) + 3700 x 5100. Coordinates written are local (0, 0 = the map's top-left).

Placement (the user's brief for batch 2):
  - Grand Market square (plan x 1532-1666, y 1300-1396): paved, market stalls in rows with lanes between, the
    Kingsway and the Tradeway kept clear across it;
  - market shops along the square's north edge and along the Tradeway near it (they only have a south view);
  - the inn on the Kingsway just north of the square, facing the square; the guildhall at the square's west edge;
    the Royal Mint north-east of the square, the bathhouse south-east of it, where the plan has them (all south
    views only, so they face south);
  - town houses along every street: E / W views beside the Kingsway and the lanes, S / N views beside the east-west
    streets, the narrow town house in the gaps; S and N views are mirrored at random for variety.
Sprites: art/game/market (the pack halved to 2 png px per world px, tools: see the commit).

Writes data/market.json and /tmp/market_masks.npz (road / square masks for the ground painter).

    python3 tools/market_layout.py
"""
import json, os, random
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, 'art/source/anvil_row/city_plan.png')
SPR = os.path.join(ROOT, 'art/game/market')
OUT = os.path.join(ROOT, 'data/market.json')
PX0, PY0, PX1, PY1 = 1430, 1015, 1860, 1525         # x to 1860: room for Temple Rise's graveyard
K = 10
W, H = (PX1 - PX0) * K, (PY1 - PY0) * K
CITY_OFFSET = (PX0 * K, PY0 * K)
SQUARE = ((1532 - PX0) * K, (1300 - PY0) * K, (1666 - PX0) * K, (1396 - PY0) * K)
MINT_AT = (17300 - CITY_OFFSET[0], 12700 - CITY_OFFSET[1])          # plan block's south edge, centre
BATH_AT = (17480 - CITY_OFFSET[0], 15050 - CITY_OFFSET[1])
EAVES = 8                                                         # roof overhang each side of the walls
random.seed(19)

META = {s['file'][:-4]: s for s in json.load(open(os.path.join(SPR, 'sprites.json')))['sprites']}
TSPR = os.path.join(ROOT, 'art/game/temple')                     # batch 3
for s_ in json.load(open(os.path.join(TSPR, 'sprites.json')))['sprites']:
    s_['art'] = 'res://art/game/temple/'; META[s_['file'][:-4]] = s_


def info(stem, fd=None):
    m = META[stem]; w = m['size'][0] / 2
    fw = w - 2 * EAVES
    return dict(stem=stem, w=w, h=m['size'][1] / 2, base=m['base_y'] / 2, fw=round(fw), fd=round(fd if fd else min(200, max(60, 0.45 * fw))),
                art=m.get('art'))


TH_S, TH_E = META['13_town_house_S']['size'][0] / 2 - 2 * EAVES, META['15_town_house_E']['size'][0] / 2 - 2 * EAVES
INFO = {
    ('town', 'S'): info('13_town_house_S', 0.7 * TH_E), ('town', 'N'): info('14_town_house_N', 0.7 * TH_E),
    ('town', 'E'): info('15_town_house_E', 0.7 * TH_S), ('town', 'W'): info('16_town_house_W', 0.7 * TH_S),
    ('narrow', 'S'): info('17_town_house_narrow_S', 0.7 * TH_E),
    ('shop', 'S'): info('21_market_shop_S'), ('inn', 'S'): info('18_inn_S'), ('guildhall', 'S'): info('11_guildhall_S'),
    ('mint', 'S'): info('12_royal_mint_S'), ('bath', 'S'): info('19_bathhouse_S'),
}
OLD_S = META['24_old_house_S']['size'][0] / 2 - 2 * EAVES
INFO.update({                                                     # batch 3: Hillfoot and Temple Rise
    ('old', 'S'): info('24_old_house_S', 170), ('old', 'N'): info('25_old_house_N', 170),
    ('old', 'E'): info('26_old_house_E', 0.7 * OLD_S), ('old', 'W'): info('27_old_house_W', 0.7 * OLD_S),
    ('cottage', 'S'): info('28_stone_cottage_S', 130), ('temple', 'S'): info('21_high_temple_S', 260),
    ('hospice', 'S'): info('22_hospice_S', 170), ('priests', 'S'): info('23_priests_house_S', 150),
    ('lychgate', 'S'): info('29_lychgate_S', 24), ('chandler', 'S'): info('30_chandler_shop_S', 130),
})
HILL_Y = 12300 - CITY_OFFSET[1]          # Hillfoot: the Kingsway from the castle gate down to here, and its side lanes
C = lambda x, y: (x - CITY_OFFSET[0], y - CITY_OFFSET[1])          # city world px -> this map
for i in (1, 2, 3):
    INFO[('stall%d' % i, 'S')] = info('20_market_stall_%d' % i, 30)
    INFO[('stall%d' % i, 'S')]['fw'] = 76
WIDTH = {'Kingsway': 200, 'Tradeway': 170, 'Crown Street': 120, 'Lane': 84, 'Temple Lane': 84}
KX = 1920.0                                                       # the Kingsway's centre line here (gate at city x 16220)


# ------------------------------------------------------------------ the plan (as in anvil_row_layout)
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
    rh, rv = runs(road), runs(road.T).T
    ew = (road > 0) & (rh > rv); ns = (road > 0) & (rv >= rh)
    out = []
    for kind, m in (('ew', ew), ('ns', ns)):
        n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        for i in range(1, n):
            if st[i][4] < 250: continue
            mm = lab == i
            if kind == 'ns': mm = mm.T
            cols = np.nonzero(mm.any(0))[0]
            if len(cols) < 25: continue
            a = np.array([[c, np.nonzero(mm[:, c])[0].min(), np.nonzero(mm[:, c])[0].max() + 1] for c in cols], float)
            k = 15; pad = np.pad(a[:, 1:], ((k, k), (0, 0)), mode='edge')
            sm = np.stack([np.convolve(pad[:, j], np.ones(2 * k + 1) / (2 * k + 1), 'valid') for j in (0, 1)], 1)
            out.append(dict(kind=kind, c0=float(a[0, 0]) * K, c1=float(a[-1, 0] + 1) * K,
                            pts=[[float(c) * K + K / 2, float(e0) * K, float(e1) * K] for c, (e0, e1) in zip(a[:, 0], sm)]))
    return out


def edge_fn(s):
    p = np.array(s['pts'])
    return lambda q: (np.interp(q, p[:, 0], p[:, 1]), np.interp(q, p[:, 0], p[:, 2]))


class Occ:
    def __init__(self, block_w):
        self.block = cv2.resize(block_w, (W // 4 + 1, H // 4 + 1), interpolation=cv2.INTER_NEAREST) > 0

    def free(self, r, m=6):
        x0, y0, x1, y1 = r
        if x0 < 20 or y0 < 20 or x1 > W - 20 or y1 > H - 20: return False
        return not self.block[int(y0 - m) // 4:int(y1 + m) // 4 + 1, int(x0 - m) // 4:int(x1 + m) // 4 + 1].any()

    def take(self, r):
        x0, y0, x1, y1 = r
        self.block[int(y0) // 4:int(y1) // 4 + 1, int(x0) // 4:int(x1) // 4 + 1] = True


def building(t, d, x, yb, street=None, flip=False):
    i = INFO[(t, d)]
    extra = {'art': i['art']} if i.get('art') else {}
    return dict(**extra, type=t, dir=d, sprite=i['stem'] + '.png', x=round(float(x), 1), y=round(float(yb), 1), fw=i['fw'], fd=i['fd'],
                sw=i['w'], sh=i['h'], base=i['base'], eaves=EAVES, street=street, flip=flip)


def clear_of_square(t, d, r):
    """no roof may hang over the market square (only the stalls stand in it)"""
    i = INFO[(t, d)]; sx0, sy0, sx1, sy1 = SQUARE
    top = r[3] - i['base']; x0 = r[0] - EAVES; x1 = x0 + i['w']
    return not (x0 < sx1 and x1 > sx0 and top < sy1 and r[3] > sy0)


def place(occ, B, t, d, r, street, flip=False, m=6):
    if occ.free(r, m) and r[3] - INFO[(t, d)]['base'] >= 0 and clear_of_square(t, d, r):
        occ.take(r); B.append(building(t, d, r[0], r[3], street, flip)); return True
    return False


def along(occ, B, s, side, name):
    f = edge_fn(s); lo, hi = s['c0'] + 30, s['c1'] - 30
    d = {'north': 'S', 'south': 'N', 'west': 'E', 'east': 'W'}[side]
    c = lo + random.uniform(0, 30); run = 0; alley_at = random.randint(3, 5); last = None
    while c < hi:
        t = 'narrow' if d == 'S' and random.random() < 0.22 and last != 'narrow' else 'town'
        # Hillfoot (batch 3): old stone houses along the Kingsway and near it in the side lanes, cottages further out
        if s['kind'] == 'ns' and name == 'Kingsway' and c < HILL_Y:
            t = 'old'
        elif s['kind'] == 'ew' and np.mean([(p[1] + p[2]) / 2 for p in s['pts']]) < HILL_Y:
            far = abs(c + 120 - KX)
            if far < 800: t = 'old'
            elif far < 1300: t = 'cottage' if d == 'S' else 'old'
        i = INFO[(t, d)]; sb = random.uniform(0, 16)
        span = np.arange(c, c + i['fw'] + 1, 4)
        if span[-1] > hi: break
        e0, e1 = f(span)
        if s['kind'] == 'ew':
            if side == 'north': yb = float(e0.min()) - sb; r = (c, yb - i['fd'], c + i['fw'], yb)
            else: yt = float(e1.max()) + sb; r = (c, yt, c + i['fw'], yt + i['fd'])
        else:
            x = float(e0.min()) - sb - i['fw'] if side == 'west' else float(e1.max()) + sb
            r = (x, c, x + i['fw'], c + i['fd'])
        if place(occ, B, t, d, r, name, flip=(d in 'SN' and random.random() < 0.5)):
            last = t; run += 1
            step = (r[2] - r[0]) if s['kind'] == 'ew' else (r[3] - r[1])
            if t == 'old' and name == 'Kingsway': gap = random.uniform(150, 260)   # 8-12 old houses along the Kingsway, staggered
            elif t in ('old', 'cottage'): gap = random.uniform(16, 32)      # the guide: 16-32 px between old houses
            elif run >= alley_at: gap = random.uniform(32, 48); run = 0; alley_at = random.randint(3, 5)
            else: gap = random.uniform(0, 6)
            c += step + gap
        else:
            c += 16


TSQ = (*C(17200, 11000), *C(17950, 11410))                       # the temple square
TEMPLE_ZONE = (*C(16650, 10150), *C(18600, 11800))                # Temple Rise: only its own buildings
GRAVE = (*C(17950, 10450), *C(18550, 10900))                      # the graveyard, north-east of the temple


def temple_rise(occ, B):
    """batch 3's Temple Rise, at the user's positions (city world px; the point given is the building's front-left
    corner on the ground)"""
    for t, (x, y), flip in (('temple', C(17300, 11000), False), ('lychgate', C(17980, 10900), False),
                            ('hospice', C(16700, 11150), False), ('priests', C(18000, 11250), False),
                            ('chandler', C(17450, 11700), True)):
        i = INFO[(t, 'S')]
        if not place(occ, B, t, 'S', (x, y - i['fd'], x + i['fw'], y), 'Temple Rise', flip=flip, m=1):
            print(t, 'did not fit; placed anyway'); occ.take((x, y - i['fd'], x + i['fw'], y)); B.append(building(t, 'S', x, y, 'Temple Rise', flip))
    occ.take(TEMPLE_ZONE)


def main():
    P = np.asarray(Image.open(PLAN).convert('RGB'))[PY0:PY1, PX0:PX1].astype(np.int32)
    r, g, b = P[..., 0], P[..., 1], P[..., 2]
    road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18)
    sx0, sy0, sx1, sy1 = [v // K for v in SQUARE]
    road[sy0:sy1, sx0:sx1] = False                       # the square is laid out by hand below
    road = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    S = streets(road)
    names = {}
    for s in S:
        mean = np.mean([(p[1] + p[2]) / 2 for p in s['pts']])
        if s['kind'] == 'ns':
            names[id(s)] = 'Kingsway' if abs(mean - 1800) < 350 else 'Lane'
        else:
            names[id(s)] = 'Tradeway' if abs(mean - (SQUARE[1] + SQUARE[3]) / 2) < 300 else ('Crown Street' if s['c1'] - s['c0'] > 2500 else 'Lane')
    # the Kingsway is one street from the gate to the bottom of the map: join its pieces (the plan breaks it where
    # Crown Street and the square cross it)
    kp = [s for s in S if names[id(s)] == 'Kingsway']
    if len(kp) > 1:
        pts = sorted([p for s in kp for p in s['pts']], key=lambda p: p[0])
        k1 = dict(kind='ns', c0=pts[0][0] - K / 2, c1=pts[-1][0] + K / 2, pts=pts)
        S = [s for s in S if names[id(s)] != 'Kingsway'] + [k1]; names[id(k1)] = 'Kingsway'
    # Temple Lane (batch 3): from the Kingsway east into the temple square, south of the hospice
    kwe = max(p[2] for s in S if names[id(s)] == 'Kingsway' for p in s['pts'] if abs(p[0] - 1054) < 30)
    tl = dict(kind='ew', c0=kwe - 40, c1=TSQ[0] + 20, pts=[[float(x), 1012.0, 1096.0] for x in np.arange(kwe - 40, TSQ[0] + 21, 10)])
    S.append(tl); names[id(tl)] = 'Temple Lane'
    road_w = np.zeros((H, W), np.uint8)
    for s in S:
        wd = WIDTH[names[id(s)]] / 2
        for p in s['pts']:
            c = (p[1] + p[2]) / 2; p[1], p[2] = c - wd, c + wd
        p = np.array(s['pts']); ext = 60
        a = np.concatenate([np.stack([p[:, 0], p[:, 1]], 1), np.stack([p[:, 0], p[:, 2]], 1)[::-1]])
        a[0, 0] -= ext; a[-1, 0] -= ext; a[len(p) - 1, 0] += ext; a[len(p), 0] += ext
        if s['kind'] == 'ns': a = a[:, ::-1]
        cv2.fillPoly(road_w, [a.round().astype(np.int32)], 1)
    sq = np.zeros((H, W), np.uint8); cv2.rectangle(sq, SQUARE[:2], SQUARE[2:], 1, -1)
    cv2.rectangle(sq, TSQ[:2], TSQ[2:], 1, -1)
    occ = Occ(np.clip(road_w + sq, 0, 1)); B = []
    temple_rise(occ, B)

    # --- the square: stalls in rows, four quarters round the crossing (Kingsway and Tradeway kept clear)
    kw = [s for s in S if names[id(s)] == 'Kingsway'][0]; kf = edge_fn(kw)
    kx = float(np.mean(kf(np.array([SQUARE[1] + 100.0, SQUARE[3] - 100.0])), axis=0).mean())   # its centre across the square
    ty = np.mean([(p[1] + p[2]) / 2 for s in S if names[id(s)] == 'Tradeway' for p in s['pts']])
    occ_sq = Occ(np.zeros((H, W), np.uint8))
    for qx0, qx1 in ((SQUARE[0] + 50, kx - 130), (kx + 130, SQUARE[2] - 50)):
        for qy0, qy1 in ((SQUARE[1] + 70, ty - 110), (ty + 110, SQUARE[3] - 30)):
            y = qy0 + 40; row = 0
            while y < qy1:
                x = qx0 + (40 if row % 2 else 0); k = random.randint(0, 2)
                while x + 76 < qx1:
                    t = 'stall%d' % (k % 3 + 1); k += 1
                    B.append(building(t, 'S', x, y, 'Grand Market', flip=random.random() < 0.5))
                    x += 76 + random.choice((24, 30, 60))
                y += 130; row += 1
    # the square's edges: shops and the inn along the north edge (facing the square), the guildhall at the west edge
    occ.take = occ.take
    north_y = SQUARE[1] - 4
    inn = INFO[('inn', 'S')]
    kl = float(kf(np.array([north_y - 100.0]))[0][0])                                    # the Kingsway's west edge there
    if not place(occ, B, 'inn', 'S', (kl - 20 - inn['fw'], north_y - inn['fd'], kl - 20, north_y), 'Kingsway', m=2):
        print('inn did not fit')
    x = float(kf(np.array([north_y - 100.0]))[1][0]) + 20
    while x + INFO[('shop', 'S')]['fw'] < SQUARE[2] + 300:
        i = INFO[('shop', 'S')]
        if place(occ, B, 'shop', 'S', (x, north_y - i['fd'], x + i['fw'], north_y), 'Grand Market', m=2): x += i['fw'] + 10
        else: x += 20
    gh = INFO[('guildhall', 'S')]
    gx1 = SQUARE[0] - 30; gyb = ty - WIDTH['Tradeway'] / 2 - 10
    if not place(occ, B, 'guildhall', 'S', (gx1 - gh['fw'], gyb - gh['fd'], gx1, gyb), 'Tradeway', m=2):
        print('guildhall did not fit')
    FORE = 270                     # keep a forecourt clear in front of the big buildings, so no roof hides their front
    occ.take((gx1 - gh['fw'] - 20, gyb, gx1 + 20, gyb + FORE))
    # shops along the Tradeway near the square (north side, both ways)
    for s in S:
        if names[id(s)] != 'Tradeway': continue
        f = edge_fn(s); i = INFO[('shop', 'S')]
        for x in list(np.arange(SQUARE[2] + 340, SQUARE[2] + 1100, 240)) + list(np.arange(SQUARE[0] - 900, SQUARE[0] - 600, 240)):
            if s['c0'] < x < s['c1'] - i['fw']:
                yb = float(f(np.arange(x, x + i['fw'], 4))[0].min()) - 4
                place(occ, B, 'shop', 'S', (x, yb - i['fd'], x + i['fw'], yb), 'Tradeway')
    for t, (cx, yb) in (('mint', MINT_AT), ('bath', BATH_AT)):
        i = INFO[(t, 'S')]
        if not place(occ, B, t, 'S', (cx - i['fw'] / 2, yb - i['fd'], cx + i['fw'] / 2, yb), None, m=2):
            print(t, 'did not fit at the plan position')
        occ.take((cx - i['fw'] / 2 - 20, yb, cx + i['fw'] / 2 + 20, yb + FORE))
    # --- town houses along every street side
    order = sorted(S, key=lambda s: 0 if names[id(s)] == 'Kingsway' else (1 if names[id(s)] == 'Tradeway' else 2))
    for s in order:
        for sd in (('west', 'east') if s['kind'] == 'ns' else ('north', 'south')):
            along(occ, B, s, sd, names[id(s)])
    # --- the block interiors: rows of town houses with yards and alleys round them, as the plan has
    # rows far enough apart that each row's front shows above the roofs of the row in front of it
    yb = 140.0
    while yb < H - 30:
        x = 30 + random.uniform(0, 120)
        while x < W - 60:
            d = 'S' if random.random() < 0.7 else 'N'
            t = 'narrow' if d == 'S' and random.random() < 0.2 else 'town'
            if yb < HILL_Y and abs(x + 120 - KX) < 1300:                 # Hillfoot's back lanes: old houses, cottages
                t = 'cottage' if (d == 'S' and random.random() < 0.4) else 'old'
            i = INFO[(t, d)]; r = (x, yb - i['fd'], x + i['fw'], yb)
            if place(occ, B, t, d, r, None, flip=random.random() < 0.5, m=34): x += i['fw'] + random.uniform(60, 160)
            else: x += 24
        yb += random.uniform(360, 420)
    for b in B:
        b['fade'] = [b['x'] - EAVES, b['y'] - b['base'], b['x'] - EAVES + b['sw'], b['y'] - b['fd']]
    streets_out = [dict(name=names[id(s)], kind=s['kind'], pts=s['pts'][::2]) for s in S]
    lg = [b for b in B if b['type'] == 'lychgate'][0]
    gx0, gy0, gx1, gy1 = GRAVE
    walls = [[gx0, gy0, gx1 - gx0], [lg['x'] + lg['fw'], gy1, gx1 - lg['x'] - lg['fw']]]    # north wall; south wall east of the gate
    walls_v = [[gx1, gy0, gy1 - gy0], [gx0, gy0, lg['y'] - lg['fd'] - gy0]]                 # east and west walls (collision)
    data = dict(name='market', size=[W, H], city_offset=list(CITY_OFFSET), plan_box=[PX0, PY0, PX1, PY1],
                art_dir='res://art/game/market/', streets=streets_out, squares=[list(SQUARE), list(TSQ)],
                walls=walls, walls_v=walls_v, graveyard=list(GRAVE),
                cobbled=['Kingsway', 'Tradeway', 'Crown Street'], river=[],
                spawn=[KX, 140.0], buildings=sorted(B, key=lambda b: b['y']))
    json.dump(data, open(OUT, 'w'), indent=1, default=float)
    np.savez_compressed('/tmp/market_masks.npz', road=road_w, river=np.zeros_like(road_w), square=sq)
    from collections import Counter
    print('buildings', len(B), Counter(b['type'] for b in B))
    print('streets', [(names[id(s)], s['kind'], int(s['c0']), int(s['c1'])) for s in S])


if __name__ == '__main__':
    main()
