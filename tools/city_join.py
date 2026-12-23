#!/usr/bin/env python3
"""The whole city on one map: the stitched city (tools/city_src/core.json: Market, Hillfoot, Temple Rise, Anvil Row,
Wheatgate, Drovers' End, Warrens, Tanners' Reach) and the High Terrace with Scholars' Close (tools/city_src/
high_terrace.json), joined where the city plan puts them, and the rest of the town inside the wall filled in from the
plan: its streets, squares and pond park (a grove: no water, the user), houses in the plan's roof colours.
The castle stands in the middle at its real size (scripts/World.gd loads this city round it: castle (0, 0) is city
CASTLE). It is bigger than the plan's green, so the ground north and west of it is moved outwards (warp()): the old
city keeps its place south of it, the High Terrace goes west, the north quarter north.

The old city keeps its picture: it is moved by whole ground chunks (SX, SY), so chunks nothing changed on are reused.

    python3 tools/city_join.py [preview.png]      # writes data/city.json, /tmp/city_road.npy, /tmp/city_dirty.json
    python3 tools/city_ground.py maps ; python3 tools/city_ground.py tiles 0 2 & python3 tools/city_ground.py tiles 1 2
    python3 tools/city_ground.py finish
"""
import json, math, os, random, sys
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import market_layout as ML, city_wall_fit
Image.MAX_IMAGE_PIXELS = None
ROOT = ML.ROOT; SRC = os.path.join(ROOT, 'tools/city_src'); K = 10
SX, SY = 8192, 8192                                          # where the old city's corner goes (whole 1024 px chunks)
core = json.load(open(os.path.join(SRC, 'core.json'))); ht = json.load(open(os.path.join(SRC, 'high_terrace.json')))
OX, OY = core['city_offset'][0] - SX, core['city_offset'][1] - SY                # this map's corner in city world px
W, H = 26400 - OX, 20400 - OY
CASTLE = (5120, 1536)                                        # the castle map's corner on this map (whole 512 px tiles: the grass runs on)
MW, MH, MN = 1680, 500, 2100                                 # the west goes this far west and north, the north quarter this far north
HX, HY = ht['city_offset'][0] - OX - MW, ht['city_offset'][1] - OY - MH
CW, CH_ = core['size']; TW, TH = ht['size']


def warp(x, y):
    """plan px -> this map: the plan opened up round the castle"""
    end = 1700 if y < 640 else 1385
    w = min(1, max(0, (end - x) / (end - 1235)))
    west = -MN if y <= 590 else (-MN + (MN - MH) * (y - 590) / 50 if y < 640 else -MH)
    east = -MN * min(1, max(0, (1000 - y) / 300))
    v = min(1, max(0, (1385 - x) / 150))
    return x * K - OX - MW * w, y * K - OY + west * v + east * (1 - v)


L = lambda *p: [warp(x, y) for x, y in p]
rnd = random.Random(7)
Q = 4                                                                            # occupancy grid, world px per cell

# streets that the two maps did not have, traced on the plan: name, width, cobbled, centre line
NEW = [
 ('High Street', 124, True, [(1200, 1140), (1240, 1155), (1290, 1173), (1340, 1188), (1392, 1199)]),
 ('Tradeway', 170, True, [(730, 1215), (775, 1231), (803, 1239), (822, 1242), (875, 1249), (972, 1266), (1065, 1282), (1185, 1305), (1295, 1322), (1405, 1333.5)]),
 ('Close Lane', 84, False, [(960, 1148), (964, 1190), (972, 1266), (968, 1330), (960, 1410), (952, 1490), (943, 1607)]),
 ('Park Row', 84, False, [(1163, 1116), (1169, 1150), (1177, 1230), (1185, 1305), (1186, 1410), (1181, 1500), (1177, 1617)]),
 ('Pond Lane', 84, False, [(1353, 1192), (1371, 1250), (1396, 1326)]),
 ('Orchard Row', 78, False, [(853, 1425), (945, 1432), (1005, 1420), (1058, 1396)]),
 ('Potters Lane', 84, False, [(1082, 1490), (1177, 1497), (1285, 1504), (1388, 1508.8)]),
 ('Strand Lane', 96, False, [(915, 1608), (1065, 1614), (1177, 1618), (1265, 1622), (1330, 1619), (1392, 1613.5)]),
 ('South Lane', 96, False, [(973, 1770), (1165, 1773), (1285, 1770), (1388, 1762)]),
 ('Wheat Street', 110, False, [(1082, 1867), (1215, 1872), (1305, 1867), (1388, 1854.5)]),
 ('Gatewell Lane', 78, False, [(1297, 1868), (1304, 1915), (1312, 1962)]),
 ('Castle Lane', 84, False, [(1392, 1032), (1393, 1090), (1387, 1150), (1383, 1198)]),
 ('Hill Street', 110, True, [(2309, 664), (2292, 694), (2258, 722), (2222, 790), (2200, 880), (2177, 970), (2142, 1040), (2108, 1088), (2061, 1122.5)]),
 ('Hill Street', 84, True, [(2061, 1122.5), (2020, 1143), (1960, 1168), (1884, 1190)]),
 ('Lantern Lane', 84, False, [(2300, 680), (2324, 716), (2333, 752), (2347, 810), (2360, 885), (2372, 955), (2363, 1030), (2350, 1110), (2340, 1190), (2329, 1275)]),
 ('Cross Lane', 84, False, [(2178, 970), (2265, 963), (2372, 955), (2430, 958), (2478, 967)]),
 ('Weir Lane', 78, False, [(2333, 1270), (2375, 1190), (2404, 1146), (2428, 1125)]),
 ('Weir Lane', 78, False, [(2470, 1122.5), (2545, 1123)]),
 ('Tradeway', 170, True, [(2470, 1263.5), (2520, 1254), (2572, 1246), (2600, 1239), (2638, 1226)]),
 ('Smiths Lane', 96, False, [(2470, 1431.5), (2530, 1433), (2590, 1436)]),
 ('Strand Road', 140, True, [(2470, 1496), (2535, 1473), (2590, 1449)]),
 ('Wall Lane', 96, False, [(2470, 1791), (2495, 1781), (2517, 1772)]),
 ('Fishers Lane', 96, False, [(2470, 1655), (2510, 1649), (2560, 1640)]),
]
NEW_AT = [                                                                        # and round the castle, in this map's own px
 ('North Road', 140, True, [(10560, 10), (10592, 400), (10592, 800), (10650, 1500), (10728, 2000), (10728, 2420)]),      # to the back gate
 ('Castle Lane', 84, False, [(4780, 4618), (5080, 4660), (5190, 4900), (5215, 5600), (5180, 6400), (5160, 7000), (5290, 7480), (5650, 7840), (6300, 8150), (7000, 8250), (8300, 8262), (10728, 8262), (13000, 8272), (14700, 8300), (15840, 8440)]),
 ('Ring Lane', 84, False, [(2640, 4040), (3060, 3760), (3560, 3340), (4350, 2640), (5150, 2060), (6050, 1740), (7250, 1540), (8650, 1430), (10630, 1390), (12200, 1410), (13600, 1550), (15000, 1910), (16100, 2380), (16900, 2800), (17380, 2990)]),
 ('Gate Road', 110, True, [(2560, 4000), (2482, 3830), (2390, 3650), (2240, 3420), (1900, 3080), (1300, 2650), (600, 2280), (10, 2050)]),            # out through the North-West gate
 ('East Way', 110, True, [(17360, 2800), (17483, 2589), (17640, 2330), (17980, 1950), (18700, 1450), (19700, 1000), (20780, 620)]),      # out through the North-East gate
 ('South Road', 150, True, [(9934, 17900), (9920, 18150), (9900, 18435)]),
 ('Kingsway', 200, True, [(10728, 8160), (10690, 8280), (10622, 8420)]),
]
SQUARES = [(895, 1285, 960, 1350), (2470, 1273, 2545, 1337)]                      # the plan's two light squares outside the old map
RING = [(2380, 790), (5130, 730), (5990, 730), (8840, 790), (9870, 1090), (10700, 1680), (10960, 5120), (10960, 5560), (9900, 6260), (6780, 6290),
        (6000, 5760), (5220, 5760), (4460, 6290), (1290, 6260), (270, 5560), (270, 5120), (530, 1680), (1350, 1090)]          # the castle wall as seen, castle px
POND = (1262, 1240, 76, 44)                                                      # the pond park: a grove

NOBLE_S = {'51_noble_townhouse_S': 6, '08_house_large_S': 5, '13_town_house_S': 3, '17_town_house_narrow_S': 2, '23_priests_house_S': 1.2}
NOBLE_E = {'53_noble_townhouse_E': 6, '09_house_large_E': 4, '15_town_house_E': 3}
TOWN_S = {'13_town_house_S': 5, '17_town_house_narrow_S': 4, '39_timber_house_S': 3, '24_old_house_S': 3, '02_house_medium_S': 3, '08_house_large_S': 1.4, '21_market_shop_S': .7}
TOWN_E = {'15_town_house_E': 5, '40_timber_house_E': 3, '26_old_house_E': 3}
PLAIN_S = {'39_timber_house_S': 4, '24_old_house_S': 4, '02_house_medium_S': 3, '28_stone_cottage_S': 2.5, '06_house_small_S': 2.5, '13_town_house_S': 2}
PLAIN_E = {'40_timber_house_E': 4, '26_old_house_E': 4, '04_house_medium_E': 3, '06_house_small_E': 2}
POOR_S = {'28_stone_cottage_S': 4, '06_house_small_S': 5, '02_house_medium_S': 3, '24_old_house_S': 3, '39_timber_house_S': 2, '12_ironmonger_shop_S': .8}
POOR_E = {'06_house_small_E': 5, '04_house_medium_E': 3, '26_old_house_E': 3, '40_timber_house_E': 1.5}


def style(x, y):
    """the plan's roof colours: blue villas, orange town, tan and grey small houses"""
    if x < 10700 and y < 7600: return 'noble'
    if x < 14400 and y < 2400: return 'town'
    if x > 14400 and y < 9300: return 'town' if x < 16500 and y > 5400 else 'poor'
    if x > 17400 and y < 15000: return 'poor'
    if y > 14900: return 'plain' if x > 3700 else 'town'
    return 'town' if y > 11600 else 'plain'


KIND = {'noble': (NOBLE_S, NOBLE_E, (70, 150), (110, 240)), 'town': (TOWN_S, TOWN_E, (6, 30), (24, 80)),
        'plain': (PLAIN_S, PLAIN_E, (10, 40), (30, 90)), 'poor': (POOR_S, POOR_E, (8, 36), (24, 80))}


def smooth(p):
    p = np.array(p, float); t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); u = np.arange(0, t[-1] + 1, 12)
    q = np.stack([np.interp(u, t, p[:, k]) for k in (0, 1)], 1); k = min(21, len(q) // 3); e = np.pad(q, ((k, k), (0, 0)), mode='reflect', reflect_type='odd')
    g = np.exp(-np.linspace(-2, 2, 2 * k + 1) ** 2); g /= g.sum()
    return np.stack([np.convolve(e[:, j], g, 'valid') for j in (0, 1)], 1)


def dense_line(p):
    out = []
    for a, b in zip(p[:-1], p[1:]): out += [warp(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in np.linspace(0, 1, 5, endpoint=False)]
    return out + [warp(*p[-1])]


def solid(b):                                                                    # the ground a building takes
    if 'solids' in b:
        s = b['solids']; return (b['x'] + min(r[0] for r in s), b['y'] + min(r[1] for r in s), b['x'] + max(r[2] for r in s), b['y'] + max(r[3] for r in s))
    return (b['x'], b['y'] - b['fd'], b['x'] + b['fw'], b['y'])


def pic(b): return (b['x'] - b['eaves'], b['y'] - b['base'], b['x'] - b['eaves'] + b['sw'], b['y'] - b['base'] + b['sh'])


def moved(b, dx, dy, art):
    b = dict(b); b['x'] = round(b['x'] + dx, 1); b['y'] = round(b['y'] + dy, 1); f = b['fade']
    if f != [0, 0, 0, 0]: b['fade'] = [f[0] + dx, f[1] + dy, f[2] + dx, f[3] + dy]
    b.setdefault('art', art); b['art'] = b['art'] or art; b.setdefault('eaves', 14)
    return b


def city_wall():
    """the plan's wall line (tools/city_layout.py inside_mask, whole plan)"""
    P = np.asarray(Image.open(ML.PLAN).convert('RGB')).astype(np.int32); r, g, b = P[..., 0], P[..., 1], P[..., 2]
    tan = (np.abs(r - 188) < 16) & (np.abs(g - 173) < 16) & (np.abs(b - 137) < 18); road = (np.abs(r - 210) < 16) & (np.abs(g - 202) < 16) & (np.abs(b - 178) < 18)
    t = cv2.morphologyEx((tan | road).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    big = lambda m: (lambda n, lab, st, c: (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8))(*cv2.connectedComponentsWithStats(m, 4))
    m = big(t); ff = m.copy(); cv2.floodFill(ff, np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8), (0, 0), 2)
    m = big(cv2.morphologyEx((ff != 2).astype(np.uint8), cv2.MORPH_OPEN, np.ones((15, 15), np.uint8)))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); hull = cv2.convexHull(max(cs, key=cv2.contourArea))[:, 0]
    wet = big(cv2.morphologyEx((b > r + 25).astype(np.uint8)[1500:1900], cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))); river = np.zeros(P.shape[:2], np.uint8); river[1500:1900] = wet
    wood = cv2.morphologyEx(((g > r + 14) & (g > b + 14) & (g < 124)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); wood = cv2.morphologyEx(wood, cv2.MORPH_OPEN, np.ones((13, 13), np.uint8))
    return hull, cv2.dilate(river, np.ones((5, 5), np.uint8)), wood


def main():
    hull, river, wood = city_wall()
    gw, gh = W // Q + 1, H // Q + 1
    gridof = lambda m: cv2.warpAffine(m, np.array([[K / Q, 0, -OX / Q], [0, K / Q, -OY / Q]], float), (gw, gh), flags=cv2.INTER_NEAREST)       # a plan mask on the occupancy grid
    WALL, _, line = city_wall_fit.fit(); wallp = np.array(line, float)                 # the user's measured wall, as it stands in the game
    town = np.zeros((gh, gw), np.uint8); cv2.fillPoly(town, [(wallp / Q).round().astype(np.int32)], 1)
    grow = lambda m, px: cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * px // Q + 1,) * 2)); shrink = lambda m, px: 1 - grow(1 - m, px)
    wallg = np.zeros((gh, gw), np.uint8); hidden = wallg.copy()                     # its ground, and what it hides to the eye behind it
    for s_ in WALL['solids']:
        p_ = np.array(s_['poly'], float) + CASTLE if 'poly' in s_ else np.array([[s_['circle'][0] + CASTLE[0] + s_['r'] * dx, s_['circle'][1] + CASTLE[1] + s_['r'] * dy] for dx, dy in ((-1, -.55), (1, -.55), (1, .55), (-1, .55))])
        cv2.fillPoly(wallg, [(p_ / Q).round().astype(np.int32)], 1)
        for up_ in range(0, 260, 20): cv2.fillPoly(hidden, [((p_ - [0, up_]) / Q).round().astype(np.int32)], 1)
    for t in WALL['towers']:
        if t['sprite'] == 'gate_great': x_, y_ = np.array(t['pos']) + CASTLE; cv2.rectangle(wallg, (int(x_) // Q, int(y_ - 60) // Q), (int(x_ + 440) // Q, int(y_ + 10) // Q), 1, -1)
    inside = shrink(town, 90); inside[grow(hidden, 40) > 0] = 0; townw = grow(town, 420); river = gridof(river); woodg = gridof(wood)

    # ---------------------------------------------------------------- streets
    road = np.zeros((H, W), np.uint8); old = np.zeros((H, W), np.uint8)
    m = (np.asarray(Image.open(os.path.join(SRC, 'core_road.png'))) > 0).astype(np.uint8); old[SY:SY + CH_, SX:SX + CW] = m[:H - SY, :W - SX]
    m = (np.asarray(Image.open(os.path.join(SRC, 'high_terrace_road.png'))) > 0).astype(np.uint8); road[HY:HY + TH, HX:HX + TW] = m
    for f in ('sq',):                                                            # the strip of the east square that the old map drew as a lane
        x0, y0 = L((2470, 1266))[0]; x1, y1 = L((2481, 1345))[0]; road |= old; road[int(y0) + 80:int(y1), int(x0):int(x1)] = 0
    lines = []; cob = [[[[x + HX, y + HY] for x, y in q], wd] for q, wd in ht['cobble_lines']]; newroad = np.zeros((H, W), np.uint8)
    for name, wd, c, p in [(n_, w_, c_, dense_line(p_)) for n_, w_, c_, p_ in NEW] + NEW_AT:
        q = smooth(p); lines.append((name, wd, q)); cv2.polylines(newroad, [q.round().astype(np.int32)], False, 1, wd)
        if c: cob.append([q[::4].round(1).tolist() + [q[-1].round(1).tolist()], wd])
    road |= newroad
    squares = [[q[0] + SX, q[1] + SY, q[2] + SX, q[3] + SY] for q in core['squares']] + [(lambda m: [m[0] - (c - a) * 5, m[1] - (d - b) * 5, m[0] + (c - a) * 5, m[1] + (d - b) * 5])(L(((a + c) / 2, (b + d) / 2))[0]) for a, b, c, d in SQUARES]

    # ---------------------------------------------------------------- the two maps' own things
    CA = 'res://art/game/anvil_row/'
    B0 = [moved(b, SX, SY, CA) for b in core['buildings']]; BH = [moved(b, HX, HY, ht['art_dir']) for b in ht['buildings']]
    wide = cv2.integral(newroad)
    hit = lambda R: (lambda a, b, c, d: wide[d, c] - wide[b, c] - wide[d, a] + wide[b, a])(max(0, int(R[0]) - 4), max(0, int(R[1]) - 4), min(W, int(R[2]) + 4), min(H, int(R[3]) + 4))
    insq = lambda R: any(R[0] < q[2] and R[2] > q[0] and R[1] < q[3] and R[3] > q[1] for q in squares[-2:])
    def onwall(R, m, g=0): return m[max(0, int(R[1] - g)) // Q:int(R[3] + g) // Q + 1, max(0, int(R[0] - g)) // Q:int(R[2] + g) // Q + 1]
    unseen = lambda b: hidden[int(b['y'] - 60) // Q, int(b['x']) // Q:int(b['x'] + b['fw']) // Q].mean() > .6      # its front wholly behind the wall
    # the inn, bakery and cooper inside the South gate stood where the measured wall runs: one row further in, plain houses make way
    up3 = [b for b in B0 if b['sprite'][:2] in ('31', '37', '38')]
    for b in up3: b['y'] -= 330; b['fade'][1] -= 330; b['fade'][3] -= 330
    lap = lambda p_, q_: p_[0] - 8 < q_[2] and p_[2] + 8 > q_[0] and p_[1] - 8 < q_[3] and p_[3] + 8 > q_[1]
    B0 = [b for b in B0 if b in up3 or not any(lap(solid(b), solid(u)) for u in up3)]
    gone = [b for b in B0 + BH if hit(solid(b)) > 60 or insq(solid(b)) or onwall(solid(b), wallg, 8).any() or unseen(b)]                       # a few plain houses stood where the plan has these streets
    kept = [b for b in B0 + BH if b not in gone]
    B = list(kept); del wide
    mv = lambda l, dx, dy: [[w[0] + dx, w[1] + dy] + list(w[2:]) for w in l]
    walls = mv(core['walls'], SX, SY) + mv(ht['walls'], HX, HY); walls_v = mv(core['walls_v'], SX, SY) + mv(ht['walls_v'], HX, HY)

    # ---------------------------------------------------------------- the houses in between
    taken = cv2.resize(road, (gw, gh), interpolation=cv2.INTER_AREA) if False else road[::Q, ::Q].copy(); taken = np.pad(taken, ((0, gh - taken.shape[0]), (0, gw - taken.shape[1])))
    roadg = taken.copy()
    def take(x0, y0, x1, y1): cv2.rectangle(taken, (int(x0) // Q, int(y0) // Q), (int(x1) // Q, int(y1) // Q), 1, -1)
    taken[inside == 0] = 1; taken[river > 0] = 1
    for q in squares: take(q[0] - 10, q[1] - 10, q[2] + 10, q[3] + 10)
    take(SX - 10, SY, SX + CW + 10, SY + CH_); take(HX, HY, HX + TW, HY + TH - 20)
    # the old map kept 20-60 px off its own edge and off the wall: open its rim again where nothing stands
    core_in = np.zeros_like(taken); cv2.rectangle(core_in, (SX // Q, SY // Q), ((SX + CW) // Q, (SY + CH_) // Q), 1, -1)
    ring = np.array(RING, float) + CASTLE; keepg = np.zeros_like(taken); cv2.fillPoly(keepg, [(ring / Q).round().astype(np.int32)], 1); keepg = grow(keepg, 150); taken |= keepg
    take(CASTLE[0] + 60, CASTLE[1] + 5200, CASTLE[0] + 11000, CASTLE[1] + 6690); take(CASTLE[0] + 60, CASTLE[1] + 1700, CASTLE[0] + 400, CASTLE[1] + 5600)     # open ground below the walls
    for G_ in WALL['gates']: x_, y_ = np.array(G_['pos']) + CASTLE; take(x_ - 340, y_ - 260, x_ + 340, y_ + 460)          # room inside the gates: no roof in front of a gatehouse
    KT = json.load(open(os.path.join(ROOT, 'data/trees.json')))['trees']                                             # and its trees outside the wall
    for t in KT: take(t['x'] + CASTLE[0] - 110, t['y'] + CASTLE[1] - 290, t['x'] + CASTLE[0] + 110, t['y'] + CASTLE[1] + 24)
    px, py, prx, pry = POND; pc = L((px, py))[0]
    cv2.ellipse(taken, (int(pc[0] / Q), int(pc[1] / Q)), (prx * K // Q, pry * K // Q), 0, 0, 360, 1, -1)
    for b in B: take(*solid(b))
    fronts = np.zeros((6000, 4)); nf = 0
    for b in B:
        if not b.get('prop'): fronts[nf] = pic(b); nf += 1
    lib = {}
    for b in B0 + BH:
        if not b.get('flip') and not b.get('parts') and (b['sprite'][:-4] not in lib or b['dir'] == b['sprite'][:-4][-1]): lib.setdefault(b['sprite'][:-4], b)
    for b in BH:
        if b['sprite'][:2] in ('51', '53'):                                        # flipped ones carry mirrored numbers: want the plain one
            if not b['flip']: lib[b['sprite'][:-4]] = b
    pos = np.zeros((6000, 2)); kinds = []; added = []; used = {}
    for i, b in enumerate(q for q in B if not q.get('prop')): pos[i] = (b['x'], b['y']); kinds.append(b['sprite'][:-4])
    kinds = np.array(kinds + [''] * (6000 - len(kinds)), dtype='U40')

    def make(t, x, yb, flip, street):
        q = lib[t]; b = {k: q[k] for k in ('type', 'dir', 'sprite', 'art', 'fw', 'fd', 'sw', 'sh', 'base', 'eaves')}; b['dir'] = 'S'
        b.update(x=round(x, 1), y=round(yb, 1), flip=False, street=street); e = b['eaves']
        if 'solids' in q: b['solids'] = q['solids']
        if flip and not t.startswith(('51', '53')): b['flip'] = True
        elif flip and t.startswith('53'):                                         # mirrored about its walls (tools/terrace_layout.py bld)
            f = next((o for o in BH if o['sprite'][:-4] == t and o['flip']), None)
            if f: b.update(solids=f['solids'], eaves=f['eaves'], fd=f['fd'], flip=True); e = b['eaves']
        b['fade'] = [x - e, yb - b['base'], x - e + b['sw'], yb - b['fd']]
        return b

    def put(t, x, yb, flip, street, gap=10, hide=.4):
        nonlocal nf
        b = make(t, x, yb, flip, street); R = solid(b); V = pic(b)
        if R[0] < 40 or R[1] < 40 or R[2] > W - 40 or R[3] > H - 40: return None
        s = slice(int(R[1] - gap) // Q, int(R[3] + gap) // Q + 1), slice(int(R[0] - gap) // Q, int(R[2] + gap) // Q + 1)
        if taken[s].any(): return None
        top = roadg[int(V[1] + 20) // Q:int(R[1]) // Q, int(R[0]) // Q:int(R[2]) // Q]
        if top.size and top.mean() > .15: return None                             # it must not stand over a street
        F = fronts[:nf]; w = np.minimum(V[2], F[:, 2]) - np.maximum(V[0], F[:, 0])                 # nor hide a front, nor stand hidden
        h1 = np.minimum(V[3], F[:, 3]) - np.maximum(V[1], F[:, 3] - 120); h2 = np.minimum(V[3], F[:, 3]) - np.maximum(V[3] - 120, F[:, 1])
        if ((w > 0) & (h1 > 0) & (V[3] > F[:, 3]) & (w * h1 > hide * 120 * (F[:, 2] - F[:, 0]))).any(): return None
        if ((w > 0) & (h2 > 0) & (V[3] < F[:, 3]) & (w * h2 > hide * 120 * (V[2] - V[0]))).any(): return None
        n = len(added) + len([0]) - 1 + n0
        if ((kinds[:n] == t) & ((pos[:n, 0] - x) ** 2 + 1.5 * (pos[:n, 1] - yb) ** 2 < 300 ** 2)).any(): return None              # no twins side by side
        fronts[nf] = V; nf += 1; pos[n] = (x, yb); kinds[n] = t; used[t] = used.get(t, 0) + 1
        take(*R); added.append(b); return b
    n0 = sum(1 for q in B if not q.get('prop'))

    def pick(lst): return min(lst, key=lambda t: (used.get(t, 0) + rnd.uniform(.2, 3)) / lst[t])
    for name, wd, q in lines:
        d = np.gradient(q, axis=0); d /= np.hypot(d[:, 0], d[:, 1])[:, None]
        for side in (-1, 1):
            i = rnd.randint(2, 6)
            while i < len(q) - 2:
                x, y = q[i]; S_, E_, gapr, _ = KIND[style(x, y)]; ok = None; vert = abs(d[i, 1]) > .62
                if vert:                                                          # beside a street that climbs: gable to it, door on it
                    east = side > 0
                    if rnd.random() < .72: t = pick(E_); fl = east
                    else: t = pick(S_); fl = rnd.random() < .5
                    w = lib[t]['fw']; sb = wd / 2 / abs(d[i, 1]) + rnd.uniform(12, 26)
                    for _ in range(14):
                        ok = put(t, x + sb if east else x - sb - w, y, fl, name)
                        if ok: break
                        sb += 9
                    step = 19 + int(gapr[0] / 9)
                else:
                    t = pick(S_); w = lib[t]['fw']; h = lib[t]['base']; fl = rnd.random() < .5 and t[:2] != '13'
                    if side < 0:
                        yb = y - wd / 2 - rnd.uniform(10, 20)
                        for _ in range(12):
                            ok = put(t, x - w / 2, yb, fl, name)
                            if ok: break
                            yb -= 9
                    else:
                        yb = y + wd / 2 + h * .82                                  # south of it: set back, the street stays open to the eye
                        for _ in range(6):
                            ok = put(t, x - w / 2, yb, fl, name)
                            if ok: break
                            yb += 22
                    step = int((w + rnd.uniform(*gapr)) / 12)
                i += step if ok else 2
    along = len(added)
    for hide_, gap_ in ((.2, 34), (.3, 22), (.4, 14)):                            # rows behind the streets
        yb = 330.0
        while yb < H - 40:
            x = 60 + rnd.uniform(0, 160)
            while x < W - 60:
                st = style(x, yb); S_, _, _, back = KIND[st]
                if (st == 'noble' and hide_ > .2) or taken[int(yb) // Q, int(x) // Q]: x += 40; continue             # villas keep their gardens
                t = pick(S_); b = put(t, x, yb + rnd.uniform(-30, 30), rnd.random() < .5 and t[:2] != '13', None, gap=gap_, hide=hide_)
                x += lib[t]['fw'] + rnd.uniform(*back) if b else 30
            yb += 120
    B += added

    # ---------------------------------------------------------------- trees
    S3 = json.load(open(os.path.join(ROOT, 'data/trees.json'))); names = list(S3['sprites'])
    ktrees = [dict(x=t['x'] + CASTLE[0], y=t['y'] + CASTLE[1], castle=True) for t in KT]
    trees = ktrees + [dict(t, x=round(t['x'] + HX, 1), y=round(t['y'] + HY, 1)) for t in ht['trees']]; own = len(trees) - len(KT)
    busy = taken.copy(); busy[(inside == 0)] = 0; busy |= roadg
    for b in B: R = solid(b); cv2.rectangle(busy, (int(R[0]) // Q, int(R[1]) // Q), (int(R[2]) // Q, int(R[3]) // Q), 1, -1)
    openg = roadg.copy(); busy |= grow(wallg, 60)                                                          # no crown over a street or a square
    for q in squares: cv2.rectangle(openg, (int(q[0]) // Q, int(q[1]) // Q), (int(q[2]) // Q, int(q[3]) // Q), 1, -1)
    F = fronts[:nf]
    def tree(x, y, k, need, force=False):
        if x < 80 or x > W - 80 or y < 60 or y > H - 20: return False
        if any((x - t['x']) ** 2 + 2.6 * (y - t['y']) ** 2 < need * need for t in trees): return False
        if not force and busy[int(y - 34) // Q:int(y + 24) // Q, int(x - 40) // Q:int(x + 40) // Q].any(): return False
        if openg[max(0, int(y - 330 * k)) // Q:int(y) // Q + 1, max(0, int(x - 150 * k)) // Q:int(x + 150 * k) // Q].mean() > .04: return False
        if ((F[:, 0] - 60 * k < x) & (x < F[:, 2] + 60 * k) & (F[:, 3] + 4 < y) & (y - 330 * k < F[:, 3])).any(): return False             # not in front of a house
        kind = rnd.choices(['elder_oak', 'silverbark', 'weeping_heart'], (4, 5, 2))[0]; nm = rnd.choice([n for n in names if n.startswith(kind)]); base = S3['kinds'][kind]['scale']
        trees.append(dict(name=nm, kind=kind, x=round(x, 1), y=round(y, 1), flip=rnd.random() < .5, scale=round(base * k * rnd.uniform(.86, 1.08), 3), seed=rnd.randint(1, 99999))); return True
    n = 0
    for _ in range(4000):                                                         # the pond park: a grove round a clearing where the pond was
        a, rr = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random()) * .95; x, y = pc[0] + prx * K * rr * math.cos(a), pc[1] + pry * K * rr * math.sin(a)
        if ((x - pc[0]) / 300) ** 2 + ((y - pc[1] - 40) / 190) ** 2 < 1: continue
        n += tree(x, y, .92, 165, force=True)
        if n >= 24: break
    g = 0
    new = np.ones((gh, gw), np.uint8); cv2.rectangle(new, (SX // Q, SY // Q), ((SX + CW) // Q, (SY + CH_) // Q), 0, -1); cv2.rectangle(new, (HX // Q, HY // Q), ((HX + TW) // Q, (HY + TH) // Q), 0, -1)
    for _ in range(9000):                                                         # one here and there in the gardens and yards
        x, y = rnd.uniform(400, W - 400), rnd.uniform(400, H - 400); c = (int(y) // Q, int(x) // Q)
        if not inside[c] or not new[c] or keepg[c]: continue
        g += tree(x, y, .85, 420)
        if g >= 75: break
    o = 0; band = woodg * (1 - townw)
    for _ in range(12000):                                                        # the plan's woods outside the wall
        x, y = rnd.uniform(100, W - 100), rnd.uniform(100, H - 40)
        if not band[int(y) // Q, int(x) // Q] or (HX < x < HX + TW and HY < y < HY + TH): continue
        o += tree(x, y, 1.0, 200)
        if o >= 260: break

    trees = trees[len(KT):]
    # ---------------------------------------------------------------- the file
    k = dict(core['kael_plot']); k['x'] += SX; k['y'] += SY
    st = [dict(s, pts=[[p[0] + (SX if s['kind'] == 'ew' else SY), p[1] + (SY if s['kind'] == 'ew' else SX), p[2] + (SY if s['kind'] == 'ew' else SX)] for p in s['pts']]) for s in core['streets']]
    lawns = [[[x + HX, y + HY] for x, y in q] for q in ht['lawns']]
    lawns[0] = ring.round(1).tolist()
    lawns.append([[round(pc[0] + prx * K * math.cos(a), 1), round(pc[1] + pry * K * math.sin(a), 1)] for a in np.linspace(0, 2 * math.pi, 48)])
    sh = lambda r, dx, dy: [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy]
    data = dict(name='city', size=[W, H], city_offset=[OX, OY], noise_origin=[SX, SY], castle_at=list(CASTLE), art_dir='res://art/game/city/', streets=st, cobble_lines=cob, squares=squares, cobbled=core['cobbled'], earth_roads=True,
                lawns=lawns, tended_areas=[[HX - 200, -400, 10400, HY + TH - 600, .55], [pc[0] - prx * K, pc[1] - pry * K, pc[0] + prx * K, pc[1] + pry * K, .55]],
                floors=[dict(f, pos=[f['pos'][0] + HX, f['pos'][1] + HY]) for f in ht['floors']], river=[], walls=walls, walls_v=walls_v, kael_plot=k,
                yards=[[[p[0] + SX, p[1] + SY] for p in q] for q in core.get('yards', [])],
                districts={**{n: sh(r, SX, SY) for n, r in core['districts'].items()}, **{n: sh(r, HX, HY) for n, r in ht['districts'].items()}},
                city_wall=wallp.round(1).tolist(), keep_green=lawns[0], spawn=[core['spawn'][0] + SX, core['spawn'][1] + SY],
                buildings=sorted(B, key=lambda b: b['y']), trees=trees)
    json.dump(data, open(os.path.join(ROOT, 'data/city.json'), 'w'), indent=1, default=float)
    np.save('/tmp/city_road.npy', road)
    # chunks to paint: outside the old map, or within 420 px of something that changed on it
    ch = (road[::Q, ::Q] != old[::Q, ::Q]).astype(np.uint8); ch = np.pad(ch, ((0, gh - ch.shape[0]), (0, gw - ch.shape[1])))
    for b in gone + added + BH: R = solid(b); cv2.rectangle(ch, (int(R[0]) // Q, int(R[1]) // Q), (int(R[2]) // Q, int(R[3]) // Q), 1, -1)
    for q in squares[-2:]: cv2.rectangle(ch, (int(q[0]) // Q, int(q[1]) // Q), (int(q[2]) // Q, int(q[3]) // Q), 1, -1)
    for q, wd in cob: cv2.polylines(ch, [(np.array(q) / Q).round().astype(np.int32)], False, 1, int(wd) // Q)
    for q in lawns: cv2.fillPoly(ch, [(np.array(q) / Q).round().astype(np.int32)], 1)
    ch = cv2.dilate(ch, np.ones((211, 211), np.uint8)); ch[(cv2.resize(core_in, (gw, gh)) == 0)] = 1; c = 1024 // Q
    dirty = [[x * 1024, y * 1024] for y in range((H + 1023) // 1024) for x in range((W + 1023) // 1024) if ch[y * c:(y + 1) * c, x * c:(x + 1) * c].any()]
    json.dump(dirty, open('/tmp/city_dirty.json', 'w'))
    print('taken off for the wall:', [(b['sprite'][:-4], round(b['x']), round(b['y'])) for b in gone if onwall(solid(b), wallg, 8).any() or unseen(b)])
    print('map', W, H, 'at', OX, OY, '| old', len(B0), 'terrace', len(BH), 'gone', 981 - len(kept), [b['sprite'][:-4] for b in gone if b['sprite'][:2] > '28' or b['type'].startswith('kael')], '| along streets', along, 'behind', len(added) - along)
    print('trees', own, 'park', n, 'gardens', g, 'woods', o, '| chunks to paint', len(dirty), 'of', ((H + 1023) // 1024) * ((W + 1023) // 1024))
    if len(sys.argv) > 1: preview(data, road, sys.argv[1])


def preview(D, road, path, s=8):
    im = np.zeros((H // s, W // s, 3), np.uint8); im[:] = (140, 172, 76); r = cv2.resize(road * 255, (W // s, H // s), interpolation=cv2.INTER_AREA)[..., None] / 255.
    im = (im * (1 - r) + np.array([170, 146, 108]) * r).astype(np.uint8)
    for q in D['squares']: cv2.rectangle(im, (int(q[0]) // s, int(q[1]) // s), (int(q[2]) // s, int(q[3]) // s), (190, 178, 152), -1)
    cv2.polylines(im, [(np.array(D['city_wall']) / s).astype(np.int32)], True, (90, 80, 70), 3); C = {}
    cx, cy = CASTLE; k_ = np.asarray(Image.open(os.path.join(ROOT, 'art/game/minimap.png')).convert('RGB')); im[cy // s:cy // s + 830, cx // s:cx // s + 1384] = k_
    T = json.load(open(os.path.join(ROOT, 'data/trees.json')))['sprites']
    def spr(f, w, h, fl):
        k = (f, w, h, fl)
        if k not in C:
            a = np.asarray(Image.open(os.path.join(ROOT, f.replace('res://', ''))).convert('RGBa').resize((max(1, w), max(1, h)), Image.BOX)); C[k] = a[:, ::-1] if fl else a
        return C[k]
    for p in json.load(open(os.path.join(ROOT, 'city_wall/city_wall.json')))['pieces']:
        for q in p['polys']: cv2.fillPoly(im, [((np.array(q['pts']) + p['pos'] + CASTLE) / s).round().astype(np.int32)], dict(wall_outer=(224, 176, 96), wall_inner=(214, 166, 88), wall_walk=(120, 120, 124), wall_rear_crenels=(240, 200, 120))[q['tex']])
    L_ = [(b['y'], b['art'] + b['sprite'], b['x'] - b['eaves'], b['y'] - b['base'], b['sw'], b['sh'], b.get('flip', False)) for b in D['buildings']]
    for t in D['trees']:
        S = T[t['name']]; k = t['scale'] * .5; w, h = S['size']
        for f in (S['branches'], S['crown_image']): L_.append((t['y'], f, t['x'] - w * k / 2, t['y'] - S['base'] * k, w * k, h * k, t['flip']))
    for y, f, x, y0, w, h, fl in sorted(L_, key=lambda v: v[0]):
        a = spr(f, round(w / s), round(h / s), fl); X, Y = round(x / s), round(y0 / s); hh, ww = a.shape[:2]; X0, Y0, X1, Y1 = max(0, X), max(0, Y), min(im.shape[1], X + ww), min(im.shape[0], Y + hh)
        if X1 <= X0 or Y1 <= Y0: continue
        a = a[Y0 - Y:Y1 - Y, X0 - X:X1 - X].astype(np.uint16); d = im[Y0:Y1, X0:X1]; d[:] = np.minimum(255, a[..., :3] + d * (255 - a[..., 3:]) // 255)
    Image.fromarray(im).save(path)


if __name__ == '__main__': main()
