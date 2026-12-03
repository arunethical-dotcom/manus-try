#!/usr/bin/env python3
"""A seamless fine-grass detail texture at player scale (Kael 26 px): dense short blades, dark at the root, light at
the tip, leaning every way with a slight common lean, drawn 2x supersampled on a wrap-around canvas. Stored as a
signed brightness offset (128 = no change) in art/source/ground/grass_detail.png; build_ground.py adds it over the
meadow's colours so the meadow keeps its own greens and light.

    python3 tools/grass_texture.py
"""
import os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T, SS = 1024, 2


def make(seed=7):
    r = np.random.RandomState(seed)
    N = T * SS
    c = np.zeros((N * 3, N * 3), np.float32)                   # 3x3 canvas; folded back so the tile wraps
    def blade(x, y, L, ang, bend, w):
        pts = [(x + np.sin(ang + bend * t) * L * t, y - np.cos(ang + bend * t) * L * t) for t in np.linspace(0, 1, 5)]
        for k in range(4):
            v = -26 + 52 * (k + 0.5) / 4                        # root dark -> tip light
            p0 = (int((pts[k][0] + N) * 1), int((pts[k][1] + N) * 1)); p1 = (int(pts[k + 1][0] + N), int(pts[k + 1][1] + N))
            cv2.line(c, p0, p1, float(v), max(1, int(w * (1 - k * 0.2))), cv2.LINE_AA)
    # layer 1: dense short turf; layer 2: fewer longer blades on top
    for n, (lo, hi), w in ((int(T * T / 7), (4, 8), 2.0), (int(T * T / 55), (8, 14), 2.6)):
        xs, ys = r.uniform(0, N, n), r.uniform(0, N, n)
        for x, y in zip(xs, ys):
            blade(x, y, r.uniform(lo, hi) * SS, r.normal(0.12, 0.45), r.uniform(-0.5, 0.5), w)
    tile = sum(c[j * N:(j + 1) * N, i * N:(i + 1) * N] for j in range(3) for i in range(3))
    tile = cv2.resize(tile, (T, T), interpolation=cv2.INTER_AREA)
    pad = np.pad(tile, 64, mode='wrap')
    tile -= cv2.GaussianBlur(pad, (0, 0), 12)[64:-64, 64:-64]   # detail only, mean 0 (wrap-padded: stays seamless)
    tile *= 22 / (tile.std() + 1e-6)
    return np.clip(tile + 128, 0, 255).astype(np.uint8)


if __name__ == '__main__':
    out = os.path.join(ROOT, 'art/source/ground/grass_detail.png')
    Image.fromarray(make()).save(out); print(out)
