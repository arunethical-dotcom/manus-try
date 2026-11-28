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
# west curtain foot: the bottom-left quarter was drawn with the wall edge (and moat lip) 7 px further west than the
# top-left quarter, so the edge stepped at the quarter seam (y 1008). Rows below the seam are slid east by 7 px at
# the seam, easing to 0 over 220 rows; the slide fades out across x 225..250 and is held at 0 west of x 172
# (the moat spikes were already in line).
SEAM, SH, RUN = 1008, 7.0, 220
for y in range(SEAM, SEAM + RUN):
    d = SH * (1 - (y - SEAM) / RUN)
    if d < 0.25: break
    row = base[y].copy()
    xs = np.arange(100, 250, dtype=np.float32)
    k = np.clip((250 - xs) / 25, 0, 1) * np.clip((xs - 172) / 10, 0, 1)   # spikes (x < 172) stay put
    src = xs - d * k
    i0 = np.floor(src).astype(int); f = (src - i0)[:, None]
    base[y, 100:250] = row[i0] * (1 - f) + row[i0 + 1] * f
# tidy the seam rows at the wall foot: rebuild rows 998..1016 (x 170..262) from one brick course (23 px) higher,
# feathered into the bricks to the east, so the bond and the edge carry straight through
for y in range(998, 1017):
    w = np.clip((262 - np.arange(170, 262)) / 12, 0, 1)[:, None]
    base[y, 170:262] = base[y - 23, 170:262] * w + base[y, 170:262] * (1 - w)
# the top-left quarter outlines the wall foot with a dark line; carry it down the eased stretch below the seam
OUTL = base[990, 186, :3].copy()
for y in range(1017, 1240):
    row = base[y, 170:240, :3].mean(1)
    br = np.nonzero(row > 170)[0]
    if len(br) == 0: continue
    ex = 170 + br[0]
    if not 183 <= ex <= 189: continue
    base[y, ex - 1, :3] = OUTL
# the quarter seam across the west range roof (y ~995): one block of whole brick courses, x 172..360 (wall edge to
# the privy line), y 968..1034, replaced by a block from the same columns higher or lower on the same roof - the
# one whose surrounding 6 px ring matches best - so courses, bond and the wall edge run through unbroken
import cv2
BX0, BX1, BY0, BY1, B = 172, 349, 968, 1034, 6
g0 = base[..., :3].mean(2).astype(np.float32)
tgt = g0[BY0 - B:BY1 + B, BX0 - B:BX1 + B]
ring = np.ones(tgt.shape, np.float32); ring[B:-B, B:-B] = 0
col = g0[:, BX0 - B:BX1 + B]
res = cv2.matchTemplate(col, tgt, cv2.TM_SQDIFF, mask=ring)[:, 0]
ok = np.zeros_like(res, bool)
for y in range(len(res)):
    sy = y + B
    ok[y] = (sy + (BY1 - BY0) < 960 or sy > 1045) and 700 < sy < 1250
res = np.where(ok, res, np.inf)
sy = int(np.argmin(res)) + B
blk = base[sy:sy + (BY1 - BY0), BX0:BX1].copy()
w = np.ones((BY1 - BY0, BX1 - BX0))
for k in range(4):
    w[k] *= (k + 1) / 5; w[-1 - k] *= (k + 1) / 5; w[:, -1 - k] *= (k + 1) / 5
base[BY0:BY1, BX0:BX1] = blk * w[..., None] + base[BY0:BY1, BX0:BX1] * (1 - w[..., None])
print('west seam block from y', sy)
# premultiplied resize so the dark background doesn't bleed in
SCALE = 0.82                                   # of the slot width (user: a little smaller)
CXC, Y0 = (1026 + 1717) / 2, 722
W = round((1717 - 1026) * SCALE); X0 = round(CXC - W / 2); X1 = X0 + W
# clear the old arcade and its shadow out of the base: refill with the clean paving patch (rows 1080..1264 = 8
# courses of 23 px, same columns, so the brick bond carries straight through)
# The old arcade (and its shadow) still shows where the smaller courtyard doesn't cover it: two strips at the
# sides and the bottom. Each is refilled with roof paving copied from elsewhere on the roof, at the offset whose
# 6 px border ring matches the surroundings best (so brick bond and light carry straight through), then the
# copy's edges are feathered into place.
CYB = Y0 + round((1717 - 1026) * SCALE * 1010 / 1286)        # bottom of the new courtyard (approx.)
STRIPS = [(780, 1040, 1040, X0 + 6), (780, 1040, X1 - 6, 1730)]
g0 = base[..., :3].mean(2)
for (sy0, sy1, sx0, sx1) in STRIPS:
    if sy1 <= sy0 or sx1 <= sx0: continue
    B = 6
    ring = np.zeros((sy1 - sy0 + 2 * B, sx1 - sx0 + 2 * B), bool); ring[:] = True; ring[B:-B, B:-B] = False
    tgt = g0[sy0 - B:sy1 + B, sx0 - B:sx1 + B]
    import cv2
    res = cv2.matchTemplate(g0.astype(np.float32), tgt.astype(np.float32), cv2.TM_SQDIFF,
                            mask=ring.astype(np.float32))
    th, tw = tgt.shape
    yy_, xx_ = np.mgrid[0:res.shape[0], 0:res.shape[1]]
    ok = ((xx_ > 1745) | (xx_ + tw < 1020) | (yy_ > 1075)) & (yy_ + th < 1300) & (xx_ > 120) & (xx_ + tw < 2700) & (yy_ > 450)
    lo = ndimage.minimum_filter(g0, size=(th, tw), origin=(-(th // 2), -(tw // 2)))[:res.shape[0], :res.shape[1]]
    ok &= lo > 110
    res = np.where(ok, res, np.inf)
    ty0, tx0 = np.unravel_index(np.argmin(res), res.shape)
    best = (float(np.sqrt(res[ty0, tx0] / ring.sum())), ty0 - (sy0 - B), tx0 - (sx0 - B))
    d, dy, dx = best
    patch = base[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx, :3].copy()
    w = np.ones((sy1 - sy0, sx1 - sx0)); 
    for k in range(3): w[k, :] *= (k + 1) / 4; w[-1 - k, :] *= (k + 1) / 4; w[:, k] *= (k + 1) / 4; w[:, -1 - k] *= (k + 1) / 4
    base[sy0:sy1, sx0:sx1, :3] = patch * w[..., None] + base[sy0:sy1, sx0:sx1, :3] * (1 - w[..., None])
    print('strip', (sy0, sy1, sx0, sx1), 'from offset', (dy, dx), 'err', round(d, 1))
H = round(c.shape[0] * W / c.shape[1])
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
