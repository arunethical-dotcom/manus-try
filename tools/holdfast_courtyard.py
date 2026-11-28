#!/usr/bin/env python3
"""Put the user's courtyard piece (art/source/keep/v10/courtyard.png: arcade, well, side walls, south parapet) into
the Holdfast source. Base: holdfast_v10_base.png -> holdfast_v10_src.png. Replaces tools/holdfast_arcade.py.
Fitted by width to the courtyard slot (x 1026..1717, top at y 713, just under the great tower's lower block);
red key fringe removed; cast shadow to the east and a contact shadow along the foot, like the other blocks."""
import os, numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(ROOT, 'art/source/keep/v10')
base = np.array(Image.open(os.path.join(K, 'holdfast_v10_base.png')).convert('RGBA')).astype(np.float32)
c = np.array(Image.open(os.path.join(K, 'courtyard.png')).convert('RGBA')).astype(np.float32)
al = c[..., 3]
ys, xs = np.nonzero(al > 200)
c = c[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
# premultiplied resize so the dark background doesn't bleed in
X0, X1, Y0 = 1026, 1717, 713
W = X1 - X0; H = round(c.shape[0] * W / c.shape[1])
a = c[..., 3:4] / 255
pm = np.dstack([c[..., :3] * a, c[..., 3:4]]).astype(np.uint8)
r = np.array(Image.fromarray(pm, 'RGBA').resize((W, H), Image.LANCZOS)).astype(np.float32)
A = r[..., 3]
rgb = np.where(A[..., None] > 1, r[..., :3] / np.maximum(A[..., None] / 255, 1e-3), 0)
m = A > 160
# red fringe on the outline: pull edge pixels that are redder than gold back to the dark outline colour
edge = m & ~ndimage.binary_erosion(m, iterations=2)
red = edge & (rgb[..., 0] > rgb[..., 1] * 1.9) & (rgb[..., 1] < 110)
rgb[red] = np.array([70, 40, 20])
out = base.copy()
mask = np.zeros(base.shape[:2], np.float32); mask[Y0:Y0 + H, X0:X1] = m
cast = np.zeros_like(mask); cast[Y0 + 12:Y0 + H + 8, X0 + 24:X1 + 24] = mask[Y0:Y0 + H - 4, X0:X1]
foot = np.zeros_like(mask); foot[Y0 + H - 6:Y0 + H + 10, X0 - 4:X1 + 8] = 1
sh = np.maximum(ndimage.gaussian_filter(cast, 5) * 0.34, ndimage.gaussian_filter(foot, 3) * 0.3) * (mask < 0.5)
out[..., :3] *= (1 - sh)[..., None]
reg = out[Y0:Y0 + H, X0:X1]
reg[m, :3] = rgb[m]; reg[m, 3] = 255
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(os.path.join(K, 'holdfast_v10_src.png'))
print('courtyard', (X0, Y0, X1, Y0 + H))
