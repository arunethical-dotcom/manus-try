#!/usr/bin/env python3
"""Plan-accurate exterior prototypes for the keep buildings not yet in the game (plan sheets: lower ward, sister &
chapel, gates/ward/courts, working yards). Drawn with tools/exterior_kit.py. Preview only.

    python3 tools/exterior_buildings.py OUTDIR [name ...]
"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exterior_kit import Scene, A, post1x
from exterior_props import *

T = 16          # tile
F = 80          # storey


def crop(img, pad=6):
    bb = img.getbbox()
    return img.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), bb[2] + pad, bb[3] + pad))


# ---------------------------------------------------------------- Kingsguard hall (lower ward)
def kingsguard_hall():
    """Kingsguard hall, built to the plan's section: a round keep of three floors (round hall / Lord Commander's
    chamber, armory, lobby / six knights' cells) whose walls rise past the top floor into a battlemented parapet on a
    machicolated corbel table; the conical roof stands INSIDE the parapet, behind a wall walk (as the section draws
    it). The spiral stair turret on the south-east climbs one stage higher, to the wall walk and a look-out, under
    its own cone.
    Engineering: battered plinth (talus) so the base sheds water and resists mining; a ring of stone at each floor
    line where the joists bear; openings narrow at the bottom (slits on the ground floor, which is the defended
    level), larger lancets above; the six cells each get one window, centred on the cell (cells are 60 deg apart);
    the stair's slits climb with the spiral; the door is raised three steps and set in a gilded arch."""
    S = Scene(330, 330, ground='grass')
    cx, cy, r = 160, 150, 80
    H3 = 3 * F                       # top of the third floor = wall walk
    PAR = H3 + 22                    # parapet
    S.paint_ground(S.circ(cx, cy, r + 34), 'cobble')
    S.paint_ground(S.rect(cx - 20, cy + r, cx + 20, 330), 'flag')
    o = S.cyl(cx, cy, r, PAR, courses=[F, 2 * F], gold_course=True, machi=H3)
    d = np.hypot(S.XX - cx, S.YY - cy)
    pl = S.cyl(cx, cy, r + 6, 26, courses=[], wall='ashlar', top='stone_top')   # projecting plinth with a cap
    S.put((d >= r + 6) & (d < r + 9), 8, 'stone_top', pl)                  # footing course
    # parapet: merlons round the rim, crenels between
    rim = S.circ(cx, cy, r) & ~S.circ(cx, cy, r - 9)
    ang = np.arctan2(S.YY - cy, S.XX - cx) * r
    S.put(rim & ((ang % 23) < 14), PAR + 14, 'stone_top', o)
    # wall walk inside the parapet, then the conical roof standing on the inner wall
    S.put(S.circ(cx, cy, r - 9), H3 + 2, 'walk', o, mode='set')
    rr = r - 18
    S.cone(cx, cy, rr, H3 + 2, 128, obj=o)
    S.objs[o]['eave'] = 1e9                                               # walls run straight up into the parapet
    # entrance: three steps up to a gilded arched door on the south
    st = S.new(kind='box', wall='ashlar')
    for i, h in enumerate((20, 13, 6)):                                   # flight up to the plinth top (door sill)
        S.put(S.rect(cx - 18 - 3 * i, cy + r + 4 + 7 * i, cx + 18 + 3 * i, cy + r + 11 + 7 * i), h, 'walk', st)
    S.door(o, 0, 26, w=26, h=46, gold=True)
    # Openings are stacked in vertical bays, one above the other (so the masonry between them carries straight
    # down), symmetrical about the door axis; sills sit 22 px (~1.5 m) above each floor; openings grow with height:
    # ground floor (the defended level) = cross loops, first floor = tall gilded lancets, second = cell lancets.
    # Bays: the door axis (0 deg) and 36 deg either side; the east bay is behind the stair turret, so it is blind.
    bays = (36, 0)            # +u runs west round the drum (u = 0 due south)
    for a in bays:
        uu = np.deg2rad(a) * r
        if a != 0:
            S.window(o, uu, 36, 'slit', h=30)
        S.window(o, uu, F + 18, 'lancet', w=14, h=44, lights=2 if a == 0 else 1, gold=True)
        S.window(o, uu, 2 * F + 18, 'lancet', w=12, h=38, lights=1)
    S.window(o, np.deg2rad(72) * r, F + 18, 'lancet', w=14, h=44, gold=True)
    S.window(o, np.deg2rad(72) * r, 2 * F + 18, 'lancet', w=12, h=38)
    S.window(o, np.deg2rad(72) * r, 36, 'slit', h=30)
    # stair turret on the south-east, engaged in the wall, one stage higher with its own parapet ring and cone
    a = np.deg2rad(42); tx, ty = cx + (r + 2) * np.cos(a), cy + (r + 2) * np.sin(a)
    tr = 26
    t = S.cyl(tx, ty, tr, PAR + 46, courses=[F, 2 * F], gold_course=True, machi=PAR + 26)
    dt = np.hypot(S.XX - tx, S.YY - ty)
    S.cyl(tx, ty, tr + 5, 26, wall='ashlar', top='stone_top')
    S.cone(tx, ty, tr + 4, PAR + 46, 86, obj=t)
    S.objs[t]['eave'] = 1e9
    # its slits climb with the spiral: one per half-turn, stepping round the turret as they rise
    for i, z in enumerate(range(24, PAR + 30, 40)):
        S.window(t, (-0.6 + 0.6 * (i % 3)) * tr, z, 'slit', h=20)
    return S


# ---------------------------------------------------------------- Chapel (sister & chapel sheet)
def chapel():
    """Chapel, exterior reworked on the plan's layout (unchanged): nave north-south 123 x 264, bell tower 70 square
    over the porch on the nave's south end, vestry 62 x 79 on the north-east, the three nave windows in the west wall.
    Sizes at the Kingsguard scale (0.40 game px per plan px); heights from the section.
    Exterior: the nave's long walls are stiffened by stepped buttresses between the three window bays (and angle
    buttresses at the corners), each finished with a pinnacle above the eave; the eaves sit on corbel tables; the roof
    (54 deg) carries a gilded ridge; the south gable is a coped stone gable with kneelers, a traceried window each side
    of the tower. The tower rises clear of the ridge in three stages - porch door / rose window to the ringing room /
    paired louvred belfry openings - with diagonal buttresses at its free corners, a battlemented parapet on a corbel
    table, corner pinnacles and a spire set back behind the parapet walk. The vestry is lower, hipped, with its own
    door and window."""
    S = Scene(330, 440, ground='grass')
    NH, RR = 112, 85
    x0, x1 = 104, 227                # nave 123 wide
    y0, y1 = 40, 304                 # 264 long
    cxn = (x0 + x1) / 2
    S.paint_ground(S.rect(x0 - 30, y1 + 4, x1 + 30, y1 + 86), 'flag')
    S.paint_ground(S.rect(cxn - 18, y1 + 86, cxn + 18, 440), 'flag')
    S.box(x0 - 4, y0 - 4, x1 + 4, y1 + 4, 14, wall='ashlar', top='stone_top')                  # plinth
    nave = S.box(x0, y0, x1, y1, NH, wall='ashlar', courses=[22], gold_course=True, machi=NH - 4)
    S.gable(x0, y0, x1, y1, NH, pitch=RR / ((x1 - x0) / 2), axis='y', obj=nave, over=8)
    # coped south gable with kneelers
    gab = S.new(kind='box', wall='ashlar', x0=x0 - 9, x1=x1 + 9, y0=y1 - 8, y1=y1 + 8, eave=NH, courses=[22],
                gold_course=True)
    S.objs[gab]['eave'] = 1e9
    prof = NH + RR * (1 - np.abs(S.XX - cxn) / ((x1 - x0) / 2)) + 16           # coping stands proud of the slates
    S.put(S.rect(x0 - 9, y1 - 8, x1 + 9, y1 + 8), prof, 'stone_top', gab)
    for kx in (x0 - 9, x1 + 1):
        S.put(S.rect(kx, y1 - 8, kx + 8, y1 + 8), NH + 12, 'stone_top', gab)                     # kneelers
    for gx in (x0 + 4, x1 - 4):
        S.window(gab, gx, 30, 'lancet', w=12, h=52, lights=1, gold=True)
    # buttresses between the three bays on both long walls, angle buttresses at the corners; pinnacles above eave
    for by in (y0 + 6, y0 + 88, y0 + 176, y1 - 14):
        for side in (-1, 1):
            bx0, bx1 = (x0 - 16, x0) if side < 0 else (x1, x1 + 16)
            lo = S.box(bx0, by - 7, bx1, by + 7, 54, wall='ashlar', top='stone_top')
            ix0, ix1 = (x0 - 9, x0) if side < 0 else (x1, x1 + 9)
            hi = S.box(ix0, by - 6, ix1, by + 6, NH - 8, wall='ashlar', top='stone_top')
            out = (x0 - S.XX) if side < 0 else (S.XX - x1)
            S.put(S.rect(bx0, by - 7, bx1, by + 7) & (out > 9), 54 + (16 - out) * 1.6, 'stone_top', lo)
            S.put(S.rect(ix0, by - 6, ix1, by + 6), NH - 8 + (9 - out) * 1.4, 'stone_top', hi)
            px = x0 - 4 if side < 0 else x1 + 4
            pn = S.box(px - 4, by - 4, px + 4, by + 4, NH + 30, wall='ashlar')
            S.pyramid(px - 5, by - 5, px + 5, by + 5, NH + 30, 26, obj=pn)
    # vestry, north-east
    v = S.box(x1, y0 + 18, x1 + 62, y0 + 97, 72, wall='ashlar', courses=[22])
    S.hip(x1, y0 + 18, x1 + 62, y0 + 97, 72, pitch=0.9, obj=v)
    S.window(v, x1 + 40, 22, 'lancet', w=12, h=34, lights=1)
    S.door(v, x1 + 18, 0, w=16, h=36, kind='square')
    # bell tower over the porch, centred on the south end
    TW, TH = 70, 216
    tx0, tx1 = cxn - TW / 2, cxn + TW / 2
    ty0, ty1 = y1, y1 + TW
    S.box(tx0 - 4, ty0, tx1 + 4, ty1 + 4, 16, wall='ashlar', top='stone_top')
    tw = S.box(tx0, ty0, tx1, ty1, TH, wall='ashlar', courses=[72, 144], gold_course=True, machi=TH)
    rim = S.rect(tx0, ty0, tx1, ty1) & ~S.rect(tx0 + 7, ty0 + 7, tx1 - 7, ty1 - 7)
    S.put(rim, TH + 18, 'stone_top', tw)
    S.put(rim & (((S.XX + S.YY) % 17) < 10), TH + 30, 'stone_top', tw)
    S.put(S.rect(tx0 + 7, ty0 + 7, tx1 - 7, ty1 - 7), TH + 2, 'walk', tw, mode='set')
    S.pyramid(tx0 + 11, ty0 + 11, tx1 - 11, ty1 - 11, TH + 2, 120, obj=tw)
    S.objs[tw]['eave'] = 1e9
    for (px, py) in ((tx0 + 4, ty0 + 4), (tx1 - 4, ty0 + 4), (tx0 + 4, ty1 - 4), (tx1 - 4, ty1 - 4)):
        p = S.box(px - 4, py - 4, px + 4, py + 4, TH + 36, wall='ashlar')
        S.pyramid(px - 5, py - 5, px + 5, py + 5, TH + 36, 30, obj=p)
    for cx_ in (tx0, tx1):                                           # diagonal buttresses at the free corners
        sg = -1 if cx_ == tx0 else 1
        S.box(cx_ - 6, ty1 - 6, cx_ + 6, ty1 + 10, 144, wall='ashlar', top='stone_top')
        S.box(cx_ + sg * 3 - 7, ty1 + 2, cx_ + sg * 3 + 7, ty1 + 18, 72, wall='ashlar', top='stone_top')
    S.door(tw, cxn, 16, w=28, h=50, gold=True)
    S.window(tw, cxn, 72 + 10, 'rose', w=40, h=44, gold=True)
    for du in (-12, 12):
        S.window(tw, cxn + du, 144 + 10, 'louvre', w=14, h=50)
    return S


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
    def portcullis(img, S_):
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        k = S_.K
        _, sy = S_.screen(160, 150, 0)
        for x in range(146 * k, 176 * k, 5 * k):
            d.line((x, sy - 58 * k, x, sy - 6 * k), fill=(40, 40, 46, 255), width=3)
            d.line((x - 1, sy - 58 * k, x - 1, sy - 6 * k), fill=(110, 110, 120, 255), width=1)
            d.polygon([(x - 2, sy - 6 * k), (x + 3, sy - 6 * k), (x + 0.5, sy - 2 * k)], fill=(40, 40, 46, 255))
        for yy in range(sy - 54 * k, sy - 6 * k, 10 * k):
            d.line((146 * k, yy, 174 * k, yy), fill=(40, 40, 46, 255), width=3)
            d.line((146 * k, yy - 1, 174 * k, yy - 1), fill=(110, 110, 120, 255), width=1)
        return img
    S.post.append(portcullis)
    return S


# ---------------------------------------------------------------- Alarm bell tower (gates sheet)
def alarm_bell_tower():
    """Small square tower (4 x 4 tiles): rope room below, bell stage open on four sides above (the bell hangs in the
    south opening), pyramid roof with a gold finial."""
    S = Scene(150, 170, ground='cobble')
    t = S.box(40, 40, 104, 104, F + 58, courses=[F, F + 56], gold_course=True)
    S.pyramid(34, 34, 110, 110, F + 56, 64, obj=t)
    S.objs[t]['eave'] = (F + 56) * S.K
    S.opening(t, 50, 94, F + 6, F + 50)
    S.door(t, 72, 0, w=18, h=38, kind='square')
    S.window(t, 72, 46, 'slit', h=20)

    def bell(img, S_):
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        k = S_.K
        x, y = S_.screen(72, 104, F + 44)
        d.rectangle((x - 14 * k, y - 2 * k, x + 14 * k, y), fill=(110, 66, 34, 255), outline=(60, 36, 18, 255))  # headstock
        d.line((x, y, x, y + 6 * k), fill=(60, 50, 40, 255), width=2 * k)
        d.polygon([(x - 4 * k, y + 6 * k), (x + 4 * k, y + 6 * k), (x + 6 * k, y + 14 * k), (x + 9 * k, y + 26 * k),
                   (x - 9 * k, y + 26 * k), (x - 6 * k, y + 14 * k)], fill=(214, 158, 40, 255), outline=(110, 70, 16, 255))
        d.line((x - 2 * k, y + 8 * k, x - 5 * k, y + 24 * k), fill=(255, 230, 140, 255), width=2)
        d.line((x + 4 * k, y + 10 * k, x + 6 * k, y + 24 * k), fill=(150, 100, 24, 255), width=2)
        d.rectangle((x - 10 * k, y + 24 * k, x + 10 * k, y + 28 * k), fill=(184, 128, 34, 255), outline=(100, 66, 16, 255))
        d.line((x - 9 * k, y + 25 * k, x + 9 * k, y + 25 * k), fill=(250, 214, 110, 255))
        d.line((x, y + 28 * k, x, y + 40 * k), fill=(220, 210, 180, 255), width=2)         # rope
        return img
    S.post.append(bell)
    return S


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
    return S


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
    S.objs[b]['win'] = list(windows)
    for u, z in windows:
        S.window(b, 30 + u, z, 'square', w=12, h=14, blue=True)
    for u, z, wd in louvres:
        S.window(b, 30 + u, z, 'louvre', w=wd, h=12)
    if extra: extra(S, b)
    return S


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
        S.post.append(post1x(cloth))
    return _timber(150, 80, 60, doors=[(70, 'square', 18)], windows=[(30, 18), (115, 18)], louvres=[(75, 50, 18)],
                  chimney=130, extra=lines)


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
        S.post.append(post1x(beam))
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
    return S


def kennels():
    """Lean-to against the wall: five pens, open front with low gates."""
    S = Scene(240, 130, ground='grass')
    S.paint_ground(S.rect(0, 76, 240, 130), 'dirt')
    wall = S.box(10, 20, 230, 36, 90, wall='ashlar')
    b = S.box(20, 36, 220, 74, 40, wall='plank')
    S.put(S.rect(16, 34, 224, 78), 46 + (78 - S.YY) * 0.9, 'slate', b)
    S.objs[b]['eave'] = (44) * S.K; S.objs[b]['roof'] = 'slate'; S.objs[b]['ridge_axis'] = 'x'
    for i in range(5):
        S.opening(b, 24 + i * 40, 56 + i * 40, 0, 34)
        S.window(b, 40 + i * 40, 0, 'louvre', w=24, h=12)          # low gate
    return S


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
        S.put(m, S.Hf / S.K + 4, 'stone_top', b)
    return S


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
    return S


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
    return S


ALL = dict(kingsguard_hall=kingsguard_hall, chapel=chapel, inner_gatehouse=inner_gatehouse,
           alarm_bell_tower=alarm_bell_tower, stables=stables, laundry=laundry, servants_hall=servants_hall,
           storehouses=storehouses, stewards_house=stewards_house, kennels=kennels, hay_barn=hay_barn,
           larder_pantry_buttery=larder_pantry_buttery, garden_court=garden_court, service_court=service_court)

def _y1(S, o):
    return S.objs[o].get('y1', 0)


def _decor(name, S):
    """Props, planting and dressing per building (world coords; drawn in front of the faces they belong to)."""
    P = S.post.append
    if name == 'kingsguard_hall':
        P(prop(tree, 40, 255, h=80, r=30)); P(prop(tree, 262, 240, h=70, r=26, seed=2))
        P(prop(banner, 118, 223, 3 * F - 16, h=46)); P(prop(banner, 168, 228, 3 * F - 16, h=46))
        P(prop(lantern, 136, 231, 40)); P(prop(lantern, 180, 231, 40))
        P(prop(flag, 150, 150, 3 * F + 160)); P(prop(bush, 104, 252, r=10, flowers=(240, 220, 110)))
        P(prop(bush, 206, 254, r=9, flowers=(220, 70, 80))); P(prop(ivy, 92, 210, 0, w=22, h=70))
        P(prop(barrel, 214, 246)); P(prop(barrel, 226, 250))
    elif name == 'chapel':
        P(prop(tree, 30, 330, h=74, r=28, kind='blossom')); P(prop(tree, 226, 320, h=64, r=24, seed=3))
        P(prop(lantern, 100, 301, 34)); P(prop(lantern, 136, 301, 34)); P(prop(flag, 118, 274, 3 * 64 + 140))
        P(prop(bush, 84, 312, r=8, flowers=(240, 240, 240))); P(prop(bush, 152, 312, r=8, flowers=(240, 240, 240)))
        P(prop(ivy, 76, 266, 0, w=16, h=60)); P(prop(bench, 196, 300)); P(prop(bush, 60, 270, r=9))
    elif name == 'inner_gatehouse':
        P(prop(banner, 112, 151, 2 * F - 10, h=56)); P(prop(banner, 208, 151, 2 * F - 10, h=56))
        P(prop(lantern, 138, 152, 50)); P(prop(lantern, 182, 152, 50))
        P(prop(flag, 78, 150, 2 * F + 72)); P(prop(flag, 242, 150, 2 * F + 72))
        P(prop(ivy, 52, 182, 0, w=20, h=60)); P(prop(bush, 30, 205, r=10)); P(prop(bush, 292, 200, r=11))
        P(prop(barrel, 112, 176)); P(prop(crate, 208, 178))
    elif name == 'alarm_bell_tower':
        P(prop(ivy, 46, 104, 0, w=14, h=50)); P(prop(lantern, 86, 105, 34)); P(prop(bench, 116, 130))
    elif name == 'stables':
        P(prop(hay, 34, 132)); P(prop(hay, 46, 136)); P(prop(cart, 214, 150))
        P(prop(anvil, 486, 136)); P(prop(lantern, 430, 117, 40)); P(prop(tree, 8, 150, h=60, r=22))
        for u in (130, 274, 382): P(prop(barrel, u, 126))
    elif name == 'larder_pantry_buttery':
        P(prop(sacks, 98, 126)); P(prop(barrel, 196, 124)); P(prop(barrel, 208, 128)); P(prop(crate, 292, 126))
        P(prop(lantern, 165, 112, 42)); P(prop(bush, 14, 130, r=9))
    elif name in ('servants_hall', 'laundry', 'storehouses', 'hay_barn'):
        y1 = _y1(S, 1)
        w = S.objs[1]['x1']
        for u, z in S.objs[1].get('win', []):
            P(prop(flower_box, 30 + u, y1 + 1, z - 3))
        P(prop(bush, 18, y1 + 18, r=9, flowers=(250, 220, 90))); P(prop(tree, w + 20, y1 + 40, h=60, r=22))
        if name == 'servants_hall': P(prop(bench, 120, y1 + 26)); P(prop(woodpile, 210, y1 + 14))
        if name == 'storehouses': P(prop(sacks, 70, y1 + 22)); P(prop(crate, 150, y1 + 20)); P(prop(crate, 162, y1 + 24))
        if name == 'hay_barn': P(prop(hay, 140, y1 + 24)); P(prop(hay, 152, y1 + 30)); P(prop(cart, 60, y1 + 50))
        if name == 'laundry': P(prop(barrel, 160, y1 + 18))
    elif name == 'stewards_house':
        P(prop(flower_box, 96, 119, 16)); P(prop(flower_box, 56, 119, F + 1)); P(prop(flower_box, 96, 119, F + 1))
        P(prop(lantern, 76, 119, 36)); P(prop(bush, 20, 136, r=9, flowers=(220, 70, 80))); P(prop(tree, 136, 160, h=56, r=20))
    elif name == 'kennels':
        P(prop(dog, 80, 92)); P(prop(dog, 150, 96)); P(prop(barrel, 226, 92)); P(prop(ivy, 16, 36, 0, w=12, h=80))
    elif name == 'garden_court':
        P(prop(tree, 56, 200, h=56, r=20, kind='blossom')); P(prop(tree, 246, 200, h=56, r=20, kind='blossom', seed=4))
        P(prop(bench, 100, 210)); P(prop(bench, 200, 210)); P(prop(ivy, 276, 240, 0, w=12, h=50))
    elif name == 'service_court':
        P(prop(cart, 450, 98)); P(prop(cart, 500, 98)); P(prop(woodpile, 230, 90, n=5)); P(prop(woodpile, 300, 90, n=5))
        P(prop(dog, 80, 302)); P(prop(hay, 380, 300)); P(prop(barrel, 196, 300)); P(prop(crate, 214, 304))
        P(prop(sacks, 330, 220))


if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(ALL)
    for n in names:
        S = ALL[n]()
        img = crop(S.render())
        img.save(os.path.join(out, n + '.png'))
        print(n, img.size)
