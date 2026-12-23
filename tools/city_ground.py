#!/usr/bin/env python3
"""The city's ground (data/city.json from tools/city_join.py): the same look as tools/anvil_row_ground.py - the keep's
green field underneath, the painted dirt / mud / cobbles / flagstones on top - but painted in windows, so a map of
18744 x 16394 px fits in memory. Every random field is a function of the world position (hashed value noise, per-pixel
hashes), so neighbouring windows agree and no seam shows; each window is painted with a 384 px margin and only its
core is kept.

    python3 tools/city_ground.py maps            # the green field's colour / control maps (small, whole map)
    python3 tools/city_ground.py tiles 0 2       # windows 0, 2, 4, ... (run 'tiles 1 2' alongside on a 2nd core);
                                                 # only those with a chunk listed in /tmp/city_dirty.json, if it is there
    python3 tools/city_ground.py tiles 0 1 x0,y0,x1,y1     # only the windows that touch this rectangle
    python3 tools/city_ground.py finish          # list the chunks in data/city.json, write a preview
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anvil_row_ground as AG                       # stones, user tiles, colours, stamp

ROOT = AG.ROOT
OUTD = os.path.join(ROOT, 'art/game/city/ground')
CH, Q = 1024, 8
CORE, MARGIN = 2048, 384
hexc, smooth, dist_in, dist_out, stamp = AG.hexc, AG.smooth, AG.dist_in, AG.dist_out, AG.stamp


# ------------------------------------------------------------------ fields that depend only on the world position
def hash01(ix, iy, seed):
    h = (ix.astype(np.uint32) * np.uint32(374761393) + iy.astype(np.uint32) * np.uint32(668265263)
         + np.uint32(seed * 2654435761 % 4294967296))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = h ^ (h >> np.uint32(16))
    return (h & np.uint32(0xFFFFFF)).astype(np.float32) / np.float32(16777216.0)


def lattice(y0, x0, h, w, cell, seed):
    """value noise with lattice spacing `cell`, cubic between lattice points, for the window"""
    lx0, ly0 = x0 // cell - 2, y0 // cell - 2
    nx, ny = (x0 + w) // cell + 3 - lx0, (y0 + h) // cell + 3 - ly0
    iy, ix = np.meshgrid(np.arange(ly0, ly0 + ny), np.arange(lx0, lx0 + nx), indexing='ij')
    G = hash01(ix + 100000, iy + 100000, seed)
    if cell == 1:
        big = G
    else:
        big = cv2.resize(G, (nx * cell, ny * cell), interpolation=cv2.INTER_CUBIC)
    oy, ox = y0 - ly0 * cell, x0 - lx0 * cell
    return big[oy:oy + h, ox:ox + w]


_STRETCH = {}


def noise(y0, x0, h, w, scale, oct=4, seed=0):
    def raw(y0, x0, h, w):
        out = np.zeros((h, w), np.float32); amp, tot = 1.0, 0.0
        for o in range(oct):
            s = max(1, int(scale / 2 ** o))
            out += amp * lattice(y0, x0, h, w, s, seed * 131 + o); tot += amp; amp *= 0.5
        return out / tot
    key = (scale, oct, seed)
    if key not in _STRETCH:                         # the old per-map min/max stretch, fixed once from a sample
        smp = raw(0, 0, 1536, 1536); _STRETCH[key] = (float(np.percentile(smp, 0.05)), float(np.percentile(smp, 99.95)))
    lo, hi = _STRETCH[key]
    return np.clip((raw(y0, x0, h, w) - lo) / (hi - lo + 1e-6), 0, 1)


def warped(y0, x0, h, w, scale, seed, amp):
    if amp <= 0: return noise(y0, x0, h, w, scale, 3, seed)
    m = int(amp / 2) + 3
    n = noise(y0 - m, x0 - m, h + 2 * m, w + 2 * m, scale, 3, seed)
    wx = (noise(y0, x0, h, w, scale * 2, 2, seed + 40) - 0.5) * amp
    wy = (noise(y0, x0, h, w, scale * 2, 2, seed + 41) - 0.5) * amp
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(n, gx + m + wx, gy + m + wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def rand(y0, x0, h, w, seed):
    iy, ix = np.meshgrid(np.arange(y0, y0 + h), np.arange(x0, x0 + w), indexing='ij')
    return hash01(ix + 7, iy + 7, seed)


# ------------------------------------------------------------------ one window
def paint(D, M, y0, x0, h, w):
    """paint the window (y0, x0, h, w) of the overlay; returns RGB uint8, alpha uint8"""
    H, W = h, w
    ny, nx = y0 - NO[1], x0 - NO[0]                         # the random fields' own origin: where the old city's corner is
    road = M['road'][max(0, y0):y0 + h, max(0, x0):x0 + w]
    road = np.pad(road, ((max(0, -y0), h - road.shape[0] - max(0, -y0)), (max(0, -x0), w - road.shape[1] - max(0, -x0))))
    road = road.astype(np.uint8)
    T = lambda pts: (np.array(pts, float) - [x0, y0]).round().astype(np.int32)
    bm = np.zeros((H, W), np.uint8); front = np.zeros((H, W), np.float32); smith = np.zeros((H, W), np.float32)
    for b in D['buildings']:
        if b.get('prop'): continue                            # trees and the like stand in the grass
        bx0, by0, bx1, by1 = b['x'], b['y'] - b['fd'], b['x'] + b['fw'], b['y']
        if bx1 < x0 - 200 or bx0 > x0 + w + 200 or by1 < y0 - 200 or by0 > y0 + h + 200: continue
        X0, Y0 = int(bx0 - x0), int(by0 - y0); X1, Y1 = int(bx1 - x0), int(by1 - y0)
        if 'parts' not in b: cv2.rectangle(bm, (X0, Y0), (X1, Y1), 1, -1)       # (the tanning pits are a yard, not a house)
        d = b['dir']; fx, fy = (X0 + X1) / 2, (Y0 + Y1) / 2; ax, ay = (X1 - X0) * 0.42, 34
        if d == 'S': c = (fx, Y1 + 18)
        elif d == 'N': c = (fx, Y0 - 18)
        elif d == 'E': c, ax, ay = (X1 + 22, fy), 30, (Y1 - Y0) * 0.42
        else: c, ax, ay = (X0 - 22, fy), 30, (Y1 - Y0) * 0.42
        cv2.ellipse(front, (int(c[0]), int(c[1])), (int(ax), int(ay)), 0, 0, 360, 1.0, -1)
        if b['type'] in ('smithy', 'kael_smithy', 'coal') or 'smithy' in b['sprite']:
            cv2.ellipse(smith, (int(c[0]), int(c[1])), (int(ax * 1.1), int(ay * 1.6)), 0, 0, 360, 1.0, -1)
    plot = np.zeros((H, W), np.uint8)
    k = D.get('kael_plot')
    if k: cv2.rectangle(plot, (int(k['x'] - x0), int(k['y'] - k['d'] - y0)), (int(k['x'] + k['w'] - x0), int(k['y'] - y0)), 1, -1)
    square = np.zeros((H, W), np.uint8)
    for q in D.get('squares', []): cv2.rectangle(square, (int(q[0] - x0), int(q[1] - y0)), (int(q[2] - x0), int(q[3] - y0)), 1, -1)
    front = np.clip(cv2.GaussianBlur(front, (0, 0), 22) / 0.9, 0, 1); smith = cv2.GaussianBlur(smith, (0, 0), 10)
    cob = np.zeros((H, W), np.uint8)
    for s in D['streets']:
        if s['name'] in D['cobbled']:
            p = np.array(s['pts'], float)
            p = np.concatenate([[p[0] - [60, 0, 0]], p, [p[-1] + [60, 0, 0]]])       # on across the crossings
            poly = np.concatenate([np.stack([p[:, 0], p[:, 1] - 6], 1), np.stack([p[:, 0], p[:, 2] + 6], 1)[::-1]])
            if s['kind'] == 'ns': poly = poly[:, ::-1]
            cv2.fillPoly(cob, [T(poly)], 1)
    for q, wd in D.get('cobble_lines', []): cv2.polylines(cob, [T(q)], False, 1, int(wd))
    cob &= road; lane = road & (1 - cob)
    road = np.clip(road + square, 0, 1).astype(np.uint8)
    dR, dB = dist_out(road), dist_out(bm)
    N = lambda scale, oct, seed: noise(ny, nx, h, w, scale, oct, seed)
    WP = lambda scale, seed, amp: warped(ny, nx, h, w, scale, seed, amp)
    R = lambda seed: rand(ny, nx, h, w, seed)

    # 1. dirt, mud
    rag = N(6, 2, 11)
    near_b = cv2.GaussianBlur(np.exp(-dB / 60), (0, 0), 30)
    trod = np.clip(np.maximum.reduce([np.exp(-dR / 110), near_b * 1.05, front * 1.1,
                                      cv2.GaussianBlur(plot.astype(np.float32), (0, 0), 20) * 1.2]), 0, 1)
    yard = np.zeros((H, W), np.uint8)                      # work yards (Tanners' Reach): trodden bare all over
    for q in D.get('yards', []): cv2.fillPoly(yard, [T(q)], 1)
    if yard.any():
        yard = cv2.GaussianBlur(yard.astype(np.float32), (0, 0), 26); trod = np.maximum(trod, yard * 0.74)
    ten = np.zeros((H, W), np.float32)                     # tended quarters (High Terrace, the noble north): less bare earth, no mud
    for ax0, ay0, ax1, ay1, tv in D.get('tended_areas', []):
        ex = np.maximum(0, np.maximum(ax0 - np.arange(x0, x0 + w), np.arange(x0, x0 + w) - ax1)); ey = np.maximum(0, np.maximum(ay0 - np.arange(y0, y0 + h), np.arange(y0, y0 + h) - ay1))
        ten = np.maximum(ten, tv * np.clip(1 - np.hypot(ex[None, :], ey[:, None]) / 320, 0, 1).astype(np.float32))
    lawn = np.zeros((H, W), np.uint8)
    for q in D.get('lawns', []): cv2.fillPoly(lawn, [T(q)], 1)
    dirt_f = trod * (0.95 - 0.28 * ten) + (WP(260, 12, 220) - 0.5) * 0.55 + (rag - 0.5) * 0.18
    if lawn.any(): dirt_f -= cv2.GaussianBlur(lawn.astype(np.float32), (0, 0), 14) * 0.62
    dirt = (dirt_f > 0.42) | (plot > 0) | ((dR < 26 - 22 * lawn) & (dR < 26 - 28 * ten * rag))
    dirt = cv2.morphologyEx(dirt.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    wet_near = np.clip(np.exp(-np.abs(dR - 22) / 40) * 0.6 + front * 0.7, 0, 1) * (road == 0)
    blobs = WP(70, 14, 60) * 0.7 + WP(24, 15, 18) * 0.3
    mud = dirt & (blobs * (0.35 + 0.65 * wet_near) > 0.47 + 0.4 * ten) & (plot == 0) & (bm == 0)
    mud = cv2.morphologyEx(mud.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
    mud = cv2.morphologyEx(mud.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
    mud = cv2.GaussianBlur(mud.astype(np.float32), (0, 0), 2.5) > 0.5
    dM = dist_in(mud)
    dust = dirt & ~mud & (trod > 0.86) & (WP(60, 17, 50) > 0.45)
    dust = cv2.morphologyEx(dust.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0

    # 2. dirt colours on the user's earth / dust tiles
    sel = WP(600, 18, 500)
    tat = lambda t, ys, xs: t[(ys + ny) % t.shape[0], (xs + nx) % t.shape[1]]

    def earth_at(ys, xs):
        sv = sel[ys, xs]; e = np.zeros((len(ys), 3), np.float32)
        for i, t in enumerate(T_EARTH): e += tat(t, ys, xs) * np.clip(1 - np.abs(sv * 2 - i), 0, 1)[:, None]
        return e
    STEPS = np.stack([hexc(c) for c in ('#6C5840', '#7A6548', '#8A7151', '#9A7F5C', '#AA9068', '#B9A076')])
    v = smooth(WP(220, 19, 200), 0.15, 0.85) * 0.45 + smooth(WP(46, 25, 36), 0.2, 0.8) * 0.2 \
        + cv2.GaussianBlur(dust.astype(np.float32), (0, 0), 10) * 0.45 + trod * 0.12
    v += (N(4, 2, 27) - 0.5) * 0.10
    lv = np.clip((v * (len(STEPS) - 0.01) / 1.05).astype(np.int32), 0, len(STEPS) - 1); del v
    g = STEPS[lv]
    ys, xs = np.nonzero(dirt | (lane > 0))
    if len(ys):
        sv = sel[ys, xs][:, None]
        Ud = tat(T_DUST[0], ys, xs) * (1 - sv) + tat(T_DUST[1], ys, xs) * sv
        g[ys, xs] += np.where((lv[ys, xs] >= 4)[:, None], Ud * 1.8, earth_at(ys, xs) * 2.0); del Ud, sv
    gr = cv2.GaussianBlur(R(1), (0, 0), 0.7)
    g[gr > 0.56] *= 1.06; g[gr < 0.44] *= 0.93; del gr
    g[R(2) < 0.012] *= 0.82
    g[lv > np.roll(lv, -1, 0)] *= 0.9
    soot = np.clip(smith * smooth(WP(30, 22, 26), 0.3, 0.7), 0, 1)
    sm_ = soot > 0.01
    g[sm_] = g[sm_] * (1 - soot[sm_, None] * 0.55) + hexc('#4E4740') * soot[sm_, None] * 0.55
    MSTEPS = np.stack([hexc(c) for c in ('#66513B', '#584530', '#4A3A2A')])
    my, mx = np.nonzero(mud)
    if len(my):
        ml = np.clip(((dM[my, mx] + (R(3)[my, mx] - 0.5) * 3) / 5).astype(np.int32), 0, 2)
        g[my, mx] = MSTEPS[ml] + earth_at(my, mx) * 0.4
    g[mud & (dM < 1.6)] *= 0.80
    dMo = dist_out(mud); g[(dMo > 0) & (dMo < 2.5) & dirt] *= 1.14; del dMo
    g[mud & (dM > 3) & (N(6, 2, 26) > 0.74)] *= 1.16
    pick = lambda prob, seed: np.nonzero(R(seed) < prob)
    ys2, xs2 = pick(np.where(mud & (dM > 3), 0.0025, 0), 4)
    stamp(g, mud, ys2, xs2, [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 3, 0), (1, 3, 0), (2, 3, 0), (-1, 3, 0)], np.array([hexc('#3A2C20')]))

    # 3. small marks
    stone_c = np.array([hexc('#B7AC98'), hexc('#8F8472'), hexc('#6A5E4E'), hexc('#CFC6B4')])
    dry = dirt & ~mud
    ys, xs = pick(np.where(dry, 0.003 + 0.005 * trod, 0), 5)
    stamp(g, dry, ys, xs, [(0, 0, 3), (0, 1, 0), (1, 0, 1), (1, 1, 1), (2, 0, 2), (2, 1, 2)], stone_c)
    ys, xs = pick(np.where(dry, 0.006, 0), 6); stamp(g, dry, ys, xs, [(0, 0, 0), (1, 0, 2)], stone_c)
    ys, xs = pick(np.where(dry & (trod < 0.6), 0.0025, 0), 7)
    stamp(g, dry, ys, xs, [(0, 0, 0), (-1, 0, 1), (-1, 1, 0)], np.array([hexc('#5E7E34'), hexc('#7C9C44')]))
    ys, xs = pick(np.where(dry, 0.0008, 0), 8)
    stamp(g, dry, ys, xs, [(0, 0, 3), (0, 1, 0), (0, 2, 0), (1, -1, 1), (1, 0, 0), (1, 1, 0), (1, 2, 1), (2, 0, 2), (2, 1, 2)], stone_c)
    ys, xs = pick(np.where(dry & ~dust, 0.0025, 0), 9)
    stamp(g, dry, ys, xs, [(0, 0, 1), (0, 1, 1), (1, 0, 0), (1, 1, 0), (1, 2, 0)], np.array([hexc('#6A5640'), hexc('#9C845E')]))
    ys, xs = pick(np.where(dry, soot * 0.03, 0), 10); stamp(g, dry, ys, xs, [(0, 0, 0)], np.array([hexc('#2A2624')]))
    for y, x in zip(*np.nonzero((R(11) < 0.00012) & dust)):                       # hairline cracks
        rr = np.random.default_rng(abs(int(y + ny) * 100003 + int(x + nx))); a = rr.uniform(0, np.pi)
        for _ in range(int(rr.integers(5, 16))):
            a += rr.uniform(-0.6, 0.6); x += int(round(np.cos(a))); y += int(round(np.sin(a)))
            if 0 <= y < H and 0 <= x < W and dust[y, x]: g[y, x] *= 0.68
    ys, xs = pick(np.where(mud & (dM > 3), 0.004, 0), 12); stamp(g, mud, ys, xs, [(0, 0, 0), (0, 1, 0)], np.array([hexc('#8C7A62')]))

    # 4. streets and squares
    big, small = cob, lane
    main = (cob | lane) & (1 - square) if D.get('earth_roads') else np.zeros_like(cob)      # every road is trodden earth, no paving (the user)
    if D.get('earth_roads'): cob = np.zeros_like(cob); lane = np.zeros_like(lane)
    whole = main if main.any() else lane
    ly, lx = np.nonzero(lane)
    if len(ly):
        g[ly, lx] = hexc('#A08A66') * (0.86 + 0.2 * N(26, 3, 30)[ly, lx, None]) + earth_at(ly, lx) * 0.8
        dl = dist_in(whole); wl = cv2.dilate(dl, np.ones((61, 61), np.uint8)); rd = np.abs(dl - wl * 0.42); del wl
        g[(rd < 1.3) & (lane > 0)] *= 0.72; g[(rd >= 1.3) & (rd < 2.4) & (lane > 0)] *= 1.08; del rd, dl
        ys2, xs2 = pick(np.where(lane > 0, 0.02, 0), 13); stamp(g, lane > 0, ys2, xs2, [(0, 0, 0), (0, 1, 1)], stone_c)
    my, mx = np.nonzero(main)
    if len(my):
        dl = dist_in(whole); half = cv2.GaussianBlur(cv2.dilate(dl, np.ones((121, 121), np.uint8)), (0, 0), 12)
        on = (main > 0) & (dl > 1.5 + 13 * N(9, 2, 37) * N(60, 2, 38) * 1.6)      # a ragged edge, trodden out into the dirt
        my, mx = np.nonzero(on)
        damp = smooth(WP(150, 32, 130), 0.48, 0.74)[my, mx] * np.clip(dl[my, mx] / 18, 0, 1)
        base = hexc('#98825E') * (0.84 + 0.22 * N(30, 3, 33)[my, mx, None])
        base = base * (1 - damp[:, None] * 0.66) + hexc('#6A543A') * damp[:, None] * 0.66
        # wheel tracks: wide, shallow and soft, wandering, deeper where it is damp, lost at the crossings
        cross = np.ones((H, W), np.float32)
        if big.any() and small.any(): cross = np.where(big > 0, np.clip(dist_out(small) / 70 - 0.25, 0, 1), np.clip(dist_out(big) / 40, 0, 1))
        cross = cross[my, mx]
        rut = np.zeros(len(my), np.float32); lip = np.zeros(len(my), np.float32)
        for i_, k_ in enumerate((0.30, 0.52, 0.86)):
            r_ = (dl + (N(110, 3, 41 + i_) - 0.5) * np.where(big > 0, 22, 9) - half * k_)[my, mx]; f_ = smooth(N(80, 2, 51 + i_), 0.30, 0.62)[my, mx]
            if i_ != 1: f_ = f_ * (big[my, mx] > 0)                               # a lane has one pair of tracks, a big road several
            else: f_ = np.where(big[my, mx] > 0, f_, 0.35 + 0.65 * f_)
            rut = np.maximum(rut, np.exp(-(r_ / 3.2) ** 2) * f_); lip = np.maximum(lip, np.exp(-((np.abs(r_) - 6.5) / 2.2) ** 2) * f_)
        rut *= cross; lip *= cross
        base *= (1 - rut * (0.20 + 0.10 * damp))[:, None] * (1 + 0.07 * lip * (1 - rut))[:, None]
        g[my, mx] = base + earth_at(my, mx) * 1.5
        g[on & (R(38) < 0.02)] *= 0.86
        ys2, xs2 = pick(np.where(on, 0.012, 0), 13); stamp(g, on, ys2, xs2, [(0, 0, 0), (0, 1, 1)], stone_c)
        edge = np.where(on & (dl < 16), 0.012, np.where(on, 0.0012, 0))           # stones kicked to the sides
        ys2, xs2 = pick(edge, 35); stamp(g, on, ys2, xs2, [(0, 0, 3), (0, 1, 0), (0, 2, 0), (1, -1, 1), (1, 0, 0), (1, 1, 0), (1, 2, 1), (2, 0, 2), (2, 1, 2)], stone_c)
        ys2, xs2 = pick(np.where(on & (dl < 8), 0.006, 0), 36)                    # and grass at the very edge
        stamp(g, on, ys2, xs2, [(0, 0, 0), (-1, 0, 1), (-1, 1, 0), (-2, 0, 1)], np.array([hexc('#5E7E34'), hexc('#7C9C44')]))
    cy_, cx_ = np.nonzero(cob)
    if len(cy_):
        dcv = dist_in(cob)[cy_, cx_]
        val = np.where((dcv < 10)[:, None], tat(FT, cy_, cx_), tat(CT, cy_, cx_))
        dirty = (np.clip(1 - dcv / 30, 0, 1) * 0.35)[:, None]
        g[cy_, cx_] = val * (1 - dirty) + hexc('#7C6648') * dirty
    qy, qx = np.nonzero(square)
    if len(qy):
        dq = dist_in(square)[qy, qx]
        g[qy, qx] = np.where((dq < 12)[:, None], tat(FT, qy, qx), tat(FQ, qy, qx))

    # 5. alpha, grass tufts across the dirt's edge
    cover = dirt | (road > 0)
    alpha = cover.astype(np.float32)
    soft_edge = cover & (dist_in(cover) < 2.2) & (road == 0)
    grass_c = np.array([hexc('#6E9A3C'), hexc('#88B04A'), hexc('#557A30')])
    ys, xs = np.nonzero(soft_edge & (R(14) < 0.10))
    for dy, dx, ci in [(-1, 0, 0), (-2, 0, 1), (-3, 1, 1), (-1, -1, 2), (-2, -2, 0), (0, 1, 2), (-1, 2, 0)]:
        y, x = ys + dy, xs + dx; ok = (y >= 0) & (y < H) & (x >= 0) & (x < W); y, x = y[ok], x[ok]
        keep = road[y, x] == 0; g[y[keep], x[keep]] = grass_c[ci]; alpha[y[keep], x[keep]] = 1.0
    notch = soft_edge & (R(15) < 0.18) & (plot == 0)
    alpha[cv2.dilate(notch.astype(np.uint8), np.ones((2, 2), np.uint8)) > 0] = 0
    return np.clip(g, 0, 255).astype(np.uint8), (np.clip(alpha, 0, 1) * 255).astype(np.uint8)


def windows(W, H):
    return [(ty, tx) for ty in range(0, H, CORE) for tx in range(0, W, CORE)]


def main():
    mode = sys.argv[1]
    global NO
    D = json.load(open(os.path.join(ROOT, 'data/city.json'))); W, H = D['size']; NO = D.get('noise_origin', [0, 0])
    os.makedirs(OUTD, exist_ok=True)
    if mode == 'maps':                                   # the green field (as anvil_row_ground section 7)
        qw, qh = (W + Q - 1) // Q, (H + Q - 1) // Q
        nq = lambda cell, seed, amp: AG.warped(qh, qw, max(2, cell // Q), seed, amp / Q)
        golden = smooth(nq(2000, 3, 2000) * 0.6 + nq(700, 4, 600) * 0.4, 0.40, 0.64) * 0.6
        deepg = smooth(nq(1400, 7, 1400) * 0.7 + nq(500, 8, 400) * 0.3, 0.60, 0.88) * 0.55
        moss = smooth(nq(240, 9, 220), 0.72, 0.80) * 0.35
        light = smooth(nq(2200, 61, 2400) * 0.5 + nq(700, 62, 650) * 0.3 + nq(240, 63, 200) * 0.2, 0.32, 0.68)
        MEADOW, SUNNY, SHADE, DRY = hexc('#8DAA48'), hexc('#A8C25C'), hexc('#6C8E40'), hexc('#A6AC56')
        col = MEADOW * (1 - np.abs(light - 0.5)[..., None] * 2) + np.where((light > 0.5)[..., None], SUNNY, SHADE) * (np.abs(light - 0.5)[..., None] * 2)
        lerp = lambda a, b, t: a * (1 - t[..., None]) + b * t[..., None]
        col = lerp(lerp(lerp(col, DRY, smooth(golden, 0.3, 0.7) * 0.6), hexc('#5C8A38'), deepg * 0.6), hexc('#7C8A40'), moss * 0.6)
        col = cv2.GaussianBlur(col, (0, 0), 1.1)
        to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
        cmap = np.dstack([np.clip(col, 0, 255).astype(np.uint8), to8(smooth(nq(1300, 71, 0), 0, 1))])
        ctrl = np.dstack([to8(golden), to8(deepg), to8(moss), to8(np.zeros_like(golden))])
        if 'castle_at' in D:                             # the castle's own ground, texel for texel, blended out over 720 px round it
            kx, ky = D['castle_at'][0] // Q, D['castle_at'][1] // Q; B_ = 90
            G3 = lambda n: np.asarray(Image.open(os.path.join(ROOT, 'art/game/ground3/%s.png' % n)).convert('RGBA')); kc, ka = G3('colour'), G3('ctrl_a'); kh, kw = kc.shape[:2]
            ex = np.maximum(0, np.maximum(kx - np.arange(qw), np.arange(qw) - (kx + kw - 1))); ey = np.maximum(0, np.maximum(ky - np.arange(qh), np.arange(qh) - (ky + kh - 1)))
            wt = np.clip(1 - np.hypot(ex[None, :], ey[:, None]) / B_, 0, 1); wt = (wt * wt * (3 - 2 * wt))[..., None]
            def paste(big, small):
                full = np.zeros_like(big); e = cv2.copyMakeBorder(small, B_, B_, B_, B_, cv2.BORDER_REFLECT_101)
                y0, x0 = ky - B_, kx - B_; ys, xs = slice(max(0, y0), min(qh, y0 + e.shape[0])), slice(max(0, x0), min(qw, x0 + e.shape[1]))
                full[ys, xs] = e[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
                return (big * (1 - wt) + full * wt + 0.5).astype(np.uint8)
            cmap, ctrl = paste(cmap, kc), paste(ctrl, ka)
        Image.fromarray(cmap, 'RGBA').save(os.path.join(OUTD, 'colour.png')); Image.fromarray(ctrl, 'RGBA').save(os.path.join(OUTD, 'ctrl_a.png'))
        print('maps', qw, qh)
    elif mode == 'tiles':
        k, n = int(sys.argv[2]), int(sys.argv[3])
        only = list(map(int, sys.argv[4].split(','))) if len(sys.argv) > 4 else None
        M = {'road': np.load('/tmp/city_road.npy', mmap_mode='r')}
        dirty = {tuple(c) for c in json.load(open('/tmp/city_dirty.json'))} if os.path.exists('/tmp/city_dirty.json') else None
        wins = [w for w in windows(W, H) if only is None or (w[1] < only[2] and w[1] + CORE > only[0] and w[0] < only[3] and w[0] + CORE > only[1])]
        if dirty is not None and not only: wins = [w for w in wins if any((w[1] + a, w[0] + b) in dirty for a in (0, CH) for b in (0, CH))]
        for i, (ty, tx) in enumerate(wins):
            if i % n != k: continue
            g, a = paint(D, M, ty - MARGIN, tx - MARGIN, CORE + 2 * MARGIN, CORE + 2 * MARGIN)
            g, a = g[MARGIN:MARGIN + CORE, MARGIN:MARGIN + CORE], a[MARGIN:MARGIN + CORE, MARGIN:MARGIN + CORE]
            for cy in range(0, CORE, CH):
                for cx in range(0, CORE, CH):
                    X, Y = tx + cx, ty + cy
                    if X >= W or Y >= H: continue
                    aa = a[cy:cy + CH, cx:cx + CH][:H - Y, :W - X]
                    f = os.path.join(OUTD, 'o_%d_%d.webp' % (X, Y))
                    if aa.max() == 0:
                        if os.path.exists(f): os.remove(f)
                        continue
                    Image.fromarray(np.dstack([g[cy:cy + CH, cx:cx + CH][:H - Y, :W - X], aa]), 'RGBA').save(f, quality=94, method=3)
            print('window', i, ty, tx, flush=True)
    elif mode == 'finish':
        chunks = sorted([list(map(int, f[2:-5].split('_'))) for f in os.listdir(OUTD) if f.startswith('o_') and f.endswith('.webp')], key=lambda c: (c[1], c[0]))
        D['ground'] = dict(q=Q, chunk=CH, overlay=chunks)
        json.dump(D, open(os.path.join(ROOT, 'data/city.json'), 'w'), indent=1)
        col = np.asarray(Image.open(os.path.join(OUTD, 'colour.png')).convert('RGB')).astype(np.float32)
        s = 8; pv = cv2.resize(col, (W // s, H // s))
        for X, Y in chunks:
            im = np.asarray(Image.open(os.path.join(OUTD, 'o_%d_%d.webp' % (X, Y))).convert('RGBA')).astype(np.float32)
            sm = cv2.resize(im, (max(1, im.shape[1] // s), max(1, im.shape[0] // s)), interpolation=cv2.INTER_AREA)
            y, x = Y // s, X // s; hh, ww = min(sm.shape[0], pv.shape[0] - y), min(sm.shape[1], pv.shape[1] - x)
            al = sm[:hh, :ww, 3:4] / 255
            pv[y:y + hh, x:x + ww] = sm[:hh, :ww, :3] * al + pv[y:y + hh, x:x + ww] * (1 - al)
        Image.fromarray(pv.astype(np.uint8)).save('/tmp/city_ground_preview.png')
        print('chunks', len(chunks))


NO = [0, 0]
T_EARTH = [AG.user_tile(n) for n in ('A12-worn-earth-1', 'A13-worn-earth-2', 'A14-worn-earth-3')]
T_DUST = [AG.user_tile(n) for n in ('A15-path-dust-1', 'A16-path-dust-2')]
CT = AG.stones(512, 10, 7, 0.25, 3, [[150, 140, 124], [138, 130, 118], [160, 150, 132], [128, 122, 112], [146, 132, 112]], [84, 76, 66])
FT = AG.stones(512, 18, 13, 0.2, 5, [[168, 158, 140], [156, 146, 128], [176, 166, 148]], [92, 84, 72], 0.1, 3.5)
FQ = AG.stones(512, 16, 11, 0.2, 9, [[176, 166, 146], [166, 156, 138], [184, 174, 154], [158, 150, 134]], [100, 92, 80], 0.08, 3.0)

if __name__ == '__main__':
    main()
