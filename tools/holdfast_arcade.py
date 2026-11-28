#!/usr/bin/env python3
# SUPERSEDED by tools/holdfast_courtyard.py (the user drew the whole courtyard as one piece).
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
# ---- one brick for the whole castle: the arcade's own small bricks are replaced by the castle's paving brick
# (clean patch base[1080:1264, 1050:1700], 8 courses of 23 px), shaded like a wall face; columns, arch rings and the
# gold work keep the arcade's drawing
PAVE = base[1080:1264, 1050:1700, :3].copy()
def brick(h, w, oy=0, ox=0, k=0.92):
    t = np.tile(PAVE, (h // PAVE.shape[0] + 2, w // PAVE.shape[1] + 2, 1))
    return t[oy:oy + h, ox:ox + w] * k
Ha, Wa = rgb.shape[:2]
arch_row = int(Ha * 0.82)
segs = np.nonzero(stone[arch_row])[0]
runs = np.split(segs, np.nonzero(np.diff(segs) > 1)[0] + 1)
runs = [r_ for r_ in runs if len(r_) >= 4]
rail = [y for y in range(int(Ha * 0.35), int(Ha * 0.7)) if gold[y].mean() > 0.6]
rail_y = rail[0] if rail else int(Ha * 0.5)
keep = gold | glass | dark | ~m
colm = np.zeros_like(m)
mid = len(runs) // 2
for i, r_ in enumerate(runs):
    tall = i in (0, mid, len(runs) - 1)
    colm[(0 if tall else rail_y):, r_[0]:r_[-1] + 1] = True
vous = ndimage.binary_dilation(dark, structure=np.ones((9, 9)), iterations=1) & ~dark
nearg = ndimage.binary_dilation(gold, iterations=2)
wallp = stone & ~colm & ~vous & ~nearg
shade_lo = ndimage.gaussian_filter(lum, 12) / max(ndimage.gaussian_filter(lum, 12)[stone].mean(), 1)
B_ = brick(Ha, Wa, 5, 0) * np.clip(shade_lo, 0.8, 1.1)[..., None]
rgb[wallp] = B_[wallp]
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
PS = 1.0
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

# ---------------------------------------------------------------- the courtyard closed on the south, west and east
# The arcade is the courtyard face of the north range. The other three sides get walls too: the courtyard floor
# (cobbles, sunk below the roofs, in shade) lies in front of the arcade; the west and east walls are seen from above
# as coping with merlons along their inner edge; the south wall shows its parapet face (scroll band + merlons) to
# the camera, like the arcade's. Sun from the south-west: the west and south walls throw shade onto the floor.
rng = np.random.default_rng(5)
CW = 16                                         # wall-top width (W/E walls)
DEPTH = 150                                     # visible courtyard floor, arcade foot -> south wall
FX0, FX1, FY0, FY1 = X0, X1, Y1, Y1 + DEPTH
# floor: cobbles in the castle's paving tones, darker (sunk, shaded)
pav = base[FY1 + 60:FY1 + 140, X0:X1, :3].reshape(-1, 3)
pav = pav[(pav.max(1) - pav.min(1) < 90) & (pav.mean(1) > 120)].mean(0)
fh, fw = FY1 - FY0, FX1 - FX0
yy, xx = np.mgrid[0:fh, 0:fw]
floor = brick(fh, fw, 9, 40, 1.0)
shade = 0.86 * np.ones((fh, fw))
shade *= 1 - 0.30 * np.exp(-xx / 40.0)                       # west wall's shade
shade *= 1 - 0.35 * np.exp(-(fh - 1 - yy) / 26.0)            # south wall's shade
shade *= 1 - 0.20 * np.exp(-yy / 14.0)                       # foot of the arcade
floor *= shade[..., None]
floor = floor * 0.95 + np.array([90, 66, 70]) * 0.05           # faint cool shadow tint
out[FY0:FY1, FX0:FX1, :3] = np.clip(floor, 0, 255); out[FY0:FY1, FX0:FX1, 3] = 255
# well in the middle of the court (plan: courtyard well)
wc, wr = ((FX0 + FX1) // 2, FY0 + DEPTH // 2 + 4), 26
WY, WX = np.mgrid[0:out.shape[0], 0:out.shape[1]]
dd = np.hypot((WX - wc[0]), (WY - wc[1]) * 1.6)
ring_ = (dd < wr) & (dd >= wr - 5)
out[(dd < wr + 3) & (dd >= wr), :3] *= 0.6
out[ring_, :3] = np.array([196, 170, 160]) * (0.85 + 0.15 * ((WY[ring_] - wc[1]) < 0))[:, None]
out[dd < wr - 5, :3] = np.array([30, 40, 52])
face = (np.abs(WX - wc[0]) < wr) & (WY > wc[1]) & (WY < wc[1] + 8) & (dd >= wr - 0.5) & (np.hypot(WX - wc[0], (WY - 8 - wc[1]) * 1.6) < wr)
out[face, :3] = np.array([150, 120, 116])
# west and east walls: drawn the way this art draws every other wall seen end-on from above - a continuous column
# of the gold coping blocks (tile cut from the west wall walk, base x 456..481, one block = 27 px), with the
# stepped shadow it throws to the east
TILE = base[703:730, 456:482].copy()
CW = TILE.shape[1]
for xa in (FX0 - CW, FX1):
    ya, yb = Y0, FY1 - mh + 4
    for y in range(ya, yb, TILE.shape[0]):
        t = TILE[:min(TILE.shape[0], yb - y)]
        out[y:y + t.shape[0], xa:xa + CW] = t
    # stepped shadow to the east (onto the court for the west wall, onto the roof for the east wall)
    sx = xa + CW
    for y in range(ya + 6, yb):
        k = 10 if ((y - ya) % 27) < 14 else 6
        out[y, sx:sx + k, :3] *= 0.74
# south wall: its parapet face toward the camera
PS2 = 1.0
band = np.array(Image.fromarray(base[572:611, 1050:1400].astype(np.uint8), 'RGBA')).astype(np.float32)
mer = np.array(Image.fromarray(base[540:573, 1080:1108].astype(np.uint8), 'RGBA')).astype(np.float32)
mh, mw = mer.shape[:2]; bh = band.shape[0]; PH = bh + mh
mr, mg, mb = mer[..., 0], mer[..., 1], mer[..., 2]
mer_m = (mr > 120) & (mr - mb > 60) | (mer.mean(2) < 60)
SP = np.zeros((PH, FX1 - FX0 + 2 * CW, 4), np.float32)  # spans both side walls
for x in range(0, SP.shape[1], band.shape[1]):
    seg = band[:, :min(band.shape[1], SP.shape[1] - x)]
    SP[mh:PH, x:x + seg.shape[1]] = seg; SP[mh:PH, x:x + seg.shape[1], 3] = 255
n_s = round((SP.shape[1] - mw) / 37) + 1
for x in np.linspace(1, SP.shape[1] - mw - 1, n_s).round().astype(int):
    t = SP[0:mh, x:x + mw]; t[mer_m] = mer[mer_m]; t[mer_m, 3] = 255
sy0, sx0 = FY1 - mh, FX0 - CW
reg = out[sy0:sy0 + PH, sx0:sx0 + SP.shape[1]]
sm = SP[..., 3] > 128
reg[sm] = SP[sm]
# its shadow on the roof to the east and a dark foot line on the roof
out[sy0 + PH:sy0 + PH + 2, sx0:sx0 + SP.shape[1], :3] = np.array([80, 58, 64])
ex = sx0 + SP.shape[1]
out[Y0 + mh:sy0 + PH, ex:ex + 10, :3] *= np.linspace(0.72, 1, 10)[None, :, None]
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(os.path.join(K, 'holdfast_v10_src.png'))
print('arcade fitted', (X0, Y0, X1, Y1))
