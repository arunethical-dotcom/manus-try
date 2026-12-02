#!/usr/bin/env python3
"""Full-resolution painted detail over the whole ground (called by build_ground.py just before the chunks are saved).

Look: the user's references (painterly top-down JRPG). Every detail is drawn 1 world px = 1 detail px.
Layers, each placed by rules, never tiled:
  1 light and shade: broad sunlit / shaded areas in ten warm greens (palette sampled from the references), soft
    irregular seams; bare earth (sand tones) where the base ground is worn (gate, doors)
  2 fine grass strokes everywhere          3 scalloped lush clumps (lit tops, shaded undersides), in drifts
  4 blade tufts, thicker where light meets shade
  5 flower drifts (daisy, buttercup, poppy, cornflower, pink), clustered, with stems
  6 pebbles with highlight and shadow, mostly on earth
  7 earth grit, and grass creeping in at the earth's edges
Paving is left exactly as built.

Generated art drops in: transparent PNGs in art/source/ground/decor/<kind>/ (kind = tufts, flowers, clumps,
pebbles; made by tools/decor_v1.py from the user's painted courtyard pack) are placed instead of the drawn-in-code
version (same rules, random pick, random mirror). They are stored at 2x world size.

Seamless: the world is processed in 1024 px tiles with a 96 px margin; every element comes from a random stream
seeded by its 128 px world cell, and the pixel jitter is a hash of world coordinates, so neighbouring tiles agree.
"""
import glob, os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hx = lambda s: np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
G = np.array([hx(c) for c in ('#35602f', '#44702f', '#567f31', '#6a9134', '#7fa338', '#93b53e', '#a7c547', '#bcd352', '#cfe061', '#e0ec7a')])
E = np.array([hx(c) for c in ('#7d5e38', '#94723f', '#ab894c', '#c09f5e', '#d3b673', '#e2cb8f')])
FL = [(hx('#fdf8ea'), hx('#f2d34a')), (hx('#ffd84d'), hx('#e38a20')), (hx('#f2735c'), hx('#ffe08a')),
      (hx('#86b6ff'), hx('#ffffff')), (hx('#f4a8d8'), hx('#ffe08a'))]
T, M, SS, CELL = 1024, 96, 2, 128
# per-cell counts (expected), per 128x128 cell
N_STROKE, N_CLUMP, N_TUFT, N_FLOWER, N_PEBBLE = 128 * 128 / 26, 128 * 128 / 5200, 128 * 128 / 650, 128 * 128 / 2600, 128 * 128 / 2200


def _decor():
    d = {}
    for k in ('tufts', 'flowers', 'clumps', 'pebbles'):
        fs = sorted(glob.glob(os.path.join(ROOT, 'art/source/ground/decor', k, '*.png')))
        if fs:
            d[k] = [np.array(Image.open(f).convert('RGBA')).astype(np.float32) for f in fs]
    return d


def _hash01(x, y, s):
    v = np.sin(x * 12.9898 + y * 78.233 + s * 37.719) * 43758.5453
    return v - np.floor(v)


def detail_world(g8, paved, seed=2026):
    WH, WW = g8.shape[:2]
    base = g8.copy()
    DEC = _decor()
    # global low-res fields (world/4), sliced per tile so tiles agree
    q = 4; qh, qw = WH // q + 2, WW // q + 2
    def field(cell, s):
        r = np.random.RandomState(seed + s); c = max(1, cell // q)
        a = r.rand(qh // c + 4, qw // c + 4).astype(np.float32)
        return cv2.resize(a, (a.shape[1] * c, a.shape[0] * c), interpolation=cv2.INTER_CUBIC)[c:c + qh, c:c + qw]
    F = {'v1': field(220, 1), 'v2': field(90, 2), 'v3': field(36, 5), 'e': field(18, 6), 'j': field(8, 9),
         'cl': field(120, 7), 'td': field(70, 3), 'fd': field(140, 4)}
    # base light/hue at low res (blur once for the whole world, then slice)
    lowb = cv2.resize(base, (qw, qh), interpolation=cv2.INTER_AREA).astype(np.float32)
    lowp = cv2.resize(paved.astype(np.uint8), (qw, qh), interpolation=cv2.INTER_AREA) > 0
    if lowp.any():
        lowb = cv2.inpaint(np.clip(lowb, 0, 255).astype(np.uint8), lowp.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA).astype(np.float32)
    lowb = cv2.GaussianBlur(lowb, (0, 0), 14 / q)
    def sl(a, x0, y0, w, h):
        qx0, qy0 = x0 // q, y0 // q; qx1, qy1 = (x0 + w) // q + 2, (y0 + h) // q + 2
        part = a[max(0, qy0):qy1, max(0, qx0):qx1]
        up = cv2.resize(part, (part.shape[1] * q, part.shape[0] * q), interpolation=cv2.INTER_CUBIC if part.ndim == 2 else cv2.INTER_LINEAR)
        ox, oy = x0 - max(0, qx0) * q, y0 - max(0, qy0) * q
        return up[oy:oy + h, ox:ox + w]
    out = g8
    for ty in range(0, WH, T):
        for tx in range(0, WW, T):
            x0, y0 = max(0, tx - M), max(0, ty - M); x1, y1 = min(WW, tx + T + M), min(WH, ty + T + M)
            W, H = x1 - x0, y1 - y0
            pv = paved[y0:y1, x0:x1]
            sm = sl(lowb, x0, y0, W, H)
            hue = cv2.cvtColor(np.clip(sm, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV_FULL)[..., 0].astype(np.float32) * 360 / 256
            earth = np.clip((52 - hue) / 8, 0, 1)
            V = (sm.mean(-1) - 95) / 110 + (sl(F['v1'], x0, y0, W, H) - 0.5) * 0.30 + (sl(F['v2'], x0, y0, W, H) - 0.5) * 0.14 \
                + (sl(F['v3'], x0, y0, W, H) - 0.5) * 0.06
            V = np.clip(V, 0, 0.999)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            jit = (_hash01(xx, yy, 1) - 0.5) * 0.5 + (sl(F['j'], x0, y0, W, H) - 0.5) * 0.6
            def tone(Vv, n):
                x_ = Vv * (n - 1); i = np.floor(x_); f = x_ - i
                return np.clip(i + (f > 0.5 + jit * 0.5), 0, n - 1).astype(int)
            gi = tone(V, len(G))
            ei = tone(np.clip(V * 0.7 + 0.28 + (sl(F['e'], x0, y0, W, H) - 0.5) * 0.25, 0, 0.999), len(E))
            isE = (earth > (0.5 + jit * 0.35)) & ~pv
            img = np.where(isE[..., None], E[ei], G[gi]).astype(np.float32)
            big = cv2.resize(img, (W * SS, H * SS), interpolation=cv2.INTER_NEAREST)
            occ = pv.copy() | isE
            clD, tdD, fdD = sl(F['cl'], x0, y0, W, H), sl(F['td'], x0, y0, W, H), sl(F['fd'], x0, y0, W, H)
            edge = cv2.dilate((cv2.Laplacian(gi.astype(np.float32), cv2.CV_32F) != 0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0

            def L(x, y): return int(x - x0), int(y - y0)
            def ok(x, y, r=2):
                xi, yi = L(x, y)
                return 0 <= xi < W and 0 <= yi < H and not occ[max(0, yi - r):yi + r + 1, max(0, xi - r):xi + r + 1].any()
            def gt(x, y, d):
                xi, yi = L(x, y); xi, yi = min(W - 1, max(0, xi)), min(H - 1, max(0, yi))
                return G[int(np.clip(gi[yi, xi] + d, 0, len(G) - 1))]
            def line(p0, p1, col, th=1.0):
                cv2.line(big, (int((p0[0] - x0) * SS), int((p0[1] - y0) * SS)), (int((p1[0] - x0) * SS), int((p1[1] - y0) * SS)),
                         tuple(float(c) for c in col), max(1, int(th * SS)), cv2.LINE_AA)
            def ell(cx, cy, a, b, col):
                cv2.ellipse(big, (int((cx - x0) * SS), int((cy - y0) * SS)), (max(1, int(a * SS)), max(1, int(b * SS))), 0, 0, 360,
                            tuple(float(c) for c in col), -1, cv2.LINE_AA)
            def blade(x, y, Ln, ang, bend, b0, b1, th=1.6):
                pts = [(x + np.sin(ang + bend * t) * Ln * t, y - np.cos(ang + bend * t) * Ln * t) for t in np.linspace(0, 1, 5)]
                for k in range(4):
                    line(pts[k], pts[k + 1], b0 * (1 - k / 3) + b1 * (k / 3), th * (1 - k * 0.22))
            def sprite(kind, x, y, r, idx=None):            # decor PNGs are stored at 2x world size (= SS)
                s = DEC[kind][r.randint(len(DEC[kind])) if idx is None else idx]
                if r.rand() < 0.5: s = s[:, ::-1]
                h_, w_ = s.shape[:2]; X, Y = int((x - x0) * SS - w_ / 2), int((y - y0) * SS - h_ + 2)
                xa, ya, xb, yb = max(0, X), max(0, Y), min(W * SS, X + w_), min(H * SS, Y + h_)
                if xb <= xa or yb <= ya: return
                p = s[ya - Y:yb - Y, xa - X:xb - X]; a = p[..., 3:] / 255
                big[ya:yb, xa:xb] = big[ya:yb, xa:xb] * (1 - a) + p[..., :3] * a
            cells = [(cx, cy) for cy in range(y0 // CELL, (y1 - 1) // CELL + 1) for cx in range(x0 // CELL, (x1 - 1) // CELL + 1)]
            def rs(cx, cy, layer): return np.random.RandomState((seed * 31 + cx * 7919 + cy * 104729 + layer * 15485863) % (2**31 - 1))
            def pts(cx, cy, r, n):
                for _ in range(r.poisson(n)):
                    yield cx * CELL + r.uniform(0, CELL), cy * CELL + r.uniform(0, CELL)
            def dens(D, x, y):
                xi, yi = L(x, y); return D[min(H - 1, max(0, yi)), min(W - 1, max(0, xi))]
            # 2 fine strokes
            for cx, cy in cells:
                r = rs(cx, cy, 1)
                for x, y in pts(cx, cy, r, N_STROKE):
                    d = r.choice([-1, 1, 1]); Ln = r.uniform(2.5, 5.5); a = r.uniform(-0.5, 0.5)
                    if ok(x, y, 0): line((x, y), (x + np.sin(a) * Ln, y - np.cos(a) * Ln), gt(x, y, d), 0.9)
            # 3 clumps
            for cx, cy in cells:
                r = rs(cx, cy, 2)
                for x, y in pts(cx, cy, r, N_CLUMP):
                    u = r.rand(); prm = r.rand(40)
                    if u > np.clip((dens(clD, x, y) - 0.45) * 2.5, 0, 1) or not ok(x, y, 14): continue
                    if 'clumps' in DEC: sprite('clumps', x, y, r)
                    else:
                        n = 4 + int(prm[0] * 5)
                        cxs = [x + (prm[1 + i] - 0.5) * 32 for i in range(n)]; cys = [y + (prm[10 + i] - 0.5) * 12 for i in range(n)]
                        rr = [5 + prm[20 + i] * 5 for i in range(n)]
                        for i in range(n): ell(cxs[i], cys[i] + 3, rr[i], rr[i] * 0.75, gt(x, y, -3))
                        for i in range(n): ell(cxs[i], cys[i], rr[i], rr[i] * 0.72, gt(x, y, -1))
                        for i in range(n): ell(cxs[i] - 1, cys[i] - 2, rr[i] * 0.6, rr[i] * 0.38, gt(x, y, 1))
                        for k in range(n * 3):
                            blade(min(cxs) - 4 + r.rand() * (max(cxs) - min(cxs) + 8), min(cys) - 2 + r.rand() * (max(cys) - min(cys) + 6),
                                  r.uniform(4, 8), r.uniform(-0.6, 0.6), r.uniform(-0.4, 0.4), gt(x, y, -2), gt(x, y, 2), 1.3)
                    xi, yi = L(x, y); occ[max(0, yi - 10):yi + 10, max(0, xi - 22):xi + 22] = True
            # 4 tufts
            for cx, cy in cells:
                r = rs(cx, cy, 3)
                for x, y in pts(cx, cy, r, N_TUFT):
                    u = r.rand(); xi, yi = L(x, y)
                    e_ = edge[min(H - 1, max(0, yi)), min(W - 1, max(0, xi))]
                    nb = r.randint(5, 10); prm = r.rand(nb * 5 + 1)
                    if u > np.clip((dens(tdD, x, y) - 0.25) * 1.6, 0, 1) * (1.5 if e_ else 0.6) or not ok(x, y, 5): continue
                    if 'tufts' in DEC: sprite('tufts', x, y, r)
                    else:
                        s = 0.8 + prm[0] * 0.7
                        for k in range(nb):
                            p = prm[1 + k * 5:6 + k * 5]
                            blade(x + (p[0] - 0.5) * 8 * s, y + (p[1] - 0.5) * 2, (6 + p[2] * 7) * s, (p[3] - 0.5) * 1.5, (p[4] - 0.5),
                                  gt(x, y, -3), gt(x, y, 2), 1.7)
                    occ[max(0, yi - 6):yi + 3, max(0, xi - 7):xi + 7] = True
            # 5 flowers
            for cx, cy in cells:
                r = rs(cx, cy, 4)
                for x, y in pts(cx, cy, r, N_FLOWER):
                    u = r.rand(); kind = r.choice(5, p=[.30, .28, .16, .14, .12]); n = r.randint(4, 11); prm = r.rand(n * 4)
                    if u > np.clip((dens(fdD, x, y) - 0.58) * 3.2, 0, 1): continue
                    pet, mid = FL[kind]
                    fidx = r.randint(len(DEC['flowers'])) if 'flowers' in DEC else 0
                    if 'flowers' in DEC: n = 2 + n // 3                       # painted plants are bigger: fewer per drift
                    for k in range(n):
                        fx, fy = x + (prm[k * 4] - 0.5) * 30, y + (prm[k * 4 + 1] - 0.5) * 16
                        if not ok(fx, fy, 1): continue
                        if 'flowers' in DEC: sprite('flowers', fx, fy, r, fidx)
                        else:
                            blade(fx, fy + 4, 4, (prm[k * 4 + 2] - 0.5) * 0.6, 0, gt(fx, fy, -3), gt(fx, fy, -1), 1.1)
                            rr_ = 1.3 + prm[k * 4 + 3] * 0.8
                            for a in np.linspace(0, 2 * np.pi, 5, endpoint=False):
                                ell(fx + np.cos(a) * rr_, fy + np.sin(a) * rr_ * 0.8, 1.0, 1.0, pet)
                            ell(fx, fy, 0.8, 0.8, mid)
                        xi, yi = L(fx, fy); occ[max(0, yi - 2):yi + 3, max(0, xi - 2):xi + 3] = True
            # 6 pebbles
            for cx, cy in cells:
                r = rs(cx, cy, 5)
                for x, y in pts(cx, cy, r, N_PEBBLE):
                    u = r.rand(); a, b = r.uniform(2, 4.5), r.uniform(1.5, 3)
                    xi, yi = L(x, y)
                    if not (0 <= xi < W and 0 <= yi < H) or pv[yi, xi] or (not isE[yi, xi] and u < 0.75): continue
                    if 'pebbles' in DEC: sprite('pebbles', x, y, r); continue
                    ell(x, y + 1.2, a, b, img[yi, xi] * 0.62); ell(x, y, a, b, hx('#cfc3a6')); ell(x - a * 0.3, y - b * 0.35, a * 0.45, b * 0.4, hx('#f1e8d2'))
            # 7 earth edges and grit (hash-chosen pixels, so tiles agree)
            ed = (cv2.dilate(isE.astype(np.uint8), np.ones((15, 15), np.uint8)) & ~cv2.erode(isE.astype(np.uint8), np.ones((9, 9), np.uint8))).astype(bool) & ~pv & ~isE
            ys, xs = np.nonzero(ed & (_hash01(xx, yy, 3) < 1 / 60))
            for y, x in zip(ys, xs):
                X, Y = x + x0, y + y0; h3 = _hash01(X, Y, 4)
                for k in range(3 + int(h3 * 4)):
                    hk = _hash01(X + k, Y, 5)
                    blade(X + (hk - 0.5) * 6, Y, 4 + hk * 5, (h3 - 0.5) * 1.6 + (hk - 0.5), (hk - 0.5) * 0.8, G[3], G[7], 1.4)
            ys, xs = np.nonzero(isE & (_hash01(xx, yy, 6) < 1 / 45))
            for y, x in zip(ys, xs):
                h6 = _hash01(x + x0, y + y0, 7)
                c = E[max(0, ei[y, x] - 2)] if h6 < 0.6 else E[min(len(E) - 1, ei[y, x] + 1)]
                ell(x + x0, y + y0, 0.5 + h6 * 0.7, 0.5 + h6 * 0.7, c)
            res = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
            res = np.where(pv[..., None], base[y0:y1, x0:x1], np.clip(res, 0, 255)).astype(np.uint8)
            cx0, cy0 = tx - x0, ty - y0
            out[ty:min(WH, ty + T), tx:min(WW, tx + T)] = res[cy0:cy0 + min(T, WH - ty), cx0:cx0 + min(T, WW - tx)]
        print('  detail row', ty, flush=True)
    return out
