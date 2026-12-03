#!/usr/bin/env python3
"""Whole-map overview of the new ground, rendered as ONE piece (no per-screen seams) at half world scale.

Distribution after the user's note ("so random, the smoothness vanished"):
  * shade is driven by place, not by noise: deep green at the foot of the walls and round buildings, fading out
    over long, smooth distances; the open lawn only gets very broad, gentle variation (cloud-sized)
  * the sun/shade change is a wide smoothstep (a gradient over ~150-300 world px), never a hard patch edge
  * the tiles' own blotch pattern is kept subtle (it read as camouflage at map scale)
Fine grass blades are not drawn here: at map scale they are smaller than a pixel (see ground_v2_preview.py).

    python3 tools/ground_v2_overview.py OUT.png
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'art/source/ground/castle_ground/Ground-Tiles')
WW, WH, F = 11072, 6640, 2                      # output = world / F
OW, OH = WW // F, WH // F

def wblur(t, sig):
    p = int(sig * 3) + 2
    return cv2.GaussianBlur(np.pad(t, ((p, p), (p, p), (0, 0)), mode='wrap'), (0, 0), sig)[p:-p, p:-p]

def tile(name, target, amp):
    t = np.array(Image.open(os.path.join(A, name)).convert('RGB')).astype(np.float32)
    lo = wblur(t, 16); fine = t - wblur(t, 2.5)
    t = lo + fine * 1.2
    m = t.reshape(-1, 3).mean(0)
    t = np.array(target, np.float32) + (t - m) * amp
    return np.clip(t, 0, 255)

SUN = tile('01-Sunlit-Meadow-1.png', (112, 178, 46), 1.3)
SHD = tile('04-Shaded-Grass-1.png', (58, 124, 40), 1.2)

def tiled(t):                                   # 1024 tile covers 512 world px -> 256 output px
    s = cv2.resize(t, (512 // F, 512 // F), interpolation=cv2.INTER_AREA)
    return np.tile(s, (OH // s.shape[0] + 1, OW // s.shape[1] + 1, 1))[:OH, :OW]

def noise(cell, seed):
    r = np.random.RandomState(seed); c = max(1, cell // F)
    a = r.rand(OH // c + 4, OW // c + 4).astype(np.float32)
    return cv2.resize(a, (a.shape[1] * c, a.shape[0] * c), interpolation=cv2.INTER_CUBIC)[c:c + OH, c:c + OW]

def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
pm = np.zeros((OH, OW), np.uint8)
for p in json.load(open(os.path.join(ROOT, 'data/paths.json'))):
    cv2.polylines(pm, [(np.array(p['points']) / F).astype(np.int32)], False, 1, int(p['width'] / F))
bm = np.zeros((OH, OW), np.uint8)
for b in B.values():
    for poly in b.get('collision', []):
        cv2.fillPoly(bm, [(np.array(poly) / F).astype(np.int32)], 1)
wm = np.zeros((OH, OW), np.uint8)
for c in L['chunks']:
    if not c.get('wall'): continue
    a = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))).split()[-1])
    a = cv2.resize((a > 0).astype(np.uint8), (a.shape[1] // F, a.shape[0] // F), interpolation=cv2.INTER_NEAREST)
    x, y = c['x'] // F, c['y'] // F; hh, ww = min(a.shape[0], OH - y), min(a.shape[1], OW - x)
    wm[y:y + hh, x:x + ww] |= a[:hh, :ww]
dist = lambda m: cv2.distanceTransform((1 - (m > 0)).astype(np.uint8), cv2.DIST_L2, 5) * F
dB, dW = dist(bm), dist(wm)

# shade by place, broad and smooth; open ground only gets cloud-sized variation
# natural dark grass spread over the land: large organic shapes (domain-warped noise, so they flow like hollows
# and lush swathes rather than blobs), with only a light hint of shade at wall feet and building bases
def warped(cell, seed, amp):
    n = noise(cell, seed)
    wx_ = (noise(cell * 2, seed + 40) - 0.5) * amp / F; wy_ = (noise(cell * 2, seed + 41) - 0.5) * amp / F
    gx_, gy_ = np.meshgrid(np.arange(OW, dtype=np.float32), np.arange(OH, dtype=np.float32))
    return cv2.remap(n, gx_ + wx_, gy_ + wy_, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
land = warped(1700, 3, 2600) * 0.65 + warped(700, 4, 900) * 0.35
shade = (land - 0.5) * 1.5 + 0.5 + 0.22 * np.exp(-dW / 200) + 0.16 * np.exp(-dB / 120)
k = smooth(shade, 0.40, 0.72)[..., None]
g = tiled(SUN) * (1 - k) + tiled(SHD) * k
lum = g.mean(-1, keepdims=True); g = lum + (g - lum) * 1.2
# very broad sunlight
lit = smooth(noise(4200, 11) * 0.8 + noise(1800, 12) * 0.2, 0.25, 0.75)[..., None]
g = g * (np.array([0.90, 0.94, 0.97]) * (1 - lit) + np.array([1.05, 1.04, 0.95]) * lit)
# paving from the game's ground chunks
CH = 1024
for cy in range(0, WH, CH):
    for cx in range(0, WW, CH):
        f = os.path.join(ROOT, f'art/game/ground/g_{cx}_{cy}.webp')
        if not os.path.exists(f): continue
        a = np.array(Image.open(f).convert('RGB'))
        a = cv2.resize(a, (a.shape[1] // F, a.shape[0] // F), interpolation=cv2.INTER_AREA).astype(np.float32)
        y, x = cy // F, cx // F; hh, ww = a.shape[:2]
        m = cv2.GaussianBlur(pm[y:y + hh, x:x + ww].astype(np.float32), (0, 0), 0.6)[..., None]
        g[y:y + hh, x:x + ww] = g[y:y + hh, x:x + ww] * (1 - m) + a * m
img = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert('RGBA')
def put(p, x, y, size):
    i = Image.open(os.path.join(ROOT, p)).convert('RGBA').resize((max(1, size[0] // F), max(1, size[1] // F)), Image.LANCZOS)
    img.alpha_composite(i, (x // F, y // F)) if x >= 0 and y >= 0 else img.paste(i, (x // F, y // F), i)
for c in L['chunks']:
    if c.get('wall'):
        p = 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y'])
        put(p, c['x'], c['y'], Image.open(os.path.join(ROOT, p)).size)
for b in sorted(B.values(), key=lambda b: b['pos'][1] + b['size'][1]):
    put(b['image'].replace('res://', ''), *b['pos'], b['size'])
out = sys.argv[1]
img.convert('RGB').resize((WW // 4, WH // 4), Image.LANCZOS).save(out)
img.convert('RGB').save(out.rsplit('.', 1)[0] + '_large.jpg', quality=90)
