#!/usr/bin/env python3
"""Stage 2 ground: grass everywhere from the supplied grass tile sheets, organic meadow / flower / dirt patches,
and a stone avenue (the supplied floor tile) from the south gate to the north gate with an approach road outside.

  python3 tools/build_ground.py      (run after tools/build_walls.py; reads data/layout.json)

Writes art/game/ground/g_<x>_<y>.webp (1024 px chunks) and adds "ground_chunks" to data/layout.json.
Deterministic (fixed random seed)."""
import os, json, glob
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "art/source/ground")
OUT = os.path.join(ROOT, "art/game/ground")
os.makedirs(OUT, exist_ok=True)
for f in glob.glob(os.path.join(OUT, "*")):
    os.remove(f)
L = json.load(open(os.path.join(ROOT, "data/layout.json")))
WW, WH = L["world"]
S, CH = 128, 1024
ROADS = True         # paths from data/paths.json (tools/paths_v1.py), painted with the mud tiles until the user's path tiles arrive
rng = np.random.RandomState(7)

# ---------------------------------------------------------------- cut the tiles off the magenta sheets
tiles = []
for sh in sorted(glob.glob(os.path.join(SRC, "grass_sheet_*.png"))):
    a = np.array(Image.open(sh).convert("RGB")); c = a.astype(int)
    mag = (c[..., 0] - c[..., 1] > 60) & (c[..., 2] - c[..., 1] > 60)
    n, lab, st, _ = cv2.connectedComponentsWithStats((~mag).astype(np.uint8))
    comps = sorted([st[i] for i in range(1, n) if st[i, 4] > 5000], key=lambda s: (round(s[1] / 50), s[0]))
    for x, y, w, h, _ in comps:
        ix, iy = int(w * 0.13), int(h * 0.13)          # drop the ragged grass border of each tile
        tiles.append(cv2.resize(a[y + iy:y + h - iy, x + ix:x + w - ix], (S, S), interpolation=cv2.INTER_AREA))
T = np.array(tiles).astype(np.float32)
print("tiles", len(T))


def seamless(t):
    h = S // 2
    r = np.roll(np.roll(t, h, 0), h, 1)
    yy, xx = np.mgrid[0:S, 0:S]
    d = np.minimum(np.minimum(xx, S - 1 - xx), np.minimum(yy, S - 1 - yy)).astype(np.float32)
    w = np.clip(d / (S * 0.25), 0, 1)[..., None]
    return t * w + r * (1 - w)


# tile roles (indices in sheet order: sheet 1 = 0..47, sheet 2 = 48..97), picked by measured dirt / flower cover
GRASS = [0, 1, 2, 16, 17, 24, 32, 49, 53, 57, 69, 72, 73, 81, 86]
CLOVER = [40, 41, 42, 54, 55]
DIRT = [8, 9, 10, 58, 66, 70]
FLOWER = [3, 5, 6, 14, 20, 27, 28, 34, 35, 43, 44, 47, 83, 87, 94, 95, 96]
SEAM = [seamless(t) for t in T]
base = SEAM[0]
bm = base.reshape(-1, 3).mean(0)
def norm(i, k):
    return SEAM[i] + (bm - SEAM[i].reshape(-1, 3).mean(0)) * k
groups = {"grass": [norm(i, 0.7) for i in GRASS], "clover": [norm(i, 0.45) for i in CLOVER],
          "flower": [norm(i, 0.35) for i in FLOWER], "dirt": [norm(i, 0.2) for i in DIRT]}
print({k: len(v) for k, v in groups.items()})

# ---------------------------------------------------------------- base: two grass tiles mixed with a soft low-frequency mask
ground = np.zeros((WH, WW, 3), np.float32)
g2 = groups["grass"][1]
ty, tx = (WH + S - 1) // S, (WW + S - 1) // S
B1 = np.tile(base, (ty, tx, 1))[:WH, :WW]
B2 = np.tile(g2, (ty, tx, 1))[:WH, :WW]
noise = cv2.resize(rng.rand(WH // 256 + 2, WW // 256 + 2).astype(np.float32), (WW, WH), interpolation=cv2.INTER_CUBIC)
m = np.clip((noise - 0.35) * 3, 0, 1)[..., None]
ground = B1 * (1 - m) + B2 * m
del B1, B2, noise, m                                 # (memory: the world is large)


def blob(rx, ry):
    """organic soft mask (0..1) of about rx x ry"""
    h, w = int(ry * 2.6), int(rx * 2.6)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx - w / 2) / rx) ** 2 + ((yy - h / 2) / ry) ** 2
    nz = cv2.resize(rng.rand(8, 8).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    v = 1.0 - d + (nz - 0.5) * 0.9
    return np.clip(v * 2.2, 0, 1) ** 2


def stamp(tex, cx, cy, rx, ry):
    mk = blob(rx, ry)
    h, w = mk.shape
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    ox, oy = rng.randint(0, S), rng.randint(0, S)
    big = np.tile(tex, (h // S + 2, w // S + 2, 1))[oy:oy + h, ox:ox + w]
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(WW, x0 + w), min(WH, y0 + h)
    if xb <= xa or yb <= ya:
        return
    mm = mk[ya - y0:yb - y0, xa - x0:xb - x0, None]
    ground[ya:yb, xa:xb] = ground[ya:yb, xa:xb] * (1 - mm) + big[ya - y0:yb - y0, xa - x0:xb - x0] * mm


# avenue geometry (kept free of patches)
sx, sy = L["gates"]["south"]; nx, ny = L["gates"]["north"]
AW = 150                                             # half width of the avenue (px)
def on_avenue(x, y, pad=0):
    return abs(x - (sx + nx) / 2) < AW + pad


ins = L["inside"]
for k, count, rr in (("grass", 140, (200, 420)), ("clover", 40, (100, 220)), ("flower", 170, (90, 240)), ("dirt", 25, (60, 120))):
    for _ in range(count):
        cx, cy = rng.randint(0, WW), rng.randint(0, WH)
        if on_avenue(cx, cy, 200):
            continue
        rx = rng.randint(*rr); ry = int(rx * rng.uniform(0.6, 1.0))
        stamp(groups[k][rng.randint(len(groups[k]))], cx, cy, rx, ry)

# ---------------------------------------------------------------- uneven greenery: large soft colour zones
# (lush dark green, sunny yellow-green, dry olive, cool blue-green), so the grass is not one flat colour
def lowfreq(cell, seed):
    r = np.random.RandomState(seed)
    g = r.rand(WH // cell + 3, WW // cell + 3).astype(np.float32)
    return cv2.resize(g, (WW + 3 * cell, WH + 3 * cell), interpolation=cv2.INTER_CUBIC)[cell:cell + WH, cell:cell + WW]
def zone(n, lo, hi):
    return np.clip((n - lo) / (hi - lo), 0, 1) ** 1.5
n1, n2, n3 = lowfreq(900, 11), lowfreq(520, 12), lowfreq(1400, 13)
fine = lowfreq(160, 14)
LUSH, SUN, DRY, COOL = (np.array(v, np.float32) for v in ([0.70, 0.92, 0.62], [1.22, 1.16, 0.72], [1.18, 1.06, 0.62], [0.82, 0.98, 1.10]))
for y0 in range(0, WH, 256):                     # in strips (memory)
    sl = slice(y0, min(WH, y0 + 256))
    g = ground[sl]
    lush = (0.50 * zone(n1[sl], 0.55, 0.85))[..., None]
    sun = (0.45 * zone(n2[sl], 0.60, 0.90))[..., None]
    dry = (0.60 * zone(1 - n1[sl], 0.62, 0.92) * zone(n3[sl], 0.35, 0.7))[..., None]
    cool = (0.35 * zone(n3[sl], 0.68, 0.95))[..., None]
    g = g * (1 - lush + lush * LUSH)
    g = g * (1 - sun + sun * SUN)
    g = g * (1 - dry) + g.mean(-1, keepdims=True) * DRY * dry
    g = g * (1 - cool + cool * COOL)
    ground[sl] = g * (0.90 + 0.20 * fine[sl])[..., None]
del n1, n2, n3, fine

# ---------------------------------------------------------------- the user's Bright Fantasy ground tiles (128 px, Wang
# corner transitions; art/source/ground/fantasy_tiles). Each lattice corner gets a material from layered noise (two
# octaves, domain-warped, so patches are irregular and never repeat); each 128 tile draws the base opaque tile, then the
# transparent corner cut of every higher material present. Variants are picked at random, never the same as the left or
# upper neighbour.
GROUND_SET = os.environ.get('GROUND_SET', 'fantasy')
if GROUND_SET == 'fantasy':
    FT = os.path.join(SRC, 'fantasy_tiles')
    MATS = ['Lime_Downland', 'Jade_Moss', 'Honey_Down', 'Lilac_Heath', 'Turquoise_Fen', 'Buttercream_Path']   # rank order (base first)
    def _ld(f): return np.array(Image.open(f).convert('RGBA')).astype(np.float32)
    BASE = {m: [_ld(f)[..., :3] for f in sorted(glob.glob(os.path.join(FT, 'Ground', m, '*.png')))] for m in MATS}
    CUT = {m: {os.path.basename(f)[len(m) + 1:-4]: _ld(f) for f in glob.glob(os.path.join(FT, 'Transitions', m, '*.png'))} for m in MATS}
    TS = 128; NX, NY = (WW + TS - 1) // TS, (WH + TS - 1) // TS
    fr = np.random.RandomState(77)
    def field(cell, seed):                                   # smooth noise on the corner lattice, cell in tiles
        r = np.random.RandomState(seed); g = r.rand(int((NY + 1) / cell) + 4, int((NX + 1) / cell) + 4).astype(np.float32)
        return cv2.resize(g, (g.shape[1] * 32, g.shape[0] * 32), interpolation=cv2.INTER_CUBIC)[16:16 + int((NY + 1) / cell * 32), 16:16 + int((NX + 1) / cell * 32)]
    def lat(cell, seed, warp=3.0):
        f = field(cell, seed); h, w = f.shape
        wx = cv2.resize(field(cell * 0.7, seed + 50), (w, h)) - 0.5; wy = cv2.resize(field(cell * 0.7, seed + 51), (w, h)) - 0.5
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        f = cv2.remap(f, gx + wx * warp * 32 / cell * 4, gy + wy * warp * 32 / cell * 4, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        f = cv2.resize(f, (NX + 1, NY + 1), interpolation=cv2.INTER_AREA)
        f2 = cv2.resize(field(cell / 3, seed + 99), (NX + 1, NY + 1), interpolation=cv2.INTER_AREA)
        v = f * 0.72 + f2 * 0.28
        return (v - v.min()) / (v.max() - v.min() + 1e-6)
    ix0, iy0, ix1, iy1 = 1080, 832, 9984, 5264                      # inside the curtain wall
    cy_, cx_ = np.mgrid[0:NY + 1, 0:NX + 1] * TS
    inside = (cx_ > ix0) & (cx_ < ix1) & (cy_ > iy0) & (cy_ < iy1)
    # share of corners per material (approx.): Jade 38%, Honey 13%, Lilac 6%, Fen 5% (mostly outside the walls)
    M = np.zeros((NY + 1, NX + 1), np.int8)
    M[lat(9, 201) > 0.52] = 1
    M[lat(6, 202) > 0.70] = 2
    M[lat(4, 203) > 0.74] = 3
    M[(lat(5, 204) > np.where(inside, 0.90, 0.74))] = 4
    # each material is first painted as one continuous surface by "texture bombing": soft-edged pieces cut from the
    # inside of its four tiles, scattered at random over a jittered grid, so there is no 128 px grid and no repeat.
    def bomb(m, seed):
        r = np.random.RandomState(seed); src = BASE[m]; P = 112; IN = 8
        yy, xx = np.mgrid[0:P, 0:P].astype(np.float32)
        out = np.tile(src[0], ((WH + TS) // TS + 1, (WW + TS) // TS + 1, 1))[:WH, :WW].copy()
        step = 64
        for gy in range(-P // 2, WH, step):
            for gx in range(-P // 2, WW, step):
                x0 = gx + r.randint(-24, 25); y0 = gy + r.randint(-24, 25)
                t = src[r.choice(4, p=[.40, .04, .28, .28])]; ox, oy = r.randint(IN, TS - P - IN + 1 + IN), r.randint(IN, TS - P - IN + 1 + IN)
                ox = min(ox, TS - P); oy = min(oy, TS - P)
                piece = t[oy:oy + P, ox:ox + P]
                # feathered blob mask with a ragged edge
                cx_, cy_ = P / 2 + r.uniform(-6, 6), P / 2 + r.uniform(-6, 6)
                rr = np.hypot((xx - cx_) / r.uniform(0.85, 1.15), (yy - cy_) / r.uniform(0.85, 1.15)) / (P / 2)
                ang = np.arctan2(yy - cy_, xx - cx_); ph = r.uniform(0, 6.3, 3)
                rr = rr * (1 + 0.08 * np.sin(3 * ang + ph[0]) + 0.05 * np.sin(5 * ang + ph[1]) + 0.04 * np.sin(8 * ang + ph[2]))
                al = np.clip((1.0 - rr) / 0.30, 0, 1)[..., None]
                xa, ya, xb, yb = max(0, x0), max(0, y0), min(WW, x0 + P), min(WH, y0 + P)
                if xb <= xa or yb <= ya: continue
                sl_ = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
                out[ya:yb, xa:xb] = out[ya:yb, xa:xb] * (1 - al[sl_]) + piece[sl_] * al[sl_]
        return out
    ground = bomb(MATS[0], 300)
    # ---- ecology: where each ground cover grows is decided by the place, not by chance (noise only breaks it up)
    #  Honey Down  dry, trodden grass: verges of the paved ways, before doors, sunny open ground
    #  Jade Moss   damp, shaded, undisturbed: the foot of the curtain wall, round building plinths, low ground outside
    #  Lilac Heath poor open ground far from the castle (heather drifts on the outer fields), never in the ward
    #  Turq. Fen   wet hollows outside the walls, and round the Holdfast moat
    # edges are ecotones: a solid core, then a fringe of scattered clumps that thin out, like grass invading moss.
    Q = 8; qh, qw = WH // Q + 1, WW // Q + 1
    def qnoise(cell, seed):
        r = np.random.RandomState(seed); g = r.rand(qh * Q // cell + 4, qw * Q // cell + 4).astype(np.float32)
        return cv2.resize(g, (g.shape[1] * cell // Q, g.shape[0] * cell // Q), interpolation=cv2.INTER_CUBIC)[cell // Q:cell // Q + qh, cell // Q:cell // Q + qw]
    def fbm(seed, cells=(1400, 600, 260, 110), w=(0.45, 0.28, 0.17, 0.10)):
        return sum(qnoise(c, seed + i) * ww for i, (c, ww) in enumerate(zip(cells, w)))
    def dist(mask):                                             # px distance (world) to the mask
        return cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5) * Q
    pm = np.zeros((qh, qw), np.uint8)                           # paved ways
    for _p in json.load(open(os.path.join(ROOT, 'data/paths.json'))):
        cv2.polylines(pm, [(np.array(_p['points']) / Q).astype(np.int32)], False, 1, max(1, int(_p['width'] / Q)))
    bm = np.zeros((qh, qw), np.uint8)                           # building plinths
    for _b in json.load(open(os.path.join(ROOT, 'data/keep_buildings.json'))).values():
        for poly in _b.get('collision', []):
            cv2.fillPoly(bm, [(np.array(poly) / Q).astype(np.int32)], 1)
    wm = np.zeros((qh, qw), np.uint8)                           # curtain wall art
    for c in L['chunks']:
        if c.get('wall'):
            wa = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))).split()[-1])
            sm = cv2.resize((wa > 0).astype(np.uint8), (wa.shape[1] // Q, wa.shape[0] // Q), interpolation=cv2.INTER_NEAREST)
            y, x = c['y'] // Q, c['x'] // Q; hh, ww_ = min(sm.shape[0], qh - y), min(sm.shape[1], qw - x)
            wm[y:y + hh, x:x + ww_] |= sm[:hh, :ww_]
    dP, dB, dW = dist(pm > 0), dist(bm > 0), dist(wm > 0)
    yq, xq = np.mgrid[0:qh, 0:qw] * Q
    inward = ((xq > ix0) & (xq < ix1) & (yq > iy0) & (yq < iy1)).astype(np.float32)
    inward = cv2.GaussianBlur(inward, (0, 0), 300 / Q)          # 1 deep in the ward, 0 outside
    out_ = 1 - inward
    hold = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json'))).get('holdfast', {})
    mo = np.zeros((qh, qw), np.float32)
    if hold:
        hx, hy = hold['pos']; hw, hh_ = hold['size']
        cv2.rectangle(mo, (int(hx / Q), int((hy + hh_ * 0.55) / Q)), (int((hx + hw) / Q), int((hy + hh_) / Q)), 1, -1)
        mo = cv2.GaussianBlur(mo, (0, 0), 160 / Q)
    e = np.exp
    def hol(seed, cells=(1100, 420, 160, 70)):                  # 0..1 "how strongly" field, contrasty
        v = fbm(seed, cells); return np.clip((v - 0.38) / 0.26, 0, 1)
    # ---- look after the user's references (painterly top-down JRPG, Sea-of-Stars-like):
    #  * a calm base: grass texture at low contrast, detail kept for the edges
    #  * light, not patches, gives the variety: very broad warm sunlit / cool shaded gradients
    #  * bare earth only where feet go (gate forecourt, before doors, path joints), fading out through dithered clumps
    #  * lush dark grass in defined patches with a scalloped outline, a dark lip below and a light lip above (height)
    #  * colourful covers (heath) kept as rare accents on the outer fields; no fen (teal reads as water)
    for y0 in range(0, WH, 1024):                                    # calm the base texture (keep 60% of its detail)
        y1 = min(WH, y0 + 1024); ya, yb = max(0, y0 - 64), min(WH, y1 + 64)
        blur = cv2.GaussianBlur(ground[ya:yb], (0, 0), 26)[y0 - ya:y0 - ya + (y1 - y0)]
        ground[y0:y1] = blur + (ground[y0:y1] - blur) * 0.32     # buttery: soft, low-contrast texture
    gx_, gy_ = L['gates']['south']
    gate = e(-np.hypot(xq - gx_, (yq - (gy_ - 260)) * 1.4) / 330)          # forecourt inside the south gate
    door = e(-dB / 110) * e(-dP / 90)                                        # where a path meets a building
    PROP = {
        'Honey_Down': 0.95 * gate + 0.80 * door * (0.55 + 0.45 * hol(513, (500, 200, 90, 40))) + 0.55 * e(-dP / 55) * hol(512, (900, 300, 120, 50)) ** 2
                      + 0.40 * hol(510, (1800, 700, 260, 90)) * out_,
        'Buttercream_Path': 0.95 * gate + 0.75 * door * (0.55 + 0.45 * hol(514, (400, 160, 70, 35))),
        'Jade_Moss': 0.80 * e(-dW / 240) * hol(522, (800, 300, 120, 50))
                     + 0.45 * e(-dB / 100) * (1 - door) * hol(523, (600, 240, 100, 50))
                     + 0.75 * hol(520, (1700, 700, 260, 100)) * (0.40 + 0.60 * out_) - 0.45 * e(-dP / 60),
        'Lilac_Heath': out_ * np.clip((dW - 700) / 700, 0, 1) * 0.80 * hol(530, (900, 340, 130, 60)),
    }
    CUTOFF = {'Honey_Down': 0.42, 'Buttercream_Path': 0.58, 'Jade_Moss': 0.55, 'Lilac_Heath': 0.50}
    rag = lowfreq(20, 401) * 0.55 + lowfreq(7, 402) * 0.45
    clump = lowfreq(24, 403) * 0.7 + lowfreq(9, 404) * 0.3
    for m in ['Honey_Down', 'Buttercream_Path', 'Jade_Moss', 'Lilac_Heath']:
        k = MATS.index(m)
        f = cv2.resize(PROP[m].astype(np.float32), (WW, WH), interpolation=cv2.INTER_CUBIC)
        f += (rag - 0.5) * 0.03        # moss gets the scalloped, leafy outline
        th = CUTOFF[m]
        core = np.clip((f - th + 0.06) / 0.12, 0, 1); core = core * core * (3 - 2 * core)   # wide, smooth fade
        wide = 0.05 if m == 'Jade_Moss' else 0.12                        # bare earth fades out wider
        t = np.clip((f - (th - wide)) / wide, 0, 1)
        fringe = np.zeros_like(core)
        A = np.maximum(core, fringe).astype(np.float32); del f, core, t, fringe
        if not A.any(): continue
        F = bomb(m, 300 + k)
        for y0 in range(0, WH, 512):
            sl = slice(y0, min(WH, y0 + 512)); a_ = A[sl][..., None]
            ground[sl] = ground[sl] * (1 - a_) + F[sl] * a_
        print('  ', m, 'cover', round(float((A > 0.5).mean()), 3))
        del A, F
    lit = cv2.resize(fbm(560, (4000, 2200, 1200, 700)).astype(np.float32), (WW, WH), interpolation=cv2.INTER_CUBIC)
    lit = np.clip((lit - 0.30) / 0.40, 0, 1)
    WARM, COOL = np.array([1.12, 1.03, 0.80], np.float32), np.array([0.98, 0.94, 0.80], np.float32)   # golden sun; even the shade stays warm
    for y0 in range(0, WH, 512):
        sl = slice(y0, min(WH, y0 + 512)); l_ = lit[sl][..., None]
        ground[sl] *= COOL * (1 - l_) + WARM * l_
    del lit
    # buttery finish: soften every layer's texture again (moss and earth too), then a warm golden grade:
    # a little less acid saturation, red up, blue down
    GRADE = np.array([1.06, 0.97, 0.82], np.float32)
    for y0 in range(0, WH, 1024):
        y1 = min(WH, y0 + 1024); ya, yb = max(0, y0 - 64), min(WH, y1 + 64)
        blur = cv2.GaussianBlur(ground[ya:yb], (0, 0), 20)[y0 - ya:y0 - ya + (y1 - y0)]
        g = blur + (ground[y0:y1] - blur) * 0.7
        lum = g.mean(-1, keepdims=True)
        g = lum + (g - lum) * 0.85
        ground[y0:y1] = g * GRADE

# ---------------------------------------------------------------- mud roads (supplied mud tiles), layout after
# art/source/ground/reference_layout_2.png: ring road inside the walls, two cross streets, diagonals to the corners,
# a round plaza at the centre, and a road out of the north gate.
mt = []
for sh in sorted(glob.glob(os.path.join(SRC, "mud_sheet_*.png"))):
    a = np.array(Image.open(sh).convert("RGB")); c = a.astype(int)
    mag = (c[..., 0] - c[..., 1] > 60) & (c[..., 2] - c[..., 1] > 60)
    n, lab, st, _ = cv2.connectedComponentsWithStats((~mag).astype(np.uint8))
    comps = sorted([st[i] for i in range(1, n) if st[i, 4] > 5000], key=lambda s: (round(s[1] / 50), s[0]))
    for x, y, w, h, _ in comps:
        ix, iy = int(w * 0.12), int(h * 0.12)
        mt.append(cv2.resize(a[y + iy:y + h - iy, x + ix:x + w - ix], (S, S), interpolation=cv2.INTER_AREA).astype(np.float32))
MUD_USE = [2, 8, 10, 16, 17, 18, 23, 0, 1, 3, 9, 19]       # calmer tiles first; cracked / ridged ones only as accents
mseam = [seamless(mt[i]) for i in MUD_USE]
mmean = np.mean([t.reshape(-1, 3).mean(0) for t in mseam[:7]], axis=0)
mseam = [t + (mmean - t.reshape(-1, 3).mean(0)) * 0.6 for t in mseam]
for i, t in enumerate(mseam):                                       # slightly calmer, earthier orange
    lum = t.mean(-1, keepdims=True)
    mseam[i] = (lum + (t - lum) * 0.8) * 0.92
print("mud tiles", len(mt))
# mud field: the tiles laid evenly on a regular 128 px grid, cycling through them in a fixed order
gyc, gxc = (WH + S - 1) // S, (WW + S - 1) // S
ORDER = [0, 1, 2, 3, 4, 5, 6, 0, 2, 4, 1, 3, 5, 6, 7, 8, 9, 10, 11]
pick = np.array([[ORDER[(yy * 7 + xx * 3) % len(ORDER)] for xx in range(gxc)] for yy in range(gyc)])
MUD = np.zeros((gyc * S, gxc * S, 3), np.float32)
for yy in range(gyc):
    for xx in range(gxc):
        MUD[yy * S:(yy + 1) * S, xx * S:(xx + 1) * S] = mseam[pick[yy, xx]]
# hide the cell grid: blend with a half-cell-shifted copy of a calm tile field
yy_, xx_ = np.mgrid[0:S, 0:S]
dd = np.minimum(np.minimum(xx_, S - 1 - xx_), np.minimum(yy_, S - 1 - yy_)).astype(np.float32)
wc1 = np.clip(dd / 28, 0, 1)[..., None]
calm1 = np.tile(mseam[0], (2, 2, 1))[S // 2:S // 2 + S, S // 2:S // 2 + S]   # the half-shifted calm tile, one cell
for yy in range(gyc):                                                      # blended cell by cell (memory)
    for xx in range(gxc):
        c_ = MUD[yy * S:(yy + 1) * S, xx * S:(xx + 1) * S]
        c_ *= wc1; c_ += calm1 * (1 - wc1)
MUD = MUD[:WH, :WW]
# brick paving (the user's Holdfast brick tiles, 64 px, art/source/ground/brick_tiles/<colour>/Tiles): replaces the mud
PATH_TILES = os.environ.get('PATH_TILES', 'Herringbone')     # the user's shaped herringbone sandstone pack
if PATH_TILES:
    td = os.path.join(SRC, 'brick_tiles', PATH_TILES, 'Tiles')
    if os.path.exists(os.path.join(td, 'Worn-1.png')):
        kinds = {k: [np.array(Image.open(os.path.join(td, f'{k}-{i}.png')).convert('RGB')).astype(np.float32) for i in range(1, 5)]
                 for k in ('Worn', 'Kiln', 'Fractured', 'Moss')}
        pool = kinds['Worn'] * 4 + kinds['Kiln'] * 3 + kinds['Fractured'] + kinds['Moss']
    else:
        pool = [np.array(Image.open(f).convert('RGB')).astype(np.float32) for f in sorted(glob.glob(os.path.join(td, '*.png')))]
    r_ = np.random.RandomState(7); T = 64
    for yy in range(0, WH, T):
        for xx in range(0, WW, T):
            t = pool[r_.randint(len(pool))]; MUD[yy:yy + T, xx:xx + T] = t[:WH - yy, :WW - xx]

# interior of the ring (walls flood-filled at 1/8 scale)
K8 = 8
wall = np.zeros((WH // K8 + 1, WW // K8 + 1), np.uint8)
for c in L["chunks"]:
    if c.get("wall"):
        al = np.array(Image.open(os.path.join(ROOT, "art/game/walls/wall_%d_%d.png" % (c["x"], c["y"]))))[..., 3]
        sm = cv2.resize(al, (al.shape[1] // K8, al.shape[0] // K8), interpolation=cv2.INTER_AREA) > 20
        y0_, x0_ = c["y"] // K8, c["x"] // K8
        wall[y0_:y0_ + sm.shape[0], x0_:x0_ + sm.shape[1]] |= sm
wall = cv2.morphologyEx(wall, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
nl, lab8 = cv2.connectedComponents((1 - wall).astype(np.uint8), connectivity=4)
inside8 = (lab8 == lab8[L["inside"][1] // K8, L["inside"][0] // K8]).astype(np.uint8)
ys8, xs8 = np.nonzero(inside8)
IX0, IX1, IY0, IY1 = xs8.min() * K8, xs8.max() * K8, ys8.min() * K8, ys8.max() * K8
print("interior box", IX0, IY0, IX1, IY1)
dist = cv2.distanceTransform(inside8, cv2.DIST_L2, 5) * K8          # px from the wall's inner edge

# road network = the supplied road plan (art/source/ground/road_plan.png, orange on magenta), its bounding box
# stretched onto the interior of the ring; its central spine runs on the gate axis.
# road network = data/paths.json: every path starts at a gate, a door or the drawbridge (tools/paths_v1.py)
# engineered paving, after historic fortress / town practice (kerbed edge restraint, edge course laid parallel to the
# kerb, radiused corners at junctions, cambered to shed water to the sides):
#  - constant width per route; bends and junctions get radiused corners (Chaikin rounding + a junction fillet)
#  - a kerb of long dressed stones laid along each edge (follows curves; masked out where routes meet)
#  - camber: crown slightly lighter, sides darker; a thin shadow on the grass below the kerb lip
def _route(pts, w):
    P = np.array(pts, np.float64)
    for _ in range(4):
        if len(P) < 3: break
        Q = [P[0]]
        for i in range(len(P) - 1):
            d = P[i + 1] - P[i]; L_ = np.hypot(*d); f = min(0.25, w * 0.9 / max(L_, 1))
            Q += [P[i] + d * f, P[i + 1] - d * f]
        Q.append(P[-1]); P = np.array(Q)
    seg = np.hypot(*np.diff(P, axis=0).T); s_ = np.concatenate([[0], np.cumsum(seg)]); tot = s_[-1]
    ss = np.linspace(0, tot, max(2, int(tot / 4)))
    X = np.interp(ss, s_, P[:, 0]); Y = np.interp(ss, s_, P[:, 1])
    tx, ty = np.gradient(X), np.gradient(Y); tl = np.hypot(tx, ty) + 1e-6
    return X, Y, tx / tl, ty / tl, ss
PATHS = json.load(open(os.path.join(ROOT, 'data/paths.json')))
ROUTES = [(_route(_p['points'], float(_p['width'])), float(_p['width'])) for _p in PATHS]
rmask = np.zeros((WH, WW), np.uint8)
for (X, Y, ux, uy, ss), w in ROUTES:
    pts = np.stack([X, Y], 1).astype(np.int32)
    cv2.polylines(rmask, [pts], False, 1, thickness=int(w), lineType=cv2.LINE_8)
    for e in (pts[0], pts[-1]): cv2.circle(rmask, (int(e[0]), int(e[1])), int(w) // 2, 1, -1)
rmask = cv2.morphologyEx(rmask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))   # radiused junctions
dIn = cv2.distanceTransform(rmask, cv2.DIST_L2, 5)                       # px from the paving edge, inside
KERB = 13
kerb = np.zeros((WH, WW, 3), np.float32); kmask = np.zeros((WH, WW), np.uint8)
_kr = np.random.RandomState(31)
for (X, Y, ux, uy, ss), w in ROUTES:                                     # long stones laid along both edges
    nxu, nyu = -uy, ux
    for side in (-1, 1):
        o = side * (w / 2 - KERB / 2)
        i = 0; n = len(ss)
        while i < n - 1:
            ln = _kr.randint(22, 38); j = min(n - 1, i + max(1, ln // 4))
            a0 = (X[i] + nxu[i] * o, Y[i] + nyu[i] * o); a1 = (X[j] + nxu[j] * o, Y[j] + nyu[j] * o)
            hx0, hy0 = nxu[i] * KERB / 2, nyu[i] * KERB / 2; hx1, hy1 = nxu[j] * KERB / 2, nyu[j] * KERB / 2
            poly = np.array([[a0[0] - hx0, a0[1] - hy0], [a1[0] - hx1, a1[1] - hy1], [a1[0] + hx1, a1[1] + hy1], [a0[0] + hx0, a0[1] + hy0]], np.int32)
            v = _kr.uniform(0.9, 1.08)
            cv2.fillPoly(kerb, [poly], (180 * v, 164 * v, 136 * v))
            cv2.polylines(kerb, [poly], True, (112, 96, 78), 1)                # mortar joint
            cv2.fillPoly(kmask, [poly], 1)
            i = j
kmask = (kmask > 0) & (dIn <= KERB + 1)                                    # no kerb across junctions or ends
rmask = rmask.astype(bool)
_ax = int((sx + nx) / 2); L["plaza"] = [_ax, 4310]
if ROADS:
    camber = np.clip(dIn / 40, 0, 1)
    sh = cv2.GaussianBlur((~rmask).astype(np.float32) * cv2.GaussianBlur(rmask.astype(np.float32), (0, 0), 3), (0, 0), 1)
    edge_aa = cv2.GaussianBlur(rmask.astype(np.float32), (0, 0), 0.7)
    for y0 in range(0, WH, 256):                                                   # in strips (memory)
        sl = slice(y0, min(WH, y0 + 256))
        pave = MUD[sl] * (0.86 + 0.14 * camber[sl])[..., None]
        km = kmask[sl][..., None]
        pave = np.where(km, kerb[sl], pave)
        a_ = edge_aa[sl][..., None]
        ground[sl] = ground[sl] * (1 - a_) + pave * a_
        ground[sl] *= (1 - 0.0 * sh[sl])[..., None]   # kerb lip shadow off (animated shadows to come)                               # kerb lip shadow on the grass
    del MUD, kerb, kmask, camber, sh, edge_aa, dIn

    if os.environ.get('PREVIEW_OUT'):
        for i, (cx_, cy_) in enumerate([(4400, 4400), (5608, 4500), (8700, 3400)]):
            Image.fromarray(np.clip(ground[cy_ - 540:cy_ + 540, cx_ - 960:cx_ + 960], 0, 255).astype(np.uint8)).save(os.environ['PREVIEW_OUT'] + f'_{i + 1}.png')
        raise SystemExit
else:
    del MUD

# ---------------------------------------------------------------- stone avenue (supplied floor tile), with a dark kerb
floor = np.array(Image.open(os.path.join(ROOT, "art/game/floor_atlas.png")).convert("RGB")).astype(np.float32)
fl = np.tile(floor, (WH // 128 + 2, (2 * AW) // 128 + 4, 1))
ax = int((sx + nx) / 2)
y_top, y_bot = sy - 60, WH
x0, x1 = ax - AW, ax + AW
_o = (x0 - (x0 // 128) * 128); ground[y_top:y_bot, x0:x1] = fl[y_top:y_bot, _o:_o + (x1 - x0)]
kerb = np.array([92, 78, 60], np.float32)
for xx in (x0, x0 + 1, x1 - 2, x1 - 1):
    ground[y_top:y_bot, xx] = kerb
for d in range(1, 9):                                 # soft grass shadow along the kerb
    f = 0.75 + 0.25 * d / 8
    ground[y_top:y_bot, x0 - d] *= f
    ground[y_top:y_bot, x1 - 1 + d] *= f

g8 = np.clip(ground, 0, 255).astype(np.uint8)
del ground
if os.environ.get('GROUND_DETAIL', '1') == '1':                  # full-resolution painted detail (tools/ground_detail.py)
    import importlib.util
    _sp = importlib.util.spec_from_file_location('ground_detail', os.path.join(ROOT, 'tools/ground_detail.py'))
    _gd = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_gd)
    g8 = _gd.detail_world(g8, rmask if ROADS else np.zeros(g8.shape[:2], bool))
chunks = []
for cy in range(0, WH, CH):
    for cx in range(0, WW, CH):
        Image.fromarray(g8[cy:cy + CH, cx:cx + CH]).save(os.path.join(OUT, "g_%d_%d.webp" % (cx, cy)), quality=88, method=6)
        chunks.append([cx, cy])
L["ground_chunks"] = chunks
L["ground_chunk"] = CH
json.dump(L, open(os.path.join(ROOT, "data/layout.json"), "w"))

# minimap: real ground (downscaled) + walls on top
GW, GH = WW // 16, WH // 16
mm = Image.fromarray(g8).resize((GW * 2, GH * 2), Image.BOX).convert("RGBA")
wl = Image.new("RGBA", (WW, WH))
for c in L["chunks"]:
    if c.get("wall"):
        wl.alpha_composite(Image.open(os.path.join(ROOT, "art/game/walls/wall_%d_%d.png" % (c["x"], c["y"]))), (c["x"], c["y"]))
mm.alpha_composite(wl.resize((GW * 2, GH * 2), Image.LANCZOS))
mm.convert("RGB").save(os.path.join(ROOT, "art/game/minimap.png"))
os.makedirs('/tmp/gr', exist_ok=True); Image.fromarray(g8).resize((WW // 6, WH // 6), Image.BOX).save("/tmp/gr/ground_preview.png")
print("ground chunks", len(chunks), "size MB", round(sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) / 1e6, 1))
