#!/usr/bin/env python3
"""Ground v2: the user's Castle Ground Assets (art/source/ground/castle_ground), as approved in the previews
(tools/ground_v2_preview.py close-ups, tools/ground_v2_overview.py whole map).

Called by tools/build_ground.py with the finished v1 ground (paving, kerbs, the stone avenue) and the paved mask; the
grass is replaced, the paving kept. Chunks are written at 2x world resolution (2048 px per 1024 world px) so every
tile pixel shows on the 1920x1080 screen; World.gd scales them to their world size.

  grass     sunlit / shaded meadow tiles (three each, mixed by smooth noise so no repeat shows), their tone shapes
            softened into gradients, fine marks kept; vivid saturated greens (user: not pale, not lime)
  shade     large natural warped shapes across the whole land, wide smooth blends; a light extra hint at wall feet
            and building bases
  light     very broad warm sun / cool shade
  earth     worn earth where paths meet buildings, ragged edge
  blades    a dense layer of short blades leaning with one smooth wind field, each with its own bend; colours from
            the grass under it (darker root, lighter tip)
Everything is a function of world position (global fields, hashed per-cell seeds), so chunks meet without seams.
"""
import json, os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'art/source/ground/castle_ground/Ground-Tiles')
S = 2                     # output px per world px
Q = 4                     # world px per field px (smooth global fields)


def _wblur(t, sig):
    p = int(sig * 3) + 2
    return cv2.GaussianBlur(np.pad(t, ((p, p), (p, p), (0, 0)), mode='wrap'), (0, 0), sig)[p:-p, p:-p]


def _tile(name, target, amp):
    t = np.array(Image.open(os.path.join(A, name)).convert('RGB')).astype(np.float32)
    lo = _wblur(t, 16); fine = t - _wblur(t, 2.5)
    edge = np.abs(t - lo).mean(-1, keepdims=True); mark = np.abs(fine).mean(-1, keepdims=True)
    t = lo + fine * np.clip((mark - 0.5 * edge) / 4, 0, 1) * 1.3
    m = t.reshape(-1, 3).mean(0)
    return np.clip(np.array(target, np.float32) + (t - m) * amp, 0, 255)


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def build(g8, paved, L, B, paths, out_dir, CH=1024):
    WH, WW = g8.shape[:2]
    qh, qw = WH // Q + 2, WW // Q + 2
    SUN = [_tile(f'0{i}-Sunlit-Meadow-{i}.png', (112, 178, 46), 2.0) for i in (1, 2, 3)]
    SHD = [_tile(f'0{i + 3}-Shaded-Grass-{i}.png', (58, 124, 40), 1.8) for i in (1, 2, 3)]
    EAR = [_tile('07-Worn-Earth-1.png', (196, 156, 92), 1.2), _tile('08-Worn-Earth-2.png', (196, 156, 92), 1.2)]

    def noise(cell, seed):
        r = np.random.RandomState(seed); c = max(1, cell // Q)
        a = r.rand(qh // c + 4, qw // c + 4).astype(np.float32)
        return cv2.resize(a, (a.shape[1] * c, a.shape[0] * c), interpolation=cv2.INTER_CUBIC)[c:c + qh, c:c + qw]

    def warped(cell, seed, amp):
        n = noise(cell, seed)
        wx = (noise(cell * 2, seed + 40) - 0.5) * amp / Q; wy = (noise(cell * 2, seed + 41) - 0.5) * amp / Q
        gx, gy = np.meshgrid(np.arange(qw, dtype=np.float32), np.arange(qh, dtype=np.float32))
        return cv2.remap(n, gx + wx, gy + wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # masks at field resolution
    pm = cv2.resize(paved.astype(np.uint8), (qw, qh), interpolation=cv2.INTER_AREA) > 0
    bm = np.zeros((qh, qw), np.uint8)
    for b in B.values():
        for poly in b.get('collision', []):
            cv2.fillPoly(bm, [(np.array(poly) / Q).astype(np.int32)], 1)
    wm = np.zeros((qh, qw), np.uint8)
    for c in L['chunks']:
        if not c.get('wall'): continue
        a = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y']))).split()[-1])
        a = cv2.resize((a > 0).astype(np.uint8), (max(1, a.shape[1] // Q), max(1, a.shape[0] // Q)), interpolation=cv2.INTER_NEAREST)
        x, y = c['x'] // Q, c['y'] // Q; hh, ww = min(a.shape[0], qh - y), min(a.shape[1], qw - x)
        wm[y:y + hh, x:x + ww] |= a[:hh, :ww]
    dist = lambda m: cv2.distanceTransform((1 - (m > 0)).astype(np.uint8), cv2.DIST_L2, 5) * Q
    dP, dB, dW = dist(pm), dist(bm), dist(wm)

    land = warped(1700, 3, 2600) * 0.65 + warped(700, 4, 900) * 0.35
    shade = (land - 0.5) * 1.5 + 0.5 + 0.22 * np.exp(-dW / 200) + 0.16 * np.exp(-dB / 120)
    F = {
        'k': _smooth(shade, 0.40, 0.72),
        'lit': _smooth(noise(4200, 11) * 0.8 + noise(1800, 12) * 0.2, 0.25, 0.75),
        'mix1': _smooth(noise(1300, 31), 0.35, 0.65), 'mix2': _smooth(noise(1100, 32), 0.35, 0.65),
        'earth': np.exp(-dB / 45) * np.exp(-dP / 30) * (~pm) + (noise(60, 5) - 0.5) * 0.25,
        'wind': (noise(900, 21) - 0.5) * 1.1 + 0.35, 'gust': noise(240, 22),
        'solid': ((bm > 0) | pm).astype(np.float32),
    }
    # sway mask for shaders/grass_wind.gdshader: grass = 1; paving, building footprints and worn earth = 0, the
    # paving edge pulled back a few px so moving grass never drags stone pixels
    pv4 = cv2.resize(paved.astype(np.uint8), (qw, qh), interpolation=cv2.INTER_AREA) > 0
    grass = ~(cv2.dilate(pv4.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & (bm == 0) & (np.clip((F['earth'] - 0.40) / 0.05, 0, 1) < 0.5)
    sm = cv2.GaussianBlur(grass.astype(np.float32), (0, 0), 1.0)
    Image.fromarray((np.clip(sm, 0, 1) * 255).astype(np.uint8)[:WH // Q, :WW // Q]).save(os.path.join(out_dir, 'sway_mask.png'))
    # fine ragged noise for the earth edge (tileable, sampled by world position)
    rn = np.random.RandomState(6).rand(64, 64).astype(np.float32)
    rn = cv2.resize(np.tile(rn, (3, 3)), (64 * 3 * 7, 64 * 3 * 7), interpolation=cv2.INTER_CUBIC)[448:896, 448:896]

    def field(name, X, Y):      # sample a global field at world coords (float arrays)
        return cv2.remap(F[name], (X / Q).astype(np.float32), (Y / Q).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def tsample(t, U, V):
        n = t.shape[0]
        return cv2.remap(t, (U % n).astype(np.float32), (V % n).astype(np.float32), cv2.INTER_NEAREST, borderMode=cv2.BORDER_WRAP)

    BC = 64                     # blade seeding cell (world px)
    DENS = 4 / 34               # blades per world px^2 (as the approved close-up)
    chunks = []
    for cy in range(0, WH, CH):
        for cx in range(0, WW, CH):
            w, h = min(CH, WW - cx), min(CH, WH - cy)
            OW, OH = w * S, h * S
            u, v = np.meshgrid(np.arange(OW, dtype=np.float32), np.arange(OH, dtype=np.float32))
            X, Y = cx + (u + 0.5) / S, cy + (v + 0.5) / S
            U, V = cx * S + u, cy * S + v                                  # tile px (1 tile px = 1 output px)
            m1, m2 = field('mix1', X, Y)[..., None], field('mix2', X, Y)[..., None]
            sun = (tsample(SUN[0], U, V) * (1 - m1) + tsample(SUN[1], U + 371, V + 113) * m1) * (1 - m2) + tsample(SUN[2], U + 157, V + 641) * m2
            shd = (tsample(SHD[0], U + 300, V + 170) * (1 - m1) + tsample(SHD[1], U + 59, V + 487) * m1) * (1 - m2) + tsample(SHD[2], U + 733, V + 29) * m2
            k = field('k', X, Y)[..., None]
            g = sun * (1 - k) + shd * k
            lum = g.mean(-1, keepdims=True); g = lum + (g - lum) * 1.2
            g = np.clip((g - 110) * 1.08 + 110, 0, 255)
            e = field('earth', X, Y) + (rn[(V.astype(int) // 3) % 448, (U.astype(int) // 3) % 448] - 0.5) * 0.18
            e = np.clip((e - 0.45) / 0.03, 0, 1)[..., None]
            if e.any():
                ea = tsample(EAR[0], U, V); g = g * (1 - e) + ea * e
            lit = field('lit', X, Y)[..., None]
            g = g * (np.array([0.90, 0.94, 0.97], np.float32) * (1 - lit) + np.array([1.05, 1.04, 0.95], np.float32) * lit)
            g = np.ascontiguousarray(np.clip(g, 0, 255))
            # blades (cells overlapping the chunk plus a margin, seeded per cell -> seamless)
            base = g.copy(); solid = field('solid', X, Y) > 0.5
            wind, gust = field('wind', X, Y), field('gust', X, Y)
            pts_all = []
            for gy in range((cy - 8) // BC, (cy + h + 8) // BC + 1):
                for gx in range((cx - 8) // BC, (cx + w + 8) // BC + 1):
                    r = np.random.RandomState((gx * 73856093 ^ gy * 19349663 ^ 1234567) % (2 ** 31 - 1))
                    n = r.poisson(DENS * BC * BC)
                    pts_all.append(np.column_stack([gx * BC + r.uniform(0, BC, n), gy * BC + r.uniform(0, BC, n), r.rand(n, 6)]))
            P = np.concatenate(pts_all); P = P[np.argsort(P[:, 1])]
            for bx, by, r0, r1, r2, r3, r4, r5 in P:
                x, y = (bx - cx) * S, (by - cy) * S
                xi, yi = int(min(max(x, 0), OW - 1)), int(min(max(y, 0), OH - 1))
                if x < -24 or y < -4 or x > OW + 24 or y > OH + 24: continue
                if solid[yi, xi] or e[yi, xi, 0] > 0.5: continue
                c = base[yi, xi]
                Ln = (5 + r0 * 6) * S * (0.8 + 0.5 * gust[yi, xi])
                a0 = wind[yi, xi] + (r1 - 0.5) * 0.7; bend = wind[yi, xi] * 0.6 + (r2 - 0.5) * 0.5
                root = c * (0.70 + r3 * 0.12); tip = np.minimum(c * (1.12 + r4 * 0.18) + 6, 255)
                pp = [(x + np.sin(a0 + bend * t) * Ln * t, y - np.cos(a0 + bend * t) * Ln * t) for t in (0, .34, .67, 1)]
                for kk in range(3):
                    col = root * (1 - (kk + .5) / 3) + tip * ((kk + .5) / 3)
                    cv2.line(g, (int(pp[kk][0] * 4), int(pp[kk][1] * 4)), (int(pp[kk + 1][0] * 4), int(pp[kk + 1][1] * 4)),
                             tuple(float(vv) for vv in col), max(1, int(2.0 - kk * 0.5)), cv2.LINE_AA, shift=2)
            # paving (the v1 ground) on top, upscaled
            pv = cv2.resize(g8[cy:cy + h, cx:cx + w], (OW, OH), interpolation=cv2.INTER_CUBIC).astype(np.float32)
            pmk = cv2.resize(paved[cy:cy + h, cx:cx + w].astype(np.float32), (OW, OH), interpolation=cv2.INTER_LINEAR)
            pmk = cv2.GaussianBlur(pmk, (0, 0), 0.8)[..., None]
            out = np.clip(g * (1 - pmk) + pv * pmk, 0, 255).astype(np.uint8)
            Image.fromarray(out).save(os.path.join(out_dir, 'g_%d_%d.webp' % (cx, cy)), quality=86, method=4)
            chunks.append([cx, cy])
        print('  ground v2 row', cy, flush=True)
    return chunks
