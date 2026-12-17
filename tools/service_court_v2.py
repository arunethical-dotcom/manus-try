#!/usr/bin/env python3
"""Service Court v2: assembled from the user's separate straight-on pieces (art/source/keep/service_court_v2), so it
stands level like every other building and Kael can walk inside the yard among the sheds.

Pieces: walls (north wall tiled, side walls, south wall with gate, corner posts), cobbled yard floor, well, cart shed,
firewood store, arched stall shed, thatched barn, trough, drain grate, barrel, crates, sacks.
Scale: the large buildings so the barn's double door is ~90 px tall, like the other doors in the game; the small set
(walls, props) was drawn at 2.07x smaller scale, so it gets that scale times 2.07.
Every piece is its own y-sorted sprite with its own footprint collision; the floor is drawn under everything.
Placed where the old Service Court stood (5076..6516 x 1132..2061).

    python3 tools/service_court_v2.py        -> art/game/keep/court/*.png, data/service_court_v2.json
"""
import json, os
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/service_court_v2')
OUT = os.path.join(ROOT, 'art/game/keep/court')
K = 0.70                         # the user: the full-door scale read too big beside its neighbours
SB = 0.455 * K                   # large buildings: world px per source px
SS = SB * 2.066                  # small set
CX, Y1 = 5796, 1932              # 112 px clear of the curtain wall: a lane behind it from the back gate
H_COURT = 660
W_COURT = round(1376 * SS)        # exactly the south gate wall's width, so its runs meet the corners (no gaps)
X0, X1, Y0 = CX - W_COURT // 2, CX + W_COURT // 2, Y1 - H_COURT
HI = 2.0                         # stored at up to 2x world size (full quality)


def load(name):
    a = np.array(Image.open(os.path.join(SRC, name)).convert('RGB')).astype(np.int32)
    key = (np.minimum(a[..., 0], a[..., 2]) - a[..., 1]) > 90
    al = (~key).astype(np.uint8)
    al = cv2.morphologyEx(al, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    sp = np.clip(np.minimum(a[..., 0], a[..., 2]) - a[..., 1], 0, None)            # magenta despill on the edge
    edge = al.astype(bool) & ~cv2.erode(al, np.ones((5, 5), np.uint8)).astype(bool)
    a[..., 0] = np.where(edge, a[..., 0] - sp, a[..., 0]); a[..., 2] = np.where(edge, a[..., 2] - sp, a[..., 2])
    rgba = np.dstack([np.clip(a, 0, 255), al * 255]).astype(np.uint8)
    ys, xs = np.nonzero(al)
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def scaled(rgba, w, h):
    a = rgba[..., 3:4].astype(np.float32) / 255
    pm = np.dstack([rgba[..., :3] * a, a * 255]).astype(np.float32)
    x = cv2.resize(pm, (max(1, w), max(1, h)), interpolation=cv2.INTER_AREA if w < rgba.shape[1] else cv2.INTER_CUBIC)
    al = np.clip(x[..., 3:4], 0, 255) / 255
    col = np.where(al > 0.01, x[..., :3] / np.maximum(al, 1e-3), 0)
    return np.dstack([np.clip(col, 0, 255), np.where(x[..., 3] > 120, 255, 0)]).astype(np.uint8)


def fix_wrap_x(rgba, band=48):
    """make a strip repeat seamlessly left-right: cross-fade its ends"""
    a = rgba.astype(np.float32); w = a.shape[1]
    out = a[:, band // 2:w - band // 2].copy()
    t = np.linspace(0, 1, band)[None, :, None]
    left = a[:, :band]; right = a[:, w - band:]
    out[:, :band // 2] = (right[:, band // 2:] * (1 - t[:, band // 2:]) + left[:, band // 2:] * t[:, band // 2:])
    return np.clip(out, 0, 255).astype(np.uint8)


def piece(name, scale, world_w=None, world_h=None):
    src = load(name)
    w = world_w or round(src.shape[1] * scale); h = world_h or round(src.shape[0] * scale)
    f = min(HI, src.shape[1] / w)
    return src, w, h, scaled(src, round(w * f), round(h * f))


ITEMS = []


def add(key, img, x, y, w, h, foot=0.0, z=None, floor=False, collide=True):
    """x, y: world top-left; foot: footprint depth (world px) at the bottom for collision"""
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(img).save(os.path.join(OUT, key + '.png'))
    e = {'name': 'Service Court', 'image': f'res://art/game/keep/court/{key}.png', 'pos': [round(x), round(y)],
         'size': [round(w), round(h)], 'z_line': round(z if z is not None else y + h - max(foot, 4) / 2), 'collision': []}
    if floor:
        e['floor'] = True; e['z_line'] = -100000
    if collide and foot > 0:
        e['collision'] = [[[round(x + 4), round(y + h - foot)], [round(x + w - 4), round(y + h - foot)],
                           [round(x + w - 4), round(y + h - 2)], [round(x + 4), round(y + h - 2)]]]
    ITEMS.append((key, e))


def build():
    # walls
    _, ww, wh, wimg = piece('01-wall-straight.png', SS)
    wsrc = fix_wrap_x(load('01-wall-straight.png'))
    side_src = load('02-wall-side-left.png'); sider = load('03-wall-side-right.png')
    sw = round(side_src.shape[1] * SS)
    gsrc = load('04-wall-south-gate.png'); gw, gh = round(gsrc.shape[1] * SS), round(gsrc.shape[0] * SS)
    csrc = load('05-wall-corner-post.png'); cw, ch = round(csrc.shape[1] * SS), round(csrc.shape[0] * SS)
    # north wall: the seamless strip repeated across the court
    W = X1 - X0
    tile_w = round(wsrc.shape[1] * SS); nh = round(wsrc.shape[0] * SS)
    reps = int(np.ceil(W / tile_w)) + 1
    strip = np.concatenate([wsrc] * reps, axis=1)
    strip = strip[:, :round(W / SS)]
    add('north_wall', scaled(strip, round(W * HI), round(nh * HI)), X0, Y0, W, nh, foot=nh * 0.45)
    yard_top = Y0 + nh
    # south wall with the gate, centred; corner posts at its ends
    gy = Y1 - gh
    gx = X0 + (W - gw) / 2
    gimg = scaled(gsrc, round(gw * HI), round(gh * HI))
    add('south_gate', gimg, gx, gy, gw, gh, foot=0, collide=False)
    # its collision: the two wall runs, not the opening (opening = the magenta gap in the middle of the piece)
    col = (gsrc[..., 3] > 0).any(axis=0)
    mid = len(col) // 2; l = mid; r = mid
    while l > 0 and not col[l]: l -= 1
    while r < len(col) - 1 and not col[r]: r += 1
    ol, orr = gx + l * SS, gx + r * SS
    e = ITEMS[-1][1]
    fy0, fy1 = round(Y1 - gh * 0.42), Y1 - 2
    e['collision'] = [[[X0, fy0], [round(ol), fy0], [round(ol), fy1], [X0, fy1]],
                      [[round(orr), fy0], [X1, fy0], [X1, fy1], [round(orr), fy1]]]
    e['gate'] = [round((ol + orr) / 2), Y1]
    # side walls: from the north wall top down to the south wall's foot
    sy0 = Y0 + nh - (ch - 15) + (ch - 15) * 0.27   # side walls start just under the north posts' heads
    sh = Y1 - sy0
    add('west_wall', scaled(side_src, round(sw * HI), round(sh * HI)), X0, sy0, sw, sh, foot=0, collide=False,
        z=Y0 + nh + 3)                       # over the north wall's ends (the user: hide them behind the side walls)
    ITEMS[-1][1]['collision'] = [[[X0, Y0 + nh], [X0 + sw, Y0 + nh], [X0 + sw, Y1 - 4], [X0, Y1 - 4]]]
    add('east_wall', scaled(sider, round(sw * HI), round(sh * HI)), X1 - sw, sy0, sw, sh, foot=0, collide=False,
        z=Y0 + nh + 3)
    ITEMS[-1][1]['collision'] = [[[X1 - sw, Y0 + nh], [X1, Y0 + nh], [X1, Y1 - 4], [X1 - sw, Y1 - 4]]]
    # north corner posts back; their top (the part rising above the side walls) hidden behind them: the post is
    # drawn under the side wall, and only its lower half shows below the walkway
    # post heads level with the wall caps (front and back): each post is as tall as the wall it ends, base kept
    chn, chs = ch - 15, ch - 12
    for i, px in enumerate([X0 - (cw - sw) / 2, X1 - sw - (cw - sw) / 2]):
        add(f'npost_{i}', scaled(csrc, round(cw * HI), round(chn * HI)), px, Y0 + nh - chn, cw, chn, foot=chn * 0.35, z=Y0 + nh + 1)
    for i, px in enumerate([X0 - (cw - sw) / 2, X1 - sw - (cw - sw) / 2]):
        add(f'post_{i}', scaled(csrc, round(cw * HI), round(chs * HI)), px, Y1 - chs, cw, chs, foot=chs * 0.35, z=Y1 + 2)
    ch = chn
    # floor: the cobble tile, seams fixed, covering the yard
    fl = np.array(Image.open(os.path.join(SRC, '06-cobblestone-floor.png')).convert('RGB')).astype(np.float32)
    m_ = fl.mean((0, 1)); fl = m_ + (fl - m_) * 0.55                                  # calmer: less busy
    fl = np.clip(fl * np.array([1.55, 1.42, 1.20]), 0, 255)                        # sandy light cobbles, like the paving
    b = 64; t = np.linspace(0, 1, b)
    fl[:, :b] = fl[:, :b] * t[None, :, None] + fl[:, -b:][:, ::-1] * (1 - t[None, :, None])
    fl[:b] = fl[:b] * t[:, None, None] + fl[-b:][::-1] * (1 - t[:, None, None])
    fy, fh = yard_top - 30, gy + gh * 0.5 - (yard_top - 30)
    fx, fw = X0 + sw * 0.5, W - sw
    tw = round(1024 * SS * HI)
    flt = cv2.resize(fl, (tw, tw), interpolation=cv2.INTER_AREA)
    FW, FH = round(fw * HI), round(fh * HI)
    flo = np.tile(flt, (FH // tw + 1, FW // tw + 1, 1))[:FH, :FW]
    flo = np.dstack([flo, np.full(flo.shape[:2], 255.0)]).astype(np.uint8)
    add('floor', flo, fx, fy, fw, fh, floor=True, collide=False)
    # buildings: back row against the north wall, front row either side of the gate lane
    ix0, ix1 = X0 + sw + 10, X1 - sw - 10
    _, w7, h7, i7 = piece('07-stone-well-large.png', SB)
    _, w9, h9, i9 = piece('09-firewood-store-large.png', SB)
    _, w8, h8, i8 = piece('08-cart-shed-large.png', SB)
    _, w10, h10, i10 = piece('10-arched-stall-shed-large.png', SB)
    _, w11, h11, i11 = piece('11-thatched-barn-large.png', SB)
    back = Y0 + nh + max(h9, h8) - 0.42 * max(h9, h8)      # roofs lap over the wall face: the sheds stand against it
    add('firewood_store', i9, ix0, back - h9, w9, h9, foot=28)
    add('cart_shed', i8, ix1 - w8, back - h8, w8, h8, foot=28)
    front = gy + 6
    add('thatched_barn', i11, ix0, front - h11, w11, h11, foot=34)
    add('stall_shed', i10, ix1 - w10, front - h10, w10, h10, foot=30)
    # well in the open middle of the back row, trough before it, props by the sheds
    mx = (ix0 + w9 + ix1 - w8) / 2
    add('well', i7, mx - w7 / 2, back + 22 - h7, w7, h7, foot=28)
    for key, name, x, y in [('trough', '12-water-trough.png', mx, back + 95), ('drain', '13-iron-drain-grate.png', (ol + orr) / 2, gy - 40),
                            ('barrel', '14-barrel.png', mx + 85, back + 104), ('crates', '15-crate-stack.png', mx + 135, back + 104),
                            ('sacks', '16-sack-pile.png', ix0 + w11 + 25, front - 6)]:
        s = load(name); w, h = round(s.shape[1] * SS), round(s.shape[0] * SS)
        f = min(HI, s.shape[1] / w)
        if key == 'drain':
            add(key, scaled(s, round(w * f), round(h * f)), x - w / 2, y - h, w, h, floor=True, collide=False)
        else:
            add(key, scaled(s, round(w * f), round(h * f)), x - w / 2, y - h, w, h, foot=min(h * 0.4, 18))
    # contact shading: every wall and building meets the ground with a soft dark band, so nothing floats
    mx0, my0 = X0 - 60, Y0 - 60
    AW, AH = (X1 - X0 + 120), (Y1 - Y0 + 120)
    ao = np.zeros((AH * 2, AW * 2), np.float32)
    for k, e in ITEMS:
        if e.get('floor'): continue
        x, y = e['pos']; w, h = e['size']
        for poly in e['collision'] or [[[x, y + h - 6], [x + w, y + h - 6], [x + w, y + h], [x, y + h]]]:
            pts = ((np.array(poly) - [mx0, my0]) * 2).astype(np.int32)
            xa, xb = pts[:, 0].min(), pts[:, 0].max(); yb = pts[:, 1].max()
            cv2.rectangle(ao, (int(xa - 6), int(yb - 26)), (int(xb + 6), int(yb + 10)), 1.0, -1)
    ao = cv2.GaussianBlur(ao, (0, 0), 9)
    ao2 = cv2.GaussianBlur(ao, (0, 0), 28)
    a = np.clip(ao * 0.75 + ao2 * 0.45, 0, 0.70)
    img = np.zeros((AH * 2, AW * 2, 4), np.uint8); img[..., :3] = (38, 30, 22); img[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT, 'contact.png'))
    ITEMS.append(('contact', {'name': 'Service Court', 'image': 'res://art/game/keep/court/contact.png', 'pos': [mx0, my0],
                              'size': [AW, AH], 'z_line': -99999, 'floor': True, 'collision': []}))
    return dict(ITEMS)


if __name__ == '__main__':
    d = build()
    json.dump(d, open(os.path.join(ROOT, 'data/service_court_v2.json'), 'w'), indent=1)
    for k, e in d.items(): print(k, e['pos'], e['size'])
