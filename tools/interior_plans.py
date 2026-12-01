#!/usr/bin/env python3
"""Interior floor plans for the remaining master-plan buildings, drawn to fit inside the exterior prototypes of
tools/exterior_east.py (same local ground coordinates, game px: 1 tile = 16 px, Kael 26 px tall). Room lists follow
data/keep_plan_v2.json where it has them and the master plan's notes; the spymaster's house had none and is new.

Each building: one sheet, every floor side by side (cellar -> top), with walls, doors (locked doors red, iron doors
black, secret doors dashed), windows, stairs, hearths, furniture, guards, and a note per floor.

    python3 tools/interior_plans.py OUTDIR
"""
import os, sys, math, textwrap
from PIL import Image, ImageDraw, ImageFont

Z = 3                                   # drawing px per game px
BG = (244, 238, 222); WALL = (64, 54, 50); INK = (36, 30, 28); MUT = (120, 108, 96)
FLOOR = dict(stone=(222, 212, 192), wood=(214, 184, 140), garden=(178, 206, 140), cell=(196, 190, 182),
             gold=(236, 214, 160), court=(210, 200, 178), lawn=(160, 196, 120), red=(226, 180, 170))
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'
def F(s, b=False): return ImageFont.truetype(FONT % ('-Bold' if b else ''), s)


class Floor:
    def __init__(s, name, box, note=''):
        s.name, s.box, s.note = name, box, note          # box = local ground rect shown (x0, y0, x1, y1)
        s.ops = []

    def __getattr__(s, k):                               # record any drawing call: fl.room(...), fl.door(...)
        if k.startswith('_'): raise AttributeError(k)
        return lambda *a, **kw: s.ops.append((k, a, kw))


def render_floor(fl):
    x0, y0, x1, y1 = fl.box
    W, H = int((x1 - x0) * Z), int((y1 - y0) * Z)
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    P = lambda x, y: ((x - x0) * Z, (y - y0) * Z)
    R = lambda a, b, c, e: (*P(a, b), *P(c, e))
    # tile grid
    for gx in range(int(x0 // 16) * 16, int(x1) + 1, 16):
        d.line((*P(gx, y0), *P(gx, y1)), fill=(232, 224, 204))
    for gy in range(int(y0 // 16) * 16, int(y1) + 1, 16):
        d.line((*P(x0, gy), *P(x1, gy)), fill=(232, 224, 204))
    labels = []
    order = ['shell', 'room', 'roomc', 'partition', 'solid', 'door', 'window', 'stair', 'spiral', 'item', 'guard', 'label']
    ops = sorted(fl.ops, key=lambda o: order.index(o[0]) if o[0] in order else 9)
    for k, a, kw in ops:
        if k == 'shell':                                 # outer walls: ('rect', x0,y0,x1,y1, t) or ('circ', cx,cy,r,t)
            shp = a[0]
            if shp == 'rect':
                _, a0, b0, a1, b1, t = a
                d.rectangle(R(a0, b0, a1, b1), fill=WALL)
                d.rectangle(R(a0 + t, b0 + t, a1 - t, b1 - t), fill=FLOOR[kw.get('floor', 'stone')])
            else:
                _, cx, cy, r, t = a
                d.ellipse(R(cx - r, cy - r, cx + r, cy + r), fill=WALL)
                d.ellipse(R(cx - r + t, cy - r + t, cx + r - t, cy + r - t), fill=FLOOR[kw.get('floor', 'stone')])
        elif k == 'room':                                # tinted room floor (rect) + its label
            a0, b0, a1, b1, name = a
            if kw.get('floor'):
                d.rectangle(R(a0, b0, a1, b1), fill=FLOOR[kw['floor']])
            labels.append(((a0 + a1) / 2 + kw.get('dx', 0), (b0 + b1) / 2 + kw.get('dy', 0), name, kw))
        elif k == 'roomc':                               # a sector of a round floor: (cx,cy,r, a0,a1 deg) + label
            cx, cy, r, d0, d1, name = a
            if kw.get('floor'):
                d.pieslice(R(cx - r, cy - r, cx + r, cy + r), d0, d1, fill=FLOOR[kw['floor']])
            labels.append((kw['at'][0], kw['at'][1], name, kw))
        elif k == 'partition':
            a0, b0, a1, b1 = a
            t = kw.get('t', 3)
            d.rectangle(R(min(a0, a1) - t / 2, min(b0, b1) - t / 2, max(a0, a1) + t / 2, max(b0, b1) + t / 2), fill=WALL)
        elif k == 'solid':                               # chimney stacks, piers: solid masonry
            shp = a[0]
            if shp == 'rect':
                d.rectangle(R(*a[1:5]), fill=WALL)
            else:
                cx, cy, r = a[1:4]
                d.ellipse(R(cx - r, cy - r, cx + r, cy + r), fill=WALL)
        elif k == 'door':                                # (x, y, 'h'|'v', width, kind, swing)
            x, y, o, w = a[:4]
            kind = kw.get('kind', 'd'); t = kw.get('t', 8)
            col = {'d': (150, 98, 52), 'L': (190, 40, 40), 'iron': (40, 40, 46), 'secret': (120, 100, 90),
                   'gate': (40, 40, 46), 'open': None}[kind]
            if o == 'h':
                d.rectangle(R(x - w / 2, y - t / 2, x + w / 2, y + t / 2), fill=FLOOR[kw.get('floor', 'stone')])
                if kind == 'secret':
                    d.line((*P(x - w / 2, y), *P(x + w / 2, y)), fill=col, width=2)
                    for i in range(int(w)):
                        if i % 3 == 0: d.line((*P(x - w / 2 + i, y - t / 2), *P(x - w / 2 + i, y + t / 2)), fill=WALL)
                elif col:
                    sg = kw.get('swing', 1)
                    hx = x - w / 2
                    d.line((*P(hx, y), *P(hx, y + sg * w)), fill=col, width=3)
                    d.arc(R(hx - w, y - w, hx + w, y + w), 0 if sg > 0 else 270, 90 if sg > 0 else 360, fill=col, width=1)
                    if kind == 'gate':
                        for i in range(0, int(w), 2): d.line((*P(x - w / 2 + i, y - 2), *P(x - w / 2 + i, y + 2)), fill=col)
            else:
                d.rectangle(R(x - t / 2, y - w / 2, x + t / 2, y + w / 2), fill=FLOOR[kw.get('floor', 'stone')])
                if kind == 'secret':
                    d.line((*P(x, y - w / 2), *P(x, y + w / 2)), fill=col, width=2)
                elif col:
                    sg = kw.get('swing', 1)
                    hy = y - w / 2
                    d.line((*P(x, hy), *P(x + sg * w, hy)), fill=col, width=3)
                    d.arc(R(x - w, hy - w, x + w, hy + w), 0 if sg > 0 else 90, 90 if sg > 0 else 180, fill=col, width=1)
            if kind in ('L', 'iron'):
                lx, ly = P(x, y)
                d.rectangle((lx - 5, ly - 5, lx + 5, ly + 5), fill=col, outline=BG)
                d.text((lx, ly), 'L' if kind == 'L' else 'I', font=F(9, True), fill=BG, anchor='mm')
        elif k == 'window':                              # (x, y, 'h'|'v', width)
            x, y, o, w = a; t = kw.get('t', 8)
            box = R(x - w / 2, y - t / 2, x + w / 2, y + t / 2) if o == 'h' else R(x - t / 2, y - w / 2, x + t / 2, y + w / 2)
            d.rectangle(box, fill=(170, 206, 236))
            if o == 'h':
                d.line((box[0], (box[1] + box[3]) / 2, box[2], (box[1] + box[3]) / 2), fill=(60, 90, 140), width=2)
            else:
                d.line(((box[0] + box[2]) / 2, box[1], (box[0] + box[2]) / 2, box[3]), fill=(60, 90, 140), width=2)
        elif k == 'stair':                               # straight flight (x0,y0,x1,y1, 'UP'|'DN', axis)
            a0, b0, a1, b1, lab = a
            d.rectangle(R(a0, b0, a1, b1), fill=(236, 228, 210), outline=INK)
            horiz = kw.get('axis', 'y') == 'x'
            n = 7
            for i in range(1, n):
                if horiz:
                    xx = a0 + (a1 - a0) * i / n; d.line((*P(xx, b0), *P(xx, b1)), fill=INK)
                else:
                    yy = b0 + (b1 - b0) * i / n; d.line((*P(a0, yy), *P(a1, yy)), fill=INK)
            cx, cy = P((a0 + a1) / 2, (b0 + b1) / 2)
            d.text((cx, cy), lab, font=F(11, True), fill=(160, 40, 30), anchor='mm', stroke_width=2, stroke_fill=(236, 228, 210))
        elif k == 'spiral':                              # spiral stair (cx, cy, r, label)
            cx, cy, r, lab = a
            d.ellipse(R(cx - r, cy - r, cx + r, cy + r), fill=(236, 228, 210), outline=INK, width=2)
            for i in range(10):
                an = i * 36 * math.pi / 180
                d.line((*P(cx, cy), *P(cx + r * math.cos(an), cy + r * math.sin(an))), fill=INK)
            d.ellipse(R(cx - r * 0.2, cy - r * 0.2, cx + r * 0.2, cy + r * 0.2), fill=INK)
            px, py = P(cx, cy + r + 4)
            d.text((px, py), lab, font=F(10, True), fill=(160, 40, 30), anchor='mt', stroke_width=2, stroke_fill=BG)
        elif k == 'item':
            item(d, P, R, *a, **kw)
        elif k == 'guard':
            x, y = a[:2]
            px, py = P(x, y)
            d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=(200, 40, 40), outline=(90, 10, 10), width=2)
            d.text((px, py), 'G', font=F(11, True), fill='white', anchor='mm')
        elif k == 'label':
            x, y, t = a
            labels.append((x, y, t, {'small': True, **kw}))
    for x, y, t, kw in labels:
        px, py = P(x, y)
        fnt = F(11) if kw.get('small') else F(13, True)
        col = (160, 40, 30) if kw.get('alert') else INK
        lines = t.split('|')
        for i, l in enumerate(lines):
            d.text((px, py + (i - (len(lines) - 1) / 2) * 15), l, font=fnt, fill=col, anchor='mm',
                   stroke_width=3, stroke_fill=(250, 246, 236))
    return im


def item(d, P, R, kind, x, y, w=10, h=10, **kw):
    box = R(x, y, x + w, y + h)
    if kind == 'table':
        d.rectangle(box, fill=(150, 104, 62), outline=INK)
        if kw.get('chairs'):
            for i in range(int(w // 8)):
                cx = x + 4 + i * 8
                for cy in (y - 3, y + h + 3):
                    px, py = P(cx, cy); d.rectangle((px - 4, py - 4, px + 4, py + 4), fill=(110, 72, 40))
    elif kind == 'maptable':
        d.rectangle(box, fill=(150, 104, 62), outline=INK)
        d.rectangle(R(x + 3, y + 3, x + w - 3, y + h - 3), fill=(236, 220, 176))
        for i in range(4):
            d.line((*P(x + 6 + i * (w - 12) / 4, y + 5), *P(x + 10 + i * (w - 12) / 4, y + h - 5)), fill=(120, 90, 50))
        for i in range(int(w // 8)):
            for cy in (y - 4, y + h + 4):
                px, py = P(x + 4 + i * 8, cy); d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(110, 72, 40))
    elif kind == 'bed':
        d.rectangle(box, fill=(200, 60, 60) if kw.get('rich') else (190, 170, 130), outline=INK)
        d.rectangle(R(x + 1, y + 1, x + w - 1, y + 5), fill=(246, 240, 226))
    elif kind == 'bunk':
        d.rectangle(box, fill=(190, 170, 130), outline=INK)
        d.line((*P(x, y), *P(x + w, y + h)), fill=INK)
        d.rectangle(R(x + 1, y + 1, x + w - 1, y + 4), fill=(246, 240, 226))
    elif kind == 'hearth':
        d.rectangle(box, fill=(150, 140, 130), outline=INK, width=2)
        cx, cy = P(x + w / 2, y + h / 2)
        r = min(w, h) * Z * 0.35
        d.polygon([(cx - r, cy + r * 0.6), (cx + r, cy + r * 0.6), (cx, cy - r)], fill=(236, 120, 40))
        d.polygon([(cx - r * 0.5, cy + r * 0.6), (cx + r * 0.5, cy + r * 0.6), (cx, cy - r * 0.3)], fill=(255, 210, 90))
    elif kind == 'shelves':
        d.rectangle(box, fill=(130, 86, 48), outline=INK)
        horiz = w > h
        for i in range(1, int((w if horiz else h) // 3)):
            if horiz: d.line((*P(x + i * 3, y), *P(x + i * 3, y + h)), fill=(200, 160, 100))
            else: d.line((*P(x, y + i * 3), *P(x + w, y + i * 3)), fill=(200, 160, 100))
    elif kind == 'chest':
        d.rectangle(box, fill=(120, 78, 40), outline=INK)
        d.line((*P(x, y + h / 2), *P(x + w, y + h / 2)), fill=(60, 60, 66), width=2)
        if kw.get('trap'):
            px, py = P(x + w / 2, y + h / 2)
            d.line((px - 8, py - 8, px + 8, py + 8), fill=(200, 30, 30), width=3); d.line((px - 8, py + 8, px + 8, py - 8), fill=(200, 30, 30), width=3)
    elif kind == 'barrel':
        px, py = P(x, y); r = w * Z / 2
        d.ellipse((px - r, py - r, px + r, py + r), fill=(150, 98, 52), outline=INK)
        d.ellipse((px - r * 0.5, py - r * 0.5, px + r * 0.5, py + r * 0.5), outline=(60, 60, 66))
    elif kind == 'cauldron':
        px, py = P(x, y); r = w * Z / 2
        d.ellipse((px - r, py - r, px + r, py + r), fill=(40, 40, 44), outline=INK)
        d.ellipse((px - r * 0.6, py - r * 0.6, px + r * 0.6, py + r * 0.6), fill=(120, 140, 90))
    elif kind == 'oven':
        px, py = P(x, y); r = w * Z / 2
        d.ellipse((px - r, py - r, px + r, py + r), fill=(176, 92, 56), outline=INK, width=2)
        d.ellipse((px - r * 0.7, py - r * 0.7, px + r * 0.7, py + r * 0.7), fill=(90, 40, 24))
        d.ellipse((px - r * 0.3, py - r * 0.3, px + r * 0.3, py + r * 0.3), fill=(236, 120, 40))
    elif kind in ('water', 'well'):
        px, py = P(x, y); r = w * Z / 2
        d.ellipse((px - r, py - r, px + r, py + r), fill=(170, 160, 150), outline=INK, width=2)
        d.ellipse((px - r * 0.75, py - r * 0.75, px + r * 0.75, py + r * 0.75), fill=(90, 140, 200))
        if kind == 'water':
            d.ellipse((px - r * 0.25, py - r * 0.25, px + r * 0.25, py + r * 0.25), fill=(170, 160, 150), outline=INK)
    elif kind == 'bed_plants':
        d.rectangle(box, fill=(120, 84, 52), outline=INK)
        d.rectangle(R(x + 2, y + 2, x + w - 2, y + h - 2), fill=(110, 150, 70))
        for i in range(int(w // 6)):
            for j in range(int(h // 6)):
                px, py = P(x + 4 + i * 6, y + 4 + j * 6)
                d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=[(220, 60, 80), (250, 220, 90), (170, 110, 220)][(i + j) % 3])
    elif kind == 'bush':
        px, py = P(x, y); r = w * Z / 2
        d.ellipse((px - r, py - r, px + r, py + r), fill=(70, 120, 56), outline=(40, 70, 30))
    elif kind == 'grate':
        d.rectangle(box, fill=(60, 60, 66))
        for i in range(1, int(w // 2)): d.line((*P(x + i * 2, y), *P(x + i * 2, y + h)), fill=(150, 150, 160))
    elif kind == 'hatch':
        d.rectangle(box, outline=INK, width=2)
        d.line((*P(x, y), *P(x + w, y + h)), fill=INK); d.line((*P(x + w, y), *P(x, y + h)), fill=INK)
    elif kind == 'desk':
        d.rectangle(box, fill=(130, 86, 48), outline=INK)
        for i in range(3):
            d.rectangle(R(x + 2 + i * 4, y + 2, x + 5 + i * 4, y + 5), fill=(246, 240, 226))
        px, py = P(x + w / 2, y + h + 4); d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(110, 72, 40))
    elif kind == 'perch':
        d.line((*P(x, y), *P(x + w, y)), fill=(110, 72, 40), width=4)
        for i in range(int(w // 6)):
            px, py = P(x + 3 + i * 6, y - 2); d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(30, 28, 36))
    elif kind == 'cage':
        d.rectangle(box, outline=(60, 60, 66), width=2)
        for i in range(1, int(w // 3)): d.line((*P(x + i * 3, y), *P(x + i * 3, y + h)), fill=(60, 60, 66))
    elif kind == 'roofhatch':
        d.rectangle(box, fill=(70, 110, 200), outline=INK)
        for i in range(1, int(h // 4)): d.line((*P(x, y + i * 4), *P(x + w, y + i * 4)), fill=(40, 70, 150))
    elif kind == 'bench':
        d.rectangle(box, fill=(170, 150, 120), outline=INK)
    elif kind == 'kael':
        px, py = P(x, y)
        d.ellipse((px - 6 * Z / 2, py - 6 * Z / 2, px + 6 * Z / 2, py + 6 * Z / 2), fill=(60, 110, 200), outline=INK)


# ------------------------------------------------------------------ the buildings
def kitchens():
    out = []
    # cellars
    f = Floor('Cellars (underground)', (10, 50, 410, 180),
              'Under the kitchen: root cellar, wine cellar and the oil & pitch store (locked). The river drain runs '
              'out of the oil store through an iron grate. Lamps, oil and dry wood together: this is where the fire '
              'starts.')
    f.shell('rect', 40, 60, 270, 166, 8, floor='cell')
    f.partition(120, 66, 120, 160); f.partition(196, 66, 196, 160)
    f.door(120, 140, 'v', 14); f.door(196, 140, 'v', 14, kind='L')
    f.room(48, 66, 120, 160, 'Root cellar', dy=18)
    f.room(120, 66, 196, 160, 'Wine cellar', dy=18)
    f.room(196, 66, 262, 160, 'OIL & PITCH|STORE', alert=True, dy=0, floor='red')
    f.stair(174, 68, 194, 92, 'UP')
    for i in range(5): f.item('barrel', 58 + i * 12, 78, w=9); f.item('barrel', 58 + i * 12, 150, w=9)
    f.item('shelves', 126, 68, w=40, h=6)
    for i in range(4): f.item('barrel', 132 + i * 14, 150, w=11)
    for i in range(4): f.item('barrel', 206 + i * 14, 76, w=10)
    f.item('barrel', 206, 94, w=10); f.item('barrel', 220, 94, w=10)
    f.item('grate', 240, 140, w=16, h=12); f.label(222, 122, 'river drain|(iron grate)', alert=True)
    f.item('kael', 90, 112); f.label(90, 124, 'Kael')
    out.append(f)
    # ground
    f = Floor('Ground floor', (10, 34, 410, 196),
              'Great kitchen with two hearths (roasting on the west wall, cauldrons at the central stack), the pastry '
              'room with the stairs, and the bakehouse with its domed oven. Doors both ways: the cart door on the north '
              'for wood and carcasses from the supply route, the serving door on the south to the Great Hall. Up '
              'before dawn.')
    f.shell('rect', 40, 60, 270, 166, 6)
    f.shell('rect', 262, 84, 372, 166, 6)
    f.solid('rect', 18, 92, 42, 130); f.solid('rect', 150, 86, 176, 110); f.solid('circ', 384, 132, 22)
    f.item('oven', 384, 132, w=36)
    f.partition(200, 66, 200, 160); f.door(200, 142, 'v', 16)
    f.door(266, 150, 'v', 14)
    f.room(46, 66, 200, 160, 'GREAT KITCHEN', dx=-20, dy=-24)
    f.room(200, 66, 264, 160, 'Pastry room', dy=24)
    f.room(268, 90, 366, 160, 'Bakehouse', dy=-30)
    f.item('hearth', 46, 92, w=14, h=38); f.label(68, 86, 'roasting|hearth')
    f.item('hearth', 148, 110, w=30, h=10); f.item('cauldron', 163, 128, w=12)
    f.item('table', 66, 120, w=64, h=12, chairs=False); f.item('table', 60, 76, w=26, h=10)
    f.item('table', 214, 120, w=40, h=10)
    f.item('barrel', 186, 76, w=10); f.item('barrel', 186, 90, w=10)
    f.stair(238, 66, 262, 98, 'UP'); f.item('hatch', 206, 70, w=20, h=20); f.label(216, 96, 'cellar|stair DN')
    f.item('table', 290, 110, w=40, h=10); f.item('chest', 340, 96, w=18, h=10); f.label(304, 132, 'kneading|trough')
    f.door(84, 166, 'h', 30, swing=-1); f.door(174, 166, 'h', 20, swing=-1); f.door(306, 166, 'h', 20, swing=-1)
    f.door(110, 60, 'h', 46); f.label(110, 44, 'cart door (north, from the supply route)')
    f.window(128, 166, 'h', 22); f.window(222, 166, 'h', 22); f.window(250, 166, 'h', 12); f.window(344, 166, 'h', 14)
    f.window(150, 166, 'h', 14); f.label(150, 178, 'serving hatch')
    f.label(84, 184, 'serving door|(to the Great Hall)'); f.label(306, 184, 'bakehouse door')
    out.append(f)
    # upper
    f = Floor('Upper floor (timber)', (10, 50, 410, 180),
              'Servants\' dormitory over the kitchen, warm from the stacks; the head cook\'s room at the east end. '
              'One stair down: if the kitchen burns, the sleepers are trapped (or go out of a dormer).')
    f.shell('rect', 40, 60, 270, 166, 5, floor='wood')
    f.solid('rect', 18, 92, 42, 130); f.solid('rect', 150, 86, 176, 110)
    f.partition(214, 66, 214, 160); f.door(214, 142, 'v', 14, floor='wood')
    f.room(46, 66, 214, 160, "SERVANTS' DORMITORY", dy=-6)
    f.room(214, 66, 264, 160, "Head cook's|room", dy=-10)
    for i in range(6):
        f.item('bunk', 50 + i * 16, 70, w=12, h=22); f.item('bunk', 50 + i * 16, 136, w=12, h=22)
    for i in range(2):
        f.item('bunk', 182 + i * 16 - 2, 136, w=12, h=22)
    f.item('bed', 222, 120, w=18, h=26); f.item('chest', 220, 70, w=14, h=8)
    f.stair(238, 66, 262, 98, 'DN')
    for u in (64, 104, 196, 244): f.window(u, 166, 'h', 12, floor='wood')
    f.label(120, 176, 'dormers to the loft at 120 and 214', small=True)
    out.append(f)
    return 'Kitchens and bakehouse', out


def hand_tower():
    cx, cy, r = 160, 140, 74
    tx, ty = 216.6, 181.1
    box = (70, 50, 252, 230)
    out = []
    f = Floor('Cellar', box, "The Hand's cellar: wine, and chests of old accounts. Reached only by the turret stair.")
    f.shell('circ', cx, cy, r, 12, floor='cell'); f.shell('rect', tx - 15, ty - 15, tx + 15, ty + 15, 4, floor='cell')
    f.spiral(tx, ty, 10, 'UP')
    f.room(cx - 60, cy - 60, cx + 60, cy + 60, "HAND'S CELLAR", dy=-8)
    for i in range(6): f.item('barrel', cx - 50 + i * 10, cy - 40, w=8)
    f.item('chest', cx - 40, cy + 10, w=16, h=10); f.item('chest', cx - 20, cy + 22, w=16, h=10)
    f.item('shelves', cx + 10, cy + 30, w=34, h=6)
    f.door(tx - 15, ty - 2, 'v', 10)
    out.append(f)
    f = Floor('Ground floor', box,
              "Guard at the door. The Hand's hall (audience, hearth, high table) fills the north; the records room "
              "(locked) holds letters on how the kingdom is really run. A side door east to the garden court.")
    f.shell('circ', cx, cy, r, 10); f.shell('rect', tx - 15, ty - 15, tx + 15, ty + 15, 4)
    f.spiral(tx, ty, 10, 'UP / DN')
    f.partition(cx - 64, cy + 34, cx + 52, cy + 34)
    f.partition(cx - 24, cy - 60, cx - 24, cy + 34)
    f.door(cx, cy + r - 5, 'h', 26, swing=-1); f.door(cx, cy + 34, 'h', 20)
    f.door(cx - 24, cy + 14, 'v', 14, kind='L'); f.door(tx - 15, ty - 2, 'v', 10)
    f.door(cx + r - 5, cy - 10, 'v', 16)
    f.label(cx + r + 4, cy - 26, 'to garden', small=True)
    f.room(cx - 24, cy - 60, cx + 60, cy + 30, "HAND'S HALL", dx=10, dy=-26)
    f.room(cx - 64, cy - 50, cx - 24, cy + 34, 'RECORDS|ROOM', alert=True, dy=4, floor='red')
    f.room(cx - 40, cy + 34, cx + 40, cy + 64, 'Entry', dy=6)
    f.item('hearth', cx + 4, cy - r + 10, w=26, h=10)
    f.item('table', cx - 8, cy - 30, w=48, h=10, chairs=True)
    f.item('shelves', cx - 60, cy - 30, w=6, h=50); f.item('chest', cx - 50, cy + 18, w=14, h=8)
    f.guard(cx - 18, cy + 52)
    f.item('bench', cx + 16, cy + 46, w=20, h=5)
    f.window(cx - 37, cy + 62, 'h', 14); f.window(cx + 37, cy + 62, 'h', 14)
    out.append(f)
    f = Floor('First floor', box,
              "The Hand's solar: his desk and letters at the great south window. The library behind, shelves all "
              "round the wall.")
    f.shell('circ', cx, cy, r, 10, floor='wood'); f.shell('rect', tx - 15, ty - 15, tx + 15, ty + 15, 4)
    f.spiral(tx, ty, 10, 'UP / DN')
    f.partition(cx - 64, cy - 6, cx + 64, cy - 6); f.door(cx + 20, cy - 6, 'h', 16, floor='wood')
    f.door(tx - 15, ty - 2, 'v', 10, floor='wood')
    f.room(cx - 60, cy - 6, cx + 60, cy + 60, "HAND'S SOLAR|(letters)", dy=-8)
    f.room(cx - 60, cy - 60, cx + 60, cy - 6, "Hand's library", dy=8)
    f.item('desk', cx - 14, cy + 40, w=28, h=10); f.item('chest', cx - 50, cy + 10, w=14, h=8)
    f.item('shelves', cx - 50, cy - 50, w=100, h=6); f.item('shelves', cx - 62, cy - 40, w=6, h=30)
    f.item('shelves', cx + 56, cy - 40, w=6, h=30); f.item('table', cx - 16, cy - 30, w=32, h=10, chairs=True)
    f.item('hearth', cx + 40, cy + 2, w=12, h=10)
    f.window(cx, cy + r - 5, 'h', 26); f.window(cx - 37, cy + 62, 'h', 14); f.window(cx + 37, cy + 62, 'h', 14)
    f.window(cx - 62, cy + 36, 'v', 12)
    out.append(f)
    f = Floor('Second floor', box,
              "The Hand's bedchamber. The ivy on the west face reaches this window: a way in, or out. Wardrobe and a "
              "garderobe in the wall's thickness.")
    f.shell('circ', cx, cy, r, 10, floor='wood'); f.shell('rect', tx - 15, ty - 15, tx + 15, ty + 15, 4)
    f.spiral(tx, ty, 10, 'DN')
    f.partition(cx + 20, cy - 66, cx + 20, cy - 14); f.partition(cx + 20, cy - 14, cx + 64, cy - 14)
    f.door(cx + 20, cy - 30, 'v', 12, floor='wood'); f.door(tx - 15, ty - 2, 'v', 10, floor='wood')
    f.room(cx - 60, cy - 60, cx + 20, cy + 60, "HAND'S|BEDCHAMBER", dy=18)
    f.room(cx + 20, cy - 60, cx + 60, cy - 14, 'Wardrobe', dy=4)
    f.item('bed', cx - 30, cy - 50, w=30, h=36, rich=True); f.item('chest', cx - 54, cy + 4, w=14, h=10)
    f.item('hearth', cx - 10, cy + r - 18, w=20, h=10); f.item('chest', cx + 28, cy - 50, w=20, h=8)
    f.window(cx - r + 5, cy + 30, 'v', 14); f.label(cx - r - 2, cy + 46, 'ivy', alert=True)
    f.window(cx, cy + r - 5, 'h', 16); f.window(cx + 37, cy + 62, 'h', 12)
    f.item('hatch', cx + 46, cy - 6, w=10, h=10); f.label(cx + 51, cy + 12, 'garderobe')
    out.append(f)
    return 'Tower of the Hand', out


def garden_court():
    f = Floor('Garden court (open to the sky)', (10, 10, 330, 280),
              "The Hand's garden. A covered walk on seven arches along the north wall (dry, shaded, a door to the "
              "Hand's tower at its west end). Lawn, four raised beds, clipped box, a two-tier fountain, stone benches. "
              "Private: the only way in is the door in the west wall from the Hand's tower; the low south wall has no "
              "gate. The ivy on the east wall can be climbed.")
    f.shell('rect', 20, 20, 320, 262, 10, floor='lawn')
    f.room(30, 30, 310, 74, 'COVERED WALK (arcade)', floor='court', dy=-8)
    for i in range(8):
        f.solid('rect', 30 + i * 40 - 3, 70, 30 + i * 40 + 3, 76)
    f.room(30, 74, 310, 92, '', floor='court')
    f.room(156, 92, 184, 252, '', floor='court'); f.room(30, 74, 60, 92, '', floor='court'); f.room(40, 156, 300, 172, '', floor='court')
    f.door(20, 83, 'v', 18, t=12); f.label(16, 66, "from the|Hand's tower", alert=True)
    f.label(170, 272, 'low south wall (no gate)', small=True)
    for (a, b, c, e) in ((54, 96, 140, 150), (200, 96, 286, 150), (54, 178, 140, 232), (200, 178, 286, 232)):
        f.item('bed_plants', a, b, w=c - a, h=e - b)
        for (bx, by) in ((a, b), (c, b), (a, e), (c, e)): f.item('bush', bx, by, w=8)
    f.item('water', 170, 164, w=44)
    f.item('bench', 98, 245, w=28, h=6); f.item('bench', 214, 245, w=28, h=6)
    f.label(314, 150, 'IVY|(climbable)', alert=True)
    f.label(170, 192, 'fountain', small=True)
    f.item('kael', 120, 82)
    return 'Garden court', [f]


def council():
    box = (10, 14, 250, 316)
    out = []
    f = Floor('Ground floor', box,
              "Turned lengthwise on the west side of the Court of the Hand; the door faces east into the court, through "
              "the porch tower (guards; locked at night). One lofty chamber: the map table of war plans down the middle, "
              "the dais under the great south window, the hearth on the west wall, the clerks' closet at the north end. "
              "SW turret: stair to the roof; SE turret: strong closet.")
    f.shell('rect', 44, 30, 164, 300, 8); f.shell('circ', 44, 298, 15, 5); f.shell('circ', 164, 298, 15, 5)
    f.shell('rect', 160, 150, 198, 206, 6)
    f.solid('rect', 26, 120, 46, 146)
    f.partition(52, 92, 156, 92); f.door(130, 92, 'h', 14)
    f.door(198, 178, 'v', 24, kind='L', swing=-1); f.door(164, 178, 'v', 18)
    f.spiral(44, 298, 8, 'UP'); f.door(52, 288, 'v', 10)
    f.room(52, 92, 156, 292, 'SMALL COUNCIL|CHAMBER', dy=-86)
    f.room(52, 38, 156, 92, "Clerks' closet", dy=14)
    f.room(166, 156, 192, 200, 'Porch', dy=-14)
    f.item('maptable', 86, 120, w=36, h=118); f.label(104, 246, 'map table', small=True)
    f.item('hearth', 52, 122, w=10, h=22); f.item('bench', 70, 262, w=68, h=20); f.label(104, 286, 'dais')
    f.item('shelves', 56, 40, w=96, h=6); f.item('desk', 64, 60, w=26, h=10); f.item('chest', 120, 62, w=16, h=10)
    f.guard(176, 168); f.guard(176, 190)
    f.window(104, 300, 'h', 40); f.window(164, 110, 'v', 20); f.window(164, 250, 'v', 20); f.window(44, 210, 'v', 20)
    f.item('chest', 158, 294, w=12, h=8)
    f.label(222, 170, 'to the|court', alert=True)
    out.append(f)
    f = Floor('Roof level', box,
              "Wall walk round the parapet; the turret stair comes up in the south-west corner. On top of the porch "
              "tower: the coin-counting room (locked), reached from the walk.")
    f.shell('rect', 44, 30, 164, 300, 8, floor='court'); f.shell('circ', 44, 298, 15, 5); f.shell('circ', 164, 298, 15, 5)
    f.shell('rect', 160, 150, 198, 206, 6, floor='gold')
    f.item('roofhatch', 58, 44, w=92, h=242); f.label(104, 170, 'hipped|slate roof', small=True)
    f.solid('rect', 26, 120, 46, 146)
    f.spiral(44, 298, 8, 'DN'); f.door(164, 178, 'v', 16, kind='L', floor='court')
    f.room(166, 156, 192, 200, 'COIN|COUNT-|ING', alert=True, dy=0, floor='gold')
    f.item('chest', 168, 196, w=10, h=6)
    f.label(104, 38, 'wall walk', small=True)
    out.append(f)
    return 'Small council chamber', out


def spymaster():
    box = (20, 50, 214, 150)
    out = []
    f = Floor('Cellar', box,
              "The real office. Reports on everyone (possibly on Kael) in a trapped chest; shelves of letters. A barred "
              "grating at street level gives the only light. Reached by a ladder from a hatch hidden under the "
              "counting-room rug.")
    f.shell('rect', 64, 60, 172, 128, 8, floor='cell')
    f.room(72, 68, 164, 120, 'REPORTS|CELLAR', alert=True, dx=-12, dy=-6)
    f.item('chest', 130, 104, w=18, h=10, trap=True); f.label(139, 92, 'trapped chest', alert=True)
    f.item('shelves', 96, 68, w=60, h=6); f.item('shelves', 158, 70, w=6, h=40)
    f.item('hatch', 76, 100, w=14, h=14); f.label(83, 120, 'ladder up', small=True)
    f.item('grate', 112, 124, w=16, h=4)
    out.append(f)
    f = Floor('Ground floor', box,
              "On the east side of the Court of the Hand, the door faces west into the court, through a little porch. "
              "It looks like any clerk's house: a 'counting room' with a merchant's ledgers in front, a hall-kitchen with "
              "the hearth behind. The cellar hatch is under the counting-room rug.")
    f.shell('rect', 64, 60, 172, 128, 6); f.solid('rect', 170, 78, 196, 110)
    f.shell('rect', 40, 80, 68, 124, 4)
    f.door(40, 102, 'v', 16, swing=1); f.door(64, 102, 'v', 14)
    f.partition(118, 66, 118, 122); f.door(118, 110, 'v', 12)
    f.room(70, 66, 118, 122, 'Counting|room', dy=-6)
    f.room(118, 66, 166, 122, 'Hall-|kitchen', dy=-12)
    f.room(44, 84, 64, 120, 'Porch', dy=0)
    f.item('hearth', 156, 84, w=10, h=22); f.item('table', 126, 96, w=26, h=10)
    f.item('desk', 72, 68, w=18, h=8); f.stair(98, 66, 116, 94, 'UP')
    f.item('hatch', 76, 100, w=14, h=14); f.label(84, 118, 'rug: hidden hatch', alert=True)
    f.window(92, 128, 'h', 10); f.window(148, 128, 'h', 10)
    f.label(30, 92, 'to the|court', alert=True)
    out.append(f)
    f = Floor('Upper floor', box,
              "The spymaster's office over the counting room: guard rotas, a castle map with pins, letters in code. His "
              "bedchamber behind, warm from the stack. A ladder to the attic dormer, which watches the ward.")
    f.shell('rect', 64, 60, 172, 128, 5, floor='wood'); f.solid('rect', 170, 78, 196, 110)
    f.partition(124, 66, 124, 122); f.door(124, 110, 'v', 12, floor='wood')
    f.room(70, 66, 124, 122, "SPYMASTER'S|OFFICE", dy=6)
    f.room(124, 66, 166, 122, 'Bedchamber', dy=10)
    f.item('desk', 72, 104, w=18, h=8); f.item('shelves', 70, 70, w=6, h=26)
    f.item('bed', 134, 70, w=20, h=24); f.item('chest', 140, 106, w=14, h=8)
    f.stair(98, 66, 116, 94, 'DN'); f.label(96, 140, 'guard rotas on the wall', small=True)
    f.window(92, 128, 'h', 10); f.window(148, 128, 'h', 10)
    out.append(f)
    return "Spymaster's house", out


def archive():
    box = (40, 10, 246, 168)
    out = []
    f = Floor('Ground floor', box,
              "On the south side of the Court of the Hand; the iron door faces north into the court. Two locked doors: "
              "the iron door into the keeper's lobby (guard), then an iron grille into the vault. Three stone-vaulted "
              "bays of presses and chests: old records, the royal line, and on the table the decades-old floor plan of "
              "the keep (it fills large map areas at once and hints at the escape network, but some walls are now doors "
              "and some rooms are bricked up). No fire, no light but lamps.")
    f.shell('rect', 70, 56, 230, 150, 12, floor='cell'); f.shell('rect', 124, 26, 176, 62, 6)
    f.door(150, 26, 'h', 20, kind='iron'); f.door(150, 62, 'h', 18, kind='iron')
    f.room(130, 32, 170, 54, 'Lobby', dx=-8, dy=0)
    f.room(82, 68, 218, 138, 'ARCHIVE VAULT', dy=-22)
    for xx in (126, 174):
        f.partition(xx, 68, xx, 72, t=4); f.partition(xx, 134, xx, 138, t=4)
    f.item('shelves', 84, 68, w=40, h=6); f.item('shelves', 178, 68, w=36, h=6)
    f.item('shelves', 84, 132, w=40, h=6); f.item('shelves', 176, 132, w=36, h=6)
    f.item('shelves', 212, 74, w=6, h=56); f.item('shelves', 82, 74, w=6, h=56)
    f.item('maptable', 130, 94, w=40, h=18); f.label(150, 124, 'old floor plan', alert=True)
    for i in range(3): f.item('chest', 92, 84 + i * 14, w=14, h=10)
    f.item('desk', 154, 34, w=14, h=8); f.guard(136, 46)
    f.spiral(218, 140, 6, 'UP')
    f.window(112, 150, 'h', 8); f.window(188, 150, 'h', 8)
    f.label(150, 16, 'to the court', alert=True)
    out.append(f)
    f = Floor('Roof', box, "Wall walk behind the battlements round a stone-slab roof (nothing up here burns). "
                           "The keeper's stair comes up in the south-east corner.")
    f.shell('rect', 70, 56, 230, 150, 7, floor='court'); f.shell('rect', 124, 26, 176, 62, 6, floor='cell')
    f.item('roofhatch', 82, 68, w=136, h=70); f.label(150, 104, 'stone-slab vault roof', small=True)
    f.label(150, 40, 'lobby roof', small=True)
    f.spiral(218, 140, 6, 'DN'); f.label(150, 146, 'wall walk', small=True)
    out.append(f)
    return 'Archive vault', out


def rookery():
    cx, cy, r = 140, 160, 46
    box = (50, 104, 224, 206)
    sp = (166, 136)
    out = []
    f = Floor('Ground floor', box,
              "The Maester's hall, used as the infirmary: cots, a brazier, the physic table. The herb & poison store "
              "in the lean-to is locked. The door is in the west porch.")
    f.shell('circ', cx, cy, r, 9); f.shell('rect', 74, 140, 100, 180, 5); f.shell('rect', 180, 140, 214, 186, 4)
    f.door(76, 160, 'v', 16, swing=1); f.door(cx - r + 4, 160, 'v', 14); f.door(cx + r - 4, 162, 'v', 12, kind='L')
    f.door(197, 186, 'h', 14, kind='L', swing=-1)
    f.spiral(*sp, 9, 'UP')
    f.room(cx - 36, cy - 36, cx + 30, cy + 36, "MAESTER'S HALL|(infirmary)", dy=10)
    f.room(184, 144, 210, 182, 'HERB &|POISON', alert=True, dy=0, floor='red')
    f.room(80, 146, 96, 176, 'Porch', dy=0)
    for i in range(3): f.item('bed', cx - 30 + i * 18, cy + 14, w=12, h=20)
    f.item('table', cx - 24, cy - 26, w=26, h=10); f.item('cauldron', cx + 8, cy - 4, w=10)
    f.item('shelves', 186, 144, w=24, h=5)
    f.window(cx, cy + r - 4, 'h', 10)
    out.append(f)
    f = Floor('First floor', box, "The library: chained books on lecterns, shelves round the wall, a reading desk at the "
                                   "two-light window.")
    f.shell('circ', cx, cy, r, 8, floor='wood'); f.spiral(*sp, 9, 'UP / DN')
    f.room(cx - 36, cy - 36, cx + 30, cy + 36, "MAESTER'S|LIBRARY", dy=6)
    f.item('shelves', cx - 34, cy - 36, w=40, h=5); f.item('shelves', cx - 40, cy - 20, w=5, h=40)
    f.item('desk', cx - 8, cy + 24, w=22, h=8)
    f.window(cx - 19, cy + r - 4, 'h', 18); f.window(cx + 28, cy + 36, 'h', 10)
    out.append(f)
    f = Floor('Second floor', box, "The Maester's chambers: his bed, and the desk where every letter is written, sealed "
                                    "and read. Apprentices sleep on pallets by the stair.")
    f.shell('circ', cx, cy, r, 8, floor='wood'); f.spiral(*sp, 9, 'UP / DN')
    f.room(cx - 36, cy - 36, cx + 30, cy + 36, "MAESTER'S|CHAMBERS", dy=6)
    f.item('bed', cx - 34, cy - 10, w=14, h=24); f.item('desk', cx - 2, cy + 22, w=22, h=8); f.label(cx + 10, cy + 40, 'letters', alert=True)
    f.item('bunk', cx - 18, cy - 36, w=10, h=18); f.item('bunk', cx - 6, cy - 38, w=10, h=18); f.label(cx - 8, cy - 42, 'apprentices', small=True)
    f.window(cx + 9, cy + r - 4, 'h', 12); f.window(cx - 35, cy + 30, 'h', 10)
    out.append(f)
    f = Floor('Rookery (top, timber)', box, "The ravens: perches round the bird holes, cages for the birds of each city, "
                                             "a message desk. Every message in and out passes here: a chance to send a "
                                             "false one.")
    f.shell('circ', cx, cy, r, 6, floor='wood'); f.spiral(*sp, 9, 'DN')
    f.room(cx - 36, cy - 36, cx + 30, cy + 36, 'ROOKERY', alert=True, dy=-14)
    f.item('perch', cx - 36, cy + 30, w=40); f.item('perch', cx - 30, cy - 34, w=36)
    for i in range(3): f.item('cage', cx - 38 + i * 12, cy - 18, w=10, h=10)
    f.item('desk', cx - 6, cy + 4, w=20, h=8)
    for a in (-60, -30, 0, 30, 60):
        f.window(cx - r * math.sin(math.radians(a)), cy + r * math.cos(math.radians(a)) - 3, 'h', 6)
    out.append(f)
    return "Maester's rookery", out


LEGEND = [('door', (150, 98, 52)), ('locked door (L)', (190, 40, 40)), ('iron door (I)', (40, 40, 46)),
          ('window', (110, 160, 210)), ('guard (G)', (200, 40, 40)), ('hearth', (236, 120, 40)),
          ('Kael (26 px)', (60, 110, 200))]


def sheet(title, floors, path):
    ims = [render_floor(f) for f in floors]
    pad = 24
    cols = len(ims) if sum(i.width for i in ims) < 2900 else 2
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    frows = [floors[i:i + cols] for i in range(0, len(floors), cols)]
    nh = 120
    W = max(sum(i.width for i in r) + pad * (len(r) + 1) for r in rows)
    H = 90 + sum(max(i.height for i in r) + nh + 40 for r in rows) + 40
    S = Image.new('RGB', (max(W, 900), H), BG)
    d = ImageDraw.Draw(S)
    d.text((pad, 20), title, font=F(30, True), fill=INK)
    d.text((pad, 58), '1 square = 1 tile (16 px).  Plans fit the exterior design; north is up.', font=F(14), fill=MUT)
    lx = S.width - pad
    for name, col in reversed(LEGEND):
        w = d.textlength(name, font=F(13)) + 26
        lx -= w
        d.rectangle((lx, 28, lx + 14, 42), fill=col); d.text((lx + 18, 35), name, font=F(13), fill=INK, anchor='lm')
    y = 90
    for r, fr in zip(rows, frows):
        x = pad
        h = max(i.height for i in r)
        for im, fl in zip(r, fr):
            d.text((x, y), fl.name, font=F(18, True), fill=INK)
            S.paste(im, (x, y + 28))
            d.rectangle((x - 1, y + 27, x + im.width, y + 28 + im.height), outline=MUT)
            ty = y + 36 + h
            for l in textwrap.wrap(fl.note, max(30, im.width // 8)):
                d.text((x, ty), l, font=F(13), fill=INK); ty += 18
            x += im.width + pad
        y += h + nh + 40
    S.save(path)
    return S.size


ALL = [kitchens, hand_tower, garden_court, council, spymaster, archive, rookery]
if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for i, fn in enumerate(ALL, 1):
        title, floors = fn()
        p = os.path.join(out, f'{i}_{fn.__name__}_interior.png')
        print(p, sheet(title, floors, p))
