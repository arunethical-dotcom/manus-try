#!/usr/bin/env python3
"""The eight master-plan buildings still missing from the game, designed in our own pixels with tools/exterior_kit.py
(same projection, sun and palette as the other prototypes). Building only: no trees or scenery round it, the grass is
left transparent; the paving in front of each door is part of the building.

Door directions follow the master plan; a door on an east or west face (edge-on to the 3/4 camera) is set in a
projecting bay with its threshold step on that side (the convention chosen for the Holdfast).

Scale: game px (1 tile 16, storey 80, Kael 26, doors ~38 tall), drawn 2x fine.

    python3 tools/exterior_east.py OUTDIR [name ...]
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exterior_kit as kit
from exterior_kit import Scene, A, post1x
import exterior_props as pr

F = 80
kit.P['clay'] = (176, 92, 56); kit.A['clay'] = np.array(kit.P['clay'], np.float32)


# ------------------------------------------------------------------ helpers
def prop(S, fn, x, y, z=0, **kw):
    """A hand-drawn prop at world point (x, y, z), drawn at game scale (so it keeps its size next to the building)."""
    def draw(layer, p):
        sx, sy = p.screen(x, y, z)
        fn(ImageDraw.Draw(layer), layer, sx, sy, **kw)
        return layer
    S.post.append(post1x(draw))


def chimney(S, x0, y0, x1, y1, top, pots=2, wall='ashlar'):
    """Stone stack: a moulded cap course, then clay pots standing on the cap."""
    c = S.box(x0, y0, x1, y1, top, wall=wall, top='stone_top', courses=[top - 6])
    w = x1 - x0
    for i in range(pots):
        px = x0 + w * (i + 1) / (pots + 1)
        S.put(S.circ(px, (y0 + y1) / 2, 2.6), top + 9, 'clay', c)
        S.put(S.circ(px, (y0 + y1) / 2, 1.3), top + 8, 'dark', c, mode='set')
    return c


def buttress(S, x, yf, w=12, d=14, h=90, steps=2, pinnacle=0):
    """Stepped buttress against a south face at y = yf: each stage set back, with a sloping weathering on top."""
    obs = []
    for i in range(steps):
        dd = d * (1 - i / steps)
        hh = h * (i + 1) / steps
        o = S.box(x - w / 2 + i, yf, x + w / 2 - i, yf + dd, hh - 6, wall='ashlar', top='stone_top')
        out = S.YY - yf
        S.put(S.rect(x - w / 2 + i, yf, x + w / 2 - i, yf + dd), hh - 6 + (dd - out) * 0.9 - (dd * 0.9 - 6), 'stone_top', o)
        obs.append(o)
    if pinnacle:
        p = S.box(x - 3.5, yf - 2, x + 3.5, yf + 5, h + pinnacle, wall='ashlar')
        S.pyramid(x - 4.5, yf - 3, x + 4.5, yf + 6, h + pinnacle, 22, obj=p)
    return obs


def crow_gable(S, x0, x1, yf, thick, eave, apex, steps=5, wall='ashlar'):
    """Crow-stepped stone gable on the south end of a north-south roof, standing proud of the slates."""
    o = S.new(kind='box', wall=wall, eave=1e9, x0=x0, x1=x1, y0=yf - thick, y1=yf)
    cx = (x0 + x1) / 2
    half = (x1 - x0) / 2
    t = 1 - np.abs(S.XX - cx) / half
    k = np.floor(t * steps + 0.5)
    z = eave + (apex - eave) * (k / steps) + 8
    S.put(S.rect(x0, yf - thick, x1, yf), z, 'stone_top', o)
    S.put(S.rect(cx - 4, yf - thick, cx + 4, yf), apex + 22, 'stone_top', o)                 # apex finial block
    return o


def louvre(S, cx, cy, base, w=18, h=22, roof=26):
    """Smoke louvre on a ridge: a little boarded turret with its own pyramid roof."""
    o = S.box(cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2, base + h, wall='plank')
    S.pyramid(cx - w / 2 - 3, cy - w / 2 - 3, cx + w / 2 + 3, cy + w / 2 + 3, base + h, roof, obj=o)
    S.objs[o]['eave'] = (base + h) * S.K
    S.window(o, cx, base + 4, 'louvre', w=w - 6, h=h - 8)
    return o


def dormer(S, cx, y_front, base, w=22, h=30, depth=26, pitch=1.0, win='square'):
    """Gabled dormer on a south roof slope (front at y_front, standing on the slope at height base)."""
    o = S.box(cx - w / 2, y_front - depth, cx + w / 2, y_front, base + h, wall='plaster')
    S.gable(cx - w / 2, y_front - depth, cx + w / 2, y_front, base + h, pitch=pitch, axis='y', obj=o, over=3)
    S.window(o, cx, base + 6, win, w=10, h=h - 14, blue=True)
    return o


def steps(S, cx, yf, w, n=3, rise=5, tread=6, mat='walk'):
    st = S.new(kind='box', wall='ashlar')
    for i in range(n):
        S.put(S.rect(cx - w / 2 - 2 * i, yf + tread * i, cx + w / 2 + 2 * i, yf + tread * (i + 1)), rise * (n - i), mat, st)
    return st


def crop(img, pad=4):
    bb = img.getbbox()
    return img.crop((max(0, bb[0] - pad), max(0, bb[1] - pad), bb[2] + pad, bb[3] + pad))


def plant(d, img, x, y, seed=1, c=(220, 60, 80)):
    """A low flowering plant: a mound of leaves, flower heads on top, lit on the upper left."""
    rng = np.random.default_rng(seed)
    d.ellipse((x - 5, y - 6, x + 5, y + 1), fill=pr.OL)
    d.ellipse((x - 4, y - 5, x + 4, y), fill=(58, 104, 44, 255))
    d.ellipse((x - 3, y - 5, x + 1, y - 2), fill=(86, 142, 58, 255))
    for _ in range(6):
        fx, fy = x + rng.integers(-3, 4), y - 4 + rng.integers(-2, 3)
        d.point((fx, fy), fill=c + (255,))
        d.point((fx, fy - 1), fill=tuple(min(255, v + 50) for v in c) + (255,))


def topiary(d, img, x, y):
    """A clipped box ball on a short stem."""
    d.ellipse((x - 6, y - 13, x + 6, y - 1), fill=pr.OL)
    d.ellipse((x - 5, y - 12, x + 5, y - 2), fill=(44, 92, 40, 255))
    d.ellipse((x - 4, y - 11, x + 1, y - 6), fill=(70, 128, 54, 255))
    d.point((x - 2, y - 9), fill=(120, 180, 90, 255))


# ------------------------------------------------------------------ 1. Kitchens and bakehouse
def kitchens():
    """Great kitchen and bakehouse (working castle, south of the larder, the Great Hall next south).
    Kitchen: stone ground storey (fire-proof, the hearths are here) under a jettied timber storey where the kitchen
    servants sleep; roof ridge east-west. Two great hearths = two massive stacks: an external stack on the west gable
    with stepped weatherings, and a central stack through the ridge; a boarded smoke louvre over the roasting floor.
    Doors both ways (court layout): the wide studded cart door for wood and carcasses is on the NORTH wall, facing the
    storehouse and the supply route (out of the camera's view); the south front faces the Great Hall with the double
    serving door the dishes go out by, a pointed side door with steps, a serving hatch, mullioned windows below,
    shuttered casements above, two dormers to the loft.
    Bakehouse: a lower stone wing to the east, gable to the south, its own door and stack; the domed bread oven bulges
    out of its east side under a clay hood. Flagged serving yard in front, toward the Great Hall."""
    S = Scene(430, 250, ground='grass', clear=True)
    S.paint_ground(S.rect(40, 168, 380, 214), 'cobble')
    S.paint_ground(S.rect(64, 168, 104, 250), 'flag')                                    # path to the Great Hall
    S.paint_ground(S.rect(20, 10, 300, 58), 'cobble')                                    # cart yard on the north
    x0, x1, y0, y1 = 40, 270, 60, 166
    EV = 2 * F - 14
    k = S.box(x0, y0, x1, y1, EV, wall='timber', lower='ashlar', split=F * S.K, jetty=True, courses=[12])
    S.objs[k]['split'] = F * S.K
    S.gable(x0, y0, x1, y1, EV, pitch=0.92, axis='x', obj=k, over=7)
    ridge = EV - 3 + 0.92 * ((y1 - y0) / 2 + 7)
    # west gable stack (outside the wall), stepped weatherings
    ch = S.box(18, 92, 42, 130, ridge + 30, wall='ashlar', top='stone_top', courses=[ridge + 24])
    S.box(14, 96, 42, 130, 70, wall='ashlar', top='stone_top')
    S.put(S.rect(14, 96, 18, 130), 70 + 6, 'stone_top', ch)
    for i, px in enumerate((24, 36)):
        S.put(S.circ(px, 111, 2.8), ridge + 39, 'clay', ch); S.put(S.circ(px, 111, 1.4), ridge + 38, 'dark', ch, mode='set')
    chimney(S, 150, 86, 176, 110, ridge + 34, pots=3)
    louvre(S, 104, (y0 + y1) / 2, ridge - 6)
    dormer(S, 120, y1 - 6, EV - 2, w=24, h=32)
    dormer(S, 214, y1 - 6, EV - 2, w=24, h=32)
    # south front
    S.door(k, 84, 12, w=30, h=46, kind='pointed', gold=True)                   # serving door to the Great Hall
    steps(S, 84, y1, 38, n=2, rise=6)
    S.door(k, 174, 12, w=20, h=40, kind='pointed')
    steps(S, 174, y1, 26, n=2, rise=6)
    S.window(k, 128, 26, 'cross', w=22, h=30)
    S.window(k, 222, 26, 'cross', w=22, h=30)
    S.window(k, 250, 30, 'cross', w=12, h=22, transom=False)
    for u in (64, 104, 150, 196, 244):
        S.window(k, u, F + 14, 'square', w=12, h=18, blue=True)
    # serving hatch with its shelf
    S.window(k, 150, 30, 'louvre', w=16, h=14)
    shelf = S.box(140, y1, 160, y1 + 4, 28, wall='plank', top='plank')
    # bakehouse
    bx0, bx1, by0, by1 = 270, 372, 84, 166
    b = S.box(bx0, by0, bx1, by1, 70, wall='ashlar', courses=[12])
    S.gable(bx0, by0, bx1, by1, 70, pitch=1.0, axis='y', obj=b, over=6)
    chimney(S, 330, 92, 350, 110, 70 + 60, pots=2)
    S.door(b, 306, 0, w=20, h=38, kind='square')
    S.window(b, 344, 22, 'cross', w=14, h=22, transom=False)
    S.window(b, 321, 82, 'round', w=10, h=14)
    # domed bread oven bulging from the east side, with a clay hood and its own little flue
    d = np.hypot(S.XX - 384, (S.YY - 132) * 1.15)
    ov = S.new(kind='cyl', wall='rubble', cx=384, cy=132, r=22, eave=1e9)
    S.put(d < 22, 46 * np.sqrt(np.clip(1 - (d / 22) ** 2, 0, 1)) + 4, 'clay', ov)
    S.put(S.circ(392, 128, 3), 62, 'stone_top', ov); S.put(S.circ(392, 128, 1.6), 61, 'dark', ov, mode='set')
    # props: sacks and barrels by the bakehouse, a lantern at the serving door
    prop(S, pr.lantern, 64, y1 + 1, 50); prop(S, pr.lantern, 104, y1 + 1, 50)
    prop(S, pr.sacks, 244, 182); prop(S, pr.barrel, 262, 178); prop(S, pr.barrel, 284, 184)
    prop(S, pr.crate, 130, 180)
    prop(S, pr.lantern, 160, y1 + 1, 50)
    return S


# ------------------------------------------------------------------ 2. Chapel
def chapel():
    """The royal sept. Nave east-west (altar to the east, the plan's entrance to the west, toward the Great Hall).
    West tower: three stages - west door (its step on the west), ringing chamber, louvred belfry - with clasping
    buttresses, a corbelled and battlemented parapet, corner pinnacles and a slate spire behind the parapet walk.
    Nave: four bays divided by stepped buttresses with pinnacles, a two-light traceried window in each, gilded string
    course; lower chancel to the east with its own lancet and priest's door; a gabled south porch (the everyday
    entrance) with an open pointed arch and benches inside."""
    S = Scene(440, 250, ground='grass', clear=True)
    NX0, NX1, NY0, NY1 = 130, 330, 70, 150
    NH = 104
    S.paint_ground(S.rect(170, 150, 214, 250), 'flag')
    S.paint_ground(S.rect(0, 100, 70, 128), 'flag')
    S.box(NX0 - 4, NY0 - 4, NX1 + 4, NY1 + 4, 12, wall='ashlar', top='stone_top')
    n = S.box(NX0, NY0, NX1, NY1, NH, wall='ashlar', courses=[22], gold_course=True, machi=NH - 4)
    S.gable(NX0, NY0, NX1, NY1, NH, pitch=1.05, axis='x', obj=n, over=7)
    for i, bx in enumerate((NX0 + 4, 200, 250, 300, NX1 - 4)):
        buttress(S, bx, NY1, w=12, d=16, h=NH - 6, steps=2, pinnacle=34)
    for u in (176, 226, 276, 318):
        if u == 192: continue
        S.window(n, u, 30, 'lancet', w=22, h=54, lights=2, tracery=True, gold=True)
    # chancel
    cx0, cx1, cy0, cy1 = NX1, 392, 82, 138
    c = S.box(cx0, cy0, cx1, cy1, 82, wall='ashlar', courses=[22], gold_course=True)
    S.gable(cx0, cy0, cx1, cy1, 82, pitch=1.05, axis='x', obj=c, over=5)
    S.window(c, 372, 26, 'lancet', w=14, h=44, lights=1, gold=True)
    S.door(c, 346, 6, w=16, h=34, kind='pointed')
    buttress(S, cx1 - 3, cy1, w=10, d=12, h=74, steps=2)
    S.put(S.rect(cx1 - 2, 106, cx1 + 4, 114), 82 + 0.0, 'stone_top', c)
    cr = S.box(cx1 - 6, 104, cx1 + 2, 116, 82 + 30 + 16, wall='ashlar')                       # gable cross
    S.put(S.rect(cx1 - 6, 108, cx1 + 2, 112), 82 + 34, 'gold', cr)
    # south porch
    p = S.box(172, NY1, 212, NY1 + 40, 58, wall='ashlar', courses=[12])
    S.gable(172, NY1, 212, NY1 + 40, 58, pitch=1.05, axis='y', obj=p, over=4)
    S.door(p, 192, 6, w=26, h=44, kind='pointed', open=True, gold=True)
    steps(S, 192, NY1 + 40, 30, n=2, rise=6)
    pc = S.box(189, NY1 + 34, 195, NY1 + 40, 58 + 24 + 16, wall='ashlar')
    S.put(S.rect(189, NY1 + 34, 195, NY1 + 40), 58 + 24 + 16, 'gold', pc)
    # west tower
    TX0, TX1, TY0, TY1 = 66, 130, 78, 142
    TH = 220
    S.box(TX0 - 5, TY0 - 5, TX1 + 5, TY1 + 5, 16, wall='ashlar', top='stone_top')
    t = S.box(TX0, TY0, TX1, TY1, TH, wall='ashlar', courses=[F, 2 * F - 6], gold_course=True, machi=TH)
    rim = S.rect(TX0, TY0, TX1, TY1) & ~S.rect(TX0 + 7, TY0 + 7, TX1 - 7, TY1 - 7)
    S.put(rim, TH + 18, 'stone_top', t)
    S.put(rim & (((S.XX + S.YY) % 17) < 10), TH + 30, 'stone_top', t)
    S.put(S.rect(TX0 + 7, TY0 + 7, TX1 - 7, TY1 - 7), TH + 2, 'walk', t, mode='set')
    S.pyramid(TX0 + 11, TY0 + 11, TX1 - 11, TY1 - 11, TH + 2, 140, obj=t)
    S.objs[t]['eave'] = 1e9
    for (px, py) in ((TX0 + 4, TY0 + 4), (TX1 - 4, TY0 + 4), (TX0 + 4, TY1 - 4), (TX1 - 4, TY1 - 4)):
        pp = S.box(px - 4, py - 4, px + 4, py + 4, TH + 38, wall='ashlar')
        S.pyramid(px - 5, py - 5, px + 5, py + 5, TH + 38, 30, obj=pp)
    for bx in (TX0 + 2, TX1 - 2):                                       # clasping buttresses on the south corners
        buttress(S, bx, TY1, w=14, d=12, h=2 * F, steps=3)
    S.window(t, 98, 34, 'lancet', w=12, h=34, lights=1)
    S.window(t, 98, F + 16, 'rose', w=30, h=34, gold=True)
    S.window(t, 98, 2 * F + 4, 'lancet', w=30, h=46, lights=2, belfry=True, gold=True)
    # west door bay (door on the west face, toward the Great Hall), with its step on the west
    wb = S.box(52, 98, 66, 130, 62, wall='ashlar', top='stone_top')
    S.put(S.rect(52, 98, 66, 130), 62 + (66 - S.XX) * 0.0 + 8, 'stone_top', wb)
    S.box(40, 104, 52, 124, 5, wall='ashlar', top='walk')
    # props
    prop(S, pr.lantern, 176, NY1 + 41, 40); prop(S, pr.lantern, 208, NY1 + 41, 40)
    prop(S, pr.bench, 142, 168); prop(S, pr.bench, 244, 168)
    return S


# ------------------------------------------------------------------ 3. Tower of the Hand
def hand_tower():
    """Tower of the Hand: the king's chief minister lives here, so it is a lord's residence rather than a fighting
    tower. One broad round tower, three storeys over a cellar (hall with the guard at the door; solar and library;
    bedchamber), on a battered plinth. Openings stand in three vertical bays over the door, growing richer upward:
    mullioned hall windows, a tall traceried two-light window for the solar, lancets for the bedchamber. The walls end
    in a corbel table carrying the eaves, and a tall slate cone springs straight from them with three gabled lucarnes
    and the Hand's flag on its gilded finial. A slender square stair turret on the south-east climbs past the eaves to
    its own spire. The door is up a flight of steps, set in a gilded pointed arch under the Hand's carved arms, with a
    lantern either side. Ivy climbs the west side to the bedchamber window."""
    S = Scene(330, 300, ground='grass', clear=True)
    cx, cy, r = 160, 140, 74
    TH = 3 * F + 10
    S.paint_ground(S.circ(cx, cy + r + 18, 44) & (S.YY > cy + r - 4), 'flag')
    S.paint_ground(S.rect(cx - 18, cy + r, cx + 18, 300), 'flag')
    S.cyl(cx, cy, r + 8, 24, wall='ashlar', top='stone_top')
    d = np.hypot(S.XX - cx, S.YY - cy)
    pl = S.new(kind='cyl', wall='ashlar', cx=cx, cy=cy, r=r + 8, eave=1e9)
    S.put((d >= r) & (d < r + 8), 24 + (r + 8 - d) * 1.4, 'stone_top', pl)          # sloped weathering on the plinth
    t = S.cyl(cx, cy, r, TH, courses=[F + 16, 2 * F + 14], gold_course=True)
    S.cone(cx, cy, r + 2, TH, 156, obj=t)
    S.objs[t]['eave'] = TH * S.K
    # lucarnes in the cone: gabled stone dormers on the south slopes
    for a in (-38, 0, 38):
        ax, ay = cx + (r - 12) * np.sin(np.deg2rad(a)), cy + (r - 12) * np.cos(np.deg2rad(a))
        lu = S.box(ax - 10, ay - 14, ax + 10, ay + 2, TH + 44, wall='ashlar')
        S.gable(ax - 10, ay - 14, ax + 10, ay + 2, TH + 44, pitch=1.3, axis='y', obj=lu, over=2, verge=0)
        S.window(lu, ax, TH + 16, 'lancet', w=8, h=22, lights=1, gold=a == 0)
    # openings in three vertical bays (u = arc length from due south, + to the west)
    for a in (-30, 30):
        u = np.deg2rad(a) * r
        S.window(t, u, 40, 'cross', w=18, h=30)
        S.window(t, u, F + 30, 'lancet', w=14, h=48, lights=1, gold=True)
        S.window(t, u, 2 * F + 28, 'lancet', w=12, h=38, lights=1)
    S.window(t, 0, F + 30, 'lancet', w=26, h=58, lights=2, tracery=True, gold=True)
    S.window(t, 0, 2 * F + 28, 'lancet', w=16, h=40, lights=2, gold=True)
    S.window(t, np.deg2rad(-62) * r, F + 34, 'lancet', w=12, h=40, lights=1)
    S.window(t, np.deg2rad(62) * r, 2 * F + 30, 'lancet', w=12, h=34, lights=1)
    S.door(t, 0, 24, w=26, h=46, kind='pointed', gold=True)
    steps(S, cx, cy + r + 6, 34, n=4, rise=6, tread=6)
    # square stair turret on the south-east, past the eaves to its own spire
    sa = np.deg2rad(54); tx, ty = cx + (r - 4) * np.sin(sa), cy + (r - 4) * np.cos(sa)
    st = S.box(tx - 15, ty - 15, tx + 15, ty + 15, TH + 66, wall='ashlar', courses=[F - 8, 2 * F - 6], gold_course=True,
               machi=TH + 66)
    S.pyramid(tx - 17, ty - 17, tx + 17, ty + 17, TH + 66, 92, obj=st)
    S.objs[st]['eave'] = (TH + 66) * S.K
    for i, z in enumerate(range(30, TH + 50, 46)):
        S.window(st, tx + (-5 + 5 * (i % 3)), z, 'slit', h=20)

    def arms(layer, p):
        dd = ImageDraw.Draw(layer)
        sx, sy = p.screen(cx, cy + r, 24 + 46 + 12)
        dd.rectangle((sx - 11, sy - 22, sx + 11, sy + 2), fill=(226, 196, 130, 255), outline=(110, 70, 30, 255))
        dd.polygon([(sx - 7, sy - 18), (sx + 7, sy - 18), (sx + 7, sy - 8), (sx, sy - 1), (sx - 7, sy - 8)],
                   fill=(160, 30, 40, 255), outline=(232, 176, 40, 255))
        # a gold hand: palm and four fingers
        dd.rectangle((sx - 3, sy - 11, sx + 2, sy - 5), fill=(240, 196, 70, 255))
        for k in range(4):
            dd.line((sx - 3 + k * 1.6, sy - 15, sx - 3 + k * 1.6, sy - 11), fill=(240, 196, 70, 255))
        dd.line((sx + 3, sy - 10, sx + 5, sy - 12), fill=(240, 196, 70, 255))
        return layer
    S.post.append(post1x(arms))
    prop(S, pr.lantern, cx - 20, cy + r + 1, 46); prop(S, pr.lantern, cx + 20, cy + r + 1, 46)
    prop(S, pr.flag, cx, cy, TH + 168, c=(160, 30, 40))
    prop(S, pr.ivy, cx - r + 8, cy + 30, 0, w=30, h=2 * F + 60)
    prop(S, pr.ivy, cx - r + 18, cy + 46, 0, w=20, h=F + 60, seed=2)
    return S


# ------------------------------------------------------------------ 4. Garden court
def garden_court():
    """The Hand's walled garden. A covered walk on a stone arcade along the north wall (slate lean-to, flagged floor,
    limewashed back wall with the door to the Hand's tower); walls of even thickness with moulded coping, ivy along the
    east wall; the low south wall (so the ward can see in) has no gate: the garden is private, entered only through
    the west wall from the Hand's tower (paved landing outside it). Inside: gravel walks, four
    raised beds with oak kerbs (roses, herbs, lavender), clipped box at the corners, a two-tier fountain in the middle,
    stone benches."""
    S = Scene(340, 290, ground='grass', clear=True)
    x0, x1, y0, y1 = 20, 320, 20, 262
    WT = 10
    S.paint_ground(S.rect(x0 + WT, y0 + WT, x1 - WT, y1 - WT), 'lawn')
    S.paint_ground(S.rect(x0 + WT, y0 + WT + 44, x1 - WT, y0 + WT + 62), 'flag')          # walk along the arcade
    S.paint_ground(S.rect(156, y0 + WT + 44, 184, y1 - WT), 'flag')                        # middle walk
    S.paint_ground(S.rect(40, 156, 300, 172), 'flag')                                      # cross walk
    S.paint_ground(S.circ(170, 164, 34), 'flag')
    S.paint_ground(S.rect(x0 + WT, y0 + WT + 44, x0 + WT + 30, y0 + WT + 62), 'flag')
    S.paint_ground(S.rect(0, y0 + WT + 42, x0, y0 + WT + 64), 'flag')                    # landing from the tower
    wall = S.new(kind='box', wall='ashlar', eave=1e9)
    ring = S.rect(x0, y0, x1, y1) & ~S.rect(x0 + WT, y0 + WT, x1 - WT, y1 - WT)
    south = S.rect(x0, y1 - WT, x1, y1)
    S.put(ring & ~south, 66, 'stone_top', wall)
    S.put(south, 26, 'stone_top', wall)
    # the door from the Hand's tower: an opening in the west wall onto the walk below the arcade, with jamb piers
    S.put(S.rect(x0, y0 + WT + 44, x0 + WT, y0 + WT + 62), 0, 'flag', 0, mode='set')
    for py in (y0 + WT + 40, y0 + WT + 62):
        g = S.box(x0 - 2, py, x0 + WT + 2, py + 5, 76, wall='ashlar', top='stone_top')
        S.put(S.rect(x0 - 2, py, x0 + WT + 2, py + 5), 80, 'stone_top', g)
    # covered walk: arcade of seven bays under a slate lean-to against the north wall
    AY0, AY1 = y0 + WT, y0 + WT + 44
    walk = S.box(x0 + WT, AY0, x1 - WT, AY1, 54, wall='ashlar')
    S.put(S.rect(x0 + WT - 2, AY0, x1 - WT + 2, AY1 + 6), 54 + (AY1 + 6 - S.YY) * 0.55, 'slate', walk)
    S.objs[walk].update(roof='slate', ridge_axis='x', eave=50 * S.K)
    S.deco.append((walk, S._sc(dict(kind='arcade', n=7, u0=x0 + WT, u1=x1 - WT, z1=48, pier=8, gold=True, u=0, z0=0, w=1, h=1))))
    # raised beds with oak kerbs, planting, box at the corners
    beds = ((54, 96, 140, 150), (200, 96, 286, 150), (54, 178, 140, 232), (200, 178, 286, 232))
    for (a, b, c, d) in beds:
        S.box(a, b, c, d, 8, wall='plank', top='bed')
    cols = [(220, 60, 80), (250, 220, 90), (170, 110, 220), (245, 245, 245), (236, 130, 60)]
    for i, (a, b, c, d) in enumerate(beds):
        for (bx, by) in ((a + 6, b + 8), (c - 6, b + 8), (a + 6, d - 2), (c - 6, d - 2)):
            prop(S, topiary, bx, by, 8)
        for row in range(3):
            for j in range(6):
                prop(S, plant, a + 16 + j * 11 + (row % 2) * 5, b + 18 + row * 14, 8, seed=i * 40 + row * 7 + j,
                     c=cols[(i + row) % 5])
    # fountain: octagonal basin, pillar, upper bowl, jet
    f = S.cyl(170, 164, 22, 12, wall='ashlar', top='stone_top')
    S.put(S.circ(170, 164, 18), 9, 'water', f, mode='set')
    S.put(S.circ(170, 164, 4), 30, 'stone_top', f)
    S.put(S.circ(170, 164, 10), 34, 'stone_top', f)
    S.put(S.circ(170, 164, 8), 33, 'water', f, mode='set')
    S.put(S.circ(170, 164, 2), 44, 'stone_top', f)
    for (bx, by) in ((112, 248), (228, 248)):
        S.box(bx - 14, by - 3, bx + 14, by + 3, 8, wall='ashlar', top='stone_top')
    prop(S, pr.ivy, x1 - 5, y1 - 14, 0, w=10, h=60); prop(S, pr.ivy, x1 - 5, 160, 0, w=10, h=60, seed=3)
    prop(S, pr.ivy, x1 - 5, 90, 0, w=10, h=60, seed=5)

    return S


# ------------------------------------------------------------------ 5. Small council chamber
def council():
    """Small council chamber, turned lengthwise along the west side of the Court of the Hand (door faces EAST into the
    court). One lofty chamber with the map table; ashlar on a tall plinth, gilded string course; a corbelled and
    battlemented parapet with the hipped slate roof set behind its walk and a gilded fleche on the ridge. The camera
    sees the south end: two octagon-capped corner turrets flanking the chamber's great traceried end window under a
    rose. The entrance porch-tower stands out from the east side, its gilded door on its east face (step on the east),
    banner and lanterns; the chamber's hearth stack rises from the west wall."""
    S = Scene(250, 340, ground='grass', clear=True)
    x0, x1, y0, y1 = 44, 164, 30, 300
    H = 140
    S.box(x0 - 5, y0 - 5, x1 + 5, y1 + 5, 18, wall='ashlar', top='stone_top')
    h = S.box(x0, y0, x1, y1, H, wall='ashlar', courses=[18, 34], gold_course=True, machi=H)
    rim = S.rect(x0, y0, x1, y1) & ~S.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7)
    S.put(rim, H + 16, 'stone_top', h)
    S.put(rim & (((S.XX + S.YY) % 18) < 11), H + 28, 'stone_top', h)
    S.put(S.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7), H + 2, 'walk', h, mode='set')
    S.hip(x0 + 14, y0 + 14, x1 - 14, y1 - 14, H + 2, pitch=1.0, obj=h, over=0)
    S.objs[h]['eave'] = 1e9
    fx, fy = (x0 + x1) / 2, 150
    ridge = H + 2 + 1.0 * ((x1 - x0) / 2 - 14)
    fl = S.box(fx - 8, fy - 8, fx + 8, fy + 8, ridge + 26, wall='plank')
    S.pyramid(fx - 10, fy - 10, fx + 10, fy + 10, ridge + 26, 60, obj=fl)
    S.objs[fl]['eave'] = (ridge + 26) * S.K
    S.window(fl, fx, ridge + 4, 'louvre', w=10, h=18)
    chimney(S, x0 - 18, 120, x0 + 2, 146, ridge + 22, pots=2)
    for tx in (x0, x1):
        tt = S.cyl(tx, y1 - 2, 15, H + 46, courses=[18, 34], gold_course=True, machi=H + 30)
        S.cone(tx, y1 - 2, 18, H + 46, 62, obj=tt)
        S.objs[tt]['eave'] = 1e9
        S.window(tt, 0, 60, 'slit', h=24); S.window(tt, 0, H - 20, 'slit', h=24)
    S.window(h, (x0 + x1) / 2, 34, 'lancet', w=40, h=74, lights=2, tracery=True, gold=True)
    S.window(h, (x0 + x1) / 2, 116, 'rose', w=18, h=20, gold=True)
    # porch tower on the east side, door on its east face, step to the east
    py0, py1 = 150, 206
    p = S.box(x1, py0, x1 + 34, py1, H + 28, wall='ashlar', courses=[18, 34, H - 6], gold_course=True, machi=H + 28)
    prim = S.rect(x1, py0, x1 + 34, py1) & ~S.rect(x1 + 6, py0 + 6, x1 + 28, py1 - 6)
    S.put(prim, H + 44, 'stone_top', p)
    S.put(prim & (((S.XX + S.YY) % 16) < 10), H + 56, 'stone_top', p)
    S.put(S.rect(x1 + 6, py0 + 6, x1 + 28, py1 - 6), H + 30, 'lead', p, mode='set')
    S.objs[p]['eave'] = 1e9
    S.window(p, x1 + 17, 60, 'lancet', w=12, h=34, lights=1, gold=True)
    st = S.new(kind='box', wall='ashlar')
    for i, hh in enumerate((18, 12, 6)):
        S.put(S.rect(x1 + 34 + 6 * i, py0 + 12 - 2 * i, x1 + 40 + 6 * i, py1 - 12 + 2 * i), hh, 'walk', st)
    S.paint_ground(S.rect(x1 + 52, py0 + 4, 250, py1 - 4), 'flag')
    prop(S, pr.banner, x1 + 17, py1 + 1, 118, w=12, h=40)
    prop(S, pr.lantern, x1 + 6, py1 + 1, 40); prop(S, pr.lantern, x1 + 28, py1 + 1, 40)
    prop(S, pr.flag, fx, fy, ridge + 92)
    return S


# ------------------------------------------------------------------ 6. Spymaster
def spymaster():
    """The spymaster's house, on the east side of the Court of the Hand: made to look like nothing. A narrow two-storey
    townhouse, rubble ground floor under a jettied timber storey, ridge east-west. Its plain door faces WEST into the
    court, in a little lean-to porch on the west end (step on the west); the south side shows only shuttered windows and
    a barred grating to the cellar (where the reports are kept). An outside stack on the east gable, a water butt by
    the porch."""
    S = Scene(250, 200, ground='grass', clear=True)
    x0, x1, y0, y1 = 64, 172, 60, 128
    EV = 2 * F - 26
    h = S.box(x0, y0, x1, y1, EV, wall='timber', lower='rubble', jetty=True)
    S.objs[h]['split'] = (F - 18) * S.K
    S.gable(x0, y0, x1, y1, EV, pitch=1.05, axis='x', obj=h, over=6)
    ridge = EV - 3 + 1.05 * ((y1 - y0) / 2 + 6)
    ch = S.box(170, 78, 196, 110, ridge + 20, wall='ashlar', top='stone_top', courses=[ridge + 14])
    S.box(170, 82, 200, 110, 60, wall='ashlar', top='stone_top')
    for px in (178, 188):
        S.put(S.circ(px, 94, 2.8), ridge + 29, 'clay', ch); S.put(S.circ(px, 94, 1.4), ridge + 28, 'dark', ch, mode='set')
    for u in (92, 148):
        S.window(h, u, 22, 'square', w=10, h=14)
        S.window(h, u, F - 6, 'square', w=10, h=16)
    S.window(h, 120, 1, 'cross', w=14, h=6, transom=False, bars=True)
    dormer(S, 120, y1 - 6, EV - 2, w=18, h=24)
    # porch on the west end: lean-to, door on its west face, step to the west
    po = S.box(40, 80, 64, 124, 40, wall='plank')
    S.put(S.rect(36, 78, 66, 128), 40 + (128 - S.YY) * 0.55, 'slate', po)
    S.objs[po].update(roof='slate', ridge_axis='x', eave=40 * S.K)
    S.window(po, 52, 14, 'square', w=8, h=10)
    S.box(28, 92, 40, 112, 5, wall='ashlar', top='walk')
    S.paint_ground(S.rect(0, 94, 28, 110), 'dirt')
    prop(S, pr.barrel, 34, 126); prop(S, pr.crate, 162, 134, s=10)
    return S


# ------------------------------------------------------------------ 7. Archive vault
def archive():
    """Archive vault, on the south side of the Court of the Hand: a strongroom, not a house. Thick ashlar on a battered
    plinth, clasping buttresses at the corners, a corbelled and battlemented parapet round a stone-slab vault roof
    (nothing to burn). Its iron door faces NORTH into the court, in a forebuilding on the north side (out of the
    camera's view); the south wall the camera sees is blind but for two barred slits high up and the carved royal
    shield."""
    S = Scene(270, 210, ground='grass', clear=True)
    x0, x1, y0, y1 = 70, 230, 56, 150
    H = 96
    S.box(x0 - 6, y0 - 6, x1 + 6, y1 + 6, 20, wall='ashlar', top='stone_top')
    d_out = np.minimum.reduce([S.XX - (x0 - 6), (x1 + 6) - S.XX, S.YY - (y0 - 6), (y1 + 6) - S.YY])
    pl = S.new(kind='box', wall='ashlar', eave=1e9)
    S.put(S.rect(x0 - 6, y0 - 6, x1 + 6, y1 + 6) & (d_out < 6), 20 + d_out * 1.5, 'stone_top', pl)
    v = S.box(x0, y0, x1, y1, H, wall='ashlar', courses=[30], machi=H)
    rim = S.rect(x0, y0, x1, y1) & ~S.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7)
    S.put(rim, H + 16, 'stone_top', v)
    S.put(rim & (((S.XX + S.YY) % 18) < 11), H + 28, 'stone_top', v)
    S.put(S.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7), H + 2, 'walk', v, mode='set')
    S.gable(x0 + 12, y0 + 12, x1 - 12, y1 - 12, H + 2, pitch=0.6, axis='x', obj=v, mat='stoneslab', over=0, verge=0)
    S.objs[v]['ridge'] = 'stone'; S.objs[v]['eave'] = 1e9
    for bx in (x0 + 2, x1 - 2):
        for i, (dd, hh) in enumerate(((14, 60), (9, H - 12))):
            S.box(bx - 9 + i * 2, y1, bx + 9 - i * 2, y1 + dd, hh, wall='ashlar', top='stone_top')
    for u in (112, 188):
        S.window(v, u, H - 46, 'cross', w=8, h=14, transom=False, bars=True)
    # forebuilding on the north side (iron door on its north face); step to the north
    fb = S.box(124, 26, 176, 56, 66, wall='ashlar', courses=[30])
    S.gable(124, 26, 176, 56, 66, pitch=0.55, axis='x', obj=fb, mat='stoneslab', over=3)
    S.objs[fb]['ridge'] = 'stone'
    S.box(138, 16, 162, 26, 6, wall='ashlar', top='walk')

    def shield(layer, p):
        d = ImageDraw.Draw(layer)
        sx, sy = p.screen(150, y1, 40)
        d.rectangle((sx - 15, sy - 30, sx + 15, sy + 2), fill=(226, 196, 130, 255), outline=(110, 70, 30, 255))
        d.polygon([(sx - 10, sy - 26), (sx + 10, sy - 26), (sx + 10, sy - 12), (sx, sy - 3), (sx - 10, sy - 12)],
                  fill=(160, 30, 40, 255), outline=(232, 176, 40, 255))
        d.line((sx - 6, sy - 20, sx + 6, sy - 20), fill=(232, 176, 40, 255), width=2)
        d.line((sx, sy - 24, sx, sy - 8), fill=(232, 176, 40, 255), width=2)
        return layer
    S.post.append(post1x(shield))
    return S


# ------------------------------------------------------------------ 8. Maester's rookery
def rookery():
    """Maester's tower: infirmary and library below, his chambers above, the rookery at the top. Slimmer and rougher
    than the lords' towers: rubble walls with ashlar dressings, small windows; the top stage is a timber-framed rookery
    under a broad-eaved slate cone, ringed with small arched bird holes and perches, ravens about the roof. The door
    faces north-west: it is in a low porch on the west side, step to the west; a lean-to herb store on the east."""
    S = Scene(270, 330, ground='grass', clear=True)
    cx, cy, r = 140, 160, 46
    TH = 2 * F + 50
    S.cyl(cx, cy, r + 6, 18, wall='ashlar', top='stone_top')
    rk = S.cyl(cx, cy, r, TH + 50, wall='timber', lower='rubble', courses=[F - 6, 2 * F - 6], jetty=True)
    S.objs[rk]['split'] = TH * S.K
    S.cone(cx, cy, r + 14, TH + 50, 96, obj=rk)
    S.objs[rk].update(roof='slate', eave=(TH + 50) * S.K)
    for a in (-60, -30, 0, 30, 60):
        S.window(rk, np.deg2rad(a) * r, TH + 14, 'round', w=10, h=16)
    for a, z, w_, h_, l in ((0, 30, 10, 24, 1), (-36, F + 12, 10, 30, 1), (24, F + 8, 18, 38, 2), (-12, 2 * F + 6, 12, 32, 1),
                            (40, 2 * F + 10, 10, 28, 1)):
        S.window(rk, np.deg2rad(a) * r, z, 'lancet', w=w_, h=h_, lights=l, tracery=l == 2)
    # west porch (door faces west/north-west), step on the west
    po = S.box(76, 140, 100, 180, 52, wall='rubble')
    S.gable(76, 140, 100, 180, 52, pitch=0.9, axis='x', obj=po, over=3)
    S.window(po, 88, 18, 'slit', h=16)
    S.box(62, 148, 76, 172, 5, wall='ashlar', top='walk')
    S.paint_ground(S.rect(20, 146, 62, 174), 'flag')
    # herb store lean-to on the east
    hs = S.box(180, 140, 214, 186, 40, wall='plank')
    S.put(S.rect(178, 138, 218, 190), 44 + (218 - S.XX) * 0.4, 'slate', hs)
    S.objs[hs].update(roof='slate', ridge_axis='y', eave=40 * S.K)
    S.door(hs, 197, 0, w=14, h=32, kind='square', studs=False)

    def ravens(layer, p):
        d = ImageDraw.Draw(layer)
        pts = [(cx - 30, cy + 20, TH + 62), (cx + 24, cy + 30, TH + 58), (cx + 4, cy + 4, TH + 140), (cx - 50, cy + 30, TH + 60)]
        for i, (x, y, z) in enumerate(pts):
            sx, sy = p.screen(x, y, z)
            d.ellipse((sx - 4, sy - 3, sx + 3, sy + 2), fill=(24, 22, 30, 255))
            d.ellipse((sx + 1, sy - 5, sx + 5, sy - 1), fill=(24, 22, 30, 255))
            d.point((sx + 5, sy - 3), fill=(90, 90, 90, 255))
            d.line((sx - 4, sy, sx - 7, sy + 1), fill=(24, 22, 30, 255))
        for a in (-45, 15, 45):                                  # perches out of the bird holes
            x = cx + r * np.sin(np.deg2rad(a)); y = cy + r * np.cos(np.deg2rad(a))
            sx, sy = p.screen(x, y, TH + 12)
            d.line((sx - 4, sy, sx + 4, sy), fill=(90, 58, 30, 255), width=2)
        return layer
    S.post.append(post1x(ravens))
    prop(S, pr.barrel, 226, 192); prop(S, pr.sacks, 168, 196)
    return S


ALL = dict(kitchens=kitchens, hand_tower=hand_tower, garden_court=garden_court, council=council,
           spymaster=spymaster, archive=archive, rookery=rookery)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for n in (sys.argv[2:] or list(ALL)):
        img = crop(ALL[n]().render())
        img.save(os.path.join(out, n + '.png'))
        print(n, img.size, flush=True)
