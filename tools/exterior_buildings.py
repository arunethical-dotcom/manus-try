#!/usr/bin/env python3
"""Plan-accurate exterior prototypes for the keep buildings not yet in the game (plan sheets: lower ward, sister &
chapel, gates/ward/courts, working yards). Drawn with tools/exterior_kit.py. Preview only.

    python3 tools/exterior_buildings.py OUTDIR [name ...]
"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exterior_kit import Scene, A

T = 16          # tile
F = 80          # storey


def crop(img, pad=6):
    bb = img.getbbox()
    return img.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), bb[2] + pad, bb[3] + pad))


# ---------------------------------------------------------------- Kingsguard hall (lower ward)
def kingsguard_hall():
    """Round hall of three floors (round hall / commander & armory / six knights' cells) under a conical roof; spiral
    stair turret on the south-east, one floor taller; door on the south. Diameter 10 tiles."""
    S = Scene(300, 300, ground='grass')
    cx, cy, r = 150, 150, 80
    S.paint_ground(S.circ(cx, cy, r + 26), 'cobble')
    S.paint_ground(S.rect(cx - 22, cy + r, cx + 6, 300), 'cobble')
    o = S.cyl(cx, cy, r, 3 * F, courses=[F, 2 * F], gold_course=True)
    S.put(S.circ(cx, cy, r + 7) & ~S.circ(cx, cy, r), 14, 'stone_top', o)            # plinth
    S.cone(cx, cy, r + 8, 3 * F - 2, 150, obj=o)
    # eaves: corbel band under the roof
    S.objs[o]['courses'].append(3 * F - 10)
    a = np.deg2rad(40); tx, ty = cx + (r + 4) * np.cos(a), cy + (r + 4) * np.sin(a)
    t = S.cyl(tx, ty, 24, 4 * F - 20, courses=[F, 2 * F, 3 * F], gold_course=True)
    S.cone(tx, ty, 28, 4 * F - 22, 70, obj=t)
    S.door(o, 8, 0, w=24, h=44, gold=True)
    for uu in (-48, 56):
        S.window(o, uu, 30, 'slit', h=26)
    for uu in (-52, 8, 60):
        S.window(o, uu, F + 18, 'lancet', w=12, h=34, lights=1, gold=True)
    for uu in (-60, -20, 20, 60):
        S.window(o, uu, 2 * F + 22, 'lancet', w=10, h=28)
    for z in (30, F + 30, 2 * F + 30, 3 * F + 20):
        S.window(t, 0, z, 'slit', h=22)
    return S.render()


# ---------------------------------------------------------------- Chapel (sister & chapel sheet)
def chapel():
    """Nave (6 x 14 tiles, ridge north-south, so its gable faces the camera), vestry on the north-east under a hipped
    roof, and the bell tower over the south porch: porch / ringing room / bell chamber under a spire."""
    S = Scene(260, 380, ground='grass')
    x0, x1, y0, y1 = 70, 166, 40, 264
    S.paint_ground(S.rect(x0 - 14, y0 - 14, x1 + 14, y1 + 14), 'flag')
    S.paint_ground(S.rect(100, y1, 136, 380), 'flag')
    nave = S.box(x0, y0, x1, y1, 112, wall='ashlar', courses=[14])
    S.gable(x0, y0, x1, y1, 112, pitch=1.05, axis='y', obj=nave)
    v = S.box(x1, 60, x1 + 58, 116, 80, wall='ashlar', courses=[14])
    S.hip(x1, 60, x1 + 58, 116, 80, pitch=0.8, obj=v)
    # buttresses along the west wall (seen as stepped tops)
    for by in range(70, 250, 44):
        b = S.box(x0 - 10, by, x0, by + 10, 70, wall='ashlar')
        S.put(S.rect(x0 - 10, by, x0, by + 10), 70 + (S.XX - (x0 - 10)) * 2.2, 'stone_top', b)
    # bell tower over the porch, centred on the nave's south gable
    tx0, tx1, ty0, ty1 = 94, 142, 248, 300
    tw = S.box(tx0, ty0, tx1, ty1, 3 * 64, wall='ashlar', courses=[64, 128, 3 * 64 - 4], gold_course=True)
    S.pyramid(tx0 - 5, ty0 - 5, tx1 + 5, ty1 + 5, 3 * 64 - 2, 130, obj=tw)
    for cxp in (tx0 + 4, tx1 - 4):                                # corner pinnacles
        p = S.box(cxp - 4, ty1 - 8, cxp + 4, ty1, 3 * 64 + 6, wall='ashlar')
        S.put(S.circ(cxp, ty1 - 4, 3), 3 * 64 + 22, 'gold', p)
    S.door(tw, 118, 0, w=22, h=46, gold=True)
    S.window(tw, 118, 64 + 18, 'slit', h=30)
    S.window(tw, 109, 128 + 14, 'louvre', w=12, h=40)
    S.window(tw, 127, 128 + 14, 'louvre', w=12, h=40)
    # nave south gable: a lancet each side of the tower, rose window above it
    S.window(nave, 80, 40, 'lancet', w=10, h=40)
    S.window(nave, 156, 40, 'lancet', w=10, h=40)
    S.window(v, x1 + 29, 22, 'lancet', w=10, h=30)
    S.door(v, x1 + 12, 0, w=14, h=32, kind='square')
    return S.render()


# ---------------------------------------------------------------- Inner gatehouse (lower ward)
def inner_gatehouse():
    """Gate passage between two guard rooms, round stair towers on the south corners, portcullis chamber above."""
    S = Scene(320, 230, ground='grass')
    S.paint_ground(S.rect(140, 0, 180, 230), 'cobble')
    b = S.box(70, 50, 250, 150, 2 * F, courses=[F], gold_course=True)
    S.battlements(S.rect(70, 50, 250, 150), 2 * F, b)
    for cxp in (78, 242):
        t = S.cyl(cxp, 150, 34, 2 * F + 40, courses=[F, 2 * F], gold_course=True)
        S.battlements(S.circ(cxp, 150, 34), 2 * F + 40, t, along=np.arctan2(S.YY - 150, S.XX - cxp) * 34)
        for z in (28, F + 28, 2 * F + 14):
            S.window(t, 0, z, 'slit', h=24)
    S.door(b, 160, 0, w=34, h=64, open=True)
    S.window(b, 160, 10, 'slit', h=0)                 # (keeps deco list order)
    S.window(b, 125, F + 20, 'lancet', w=12, h=32, lights=1, gold=True)
    S.window(b, 195, F + 20, 'lancet', w=12, h=32, lights=1, gold=True)
    S.window(b, 125, 26, 'slit', h=26); S.window(b, 195, 26, 'slit', h=26)
    img = S.render()
    # portcullis teeth in the arch
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    _, sy = S.screen(160, 150, 0)
    for x in range(146, 176, 5):
        d.line((x, sy - 58, x, sy - 6), fill=(60, 60, 66, 255), width=2)
    for yy in range(sy - 54, sy - 6, 10):
        d.line((146, yy, 174, yy), fill=(60, 60, 66, 255), width=1)
    return img


# ---------------------------------------------------------------- Alarm bell tower (gates sheet)
def alarm_bell_tower():
    """Small square tower (4 x 4 tiles): rope room below, bell stage open on four sides above (the bell hangs in the
    south opening), pyramid roof with a gold finial."""
    S = Scene(150, 170, ground='cobble')
    t = S.box(40, 40, 104, 104, F + 58, courses=[F, F + 56], gold_course=True)
    S.pyramid(34, 34, 110, 110, F + 56, 64, obj=t)
    S.objs[t]['eave'] = F + 56
    S.opening(t, 50, 94, F + 6, F + 50)
    S.door(t, 72, 0, w=18, h=38, kind='square')
    S.window(t, 72, 46, 'slit', h=20)

    def bell(img, S_):
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        x, y = S_.screen(72, 104, F + 44)
        d.line((x, y, x, y + 6), fill=(60, 50, 40, 255), width=2)
        d.polygon([(x - 4, y + 6), (x + 4, y + 6), (x + 9, y + 26), (x - 9, y + 26)], fill=(214, 158, 40, 255),
                  outline=(120, 80, 20, 255))
        d.line((x - 2, y + 9, x - 5, y + 23), fill=(250, 220, 120, 255))
        d.rectangle((x - 10, y + 25, x + 10, y + 28), fill=(170, 116, 30, 255), outline=(100, 66, 16, 255))
        d.line((x, y + 28, x, y + 40), fill=(220, 210, 180, 255))         # rope down to the rope room
        return img
    S.post.append(bell)
    return S.render()


# ---------------------------------------------------------------- Stables (lower ward)
def stables():
    """Stalls for ten horses with a hay loft above, then tack room and farrier (with forge chimney). One storey and a
    loft, timber frame on a stone plinth, gabled roof (ridge east-west)."""
    S = Scene(520, 170, ground='grass')
    S.paint_ground(S.rect(0, 118, 520, 170), 'dirt')
    x0, x1, y0, y1 = 20, 500, 40, 116
    b = S.box(x0, y0, x1, y1, 64, wall='timber')
    S.gable(x0, y0, x1, y1, 64, pitch=0.85, axis='x', obj=b)
    ch = S.box(470, 52, 486, 66, 150, wall='ashlar')
    S.put(S.rect(472, 54, 484, 64), 146, 'dark', ch)
    for i in range(10):                                            # stable doors (split, top half open)
        u = 40 + i * 36
        S.door(b, u, 0, w=22, h=40, kind='square')
        S.window(b, u, 26, 'louvre', w=18, h=12)
    S.door(b, 418, 0, w=16, h=38, kind='square')                   # tack
    S.door(b, 466, 0, w=16, h=38, kind='square')                   # farrier
    S.window(b, 442, 22, 'square', w=10, h=12)
    for u in (110, 220, 330):                                       # loft hatches in the roof
        S.window(b, u, 50, 'louvre', w=16, h=10)
    S.put(S.rect(60, 120, 76, 130), 8, 'water', 0)                  # trough
    return S.render()


# ---------------------------------------------------------------- Timber yard buildings (working yards sheet)
def _timber(w, d, eave, pitch=0.85, wall='timber', doors=(), windows=(), louvres=(), chimney=None, ground='dirt',
            extra=None, mat='slate'):
    S = Scene(w + 60, d + 120, ground='grass')
    S.paint_ground(S.rect(0, d + 34, w + 60, d + 120), ground)
    b = S.box(30, 30, 30 + w, 30 + d, eave, wall=wall)
    S.gable(30, 30, 30 + w, 30 + d, eave, pitch=pitch, axis='x', obj=b, mat=mat)
    if chimney:
        cxp = 30 + chimney
        c = S.box(cxp - 8, 36, cxp + 8, 50, eave + d * pitch / 2 + 26, wall='ashlar')
        S.put(S.rect(cxp - 6, 38, cxp + 6, 48), eave + d * pitch / 2 + 22, 'dark', c)
    for u, kind, wd in doors:
        S.door(b, 30 + u, 0, w=wd, h=38, kind=kind, cart=wd > 30)
    for u, z in windows:
        S.window(b, 30 + u, z, 'square', w=12, h=14, blue=True)
    for u, z, wd in louvres:
        S.window(b, 30 + u, z, 'louvre', w=wd, h=12)
    if extra: extra(S, b)
    return S.render()


def laundry():
    """Wash house: tubs and a water boiler (chimney), washing lines in the yard, drying loft above."""
    def lines(S, b):
        for x in (40, 150):
            S.put(S.rect(x, 140, x + 3, 143), 40, 'oak', 0)

        def cloth(img, S_):
            from PIL import ImageDraw
            d = ImageDraw.Draw(img)
            xa, ya = S_.screen(41, 141, 38); xb, yb = S_.screen(151, 141, 38)
            d.line((xa, ya, xb, yb), fill=(220, 210, 180, 255))
            cols = [(236, 236, 228), (150, 60, 60), (236, 236, 228), (80, 110, 160), (236, 236, 228)]
            for i, c in enumerate(cols):
                x = xa + 10 + i * 20
                d.rectangle((x, ya + 1, x + 12, ya + 14 + (i % 2) * 4), fill=c + (255,), outline=(120, 110, 96, 255))
            return img
        S.post.append(cloth)
    img = _timber(150, 80, 60, doors=[(70, 'square', 18)], windows=[(30, 18), (115, 18)], louvres=[(75, 50, 18)],
                  chimney=130, extra=lines)
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    return img


def servants_hall():
    """Bunks and one long table: long low building, hearth chimney at the east end."""
    return _timber(200, 80, 60, doors=[(110, 'square', 18)], windows=[(30, 18), (70, 18), (150, 18)],
                   louvres=[(60, 50, 16), (150, 50, 16)], chimney=176)


def storehouses():
    """Larder and buttery, each with its own door; hoist beam over the loading door, loft above."""
    def hoist(S, b):
        def beam(img, S_):
            from PIL import ImageDraw
            d = ImageDraw.Draw(img)
            x, y = S_.screen(120, 114, 64)
            d.rectangle((x - 2, y - 2, x + 2, y + 10), fill=(110, 66, 34, 255), outline=(60, 36, 18, 255))
            d.line((x, y + 10, x, y + 34), fill=(200, 180, 140, 255))
            d.rectangle((x - 3, y + 34, x + 3, y + 37), fill=(70, 70, 76, 255))
            return img
        S.post.append(beam)
    return _timber(180, 84, 66, doors=[(45, 'square', 18), (135, 'square', 18)], louvres=[(90, 52, 20)],
                   extra=hoist)


def stewards_house():
    """Two floors: office below (locked door, key board), bedroom above; jettied upper floor."""
    S = Scene(150, 200, ground='grass')
    S.paint_ground(S.rect(0, 130, 150, 200), 'dirt')
    b = S.box(30, 30, 120, 118, 2 * F - 20, wall='timber', courses=[F - 10])
    S.gable(30, 30, 120, 118, 2 * F - 20, pitch=0.95, axis='y', obj=b)
    c = S.box(100, 40, 114, 54, 2 * F + 50, wall='ashlar')
    S.put(S.rect(102, 42, 112, 52), 2 * F + 46, 'dark', c)
    S.door(b, 60, 0, w=18, h=38, kind='square')
    S.window(b, 96, 18, 'square', w=12, h=14, blue=True)
    S.window(b, 56, F + 4, 'square', w=12, h=16, blue=True)
    S.window(b, 96, F + 4, 'square', w=12, h=16, blue=True)
    return S.render()


def kennels():
    """Lean-to against the wall: five pens, open front with low gates."""
    S = Scene(240, 130, ground='grass')
    S.paint_ground(S.rect(0, 76, 240, 130), 'dirt')
    wall = S.box(10, 20, 230, 36, 90, wall='ashlar')
    b = S.box(20, 36, 220, 74, 40, wall='plank')
    S.put(S.rect(16, 34, 224, 78), 46 + (78 - S.YY) * 0.9, 'slate', b)
    S.objs[b]['eave'] = 44; S.objs[b]['roof'] = 'slate'; S.objs[b]['ridge_axis'] = 'x'
    for i in range(5):
        S.opening(b, 24 + i * 40, 56 + i * 40, 0, 34)
        S.window(b, 40 + i * 40, 0, 'louvre', w=24, h=12)          # low gate
    return S.render()


def hay_barn():
    """Open floor and loft, wide cart doors, hay bales; ladder inside."""
    def bales(S, b):
        for (x, y) in ((40, 140), (58, 142), (48, 152)):
            S.put(S.rect(x, y, x + 16, y + 10), 10, 'hay', 0)
    return _timber(150, 100, 64, pitch=0.95, wall='plank', doors=[(75, 'square', 44)], louvres=[(75, 58, 26)],
                   extra=bales, mat='thatch')


def larder_pantry_buttery():
    """Three stores in a row, each with its own locked door; loft above. Stone, slate roof."""
    S = Scene(330, 160, ground='grass')
    S.paint_ground(S.rect(0, 112, 330, 160), 'cobble')
    b = S.box(20, 30, 310, 110, 64, wall='ashlar', courses=[10])
    S.gable(20, 30, 310, 110, 64, pitch=0.8, axis='x', obj=b)
    for u in (68, 165, 262):
        S.door(b, u, 0, w=18, h=38, kind='square')
        S.window(b, u + 30, 22, 'slit', h=18)
    for u in (115, 212):                                            # party walls: stone copings over the roof
        m = S.rect(u - 3, 24, u + 3, 116)
        S.put(m, S.Hf + 4, 'stone_top', b)
    return S.render()


# ---------------------------------------------------------------- Courts
def garden_court():
    """The Hand's walled garden: covered walk on posts along the north wall, four beds round a fountain, ivy on the
    east curtain, gate to the ward on the south (locked at night), door from the Tower of the Hand on the west."""
    S = Scene(300, 260, ground='grass')
    x0, x1, y0, y1 = 20, 280, 20, 240
    wall = S.new(kind='box', wall='ashlar', eave=60)
    ring = S.rect(x0, y0, x1, y1) & ~S.rect(x0 + 10, y0 + 10, x1 - 10, y1 - 10)
    south = S.rect(x0, y1 - 10, x1, y1)
    S.put(ring & ~south, 60, 'stone_top', wall)
    S.put(ring & ~south & ((S.XX + S.YY) % 23 < 14) & ~S.rect(x0 + 4, y0 + 4, x1 - 4, y1), 74, 'stone_top', wall)
    S.put(south, 22, 'stone_top', wall)                    # low south wall, so the garden can be seen from the ward
    ivy = S.rect(x1 - 10, y0, x1, y1)
    S.put(ivy, 61, 'hedge', wall)
    S.put(S.rect(x0 + 120, y1 - 10, x0 + 150, y1), 0, 'flag', 0, mode='set')        # gate
    S.paint_ground(S.rect(x0 + 10, y0 + 10, x1 - 10, y1 - 10), 'grass')
    S.paint_ground(S.rect(x0 + 10, y0 + 50, x1 - 10, y1 - 10) & ~(S.rect(x0 + 40, y0 + 80, x1 - 40, y1 - 40)), 'flag')
    walk = S.new(kind='box', wall='plank', eave=50)
    S.put(S.rect(x0 + 10, y0 + 10, x1 - 10, y0 + 50), 50 + (y0 + 50 - S.YY) * 0.5, 'slate', walk)
    S.objs[walk]['roof'] = 'slate'; S.objs[walk]['ridge_axis'] = 'x'
    for px in range(x0 + 24, x1 - 10, 40):
        S.put(S.rect(px, y0 + 48, px + 4, y0 + 52), 48, 'oak', walk)
    S.opening(walk, x0 + 10, x1 - 10, 0, 46)
    for (a, b) in ((x0 + 50, y0 + 90), (x0 + 150, y0 + 90), (x0 + 50, y0 + 150), (x0 + 150, y0 + 150)):
        S.put(S.rect(a, b, a + 60, b + 40) & ~S.rect(a + 3, b + 3, a + 57, b + 37), 6, 'hedge', 0)
        S.paint_ground(S.rect(a + 3, b + 3, a + 57, b + 37), 'bed')
    f = S.cyl(150, 140, 20, 10, wall='ashlar', top='water')
    S.put(S.circ(150, 140, 5), 26, 'stone_top', f)
    S.put(S.circ(150, 140, 2), 32, 'water', f)
    S.door(wall, x0 + 135, 0, w=26, h=20, kind='square')
    return S.render()


def service_court():
    """Yard inside the supply gate. Sheds stand against the walls so carts can turn in the middle: well house (roof
    on four posts), woodshed, cart shed (open front), kennels, water trough, drain, hay barn."""
    S = Scene(560, 330, ground='cobble')
    x0, x1, y0, y1 = 10, 550, 10, 320
    wl = S.new(kind='box', wall='ashlar', eave=70)
    S.put(S.rect(x0, y0, x1, y0 + 14), 70, 'stone_top', wl)
    S.put(S.rect(x0, y0, x0 + 14, y1), 70, 'stone_top', wl)
    S.put(S.rect(x1 - 14, y0, x1, y1), 70, 'stone_top', wl)
    S.put(S.rect(250, y0, 300, y0 + 14), 0, 'cobble', 0, mode='set')                 # supply gate
    # well house: roof on four posts over the well
    wh = S.new(kind='box', wall='plank', eave=50)
    S.put(S.circ(80, 80, 18), 12, 'stone_top', wh); S.put(S.circ(80, 80, 12), 2, 'water', wh)
    for (a, b) in ((52, 52), (104, 52), (52, 104), (104, 104)):
        S.put(S.rect(a, b, a + 5, b + 5), 50, 'oak', wh)
    S.pyramid(46, 46, 114, 114, 50, 30, obj=wh, finial=False)
    # woodshed (open front, log stacks)
    w = S.box(190, 26, 340, 86, 50, wall='plank')
    S.gable(190, 26, 340, 86, 50, pitch=0.7, axis='x', obj=w)
    S.opening(w, 200, 330, 0, 44)
    for i in range(6): S.put(S.rect(205 + i * 20, 70, 220 + i * 20, 84), 20, 'plank', w)
    # cart shed, open front, two carts
    c = S.box(400, 26, 536, 100, 54, wall='plank')
    S.gable(400, 26, 536, 100, 54, pitch=0.7, axis='x', obj=c)
    S.opening(c, 410, 526, 0, 48)
    # kennels (south-west), hay barn (south-east)
    k = S.box(24, 230, 190, 300, 44, wall='plank')
    S.gable(24, 230, 190, 300, 44, pitch=0.7, axis='x', obj=k)
    for i in range(4): S.opening(k, 34 + i * 40, 64 + i * 40, 0, 30)
    h = S.box(400, 210, 536, 300, 60, wall='plank')
    S.gable(400, 210, 536, 300, 60, pitch=0.9, axis='x', obj=h, mat='thatch')
    S.door(h, 468, 0, w=44, h=40, kind='square', cart=True)
    S.window(h, 468, 50, 'louvre', w=24, h=12)
    S.put(S.rect(240, 250, 290, 268), 10, 'water', 0); S.put(S.rect(238, 248, 292, 270) & ~S.rect(240, 250, 290, 268), 12, 'oak', 0)
    S.put(S.rect(330, 254, 344, 266), -0.4, 'iron', 0, mode='set')
    S.paint_ground(S.rect(240, y0 + 14, 310, 200), 'dirt')
    return S.render()


ALL = dict(kingsguard_hall=kingsguard_hall, chapel=chapel, inner_gatehouse=inner_gatehouse,
           alarm_bell_tower=alarm_bell_tower, stables=stables, laundry=laundry, servants_hall=servants_hall,
           storehouses=storehouses, stewards_house=stewards_house, kennels=kennels, hay_barn=hay_barn,
           larder_pantry_buttery=larder_pantry_buttery, garden_court=garden_court, service_court=service_court)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(ALL)
    for n in names:
        img = crop(ALL[n]())
        img.save(os.path.join(out, n + '.png'))
        print(n, img.size)
