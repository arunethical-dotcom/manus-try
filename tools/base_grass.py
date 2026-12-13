#!/usr/bin/env python3
"""Ground every building in the grass (the user's trick): the dark outline along the edge where a sprite meets the
ground is removed, and grass grows a little up over its base.

For every sprite in data/keep_buildings.json and every curtain-wall chunk:
  1 outline: in each column, the dark run at the very bottom (and its soft fringe) is repainted in the colour just
    above it, slightly shaded, so the base meets the ground without a black line
  2 grass (a separate layer, so it can sway in the wind - shaders/grass_sway.gdshader): where the ground just below is grass (not paving or earth), a fringe of blades grows up over the base.
    It varies along the wall: smooth noise sets height (clumps, short stretches, bare gaps), density and lean; now
    and then a tall tuft. Each blade is drawn with a shaded back stroke, a root-to-tip gradient and a bright tip
    (richer definition), coloured from the grass below it.
Works from clean copies (art/game/keep/_clean, art/game/walls/_clean), so it can be re-run any time.

    python3 tools/base_grass.py
"""
import glob, json, os, shutil
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
GS = 2                                    # ground chunks are stored at 2x
GRASS = False                             # the grass fringe over the bases is switched off (user: no grass on buildings)
_cache = {}


def ground_px(wx, wy):
    cx, cy = int(wx) // 1024 * 1024, int(wy) // 1024 * 1024
    k = (cx, cy)
    if k not in _cache:
        f = os.path.join(ROOT, f'art/game/ground/g_{cx}_{cy}.webp')
        _cache[k] = np.array(Image.open(f).convert('RGB')) if os.path.exists(f) else None
    a = _cache[k]
    if a is None: return None
    y, x = int((wy - cy) * GS), int((wx - cx) * GS)
    if 0 <= y < a.shape[0] and 0 <= x < a.shape[1]: return a[y, x]
    return None


def is_grass(c):
    if c is None: return False
    h, s, v = cv2.cvtColor(np.uint8([[c]]), cv2.COLOR_RGB2HSV)[0, 0]
    return 30 <= h <= 90 and s > 80


def clean_copy(path):
    d = os.path.join(os.path.dirname(path), '_clean')
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, '.gdignore'), 'a').close()
    c = os.path.join(d, os.path.basename(path))
    if not os.path.exists(c): shutil.copy2(path, c)
    return c


def process(path, wx0, wy0, ww, wh, seed, grass=True):
    src = np.array(Image.open(clean_copy(path)).convert('RGBA'))
    h, w = src.shape[:2]
    sc = w / ww                                   # sprite px per world px
    a = src.copy(); al = a[..., 3] > 0
    lum = a[..., :3].astype(int).mean(-1)
    mx = int(4 * max(sc, 1)) + 2                 # the outline itself only (a deeper repaint streaks)
    bottoms = np.full(w, -1)
    for x in range(w):
        ys = np.nonzero(al[:, x])[0]
        if not len(ys): continue
        y = ys[-1]; bottoms[x] = y
        if y >= h - 2: continue                   # cut by the image edge (wall chunk continues below): no ground here
        k = 0
        while k < mx and y - k >= 0 and al[y - k, x] and lum[y - k, x] < 80: k += 1
        if k and y - k >= 0:
            # colour from a small window above (not one pixel), so neighbouring columns don't streak
            x0_, x1_ = max(0, x - 2), min(w, x + 3); ya_ = max(0, y - k - 4)
            c = a[ya_:max(ya_ + 1, y - k), x0_:x1_, :3].reshape(-1, 3).astype(float).mean(0)
            a[y - k + 1:y + 1, x, :3] = (c * 0.86).astype(np.uint8)
    out_b = a.copy(); out_b[..., 3] = np.where(out_b[..., 3] > 120, 255, 0)
    Image.fromarray(out_b).save(path)                       # the building: outline fixed, no grass baked in
    if not (grass and GRASS): return 0, None
    canvas = np.zeros(a.shape, np.float32)                  # the grass layer
    r = np.random.RandomState(seed)
    n = w + 64
    def sn(period, s):
        rr = np.random.RandomState(seed * 7 + s); k = int(n / period) + 3; v = rr.rand(k)
        return np.interp(np.arange(n) / period, np.arange(k), v)
    height = np.clip(sn(70 * sc, 11) * 0.7 + sn(23 * sc, 12) * 0.3, 0, 1)
    dens = np.clip((sn(45 * sc, 13) * 0.7 + sn(15 * sc, 14) * 0.3 - 0.28) * 1.8, 0, 1)
    lean = (sn(120 * sc, 15) - 0.5) * 1.1
    step = 1
    drawn = 0
    for x in (range(0, w, step) if grass else []):
        y = bottoms[x]
        if y < 0 or y >= h - 2: continue
        gc = ground_px(wx0 + x / sc, wy0 + y / sc + 4)
        if not is_grass(gc): continue
        if r.rand() > min(1.0, dens[x] * 0.95 * (1.5 if sc < 1.3 else 1.0)): continue
        c = np.array(gc, float)
        tall = r.rand() < 0.035
        for _ in range(r.randint(4, 8) if tall else (2 if r.rand() < 0.35 else 1)):
            bx = x + r.uniform(-3, 3) * sc * (0.6 if tall else 0.25)
            Ln = (r.uniform(9, 17) if tall else r.uniform(2, 6) + 7 * height[x] ** 1.5) * sc * r.uniform(0.7, 1.15)
            ang = lean[x] + r.normal(0, 0.30) + (r.uniform(-0.6, 0.6) if tall else 0)
            bend = r.normal(0, 0.35)
            base = c * r.uniform(0.58, 0.74); tip = np.minimum(c * r.uniform(1.15, 1.38) + 10, 255)
            pts = [(bx + np.sin(ang + bend * t) * Ln * t, y + 2 * sc - np.cos(ang + bend * t) * Ln * t) for t in (0, .34, .67, 1)]
            wd = max(1.0, (r.choice([2, 3, 3, 4]) if tall else r.choice([2, 2, 3])) * sc / 2)
            if sc < 1.3:                          # low-resolution art (curtain walls): bolder, longer blades
                wd = max(wd, r.choice([2.0, 2.0, 3.0])); Ln *= 1.35
            # shaded back stroke (definition), then the blade with a root-to-tip gradient, then a bright tip
            for k in range(3):
                p0 = (int((pts[k][0] + 0.6 * sc) * 4), int((pts[k][1] + 0.4 * sc) * 4)); p1 = (int((pts[k + 1][0] + 0.6 * sc) * 4), int((pts[k + 1][1] + 0.4 * sc) * 4))
                cv2.line(canvas, p0, p1, tuple(float(v) for v in base * 0.55) + (255.0,), max(1, int(wd * (1 - k * 0.25))), cv2.LINE_AA, shift=2)
            for k in range(3):
                col = base * (1 - (k + .5) / 3) + tip * ((k + .5) / 3)
                cv2.line(canvas, (int(pts[k][0] * 4), int(pts[k][1] * 4)), (int(pts[k + 1][0] * 4), int(pts[k + 1][1] * 4)),
                         tuple(float(v) for v in col) + (255.0,), max(1, int(wd * (1 - k * 0.25))), cv2.LINE_AA, shift=2)
            tx, ty = int(pts[3][0]), int(pts[3][1])
            if 0 <= tx < w and 0 <= ty < h:
                canvas[ty, tx, :3] = np.minimum(tip * 1.12 + 12, 255); canvas[ty, tx, 3] = 255
            drawn += 1
    g = np.clip(canvas, 0, 255).astype(np.uint8)
    g[..., 3] = np.where(g[..., 3] > 120, 255, 0)
    rows = np.nonzero(g[..., 3].any(1))[0]
    if not len(rows): return 0, None
    y0, y1 = max(0, rows[0] - 2), min(h, rows[-1] + 3)
    strip = g[y0:y1]
    # root line per column (where blades grow from), normalised to the strip, for the sway shader
    root = np.array([(min(bottoms[x] + 2 * sc, y1) - y0) / (y1 - y0) if bottoms[x] >= 0 else 1.0 for x in range(w)])
    root = np.clip(cv2.GaussianBlur(root.reshape(1, -1).astype(np.float32), (0, 0), 2).ravel(), 0, 1)
    rimg = np.repeat((root * 255).astype(np.uint8)[None, :], 2, 0)
    gd = os.path.join(ROOT, 'art/game/grass'); os.makedirs(gd, exist_ok=True)
    name = os.path.splitext(os.path.basename(path))[0]
    Image.fromarray(strip).save(os.path.join(gd, name + '_grass.png'))
    Image.fromarray(rimg).save(os.path.join(gd, name + '_root.png'))
    return drawn, {'image': f'res://art/game/grass/{name}_grass.png', 'root': f'res://art/game/grass/{name}_root.png',
                   'pos': [round(wx0, 2), round(wy0 + y0 / sc, 2)], 'size': [round(ww, 2), round((y1 - y0) / sc, 2)]}


def run():
    B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
    tot = 0; layers = []
    for i, (k, b) in enumerate(B.items()):
        if b.get('floor') or k.startswith('hg_'): continue   # the garden carries its own fringe
        p = os.path.join(ROOT, b['image'].replace('res://', ''))
        # inside the Service Court yard the ground is the cobble floor sprite: no grass there
        inner = k.startswith('sc_') and k not in ('sc_south_gate', 'sc_post_0', 'sc_post_1', 'sc_west_wall', 'sc_east_wall', 'sc_north_wall', 'sc_npost_0', 'sc_npost_1')
        n_, lay = process(p, b['pos'][0], b['pos'][1], b['size'][0], b['size'][1], 100 + i, grass=not inner)
        tot += n_
        if lay: lay['parent'] = k; lay['z_line'] = b['z_line']; layers.append(lay)
    for i, c in enumerate(L['chunks']):
        if not c.get('wall'): continue
        p = os.path.join(ROOT, 'art/game/walls/hd/wall_%d_%d.png' % (c['x'], c['y']))     # the HD wall (2 px / world px)
        if not os.path.exists(p): p = os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))
        n_, lay = process(p, c['x'], c['y'], 512, 512, 900 + i)
        tot += n_
        if lay: lay['wall'] = True; layers.append(lay)
    if not GRASS:
        shutil.rmtree(os.path.join(ROOT, 'art/game/grass'), ignore_errors=True)
    json.dump(layers, open(os.path.join(ROOT, 'data/base_grass.json'), 'w'), indent=0)
    print('base grass blades', tot, 'layers', len(layers))


if __name__ == '__main__':
    run()
