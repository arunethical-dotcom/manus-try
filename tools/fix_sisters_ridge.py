#!/usr/bin/env python3
"""Sister's apartment: the west hip ridge broke where it meets the turret (its lower end was drawn ~10 px to the
west of the line and steeper). The ridge is redrawn as one straight line: a band of the clean ridge above
(rows 760..835) is copied down along the ridge's own direction (13.3 px west per 15 px down) to the turret's edge.
Edits art/source/keep/sisters_apartment.png in place (game copy refreshed by tools/build_sisters_apartment.py)."""
import os, numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'art/source/keep/sisters_apartment.png')
im = np.array(Image.open(P).convert('RGBA')).astype(np.float32)
H, W = im.shape[:2]
SLOPE = -13.3 / 15                       # dx per dy along the ridge
c = lambda y: 527 + SLOPE * (y - 615)    # ridge centre line
TOWER_X = 296                            # turret's east edge: nothing west of it changes
HALF_L, HALF_R = 26, 14                 # band: ridge + its old misplaced lower end (west); tiles east untouched
STEP, DX = 105, -93                      # one copy, 105 rows down = 93 px west: 5 whole ridge segments (21 rows each)
                                         # along the ridge line, in whole pixels - joints stay evenly spaced, no blur
out = im.copy()
for y in range(812, 905):
    sy = y - STEP
    hr = 27 if 836 <= y < 868 else (20 if y < 836 else HALF_R)   # the old segment's end cap sticks out east here
    for x in range(TOWER_X, int(c(y)) + hr + 1):
        d = x - c(y)
        lim = hr if d > 0 else HALF_L
        d = abs(d)
        if d > lim: continue
        px = im[sy, x - DX]                # from the clean original ridge higher up
        w = 1.0 if d < lim - 3 else (lim - d) / 3
        w *= min(1.0, (y - 811) / 6)       # soft start
        out[y, x] = px * w + out[y, x] * (1 - w)
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').save(P)
print('ridge rebuilt')
