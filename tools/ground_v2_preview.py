#!/usr/bin/env python3
"""Preview of the new ground (the user's Castle Ground Assets, art/source/ground/castle_ground) on one player screen,
rendered at screen resolution (2 px per world px, as the game is shown on a 1920x1080 screen), so the tiles keep
every pixel: tile scale 0.5 world px per tile px (a 1024 tile covers 512 world px).

Layers: sunlit / shaded meadow (soft noise fields, shade at wall feet and building bases), worn earth before doors,
the existing stone paving, then the user's detail sprites (cut from the sheets, magenta keyed) placed by rules -
edges of paths, building bases and wall feet get tufts, tall grass, plants, flowers and pebbles; open lawn stays
quiet - then a broad warm light / cool shade layer. Buildings, walls and Kael on top.

    python3 tools/ground_v2_preview.py CX CY OUT.png
"""
import glob, json, os, sys
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'art/source/ground/castle_ground')
S = 2                                   # screen px per world px
CX, CY, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
VW, VH = 960, 540
X0, Y0 = CX - VW // 2, CY - VH // 2 - 14
W, H = VW * S, VH * S
TILE_SCALE = 0.5 * S                    # screen px per tile px

def wblur(t, sig):                                       # blur that wraps, so tiles stay seamless
    p = int(sig * 3) + 2
    return cv2.GaussianBlur(np.pad(t, ((p, p), (p, p), (0, 0)), mode='wrap'), (0, 0), sig)[p:-p, p:-p]

def tile(name):
    t = np.array(Image.open(os.path.join(A, 'Ground-Tiles', name)).convert('RGB')).astype(np.float32)
    # the tiles' tone shapes are flat bands with stepped edges: turn them into soft gradients, keep the fine
    # grass marks (small tufts, clover) sharp on top
    fine = t - wblur(t, 2.5)
    # the stepped patch outlines are long edges: keep fine detail only where it is a small mark, not along them
    lo = wblur(t, 16); edge = np.abs(t - lo).mean(-1, keepdims=True)
    mark = np.abs(fine).mean(-1, keepdims=True)
    keep = np.clip((mark - 0.5 * edge) / 4, 0, 1)
    return lo + fine * keep * 1.3

SUN = [tile(f'0{i}-Sunlit-Meadow-{i}.png') for i in (1, 2, 3)]
SHD = [tile(f'0{i + 3}-Shaded-Grass-{i}.png') for i in (1, 2, 3)]
for t in SHD:                                            # deeper, more saturated shade with stronger detail
    m = t.reshape(-1, 3).mean(0)
    t[...] = np.clip(np.array([58, 124, 40], np.float32) + (t - m) * 2.2, 0, 255)
EAR = [tile('07-Worn-Earth-1.png'), tile('08-Worn-Earth-2.png')]
# the user: too much yellow / light green. The sunlit meadow (mean 188,217,89, a lime) is recoloured to a rich mid
# green just lighter than the shaded grass (119,147,70); its own variation is kept (x1.6 so the blotches still read)
SUN_TARGET = np.array([112, 178, 46], np.float32)        # vivid, saturated sunlit green (user: pale)
for t in SUN:
    m = t.reshape(-1, 3).mean(0)
    t[...] = np.clip(SUN_TARGET + (t - m) * 2.6, 0, 255)

ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
wx, wy = X0 + xs / S, Y0 + ys / S                       # world coords of each screen px

def sample(t, ox=0, oy=0):
    n = t.shape[0]; s = TILE_SCALE
    u = ((wx * S + ox) / s) % n; v = ((wy * S + oy) / s) % n
    return cv2.remap(t, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

def noise(cell, seed):                                  # smooth noise in world coords
    r = np.random.RandomState(seed)
    gx0, gy0 = int(np.floor(X0 / cell)) - 1, int(np.floor(Y0 / cell)) - 1
    gw, gh = int(VW / cell) + 4, int(VH / cell) + 4
    # hash grid so neighbouring screens would agree
    g = np.zeros((gh, gw), np.float32)
    for j in range(gh):
        for i in range(gw):
            v = np.sin((gx0 + i) * 127.1 + (gy0 + j) * 311.7 + seed * 74.7) * 43758.5453
            g[j, i] = v - np.floor(v)
    fx = (wx / cell - gx0).astype(np.float32); fy = (wy / cell - gy0).astype(np.float32)
    return cv2.remap(cv2.resize(g, (gw * 8, gh * 8), interpolation=cv2.INTER_CUBIC), fx * 8, fy * 8, cv2.INTER_LINEAR)

# ---- masks in screen space
L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
def to_s(p): return (np.array(p, np.float64) - [X0, Y0]) * S
pm = np.zeros((H, W), np.uint8)
for p in json.load(open(os.path.join(ROOT, 'data/paths.json'))):
    pts = to_s(p['points']).astype(np.int32)
    cv2.polylines(pm, [pts], False, 1, int(p['width'] * S))
    for e in (pts[0], pts[-1]): cv2.circle(pm, tuple(int(v) for v in e), int(p['width'] * S) // 2, 1, -1)
pm = cv2.morphologyEx(pm, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61 * S + 1, 61 * S + 1))) > 0
bm = np.zeros((H, W), np.uint8)
for b in B.values():
    for poly in b.get('collision', []):
        cv2.fillPoly(bm, [to_s(poly).astype(np.int32)], 1)
wm = np.zeros((H, W), np.uint8)
for c in L['chunks']:
    if not c.get('wall'): continue
    if c['x'] > X0 + VW or c['y'] > Y0 + VH or c['x'] + 1024 < X0 or c['y'] + 1024 < Y0: continue
    a = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))).split()[-1])
    a = cv2.resize((a > 0).astype(np.uint8), (a.shape[1] * S, a.shape[0] * S), interpolation=cv2.INTER_NEAREST)
    x, y = (c['x'] - X0) * S, (c['y'] - Y0) * S
    xa, ya, xb, yb = max(0, x), max(0, y), min(W, x + a.shape[1]), min(H, y + a.shape[0])
    if xb > xa and yb > ya: wm[ya:yb, xa:xb] |= a[ya - y:yb - y, xa - x:xb - x]
def dist(m): return cv2.distanceTransform((~(m > 0)).astype(np.uint8), cv2.DIST_L2, 5) / S   # world px
dP, dB, dW = dist(pm), dist(bm), dist(wm)

# ---- base: sunlit / shaded meadow
shade = 0.62 * np.exp(-dW / 120) + 0.45 * np.exp(-dB / 70) + (noise(420, 3) - 0.5) * 0.9 + (noise(150, 4) - 0.5) * 0.35
k = np.clip((shade - 0.18) / 0.10, 0, 1); k = k * k * (3 - 2 * k)
sun = sample(SUN[0]); shd = sample(SHD[0], 300, 170)
g = sun * (1 - k[..., None]) + shd * k[..., None]
# worn earth before doors / where paths meet buildings
door = np.exp(-dB / 45) * np.exp(-dP / 30)
earth = door + (noise(60, 5) - 0.5) * 0.25
e = np.clip((earth - 0.45 + (noise(14, 6) - 0.5) * 0.18) / 0.03, 0, 1)[..., None] * (~pm)[..., None]
g = g * (1 - e) + sample(EAR[0]) * e
# grass grade: more saturation and contrast (before the paving and sprites go on)
lum = g.mean(-1, keepdims=True); g = lum + (g - lum) * 1.25
g = np.clip((g - 110) * 1.12 + 110, 0, 255)
# grass blades: a dense layer of short blades leaning with the wind. The wind direction is one smooth field that
# drifts slowly across the lawn; each blade adds its own small bend, so the field reads as grass in a breeze.
# Colours come from the ground under each blade (darker root, lighter tip), so it never changes the palette.
wind = (noise(900, 21) - 0.5) * 1.1 + 0.35                          # radians from vertical, mostly leaning right
gust = noise(240, 22)
rb = np.random.RandomState(CX * 7 + CY * 13)
base = g.copy()
n_bl = int(W * H / 34)
bx, by = rb.uniform(0, W, n_bl), rb.uniform(0, H, n_bl)
order = np.argsort(by)                                              # back to front
for i in order:
    x, y = bx[i], by[i]; xi, yi = int(x), int(y)
    if pm[yi, xi] or bm[yi, xi]: continue
    c = base[yi, xi]
    L_ = rb.uniform(5, 11) * S * (0.8 + 0.5 * gust[yi, xi])         # 2.5-6 world px tall
    a0 = wind[yi, xi] + rb.normal(0, 0.22); bend = wind[yi, xi] * 0.6 + rb.normal(0, 0.15)
    root = c * rb.uniform(0.70, 0.82); tip = np.minimum(c * rb.uniform(1.12, 1.30) + 6, 255)
    pts = [(x + np.sin(a0 + bend * t) * L_ * t, y - np.cos(a0 + bend * t) * L_ * t) for t in (0, .34, .67, 1)]
    for k in range(3):
        col = root * (1 - (k + .5) / 3) + tip * ((k + .5) / 3)
        cv2.line(g, (int(pts[k][0] * 4), int(pts[k][1] * 4)), (int(pts[k + 1][0] * 4), int(pts[k + 1][1] * 4)),
                 tuple(float(v) for v in col), max(1, int((2.0 - k * 0.5))), cv2.LINE_AA, shift=2)
del base
# paving: the game's current paving, upscaled
CH = 1024
pave = np.zeros((VH, VW, 3), np.uint8)
for cy in range(Y0 // CH * CH, Y0 + VH, CH):
    for cx in range(X0 // CH * CH, X0 + VW, CH):
        f = os.path.join(ROOT, f'art/game/ground/g_{cx}_{cy}.webp')
        if not os.path.exists(f): continue
        a = np.array(Image.open(f).convert('RGB'))
        xa, ya = max(X0, cx), max(Y0, cy); xb, yb = min(X0 + VW, cx + a.shape[1]), min(Y0 + VH, cy + a.shape[0])
        if xb > xa and yb > ya: pave[ya - Y0:yb - Y0, xa - X0:xb - X0] = a[ya - cy:yb - cy, xa - cx:xb - cx]
pave = cv2.resize(pave, (W, H), interpolation=cv2.INTER_NEAREST).astype(np.float32)
pmask = cv2.GaussianBlur(pm.astype(np.float32), (0, 0), 0.8)[..., None]
g = g * (1 - pmask) + pave * pmask

# ---- detail sprites
def cut(sheet):
    a = np.array(Image.open(os.path.join(A, 'Detail-Sheets', sheet)).convert('RGB')).astype(np.int32)
    key = (np.minimum(a[..., 0], a[..., 2]) - a[..., 1] > 90)
    obj = (~key).astype(np.uint8)
    grp = cv2.dilate(obj, np.ones((61, 61), np.uint8))          # parts of one object (leaves, pebbles) grouped
    n, lab, st, _ = cv2.connectedComponentsWithStats(grp, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        m = (lab[y:y + h, x:x + w] == i) & (obj[y:y + h, x:x + w] > 0)
        if m.sum() < 400: continue
        ys_, xs_ = np.nonzero(m); y0_, x0_ = ys_.min(), xs_.min()
        x, y, w, h = x + x0_, y + y0_, xs_.max() - x0_ + 1, ys_.max() - y0_ + 1
        m = m[y0_:y0_ + h, x0_:x0_ + w]
        rgba = np.zeros((h, w, 4), np.float32); rgba[..., :3] = a[y:y + h, x:x + w]
        sp = np.clip(np.minimum(rgba[..., 0], rgba[..., 2]) - rgba[..., 1], 0, None)       # despill
        rgba[..., 0] -= sp; rgba[..., 2] -= sp
        al = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.6)
        rgba[..., 3] = al * 255
        out.append(rgba)
    out.sort(key=lambda s: 0)
    return out
SPR = {k: cut(f) for k, f in [('tuft', '01-Grass-Tufts.png'), ('tall', '02-Tall-Grass.png'), ('plant', '03-Leafy-Plants.png'),
                              ('flower', '04-Flower-Clusters.png'), ('rock', '05-Pebbles-and-Rocks.png'), ('patch', '06-Ground-Patches.png')]}
WIDTH = {'tuft': 16, 'tall': 34, 'plant': 28, 'flower': 15, 'rock': 11, 'patch': 60}      # world px wide
def resize(s, w_world):
    w = max(2, int(w_world * S)); h = max(2, int(s.shape[0] * w / s.shape[1]))
    pm_ = s.copy(); pm_[..., :3] *= pm_[..., 3:] / 255
    r = cv2.resize(pm_, (w, h), interpolation=cv2.INTER_AREA)
    r[..., :3] /= np.maximum(r[..., 3:] / 255, 1e-3)
    return r
occ = (pm | (bm > 0) | (wm > 0)).copy()
def put(kind, x, y, r, scale=1.0):
    s = SPR[kind][r.randint(len(SPR[kind]))]
    s = resize(s, WIDTH[kind] * scale * r.uniform(0.85, 1.15))
    if r.rand() < 0.5: s = s[:, ::-1]
    h, w = s.shape[:2]; X, Y = int(x - w / 2), int(y - h)
    xa, ya, xb, yb = max(0, X), max(0, Y), min(W, X + w), min(H, Y + h)
    if xb <= xa or yb <= ya: return
    p = s[ya - Y:yb - Y, xa - X:xb - X]; a = p[..., 3:] / 255
    g[ya:yb, xa:xb] = g[ya:yb, xa:xb] * (1 - a) + p[..., :3] * a
r = np.random.RandomState(CX * 31 + CY)
cands = []
for _ in range(int(W * H / 250)):
    x, y = r.randint(W), r.randint(H)
    if occ[y, x]: continue
    edgeP, edgeB, edgeW = dP[y, x], dB[y, x], dW[y, x]
    near = min(edgeP, edgeB * 0.8, edgeW * 0.7)
    cands.append((x, y, near, edgeP, edgeB, edgeW))
KEEP_KINDS = {'rock'}
fl_drift = noise(180, 9)
noise_cl = noise(110, 10)
placed = []
def free(x, y, d): return all((x - a) ** 2 + (y - b) ** 2 > d * d for a, b in placed)
for x, y, near, eP, eB, eW in cands:
    u = r.rand()
    if eB < 22 or eW < 26:                                 # building base / wall foot: lush
        kind = r.choice(['tall', 'plant', 'tuft', 'patch', 'rock'], p=[.32, .22, .26, .1, .1]); p_ = 0.35
    elif eP < 12:                                          # path edge
        kind = r.choice(['tuft', 'flower', 'rock', 'tall'], p=[.5, .2, .2, .1]); p_ = 0.22
    elif fl_drift[y, x] > 0.68:                            # flower drifts in the lawn
        kind = r.choice(['flower', 'tuft'], p=[.7, .3]); p_ = 0.20
    else:                                                  # open lawn: quiet
        kind = r.choice(['tuft', 'rock', 'patch', 'tall'], p=[.7, .1, .1, .1]); p_ = 0.05 * max(0, noise_cl[y, x] - 0.55) * 4
    if u > p_ or not free(x, y, {'patch': 70, 'tall': 34, 'plant': 34}.get(kind, 18) * S * 0.6): continue
    if kind not in KEEP_KINDS: continue                 # the user: no flowers, no bushes / grass sprites
    placed.append((x, y)); put(kind, x, y, r)
# ---- light: broad warm sun pools, cool soft shade
lit = noise(700, 11) * 0.7 + noise(260, 12) * 0.3
lit = np.clip((lit - 0.3) / 0.4, 0, 1)[..., None]
g = g * (np.array([0.86, 0.92, 0.96]) * (1 - lit) + np.array([1.06, 1.05, 0.94]) * lit)   # sun pools / soft shade
# ---- buildings, walls, Kael
img = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert('RGBA')
def safe(p, x, y, size):
    if x + size[0] < X0 or y + size[1] < Y0 or x > X0 + VW or y > Y0 + VH: return
    i = Image.open(os.path.join(ROOT, p)).convert('RGBA').resize((size[0] * S, size[1] * S), Image.LANCZOS)
    t = Image.new('RGBA', img.size, (0, 0, 0, 0)); t.paste(i, ((x - X0) * S, (y - Y0) * S)); img.alpha_composite(t)
for c in L['chunks']:
    if c.get('wall'):
        p = 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y'])
        safe(p, c['x'], c['y'], Image.open(os.path.join(ROOT, p)).size)
for b in sorted(B.values(), key=lambda b: b['pos'][1] + b['size'][1]):
    safe(b['image'].replace('res://', ''), *b['pos'], b['size'])
if os.environ.get('NO_KAEL') != '1':
  k = Image.open(os.path.join(ROOT, 'art/game/kael3/idle.png')).convert('RGBA').crop((0, 0, 64, 64)).resize((128, 128), Image.NEAREST)
  img.alpha_composite(k, (W // 2 - 64, H // 2 - 64 + 14 * S - 40))
img.convert('RGB').save(OUT)
print('placed', len(placed))
