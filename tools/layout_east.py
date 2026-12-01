#!/usr/bin/env python3
"""Layout of the remaining east buildings round the Court of the Hand (the agreed revision of the master plan: the
offices face each other across a court instead of all facing south). Writes an overview and one sheet per building
(spot, footprint, door direction, neighbours) onto the current game map, and the revised spots as JSON.

Coordinates are master-plan units (1794 x 1066 over the 11072 x 6640 world), like the master plan.

    python3 tools/layout_east.py OUTDIR            (run tools/build_minimap.py first: it reads /tmp/minimap_x4.png)
"""
import json, os, sys, math, textwrap
from PIL import Image, ImageDraw, ImageFont

SX, SY = 11072 / 1794, 6640 / 1066
FB = lambda s: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', s)
FR = lambda s: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', s)
COURT = (1366, 415, 132, 135)
# id, num, name, shape, geometry (r: x,y,w,h / c: cx,cy,r), doors, note
B = [
    ('kitch', 1, 'Kitchens and bakehouse', 'r', (1060, 400, 200, 120), ['N', 'S'],
     'Cart door NORTH to the storehouse and supply route; serving door SOUTH to the Great Hall. Cellars and the oil '
     'store beneath: where the fire starts.'),
    ('hand', 3, 'Tower of the Hand', 'c', (1425, 335, 52), ['S', 'E'],
     'Stands at the head of the court and looks down it; door SOUTH into the court, side door EAST into his garden. '
     'Ivy on the west face to the bedchamber window.'),
    ('gard', 4, 'Garden court', 'r', (1492, 300, 100, 92), ['W'],
     "The Hand's private garden: entered only from his tower (door in the WEST wall). Low south wall, no gate."),
    ('coun', 5, 'Small council chamber', 'r', (1268, 425, 88, 180), ['E'],
     'Lengthwise on the west side of the court; door EAST into the court through the porch tower. Locked at night.'),
    ('spy', 6, 'Spymaster', 'r', (1508, 425, 100, 100), ['W'],
     'On the east side of the court, in plain view of everything; door WEST into the court through a little porch.'),
    ('arch', 7, 'Archive vault', 'r', (1385, 565, 105, 80), ['N'],
     "On the south side; iron door NORTH into the court, under the guards' and the Hand's eyes."),
    ('maes', 8, "Maester's rookery", 'c', (1560, 725, 48), ['NW'],
     'In the south-east corner; door NORTH-WEST toward the court and the ward (west porch).'),
]
V = {'N': (0, -1), 'S': (0, 1), 'E': (1, 0), 'W': (-1, 0), 'NW': (-0.71, -0.71)}


def geom(shape, g, k=4):
    if shape == 'r':
        x, y, w, h = g
        return [x * SX / k, y * SY / k, (x + w) * SX / k, (y + h) * SY / k]
    cx, cy, r = g
    return [(cx - r) * SX / k, (cy - r) * SY / k, (cx + r) * SX / k, (cy + r) * SY / k]


def mark(d, shape, b, n, dirs, name, big=True):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    hw, hh = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
    (d.rectangle if shape == 'r' else d.ellipse)(b, fill=(255, 210, 0, 60), outline=(255, 210, 0, 255), width=5)
    for dr in dirs:
        vx, vy = V[dr]
        sx, sy = cx + vx * hw * 0.6, cy + vy * hh * 0.6
        ex, ey = cx + vx * (hw + 34), cy + vy * (hh + 34)
        d.line((sx, sy, ex, ey), fill=(230, 40, 40, 255), width=6)
        a = math.atan2(ey - sy, ex - sx)
        d.polygon([(ex + 13 * math.cos(a), ey + 13 * math.sin(a)), (ex + 13 * math.cos(a + 2.4), ey + 13 * math.sin(a + 2.4)),
                   (ex + 13 * math.cos(a - 2.4), ey + 13 * math.sin(a - 2.4))], fill=(230, 40, 40, 255))
    d.ellipse([cx - 18, cy - hh * 0.25 - 38, cx + 18, cy - hh * 0.25 - 2], fill=(200, 30, 30, 255), outline='white', width=3)
    d.text((cx, cy - hh * 0.25 - 20), str(n), font=FB(22), fill='white', anchor='mm')
    if big:
        d.text((cx, cy + 14), name.replace(' and ', '\n& ').replace('Small council', 'Council'), font=FB(17),
               fill='white', anchor='mm', align='center', stroke_width=3, stroke_fill='black')


def main(out):
    os.makedirs(out, exist_ok=True)
    base = Image.open('/tmp/minimap_x4.png').convert('RGBA')
    ov = Image.new('RGBA', base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    c = geom('r', COURT)
    d.rectangle(c, fill=(230, 210, 150, 90), outline=(240, 220, 160, 255), width=3)
    d.text(((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), 'Court of\nthe Hand', font=FB(22), fill='white', anchor='mm',
           align='center', stroke_width=3, stroke_fill='black')
    for bid, n, name, sh, g, dirs, note in B:
        mark(d, sh, geom(sh, g), n, dirs, name)
    full = base.copy(); full.alpha_composite(ov)
    crop = full.crop((1500, 180, 2560, 1250)).convert('RGB')
    cd = ImageDraw.Draw(crop)
    cd.rectangle((0, 0, 1060, 64), fill=(246, 242, 232))
    cd.text((14, 8), 'East buildings round the Court of the Hand', font=FB(24), fill=(30, 30, 30))
    cd.text((14, 38), 'yellow = building spot   red arrow = way its door faces   (2, the chapel, dropped)', font=FR(17), fill=(80, 80, 80))
    crop.save(os.path.join(out, '0_overview.png'))
    for bid, n, name, sh, g, dirs, note in B:
        b = geom(sh, g)
        m = 230
        win = (int(b[0] - m), int(b[1] - m), int(b[2] + m), int(b[3] + m))
        img = full.crop(win).convert('RGB')
        sheet = Image.new('RGB', (img.width + 520, max(img.height, 420)), (246, 242, 232))
        sheet.paste(img, (0, 0))
        dd = ImageDraw.Draw(sheet); X = img.width + 24; y = 24
        dd.text((X, y), f'{n}. {name}', font=FB(26), fill=(30, 30, 30)); y += 46
        if sh == 'r':
            fp = f'{g[2] * SX:.0f} x {g[3] * SY:.0f} game px'
        else:
            fp = f'{2 * g[2] * SX:.0f} px across (round)'
        rows = [('Footprint (plan box)', fp), ('World position', f'x {b[0] * 4:.0f}-{b[2] * 4:.0f}, y {b[1] * 4:.0f}-{b[3] * 4:.0f}'),
                ('Door faces', ', '.join({'N': 'north', 'S': 'south', 'E': 'east', 'W': 'west', 'NW': 'north-west'}[x] for x in dirs))]
        for a, v in rows:
            dd.text((X, y), a, font=FB(15), fill=(110, 110, 110)); y += 20
            dd.text((X, y), v, font=FR(18), fill=(30, 30, 30)); y += 32
        dd.text((X, y), 'Why here', font=FB(15), fill=(110, 110, 110)); y += 20
        for l in textwrap.wrap(note, 46):
            dd.text((X, y), l, font=FR(16), fill=(30, 30, 30)); y += 21
        sheet.save(os.path.join(out, f'{n}_{bid}.png'))
    json.dump({'court': COURT, 'buildings': [dict(id=b[0], num=b[1], name=b[2], shape=b[3], geom=b[4], doors=b[5], note=b[6]) for b in B]},
              open(os.path.join(out, 'east_layout.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1])
