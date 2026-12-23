#!/usr/bin/env python3
"""The city: the four district test maps (Market with Hillfoot and Temple Rise, Anvil Row, Wheatgate, Drovers' End)
stitched into one map, and the ground between them filled in. The keep is not part of it (the user).

The map covers city-plan px x 1380-2480, y 1015-2040 (1 plan px = 10 world px), i.e. city world (13800, 10150) +
11000 x 10250; coordinates are local to it (CITY_OFFSET turns them into city coordinates).

  1. every district's buildings, squares, walls, fences and Kael's plot, moved to their city position as they are
     (market first, then Anvil Row, Wheatgate, Drovers' End; a building that would overlap one already placed is left
     out - only where two test maps covered the same ground);
  2. the streets: one extraction of the whole plan; each street takes the name (width, cobbles) of the district
     street it runs along; inside a district's box its own road mask is used, so its houses keep their frontage;
  3. the ground between the districts: houses along every street and in rows behind, in the style of the nearest
     district (old town: batch 2 town houses; east: Anvil Row's houses; south bank: batch 4's timber houses), only
     inside the city wall (read off the plan). No river: the user asked for the water to go; where it ran is left
     as an open green strip.

Writes tools/city_src/core.json and core_road.png for tools/city_join.py, which puts it on the whole city's map
(data/city.json), and /tmp/city_masks.npz for tools/warrens_layout.py.

    python3 tools/city_layout.py && python3 tools/warrens_layout.py && python3 tools/city_join.py
"""
import json, os, random, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import market_layout as ML
import anvil_row_layout as AL
import district_layout as DL

ROOT = ML.ROOT
K = 10
PX0, PY0, PX1, PY1 = 1380, 1015, 2480, 2040
W, H = (PX1 - PX0) * K, (PY1 - PY0) * K
CITY_OFFSET = (PX0 * K, PY0 * K)
DISTRICTS = ['market', 'anvil_row', 'wheatgate', 'drovers_end']
ART = {'anvil_row': 'res://art/game/anvil_row/', 'market': 'res://art/game/market/'}
EAVES = {'anvil_row': 14, 'market': ML.EAVES}
COBBLED = ['Kingsway', 'Tradeway', 'Crown Street', 'Strand Road', 'South Road']
WIDTH = {**AL.WIDTH, **ML.WIDTH, **{'South Road': 150, 'Wheat Street': 110, 'Drovers Row': 96, 'Wall Lane': 96,
                                   'Gate Street': 96, 'Cattle Road': 110, 'Street': 110, 'Lane': 84}}
random.seed(53)


# ------------------------------------------------------------------ building styles for the filled-in ground
def b1(t, d):
    i = AL.INFO[(t, d)]
    return dict(i, eaves=14, art='res://art/game/anvil_row/')


def b23(t, d):
    i = dict(ML.INFO[(t, d)]); i['eaves'] = ML.EAVES; i['art'] = i.get('art') or 'res://art/game/market/'
    return i


STYLES = {   # facing -> list of building infos to choose from; 'flipE' = the E view mirrored stands for W
    'town': {'S': [b23('town', 'S'), b23('town', 'S'), b23('narrow', 'S')], 'N': [b23('town', 'N')],
             'E': [b23('town', 'E')], 'W': [b23('town', 'W')]},
    'anvil': {d: [b1(t, d) for t in ('medium', 'medium', 'smithy', 'ironmonger', 'small', 'small', 'large')] for d in 'SNEW'},
    'timber': {'S': [DL.TYPES['timber_S']], 'N': [b23('town', 'N')], 'E': [DL.TYPES['timber_E']], 'W': ['flipE']},
}


def style_at(x, y):
    """which district style the filled-in ground takes at local world (x, y)"""
    px, py = PX0 + x / K, PY0 + y / K
    if py > 1700: return 'timber'
    if px > 1950: return 'anvil'
    return 'town'


def inside_mask():
    """inside the city wall, at world scale, 80 px in from the wall"""
    P = np.asarray(Image.open(ML.PLAN).convert('RGB')).astype(np.int32)
    r, g, b = P[..., 0], P[..., 1], P[..., 2]
    tan = (np.abs(r - 188) < 16) & (np.abs(g - 173) < 16) & (np.abs(b - 137) < 18)
    road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18)
    t = cv2.morphologyEx((tan | road).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(t, 4)
    i = 1 + int(np.argmax(st[1:, 4]))
    m = (lab == i).astype(np.uint8)
    ff = m.copy(); cv2.floodFill(ff, np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8), (0, 0), 2)
    solid = (ff != 2).astype(np.uint8)                                  # the town with its holes (roofs) filled
    solid = cv2.morphologyEx(solid, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))   # drop the roads leading out
    n, lab, st, _ = cv2.connectedComponentsWithStats(solid, 4)
    i = 1 + int(np.argmax(st[1:, 4]))
    cs, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(cs, key=cv2.contourArea))
    m = np.zeros(P.shape[:2], np.uint8); cv2.fillPoly(m, [hull], 1)
    m = cv2.erode(m, np.ones((17, 17), np.uint8))                  # 80 px in from the wall
    m = m[PY0:PY1, PX0:PX1]
    return cv2.resize(m, (W, H), interpolation=cv2.INTER_NEAREST), (hull[:, 0] - [PX0, PY0]) * K


def shift(v, dx, dy):
    return [v[0] + dx, v[1] + dy] + list(v[2:])


def main():
    inside, wall_poly = inside_mask()
    D = {k: json.load(open(os.path.join(ROOT, 'data/%s.json' % k))) for k in DISTRICTS}
    OFF = {k: (D[k]['city_offset'][0] - CITY_OFFSET[0], D[k]['city_offset'][1] - CITY_OFFSET[1]) for k in DISTRICTS}
    BOX = {k: (OFF[k][0], OFF[k][1], OFF[k][0] + D[k]['size'][0], OFF[k][1] + D[k]['size'][1]) for k in DISTRICTS}

    # ---------------------------------------------------------- streets: the whole plan once, named after the districts'
    P = np.asarray(Image.open(ML.PLAN).convert('RGB'))[PY0:PY1, PX0:PX1].astype(np.int32)
    r, g, b = P[..., 0], P[..., 1], P[..., 2]
    road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18)
    for k in ('market',):                                    # the market square is laid out by hand
        for q in D[k]['squares']:
            x0, y0, x1, y1 = [int(v) // K for v in (q[0] + OFF[k][0], q[1] + OFF[k][1], q[2] + OFF[k][0], q[3] + OFF[k][1])]
            road[y0:y1, x0:x1] = False
    road = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    S = ML.streets(road)
    dstreets = []                                            # every district street, in city coordinates, with its kind
    for k in DISTRICTS:
        for s in D[k]['streets']:
            p = np.array(s['pts'], float)
            if s['kind'] == 'ew': c, m = p[:, 0] + OFF[k][0], (p[:, 1] + p[:, 2]) / 2 + OFF[k][1]
            else: c, m = p[:, 0] + OFF[k][1], (p[:, 1] + p[:, 2]) / 2 + OFF[k][0]
            dstreets.append((s['name'], s['kind'], c, m))
    for s in S:
        p = np.array(s['pts'], float); c, m = p[:, 0], (p[:, 1] + p[:, 2]) / 2
        best, bd = None, 1e9
        for name, kind, dc, dm in dstreets:
            if kind != s['kind'] or name == 'Lane': continue
            lo, hi = max(c[0], dc[0]), min(c[-1], dc[-1])
            if hi - lo < 150: continue
            q = np.arange(lo, hi, 20)
            d = np.abs(np.interp(q, c, m) - np.interp(q, dc, dm)).mean()
            if d < bd: best, bd = name, d
        s['name'] = best if bd < 60 else ('Street' if s['c1'] - s['c0'] > 2500 else 'Lane')
        wd = WIDTH.get(s['name'], 84) / 2
        for p_ in s['pts']:
            cc = (p_[1] + p_[2]) / 2; p_[1], p_[2] = cc - wd, cc + wd
    road_w = np.zeros((H, W), np.uint8)
    for s in S:
        p = np.array(s['pts']); ext = 60
        a = np.concatenate([np.stack([p[:, 0], p[:, 1]], 1), np.stack([p[:, 0], p[:, 2]], 1)[::-1]])
        a[0, 0] -= ext; a[-1, 0] -= ext; a[len(p) - 1, 0] += ext; a[len(p), 0] += ext
        if s['kind'] == 'ns': a = a[:, ::-1]
        cv2.fillPoly(road_w, [a.round().astype(np.int32)], 1)
    # inside each district's box, its own road mask (its houses were placed against it); later districts on top
    for k in DISTRICTS:
        m = np.load('/tmp/%s_masks.npz' % k)['road']; x0, y0 = OFF[k]
        h, w = m.shape; ys, xs = slice(max(0, y0), min(H, y0 + h)), slice(max(0, x0), min(W, x0 + w))
        sub = m[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
        cut = 40                                              # keep the city's streets in a thin band at the box edge
        inner = np.zeros_like(sub); inner[cut:-cut, cut:-cut] = 1
        road_w[ys, xs] = np.where(inner > 0, sub, np.maximum(road_w[ys, xs], sub))
    streets_out = [dict(name=s['name'], kind=s['kind'], pts=s['pts'][::2]) for s in S]
    # the districts' own extra streets (through the gates, Temple Lane), for the cobbles and the record
    for k in DISTRICTS:
        names = {s['name'] for s in D[k]['streets']}
        for s in D[k]['streets']:
            if s['name'] in ('Temple Lane', 'Gate Street', 'Cattle Road') or (k == 'wheatgate' and s['name'] == 'South Road'):
                p = [[q[0] + (OFF[k][0] if s['kind'] == 'ew' else OFF[k][1]), q[1] + (OFF[k][1] if s['kind'] == 'ew' else OFF[k][0]),
                      q[2] + (OFF[k][1] if s['kind'] == 'ew' else OFF[k][0])] for q in s['pts']]
                streets_out.append(dict(name=s['name'], kind=s['kind'], pts=p))

    # ---------------------------------------------------------- 1. the districts' buildings, as they are
    sq = np.zeros((H, W), np.uint8)
    squares = []
    for k in DISTRICTS:
        for q in D[k].get('squares', []):
            q2 = [q[0] + OFF[k][0], q[1] + OFF[k][1], q[2] + OFF[k][0], q[3] + OFF[k][1]]
            squares.append(q2); cv2.rectangle(sq, (int(q2[0]), int(q2[1])), (int(q2[2]), int(q2[3])), 1, -1)
    occ = DL.Occ(W, H, np.clip(road_w + sq, 0, 1))
    occ.block[:] = False                                      # district buildings: only checked against each other
    B, walls, walls_v, kept = [], [], [], {}
    for k in DISTRICTS:
        dx, dy = OFF[k]; n = 0
        for b in D[k]['buildings']:
            b = dict(b); b['x'] += dx; b['y'] += dy; b['fade'] = shift(b['fade'][:2], dx, dy) + shift(b['fade'][2:], dx, dy)
            b.setdefault('art', ART.get(k, D[k].get('art_dir'))); b.setdefault('eaves', EAVES.get(k, 14))
            r_ = (b['x'], b['y'] - b['fd'], b['x'] + b['fw'], b['y'])
            special = b['type'] not in ('medium', 'smithy', 'ironmonger', 'small', 'large', 'coal', 'town', 'narrow', 'old',
                                        'cottage', 'timber_S', 'timber_E', 'town_S', 'town_N', 'narrow_S', 'old_N') or b.get('kael')
            if special or occ.free(r_, 4):
                occ.take(r_); B.append(b); n += 1
        kept[k] = '%d of %d' % (n, len(D[k]['buildings']))
        walls += [shift(w, dx, dy) for w in D[k].get('walls', [])]
        walls_v += [shift(w, dx, dy) for w in D[k].get('walls_v', [])]
    kp = dict(D['anvil_row']['kael_plot']); kp['x'] += OFF['anvil_row'][0]; kp['y'] += OFF['anvil_row'][1]

    # ---------------------------------------------------------- 3. the ground between the districts
    blocked = np.clip(road_w + sq, 0, 1).astype(np.uint8)
    blocked[inside == 0] = 1
    # where the river ran: left open as a green strip (the water itself is gone, the user's wish)
    rv = ((P[..., 2] > P[..., 0] + 25)).astype(np.uint8)
    rv = cv2.morphologyEx(rv, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    rv = cv2.resize(cv2.dilate(rv, np.ones((5, 5), np.uint8)), (W, H), interpolation=cv2.INTER_NEAREST)
    blocked[rv > 0] = 1
    for k in DISTRICTS:                                       # the districts keep their own yards and squares
        x0, y0, x1, y1 = BOX[k]
        blocked[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] = 1
    occ2 = DL.Occ(W, H, blocked)
    occ2.block |= occ.block
    added = []

    def put(i, x, yb, flip, m=6):
        rr = (x, yb - i['fd'], x + i['fw'], yb)
        if occ2.free(rr, m) and yb - i['base'] >= 0:
            occ2.take(rr)
            added.append(dict(type=i['stem'], dir='S', sprite=i['stem'] + '.png', art=i['art'], x=round(float(x), 1), y=round(float(yb), 1),
                              fw=i['fw'], fd=i['fd'], sw=i['w'], sh=i['h'], base=i['base'], eaves=i['eaves'], street=None, flip=flip,
                              fade=[float(x) - i['eaves'], float(yb) - i['base'], float(x) - i['eaves'] + i['w'], float(yb) - i['fd']]))
            return True
        return False

    def choose(x, y, d):
        st = STYLES[style_at(x, y)]; c = random.choice(st[d])
        if c == 'flipE': return random.choice(st['E']), True
        return c, (d in 'SN' and random.random() < 0.5)

    for s in S:
        f = ML.edge_fn(s); lo, hi = s['c0'] + 30, s['c1'] - 30
        for side in (('west', 'east') if s['kind'] == 'ns' else ('north', 'south')):
            d = {'north': 'S', 'south': 'N', 'west': 'E', 'east': 'W'}[side]
            c = lo + random.uniform(0, 30); run = 0
            while c < hi:
                px_, py_ = (c, f(np.array([c]))[0][0]) if s['kind'] == 'ew' else (f(np.array([c]))[0][0], c)
                i, flip = choose(px_, py_, d); sb = random.uniform(0, 14)
                length = i['fw'] if s['kind'] == 'ew' else i['fd']
                span = np.arange(c, c + length + 1, 4)
                if span[-1] > hi: break
                e0, e1 = f(span)
                if s['kind'] == 'ew':
                    x = c; yb = float(e0.min()) - sb if side == 'north' else float(e1.max()) + sb + i['fd']
                else:
                    x = float(e0.min()) - sb - i['fw'] if side == 'west' else float(e1.max()) + sb
                    yb = c + i['fd']
                if put(i, x, yb, flip):
                    run += 1; c += length + (random.uniform(24, 44) if run % random.randint(3, 5) == 0 else random.uniform(2, 8))
                else:
                    c += 16
    yb = 200.0
    while yb < H - 30:
        x = 40 + random.uniform(0, 140)
        while x < W - 60:
            i, flip = choose(x, yb, 'S' if random.random() < 0.75 else 'N')
            if put(i, x, yb, flip, m=30): x += i['fw'] + random.uniform(60, 150)
            else: x += 24
        yb += random.uniform(380, 440)
    B += added

    data = dict(name='city', size=[W, H], city_offset=list(CITY_OFFSET), plan_box=[PX0, PY0, PX1, PY1],
                art_dir='res://art/game/city/', streets=streets_out, squares=squares,
                cobbled=COBBLED + ['Strand Road'], river=[], walls=walls, walls_v=walls_v, kael_plot=kp,
                districts={k: list(BOX[k]) for k in DISTRICTS}, city_wall=wall_poly.tolist(),
                spawn=[float(D['market']['spawn'][0] + OFF['market'][0]), float(D['market']['spawn'][1] + OFF['market'][1])],
                buildings=sorted(B, key=lambda b: b['y']))
    json.dump(data, open(os.path.join(ROOT, 'tools/city_src/core.json'), 'w'), indent=1, default=float)
    np.savez_compressed('/tmp/city_masks.npz', road=road_w, square=sq, inside=inside)
    Image.fromarray(((road_w > 0) * 255).astype(np.uint8)).convert('1').save(os.path.join(ROOT, 'tools/city_src/core_road.png'))
    print('city', W, H, 'buildings', len(B), 'kept from districts', kept, 'added between', len(added))
    print('streets', sorted({s['name'] for s in S}))


if __name__ == '__main__':
    main()
