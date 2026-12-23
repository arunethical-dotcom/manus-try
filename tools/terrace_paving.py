#!/usr/bin/env python3
"""The paved walks of the High Terrace estate and the college court at 2 px per world px: the castle garden's paving
stone, a border course along the edge, grass creeping over it. Called by tools/terrace_layout.py.
Writes art/game/high_terrace/paving_<n>.png, returns the 'floors' list for tools/city_src/high_terrace.json."""
import os
import numpy as np, cv2
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/garden_hd/ground/paving_tile.png')


def paint(n, rects):
    """rects: [x0, y0, x1, y1] in world px, joined to one floor"""
    P = 16; X0, Y0 = min(r[0] for r in rects) - P, min(r[1] for r in rects) - P; X1, Y1 = max(r[2] for r in rects) + P, max(r[3] for r in rects) + P
    w, h = int((X1 - X0) * 2), int((Y1 - Y0) * 2); m = np.zeros((h, w), np.uint8)
    for r in rects: cv2.rectangle(m, (int((r[0] - X0) * 2), int((r[1] - Y0) * 2)), (int((r[2] - X0) * 2), int((r[3] - Y0) * 2)), 255, -1)
    m = (cv2.GaussianBlur(m, (0, 0), 9) > 127).astype(np.uint8) * 255                          # rounded corners
    g = np.random.default_rng(n + 3); no = lambda s: (lambda a: a / a.std())(cv2.resize(cv2.GaussianBlur(g.standard_normal((h // s + 2, w // s + 2)).astype(np.float32), (0, 0), 1.1), (w, h), interpolation=cv2.INTER_CUBIC))
    n1, n2 = no(5), no(44)
    t = cv2.cvtColor(cv2.imread(SRC), cv2.COLOR_BGR2RGB); t = cv2.resize(t, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA).astype(np.float32)
    t = np.tile(t, (h // t.shape[0] + 1, w // t.shape[1] + 1, 1))[:h, :w] * np.array([.93, .905, .86]) + n2[..., None] * 3.5
    d = cv2.distanceTransform((m > 0).astype(np.uint8), cv2.DIST_L2, 5)
    B = 17                                                                                      # the border course: long stones laid along the edge
    gx, gy = cv2.Sobel(cv2.GaussianBlur(d, (0, 0), 2), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(d, (0, 0), 2), cv2.CV_32F, 0, 1); yy, xx = np.mgrid[:h, :w].astype(np.float32)
    along = np.where(np.abs(gx) > np.abs(gy), yy, xx); k = (along // 44).astype(int); tone = g.uniform(.9, 1.06, 4000)[(k + (np.abs(gx) > np.abs(gy)) * 1000) % 4000]
    b = np.array([206, 184, 140], np.float32) * tone[..., None] + n1[..., None] * 3.5 + n2[..., None] * 3
    joint = np.minimum(np.minimum(along % 44, 44 - along % 44) / 1.6, 1).clip(0, 1); b *= (.66 + .34 * joint)[..., None]
    b *= (1 + .10 * np.clip(1 - np.abs(d - 4) / 2, 0, 1))[..., None]
    inb = (d < B)[..., None]; c = np.where(inb, b, t)
    line = np.clip(1 - np.abs(d - B) / 1.5, 0, 1)[..., None]; c = c * (1 - line * .42)
    a = np.clip((d + np.clip(n1, -2, 2) * 1.5 - 1.6) / 1.4, 0, 1) * (d > 0)                                             # a slightly uneven edge
    rim = np.clip(1 - (d - 1) / 3, 0, 1)[..., None]; c = c * (1 - rim * .28) + np.array([84, 92, 44]) * rim * .28
    Image.fromarray(np.dstack([c, a * 255]).clip(0, 255).astype(np.uint8), 'RGBA').save(os.path.join(ROOT, 'art/game/high_terrace/paving_%d.png' % n))
    return dict(image='res://art/game/high_terrace/paving_%d.png' % n, pos=[X0, Y0])


def main(groups): return [paint(i, g) for i, g in enumerate(groups)]
