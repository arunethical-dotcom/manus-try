#!/usr/bin/env python3
"""Service court: the user's four generated quarters (art/source/keep/service_court/0?_*.png), joined edge to edge
(service_court_joined.png), then finished here -> service_court_final.png:
  * slate roofs matched to the keep's blue slate (LAB transfer, lichen/timber/water untouched)
  * slatted half-gates hung in the four kennel stalls (a kennel has to shut)
  * a south wall closing the court, built from the north wall's own stones and stretched 1530/1440 wide (the near
    wall is wider in the 3/4 view, the same splay as the side walls), with a gateway and two piers in the middle
Placed in the west ward, where the plan has it (west side, south of the kitchen, north of the barracks).
Scale: 900 px wide to match the waiting gallery (supply gate ~90 px, barn door ~70); sprite 900/1530 of source.
The whole walled footprint is solid (one sprite, one z_line, like the Holdfast); the interior is not walkable yet.

    python3 tools/service_court_v1.py      # rebuilds the art and the service_court entry only
"""
import json, os
import numpy as np, cv2
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'art/source/keep/service_court')
JOINED, FINAL = os.path.join(D, 'service_court_joined.png'), os.path.join(D, 'service_court_final.png')
SCALE = 1440 / 1530                    # x1.6: storeys match the big halls (~160 px)
CX, BASE_Y = 5796, 2061            # bottom centre, supply gate in line with the castle's north gate (master plan)
NORTH_GROUND = 205                 # source row where the north wall meets the ground (top of the footprint)

TARGET_LAB = np.array([80.0, 137.0, 94.0])   # the keep's slate (Kingsguard / bell tower / stable mean)
WATER = [(605, 640, 805, 730), (160, 285, 290, 395)]   # trough, well: blue but not slate


def recolour_slate(a):
    rgb = a[..., :3]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    blue = (hsv[..., 0] > 95) & (hsv[..., 0] < 130) & (hsv[..., 1] > 40) & (a[..., 3] > 0)
    for x0, y0, x1, y1 in WATER: blue[y0:y1, x0:x1] = False
    roof = cv2.morphologyEx(blue.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0
    keep = (hsv[..., 0] >= 8) & (hsv[..., 0] <= 45) & (hsv[..., 1] > 60)        # lichen, timber
    m = roof & ~keep & (a[..., 3] > 0)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(float)
    src = lab[blue]
    mu, sd = src.mean(0), src.std(0)
    out = lab.copy()
    out[..., 0] = np.where(m, (lab[..., 0] - mu[0]) * 0.85 + TARGET_LAB[0] + 6, lab[..., 0])
    for c, k in ((1, 1.3), (2, 1.3)):
        out[..., c] = np.where(m, (lab[..., c] - mu[c]) * k + TARGET_LAB[c], lab[..., c])
    a[..., :3] = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    return a


# ------------------------------------------------------------------ kennel gates
STALLS = [(72, 157), (178, 262), (284, 367), (389, 474)]
GATE_Y = (711, 757)


def kennel_gates(a):
    K = 4
    W, H = a.shape[1], a.shape[0]
    lay = Image.new('RGBA', (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rng = np.random.default_rng(7)
    base = np.array([176, 108, 52]); light = np.array([214, 146, 78]); dark = np.array([104, 58, 26])
    iron = (38, 34, 32, 255)
    y0, y1 = GATE_Y
    for x0, x1 in STALLS:
        X0, X1, Y0, Y1 = x0 * K, (x1 + 1) * K, y0 * K, y1 * K
        # pales
        n = 5
        pw = (X1 - X0) / n
        for i in range(n):
            px0, px1 = X0 + i * pw + 1.9 * K, X0 + (i + 1) * pw - 1.9 * K
            c = base * rng.uniform(0.9, 1.08)
            d.rectangle([px0 - 0.6 * K, Y0 + 2 * K, px1 + 0.6 * K, Y1 + 0.6 * K], fill=(52, 30, 14, 255))
            d.rectangle([px0, Y0 + 2 * K, px1, Y1], fill=tuple(np.clip(c, 0, 255).astype(int)) + (255,))
            d.rectangle([px0, Y0 + 2 * K, px0 + 1.0 * K, Y1], fill=tuple(light) + (255,))
            d.rectangle([px1 - 1.0 * K, Y0 + 2 * K, px1, Y1], fill=tuple(dark) + (255,))
            for _ in range(3):                                   # grain
                gx = rng.uniform(px0 + 1.5 * K, px1 - 1.5 * K)
                gy = rng.uniform(Y0 + 4 * K, Y1 - 10 * K)
                d.line([gx, gy, gx, gy + rng.uniform(6, 14) * K], fill=tuple((c * 0.78).astype(int)) + (255,), width=K // 2)
        # rails
        for ry in (Y0, Y1 - 8 * K):
            d.rectangle([X0, ry, X1, ry + 6 * K], fill=tuple(base) + (255,))
            d.rectangle([X0, ry, X1, ry + 1.2 * K], fill=tuple(light) + (255,))
            d.rectangle([X0, ry + 4.8 * K, X1, ry + 6 * K], fill=tuple(dark) + (255,))
        # diagonal brace: low on the hinge side (west post) up to the latch side
        bx0, by0, bx1, by1 = X0 + 2 * K, Y1 - 8 * K, X1 - 2 * K, Y0 + 6 * K
        d.line([bx0, by0, bx1, by1], fill=tuple(dark) + (255,), width=int(6.5 * K))
        d.line([bx0, by0, bx1, by1], fill=tuple(base) + (255,), width=int(4.5 * K))
        d.line([bx0, by0 - 1.6 * K, bx1, by1 - 1.6 * K], fill=tuple(light) + (255,), width=int(1.2 * K))
        # iron strap hinges on the west post, latch ring on the east
        for ry in (Y0 + 3 * K, Y1 - 5 * K):
            d.rectangle([X0 - 2 * K, ry - 1.4 * K, X0 + 14 * K, ry + 1.4 * K], fill=iron)
            d.ellipse([X0 + 11 * K, ry - 1.8 * K, X0 + 15 * K, ry + 1.8 * K], fill=iron)
        d.ellipse([X1 - 9 * K, Y0 + 10 * K, X1 - 3 * K, Y0 + 16 * K], outline=iron, width=int(1.3 * K))
        d.rectangle([X1 - 7 * K, Y0 + 8 * K, X1 + 1 * K, Y0 + 10 * K], fill=iron)
    lay = np.array(lay.resize((W, H), Image.LANCZOS)).astype(float)
    # contact shadow of each gate on the straw behind (to the right/below, light from the upper left)
    sh = np.zeros((H, W))
    for x0, x1 in STALLS:
        sh[y0 + 3:y1, x0 + 3:x1 + 1] = 0.25
    sh = cv2.GaussianBlur(sh, (0, 0), 1.5)
    al = lay[..., 3:] / 255
    rgb = a[..., :3].astype(float) * (1 - sh[..., None] * (1 - al))
    a[..., :3] = (rgb * (1 - al) + lay[..., :3] * al).clip(0, 255).astype(np.uint8)
    return a


# ------------------------------------------------------------------ south wall
def south_wall(a):
    H0, W = a.shape[:2]
    NX0, NX1 = 45, 1485                         # north wall span
    sx = W / (NX1 - NX0)
    def stretch(block):                         # north-wall columns NX0..NX1 -> 0..W
        return cv2.resize(block, (W, block.shape[0]), interpolation=cv2.INTER_CUBIC)
    TOP0, CAP1 = 8, 60                          # cap rows 8..60 (cap + course under it)
    COURSE = (60, 77)
    N = 9
    YC = 782                                    # where the cap's top lands
    Hn = YC + (CAP1 - TOP0) + N * (COURSE[1] - COURSE[0])
    out = np.zeros((Hn, W, 4), np.uint8)
    out[:H0] = a
    # cap row (pier columns replaced by their neighbours)
    cap = a[TOP0:CAP1, NX0:NX1].copy()
    pier = (628 - NX0, 692 - NX0)
    cap[:, pier[0]:pier[1]] = a[TOP0:CAP1, NX0 + pier[0] - 70:NX0 + pier[1] - 70]
    cap = stretch(cap)
    # one face course, from the clean stretch of wall (west and east of the pier), wrapped
    strip = np.concatenate([a[COURSE[0]:COURSE[1], 115:626], a[COURSE[0]:COURSE[1], 694:1440]], 1)
    rng = np.random.default_rng(3)
    face = []
    for k in range(N):
        off = int(rng.integers(0, strip.shape[1]))
        row = np.roll(strip, -off, 1)
        reps = int(np.ceil((NX1 - NX0) / row.shape[1])) + 1
        row = np.tile(row, (1, reps, 1))[:, :NX1 - NX0]
        face.append(stretch(row))
    face = np.concatenate(face, 0).astype(float)
    # darker toward the foot (as the north wall), moss and ground stain at the base
    t = np.linspace(0, 1, face.shape[0])[:, None, None]
    face[..., :3] *= 1.0 - 0.38 * t ** 1.4
    rng2 = np.random.default_rng(5)
    moss = (cv2.GaussianBlur(rng2.random((face.shape[0], W)), (0, 0), 4) > 0.53) & (t[..., 0] > 0.55)
    face[moss, :3] = face[moss, :3] * 0.7 + np.array([70, 92, 30]) * 0.3
    face[-4:, :3] *= np.array([0.62, 0.7, 0.78])[:, None, None] if False else 0.65
    wall = np.concatenate([cap, face.clip(0, 255).astype(np.uint8)], 0)
    wall[..., 3] = 255
    # gateway with two piers (the north wall's pier, full height)
    G0, G1, PW = 600, 900, 64
    pier_cap = a[0:CAP1, 628:692]
    pier_face = a[COURSE[0]:COURSE[1], 628:692]
    gate = np.zeros((Hn - YC + TOP0, W, 4), np.uint8)
    # ground seen through the gateway: the court's cobbles carried on, blended into the cobbles above
    gh = Hn - YC
    cob = a[400:400 + gh + 20, G0 + 10:G1 - 10]
    cob = cv2.resize(cob, (G1 - G0, cob.shape[0]))
    out[YC - 20:Hn, G0:G1] = cob[:gh + 20]
    blend = np.linspace(0, 1, 20)[:, None, None]
    out[YC - 20:YC, G0:G1, :3] = (a[YC - 20:YC, G0:G1, :3] * (1 - blend) + cob[:20, :, :3] * blend).astype(np.uint8)
    out[YC - 20:Hn, G0:G1, 3] = 255
    # paste the wall either side of the gateway
    yw = YC - TOP0
    for x0, x1 in ((0, G0), (G1, W)):
        out[yw:yw + wall.shape[0], x0:x1] = np.where(wall[:, x0:x1, 3:] > 0, wall[:, x0:x1], out[yw:yw + wall.shape[0], x0:x1])
    # piers: cap from the north pier, face from its course, repeated down to the ground
    for px in (G0 - PW // 2, G1 - PW // 2):
        col = np.concatenate([pier_cap] + [pier_face] * N, 0)
        col = col[:Hn - (YC - TOP0 - 8)]
        ys = YC - TOP0 - 8
        sub = out[ys:ys + col.shape[0], px:px + PW]
        sub[:] = np.where(col[..., 3:] > 0, col, sub)
        t2 = np.linspace(0, 1, col.shape[0])[:, None, None]
        sub[..., :3] = (sub[..., :3] * (1.0 - 0.3 * t2 * (t2 > 0.25))).astype(np.uint8)
    # shadow of the west pier and the wall ends on the gateway floor
    sh = np.zeros(out.shape[:2]); sh[YC:Hn, G0 + PW // 2:G0 + PW // 2 + 14] = 0.35
    sh[YC:YC + 14, G0:G1] = np.maximum(sh[YC:YC + 14, G0:G1], 0.25)
    sh = cv2.GaussianBlur(sh, (0, 0), 3)
    out[..., :3] = (out[..., :3] * (1 - sh[..., None])).astype(np.uint8)
    return out


def make_art():
    a = np.array(Image.open(JOINED).convert('RGBA'))
    a = recolour_slate(a)
    a = kennel_gates(a)
    a = south_wall(a)
    a[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    a[a[..., 3] == 0, :3] = 0
    Image.fromarray(a).save(FINAL)
    return a


def build(OUT, scaled, polys, bake_shadow):
    src = np.array(Image.open(FINAL).convert('RGBA'))
    w = round(src.shape[1] * SCALE)
    img = scaled(src, w)
    img[..., 3] = np.where(img[..., 3] > 128, 255, 0)
    h = img.shape[0]
    pos = [round(CX - w / 2), BASE_Y - h]
    Image.fromarray(img).save(os.path.join(OUT, 'service_court.png'))
    mask = np.zeros((h, w), bool)
    mask[round(NORTH_GROUND * SCALE):h - 1] = img[round(NORTH_GROUND * SCALE):h - 1, :, 3] > 0
    return {'name': 'Service Court', 'image': 'res://art/game/keep/service_court.png', 'pos': pos, 'size': [w, h],
            'collision': polys(mask, pos[0], pos[1], 1.0), 'z_line': BASE_Y - 4,
            'shadow': bake_shadow(img, pos, 'service_court')}


if __name__ == '__main__':
    make_art()
    path = os.path.join(ROOT, 'tools/build_keep_buildings.py')
    code = open(path).read()
    g = {'__file__': path, '__name__': 'kb_helpers'}
    exec(compile(code[:code.index('\ndata = {}')], path, 'exec'), g)
    jp = os.path.join(ROOT, 'data/keep_buildings.json')
    data = json.load(open(jp))
    data['service_court'] = build(g['OUT'], g['scaled'], g['polys'], g['bake_shadow'])
    json.dump(data, open(jp, 'w'), indent=1)
    k = data['service_court']
    print('service_court', k['pos'], k['size'], 'z_line', k['z_line'])
