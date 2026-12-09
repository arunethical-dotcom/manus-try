#!/usr/bin/env python3
"""The HD ring wall: art/game/walls/hd/wall_<x>_<y>.png, 1024 px per 512-world-px chunk (2 px per world px).

Source: art/source/walls/hd/left_half_hd.png - the user's redrawn left half of the ring (ring x 0..4408, 2x), with the
battlements evened out (tools/wall_merlons.py). The right half is that picture mirrored (ring x 5380..9788). The two
gatehouses in between keep the old art (2x) until they are redrawn. The old 512 px chunks stay for the build tools
(collision, ground); the game loads the hd ones.

  python3 tools/walls_hd.py        then  python3 tools/base_grass.py  (grass at the foot of the new wall)
"""
import json, os
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RX, RY = 642, 346                 # world position of ring pixel (0, 0)
RW, RH = 9788, 5494               # ring size (world px)
LW = 4408                         # left half width (ring px)
MX0 = 5380                        # mirrored half starts here (ring px)
CH = 512


def main():
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    left = np.asarray(Image.open(os.path.join(ROOT, 'art/source/walls/hd/left_half_hd.png')).convert('RGBA'))
    out_dir = os.path.join(ROOT, 'art/game/walls/hd'); os.makedirs(out_dir, exist_ok=True)
    clean = os.path.join(ROOT, 'art/game/walls/_clean')
    n = 0
    for c in L['chunks']:
        if not c.get('wall'): continue
        wx, wy = c['x'], c['y']
        tile = np.zeros((2 * CH, 2 * CH, 4), np.uint8)
        # 1. the gatehouses: old art, doubled, only in the gate zone (wider up north, where a gate tower is wider)
        src = os.path.join(clean, 'wall_%d_%d.png' % (wx, wy))
        if not os.path.exists(src): src = os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (wx, wy))
        old = np.asarray(Image.open(src).convert('RGBA').resize((2 * CH, 2 * CH), Image.LANCZOS))
        hx = np.arange(2 * CH) / 2 + wx - RX; hy = np.arange(2 * CH) / 2 + wy - RY      # ring coords of every hd px
        zone = ((hx[None, :] >= 4344) & (hx[None, :] < 5444)) | \
               (((hx[None, :] >= 4100) & (hx[None, :] < 5700)) & (hy[:, None] < 1600))
        tile[zone] = old[zone]
        # 2. the new halves over it: left (ring x < 4408) and mirrored right (ring x >= 5380)
        X = (2 * (wx - RX) + np.arange(2 * CH)); Y = (2 * (wy - RY) + np.arange(2 * CH))
        yv = (Y >= 0) & (Y < left.shape[0])
        for side in ('left', 'right'):
            if side == 'left':
                xv = (X >= 0) & (X < 2 * LW); sx = X
            else:
                xv = (X >= 2 * MX0) & (X < 2 * RW); sx = 2 * RW - 1 - X
            if not xv.any() or not yv.any(): continue
            ys = np.nonzero(yv)[0]; xs = np.nonzero(xv)[0]
            p = left[Y[ys][:, None], sx[xs][None, :]].astype(np.float32)
            d = tile[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1].astype(np.float32)
            a = p[..., 3:] / 255; da = d[..., 3:] / 255
            oa = a + da * (1 - a)
            rgb = (p[..., :3] * a + d[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
            tile[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1] = np.dstack([rgb, oa * 255]).clip(0, 255).astype(np.uint8)
        # 3. up north the east gate tower reaches past the mirror line: keep the old tower whole over the new wall
        top = ((hx[None, :] >= 5380) & (hx[None, :] < 5475)) & (hy[:, None] < 1600) & (old[..., 3] > 0)
        tile[top] = old[top]
        tile[tile[..., 3] == 0] = 0
        Image.fromarray(tile).save(os.path.join(out_dir, 'wall_%d_%d.png' % (wx, wy)))
        # a fresh run starts the grass pass from this new art
        cp = os.path.join(out_dir, '_clean', 'wall_%d_%d.png' % (wx, wy))
        if os.path.exists(cp): os.remove(cp)
        n += 1
    print('hd wall chunks', n)


if __name__ == '__main__':
    main()
