"""Even out the battlements of the HD half wall: every merlon in a straight run gets the same (mirrored) shape and the
gaps between them become equal. First and last merlon of each run stay where they are.

  python3 merlons.py in.png out.png
"""
import sys
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
I = np.asarray(Image.open(sys.argv[1])).copy()
F = I.astype(np.int16)
A = F[..., 3] > 128
WALK = (F[..., 1] < 190) & ((F[..., 0] - F[..., 2]) < 75)

# row: (name, sample row through the merlons, kind) - 'out' = sky behind the gaps, 'in' = wall-walk behind the gaps
ROWS = [('north outer', 895, 'out'), ('north inner', 1190, 'in'), ('south outer', 9905, 'out'), ('south inner', 10245, 'in')]


def blobs(ym, kind):
    m = A[ym] if kind == 'out' else (A[ym] & ~WALK[ym])
    d = np.diff(np.r_[0, m.astype(int), 0]); s = np.nonzero(d == 1)[0]; e = np.nonzero(d == -1)[0]
    out = []
    for a, b in zip(s, e):
        if out and a - out[-1][1] < 8: out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return out


def is_bg(y, x, kind):
    return (not A[y, x]) if kind == 'out' else (WALK[y, x] or not A[y, x])


def slab_period(x0, x1, y0, y1):
    p = F[y0:y1, x0:x1, :3].mean((1, 2)); p = p - p.mean()
    best, bp = -1e9, 60
    for k in range(40, 110):
        c = (p[:-k] * p[k:]).mean()
        if c > best: best, bp = c, k
    return bp


for name, ym, kind in ROWS:
    bl = blobs(ym, kind)
    lo, hi = (100, 128) if kind == 'out' else (88, 110)
    runs, cur = [], []
    for a, b in bl:
        w = b - a
        if w < 30: continue                      # specks (moss, cracks) - not a merlon, not a break
        if lo <= w <= hi and (not cur or a - cur[-1][1] < 200):
            cur.append((a, b))
        else:
            if len(cur) >= 4: runs.append(cur)
            cur = [(a, b)] if lo <= w <= hi else []
    if len(cur) >= 4: runs.append(cur)
    for run in runs:
        cs = np.array([(a + b) / 2 for a, b in run]); n = len(run)
        pitch = (cs[-1] - cs[0]) / (n - 1); new = cs[0] + pitch * np.arange(n)
        ws = np.array([b - a for a, b in run]); W = int(np.median(ws)) | 1
        # rows: merlon top yt, coping start yc (in the gaps), merlon bottom ymb
        mid = [int(c) for c in cs[n // 2 - 1:n // 2 + 2]]
        yt = min(next(y for y in range(ym, ym - 200, -1) if is_bg(y, c, kind)) for c in mid) + 1
        gx = [int((run[i][1] + run[i + 1][0]) / 2) for i in range(n - 1)]
        yc = int(np.median([next(y for y in range(ym, ym + 200) if not is_bg(y, x, kind)) for x in gx]))
        mc = np.concatenate([np.arange(a + 6, b - 6) for a, b in run]); gc = np.concatenate([np.arange(run[i][1] + 3, max(run[i][1] + 4, run[i + 1][0] - 3)) for i in range(n - 1)])
        ymb = None
        for y in range(yc + 12, yc + 140):
            if all(np.abs(F[y + k, mc, :3].mean(0) - F[y + k, gc, :3].mean(0)).sum() < 30 for k in range(4)):
                ymb = y; break
        ymb = ymb or yc + 45
        y0 = yt - 4
        # template: the merlon closest to the median width, made symmetric (left half mirrored)
        t = min(range(n), key=lambda i: abs(ws[i] - W) + 0.01 * abs(i - n // 2))
        a, b = run[t]; c = (a + b) // 2; h2 = W // 2 + 4
        T = I[y0:ymb, c - h2:c + h2 + 1].copy()
        Tm = np.zeros(T.shape[:2], bool)
        for yy in range(T.shape[0]):
            y = y0 + yy
            for xx in range(T.shape[1]):
                x = c - h2 + xx
                if y < yc: Tm[yy, xx] = not is_bg(y, x, kind)
                else: Tm[yy, xx] = abs(x - c) <= W // 2 + 2
        half = h2
        T[:, half + 1:] = T[:, :half][:, ::-1]; Tm[:, half + 1:] = Tm[:, :half][:, ::-1]
        # background of the band
        xa, xb = run[0][0] - 3, run[-1][1] + 3
        band = I[y0:ymb, xa:xb].copy()
        if kind == 'in':
            P = slab_period(xa, xb, yt - 170, yt - 6)
            while P < (yc - y0) + 4: P *= 2
            band[: yc - y0] = I[y0 - P:yc - P, xa:xb]
        else:
            band[: yc - y0] = 0
        # gaps below the coping line: the original gap material, stretched to the new gap width
        old_edges = [(run[i][1], run[i + 1][0]) for i in range(n - 1)]
        for i in range(n - 1):
            ga, gb = old_edges[i]
            na, nb = int(round(new[i] + W / 2)), int(round(new[i + 1] - W / 2))
            if gb - ga < 2 or nb - na < 2: continue
            src = Image.fromarray(I[yc:ymb, ga:gb]).resize((nb - na, ymb - yc), Image.LANCZOS)
            band[yc - y0:, na - xa:nb - xa] = np.asarray(src)
        # merlons at the new, even positions
        for i in range(n):
            x0 = int(round(new[i])) - h2 - xa
            for yy in range(T.shape[0]):
                for xx in np.nonzero(Tm[yy])[0]:
                    X = x0 + xx
                    if 0 <= X < band.shape[1]: band[yy, X] = T[yy, xx]
        I[y0:ymb, xa:xb] = band
        print('%-12s run x %5d-%5d: %2d merlons, pitch %.1f (was %d-%d), rows %d-%d-%d' %
              (name, xa, xb, n, pitch, int(np.diff(cs).min()), int(np.diff(cs).max()), yt, yc, ymb))

Image.fromarray(I).save(sys.argv[2])
