#!/usr/bin/env python3
"""Match the gate sprites' colours to the wall beside them.

The user's gates (art/source/walls/v9_2x/gates/original) came out a little paler than the joined 2x wall (sandstone
about 5 L* lighter on the main gate, the grey plinth lighter, the gold trim brighter). Each material - sandstone, grey
stone, blue roof, gold trim - is found by its hue, and its lightness (mean and spread) and tint (mean a*, b*) in Lab are
set to those of the same material in the wall on both sides of the gate. Material masks are softened by 1.5 px, so no
edge appears where one material meets another. Writes art/source/walls/v9_2x/gates/{main,back}_gate.png, which
tools/walls_v9.py draws.

    python3 tools/gates_colour.py && python3 tools/walls_v9.py
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walls_v9 as W

GD = W.GATE_DIR
SIDE = {'main': (60, 700), 'back': (20, 700)}          # sample the wall this far left / right of the gate (2x px)


def classes(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(int); h, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    return {'sand': (h >= 20) & (h <= 55) & (s > 0.22) & (s < 0.62) & (v > 0.5),
            'grey': (s < 0.16) & (v > 0.22) & (v < 0.85),
            'blue': (h >= 200) & (h <= 250) & (s > 0.35),
            'gold': (h >= 25) & (h <= 55) & (s >= 0.62) & (v > 0.5)}


def stats(rgb, mask):
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32); out = {}
    for k, m in classes(rgb).items():
        m = m & mask
        if m.sum() >= 50: out[k] = (L[m].mean(0), L[m].std(0))
    return out


def main():
    L = json.load(open(os.path.join(W.ROOT, 'data/layout.json'))); Wd, Hd = L['world']
    keep = W.gate_boxes; W.gate_boxes = lambda: {}              # the joined wall without the gates
    A = W.assemble(json.load(open(os.path.join(W.SRC2, 'layout.json'))), Wd, Hd, W.SRC2, 2)
    W.gate_boxes = keep
    P = json.load(open(os.path.join(GD, 'gate_placement.json')))
    for k in ('main', 'back'):
        q = P[k]; x, y, w, h = q['x'] + 2 * W.SHIFT, q['y'], q['width'], q['height']; n, f = SIDE[k]
        ref = np.concatenate([A[y:y + h, x - f:x - n], A[y:y + h, x + w + n:x + w + f]], 1)
        ws = stats(np.ascontiguousarray(ref[..., :3]), ref[..., 3] > 0)
        g = np.asarray(Image.open(os.path.join(GD, 'original', q['file'])).convert('RGB'))
        mg = ~((g[..., 0] > 215) & (g[..., 1] < 60) & (g[..., 2] > 215))
        gs = stats(g, mg)
        Lg = cv2.cvtColor(g, cv2.COLOR_RGB2LAB).astype(np.float32)
        acc = np.zeros_like(Lg); wsum = np.zeros(g.shape[:2], np.float32)
        for c, m in classes(g).items():
            if c not in gs or c not in ws: continue
            wt = cv2.GaussianBlur((m & mg).astype(np.float32), (0, 0), 1.5)
            (mg_, sg_), (mw, sw) = gs[c], ws[c]
            t = Lg.copy()
            t[..., 0] = (Lg[..., 0] - mg_[0]) * np.clip(sw[0] / sg_[0], 0.85, 1.2) + mw[0]
            t[..., 1:] = Lg[..., 1:] - mg_[1:] + mw[1:]
            acc += t * wt[..., None]; wsum += wt
            print('%s gate %-4s L %.1f -> %.1f' % (k, c, mg_[0], mw[0]))
        wf = np.clip(wsum, 0, 1)[..., None]
        res = np.where(wsum[..., None] > 0, acc / np.maximum(wsum[..., None], 1e-6), Lg)
        rgb = cv2.cvtColor(np.clip(Lg * (1 - wf) + res * wf, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
        rgb[~mg] = (255, 0, 255)
        Image.fromarray(rgb).save(os.path.join(GD, q['file']))


if __name__ == '__main__':
    main()
