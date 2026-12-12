#!/usr/bin/env python3
"""Ring wall v2: the redesigned curtain wall (12 m wall-walk, 11 towers per half, moss) into the game.

Sources (art/source/walls/v2):
  wall_left.png             the painted left half on magenta, 2 px per world px (canvas origin = geometry.json)
  wall_left_groundline.png  16-bit: for every wall pixel, the world y of the ground point under it (draw order)
  geometry.json             the 3D model the art was painted from (tools/wall3d/ring_left.py): wall lines, towers,
                            doors, in plan units (x = world x, y = 1.5 * ground world y; screen y = y * 2/3 - z)
The right half is the left half mirrored about the gate axis (world x = 5607.5). The two gatehouses are not drawn
yet: the gateways between the gate towers are open.

Writes: art/game/walls/hd/wall_<x>_<y>.png (1024 px per 512 world px), art/game/walls/depth_<x>_<y>.png (R,G = ground
line 16 bit, B = object id), data/objmap.bin, data/roommap.bin, and in data/layout.json: chunks, colliders (ground,
walk), access (every tower: E at its courtyard door / on the walk), gates, walk_height.

  python3 tools/walls_v2.py      then  python3 tools/base_grass.py
"""
import glob, json, math, os
import numpy as np, cv2
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/walls/v2')
CH = 512


def main():
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    G = json.load(open(os.path.join(SRC, 'geometry.json')))
    WW, WH = L['world']
    SE, HW = G['SE'], G['HW']
    MX = G['mirror_x']
    OX, OY = G['canvas_origin_hd']
    art = cv2.imread(os.path.join(SRC, 'wall_left.png'))
    gl = cv2.imread(os.path.join(SRC, 'wall_left_groundline.png'), cv2.IMREAD_UNCHANGED)
    a = art.astype(np.int16)
    key = (a[..., 2] > 200) & (a[..., 0] > 200) & (a[..., 1] < 90)
    edge = cv2.dilate(key.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~key
    key |= edge & (a[..., 0] > a[..., 1] + 40) & (a[..., 2] > a[..., 1] + 40)      # the odd pink fringe pixel
    rgba = np.dstack([art[..., ::-1], np.where(key, 0, 255).astype(np.uint8)])
    rgba[key] = 0
    gl = np.where(key, 0, gl).astype(np.uint16)
    AH, AW = key.shape
    MXH = int(round(4 * MX)) - 1          # hd column hx mirrors to MXH - hx

    def sample(hx, hy):
        """hd world pixels -> (rgba, ground line) from the left half or its mirror"""
        out = np.zeros((len(hy), len(hx), 4), np.uint8); g = np.zeros((len(hy), len(hx)), np.uint16)
        Y = hy - OY; yv = (Y >= 0) & (Y < AH)
        if not yv.any(): return out, g
        ys = np.nonzero(yv)[0]
        for X in (hx - OX, (MXH - hx) - OX):
            xv = (X >= 0) & (X < AW)
            if not xv.any(): continue
            xs = np.nonzero(xv)[0]
            p = rgba[Y[ys][:, None], X[xs][None, :]]; q = gl[Y[ys][:, None], X[xs][None, :]]
            m = p[..., 3] > 0
            sub = out[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]; sg = g[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
            sub[m] = p[m]; sg[m] = q[m]
        return out, g

    hd_dir = os.path.join(ROOT, 'art/game/walls/hd'); os.makedirs(hd_dir, exist_ok=True)
    old = {(c['x'], c['y']): c for c in L['chunks']}
    chunks = []
    GW = np.zeros((WH, WW), np.uint16); IDW = np.zeros((WH, WW), np.uint8)
    for wy in range(0, WH, CH):
        for wx in range(0, WW, CH):
            hx = 2 * wx + np.arange(2 * CH); hy = 2 * wy + np.arange(2 * CH)
            tile, g = sample(hx, hy)
            if not (tile[..., 3] > 0).any(): continue
            Image.fromarray(tile).save(os.path.join(hd_dir, 'wall_%d_%d.png' % (wx, wy)))
            cp = os.path.join(hd_dir, '_clean', 'wall_%d_%d.png' % (wx, wy))
            if os.path.exists(cp): os.remove(cp)
            # depth at world resolution: a world px is wall if any of its 4 hd px is
            al = (tile[..., 3] > 0).reshape(CH, 2, CH, 2).any(axis=(1, 3))
            gd = g.reshape(CH, 2, CH, 2).max(axis=(1, 3))
            d = np.zeros((CH, CH, 4), np.uint8)
            d[..., 0] = gd >> 8; d[..., 1] = gd & 255; d[..., 2] = np.where(al, 1, 0); d[..., 3] = 255
            Image.fromarray(d).save(os.path.join(ROOT, 'art/game/walls/depth_%d_%d.png' % (wx, wy)))
            h_, w_ = min(CH, WH - wy), min(CH, WW - wx)
            GW[wy:wy + h_, wx:wx + w_] = gd[:h_, :w_]; IDW[wy:wy + h_, wx:wx + w_] = d[:h_, :w_, 2]
            c = {'x': wx, 'y': wy, 'wall': True}
            if old.get((wx, wy), {}).get('shadow'): c['shadow'] = True
            chunks.append(c)
    keep = {'wall_%d_%d.png' % (c['x'], c['y']) for c in chunks}
    for f in glob.glob(os.path.join(hd_dir, 'wall_*.png')):          # chunks the old ring had and this one has not
        if os.path.basename(f) not in keep:
            os.remove(f)
            if os.path.exists(f + '.import'): os.remove(f + '.import')
    print('wall chunks', len(chunks))

    # ---- half-size lookup map (fade) and the tower rooms on the wall-walk
    H2, W2 = WH // 2, WW // 2
    om = np.zeros((H2, W2, 4), np.uint8)
    g2 = (GW[::2, ::2][:H2, :W2] // 2).astype(np.int32)
    om[..., 0] = (g2 >> 8) & 255; om[..., 1] = g2 & 255; om[..., 2] = IDW[::2, ::2][:H2, :W2]; om[..., 3] = 255
    Image.fromarray(om).save(os.path.join(ROOT, 'data/objmap.bin'), format='PNG')

    def mirror(p): return [2 * MX - p[0], p[1]]
    def gscr(p): return [round(p[0], 1), round(p[1] * SE, 1)]               # ground
    def wscr(p): return [round(p[0], 1), round(p[1] * SE - HW, 1)]          # on the wall-walk
    halves = {'left': lambda p: list(p), 'right': mirror}

    rm = np.zeros((H2, W2), np.uint8)
    for side, f in halves.items():
        for t in G['towers']:
            c = f(t['c']); r = t['r'] * 0.92
            cv2.ellipse(rm, (int(c[0] / 2), int((c[1] * SE - HW) / 2)), (int(r / 2), int(r * SE / 2)), 0, 0, 360, 255, -1)
    rmi = np.zeros((H2, W2, 4), np.uint8); rmi[..., 0] = rm; rmi[..., 3] = 255
    Image.fromarray(rmi).save(os.path.join(ROOT, 'data/roommap.bin'), format='PNG')

    # ---- colliders
    ground, walk, access = [], [], []
    n = len(G['C'])
    for side, f in halves.items():
        Lo, Lpo, Lpi, Li, C = ([f(p) for p in G[k]] for k in ('L_OUT', 'L_PO', 'L_PI', 'L_IN', 'C'))
        for i in range(n - 1):
            ground.append({'sec': 'ground_wall_%s_%d' % (side, i), 'poly': [gscr(Lo[i]), gscr(Lo[i + 1]), gscr(Li[i + 1]), gscr(Li[i])]})
            walk.append({'sec': 'walk_out_%s_%d' % (side, i), 'poly': [wscr(Lo[i]), wscr(Lo[i + 1]), wscr(Lpo[i + 1]), wscr(Lpo[i])]})
            walk.append({'sec': 'walk_in_%s_%d' % (side, i), 'poly': [wscr(Lpi[i]), wscr(Lpi[i + 1]), wscr(Li[i + 1]), wscr(Li[i])]})
        for end, (k0, k1) in (('north', (0, 1)), ('south', (n - 1, n - 2))):      # the walk stops in the gate tower
            d = np.subtract(C[k0], C[k1]); d = d / np.linalg.norm(d) * 18
            walk.append({'sec': 'walk_cap_%s_%s' % (side, end), 'poly': [wscr(Lo[k0]), wscr(Li[k0]), wscr(np.add(Li[k0], d)), wscr(np.add(Lo[k0], d))]})
        for t in G['towers']:
            c = f(t['c']); r = t['r']
            ground.append({'sec': 'ground_tower_%s_%d' % (side, t['id']),
                           'poly': [[round(c[0] + r * math.cos(a), 1), round((c[1] + r * math.sin(a)) * SE, 1)] for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)]})
            # access: E at the courtyard door climbs the tower stair to the wall-walk, and back
            door = f(t['door']); inw = t['inward']; inw = [-inw[0], inw[1]] if side == 'right' else inw
            gp = [door[0] + inw[0] * 26, door[1] + inw[1] * 26]
            if t['gate']:
                k0, k1 = (0, 1) if t['s'] < 1 else (n - 1, n - 2)
                d = np.subtract(C[k1], C[k0]); d = d / np.linalg.norm(d)
                wp = list(np.add(C[k0], d * t['r'] * 0.55))
            else:
                wp = f(t['walk'])
            gate = ('north' if t['s'] < 1 else 'south') if t['gate'] else ''
            access.append({'tower': '%s_%d' % (side, t['id']), 'gate': gate or 'tower', 'side': side, 'ground': gscr(gp), 'walk': wscr(wp)})
    C = G['C']
    L['chunks'] = chunks
    L['colliders'] = {'ground': ground, 'walk': walk}
    L['access'] = access
    L['walk_height'] = HW
    L['gates'] = {'north': [MX, round(C[0][1] * SE + 20, 1)], 'south': [MX, round(C[-1][1] * SE + 30, 1)]}
    json.dump(L, open(os.path.join(ROOT, 'data/layout.json'), 'w'))
    print('colliders: ground', len(ground), 'walk', len(walk), ' access points', len(access), ' walk height', HW)


if __name__ == '__main__':
    main()
