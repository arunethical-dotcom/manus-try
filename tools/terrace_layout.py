#!/usr/bin/env python3
"""Batch 6: the High Terrace and Scholars' Close, west of the castle - one map, from the city plan (1 plan px = 10 world px).

Places (the user's map with two red boxes, matched to the plan):
  - the High Terrace, plan (1067, 620)-(1225, 714): the noble mansion at the back with the stables to its right; town
    houses and the guard lodge along the front lane, a cypress drive through the row up to the mansion's door;
  - Scholars' Close, plan (981, 1005)-(1100, 1125): a college round a court. Gatehouse south (only its towers are solid,
    Kael walks through the arch), great hall north, library west, lodging east, observatory north-east. Flagstone walks
    join every door, lawns between them;
  - round them the plan's own streets with noble houses near the High Street's upper end and plainer ones in the south,
    the plan's round park, its woods outside the city wall, and the castle's green kept free on the east.
Every batch 6 sprite carries ground shapes measured on the picture ('solids'); the pack's ground line sits 2-9 px above
the foot of the walls, corrected here ('s'). Trees are the castle's own wind trees (scripts/Trees.gd), cypresses the pack's.

    python3 tools/terrace_layout.py && python3 tools/anvil_row_ground.py high_terrace
"""
import json, math, os, random, sys
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import market_layout as ML, terrace_paving

ROOT = ML.ROOT; ART = 'res://art/game/high_terrace/'; K = 10
PX0, PY0, PX1, PY1 = 805, 595, 1235, 1155; W, H = (PX1 - PX0) * K, (PY1 - PY0) * K
O = json.load(open(os.path.join(ROOT, 'art/game/high_terrace/offsets.json')))
rnd = random.Random(6)
L = lambda *p: [((x - PX0) * K, (y - PY0) * K) for x, y in p]                    # plan px -> this map

# s: foot of the walls below the pack's ground line; wall: x of the walls; solids: ground shapes from the pack's corner; lot: depth kept free
T = {
 'townhouse': dict(f='51_noble_townhouse_S', s=5, wall=(0, 176), solids=[(0, -53, 176, 5), (94, 0, 114, 8)]),
 'mansion': dict(f='52_noble_mansion_S', s=6, wall=(-7, 367), solids=[(-7, -66, 367, 6), (133, 0, 153, 14), (204, 0, 224, 14)]),
 'townhouse_E': dict(f='53_noble_townhouse_E', s=4, wall=(0, 150), solids=[(0, -71, 150, 4), (146, -6, 166, 4), (67, 0, 88, 10)]),
 'stables': dict(f='54_noble_stables_S', s=2, wall=(0, 302), solids=[(0, -44, 302, 2), (-36, -6, 0, 6), (300, -6, 320, 7)]),
 'lodge': dict(f='55_guard_lodge_S', s=4, wall=(-5, 205), solids=[(-5, -50, 82, 4), (82, -14, 205, 4)]),
 'hall': dict(f='56_college_great_hall_S', s=4, wall=(-11, 262), solids=[(-11, -77, 262, 4)]),
 'library': dict(f='57_college_library_S', s=3, wall=(-2, 298), solids=[(-2, -50, 298, 3), (34, 0, 54, 8), (241, 0, 261, 8)]),
 'lodging_S': dict(f='58_scholars_lodging_S', s=4, wall=(0, 298), solids=[(0, -30, 66, 10), (60, -46, 298, 4), (192, 0, 212, 9)]),
 'gatehouse': dict(f='59_college_gatehouse_S', s=4, wall=(-2, 236), solids=[(-2, -38, 78, 4), (150, -38, 236, 4), (44, 0, 65, 11), (163, 0, 184, 11)]),
 'observatory': dict(f='60_observatory_tower_S', s=9, wall=(-8, 98), solids=[(-8, -40, 98, 0), (6, -55, 84, 9), (-5, 0, 18, 17), (78, -10, 116, 8)]),
 'cypress': dict(f='prop_cypress', s=0, wall=(-7, 7), solids=[(-6, -6, 6, 1)]),
}
O['bench'] = dict(w=40.0, h=22.0, godot_sprite_offset=[-40.0, -44.0], effects_to_animate=[])        # the castle garden's bench
T['bench'] = dict(f='bench', s=0, wall=(-18.0, 18.0), solids=[(-18.0, -8, 18.0, 0)])
# houses of the earlier batches, with the numbers they have in the stitched city
OLD = {}
for b in json.load(open(os.path.join(ROOT, 'data/city.json')))['buildings']:
    if 'solids' not in b: OLD.setdefault(b['sprite'][:-4], b)
# how often each kind of house may come, against the others
NOBLE_S = {'townhouse': 6, '08_house_large_S': 5, '13_town_house_S': 3, '17_town_house_narrow_S': 2, '23_priests_house_S': 1.2}
NOBLE_E = {'townhouse_E': 6, '09_house_large_E': 4, '15_town_house_E': 3}
PLAIN_S = {'13_town_house_S': 3, '39_timber_house_S': 4, '24_old_house_S': 4, '17_town_house_narrow_S': 3, '02_house_medium_S': 3, '28_stone_cottage_S': 2, '06_house_small_S': 2, '08_house_large_S': 1.5}
PLAIN_E = {'15_town_house_E': 3, '40_timber_house_E': 4, '26_old_house_E': 4, '04_house_medium_E': 3}


def bld(t, x, yb, flip=False, street=None):
    """x = where the walls start, yb = the foot of the walls"""
    if t in T:
        i = T[t]; o = O[i['f']]; a, b = i['wall']; s = i['s']; w, h = o['w'], o['h']; x0 = o['godot_sprite_offset'][0] / 2
        base = -o['godot_sprite_offset'][1] / 2 + s; R = [[r[0], r[1] - s, r[2], r[3] - s] for r in i['solids']]; fx = [dict(e, y=e['y'] - s) for e in o['effects_to_animate']]
        if flip:
            m = a + b; x0 = m - (x0 + w); R = [[m - r[2], r[1], m - r[0], r[3]] for r in R]
            for e in fx: e['x'] = m - e['x']
        ox = x - a; top = min(r[1] for r in R)
        d = dict(type=t, dir='S', sprite=i['f'] + '.png', art=ART, x=round(ox, 1), y=round(yb, 1), fw=b, fd=-top, sw=w, sh=h, base=base, eaves=-x0, street=street, flip=flip,
                 solids=R, fade=[ox + a - 6, yb - base + 6, ox + b + 6, yb + top + 6])
        if t == 'gatehouse': d['fade'] = [ox + a, yb - base + 10, ox + b, yb - 45]             # up to where the arch's opening shows him again
        if t == 'bench': d['prop'] = True; d['fade'] = [0, 0, 0, 0]
        if t == 'cypress': d['prop'] = True; d['fade'] = [ox - 12, yb - 170, ox + 12, yb - 8]
        if fx: d['effects'] = fx
        return d
    q = OLD[t]; d = {k: q[k] for k in ('type', 'dir', 'sprite', 'fw', 'fd', 'sw', 'sh', 'base', 'eaves')}
    d.update(art=q.get('art') or 'res://art/game/anvil_row/', x=round(x, 1), y=round(yb, 1), flip=flip, street=street)
    d['fade'] = [x - d['eaves'], yb - d['base'], x - d['eaves'] + d['sw'], yb - d['fd']]
    return d


def rect(b):                                                    # the ground it takes
    if 'solids' in b: return (b['x'] + min(r[0] for r in b['solids']), b['y'] + min(r[1] for r in b['solids']), b['x'] + max(r[2] for r in b['solids']), b['y'] + max(r[3] for r in b['solids']))
    return (b['x'], b['y'] - b['fd'], b['x'] + b['fw'], b['y'])
def pic(b): return (b['x'] - b['eaves'], b['y'] - b['base'], b['x'] - b['eaves'] + b['sw'], b['y'] - b['base'] + b['sh'])


def main():
    P = np.asarray(Image.open(ML.PLAN).convert('RGB'))[PY0:PY1, PX0:PX1].astype(np.int32); r, g, b = P[..., 0], P[..., 1], P[..., 2]
    # ---------------------------------------------------------------- streets: traced on the plan, as centre lines
    ST = [('High Street', 128, True, L((972, 632), (985, 655), (1000, 690), (1016, 730), (1027, 760), (1037, 790), (1047, 830), (1056, 870), (1064, 905), (1074, 950), (1086, 985), (1100, 1020), (1118, 1055), (1140, 1090), (1166, 1118), (1200, 1140), (1240, 1155))),
          ('Wall Lane', 84, False, L((876, 816), (910, 802), (950, 788), (990, 772), (1027, 757))),
          ('Park Lane', 84, False, L((1068, 972), (1030, 980), (998, 990), (978, 1006), (966, 1030), (960, 1060), (959, 1100), (960, 1160))),
          ('Orchard Lane', 78, False, L((832, 1080), (870, 1055), (910, 1030), (945, 1005), (975, 1004))),
          ('Terrace Lane', 96, True, [(2180, 1160), (2600, 1140), (3300, 1130), (4060, 1126)]),
          ('College Lane', 90, True, [(1550, 5350), (2330, 5344), (3000, 5352), (3500, 5330), (3810, 5290)])]
    road = np.zeros((H, W), np.uint8); streets = []; lines = {}
    def smooth(p):
        p = np.array(p, float); t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); u = np.arange(0, t[-1] + 1, 12)
        q = np.stack([np.interp(u, t, p[:, k]) for k in (0, 1)], 1); k = 21; e = np.pad(q, ((k, k), (0, 0)), mode='reflect', reflect_type='odd'); g_ = np.exp(-np.linspace(-2, 2, 2 * k + 1) ** 2); g_ /= g_.sum()
        return np.stack([np.convolve(e[:, j], g_, 'valid') for j in (0, 1)], 1)
    cob = []
    for name, wd, c, pts in ST:
        q = smooth(pts); lines[name] = (q, wd); cv2.polylines(road, [q.round().astype(np.int32)], False, 1, wd)
        if c: cob.append((q, wd))
    park = L((942, 922))[0]; PR = 470
    lawns = []; squares = []
    keepgreen = L((1240, 690), (1226, 700), (1198, 726), (1190, 850), (1184, 970), (1210, 996), (1240, 1012))
    lawns.append(keepgreen); lawns.append([(park[0] + PR * math.cos(a), park[1] + PR * 1.0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40)])
    wall = np.array(L((1030, 578), (990, 608), (945, 648), (925, 683), (880, 770), (848, 863), (826, 960), (813, 1057), (810, 1160)), float); o_ = np.argsort(wall[:, 1]); wall = wall[o_]
    inside = lambda x, y: x > np.interp(y, wall[:, 1], wall[:, 0]) + 110

    B, walls, walls_v = [], [], []
    add = lambda *a, **k: (B.append(bld(*a, **k)), B[-1])[1]
    # ================================================================ the High Terrace
    HT = 'The High Terrace'; MX, FR, BK = 3180, 1066, 640                        # the drive's line, front row, back row
    add('mansion', MX - 187, BK, street=HT); add('stables', 3560, BK + 40, street=HT)
    add('townhouse_E', 2652, FR, flip=True, street=HT); add('townhouse', 2868, FR + 2, street=HT); add('lodge', 3296, FR + 1, street=HT)
    add('townhouse', 3580, FR, flip=True, street=HT); add('townhouse_E', 3812, FR + 1, street=HT)
    squares.append([[MX - 42, BK + 40, MX + 42, FR + 22], [MX - 128, BK + 10, MX + 128, BK + 82]])
    for y in (BK + 222, BK + 404):
        for sx in (-1, 1): add('cypress', MX + sx * 70 - 7, y)
    for sx in (-1, 1): add('cypress', MX + sx * 222 - 7, BK + 30)
    EX0, EX1, EY = 2620, 4030, 286                                               # the estate's low wall, open at the drive and by the stables' yard
    walls += [[EX0, EY, EX1 - EX0], [EX0, FR, 28], [2806, FR, 56], [3048, FR, MX - 46 - 3048], [MX + 46, FR, 3290 - MX - 46], [3784, FR, 24], [3984, FR, EX1 - 3984]]
    walls_v += [[EX0, EY, FR - EY], [EX1, EY, FR - EY]]
    lawns.append([(EX0 + 6, EY + 6), (EX1 - 6, EY + 6), (EX1 - 6, FR - 90), (EX0 + 6, FR - 90)])
    # ================================================================ Scholars' Close
    SC = "Scholars' Close"; CX, GY, CY, HY = 2330, 5272, 4900, 4580
    add('hall', CX - 136, HY, street=SC); add('observatory', 2690, HY - 14, street=SC); add('library', 1800, CY, street=SC); add('lodging_S', 2562, CY, street=SC); add('gatehouse', CX - 116, GY, street=SC)
    squares.append([[CX - 34, HY + 20, CX + 34, GY + 36], [1880, CY + 12, 2820, CY + 64], [CX - 104, HY + 8, 2800, HY + 56]])
    for x, y in ((CX - 66, HY + 226), (CX + 66, HY + 226), (CX - 160, GY - 8), (CX + 160, GY - 8)): add('cypress', x - 7, y)
    for x, y in ((CX - 150, CY + 8), (CX + 150, CY + 8), (CX - 210, HY + 70), (CX + 210, HY + 70)): add('bench', x - 20, y)
    for sx in (-1, 1): add('bench', MX + sx * 160 - 20, BK + 70)
    QX0, QX1, QY = 1772, 2912, 4176
    walls += [[QX0, GY, CX - 120 - QX0], [CX + 120, GY, QX1 - CX - 120], [QX0, QY, QX1 - QX0]]; walls_v += [[QX0, QY, GY - QY], [QX1, QY, GY - QY]]
    lawns.append([(QX0, QY), (QX1, QY), (QX1, GY), (QX0, GY)])

    # ================================================================ the houses round about
    taken = road.copy()
    def take(x0, y0, x1, y1): cv2.rectangle(taken, (int(x0), int(y0)), (int(x1), int(y1)), 1, -1)
    take(EX0 - 30, EY - 30, EX1 + 30, FR + 30); take(QX0 - 30, QY - 40, QX1 + 30, GY + 40)
    cv2.fillPoly(taken, [np.array(keepgreen).round().astype(np.int32)], 1); cv2.circle(taken, tuple(map(int, park)), PR + 20, 1, -1)
    fronts = [pic(q) for q in B if q['type'] not in ('cypress', 'bench')]
    def put(t, x, yb, flip, street, gap=10, hide=0.4):
        q = bld(t, x, yb, flip, street); R = rect(q); V = pic(q)
        if R[0] < 30 or V[1] < -24 or R[2] > W - 20 or R[3] > H - 12 or not inside(R[0], R[3]) or not inside(R[0], R[1]): return None
        if taken[max(0, int(R[1] - gap)):int(R[3] + gap), max(0, int(R[0] - gap)):int(R[2] + gap)].any(): return None
        y0 = max(0, int(V[1] + 20))                                               # it must not stand over a street or over the two districts
        if road[y0:int(R[1]), max(0, int(R[0])):int(R[2])].sum() > 0.15 * (R[2] - R[0]) * max(1, R[1] - y0): return None
        for f in fronts:                                                          # nor hide a front already standing (its lowest 110 px)
            w = min(V[2], f[2]) - max(V[0], f[0]); h = min(V[3], f[3]) - max(V[1], f[3] - 120)
            if w > 0 and h > 0 and V[3] > f[3] and w * h > hide * 120 * (f[2] - f[0]): return None
            h = min(V[3], f[3]) - max(V[3] - 120, f[1])
            if w > 0 and h > 0 and V[3] < f[3] and w * h > hide * 120 * (V[2] - V[0]): return None
        if near(q['type'], q['x'], q['y'], 330): return None
        used[t] = used.get(t, 0) + 1; B.append(q); fronts.append(V); take(*R); return q
    noble = lambda x, y: y < 3900 - 0.15 * x
    used = {}
    def pick(lst):                                                                # the kind that is most overdue, with some chance
        return min(lst, key=lambda t: (used.get(t, 0) + rnd.uniform(.2, 1.6)) / lst[t])
    def near(t, x, y, d): return any(q['type'] == t and (q['x'] - x) ** 2 + 1.5 * (q['y'] - y) ** 2 < d * d for q in B)
    for name in ('High Street', 'Park Lane', 'Wall Lane', 'Orchard Lane', 'Terrace Lane', 'College Lane'):
        q, wd = lines[name]; d = np.gradient(q, axis=0); d /= np.hypot(d[:, 0], d[:, 1])[:, None]
        for side in (-1, 1):
            i = rnd.randint(2, 8)
            while i < len(q) - 2:
                x, y = q[i]; steep = abs(d[i, 1]) > 0.62; N = noble(x, y); ok = None
                if steep:                                                         # beside the street: gable to us, door on the street
                    east = side > 0
                    if rnd.random() < .72: t = pick(NOBLE_E if N else PLAIN_E); fl = east if t in T else east
                    else: t = pick(NOBLE_S if N else PLAIN_S); fl = rnd.random() < .5
                    w = bld(t, 0, 0)['fw']; sb = wd / 2 / abs(d[i, 1]) + rnd.uniform(12, 26)
                    for _ in range(20):
                        ok = put(t, x + sb if east else x - sb - w, y, fl, name)
                        if ok: break
                        sb += 9
                    step = 27 if N else 20
                else:                                                             # along the street
                    t = pick(NOBLE_S if N else PLAIN_S); w = bld(t, 0, 0)['fw']; h = bld(t, 0, 0)['base']; fl = rnd.random() < .5 and t[:2] != '13'
                    if side < 0:
                        yb = y - wd / 2 - rnd.uniform(10, 20)
                        for _ in range(12):
                            ok = put(t, x - w / 2, yb, fl, name)
                            if ok: break
                            yb -= 9
                    else:                                                         # south of it: set back, so the street stays open to the eye
                        yb = y + wd / 2 + h * .82
                        for _ in range(6):
                            ok = put(t, x - w / 2, yb, fl, name)
                            if ok: break
                            yb += 22
                    step = int((w + (rnd.uniform(40, 90) if N else rnd.uniform(14, 40))) / 12)
                i += step if ok else 3
    # behind the street fronts: villas in gardens in the north, a closer town in the south
    for hide_, gap_ in ((.2, 40), (.3, 24), (.4, 16)):
      yb = 330.0
      while yb < H - 20:
        x = 40 + rnd.uniform(0, 160)
        while x < W - 60:
            N = noble(x, yb)
            if N and hide_ > .3: x += 60; continue                               # the noble quarter keeps its gardens
            t = pick(NOBLE_S if N else PLAIN_S); q = put(t, x, yb + rnd.uniform(-30, 30), rnd.random() < .5 and t[:2] != '13', None, gap=gap_, hide=hide_)
            x += (q['fw'] + (rnd.uniform(110, 260) if N else rnd.uniform(30, 90))) if q else 30
        yb += 130
    # ================================================================ trees
    trees = []; S3 = json.load(open(os.path.join(ROOT, 'data/trees.json'))); names = list(S3['sprites'])
    def tree(x, y, kind=None, k=1.0, need=70, force=False):
        x, y = float(x), float(y)
        if not force:
            if x < 60 or x > W - 60 or y < 40 or y > H - 20 or taken[max(0, int(y - 34)):int(y + 24), max(0, int(x - 40)):int(x + 40)].any(): return False
            hw, th = 150 * k, 330 * k                                             # nor over a street
            if road[max(0, int(y - th)):int(y), max(0, int(x - hw)):int(x + hw)].mean() > .04: return False
            if any(p[0] - 60 * k < x < p[2] + 60 * k and p[3] - 110 < y and y - 330 * k < p[3] and y > p[3] + 4 for p in fronts): return False   # not in front of a house
        if any((x - q['x']) ** 2 + 2.6 * (y - q['y']) ** 2 < (need * 2) ** 2 for q in trees): return False
        kind = kind or rnd.choices(['elder_oak', 'silverbark', 'weeping_heart'], (4, 5, 2))[0]
        nm = rnd.choice([n for n in names if n.startswith(kind)]); base = S3['kinds'][kind]['scale']
        trees.append(dict(name=nm, kind=kind, x=round(x, 1), y=round(y, 1), flip=rnd.random() < .5, scale=round(base * k * rnd.uniform(.86, 1.08), 3), seed=rnd.randint(1, 99999))); return True
    # the estate and the college
    for x, y, kd, k in ((2760, 560, 'elder_oak', 1.0), (2850, 740, 'weeping_heart', .85), (3470, 420, 'silverbark', 1.0), (3965, 600, 'silverbark', .95), (2730, 400, 'silverbark', .95),
                        (1880, 4460, 'elder_oak', 1.0), (2080, 4400, 'silverbark', .9), (1905, 5236, 'weeping_heart', .85), (2760, 5236, 'weeping_heart', .85), (2570, 4470, 'silverbark', .9)): tree(x, y, kd, k, force=True)
    for _ in range(900):                                                          # the park: a grove with a clearing
        a, rr = rnd.uniform(0, 2 * math.pi), PR * math.sqrt(rnd.random()) * .97
        x, y = park[0] + rr * math.cos(a), park[1] + rr * math.sin(a)
        if math.hypot(x - park[0] - 60, (y - park[1] - 90) * 1.3) < 170: continue
        if not taken[int(y), int(x)] or math.hypot(x - park[0], y - park[1]) < PR - 20: tree(x, y, None, .92, 58, force=True) if sum(math.hypot(t['x'] - park[0], t['y'] - park[1]) < PR for t in trees) < 17 else None
    for cx, cy, rx, ry, n in ((838, 650, 36, 40, 26), (828, 790, 32, 50, 26)):    # the woods outside the wall
        x0, y0 = L((cx, cy))[0]; m = 0
        for _ in range(600):
            a, rr = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random()); m += tree(x0 + rx * K * rr * math.cos(a), y0 + ry * K * rr * math.sin(a), None, 1.0, 62)
            if m >= n: break
    m = 0
    for _ in range(2500):                                                         # and one here and there in the gardens
        x, y = rnd.uniform(400, W - 60), rnd.uniform(300, H - 60)
        if inside(x, y) and tree(x, y, None, .85, 130): m += 1
        if m >= 30: break

    data = dict(name='high_terrace', size=[W, H], city_offset=[PX0 * K, PY0 * K], plan_box=[PX0, PY0, PX1, PY1], art_dir=ART, streets=[], cobble_lines=[[q[::4].round(1).tolist(), wd] for q, wd in cob],
                squares=[], floors=terrace_paving.main(squares), lawns=[[[round(x, 1), round(y, 1)] for x, y in q] for q in lawns], tended=.55, cobbled=[], river=[], walls=walls, walls_v=walls_v, city_wall=wall.tolist(),
                spawn=[MX, FR + 60], buildings=sorted(B, key=lambda q: q['y']), trees=trees,
                districts=dict(high_terrace=[2620, 250, 4200, 1190], scholars_close=[1760, 4100, 2950, 5300]))
    os.makedirs(os.path.join(ROOT, 'art/game/high_terrace/ground'), exist_ok=True)
    json.dump(data, open(os.path.join(ROOT, 'data/high_terrace.json'), 'w'), indent=1, default=float)
    np.savez_compressed('/tmp/high_terrace_masks.npz', road=road, river=np.zeros_like(road))
    from collections import Counter
    print(W, H, 'buildings', len(B), 'trees', len(trees), Counter(q['type'] for q in B).most_common())
    for n, q in enumerate(B):                                                     # overlaps, for the eye
        for p in B[n + 1:]:
            a, c = rect(q), rect(p)
            if min(a[2], c[2]) > max(a[0], c[0]) + 1 and min(a[3], c[3]) > max(a[1], c[1]) + 1: print('overlap', q['type'], p['type'], a, c)


if __name__ == '__main__': main()
