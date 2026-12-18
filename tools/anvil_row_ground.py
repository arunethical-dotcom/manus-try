#!/usr/bin/env python3
"""Paint the Anvil Row test map's ground, 1 px per world px, in 1024 px chunks.

Layers (no light direction and no cast shadows, as for the castle):
  - yards: packed earth with soot patches (a smiths' district), worn bare round buildings, a little grass far from them;
  - Tradeway and Strand Road: cobbles (a seamless Voronoi stone tile) with a kerb of bigger stones along each edge;
  - lanes (Smiths Lane, Hammer Lane, Anvil Lane, Bridge Street): gravel and packed dirt with two cart ruts;
  - the river: deep water, shallows, a muddy bank and a grass verge; the stone bridge where Bridge Street crosses it;
  - Kael's yard: stepping-stone paths from the gate to the house door and to the smithy's side door.
Also writes the two small textures for Kael's plot: the low street wall and the wattle fence (2x, tile across).

Needs data/anvil_row.json and /tmp/anvil_row_masks.npz from tools/anvil_row_layout.py.

    python3 tools/anvil_row_ground.py
"""
import json, os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(ROOT, 'art/game/anvil_row/ground')
CH = 1024
rng = np.random.default_rng(11)


def noise(h, w, scale, oct=4, seed=0):
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(oct):
        s = max(1, int(scale / 2 ** o))
        small = r.random((h // s + 3, w // s + 3)).astype(np.float32)
        out += amp * cv2.resize(small, (w + 3 * s, h + 3 * s), interpolation=cv2.INTER_CUBIC)[s:s + h, s:s + w]
        tot += amp; amp *= 0.5
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def voronoi_tile(size, cw, chh, jit, seed):
    """seamless stone tile: label per px, distance to the stone edge"""
    r = np.random.default_rng(seed)
    pts = []
    for j in range(size // chh):
        for i in range(size // cw):
            ox = (cw / 2 if j % 2 else 0)
            pts.append(((i * cw + ox + r.uniform(-jit, jit) * cw) % size, (j * chh + r.uniform(-jit, jit) * chh) % size))
    big = np.full((size * 3, size * 3), 255, np.uint8); lab_of = []
    for dy in range(3):
        for dx in range(3):
            for k, (x, y) in enumerate(pts):
                big[int(y + dy * size), int(x + dx * size)] = 0; lab_of.append(k)
    dist, lab = cv2.distanceTransformWithLabels(big, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    # map OpenCV labels (1..n in scan order of the zero pixels) back to stone ids
    ys, xs = np.nonzero(big == 0); order = np.lexsort((xs, ys))
    idmap = np.zeros(len(ys) + 1, np.int32)
    ids = {}
    for dy in range(3):
        for dx in range(3):
            for k, (x, y) in enumerate(pts):
                ids[(int(y + dy * size), int(x + dx * size))] = k
    for n, o in enumerate(order):
        idmap[n + 1] = ids[(ys[o], xs[o])]
    L = idmap[lab]
    edge = np.zeros_like(L, np.uint8)
    edge[:-1] |= (L[:-1] != L[1:]).astype(np.uint8); edge[:, :-1] |= (L[:, :-1] != L[:, 1:]).astype(np.uint8)
    de = cv2.distanceTransform(1 - edge, cv2.DIST_L2, 3)
    s = slice(size, 2 * size)
    return L[s, s], de[s, s], len(pts)


def cobble_tile(size=512, seed=3):
    L, de, n = voronoi_tile(size, 10, 7, 0.25, seed)
    r = np.random.default_rng(seed + 1)
    base = np.array([[150, 140, 124], [138, 130, 118], [160, 150, 132], [128, 122, 112], [146, 132, 112]], np.float32)
    col = base[r.integers(0, len(base), n)] * r.uniform(0.86, 1.1, (n, 1))
    img = col[L]
    rounded = np.clip(de / 2.4, 0, 1)[..., None]                       # stones round off towards the mortar
    img = img * (0.55 + 0.45 * rounded)
    grain = noise(size, size, 6, 3, seed + 2)[..., None]
    img = img * (0.9 + 0.2 * grain)
    mortar = np.array([88, 80, 70], np.float32)
    m = (de < 0.9)[..., None]
    img = np.where(m, mortar * (0.9 + 0.2 * grain), img)
    return np.clip(img, 0, 255)


def flag_tile(size=512, seed=5):
    """bigger flat stones for the kerb, the bridge deck and Kael's path"""
    L, de, n = voronoi_tile(size, 18, 13, 0.2, seed)
    r = np.random.default_rng(seed)
    col = np.array([168, 158, 140], np.float32) * r.uniform(0.82, 1.08, (n, 1))
    img = col[L] * (0.6 + 0.4 * np.clip(de / 4, 0, 1))[..., None]
    img = np.where((de < 1.4)[..., None], np.array([92, 84, 72], np.float32), img)
    return np.clip(img * (0.92 + 0.16 * noise(size, size, 8, 3, seed + 1))[..., None], 0, 255)


def tile_to(t, h, w):
    reps = (h // t.shape[0] + 1, w // t.shape[1] + 1, 1)
    return np.tile(t, reps)[:h, :w]


def main():
    D = json.load(open(os.path.join(ROOT, 'data/anvil_row.json'))); W, H = D['size']
    M = np.load('/tmp/anvil_row_masks.npz'); road = M['road'].astype(np.uint8); river = M['river'].astype(np.uint8)
    # which road pixels are cobbled: Tradeway and Strand Road (from the street polylines)
    cob = np.zeros((H, W), np.uint8)
    for s in D['streets']:
        if s['kind'] != 'ew' or s['name'] not in ('Tradeway', 'Strand Road'): continue
        p = np.array(s['pts'])
        top = np.stack([p[:, 0], p[:, 1] - 6], 1); bot = np.stack([p[:, 0], p[:, 2] + 6], 1)[::-1]
        cv2.fillPoly(cob, [np.concatenate([top, bot]).astype(np.int32)], 1)
    cob &= road
    lane = road & (1 - cob)
    # --- yards: packed earth
    n1, n2, n3 = noise(H, W, 400, 4, 1), noise(H, W, 60, 3, 2), noise(H, W, 9, 2, 3)
    earth = np.array([146, 124, 96], np.float32)
    g = earth * (0.84 + 0.22 * n1[..., None]) * (0.93 + 0.12 * n2[..., None]) * (0.95 + 0.08 * n3[..., None])
    soot = np.clip((noise(H, W, 50, 3, 4) - 0.6) * 2.5, 0, 1)[..., None] * 0.35
    g = g * (1 - soot) + np.array([92, 82, 72], np.float32) * soot
    # grass far from streets and buildings
    occ = np.zeros((H, W), np.uint8)
    for b in D['buildings']:
        cv2.rectangle(occ, (int(b['x']), int(b['y'] - b['fd'])), (int(b['x'] + b['fw']), int(b['y'])), 1, -1)
    away = cv2.distanceTransform(1 - np.clip(occ + road + river, 0, 1), cv2.DIST_L2, 5)
    gr = np.clip((away - 60) / 120, 0, 1) * np.clip((noise(H, W, 140, 4, 5) - 0.35) * 2.4, 0, 1)
    gr = gr * (0.75 + 0.25 * n3)
    grass = np.array([112, 128, 70], np.float32) * (0.85 + 0.25 * noise(H, W, 20, 3, 6)[..., None])
    g = g * (1 - gr[..., None]) + grass * gr[..., None]
    # --- lanes: gravel and dirt with two ruts
    gl = np.array([170, 152, 122], np.float32) * (0.86 + 0.2 * noise(H, W, 30, 3, 7)[..., None])
    pebbles = (noise(H, W, 3, 1, 8) > 0.78)[..., None]
    gl = np.where(pebbles, gl * 0.78, gl)
    dl = cv2.distanceTransform(lane, cv2.DIST_L2, 5); width = cv2.dilate(dl, np.ones((61, 61), np.uint8))
    rut = np.exp(-((dl - width * 0.45) ** 2) / 30.0) * (lane > 0)
    gl *= (1 - 0.13 * rut[..., None])
    # --- cobbles with a kerb
    ct = tile_to(cobble_tile(), H, W); ft = tile_to(flag_tile(), H, W)
    dc = cv2.distanceTransform(cob, cv2.DIST_L2, 5)
    kerb = (cob > 0) & (dc < 10)
    gc = np.where(kerb[..., None], ft * 0.95, ct)
    # --- compose road edges softly (1-2 px blend)
    soft = lambda m, s: cv2.GaussianBlur(m.astype(np.float32), (0, 0), s)
    a_l = soft(lane, 2.0)[..., None]; a_c = soft(cob, 0.8)[..., None]
    g = g * (1 - a_l) + gl * a_l
    g = g * (1 - a_c) + gc * a_c
    # --- river: shallows, deep, bank
    dr = cv2.distanceTransform(river, cv2.DIST_L2, 5)
    shore = cv2.distanceTransform(1 - river, cv2.DIST_L2, 5)
    deep = np.clip(dr / 160, 0, 1)[..., None]
    water = np.array([96, 150, 168], np.float32) * (1 - deep) + np.array([44, 92, 128], np.float32) * deep
    rip = noise(H, W, 14, 2, 9)
    water = water * (0.94 + 0.1 * rip[..., None])
    bank = np.clip(1 - shore / 26, 0, 1) * (river == 0)
    verge = np.clip(1 - np.abs(shore - 34) / 14, 0, 1) * (river == 0) * (road == 0)
    g = g * (1 - bank[..., None]) + np.array([104, 90, 70], np.float32) * bank[..., None]
    g = g * (1 - 0.6 * verge[..., None]) + np.array([100, 124, 62], np.float32) * 0.6 * verge[..., None]
    a_w = soft(river, 1.5)[..., None]
    g = g * (1 - a_w) + water * a_w
    edge_line = np.clip(1 - np.abs(dr - 2) / 2, 0, 1) * river
    g = g * (1 - 0.35 * edge_line[..., None]) + 255 * 0.35 * edge_line[..., None] * 0.8
    # --- bridge deck where Bridge Street crosses the river
    br = [s for s in D['streets'] if s['name'] == 'Bridge Street']
    bridge = np.zeros((H, W), np.uint8)
    for s in br:
        p = np.array(s['pts'])
        x0, x1 = int(p[:, 1].min()) - 10, int(p[:, 2].max()) + 10
        ys = np.nonzero(river[:, (x0 + x1) // 2])[0]
        if len(ys):
            cv2.rectangle(bridge, (x0, int(ys.min()) - 20), (x1, int(ys.max()) + 20), 1, -1)
    deck = ft * 1.02
    g = np.where(bridge[..., None] > 0, deck, g)
    par = (bridge > 0) & ((cv2.distanceTransform(bridge, cv2.DIST_L2, 3) < 7))
    g = np.where(par[..., None], np.array([120, 112, 100], np.float32) * (0.9 + 0.2 * rip[..., None]), g)
    # --- Kael's yard: stepping stones from the gate to the house door and to the smithy side door
    k = D['kael_plot']; kx, ky = k['x'], k['y']
    gate = (kx + (k['gate'][0] + k['gate'][1]) / 2, ky - 4)
    for door in (k['house_door'], k['smithy_side_door']):
        tx, ty = kx + door[0], ky + door[1] + 6
        n = int(np.hypot(tx - gate[0], ty - gate[1]) / 15)
        for i in range(n + 1):
            t = i / max(n, 1)
            cx = gate[0] + (tx - gate[0]) * t + rng.uniform(-3, 3); cy = gate[1] + (ty - gate[1]) * t + rng.uniform(-2, 2)
            ax, ay = int(rng.uniform(7, 10)), int(rng.uniform(4, 6))
            m = np.zeros((16, 24), np.uint8); cv2.ellipse(m, (12, 8), (ax, ay), 0, 0, 360, 1, -1)
            yy, xx = np.nonzero(m); yy += int(cy) - 8; xx += int(cx) - 12
            g[yy, xx] = np.array([186, 180, 166]) * rng.uniform(0.9, 1.05)
            g[int(cy) + ay - 1:int(cy) + ay + 1, int(cx) - ax + 2:int(cx) + ax - 2] *= 0.75
    g = np.clip(g, 0, 255).astype(np.uint8)
    os.makedirs(OUTD, exist_ok=True)
    for f in os.listdir(OUTD):
        if f.startswith('g_'): os.remove(os.path.join(OUTD, f))
    chunks = []
    for cy in range(0, H, CH):
        for cx in range(0, W, CH):
            Image.fromarray(g[cy:cy + CH, cx:cx + CH]).save(os.path.join(OUTD, 'g_%d_%d.webp' % (cx, cy)), quality=92)
            chunks.append([cx, cy])
    D['ground_chunks'] = chunks; D['ground_chunk'] = CH
    D['bridge'] = [list(map(int, cv2.boundingRect(bridge)))] if bridge.any() else []
    # river collision without the bridge deck
    wet = (river > 0) & (bridge == 0)
    cs, _ = cv2.findContours(wet.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    D['river'] = [cv2.approxPolyDP(c, 3, True)[:, 0].tolist() for c in cs if cv2.contourArea(c) > 5000]
    json.dump(D, open(os.path.join(ROOT, 'data/anvil_row.json'), 'w'), indent=1)
    Image.fromarray(g).resize((W // 4, H // 4), Image.LANCZOS).save('/tmp/anvil_ground_small.png')
    make_props()
    print('ground', W, H, 'chunks', len(chunks))


def make_props():
    """2x textures: low stone street wall (tiles across) and a wattle fence (tiles across), and one fence post"""
    r = np.random.default_rng(21)
    # stone wall: 64 x 36 px (32 x 18 world): cap on top, coursed stones, darker foot
    w, h = 64, 36
    img = np.zeros((h, w, 4), np.uint8)
    L, de, n = voronoi_tile(64, 16, 9, 0.2, 31)
    col = np.array([176, 168, 152], np.float32) * r.uniform(0.82, 1.06, (n, 1))
    st = col[L[:h - 8]] * (0.65 + 0.35 * np.clip(de[:h - 8] / 2.5, 0, 1))[..., None]
    st = np.where((de[:h - 8] < 1.1)[..., None], np.array([98, 90, 78], np.float32), st)
    img[8:, :, :3] = np.clip(st, 0, 255); img[8:, :, 3] = 255
    cap = np.array([196, 190, 176], np.float32) * (0.94 + 0.1 * noise(8, w, 3, 2, 32))[..., None]
    img[:8, :, :3] = np.clip(cap, 0, 255); img[:8, :, 3] = 255; img[7, :, :3] = (120, 112, 100)
    img[0, :, :3] = (150, 144, 132)
    Image.fromarray(img).save(os.path.join(ROOT, 'art/game/anvil_row/wall_stone.png'))
    # wattle fence: 64 x 40 px: woven withies between stakes every 32 px
    w, h = 64, 40
    img = np.zeros((h, w, 4), np.uint8)
    for row in range(4, h - 2, 5):
        for x in range(w):
            ph = np.sin((x / 16.0 + row / 5.0) * np.pi)
            y = row + int(round(ph * 1.2))
            c = np.array([128, 96, 62]) * (0.85 + 0.25 * (ph * 0.5 + 0.5))
            img[y:y + 3, x, :3] = c; img[y:y + 3, x, 3] = 255
            img[y + 2, x, :3] = c * 0.7
    for sx in (6, 38):
        img[0:h, sx:sx + 5, :3] = (96, 70, 46); img[0:h, sx:sx + 5, 3] = 255
        img[0:h, sx + 4, :3] = (70, 50, 34); img[0, sx:sx + 5, :3] = (130, 100, 70)
    Image.fromarray(img).save(os.path.join(ROOT, 'art/game/anvil_row/fence_wattle.png'))
    # a fence stake for the side fences (seen end-on in the 3/4 view): 10 x 44 px
    img = np.zeros((44, 10, 4), np.uint8)
    img[:, 2:8, :3] = (110, 82, 54); img[:, 2:8, 3] = 255; img[:, 7, :3] = (76, 56, 38); img[0:2, 2:8, :3] = (150, 118, 84)
    for y in (12, 22, 32):
        img[y:y + 3, 0:10, :3] = (128, 96, 62); img[y:y + 3, 0:10, 3] = 255
    Image.fromarray(img).save(os.path.join(ROOT, 'art/game/anvil_row/fence_stake.png'))


if __name__ == '__main__':
    main()
