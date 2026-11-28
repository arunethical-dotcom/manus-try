#!/usr/bin/env python3
"""Fit the user's courtyard arcade (art/source/keep/v10/arcade.png) into the Holdfast source so it reads as part of
the building, not a pasted panel:
  * its stone is graded to the same cream/rose sandstone as the castle's other wall faces (histogram matched,
    gold and glass left alone, gold toned to the castle's gold);
  * bricks get the castle's mortar colour; arch openings fall off into shadow toward the top;
  * a dark foot line where the wall meets the paving, a soft contact shadow under it, and the cast shadow to the
    east like the great tower's; a lit coping line along the top edge.
Base: holdfast_v10_base.png (joined quarters, previous arcade) -> holdfast_v10_src.png."""
import os, numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(ROOT, 'art/source/keep/v10')
base = np.array(Image.open(os.path.join(K, 'holdfast_v10_base.png')).convert('RGBA')).astype(np.float32)
arc = Image.open(os.path.join(K, 'arcade.png')).convert('RGBA')
al = np.array(arc)[..., 3]; ys, xs = np.nonzero(al > 128)
arc = arc.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
X0, Y0, X1, Y1 = 1052, 785, 1691, 1015
A = np.array(arc.resize((X1 - X0, Y1 - Y0), Image.LANCZOS)).astype(np.float32)
rgb = A[..., :3]; m = A[..., 3] > 128
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
lum = rgb.mean(2)
gold = (r > 150) & (g > 100) & (b < 110) & (r - b > 90)
glass = (b > r + 25) & (b > g + 10)
dark = lum < 70
stone = m & ~gold & ~glass & ~dark


def ref_pixels(region, pred):
    x = base[region][..., :3].reshape(-1, 3)
    return x[pred(x)]


# reference: the great tower's and gatehouse's wall faces (stone only)
refs = np.concatenate([
    ref_pixels((slice(690, 760), slice(1060, 1680)), lambda x: (x.max(1) - x.min(1) < 80) & (x.mean(1) > 110)),
    ref_pixels((slice(860, 930), slice(1800, 2050)), lambda x: (x.max(1) - x.min(1) < 80) & (x.mean(1) > 110)),
])
refg = ref_pixels((slice(640, 700), slice(1060, 1680)),
                  lambda x: (x[:, 0] > 150) & (x[:, 1] > 100) & (x[:, 2] < 110) & (x[:, 0] - x[:, 2] > 90))


def match(src_px, ref_px):
    out = np.empty_like(src_px)
    for c in range(3):
        s = src_px[:, c]; rr = np.sort(ref_px[:, c])
        q = np.argsort(np.argsort(s)) / max(len(s) - 1, 1)
        out[:, c] = rr[np.clip((q * (len(rr) - 1)).astype(int), 0, len(rr) - 1)]
    return out


rgb[stone] = 0.8 * match(rgb[stone], refs) + 0.2 * rgb[stone]
if len(refg) > 50:
    rgb[gold & m] = 0.6 * match(rgb[gold & m], refg) + 0.4 * rgb[gold & m]
# arch openings: darker toward the vault, a faint glimpse of floor at the foot
H, W = rgb.shape[:2]
yy = np.arange(H)[:, None] / H
rgb[dark & m] *= np.broadcast_to(0.75 + 0.45 * yy, (H, W))[dark & m][:, None]
# wall face slightly in shade like the other courtyard faces, darker at the foot
rgb[m] *= np.broadcast_to((0.93 - 0.06 * yy), (H, W))[m][:, None]
# lit coping along the top edge, dark foot line at the bottom
top = np.argmax(m, axis=0); bot = H - 1 - np.argmax(m[::-1], axis=0)
for x in range(W):
    if m[:, x].any():
        rgb[top[x], x] = rgb[top[x], x] * 0.4 + np.array([250, 230, 200]) * 0.6
        rgb[bot[x] - 1:bot[x] + 1, x] = np.array([70, 50, 52])
A[..., :3] = np.clip(rgb, 0, 255)

# parapet on top, like the castle's other blocks (great tower lower block): its gold scroll band and merlons, taken
# from the great tower's parapet in the same art, scaled 0.75 so the roof walk between it and the tower stays open
PS = 0.75
band = Image.fromarray(base[572:611, 1050:1400].astype(np.uint8), 'RGBA')
band = np.array(band.resize((round(350 * PS), round(39 * PS)), Image.LANCZOS)).astype(np.float32)
bh = band.shape[0]
mer = Image.fromarray(base[540:573, 1080:1108].astype(np.uint8), 'RGBA')
mer = np.array(mer.resize((round(28 * PS), round(33 * PS)), Image.LANCZOS)).astype(np.float32)
mh, mw = mer.shape[:2]
mr, mg, mb = mer[..., 0], mer[..., 1], mer[..., 2]
mer_m = (mr > 120) & (mr - mb > 60) | (mer.mean(2) < 60)                     # the gold block and its dark outline
PH = bh + mh
Wd = A.shape[1]
E2 = np.zeros((A.shape[0] + PH, Wd, 4), np.float32)
E2[PH:] = A
for x in range(0, Wd, band.shape[1]):
    seg = band[:, :min(band.shape[1], Wd - x)]
    E2[mh:PH, x:x + seg.shape[1]] = seg; E2[mh:PH, x:x + seg.shape[1], 3] = 255
n_m = round((Wd - mw) / (37 * PS)) + 1                     # merlons spread evenly, one on each end
for x in np.linspace(1, Wd - mw - 1, n_m).round().astype(int):
    t = E2[0:mh, x:x + mw]
    t[mer_m] = mer[mer_m]; t[mer_m, 3] = 255
A = E2
m = A[..., 3] > 128
Y0 -= PH

out = base.copy()
# shadows on the paving before the wall goes down: contact shadow under the foot, cast shadow to the east
sh = np.zeros(base.shape[:2], np.float32)
mask = np.zeros(base.shape[:2], np.float32); mask[Y0:Y1, X0:X1] = m
cast = np.zeros_like(mask); cast[Y0 + 10:Y1 + 6, X0 + 22:X1 + 22] = mask[Y0:Y1 - 4, X0:X1][:Y1 - Y0 - 4][:, :]  # east
contact = np.zeros_like(mask); contact[Y1 - 6:Y1 + 8, X0 - 4:X1 + 6] = 1
sh = np.maximum(ndimage.gaussian_filter(cast, 5) * 0.32, ndimage.gaussian_filter(contact, 3) * 0.35)
sh *= (mask < 0.5)
out[..., :3] *= (1 - sh)[..., None]
out[..., :3] = out[..., :3] * (1 - sh[..., None] * 0) + np.array([60, 40, 70]) * (sh[..., None] * 0.25)
reg = out[Y0:Y1, X0:X1]
reg[m] = A[m]
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(os.path.join(K, 'holdfast_v10_src.png'))
print('arcade fitted', (X0, Y0, X1, Y1))
