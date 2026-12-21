#!/usr/bin/env python3
"""Batch 4: the Wheatgate and Drovers' End test maps, from the city plan (1 plan px = 10 world px).

Placement is the user's brief for batch 4, read off the plan:
  - Wheatgate, the south gate district (gate at plan ~(1553, 1999)): the Wheatgate Inn just inside the gate, east of
    the South Road and facing it; the Corn Exchange and Granary side by side on the road further in; the Bakery and
    the Cooper in the lane behind the inn; the Playhouse on the open ground west of the road (the plan's light square).
  - Drovers' End, the south-east gate (plan ~(2318, 1930)): the Cattle Byre just outside the gate beside the cattle
    road, with fenced pens across the road; the Brewery set back north of the lane (the plan's big brown building);
    the timber houses along the lane.
  - every other plot: the two timber houses (S, E, and E mirrored for W), with batch 2's town houses (Wheatgate) and
    batch 3's old houses (Drovers' End) where a north-facing back is needed.
Batch 4 sprites (art/game/wheatgate) carry their own eaves and base from the pack's offsets.json.

Writes data/<map>.json and /tmp/<map>_masks.npz for tools/anvil_row_ground.py <map>.

    python3 tools/district_layout.py && python3 tools/anvil_row_ground.py wheatgate && python3 tools/anvil_row_ground.py drovers_end
"""
import json, os, random, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import market_layout as ML                      # street extraction, and batch 2 / 3 sprite info

ROOT = ML.ROOT
K = 10
B4 = 'res://art/game/wheatgate/'


def b4_info():
    out = {}
    for s in json.load(open(os.path.join(ROOT, 'art/game/wheatgate/sprites.json')))['sprites']:
        w = s['size'][0] / 2; fw = w - 2 * s['eaves']
        out[s['file'][:-4]] = dict(stem=s['file'][:-4], w=w, h=s['size'][1] / 2, base=s['base'], eaves=s['eaves'],
                                   fw=round(fw), fd=round(min(200, max(90, 0.5 * fw))), art=B4)
    return out


I4 = b4_info()


def old(stem):                                   # a batch 2 / 3 sprite, in the same shape
    i = dict(ML.INFO[stem]); i['eaves'] = ML.EAVES
    i['art'] = i.get('art') or 'res://art/game/market/'
    return i


TYPES = {
    'inn': I4['31_wheatgate_inn_S'], 'brewery': I4['32_brewery_S'], 'granary': I4['33_granary_S'],
    'exchange': I4['34_corn_exchange_S'], 'byre': I4['35_cattle_byre_S'], 'playhouse': I4['36_playhouse_S'],
    'bakery': I4['37_bakery_S'], 'cooper': I4['38_cooper_S'],
    'timber_S': I4['39_timber_house_S'], 'timber_E': dict(I4['40_timber_house_E'], fd=round(0.7 * I4['39_timber_house_S']['fw'])),
    'town_S': old(('town', 'S')), 'town_N': old(('town', 'N')), 'narrow_S': old(('narrow', 'S')), 'old_N': old(('old', 'N')),
}

DISTRICTS = {
    'wheatgate': dict(
        box=(1380, 1760, 1760, 2015), names={'ns': 'South Road', 'ew': 'Wheat Street'}, cobbled=['South Road'],
        width={'South Road': 150, 'Wheat Street': 110, 'Lane': 84},
        square=(1080, 1060, 1720, 1760), drop_ew_in_square=True,
        extra_streets=[('South Road', 'ns', [(2270, 1767), (2550, 1740)])],       # on through the gate
        north='town_N', fill_S=['timber_S', 'timber_S', 'town_S', 'narrow_S'],
        place=[('playhouse', 1250, 1420, False), ('inn', 1880, 2350, False), ('exchange', 1910, 1660, False),
               ('granary', 2290, 1660, False), ('bakery', 2300, 2350, False), ('cooper', 2640, 2350, False)],
        keep_clear=[(1080, 1420, 1720, 1760)],          # the square in front of the playhouse stays open
        spawn=(1767, 2300), wall_y=2390),
    'drovers_end': dict(
        box=(2140, 1740, 2480, 2040), names={'ns': 'Drovers Row', 'ew': 'Wall Lane'}, cobbled=[],
        width={'Drovers Row': 96, 'Wall Lane': 96, 'Cattle Road': 110, 'Gate Street': 96, 'Lane': 84},
        square=None, drop_ew_in_square=False,
        extra_streets=[('Gate Street', 'ns', [(1180, 1745), (1930, 1780)]),           # the lane to the gate
                       ('Cattle Road', 'ew', [(1720, 1905), (2400, 2190), (3400, 2690)])],
        north='old_N', fill_S=['timber_S'],
        place=[('brewery', 2100, 780, False), ('byre', 2230, 2010, False)],
        pens=[(1950, 2330, 2650, 2700)],
        wall=[(-900, 2340), (400, 2150), (1320, 1870), (1780, 1910), (2250, 1540), (3070, 1020), (3820, 370)],
        spawn=(1300, 1500)),
}


class Occ:
    def __init__(self, W, H, block):
        self.W, self.H = W, H
        self.block = cv2.resize(block, (W // 4 + 1, H // 4 + 1), interpolation=cv2.INTER_NEAREST) > 0

    def free(self, r, m=6):
        x0, y0, x1, y1 = r
        if x0 < 20 or y0 < 20 or x1 > self.W - 20 or y1 > self.H - 20: return False
        return not self.block[int(y0 - m) // 4:int(y1 + m) // 4 + 1, int(x0 - m) // 4:int(x1 + m) // 4 + 1].any()

    def take(self, r):
        x0, y0, x1, y1 = r
        self.block[max(0, int(y0) // 4):int(y1) // 4 + 1, max(0, int(x0) // 4):int(x1) // 4 + 1] = True


def bld(t, x, yb, street=None, flip=False):
    i = TYPES[t]; sp = i['stem'] + '.png'
    return dict(type=t, dir='E' if t.endswith('_E') else 'S', sprite=sp, art=i['art'], x=round(float(x), 1), y=round(float(yb), 1),
                fw=i['fw'], fd=i['fd'], sw=i['w'], sh=i['h'], base=i['base'], eaves=i['eaves'], street=street, flip=flip,
                fade=[float(x) - i['eaves'], float(yb) - i['base'], float(x) - i['eaves'] + i['w'], float(yb) - i['fd']])


def put(occ, B, t, x, yb, street=None, flip=False, m=6, force=False):
    i = TYPES[t]; r = (x, yb - i['fd'], x + i['fw'], yb)
    if force or (occ.free(r, m) and yb - i['base'] >= 0):
        occ.take(r); B.append(bld(t, x, yb, street, flip)); return True
    return False


def along(occ, B, s, side, cfg, below):
    f = ML.edge_fn(s); lo, hi = s['c0'] + 30, s['c1'] - 30; name = s['name']
    c = lo + random.uniform(0, 30); run = 0
    while c < hi:
        if s['kind'] == 'ew':
            t = random.choice(cfg['fill_S']) if side == 'north' else cfg['north']
            flip = random.random() < 0.5
        else:
            t = 'timber_E'; flip = side == 'east'          # E view mirrored = the W view
        i = TYPES[t]; sb = random.uniform(0, 14)
        span = np.arange(c, c + (i['fw'] if s['kind'] == 'ew' else i['fd']) + 1, 4)
        if span[-1] > hi: break
        e0, e1 = f(span)
        if s['kind'] == 'ew':
            if side == 'north': yb = float(e0.min()) - sb
            else: yb = float(e1.max()) + sb + i['fd']
            x = c
        else:
            x = float(e0.min()) - sb - i['fw'] if side == 'west' else float(e1.max()) + sb
            yb = c + i['fd']
        if below(x + i['fw'] / 2, yb) and put(occ, B, t, x, yb, name, flip):
            run += 1
            step = i['fw'] if s['kind'] == 'ew' else i['fd']
            c += step + (random.uniform(16, 32) if run % random.randint(2, 4) == 0 else random.uniform(2, 8))
        else:
            c += 16


def build(key, cfg):
    random.seed(41 + len(key))
    PX0, PY0, PX1, PY1 = cfg['box']; W, H = (PX1 - PX0) * K, (PY1 - PY0) * K
    P = np.asarray(Image.open(ML.PLAN).convert('RGB'))[PY0:PY1, PX0:PX1].astype(np.int32)
    r, g, b = P[..., 0], P[..., 1], P[..., 2]
    road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18)
    road = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    S = ML.streets(road)
    sq = cfg['square']
    if sq and cfg['drop_ew_in_square']:
        S = [s for s in S if not (s['kind'] == 'ew' and np.mean([(p[1] + p[2]) / 2 for p in s['pts']]) > sq[1]
                                  and np.mean([(p[1] + p[2]) / 2 for p in s['pts']]) < sq[3] and s['c1'] - s['c0'] < 900)]
    for s in S:
        s['name'] = cfg['names'][s['kind']] if s['c1'] - s['c0'] > 600 else 'Lane'
    for name, kind, pts in cfg['extra_streets']:
        pts = np.array(pts, float); cs = np.arange(pts[0, 0], pts[-1, 0] + 1, 10)
        cen = np.interp(cs, pts[:, 0], pts[:, 1])
        S.append(dict(kind=kind, name=name, c0=float(cs[0]), c1=float(cs[-1]), pts=[[float(c), float(m) - 5, float(m) + 5] for c, m in zip(cs, cen)]))
    road_w = np.zeros((H, W), np.uint8)
    for s in S:
        wd = cfg['width'][s['name']] / 2
        for p in s['pts']:
            c = (p[1] + p[2]) / 2; p[1], p[2] = c - wd, c + wd
        p = np.array(s['pts']); ext = 60
        a = np.concatenate([np.stack([p[:, 0], p[:, 1]], 1), np.stack([p[:, 0], p[:, 2]], 1)[::-1]])
        a[0, 0] -= ext; a[-1, 0] -= ext; a[len(p) - 1, 0] += ext; a[len(p), 0] += ext
        if s['kind'] == 'ns': a = a[:, ::-1]
        cv2.fillPoly(road_w, [a.round().astype(np.int32)], 1)
    sqm = np.zeros((H, W), np.uint8)
    if sq: cv2.rectangle(sqm, sq[:2], sq[2:], 1, -1)
    occ = Occ(W, H, np.clip(road_w + sqm, 0, 1)); B = []
    for t, x, yb, flip in cfg['place']:
        if not put(occ, B, t, x, yb, 'placed', flip, m=2):
            print(key, t, 'overlaps; placed as asked'); put(occ, B, t, x, yb, 'placed', flip, force=True)
    for r_ in cfg.get('keep_clear', []): occ.take(r_)
    walls, walls_v = [], []
    for x0, y0, x1, y1 in cfg.get('pens', []):
        occ.take((x0 - 10, y0 - 10, x1 + 10, y1 + 10))
        walls += [[x0, y0, x1 - x0, 'fence'], [x0, y1, (x1 - x0) * 0.4, 'fence'], [x0 + (x1 - x0) * 0.6, y1, (x1 - x0) * 0.4, 'fence']]
        walls_v += [[x0, y0, y1 - y0, 'fence'], [x1, y0, y1 - y0, 'fence']]
    # inside the city wall only (Drovers' End: the wall runs diagonally across the map)
    if 'wall' in cfg:
        wl = np.array(cfg['wall'], float)
        below = lambda x, y: y < np.interp(x, wl[:, 0], wl[:, 1]) - 60
    else:
        below = lambda x, y: y < cfg.get('wall_y', H) - 20
    order = sorted(S, key=lambda s: 0 if s['name'] in cfg['names'].values() else 1)
    for s in order:
        if s['name'] == 'Cattle Road': continue
        for sd in (('west', 'east') if s['kind'] == 'ns' else ('north', 'south')):
            along(occ, B, s, sd, cfg, below)
    # the blocks behind the street fronts: rows of houses, spaced so each row's front shows over the row in front
    yb = 300.0
    while yb < H - 30:
        x = 40 + random.uniform(0, 140)
        while x < W - 60:
            t = random.choice(cfg['fill_S'])
            if below(x + 100, yb) and put(occ, B, t, x, yb, None, random.random() < 0.5, m=30):
                x += TYPES[t]['fw'] + random.uniform(60, 150)
            else:
                x += 24
        yb += random.uniform(380, 440)
    data = dict(name=key, size=[W, H], city_offset=[PX0 * K, PY0 * K], plan_box=list(cfg['box']),
                art_dir='res://art/game/%s/' % key, streets=[dict(name=s['name'], kind=s['kind'], pts=s['pts'][::2]) for s in S],
                squares=[list(sq)] if sq else [], cobbled=cfg['cobbled'], river=[], walls=walls, walls_v=walls_v,
                spawn=list(cfg['spawn']), buildings=sorted(B, key=lambda b: b['y']))
    if 'wall' in cfg: data['city_wall'] = cfg['wall']
    os.makedirs(os.path.join(ROOT, 'art/game/%s/ground' % key), exist_ok=True)
    json.dump(data, open(os.path.join(ROOT, 'data/%s.json' % key), 'w'), indent=1)
    np.savez_compressed('/tmp/%s_masks.npz' % key, road=road_w, river=np.zeros_like(road_w), square=sqm)
    from collections import Counter
    print(key, W, H, 'buildings', len(B), dict(Counter(b['type'] for b in B)))
    print('  streets', [(s['name'], s['kind'], int(s['c0']), int(s['c1'])) for s in S])


if __name__ == '__main__':
    for k, c in DISTRICTS.items():
        build(k, c)
