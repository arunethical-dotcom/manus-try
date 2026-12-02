#!/usr/bin/env python3
"""The user's painted courtyard set (art/source/ground/courtyard_pack/Cutouts/<kind>/*.png, transparent).

1 ground decor (tufts, flowers, clumps, pebbles): resized to 2x their world size into art/source/ground/decor/<kind>/,
  which tools/ground_detail.py paints into the ground (2x = its supersampled layer, so they stay crisp).
2 trees: real objects (y-sorted like the buildings, trunk collision), baked at three sizes into art/game/trees/ and
  placed into data/trees.json by rules:
    - never on a path, a building, a building's front, a gate or within reach of the curtain wall art
    - outside the walls: groves and woods (noise-driven density), the south avenue kept open
    - inside the ward: few, deliberate - lawn trees spaced well apart, a little away from walls and buildings
Tree size is our own scale (the mock-up trees were too small): ~230 world px wide, ~300 tall.

    python3 tools/decor_v1.py        (then python3 tools/build_ground.py)
"""
import glob, json, os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, 'art/source/ground/courtyard_pack/Cutouts')
WW, WH = 11072, 6640
# target width in world px for each kind (decor stored at 2x)
WIDTH = {'tufts': 18, 'flowers': 13, 'clumps': 44, 'pebbles': 9}
TREE_W = 230                    # ~300 px tall: about 2.5x a door (~90 px), 11x Kael
TREE_SCALES = (0.8, 1.0, 1.2)


def load(f):
    a = np.array(Image.open(f).convert('RGBA'))
    ys, xs = np.nonzero(a[..., 3] > 8)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
    # despill: magenta-tinted pixels in the outer band (left by the generator's background) get the colour of the
    # opaque pixels just inside them
    op = (a[..., 3] > 8).astype(np.uint8)
    band = op.astype(bool) & ~cv2.erode(op, np.ones((9, 9), np.uint8)).astype(bool)
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    spill = band & (np.minimum(r, b) - g > 12)
    if spill.any():
        a[..., :3] = cv2.inpaint(np.ascontiguousarray(a[..., :3]), spill.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
    return a


def fit(a, w):
    h = max(1, round(a.shape[0] * w / a.shape[1]))
    rgb = a[..., :3].astype(np.float32) * (a[..., 3:] / 255)          # premultiply so edges don't fringe
    rgb = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA)
    al = cv2.resize(a[..., 3].astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(rgb / np.maximum(al[..., None] / 255, 1e-3), 0, 255)
    out[..., 3] = np.clip(al, 0, 255)
    return out


def decor():
    for k, w in WIDTH.items():
        d = os.path.join(ROOT, 'art/source/ground/decor', k)
        os.makedirs(d, exist_ok=True)
        for f in glob.glob(os.path.join(d, '*.png')): os.remove(f)
        for f in sorted(glob.glob(os.path.join(PACK, k, '*.png'))):
            Image.fromarray(fit(load(f), w * 2)).save(os.path.join(d, os.path.basename(f)))
        print(k, len(glob.glob(os.path.join(d, '*.png'))))


def trees():
    od = os.path.join(ROOT, 'art/game/trees'); os.makedirs(od, exist_ok=True)
    kinds = []
    for i, f in enumerate(sorted(glob.glob(os.path.join(PACK, 'trees', '*.png')))):
        src = load(f)
        # trees hold no purples or pinks: take any magenta cast out of the whole sprite (min(r,b) above g)
        c = src[..., :3].astype(np.int32); m = np.clip(np.minimum(c[..., 0], c[..., 2]) - c[..., 1], 0, None)
        c[..., 0] -= m; c[..., 2] -= m; src[..., :3] = np.clip(c, 0, 255).astype(np.uint8)
        # the keyed edge of the canopy keeps a red cast (8 px deep at source size); repaint those pixels from the
        # leaves just inside (canopy only: the top 72%, so the brown trunk and roots are untouched)
        op = (src[..., 3] > 8).astype(np.uint8)
        d = cv2.distanceTransform(op, cv2.DIST_L2, 5)
        c = src[..., :3].astype(np.int32)
        bad = (op > 0) & (d <= 9) & (c[..., 0] - c[..., 1] > 22)
        bad[int(src.shape[0] * 0.72):] = False
        if bad.any():
            src[..., :3] = cv2.inpaint(np.ascontiguousarray(src[..., :3]), ((bad | (op == 0)).astype(np.uint8)) * 255, 6, cv2.INPAINT_TELEA)   # empty pixels count as unknown too, so no black bleeds in
        for s in TREE_SCALES:
            img = fit(src, round(TREE_W * s))
            img[..., 3] = np.where(img[..., 3] > 110, 255, 0)
            name = f'tree_{i + 1}_{int(s * 100)}.png'
            Image.fromarray(img).save(os.path.join(od, name))
            # trunk base: lowest opaque row, centre of its opaque run
            ys, xs = np.nonzero(img[..., 3])
            bot = ys.max(); bx = xs[ys >= bot - 3].mean()
            kinds.append({'image': f'res://art/game/trees/{name}', 'size': [img.shape[1], img.shape[0]], 'base': [float(bx), int(bot)], 'scale': s})
    return kinds


def place(kinds):
    Q = 8; qh, qw = WH // Q + 1, WW // Q + 1
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
    block = np.zeros((qh, qw), np.uint8)
    for _p in json.load(open(os.path.join(ROOT, 'data/paths.json'))):
        cv2.polylines(block, [(np.array(_p['points']) / Q).astype(np.int32)], False, 1, int((_p['width'] + 70) / Q))
    for b in B.values():                                  # whole sprite + its front (doors face south)
        x, y = b['pos']; w, h = b['size']
        cv2.rectangle(block, (int((x - 40) / Q), int((y - 20) / Q)), (int((x + w + 40) / Q), int((y + h + 110) / Q)), 1, -1)
    wall = np.zeros((qh, qw), np.uint8)
    for c in L['chunks']:
        if c.get('wall'):
            a = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))).split()[-1])
            sm = cv2.resize((a > 0).astype(np.uint8), (max(1, a.shape[1] // Q), max(1, a.shape[0] // Q)), interpolation=cv2.INTER_NEAREST)
            y, x = c['y'] // Q, c['x'] // Q; hh, ww = min(sm.shape[0], qh - y), min(sm.shape[1], qw - x)
            wall[y:y + hh, x:x + ww] |= sm[:hh, :ww]
    dW = cv2.distanceTransform((1 - wall).astype(np.uint8), cv2.DIST_L2, 5) * Q
    gx, gy = L['gates']['south']
    cv2.rectangle(block, (int((gx - 260) / Q), int((gy - 200) / Q)), (int((gx + 260) / Q), qh), 1, -1)   # gate + avenue
    if 'north' in L.get('gates', {}):
        nx, ny = L['gates']['north']; cv2.circle(block, (int(nx / Q), int(ny / Q)), int(300 / Q), 1, -1)
    IX0, IY0, IX1, IY1 = 1080, 832, 9984, 5264
    r = np.random.RandomState(9)
    def noise(cell, seed):
        rr = np.random.RandomState(seed); a = rr.rand(qh // cell + 3, qw // cell + 3).astype(np.float32)
        return cv2.resize(a, ((qw // cell + 3) * cell, (qh // cell + 3) * cell), interpolation=cv2.INTER_CUBIC)[cell:cell + qh, cell:cell + qw]
    wood = noise(90, 11) * 0.7 + noise(30, 12) * 0.3
    trees, pts = [], []
    def free(x, y, d):
        return all((x - px) ** 2 + (y - py) ** 2 > d * d for px, py in pts)
    for _ in range(60000):
        x, y = r.uniform(40, WW - 40), r.uniform(150, WH - 10)
        qx, qy = int(x / Q), int(y / Q)
        inside = IX0 < x < IX1 and IY0 < y < IY1
        if block[qy, qx] or dW[qy, qx] < (170 if inside else 230): continue
        k = kinds[r.randint(len(kinds))]
        w, h = k['size']; bx, by = k['base']
        x0, y0 = x - bx, y - by
        # the whole tree sprite must keep off buildings, paths and walls
        r0 = block[max(0, int(y0 / Q)):int(y / Q) + 1, max(0, int(x0 / Q)):int((x0 + w) / Q) + 1]
        if r0.any() or wall[max(0, int(y0 / Q)):int(y / Q) + 1, max(0, int(x0 / Q)):int((x0 + w) / Q) + 1].any(): continue
        if inside:
            if r.rand() > 0.10 or not free(x, y, 480): continue
        else:
            dens = np.clip((wood[qy, qx] - 0.42) * 3.0, 0, 1)
            if r.rand() > dens or not free(x, y, 130 + 110 * (1 - dens)): continue
        pts.append((x, y))
        trees.append({'image': k['image'], 'pos': [round(x0), round(y0)], 'size': [w, h],
                      'z_line': round(y), 'trunk': [round(x), round(y - 6), round(10 * k['scale']), round(6 * k['scale'])]})
    trees.sort(key=lambda t: t['z_line'])
    json.dump(trees, open(os.path.join(ROOT, 'data/trees.json'), 'w'), indent=0)
    print('trees', len(trees), 'inside', sum(1 for t in trees if IX0 < t['pos'][0] < IX1 and IY0 < t['z_line'] < IY1))


if __name__ == '__main__':
    decor()
    place(trees())
