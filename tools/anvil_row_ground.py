#!/usr/bin/env python3
"""Anvil Row test map: the ground.

Two layers, so the grass is the keep's own and the town's dirt is drawn with care:

1. the green field, exactly as at the keep: shaders/ground_v3.gdshader with the keep's tiles, lawn and wind blades
   (art/game/ground3), driven by Anvil Row's own colour and control maps (art/game/anvil_row/ground/colour.png,
   ctrl_a.png; 1 texel = Q world px). Wilder than the keep's tended lawn: sun-warmed and deep patches, a little moss.

2. on top, 1 px per world px, alpha only where it covers (art/game/anvil_row/ground/o_<x>_<y>.webp):
   - dirt wherever people and carts go: near the streets, round the buildings, in front of every door, Kael's yard.
     Its base is the user's worn-earth / path-dust tiles (art/source/ground/v3 A12-A16) tinted to the town's browns;
     on it: pebbles, clods, hairline cracks in the dry parts, soot and coal crumbs in front of the smithies and coal
     stores, the dirt's edge broken by grass tufts;
   - mud: wet, darker, smoother patches along the street edges, in low spots and along the river bank (no puddles:
     the user asked for no standing water);
   - the streets: cobbled Tradeway and Strand Road with a kerb, gravel lanes with two cart ruts;
   - (no river: the user asked for the water to go; the code for it stays, switched off).
No light direction and no cast shadows (the user: day and night come later). No paths in the yards (the user).
Deterministic.

Needs data/<map>.json and /tmp/<map>_masks.npz from tools/anvil_row_layout.py or tools/market_layout.py. Any map
made the same way: the streets listed in its 'cobbled' are cobbled, its 'squares' paved with flagstones, Kael's plot
only where the map has one.

    python3 tools/anvil_row_ground.py [anvil_row|market]
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = sys.argv[1] if len(sys.argv) > 1 else 'anvil_row'
OUTD = os.path.join(ROOT, 'art/game/%s/ground' % MAP)
TILES = os.path.join(ROOT, 'art/source/ground/v3')
CH = 1024
Q = 8


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def noise(h, w, scale, oct=4, seed=0):
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(oct):
        s = max(1, int(scale / 2 ** o))
        small = r.random((h // s + 3, w // s + 3)).astype(np.float32)
        out += amp * cv2.resize(small, (w + 3 * s, h + 3 * s), interpolation=cv2.INTER_CUBIC)[s:s + h, s:s + w]
        tot += amp; amp *= 0.5
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def warped(h, w, scale, seed, amp):
    n = noise(h, w, scale, 3, seed)
    if amp <= 0: return n
    wx = (noise(h, w, scale * 2, 2, seed + 40) - 0.5) * amp; wy = (noise(h, w, scale * 2, 2, seed + 41) - 0.5) * amp
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(n, gx + wx, gy + wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def dist_out(m):
    """distance from outside pixels to the set m (0 inside m)"""
    return cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 5)


def dist_in(m):
    """distance from pixels of m to its edge (0 outside)"""
    return cv2.distanceTransform((m > 0).astype(np.uint8), cv2.DIST_L2, 3)


def tile_at(t, ys, xs):
    """a tiling texture's values at the given pixels"""
    return t[ys % t.shape[0], xs % t.shape[1]]


def tile_to(t, h, w):
    return np.tile(t, (h // t.shape[0] + 1, w // t.shape[1] + 1, 1))[:h, :w]


def user_tile(name, size=512):
    im = np.asarray(Image.open(os.path.join(TILES, name + '.png')).convert('RGB').resize((size, size), Image.LANCZOS), np.float32)
    return im - im.reshape(-1, 3).mean(0)          # the marks only, around 0


# ------------------------------------------------------------------ stone tiles (cobbles, kerb, bridge)
def voronoi_tile(size, cw, chh, jit, seed):
    r = np.random.default_rng(seed); pts = []
    for j in range(size // chh):
        for i in range(size // cw):
            ox = cw / 2 if j % 2 else 0
            pts.append(((i * cw + ox + r.uniform(-jit, jit) * cw) % size, (j * chh + r.uniform(-jit, jit) * chh) % size))
    big = np.full((size * 3, size * 3), 255, np.uint8); ids = {}
    for dy in range(3):
        for dx in range(3):
            for k, (x, y) in enumerate(pts):
                yy, xx = int(y + dy * size), int(x + dx * size); big[yy, xx] = 0; ids[(yy, xx)] = k
    _, lab = cv2.distanceTransformWithLabels(big, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(big == 0); order = np.lexsort((xs, ys)); idmap = np.zeros(len(ys) + 1, np.int32)
    for n, o in enumerate(order): idmap[n + 1] = ids[(ys[o], xs[o])]
    L = idmap[lab]; edge = np.zeros_like(L, np.uint8)
    edge[:-1] |= (L[:-1] != L[1:]).astype(np.uint8); edge[:, :-1] |= (L[:, :-1] != L[:, 1:]).astype(np.uint8)
    de = cv2.distanceTransform(1 - edge, cv2.DIST_L2, 3); s = slice(size, 2 * size)
    return L[s, s], de[s, s], len(pts)


def stones(size, cw, chh, jit, seed, base, mortar, var=0.12, round_px=2.4):
    L, de, n = voronoi_tile(size, cw, chh, jit, seed); r = np.random.default_rng(seed + 1)
    col = np.array(base, np.float32)[r.integers(0, len(base), n)] * r.uniform(1 - var, 1 + var * 0.6, (n, 1))
    img = col[L] * (0.62 + 0.38 * np.clip(de / round_px, 0, 1))[..., None]
    # each stone a touch lighter along its upper edge and darker along its lower (form, not sunlight)
    up = np.roll(L, 2, 0) != L; dn = np.roll(L, -2, 0) != L
    img[up & (de > 0.9)] *= 1.10; img[dn & (de > 0.9)] *= 0.86
    img = np.where((de < 0.95)[..., None], np.array(mortar, np.float32), img)
    return np.clip(img, 0, 255)


# ------------------------------------------------------------------ small hand-drawn marks, stamped many at once
def stamp(img, mask, ys, xs, offs, cols):
    """offs: list of (dy, dx, colour index); cols: (k, 3). Only where mask is set."""
    H, W = mask.shape
    for dy, dx, ci in offs:
        y, x = ys + dy, xs + dx; ok = (y >= 0) & (y < H) & (x >= 0) & (x < W)
        y, x = y[ok], x[ok]; ok2 = mask[y, x]
        img[y[ok2], x[ok2]] = cols[ci]


def pick_points(prob, rng):
    return np.nonzero(rng.random(prob.shape) < prob)


def main():
    D = json.load(open(os.path.join(ROOT, 'data/%s.json' % MAP))); W, H = D['size']
    M = np.load('/tmp/%s_masks.npz' % MAP); road = M['road'].astype(np.uint8); river = M['river'].astype(np.uint8)
    river[:] = 0                                        # no river / sea on this map (the user); its strip is plain ground
    rng = np.random.default_rng(5)
    os.makedirs(OUTD, exist_ok=True)
    for f in os.listdir(OUTD):
        if not f.endswith('.import'): os.remove(os.path.join(OUTD, f))

    # ---------------------------------------------------------- where things are
    bm = np.zeros((H, W), np.uint8); front = np.zeros((H, W), np.float32); smith = np.zeros((H, W), np.float32)
    for b in D['buildings']:
        if b.get('prop'): continue                       # trees and the like stand in the grass
        x0, y0, x1, y1 = int(b['x']), int(b['y'] - b['fd']), int(b['x'] + b['fw']), int(b['y'])
        cv2.rectangle(bm, (x0, y0), (x1, y1), 1, -1)
        # the door side: a trodden fan in front of the building
        d = b['dir']; fx, fy = (x0 + x1) / 2, (y0 + y1) / 2
        ax, ay = (x1 - x0) * 0.42, 34
        if d == 'S': c = (fx, y1 + 18)
        elif d == 'N': c = (fx, y0 - 18)
        elif d == 'E': c, ax, ay = (x1 + 22, fy), 30, (y1 - y0) * 0.42
        else: c, ax, ay = (x0 - 22, fy), 30, (y1 - y0) * 0.42
        cv2.ellipse(front, (int(c[0]), int(c[1])), (int(ax), int(ay)), 0, 0, 360, 1.0, -1)
        if b['type'] in ('smithy', 'kael_smithy', 'coal'):
            cv2.ellipse(smith, (int(c[0]), int(c[1])), (int(ax * 1.1), int(ay * 1.6)), 0, 0, 360, 1.0, -1)
    plot = np.zeros((H, W), np.uint8)
    if 'kael_plot' in D:
        k = D['kael_plot']; cv2.rectangle(plot, (int(k['x']), int(k['y'] - k['d'])), (int(k['x'] + k['w']), int(k['y'])), 1, -1)
    square = np.zeros((H, W), np.uint8)
    for q in D.get('squares', []): cv2.rectangle(square, (int(q[0]), int(q[1])), (int(q[2]), int(q[3])), 1, -1)
    front = cv2.GaussianBlur(front, (0, 0), 22); front /= max(front.max(), 1e-6); smith = cv2.GaussianBlur(smith, (0, 0), 10)
    cob = np.zeros((H, W), np.uint8)
    for s in D['streets']:
        if s['name'] in D.get('cobbled', ['Tradeway', 'Strand Road']):
            p = np.array(s['pts'])
            poly = np.concatenate([np.stack([p[:, 0], p[:, 1] - 6], 1), np.stack([p[:, 0], p[:, 2] + 6], 1)[::-1]])
            if s['kind'] == 'ns': poly = poly[:, ::-1]
            cv2.fillPoly(cob, [poly.astype(np.int32)], 1)
    for q, wd in D.get('cobble_lines', []): cv2.polylines(cob, [np.array(q).round().astype(np.int32)], False, 1, int(wd))
    cob &= road; lane = road & (1 - cob)
    road = np.clip(road + square, 0, 1).astype(np.uint8)          # the dirt and grass keep off the square too
    dR, dB, dV = dist_out(road), dist_out(bm), dist_out(river)

    # ---------------------------------------------------------- 1. dirt / grass split, mud, puddles
    rag = noise(H, W, 6, 2, 11)                          # fine break-up along the edge
    near_b = cv2.GaussianBlur(np.exp(-dB / 60), (0, 0), 30)       # round the buildings, without their rectangles
    trod = np.clip(np.maximum.reduce([np.exp(-dR / 110), near_b * 1.05, front * 1.1, cv2.GaussianBlur(plot.astype(np.float32), (0, 0), 20) * 1.2]), 0, 1)
    patchy = warped(H, W, 260, 12, 220)
    lawn = np.zeros((H, W), np.uint8)                    # kept lawns (High Terrace, the college court, the park): no dirt but a worn rim
    for q in D.get('lawns', []): cv2.fillPoly(lawn, [np.array(q).round().astype(np.int32)], 1)
    ten = float(D.get('tended', 0))                      # a tended quarter: less bare earth everywhere
    dirt_f = trod * (0.95 - 0.28 * ten) + (patchy - 0.5) * 0.55 + (rag - 0.5) * 0.18
    if lawn.any(): dirt_f -= cv2.GaussianBlur(lawn.astype(np.float32), (0, 0), 14) * 0.62
    dirt = (dirt_f > 0.42) | (plot > 0) | ((dR < 26) if not lawn.any() else ((dR < 26 - 22 * lawn) & (dR < 26 - 14 * ten * rag * 2)))
    dirt &= (river == 0)
    bank = (dV < 34) & (river == 0)
    dirt |= bank & (warped(H, W, 70, 13, 60) > 0.35)
    dirt = cv2.morphologyEx(dirt.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    # mud: along the street edges (the gutters), in low spots, along the bank; never in Kael's yard
    # mud: rounded wet patches where water gathers - by the street edges, in front of doors, along the bank
    wet_near = np.clip(np.exp(-np.abs(dR - 22) / 40) * 0.6 + np.exp(-dV / 60) * 0.9 + front * 0.7, 0, 1) * (road == 0)
    blobs = warped(H, W, 70, 14, 60) * 0.7 + warped(H, W, 24, 15, 18) * 0.3
    mud_f = blobs * (0.35 + 0.65 * wet_near)
    mud = dirt & (mud_f > 0.47 + 0.12 * ten) & (plot == 0) & (bm == 0) & (dV > 8)
    mud = cv2.morphologyEx(mud.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
    mud = cv2.morphologyEx(mud.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
    mud = cv2.GaussianBlur(mud.astype(np.float32), (0, 0), 2.5) > 0.5          # rounded outlines
    if ten: mud[:] = False                              # a tended quarter has none
    dM = dist_in(mud)
    puddle = mud & (dM > 7) & (blobs > 0.66) & (warped(H, W, 18, 16, 14) > 0.42)
    puddle = cv2.morphologyEx(puddle.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
    puddle = cv2.GaussianBlur(puddle.astype(np.float32), (0, 0), 1.5) > 0.5
    puddle[:] = False                                   # no standing water (the user: remove the waters)
    dust = dirt & ~mud & (trod > 0.86) & (warped(H, W, 60, 17, 50) > 0.45)
    dust = cv2.morphologyEx(dust.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0

    # ---------------------------------------------------------- 2. dirt colours on the user's earth tiles
    # (worked on the covered pixels only, so a big map fits in memory)
    t_earth = [user_tile(n) for n in ('A12-worn-earth-1', 'A13-worn-earth-2', 'A14-worn-earth-3')]
    t_dust = [user_tile(n) for n in ('A15-path-dust-1', 'A16-path-dust-2')]
    sel = warped(H, W, 600, 18, 500)

    def earth_at(ys, xs):
        sv = sel[ys, xs]; e = np.zeros((len(ys), 3), np.float32)
        for i, t in enumerate(t_earth):
            e += tile_at(t, ys, xs) * np.clip(1 - np.abs(sv * 2 - i), 0, 1)[:, None]
        return e

    # painted steps, as in pixel-art ground: the dirt's lightness is one smooth field (worn = lighter), cut into a
    # few flat shades with ragged, crisp borders; the user's earth / dust tile marks give the texture inside each
    STEPS = np.stack([hexc(h) for h in ('#6C5840', '#7A6548', '#8A7151', '#9A7F5C', '#AA9068', '#B9A076')])
    v = smooth(warped(H, W, 220, 19, 200), 0.15, 0.85) * 0.45 + smooth(warped(H, W, 46, 25, 36), 0.2, 0.8) * 0.2 \
        + cv2.GaussianBlur(dust.astype(np.float32), (0, 0), 10) * 0.45 + trod * 0.12
    v += (noise(H, W, 4, 2, 27) - 0.5) * 0.10                                       # ragged step borders
    lv = np.clip((v * (len(STEPS) - 0.01) / 1.05).astype(np.int32), 0, len(STEPS) - 1); del v
    g = STEPS[lv]                                                                    # H x W x 3, the one big array
    ys, xs = np.nonzero(dirt | (lane > 0)); ys = ys.astype(np.int32); xs = xs.astype(np.int32)
    Ed = earth_at(ys, xs)
    dz = lv[ys, xs] >= 4
    sv = sel[ys, xs][:, None]
    Ud = tile_at(t_dust[0], ys, xs) * (1 - sv) + tile_at(t_dust[1], ys, xs) * sv
    g[ys, xs] += np.where(dz[:, None], Ud * 1.8, Ed * 2.0)                            # the user's tile marks, clearly
    del Ud, sv, dz
    # sandy grain: small clusters of pixels a shade lighter or darker, as a pixel artist dithers ground
    gr = cv2.GaussianBlur(rng.random((H, W), dtype=np.float32), (0, 0), 0.7)
    g[gr > 0.56] *= 1.06; g[gr < 0.44] *= 0.93; del gr
    g[rng.random((H, W), dtype=np.float32) < 0.012] *= 0.82                          # dark specks
    step_edge = (lv > np.roll(lv, -1, 0)); g[step_edge] *= 0.9; del step_edge        # a darker line under each lighter step
    # soot in front of smithies and coal stores
    soot = np.clip(smith * smooth(warped(H, W, 30, 22, 26), 0.3, 0.7), 0, 1)
    sm_ = soot > 0.01
    g[sm_] = g[sm_] * (1 - soot[sm_, None] * 0.55) + hexc('#4E4740') * soot[sm_, None] * 0.55
    # mud: darker steps, a darker edge line, a dried lighter crust round it, wet sheen, boot prints
    MSTEPS = np.stack([hexc(h) for h in ('#66513B', '#584530', '#4A3A2A')])
    my, mx = np.nonzero(mud)
    if len(my):
        ml = np.clip(((dM[my, mx] + (rng.random(len(my)) - 0.5) * 3) / 5).astype(np.int32), 0, 2)
        g[my, mx] = MSTEPS[ml] + earth_at(my, mx) * 0.4
    edge_m = mud & (dM < 1.6); g[edge_m] *= 0.80
    dMo = dist_out(mud); dry_lip = (dMo > 0) & (dMo < 2.5) & dirt; g[dry_lip] *= 1.14; del dMo, dry_lip
    gloss = mud & (dM > 3) & (noise(H, W, 6, 2, 26) > 0.74); g[gloss] *= 1.16; del gloss
    ys2, xs2 = pick_points(np.where(mud & (dM > 3), 0.0025, 0), rng)
    stamp(g, mud, ys2, xs2, [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 3, 0), (1, 3, 0), (2, 3, 0), (-1, 3, 0)], np.array([hexc('#3A2C20')]))

    # ---------------------------------------------------------- 3. small marks
    stone_c = np.array([hexc('#B7AC98'), hexc('#8F8472'), hexc('#6A5E4E'), hexc('#CFC6B4')])
    dry = dirt & ~mud & ~puddle
    ys, xs = pick_points(np.where(dry, 0.003 + 0.005 * trod, 0), rng)                  # pebbles: light top, dark foot
    stamp(g, dry, ys, xs, [(0, 0, 3), (0, 1, 0), (1, 0, 1), (1, 1, 1), (2, 0, 2), (2, 1, 2)], stone_c)
    ys, xs = pick_points(np.where(dry, 0.006, 0), rng)                                 # grit
    stamp(g, dry, ys, xs, [(0, 0, 0), (1, 0, 2)], stone_c)
    ys, xs = pick_points(np.where(dry & (trod < 0.6), 0.0025, 0), rng)                 # grass shoots in the quieter dirt
    stamp(g, dry, ys, xs, [(0, 0, 0), (-1, 0, 1), (-1, 1, 0)], np.array([hexc('#5E7E34'), hexc('#7C9C44')]))
    ys, xs = pick_points(np.where(dry, 0.0008, 0), rng)                                 # a few bigger stones
    stamp(g, dry, ys, xs, [(0, 0, 3), (0, 1, 0), (0, 2, 0), (1, -1, 1), (1, 0, 0), (1, 1, 0), (1, 2, 1), (2, 0, 2), (2, 1, 2)], stone_c)
    clod_c = np.array([hexc('#6A5640'), hexc('#9C845E')])
    ys, xs = pick_points(np.where(dry & ~dust, 0.0025, 0), rng)                         # clods
    stamp(g, dry, ys, xs, [(0, 0, 1), (0, 1, 1), (1, 0, 0), (1, 1, 0), (1, 2, 0)], clod_c)
    ys, xs = pick_points(np.where(dry, soot * 0.03, 0), rng)                    # coal crumbs
    stamp(g, dry, ys, xs, [(0, 0, 0)], np.array([hexc('#2A2624')]))
    for y, x in zip(*np.nonzero((rng.random((H, W), dtype=np.float32) < 0.00012) & dust)):               # hairline cracks
        a = rng.uniform(0, np.pi)
        for i in range(int(rng.integers(5, 16))):
            a += rng.uniform(-0.6, 0.6); x += int(round(np.cos(a))); y += int(round(np.sin(a)))
            if 0 <= y < H and 0 <= x < W and dust[y, x]: g[y, x] = g[y, x] * 0.68
    ys, xs = pick_points(np.where(mud & ~puddle & (dM > 3), 0.004, 0), rng)             # wet glints
    stamp(g, mud & ~puddle, ys, xs, [(0, 0, 0), (0, 1, 0)], np.array([hexc('#8C7A62')]))

    # ---------------------------------------------------------- 4. the streets
    ct = stones(512, 10, 7, 0.25, 3, [[150, 140, 124], [138, 130, 118], [160, 150, 132], [128, 122, 112], [146, 132, 112]], [84, 76, 66])
    ft = stones(512, 18, 13, 0.2, 5, [[168, 158, 140], [156, 146, 128], [176, 166, 148]], [92, 84, 72], 0.1, 3.5)
    # gravel lanes with two crisp cart ruts
    ly, lx = np.nonzero(lane)
    if len(ly):
        g[ly, lx] = hexc('#A08A66') * (0.86 + 0.2 * noise(H, W, 26, 3, 30)[ly, lx, None]) + earth_at(ly, lx) * 0.8
        dl = dist_in(lane); wl = cv2.dilate(dl, np.ones((61, 61), np.uint8))
        rd = np.abs(dl - wl * 0.42); del wl
        groove = (rd < 1.3) & (lane > 0); g[groove] *= 0.72
        ridge = (rd >= 1.3) & (rd < 2.4) & (lane > 0); g[ridge] *= 1.08; del rd, dl, groove, ridge
        ys2, xs2 = pick_points(np.where(lane > 0, 0.02, 0), rng)
        stamp(g, lane > 0, ys2, xs2, [(0, 0, 0), (0, 1, 1)], stone_c)
    # cobbles, with a kerb of flagstones and dirt washed into the joints by the edges
    cy_, cx_ = np.nonzero(cob)
    if len(cy_):
        dcv = dist_in(cob)[cy_, cx_]
        val = np.where((dcv < 10)[:, None], tile_at(ft, cy_, cx_), tile_at(ct, cy_, cx_))
        dirty = (np.clip(1 - dcv / 30, 0, 1) * 0.35)[:, None]
        g[cy_, cx_] = val * (1 - dirty) + hexc('#7C6648') * dirty
    qy, qx = np.nonzero(square)
    if len(qy):                                          # the market square: big flagstones, a kerb of them round it
        fq = stones(512, 16, 11, 0.2, 9, [[176, 166, 146], [166, 156, 138], [184, 174, 154], [158, 150, 134]], [100, 92, 80], 0.08, 3.0)
        dq = dist_in(square)[qy, qx]
        g[qy, qx] = np.where((dq < 12)[:, None], tile_at(ft, qy, qx), tile_at(fq, qy, qx))

    # ---------------------------------------------------------- 5. river, bank, bridge
    bridge = np.zeros((H, W), np.uint8)
    if river.any():
        dr = dist_in(river); ry, rx = np.nonzero(river)
        deep = np.clip(dr[ry, rx] / 160, 0, 1)[:, None]
        g[ry, rx] = (hexc('#5F94A6') * (1 - deep) + hexc('#2C5C80') * deep) * (0.94 + 0.1 * noise(H, W, 14, 2, 40)[ry, rx, None])
        g[(river > 0) & (dr < 5)] *= 0.82
        g[(river > 0) & (dr < 1.5)] = hexc('#B8D2D8')
        rip = (river > 0) & (dr > 8)
        for col_, pr in ((hexc('#8CB6C4'), 0.0016), (hexc('#3A6A8C'), 0.0012)):
            ys2, xs2 = pick_points(np.where(rip, pr, 0), rng)
            for dx in range(int(rng.integers(3, 7))):
                stamp(g, rip, ys2, xs2 + dx, [(0, 0, 0)], np.array([col_]))
        wetb = (river == 0) & (dV < 3) & dirt; g[wetb] *= 0.72
        for s in D['streets']:
            if s['name'] != 'Bridge Street': continue
            p = np.array(s['pts']); x0, x1 = int(p[:, 1].min()) - 10, int(p[:, 2].max()) + 10
            yy = np.nonzero(river[:, (x0 + x1) // 2])[0]
            if len(yy): cv2.rectangle(bridge, (x0, int(yy.min()) - 20), (x1, int(yy.max()) + 20), 1, -1)
        by, bx = np.nonzero(bridge)
        if len(by): g[by, bx] = tile_at(ft, by, bx) * 1.02; g[(bridge > 0) & (dist_in(bridge) < 7)] = hexc('#787064')

    # ---------------------------------------------------------- 6. alpha, and grass tufts across the dirt's edge
    cover = dirt | (road > 0) | (river > 0) | (bridge > 0)
    alpha = cover.astype(np.float32)
    soft_edge = cover & (dist_in(cover) < 2.2) & (road == 0) & (river == 0)
    grass_c = np.array([hexc('#6E9A3C'), hexc('#88B04A'), hexc('#557A30')])
    ys, xs = np.nonzero(soft_edge & (rng.random((H, W), dtype=np.float32) < 0.10))
    for dy, dx, ci in [(-1, 0, 0), (-2, 0, 1), (-3, 1, 1), (-1, -1, 2), (-2, -2, 0), (0, 1, 2), (-1, 2, 0)]:
        y, x = ys + dy, xs + dx; ok = (y >= 0) & (y < H) & (x >= 0) & (x < W); y, x = y[ok], x[ok]
        keep = (road[y, x] == 0) & (river[y, x] == 0)
        g[y[keep], x[keep]] = grass_c[ci]; alpha[y[keep], x[keep]] = 1.0
    notch = soft_edge & (rng.random((H, W), dtype=np.float32) < 0.18) & (plot == 0)      # the grass comes into the dirt here
    alpha[cv2.dilate(notch.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0] = 0
    g = np.clip(g, 0, 255).astype(np.uint8)
    a8 = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    chunks = []
    for cy in range(0, H, CH):
        for cx in range(0, W, CH):
            a = a8[cy:cy + CH, cx:cx + CH]
            if a.max() == 0: continue
            Image.fromarray(np.dstack([g[cy:cy + CH, cx:cx + CH], a]), 'RGBA').save(
                os.path.join(OUTD, 'o_%d_%d.webp' % (cx, cy)), quality=94, method=4)
            chunks.append([cx, cy])

    # ---------------------------------------------------------- 7. the green field's maps (ground_v3 shader)
    qw, qh = (W + Q - 1) // Q, (H + Q - 1) // Q
    nq = lambda cell, seed, amp: warped(qh, qw, max(2, cell // Q), seed, amp / Q)
    golden = smooth(nq(2000, 3, 2000) * 0.6 + nq(700, 4, 600) * 0.4, 0.40, 0.64) * 0.6
    deepg = smooth(nq(1400, 7, 1400) * 0.7 + nq(500, 8, 400) * 0.3, 0.60, 0.88) * 0.55
    moss = smooth(nq(240, 9, 220), 0.72, 0.80) * 0.35
    light = smooth(nq(2200, 61, 2400) * 0.5 + nq(700, 62, 650) * 0.3 + nq(240, 63, 200) * 0.2, 0.32, 0.68)
    MEADOW, SUNNY, SHADE, DRY = hexc('#8DAA48'), hexc('#A8C25C'), hexc('#6C8E40'), hexc('#A6AC56')
    col = MEADOW * (1 - np.abs(light - 0.5)[..., None] * 2) + np.where((light > 0.5)[..., None], SUNNY, SHADE) * (np.abs(light - 0.5)[..., None] * 2)
    lerp = lambda a, b, t: a * (1 - t[..., None]) + b * t[..., None]
    col = lerp(col, DRY, smooth(golden, 0.3, 0.7) * 0.6)
    col = lerp(col, hexc('#5C8A38'), deepg * 0.6)
    col = lerp(col, hexc('#7C8A40'), moss * 0.6)
    col = cv2.GaussianBlur(col, (0, 0), 1.1)
    sel_f = smooth(nq(1300, 71, 0), 0.0, 1.0)
    to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(np.dstack([np.clip(col, 0, 255).astype(np.uint8), to8(sel_f)]), 'RGBA').save(os.path.join(OUTD, 'colour.png'))
    Image.fromarray(np.dstack([to8(golden), to8(deepg), to8(moss), to8(np.zeros_like(golden))]), 'RGBA').save(os.path.join(OUTD, 'ctrl_a.png'))

    D['ground'] = dict(q=Q, chunk=CH, overlay=chunks)
    D.pop('ground_chunks', None); D.pop('ground_chunk', None)
    D['bridge'] = [list(map(int, cv2.boundingRect(bridge)))] if bridge.any() else []
    wet = (river > 0) & (bridge == 0)
    cs, _ = cv2.findContours(wet.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    D['river'] = [cv2.approxPolyDP(c, 3, True)[:, 0].tolist() for c in cs if cv2.contourArea(c) > 5000]
    json.dump(D, open(os.path.join(ROOT, 'data/%s.json' % MAP), 'w'), indent=1)
    hw, hh = W // 2, H // 2                                                              # flat preview, half size
    base = cv2.resize(col, (hw, hh), interpolation=cv2.INTER_LINEAR)
    gs, as_ = cv2.resize(g, (hw, hh), interpolation=cv2.INTER_AREA), cv2.resize(a8, (hw, hh), interpolation=cv2.INTER_AREA)[..., None] / 255.0
    Image.fromarray((gs * as_ + base * (1 - as_)).astype(np.uint8)).save('/tmp/%s_ground_preview.png' % MAP)
    print('overlay chunks', len(chunks), 'dirt %.2f mud %.3f puddles %.4f' % (dirt.mean(), mud.mean(), puddle.mean()))


if __name__ == '__main__':
    main()
