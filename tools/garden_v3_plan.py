# The plan of the Hand's Garden (read by tools/garden_v3.py). World px; y = the line on the ground a piece stands on.
decals, TREES, SPOTS = [], [], []
S_ = HD + 'sprites/'
sp_ = {}
def P_(name, k, src=None):                                       # a piece at size k (k = world px per source px x 2)
    key = '%s_%d' % (name, round(k * 100))
    if key not in sp_: sp_[key] = scaled(trim(img((src or S_) + name + '.png')), k); sp_[key] = stonetone(sp_[key]) if name[:2] in ('F2', 'F3', 'E3', 'E4') else sp_[key]
    return key, sp_[key]
def piece(name, cx, base, k, col=None, src=None, flip=False, **kw):
    key, im = P_(name, k, src)
    if flip: key += '_f'; im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return stand(key, im, cx, base, col, **kw)

# =================================================================== walls: solid, a man cannot look over them
WX, MX, EX, NY, SY, WY = 6356, 6866, 8482, 1484, 2512, 1911
POSTERN, WICKET, GDOOR = (8398, 8450), (2272, 2374), (6742, 6794)
wall_h(WX, 7394, NY, ivy=(1, 4)); wall_h(7394, POSTERN[0], NY, ivy=(2, 4)); wall_h(POSTERN[1], EX, NY)
wall_v(WX, NY, WY, piers=(1690,)); wall_h(WX, GDOOR[0], WY, ivy=(1,)); wall_h(GDOOR[1], MX, WY)
wall_v(MX, WY, SY, piers=(2110, 2310))
GATE = 42
wall_h(MX, AX - GATE - 14, SY, ivy=(0, 3)); wall_h(AX + GATE + 14, EX, SY, ivy=(1, 4))
wall_v(EX, NY, WICKET[0], piers=(1690, 1896, 2102, WICKET[0])); wall_v(EX, WICKET[1], SY, piers=(WICKET[1] + 4,))
# the gate: two piers with the Hand's shield, iron leaves standing open
for sx, fl in ((-1, False), (1, True)):
    piece('pier_shield', AX + sx * (GATE + 14), SY + 6, .62, (21, 14), flip=fl, mask=True)
    piece('gate_left_leaf', AX + sx * (GATE - 14), SY + 4, .62, (8, 4), flip=fl)

# =================================================================== the fountain court
CW, CE = 7382, 7852                                             # the court's hedges (their middle lines)
def hv(x, y0, y1, **k): return hedge(x - 10, y0, x + 10, y1, **k)
def hh(x0, x1, y, **k): return hedge(x0, y - 14, x1, y, **k)
hv(CW, 1808, 2064); hv(CW, 2150, 2316); hv(CW, 2402, 2500)
hv(CE, 1808, 1926); hv(CE, 2012, 2226); hv(CE, 2312, 2500)
FY = 2182                                                       # front of the fountain
ell(gravel, AX, FY - 62, 176, 122); ell(stone, AX, FY - 62, 142, 98)
rect(gravel, AX - 34, FY, AX + 34, 2584); rect(gravel, AX - 46, 1800, AX + 46, FY - 60); rect(gravel, AX - 176, 1802, AX + 176, 1838, 5)
rect(stone, AX - 40, 2486, AX + 40, 2524)
# four side doors in the hedges, none opposite another: from the gate no one sees who leaves the court, or where to
rect(gravel, 7360, 2072, AX - 120, 2112); rect(gravel, 7360, 2324, AX, 2362); rect(gravel, AX, 1935, 7870, 1973); rect(gravel, AX, 2234, 7870, 2272)
decals.append((S_ + 'hand_mosaic.png', AX, 2420, .30))
key, im = P_('fountain', .40)
w = im.width / 2; f = E_ = stand(key, im, AX, FY, None)
f['collision'] = [[[round(AX + math.cos(t) * w * .49, 1), round(FY - 62 + math.sin(t) * 58, 1)] for t in [2 * math.pi * i / 22 for i in range(22)]]]
f['z_line'] = FY - 62
for sx in (-1, 1):
    piece('F2-bench', AX + sx * 104, 2016, .34, (20, 8), src=A); piece('F2-bench', AX + sx * 104, 2292 if sx < 0 else 2304, .34, (20, 8), src=A)
    piece('F3-urn', AX + sx * 54, 2326, .36, (9, 7), src=A); piece('F3-urn', AX + sx * 54, 2470, .36, (9, 7), src=A)

def bed(x0, y0, x1, y1, rows, edge=True, seed=0):
    """a formal bed: soil, clipped box edging 9 px tall, plants in rows (name, size, spacing), all one block to walk round"""
    rect(soil, x0 + 3, y0 + 2, x1 - 3, y1 - 3)
    r = random.Random(seed or int(x0 + y0))
    if edge:
        hedge(x0, y0, x1, y0 + 6, H=8, scale=.5, solid=False, mask=False); hedge(x0, y0 + 2, x0 + 7, y1 - 2, H=8, scale=.5, solid=False, mask=False); hedge(x1 - 7, y0 + 2, x1, y1 - 2, H=8, scale=.5, solid=False, mask=False)
    n = len(rows)
    if not n: rows, n = [('hydrangea_cream', .20, 18)], 1
    ys = [y0 + 20 + (y1 - y0 - 30) * i / max(1, n - 1) if n > 1 else (y0 + y1) / 2 + 6 for i in range(n)]
    for (name, k, gap), y in zip(rows, ys):
        m = max(1, int((x1 - x0 - 26) // gap)); g = (x1 - x0 - 26) / m
        for i in range(m + 1):
            piece(name, x0 + 13 + i * g + r.uniform(-1.2, 1.2), y + r.uniform(-1, 1), k, flip=r.random() < .5)
    if edge: hedge(x0, y1 - 6, x1, y1, H=8, scale=.5, solid=False, mask=False)
    E['hg_%d' % n_[0]]['collision'] = [R(x0, y0, x1, y1)]
ROSE, LAV, DAISY = ('rose_bush_red', .32, 19), ('lavender', .21, 15), ('daisy_white', .19, 14)
for sx in (-1, 1):                                              # four quarters, the same on both sides of the axis
    a, b = sorted((AX + sx * 72, AX + sx * 184)); bed(a, 2372, b, 2462, [LAV, LAV, ROSE, ROSE, ROSE, DAISY])
    a, b = sorted((AX + sx * 66, AX + sx * 182)); bed(a, 1856, b, 1924, [LAV, ROSE, ROSE, DAISY])
for sx in (-1, 1): piece('E3-topiary-cone', AX + sx * 160, 2036, .30, (10, 7), src=A)

FLOWERS = dict(shade=[('hosta_leaves', .22), ('hydrangea_blue', .22), ('hydrangea_cream', .22), ('foxglove', .20)], sun=[('rose_bush_pink', .22), ('lavender', .20), ('yellow_lily', .20), ('coneflower_pink', .20)],
               cool=[('hydrangea_blue', .22), ('lavender', .20), ('hydrangea_cream', .22), ('hosta_leaves', .22)], pink=[('hydrangea_pink', .22), ('rose_bush_pink', .22), ('foxglove', .20), ('hosta_leaves', .22)])
LOW = [('daisy_white', .18), ('flower_mix_low', .18), ('flower_mix_low_2', .18), ('groundcover_leaves', .22)]
def border(x0, x1, y, kind, seed=0, solid=True):
    """a planted border along the foot of a hedge or wall (its ground line y): drifts of one plant at a time, low ones in front"""
    r = random.Random(seed or int(x0 * 7 + y)); rect(soil, x0, y - 2, x1, y + 27, 6)
    for (row, dy, step, src) in ((0, 13, 17, FLOWERS[kind]), (1, 25, 15, LOW)):
        x = x0 + 9; last = None
        while x < x1 - 6:
            n, k = r.choice([q for q in src if q[0] != last]); last = n
            for _ in range(r.randint(2, 4)):
                if x >= x1 - 6: break
                piece(n, x, y + dy + r.uniform(-1.5, 1.5), k, flip=r.random() < .5); x += step + r.uniform(-1, 2)
    if solid: E['hg_%d' % n_[0]]['collision'] = [R(x0 + 2, y, x1 - 2, y + 24)]

# =================================================================== the pavilion: the Hand's terrace
PK, PB = .56, 1800
def pav(part, x, y, z, src):
    im = scaled(img(os.path.join(ROOT, 'art/source/keep/garden_hd/pavilion_parts', src)), PK)
    return put('pavilion_' + part, im, AX + (x - 7617) * PK, PB + (y - 1760) * PK, PB + (z - 1760) * PK, key='4_' + part, mask=(part == 'top'))
decals.append((S_ + 'pavilion_terrace.png', AX + .1, PB + (1277.5 + 243.75 - 1760) * PK, PK))      # its floor and steps lie on the ground
top = pav('top', 7214.5, 1277.5, 1583.5, 'pavilion_top.png')
q = lambda x, y: [round(AX + (x - 7617) * PK, 1), round(PB + (y - 1760) * PK, 1)]
top['collision'] = [[q(a, b), q(c, b), q(c, d), q(a, d)] for a, b, c, d in ((7214, 1500, 8020, 1582), (7297, 1608, 7340, 1626), (7492, 1612, 7537, 1630), (7698, 1612, 7746, 1630), (7894, 1608, 7937, 1626),
                    (7214, 1622, 7382, 1758), (7852, 1622, 8020, 1758), (7214, 1558, 7290, 1628), (7944, 1558, 8020, 1628))]
for part, x, y, z in (('outerL', 7292, 1477.5, 1624.5), ('outerR', 7889.5, 1477.5, 1624.5), ('frontL', 7488.5, 1467.5, 1629.5), ('frontR', 7693.5, 1467.5, 1629.5), ('balL', 7214.5, 1597.5, 1755), ('balR', 7852, 1597.5, 1755)):
    pav(part, x, y, z, 'pavilion_%s.png' % part)
piece('chair_blue', AX - 9, 1716, .34, None); piece('table_with_cloth', AX + 14, 1722, .24, (15, 8))
piece('bench', AX - 118, 1718, .42, None); piece('bench', AX + 118, 1718, .42, None)

# =================================================================== west: the oak lawn and the letter drop
hh(6878, 7022, 1998); hh(7078, 7330, 1998)                       # between the oak lawn and the whispering seats
hv(7382, 1492, 1812)                                            # the pavilion's west side
hv(6880, 1492, 1692); hv(6880, 1778, 1912)                       # towards the orchard
rect(lawn, 6892, 1494, 7378, 1984); rect(lawn, 7394, 1806, 7842, 2500); rect(lawn, 7846, 1572, 8412, 2006); rect(lawn, 6876, 2002, 7392, 2500); rect(lawn, 7846, 2030, 8412, 2500); rect(lawn, 6370, 1494, 6868, 1904)
TREES.append(dict(name='elder_oak_1', kind='elder_oak', x=7142, y=1800, flip=False, scale=1.62, seed=4711))
rect(gravel, 7334, 1882, 7370, 2112, 5); line(gravel, [[7352, 1900], [7300, 1893], [7142, 1896], [6990, 1866], [6936, 1770], [6862, 1722]], 36)
piece('F2-bench', 7142, 1868, .34, (20, 8), src=A)
for sx in (-1, 1): piece('F2-bench', 7142 + sx * 92, 1842, .34, (20, 8), src=A)
border(6896, 7010, 1486, 'shade'); border(7276, 7366, 1486, 'pink')

# =================================================================== west: the whispering seats
hh(6934, 7374, 2250)                                            # south side; its west end is open to the rose walk
hv(7140, 2036, 2238)                                            # the hedge between the two seats
hv(7306, 2126, 2238)
rect(gravel, 7196, 2072, 7392, 2112, 4); rect(gravel, 7196, 2076, 7230, 2200)          # from the court: the east seat
rect(gravel, 7034, 1890, 7068, 2200)                              # from the oak: the west seat
line(gravel, [[7060, 2188], [6990, 2196], [6914, 2230], [6902, 2300], [6912, 2386]], 34)
ell(gravel, 7212, 2184, 46, 30); ell(gravel, 7064, 2184, 46, 30)
for x in (7064, 7212):
    piece('F2-bench', x, 2174, .40, (24, 9), src=A)
    for sx in (-1, 1): piece('E4-topiary-ball', x + sx * 42, 2172, .30, (9, 7), src=A)
border(6886, 7020, 2000, 'pink'); border(7156, 7326, 2000, 'cool'); border(7320, 7366, 2128, 'sun')

# =================================================================== west: the covered rose walk
PERG = scaled(img(A + 'F1-pergola.png'), .40)
def pergola(x0, base, bays):
    s = 394 * .40; full = Image.new('RGBA', (int(s * bays + 48), PERG.height)); x = 0
    a = PERG.crop((0, 0, int(20 + s * 4 + 4), PERG.height)); done = 0
    while done < bays:
        m = min(4, bays - done); last = done + m == bays
        c = PERG.crop((int((4 - m) * s) if last and m < 4 else 0, 0, PERG.width, PERG.height)) if last else PERG.crop((0, 0, int(s * 4 + 12), PERG.height))
        full.paste(c, (int(done * s), 0), c); done += m
    W = full.width / 2; e = put('pergola', full, x0, base - full.height / 2, base, mask=False)
    e['collision'] = [R(x0 + 12 + i * s / 2 - 7, base - 9, x0 + 12 + i * s / 2 + 7, base) for i in range(bays + 1)]
    # the back row of posts and its beam, seen between the front ones
    b = Image.new('RGBA', (full.width, 150)); r = random.Random(5)
    post = PERG.crop((int(38 * .4), int(150 * .4), int(86 * .4), PERG.height)); beam = PERG.crop((0, int(120 * .4), PERG.width, int(156 * .4)))
    b = Image.new('RGBA', full.size)
    for i in range(bays + 1): b.paste(post, (int(12 * 2 + i * s - 10), full.height - post.height), post)
    e2 = put('pergola_back', b, x0, base - 44 - full.height / 2, base - 44); e2['collision'] = [R(x0 + 12 + i * s / 2 - 6, base - 51, x0 + 12 + i * s / 2 + 6, base - 44) for i in range(bays + 1)]
    return W
PX, PBASE = 6908, 2412
PWID = pergola(PX, PBASE, 5)
rect(gravel, 6892, PBASE - 46, PX + PWID + 6, PBASE - 2, 8); rect(gravel, 7290, 2324, 7392, 2362); rect(gravel, 7290, 2330, 7330, PBASE - 2, 6)
for i in range(4): piece('F2-bench', PX + 51 + i * 79 + 0, PBASE - 50, .30, (18, 6), src=A) if i in (1, 3) else None
bed(6896, 2430, 7362, 2464, [LAV])
border(6946, 7364, 2252, 'cool')

# =================================================================== east: the Hand's walk (turf and stepping stones, behind the hedge)
WALK = 8424
hv(WALK, 1572, 1700); hv(WALK, 1786, 2290); hv(WALK, 2392, 2500)
hh(7852, 8434, 1572)                                            # north: between the walk and the weeping tree
hv(7852, 1492, 1812)                                            # the pavilion's east side
TREES.append(dict(name='weeping_heart_2', kind='weeping_heart', x=8150, y=1800, flip=False, scale=1.5, seed=99))
for y in range(1530, 2300, 27): steps_.append((8452 + 3 * math.sin(y * .05), y, 9.5))
for i in range(15): steps_.append((8420 - i * 36 + 3 * math.sin(i), 1520 + 3 * math.cos(i * 1.7), 9.5))
steps_ += [(8424, 1484), (8426, 1458), (8440, 1432), (8464, 1408), (8494, 1386), (8528, 1366), (8564, 1350), (8602, 1338), (8642, 1328), (8684, 1320), (8726, 1314), (8768, 1309), (8806, 1304)]
steps_ += [(8454, 2312), (8482, 2312), (8510, 2316), (8538, 2328), (8566, 2346), (8596, 2366), (8626, 2372), (8656, 2376), (8688, 2378), (8720, 2378), (8750, 2376)]
steps_ += [(8424, 1728), (8396, 1734), (8368, 1744), (8340, 1756), (8312, 1768), (8286, 1782)]          # his way out to the weeping tree

# =================================================================== north-east: the weeping tree
hh(7862, 8126, 2024); hh(8182, 8414, 2024)
hv(7922, 1900, 2024)                                             # a screen: from the court you see only leaves
rect(gravel, 7860, 1935, 7904, 1973); line(gravel, [[7886, 1956], [7886, 1896], [7916, 1862], [8010, 1866], [8126, 1878]], 36); ell(gravel, 8150, 1878, 62, 26)
piece('F2-bench', 8150, 1868, .40, (24, 9), src=A)
border(7876, 8030, 1574, 'cool'); border(8262, 8408, 1574, 'shade'); border(7940, 8110, 1936, 'sun'); border(8204, 8406, 1936, 'sun')
steps_ += [(8154, 1930), (8154, 1956), (8154, 1982), (8154, 2010), (8154, 2038)]                       # through the hedge to the cabinet's back

# =================================================================== south-east: the Hand's cabinet
AXC, AB = 8150, 2420                                            # the arbor over the table
hh(7990, 8310, 2300); hv(8000, 2300, 2396); hv(8300, 2300, 2352)    # the inner room: hedge on three sides, a way out at each front corner
hv(7922, 2200, 2378)                                            # a screen before the court door: no straight look at the table
rect(gravel, 7860, 2234, 7906, 2272); rect(gravel, 7872, 2234, 7906, 2438); rect(gravel, 7872, 2404, 8040, 2438)
rect(stone, AXC - 118, AB - 86, AXC + 118, AB + 6, 26); rect(gravel, AXC - 130, AB - 96, AXC + 130, AB + 18, 32)
rect(gravel, 8260, 2392, 8330, 2428); line(gravel, [[8300, 2410], [8356, 2404], [8404, 2356], [8424, 2318], [8462, 2312]], 32)
steps_ += [(8154, 2064), (8150, 2090), (8152, 2116), (8148, 2142), (8152, 2168), (8149, 2194), (8151, 2220), (8150, 2246), (8150, 2272)]     # silent grass, right up to the back of the room
def knot(x0, y0, x1, y1):                                       # a knot bed: box round it, a box cross inside, four colours
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 2; rect(soil, x0 + 3, y0 + 2, x1 - 3, y1 - 3)
    kw = dict(H=8, scale=.5, solid=False, mask=False)
    hedge(x0, y0, x1, y0 + 6, **kw); hedge(x0, y0 + 2, x0 + 7, y1 - 2, **kw); hedge(x1 - 7, y0 + 2, x1, y1 - 2, **kw)
    for i, (n, k, g) in enumerate((('lavender', .20, 14), ('rose_bush_red', .28, 17), ('rose_bush_red', .28, 17), ('lavender', .20, 14))):
        a, b = (x0 + 10, cx - 6) if i % 2 == 0 else (cx + 6, x1 - 10); y = (y0 + 21, (y0 + cy) / 2 + 8, cy - 5) if i < 2 else (cy + 16, (cy + y1) / 2 + 4, y1 - 9)
        for yy in y:
            m = int((b - a - 14) // g)
            for q in range(m + 1): piece(n, a + 8 + q * (b - a - 16) / m, yy, k, flip=(q % 2 == 0))
    hedge(cx - 3.5, y0 + 2, cx + 3.5, y1 - 2, **kw); hedge(x0 + 4, cy - 3, x1 - 4, cy + 3, **kw); hedge(x0, y1 - 6, x1, y1, **kw)
    E['hg_%d' % n_[0]]['collision'] = [R(x0, y0, x1, y1)]
knot(7966, 2104, 8114, 2222); knot(8188, 2104, 8336, 2222)
border(7876, 8112, 2026, 'cool'); border(8196, 8408, 2026, 'cool')
key, im = P_('arbor_white_roses', .46); ab = stand(key, im, AXC, AB, None, mask=True)
aw = im.width / 2
ab['collision'] = [R(AXC + s * (aw / 2 - 16) - 11, AB - 12, AXC + s * (aw / 2 - 16) + 11, AB) for s in (-1, 1)]
piece('table_with_cloth', AXC, AB - 26, .36, (25, 22))
for y in (AB - 46, AB - 26):
    piece('chair_blue', AXC - 40, y, .34, (7, 5)); piece('chair_blue', AXC + 40, y, .34, (7, 5), flip=True)
bed(7926, 2446, 8086, 2468, [], True); bed(8214, 2446, 8406, 2468, [], True)

# =================================================================== the orchard and the gardener's door
cv2.fillPoly(gravel, [T([[6749, 1890], [6787, 1890], [6787, 2023], [6768, 2009], [6749, 1998]]).astype(np.int32)], 255); line(gravel, [[6768, 1900], [6768, 1870], [6766, 1800], [6790, 1738], [6866, 1722]], 38); line(gravel, [[6766, 1790], [6700, 1742], [6560, 1734], [6430, 1740]], 32)
APPLE = [(6432, 1652, 'E1-apple-tree'), (6546, 1660, 'E2-pear-tree'), (6660, 1652, 'E1-apple-tree'), (6776, 1658, 'E2-pear-tree')]
for x, y, n in APPLE: piece(n, x, y, .46, (7, 6), src=A, mask=True)
HERB = np.asarray(scaled(img(A + 'C3-herb-bed.png'), .42))
def herb(x0, y0, x1, y1, off, key):
    w, h = round((x1 - x0) * 2), round((y1 - y0) * 2); t = np.tile(HERB, (3, 3, 1))[off:off + h, :w].copy(); m = np.zeros((h, w), np.uint8); cv2.rectangle(m, (4, 4), (w - 5, h - 5), 255, -1)
    t[..., 3] = (rough(m, .9, int(x0)) * 1).clip(0, 255); rect(soil, x0 - 4, y0 - 3, x1 + 4, y1 + 4, 4)
    put(key, Image.fromarray(t, 'RGBA'), x0, y0, y1, [R(x0 - 2, y0, x1 + 2, y1)])
herb(6392, 1772, 6530, 1810, 0, 'herbs_a'); herb(6392, 1824, 6530, 1858, 160, 'herbs_b')
rect(soil, 6566, 1776, 6694, 1810, 4)                            # the physic bed: foxglove - medicine, or not
for i in range(8): piece('foxglove', 6578 + i * 15, 1804 + (i % 2) * 2, .22, None)
E['hg_%d' % n_[0]]['collision'] = [R(6566, 1782, 6694, 1808)]
CT = os.path.join(ROOT, 'art/game/keep/court/')
def court(n, x, y, w, col): im = img(CT + n + '.png'); im = scaled(im, w * 2 / im.width); return stand('g_' + n, im, x, y, col, mask=False)
court('barrel', 6722, 1852, 20, (9, 7)); court('sacks', 6694, 1856, 28, (13, 8)); court('crates', 6656, 1854, 34, (16, 10)); court('trough', 6600, 1854, 56, (27, 8))

# =================================================================== the places Kael can examine (E)
def spot(name, x, y, r, hint, text): SPOTS.append(dict(name=name, pos=[x, y], r=r, hint=hint, text=text))
spot('fountain', AX, FY + 14, 34, 'E: stand by the water', "The falling water drowns every word spoken beside it.")
spot('signal urn', AX + 54, 2336, 24, 'E: look at the urn', "The urn stands a little turned on its foot. Someone wants to be met.")
spot('letter drop', 7142 + 22, 1816, 26, 'E: feel between the roots', "A dry hollow under the root, just wide enough for a folded letter. It is empty.")
spot('west seat', 7064, 2188, 26, 'E: sit and listen', "The hedge is thin here. Whoever sits on the other bench can be heard, but not seen.")
spot('east seat', 7212, 2188, 26, 'E: sit and listen', "The hedge is thin here. Whoever sits on the other bench can be heard, but not seen.")
spot('listening place', 8150, 2272, 26, 'E: hold your breath', "Behind this hedge stands the Hand's table. Every voice there carries.")
spot("Hand's table", AXC, AB + 8, 30, 'E: look at the table', "The Hand's table. Four chairs, no scribe, no record.")
spot('physic bed', 6630, 1822, 28, 'E: look at the flowers', "Foxglove. A little steadies the heart. A little more stops it.")
spot('postern', 8424, 1500, 24, 'E: look at the postern', "The grass is worn here. Someone comes this way at night.")
