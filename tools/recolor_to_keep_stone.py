#!/usr/bin/env python3
"""Recolour a building's stone to the keep's golden sandstone (taken from the Kingsguard hall art), leaving slate,
gold, timber, iron and glass alone. Stone = warm, fairly saturated, not too dark, not wood-brown, not gold.
Per-channel histogram match of the stone pixels onto the Kingsguard stone, blended 85% so the original shading
and texture survive.     python3 tools/recolor_to_keep_stone.py IN OUT [x0,y0,x1,y1 ...]   (boxes where timber/iron is kept)"""
import sys, numpy as np
from PIL import Image
from scipy import ndimage
ref = np.array(Image.open('art/source/keep/kingsguard/kingsguard_hall_joined.png').convert('RGBA')).astype(np.float32)
src = np.array(Image.open(sys.argv[1]).convert('RGBA')).astype(np.float32)


def stone_mask(a):
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    mx = a[..., :3].max(-1); mn = a[..., :3].min(-1)
    warm = (r > g) & (g >= b - 5) & (al > 0)
    bright = r > 90
    gold = (r > 190) & (g > 150) & (b < 80) & ((g - b) > 110)             # gilt bands: saturated yellow
    return warm & ~gold


import cv2
ms, mr = stone_mask(src), stone_mask(ref)
_l = cv2.cvtColor(src[..., :3].astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
# timber (door planks, belfry beam): darker and more saturated than any stone -> keep it
wood_ = (_l[..., 0] < 150) & (np.hypot(_l[..., 1] - 128, _l[..., 2] - 128) > 38)
# timber is protected only inside the boxes given on the command line (x0,y0,x1,y1 ...), e.g. the door and beams
boxes = [tuple(map(int, b.split(','))) for b in sys.argv[3:]]
prot = np.zeros(wood_.shape, bool)
for (x0, y0, x1, y1) in boxes:
    prot[y0:y1, x0:x1] = wood_[y0:y1, x0:x1] | (_l[y0:y1, x0:x1, 0] < 60)
prot = ndimage.binary_closing(prot, iterations=1)
ms &= ~prot
lab_s = cv2.cvtColor(src[..., :3].astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
lab_r = cv2.cvtColor(ref[..., :3].astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
lab_o = lab_s.copy()
for c in range(3):                      # L keeps 70% of its own shading; a/b (the hue) are fully matched
    s_ = lab_s[..., c][ms]; r_ = np.sort(lab_r[..., c][mr])
    q = np.argsort(np.argsort(s_)) / max(len(s_) - 1, 1)
    m_ = r_[(q * (len(r_) - 1)).astype(int)]
    k = 0.7 if c == 0 else 1.0
    lab_o[..., c][ms] = k * m_ + (1 - k) * s_
out = src.copy()
out[..., :3] = cv2.cvtColor(np.clip(lab_o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)
w = ndimage.gaussian_filter(ms.astype(np.float32), 0.8)[..., None]
res = src.copy(); res[..., :3] = out[..., :3] * w + src[..., :3] * (1 - w)
res[..., 3] = src[..., 3]
Image.fromarray(np.clip(res, 0, 255).astype(np.uint8), 'RGBA').save(sys.argv[2])
print('stone px', int(ms.sum()), 'mean before', src[ms][:, :3].mean(0).round(), 'after', res[ms][:, :3].mean(0).round(),
      'kingsguard', ref[mr][:, :3].mean(0).round())
