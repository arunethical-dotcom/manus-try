#!/usr/bin/env python3
"""Hand's Garden from the user's HD parts (art/source/keep/garden_hd), at human scale, laid out to fill the garden
spot (world x 6340-8500, y 1340-2540, L-shaped: the lower-left corner below y 1900 / left of x 6850 is the washhouse).

Scale: K world px per HD px. Kael is 26 world px (1.75 m); K = 0.10 makes a chair ~1.1 m, the fountain ~7.7 m,
the pavilion ~11 m wide, a pier ~2 m.

Grounding: every standing object gets a soft contact shade at its foot and a short cast shadow to the lower right
(light from the upper left), so nothing floats.

  python3 tools/garden_hd.py preview <ground.png> <x0> <y0> <out.png> [--kael x,y]
"""
import json, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/garden_hd')
K = 0.10
GX, GY, GW, GH = 6340, 1340, 2160, 1200          # garden rect (world)
NOTCH_X, NOTCH_Y = 6850, 1900                    # washhouse corner cut out (x < NOTCH_X and y > NOTCH_Y)
AX = 7650                                        # main axis: gate -> fountain -> pavilion
FY = 1960                                        # fountain plaza centre
CY = 1960                                        # east-west cross walk
PAV_Y = 1600                                     # pavilion ground line (top of the steps)


def layout(seed=3):
    R = random.Random(seed)
    S, F = [], []                                # sprites, flat (paving shapes)

    def spr(name, x, y, flip=False, sc=1.0, shadow=True, kind='obj'):
        S.append(dict(sprite=name, x=x, y=y, flip=flip, sc=sc, shadow=shadow, kind=kind))

    # ---------------- paving (flat shapes, world coords)
    F.append(('rect', AX - 34, PAV_Y - 10, AX + 34, GY + GH + 30))                 # axis walk to the gate
    F.append(('ellipse', AX - 175, FY - 120, AX + 175, FY + 120))                  # fountain plaza
    F.append(('rect', GX + 40, CY - 26, GX + GW - 40, CY + 26))                    # cross walk
    F.append(('rect', AX - 150, PAV_Y - 30, AX + 150, PAV_Y + 40))                 # pavilion forecourt
    F.append(('rect', GX + 40, GY + 260 - 24, GX + GW - 40, GY + 260 + 24))        # upper promenade
    for x in (GX + 300, GX + GW - 300):                                            # side walks
        F.append(('rect', x - 24, GY + 240, x + 24, GY + GH - 40 if x > NOTCH_X else NOTCH_Y - 40))
    seats = [(GX + 300, GY + 470), (GX + GW - 300, GY + 470), (6940 + 250, GY + 1000), (GX + GW - 300, GY + 1000)]
    for sx, sy in seats:                                                           # seating terraces
        F.append(('ellipse', sx - 85, sy - 45, sx + 85, sy + 35))

    # ---------------- walls: balustrade with piers, gate on the axis
    def run_x(y, x0, x1):
        x = x0
        while x < x1 - 4:
            spr('wall_straight', x + 9, y, shadow=True, kind='wall'); x += 17.7
        n = int((x1 - x0) // 70)
        for i in range(1, n):
            spr('pier_plain', x0 + (x1 - x0) * i / n, y + 1, kind='wall')
    def run_y(x, y0, y1):
        y = y0
        while y < y1:
            spr('wall_side', x, y + 16, shadow=False, kind='wall'); y += 16
    top, bot = GY + 40, GY + GH - 20
    run_x(top, GX + 20, GX + GW - 20)
    run_y(GX + 22, top, NOTCH_Y - 20)
    run_x(NOTCH_Y - 20, GX + 20, NOTCH_X)
    run_y(NOTCH_X + 2, NOTCH_Y - 20, bot)
    run_y(GX + GW - 22, top, bot)
    run_x(bot, NOTCH_X, AX - 40)
    run_x(bot, AX + 40, GX + GW - 20)
    for x, y in ((GX + 20, top), (GX + GW - 20, top), (GX + 20, NOTCH_Y - 20), (NOTCH_X, NOTCH_Y - 20),
                 (NOTCH_X, bot), (GX + GW - 20, bot)):
        spr('pier_shield_small', x, y + 2, kind='wall')
    spr('pier_shield', AX - 46, bot + 4, kind='wall')
    spr('pier_shield', AX + 46, bot + 4, kind='wall')
    spr('gate_left_leaf', AX - 28, bot + 2, kind='wall')
    spr('gate_left_leaf', AX + 28, bot + 2, flip=True, kind='wall')

    # ---------------- centrepieces
    spr('pavilion', AX, PAV_Y)
    spr('fountain', AX, FY + 50)
    spr('hand_mosaic', AX, bot - 70, shadow=False, kind='flat')
    for dx in (-110, 110):
        spr('urn_flowers', AX + dx, PAV_Y + 30)
    for dx in (-60, 60):
        spr('topiary_cone', AX + dx, bot - 30)

    # ---------------- seating terraces: arbor behind, table and 4 chairs
    arbors = ['arbor_red_roses', 'arbor_wisteria', 'arbor_white_roses', 'arbor_wisteria']
    for (sx, sy), a in zip(seats, arbors):
        spr(a, sx, sy - 18)
        spr('table_with_cloth', sx, sy + 12)
        for dx, dy, fl in ((-26, -2, False), (26, -2, True), (-26, 22, False), (26, 22, True)):
            spr('chair_blue', sx + dx, sy + dy, flip=fl)
        for dx in (-78, 78):
            spr('urn_flowers', sx + dx, sy + 18)

    # ---------------- flower beds (whole painted beds) in the four quarters and along the promenade
    beds = ['bed_%d' % i for i in range(1, 9)]
    slots = []
    for qx0, qx1 in ((GX + 360, AX - 200), (AX + 200, GX + GW - 360)):
        for qy0, qy1 in ((GY + 300, PAV_Y - 50), (CY + 40, GY + GH - 70)):
            if qx1 < NOTCH_X + 40 and qy0 > NOTCH_Y:
                continue
            x0 = max(qx0, NOTCH_X + 40) if qy0 > NOTCH_Y else qx0
            for yy in np.arange(qy0 + 60, qy1, 70):
                for xx in np.arange(x0 + 55, qx1 - 40, 105):
                    slots.append((xx, yy))
    for i, (x, y) in enumerate(slots):
        if any(abs(x - sx) < 130 and abs(y - sy) < 90 for sx, sy in seats):
            continue
        if abs(y - CY) < 70 or abs(y - (GY + 260)) < 55:
            continue
        spr(beds[R.randrange(8)], x + R.uniform(-8, 8), y + R.uniform(-5, 5), flip=R.random() < 0.5, kind='bed')
    # boxwood balls along the axis and the cross walk, cones at walk ends
    for y in np.arange(FY + 160, bot - 90, 46):
        for dx in (-46, 46):
            spr('boxwood_ball', AX + dx, y)
    for x in list(np.arange(GX + 380, AX - 200, 60)) + list(np.arange(AX + 230, GX + GW - 360, 60)):
        spr('boxwood_ball', x, CY - 30, sc=0.85)
    return S, F


def load(n):
    p = os.path.join(SRC, 'sprites', n + '.png')
    if not os.path.exists(p):
        p = os.path.join(SRC, 'beds', n + '.png')
    return Image.open(p).convert('RGBA')


def preview(ground, x0, y0, out, kael=None):
    G = Image.open(ground).convert('RGBA'); W, H = G.size
    S, F = layout()
    # paving: tile at world scale
    pt = Image.open(os.path.join(SRC, 'ground/paving_tile.png')).convert('RGBA')
    pt = pt.resize((max(8, int(512 * K * 2)),) * 2, Image.LANCZOS)          # ~1 tile = 102 world px
    tile = np.tile(np.asarray(pt), (H // pt.height + 2, W // pt.width + 2, 1))[:H, :W]
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for kind, a, b, c, e in F:
        box = [a - x0, b - y0, c - x0, e - y0]
        (d.ellipse if kind == 'ellipse' else d.rectangle)(box, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(0.6))
    pav = Image.fromarray(tile.copy()); pav.putalpha(m); G.alpha_composite(pav)
    # kerb: gold line on the paving edge
    edge = np.clip(np.asarray(m, int) - np.asarray(m.filter(ImageFilter.MinFilter(3)), int), 0, 255).astype(np.uint8)
    kerb = Image.new('RGBA', (W, H), (205, 160, 80, 255)); kerb.putalpha(Image.fromarray(edge)); G.alpha_composite(kerb)
    # sprites scaled to world
    cache = {}
    def img(p):
        key = (p['sprite'], p['flip'], p['sc'])
        if key not in cache:
            im = load(p['sprite']); s = K * p['sc']
            im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
            cache[key] = im.transpose(Image.FLIP_LEFT_RIGHT) if p['flip'] else im
        return cache[key]
    # grounding: contact shade + cast shadow, all under every sprite
    sh = Image.new('L', (W, H), 0); sd = ImageDraw.Draw(sh)
    for p in S:
        if not p['shadow']:
            continue
        im = img(p); w, h = im.size; bx, by = p['x'] - x0, p['y'] - y0
        if p['kind'] == 'bed':
            sd.ellipse([bx - w * 0.48, by - h * 0.55, bx + w * 0.48, by + 3], fill=110)
            continue
        sd.ellipse([bx - w * 0.42, by - 3, bx + w * 0.42, by + 4], fill=210)           # contact shade at the foot
        a = im.getchannel('A'); hh = max(1, int(h * 0.35))
        cast = a.resize((w, hh)).transform((w + hh, hh), Image.AFFINE, (1, 0.6, -hh * 0.6, 0, 1, 0))
        reg = (int(bx - w / 2), int(by - hh * 0.95))
        cur = sh.crop((reg[0], reg[1], reg[0] + cast.width, reg[1] + cast.height))
        sh.paste(Image.fromarray(np.maximum(np.asarray(cur), (np.asarray(cast) * 0.55).astype(np.uint8))), reg)
    sh = sh.filter(ImageFilter.GaussianBlur(1.6))
    shade = Image.new('RGBA', (W, H), (18, 34, 18, 0)); shade.putalpha(sh.point(lambda v: int(v * 0.45)))
    G.alpha_composite(shade)
    order = sorted(range(len(S)), key=lambda i: (S[i]['kind'] != 'flat', S[i]['y'], i))
    for i in order:
        p = S[i]; im = img(p)
        G.alpha_composite(im, (int(round(p['x'] - im.width / 2)) - x0, int(round(p['y'] - im.height)) - y0))
    if kael:
        k = Image.open(os.path.join(ROOT, 'art/game/kael.png')).convert('RGBA')
        bb = k.getchannel('A').getbbox(); k = k.crop(bb)
        k = k.resize((max(1, round(k.width * 26 / k.height)), 26), Image.NEAREST)
        G.alpha_composite(k, (kael[0] - x0 - k.width // 2, kael[1] - y0 - 26))
    G.convert('RGB').save(out)
    print('sprites', len(S))


if __name__ == '__main__':
    kael = None
    if '--kael' in sys.argv:
        kael = tuple(int(v) for v in sys.argv[sys.argv.index('--kael') + 1].split(','))
    preview(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], kael)
