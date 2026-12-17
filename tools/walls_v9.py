#!/usr/bin/env python3
"""Ring wall v9 (the user's painted wall, art/source/walls/v9) into the game, replacing the old ring.

Source: 19 pieces of the left half on magenta, 1 world px per px, placed by layout.json (which also gives the 11
towers: ground centre, courtyard door + approach point, wall-walk height 208.8). The right half is the left half
mirrored about world x = 5536 (layout's mirrored placements), then the whole ring shifted right by SHIFT. The two
gates (the user's 2x sprites, art/source/walls/v9_2x/gates) are drawn over it: the main gatehouse between the two
gate towers (tower 11 and its mirror) in the south, the back gate in the north middle stretch. Both passages are
open (the back one only while BACK_OPEN is True).

Geometry (screen = world px; ground points are where things stand):
  * wall stretches run straight between neighbouring tower centres (the north middle stretch joins tower 1 and its
    mirror); footprint half-width perpendicular to the stretch = (65 * |nx|, 28 * |ny|) as painted (a N-S stretch
    is 130 px wide, an E-W stretch 56 px deep); towers: ellipse rx 86, ry 50 round the ground centre
  * ground line of every wall pixel (draw order / fading) = the front-most footprint point under it whose wall
    reaches up to that pixel (stretches 260 px tall, towers 600)
  * wall-walk at 208.8: the walkway band of each stretch raised by that height, plus each tower's room; the walk
    colliders are the rim round it. The main gate splits the walk into a left and a right half;
    the back gate's passage (when open) runs under the north walkway.

Draw order: the wall is cut into small pieces (64 px columns x 24 px bands of ground line, data/wall_pieces.json:
[chunk x, chunk y, id, x0, y0, x1, y1 in the chunk, ground line]); the piece id is in the B channel of the depth
texture. World.gd puts each piece in the y-sorted depth group at its ground line, so trees, buildings and Kael
are in front of or behind each part of the wall as they stand.

Writes art/game/walls/hd/wall_<x>_<y>.png (2x: 1024 px per 512 world px, Lanczos from the 1x art),
art/game/walls/wall_<x>_<y>.png (1x, minimap), art/game/walls/depth_<x>_<y>.png, data/objmap.bin,
data/roommap.bin, and in data/layout.json: chunks, colliders, access, gates, walk_height, spawn, wall_footprint.

    python3 tools/walls_v9.py
"""
import glob, json, math, os
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import maximum_filter1d
from shapely.geometry import Polygon          # pip install shapely
from shapely.validation import make_valid

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/walls/v9')
CH = 512
SHIFT = 72                            # the whole ring moves right so its axis is the castle's (gate path, avenue, holdfast: x 5608)
MIRROR = 11072.0 + 2 * SHIFT          # x -> MIRROR - x (axis = MIRROR / 2 = 5608)
WALK = 208.8
# the two gates (the user's sprites, art/source/walls/v9_2x/gates, painted at 2x for the unshifted ring): drawn over
# the joined wall. 'open' = the arch opening in sprite px (x0, x1, y_top); 'back' = ground y of the passage's far end
GATE_DIR = os.path.join(ROOT, 'art/source/walls/v9_2x/gates')
# 'wall' = sprite rects (x0, x1, y0, y1) where the wall is shown instead of the gate, so the gate sits in the arcade
# without cutting it (the user: the cut was clearly visible). Main: the curtain arch's foot and its pilaster capital
# over the gatehouse column, both sides (mirrored). Back: only the portal and its two pilasters are kept; the wall's
# middle arch now springs from the gate's pilasters instead of being cut by the raised block above the gate.
GATES = {'main': {'open': (287, 552, 455), 'side': 'south', 'wall': [(40, 64, 389, 456), (42, 96, 454, 480)], 'mirror': True},
         'back': {'open': (68, 215, 343), 'side': 'north', 'wall': [(0, 57, 0, 302), (227, 284, 0, 302), (57, 227, 0, 372)]}}
# the back gate's passage: True = walkable (the Service Court stands 112 px clear of the wall, leaving a lane behind it)
BACK_OPEN = True


def gate_boxes():
    """world boxes of the gates: sprite x0, y0, x1, y1 and the opening x0, x1, y_top"""
    P = json.load(open(os.path.join(GATE_DIR, 'gate_placement.json')))
    out = {}
    for k, g in GATES.items():
        q = P[k]; x0 = (q['x'] + 2 * SHIFT) / 2; y0 = q['y'] / 2
        ox0, ox1, oy = g['open']
        out[k] = dict(file=q['file'], x2=q['x'] + 2 * SHIFT, y2=q['y'], box=(x0, y0, x0 + q['width'] / 2, y0 + q['height'] / 2),
                      open=(x0 + ox0 / 2, x0 + ox1 / 2, y0 + oy / 2), side=g['side'], wall=g.get('wall', []),
                      mirror=g.get('mirror', False))
    return out
TRX, TRY = 86, 50                     # tower footprint
WX, WY = 65, 28                       # stretch footprint half-widths (perpendicular, screen)
KX, KY = 50, 20                       # walkway half-widths
HW_, HT = 260, 600                    # how far up a stretch / a tower reaches
PCOL, PBAND = 64, 24                  # depth-sort pieces: column width, ground-line band


SRC2 = os.path.join(ROOT, 'art/source/walls/v9_2x')    # the same wall painted at 2x (used for the HD chunks)


def assemble(L, W, H, src=SRC, k=1):
    """the ring at k px per world px (k = 1: v9, k = 2: v9_2x), RGBA, with the two gates"""
    A = np.zeros((H * k, W * k, 4), np.uint8)
    for p in L['pieces']:
        a = np.asarray(Image.open(os.path.join(src, p['file'])).convert('RGB'))
        m = ~((a[..., 0] > 215) & (a[..., 1] < 60) & (a[..., 2] > 215))
        rgba = np.dstack([a, np.where(m, 255, 0).astype(np.uint8)])
        for x, y, img in ((p['x'] + SHIFT * k, p['y'], rgba), (p['mirrored_placement']['x'] + SHIFT * k, p['mirrored_placement']['y'], rgba[:, ::-1])):
            h, w = img.shape[:2]
            reg = A[y:y + h, x:x + w]; mm = img[..., 3] > 0; reg[mm] = img[mm]
    for g in gate_boxes().values():
        a = np.asarray(Image.open(os.path.join(GATE_DIR, g['file'])).convert('RGB'))
        m = ~((a[..., 0] > 215) & (a[..., 1] < 60) & (a[..., 2] > 215))
        sw = a.shape[1]
        for rx0, rx1, ry0, ry1 in g['wall']:
            m[ry0:ry1, rx0:rx1] = False
            if g['mirror']: m[ry0:ry1, sw - rx1:sw - rx0] = False
        x, y = g['x2'], g['y2']
        if k == 1:                                   # the 1x copy: half size, outline = any of the 4 px
            hh, ww = a.shape[0] // 2, a.shape[1] // 2
            a = np.asarray(Image.fromarray(a).resize((ww, hh), Image.LANCZOS))
            m = m[:hh * 2, :ww * 2].reshape(hh, 2, ww, 2).max(axis=(1, 3)); x, y = x // 2, y // 2
        h, w = a.shape[:2]
        reg = A[y:y + h, x:x + w]; reg[m, :3] = a[m]; reg[m, 3] = 255
    return A


def towers(L):
    out = []
    for t in L['towers']:
        c = (t['ground_center']['x'] + SHIFT, t['ground_center']['y']); d = dict(t['ground_door']); d['approach_x'] += SHIFT
        for side in ('left', 'right'):
            f = (lambda p: p) if side == 'left' else (lambda p: (MIRROR - p[0], p[1]))
            out.append(dict(id=t['tower_id'], side=side, c=f(c), approach=f((d['approach_x'], d['approach_y']))))
    return out


def stretches(T):
    by = {(t['side'], t['id']): t['c'] for t in T}
    S = []
    for side in ('left', 'right'):
        for i in range(1, 11):
            S.append((by[(side, i)], by[(side, i + 1)]))
    S.append((by[('left', 1)], by[('right', 1)]))            # north middle; the south middle is the gate
    return S


def band(p0, p1, hx, hy, dy=0.0):
    d = np.subtract(p1, p0); d = d / np.linalg.norm(d); n = np.array([-d[1], d[0]])
    w = math.hypot(hx * n[0], hy * n[1])
    pts = [np.add(p0, n * w), np.add(p1, n * w), np.subtract(p1, n * w), np.subtract(p0, n * w)]
    return np.array([[p[0], p[1] - dy] for p in pts])


def fill(mask, poly):
    cv2.fillPoly(mask, [np.round(poly).astype(np.int32)], 1)


def ellipse(mask, c, rx, ry, dy=0.0):
    cv2.ellipse(mask, (int(round(c[0])), int(round(c[1] - dy))), (int(rx), int(ry)), 0, 0, 360, 1, -1)


def polys(mask, cell=256, name='p'):
    """the mask as simple polygons, one per piece in each grid cell (no holes)"""
    out = []
    H, W = mask.shape
    for cy in range(0, H, cell):
        for cx in range(0, W, cell):
            sub = mask[cy:cy + cell + 2, cx:cx + cell + 2].astype(np.uint8)     # cells overlap: no slit between them
            if not sub.any(): continue
            cs, _ = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for k, c in enumerate(cs):
                if cv2.contourArea(c) < 4: continue
                # Godot drops a self-intersecting polygon without a word: keep only valid simple pieces
                pg = make_valid(Polygon([(float(q[0][0] + cx), float(q[0][1] + cy)) for q in c]).simplify(0.8))
                parts = [g for g in getattr(pg, 'geoms', [pg]) if isinstance(g, Polygon) and g.area >= 4]
                for j, g in enumerate(parts):
                    out.append({'sec': '%s_%d_%d_%d_%d' % (name, cx, cy, k, j), 'poly': [[round(x, 1), round(y, 1)] for x, y in list(g.exterior.coords)[:-1]]})
    return out


def main():
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    V = json.load(open(os.path.join(SRC, 'layout.json')))
    W, H = L['world']
    A = assemble(V, W, H)
    HD2 = None
    if os.path.exists(os.path.join(SRC2, 'layout.json')):       # the HD chunks come straight from the 2x painting
        HD2 = assemble(json.load(open(os.path.join(SRC2, 'layout.json'))), W, H, SRC2, 2)
        print('HD source: v9_2x (painted at 2x)')
        # the outline (draw order, fading, footprint checks) follows the 2x painting: a world px is wall if any of
        # its 4 px is
        a2 = HD2[..., 3].reshape(H, 2, W, 2).max(axis=(1, 3)) > 0
        new = a2 & (A[..., 3] == 0)
        A[new, :3] = HD2[::2, ::2, :3][new]
        A[..., 3] = np.where(a2, 255, 0)
    T = towers(V); S = stretches(T)

    # ---- footprints (ground plane) and the wall-walk (raised by WALK)
    FW = np.zeros((H, W), np.uint8); FT = np.zeros((H, W), np.uint8); WK = np.zeros((H, W), np.uint8)
    for p0, p1 in S:
        fill(FW, band(p0, p1, WX, WY)); fill(WK, band(p0, p1, KX, KY, WALK))
    for t in T:
        ellipse(FT, t['c'], TRX, TRY); ellipse(WK, t['c'], TRX - 14, TRY - 8, WALK)
    # the main gatehouse stands between the two gate towers, deeper than a stretch; both gates leave their passage open
    GB = gate_boxes()
    gx0, gy0, gx1, gy1 = GB['main']['box']; g11y = [t for t in T if t['id'] == 11][0]['c'][1]
    FW[int(g11y - WY):int(gy1 - 3), int(gx0):int(gx1)] = 1
    for k_, g in GB.items():
        if k_ == 'back' and not BACK_OPEN: continue
        ox0, ox1, _ = g['open']
        FW[int(g['box'][1]):int(g['box'][3]) + 4, int(ox0) + 3:int(ox1) - 2] = 0
    FW[FT > 0] = 0

    # ---- ground line of every wall pixel: the front-most footprint point under it that reaches up to it
    rows = np.arange(H, dtype=np.int32)[:, None]
    G = np.zeros((H, W), np.int32)
    for F, reach in ((FW, HW_), (FT, HT)):
        idx = np.where(F > 0, rows, -1).astype(np.int32)
        # max over [y, y + reach]: maximum_filter1d is centred, so shift by reach/2
        m = maximum_filter1d(idx, size=reach + 1, axis=0, origin=-(reach // 2), mode='constant', cval=-1)
        G = np.maximum(G, m)
    al = A[..., 3] > 0
    miss = al & (G <= 0)
    if miss.any():                      # anything taller than its reach (spires): the next footprint point below
        idx = np.where((FW | FT) > 0, rows, H + 1).astype(np.int32)
        nxt = np.minimum.accumulate(idx[::-1], axis=0)[::-1]
        G[miss] = nxt[miss]
    # on top of each stretch the footprint rule cannot tell the walkway from the parapets: the walkway floor (grey
    # slabs) stands at WALK, so its ground is y + WALK; on an E-W-ish stretch the parapet in front of the walkway
    # stands on the front edge and the one behind on the back edge; on a N-S-ish one both stand beside the walkway
    r_, g_, b_ = [A[..., i].astype(np.int16) for i in range(3)]
    grey = (np.abs(r_ - g_) < 14) & (np.abs(g_ - b_) < 16) & (r_ > 70) & (r_ < 200)
    for p0, p1 in S:
        poly = band(p0, p1, WX, WY, WALK)
        x0_, y0_ = np.floor(poly.min(0)).astype(int) - 2; x1_, y1_ = np.ceil(poly.max(0)).astype(int) + 2
        x0_, y0_ = max(0, x0_), max(0, y0_)
        m = np.zeros((y1_ - y0_, x1_ - x0_), np.uint8); fill(m, poly - [x0_, y0_]); m = m.astype(bool) & al[y0_:y1_, x0_:x1_]
        ys, xs = np.nonzero(m); ys = ys + y0_; xs = xs + x0_
        d = np.subtract(p1, p0); d = d / np.linalg.norm(d); n = np.array([-d[1], d[0]])
        if n[1] < 0: n = -n
        hgrd = math.hypot(WX * n[0], WY * n[1])                 # footprint half-width (perpendicular)
        gr = grey[ys, xs]
        out = (ys + WALK).astype(np.int32)
        if abs(n[1]) >= 0.5:
            s_ = ((xs - p0[0]) * n[0] + (ys + WALK - p0[1]) * n[1])   # perpendicular offset of the raised point
            # ground y of the centreline at this x, and the front / back edges
            t_ = np.clip(((xs - p0[0]) * d[0] + (ys + WALK - p0[1]) * d[1]), 0, np.linalg.norm(np.subtract(p1, p0)))
            cy_ = p0[1] + t_ * d[1]
            edge = hgrd * abs(n[1])
            out = np.where(gr, out, np.where(s_ > 0, cy_ + edge, cy_ - edge)).astype(np.int32)
        else:
            out = np.where(gr, out, out + 6)
        G[ys, xs] = out
    # inside a gate's passage (opening and floor) the ground line is the passage's far end, so Kael walking through
    # is drawn over the dark passage, and behind the gate once he is past it
    for k_, g in GB.items():
        if k_ == 'back' and not BACK_OPEN: continue
        ox0, ox1, oy = g['open']
        far = g11y - WY if k_ == 'main' else [t for t in T if t['id'] == 1][0]['c'][1] - WY
        ys0, ys1, xs0, xs1 = int(oy), int(math.ceil(g['box'][3])), int(ox0) + 2, int(ox1) - 1
        sub = al[ys0:ys1, xs0:xs1]
        G[ys0:ys1, xs0:xs1][sub] = int(far)
        g['far'] = int(far)
    # nothing stands further south than the foot of its own wall: clamp to the bottom of the vertical run of wall
    # pixels it belongs to (small gaps closed), so no sliver of wall is ever drawn over a tree or Kael in front
    run = cv2.morphologyEx(al.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 1), np.uint8)).astype(bool)
    bot = np.where(run, rows, -1).astype(np.int32)
    for y in range(H - 2, -1, -1):                      # bottom of the run: carried up while the run continues
        cont = run[y] & run[y + 1]
        bot[y][cont] = bot[y + 1][cont]
    G = np.minimum(G, bot)
    G = np.where(al, np.clip(G, 0, 65535), 0).astype(np.uint16)
    print('wall px', int(al.sum()), ' without a footprint below (fallback)', int(miss.sum()))

    # ---- chunks
    wd = os.path.join(ROOT, 'art/game/walls'); hd = os.path.join(wd, 'hd'); os.makedirs(hd, exist_ok=True)
    old_files = glob.glob(os.path.join(wd, 'wall_*.png*')) + glob.glob(os.path.join(wd, 'depth_*.png*')) + \
        glob.glob(os.path.join(wd, 'shadow_*.png*')) + glob.glob(os.path.join(hd, 'wall_*.png*')) + \
        glob.glob(os.path.join(wd, '_clean', '*')) + glob.glob(os.path.join(hd, '_clean', '*'))
    # colour bleed under transparent pixels, so the 2x resampling makes no dark fringe
    rgb = A[..., :3].copy()
    for y0 in range(0, H, 1024):
        y1 = min(H, y0 + 1024); t0 = max(0, y0 - 8); t1 = min(H, y1 + 8)
        a_ = al[t0:t1]
        _, lab = cv2.distanceTransformWithLabels((~a_).astype(np.uint8), cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
        ys, xs = np.nonzero(a_)
        if len(ys) == 0: continue
        lut = np.zeros(lab.max() + 1, np.int64); lut[lab[ys, xs]] = ys * W + xs
        src = A[t0:t1, :, :3].reshape(-1, 3)
        near = src[lut[lab].reshape(-1)].reshape(t1 - t0, W, 3)
        rgb[y0:y1] = np.where(a_[..., None], A[t0:t1, :, :3], near)[y0 - t0:y0 - t0 + (y1 - y0)]
    chunks = []; pieces = []
    M = 8
    for wy in range(0, H, CH):
        for wx in range(0, W, CH):
            if not al[wy:wy + CH, wx:wx + CH].any(): continue
            x0, y0 = max(0, wx - M), max(0, wy - M); x1, y1 = min(W, wx + CH + M), min(H, wy + CH + M)
            tile = np.zeros((2 * CH, 2 * CH, 4), np.uint8)
            if HD2 is not None:
                # the 2x painting itself; colour under the transparent pixels = the nearest wall colour (mipmaps)
                X0, Y0 = 2 * x0, 2 * y0
                T_ = HD2[Y0:2 * y1, X0:2 * x1]; a_ = T_[..., 3] > 0
                if a_.any():
                    _, lab = cv2.distanceTransformWithLabels((~a_).astype(np.uint8), cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
                    ys_, xs_ = np.nonzero(a_); lut = np.zeros(lab.max() + 1, np.int64); lut[lab[ys_, xs_]] = ys_ * a_.shape[1] + xs_
                    near = T_[..., :3].reshape(-1, 3)[lut[lab].reshape(-1)].reshape(a_.shape + (3,))
                    T_ = np.dstack([np.where(a_[..., None], T_[..., :3], near), T_[..., 3]])
                ox, oy = (wx - x0) * 2, (wy - y0) * 2
                cr = T_[oy:oy + 2 * CH, ox:ox + 2 * CH]
                tile[:cr.shape[0], :cr.shape[1]] = cr
            else:
                c_rgb = Image.fromarray(rgb[y0:y1, x0:x1]).resize(((x1 - x0) * 2, (y1 - y0) * 2), Image.LANCZOS)
                c_a = Image.fromarray(A[y0:y1, x0:x1, 3]).resize(((x1 - x0) * 2, (y1 - y0) * 2), Image.BICUBIC)
                ox, oy = (wx - x0) * 2, (wy - y0) * 2
                cr = np.asarray(c_rgb)[oy:oy + 2 * CH, ox:ox + 2 * CH]; ca = np.asarray(c_a)[oy:oy + 2 * CH, ox:ox + 2 * CH]
                tile[:cr.shape[0], :cr.shape[1], :3] = cr
                tile[:ca.shape[0], :ca.shape[1], 3] = np.where(ca > 127, 255, 0)
            Image.fromarray(tile).save(os.path.join(hd, 'wall_%d_%d.png' % (wx, wy)))
            lo = np.zeros((CH, CH, 4), np.uint8); sub = A[wy:wy + CH, wx:wx + CH]; lo[:sub.shape[0], :sub.shape[1]] = sub
            Image.fromarray(lo).save(os.path.join(wd, 'wall_%d_%d.png' % (wx, wy)))
            d = np.zeros((CH, CH, 4), np.uint8); g = G[wy:wy + CH, wx:wx + CH]; a2 = al[wy:wy + CH, wx:wx + CH]
            d[:g.shape[0], :g.shape[1], 0] = g >> 8; d[:g.shape[0], :g.shape[1], 1] = g & 255
            # depth-sort pieces: 64 px columns x 24 px bands of ground line; the piece id goes in A, and each piece
            # is drawn by its own sprite, sorted with everything else that stands on the ground (World.gd)
            gg = np.zeros((CH, CH), np.int32); gg[:g.shape[0], :g.shape[1]] = g
            aa = np.zeros((CH, CH), bool); aa[:a2.shape[0], :a2.shape[1]] = a2
            col = (np.arange(CH)[None, :] // PCOL).repeat(CH, 0)
            key = np.where(aa, col * 100000 + gg // PBAND, -1)
            uk = np.unique(key[aa])
            assert len(uk) < 255, (wx, wy, len(uk))
            pid = np.zeros((CH, CH), np.uint8)
            for i, k in enumerate(uk):
                mm = key == k; pid[mm] = i + 1
                ys_, xs_ = np.nonzero(mm)
                pieces.append([wx, wy, i + 1, int(xs_.min()), int(ys_.min()), int(xs_.max()) + 1, int(ys_.max()) + 1, int(gg[mm].max())])
            d[..., 2] = pid; d[..., 3] = 255          # B = piece id (also the fade id: all walls fade together)
            Image.fromarray(d).save(os.path.join(wd, 'depth_%d_%d.png' % (wx, wy)))
            chunks.append({'x': wx, 'y': wy, 'wall': True})
    # the old ring's files that this one does not rewrite (keep the import settings of the ones it does)
    names = {'%d_%d' % (c['x'], c['y']) for c in chunks}
    for f in old_files:
        base = os.path.basename(f).split('.')[0]
        if '_clean' in f or base.startswith('shadow_') or base.split('_', 1)[1] not in names:
            if os.path.exists(f): os.remove(f)
    for f in glob.glob(os.path.join(hd, 'wall_*.png.import')):        # mipmaps: the 2x art is drawn at half size
        t_ = open(f).read()
        if 'mipmaps/generate=false' in t_: open(f, 'w').write(t_.replace('mipmaps/generate=false', 'mipmaps/generate=true'))
    print('wall chunks', len(chunks), ' depth-sort pieces', len(pieces))
    json.dump(pieces, open(os.path.join(ROOT, 'data/wall_pieces.json'), 'w'), separators=(',', ':'))

    # ---- half-size maps: ground line + id (Kael behind a wall -> walls fade), tower rooms on the wall-walk
    H2, W2 = H // 2, W // 2
    om = np.zeros((H2, W2, 4), np.uint8)
    g2 = (G[::2, ::2][:H2, :W2].astype(np.int32) // 2)
    om[..., 0] = (g2 >> 8) & 255; om[..., 1] = g2 & 255; om[..., 2] = np.where(al[::2, ::2][:H2, :W2], 1, 0); om[..., 3] = 255
    Image.fromarray(om).save(os.path.join(ROOT, 'data/objmap.bin'), format='PNG')
    rm = np.zeros((H2, W2), np.uint8)
    for t in T:
        cv2.ellipse(rm, (int(t['c'][0] / 2), int((t['c'][1] - WALK) / 2)), (int((TRX - 14) * 0.92 / 2), int((TRY - 8) * 0.92 / 2)), 0, 0, 360, 255, -1)
    rmi = np.zeros((H2, W2, 4), np.uint8); rmi[..., 0] = rm; rmi[..., 3] = 255
    Image.fromarray(rmi).save(os.path.join(ROOT, 'data/roommap.bin'), format='PNG')

    # ---- colliders: the footprint on the ground; on the wall-walk, the rim round the walkway
    F = (FW | FT) > 0
    rim = cv2.dilate(WK, np.ones((25, 25), np.uint8)).astype(bool) & ~(WK > 0)
    ground = polys(F, name='ground'); walk = polys(rim, name='walk')
    access = []
    # a door whose approach is inside a building (the service court's cart shed, a garden hedge) gets no access
    blocked = np.zeros((H, W), np.uint8)
    for b_ in json.load(open(os.path.join(ROOT, 'data/keep_buildings.json'))).values():
        for poly in b_.get('collision', []):
            cv2.fillPoly(blocked, [np.round(np.array(poly)).astype(np.int32)], 1)
    for t in T:
        ax, ay = int(round(t['approach'][0])), int(round(t['approach'][1]))
        if blocked[ay - 12:ay + 12, ax - 12:ax + 12].any():
            print('  no access at tower', t['side'], t['id'], '(its door is behind a building)')
            continue
        access.append({'tower': '%s_%d' % (t['side'], t['id']), 'gate': 'south' if t['id'] == 11 else 'tower', 'side': t['side'],
                       'ground': [round(t['approach'][0], 1), round(t['approach'][1], 1)],
                       'walk': [round(t['c'][0], 1), round(t['c'][1] - WALK, 1)]})
    g11 = [t for t in T if t['id'] == 11][0]['c']
    L['chunks'] = chunks
    L['colliders'] = {'ground': ground, 'walk': walk}
    L['access'] = access
    L['walk_height'] = WALK
    L['gates'] = {'south': [MIRROR / 2, round(g11[1] + 40, 1)]}
    if BACK_OPEN: L['gates']['north'] = [MIRROR / 2, round(GB['back']['far'] + WY + 40, 1)]
    L['spawn'] = [int(MIRROR / 2), int(g11[1] + 260)]
    L['wall_footprint'] = {'stretch_half': [WX, WY], 'tower': [TRX, TRY], 'towers': [[round(t['c'][0], 1), round(t['c'][1], 1)] for t in T],
                           'stretches': [[list(map(float, a)), list(map(float, b))] for a, b in S]}
    json.dump(L, open(os.path.join(ROOT, 'data/layout.json'), 'w'))
    np.save('/tmp/v9_footprint.npy', F)
    print('colliders: ground', len(ground), 'walk', len(walk), ' access', len(access), ' gate', L['gates'], ' spawn', L['spawn'])


if __name__ == '__main__':
    main()
