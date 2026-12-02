#!/usr/bin/env python3
"""Vegetation sprites drawn in our own pixels, matching the castle art: 3/4 view, sun from the upper left, dark warm
outline, three-to-four tone shading, saturated greens, flowers in the keep's colours. Game scale (Kael 26 px).

    python3 tools/vegetation_v1.py OUTDIR      -> one PNG per sprite + a preview sheet
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OL = np.array([40, 34, 22])


def rng(seed):
    return np.random.default_rng(abs(int(seed)))


class Canvas:
    """Height-shaded blob painter: shapes add to a mask and a 'normal' so leaves get lit from the upper left."""
    def __init__(s, w, h):
        s.w, s.h = w, h
        s.rgb = np.zeros((h, w, 3), np.float32)
        s.a = np.zeros((h, w), bool)
        s.yy, s.xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def ball(s, cx, cy, r, pal, rough=0.0, seed=0, ry=None):
        ry = ry or r
        dx, dy = (s.xx - cx) / r, (s.yy - cy) / ry
        d = np.sqrt(dx * dx + dy * dy)
        if rough:
            ang = np.arctan2(dy, dx)
            rr = rng(seed)
            n = sum(rr.uniform(0.3, 1) * np.sin(k * ang + rr.uniform(0, 6.3)) for k in (5, 7, 11))
            d = d * (1 + rough * n / 3)
        m = d < 1
        # light from upper left: lambert on a sphere
        nz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
        lit = np.clip(-0.55 * dx - 0.6 * dy + 0.6 * nz, 0, 1)
        idx = np.clip((lit * len(pal)).astype(int), 0, len(pal) - 1)
        col = np.array(pal, np.float32)[idx]
        s.rgb[m] = col[m]
        s.a |= m
        return m

    def rect(s, x0, y0, x1, y1, col):
        s.rgb[int(y0):int(y1), int(x0):int(x1)] = col
        s.a[int(y0):int(y1), int(x0):int(x1)] = True

    def pix(s, x, y, col):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < s.w and 0 <= y < s.h:
            s.rgb[y, x] = col; s.a[y, x] = True

    def outline(s, col=OL):
        a = s.a
        e = np.zeros_like(a)
        e[1:] |= a[:-1]; e[:-1] |= a[1:]; e[:, 1:] |= a[:, :-1]; e[:, :-1] |= a[:, 1:]
        ring = e & ~a
        s.rgb[ring] = col; s.a = a | ring

    def image(s):
        out = np.zeros((s.h, s.w, 4), np.uint8)
        out[..., :3] = np.clip(s.rgb, 0, 255); out[..., 3] = s.a * 255
        return Image.fromarray(out)


# palettes: dark -> light
LEAF = [(28, 74, 36), (40, 102, 40), (64, 138, 48), (104, 172, 60), (160, 206, 84)]
LEAF_B = [(30, 66, 44), (42, 92, 56), (60, 124, 66), (92, 160, 80), (140, 196, 104)]       # cooler (cypress, box)
LEAF_Y = [(56, 92, 30), (86, 124, 36), (124, 158, 46), (170, 192, 70), (214, 222, 120)]     # birch / spring
PINE = [(20, 56, 44), (30, 78, 56), (44, 104, 66), (70, 134, 80), (110, 168, 100)]
BARK = [(70, 44, 26), (100, 64, 36), (136, 90, 50), (170, 120, 70)]
BIRCH = [(150, 146, 136), (200, 196, 186), (236, 234, 226)]
STONE = [(120, 104, 84), (160, 142, 116), (200, 182, 150), (232, 216, 184)]
FLOWERS = dict(red=[(150, 24, 40), (206, 46, 58), (246, 100, 96)], gold=[(184, 120, 10), (232, 176, 40), (255, 226, 120)],
               blue=[(36, 56, 160), (70, 100, 220), (140, 170, 255)], white=[(176, 176, 190), (226, 226, 236), (255, 255, 255)],
               pink=[(170, 60, 110), (226, 110, 160), (255, 180, 210)], violet=[(84, 50, 140), (130, 86, 196), (186, 150, 236)])


def shadow(img, rx, ry, dx=6):
    """Soft ellipse cast shadow on the ground, down-right of the base (sun from the upper left)."""
    w, h = img.size
    sh = Image.new('RGBA', (w + 2 * rx, h + ry), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    cx, cy = w // 2 + rx + dx, h - 2
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(20, 30, 10, 80))
    sh.alpha_composite(img, (rx, 0))
    return sh


def trunk(c, cx, y0, y1, w, pal=BARK, roots=True):
    for y in range(int(y0), int(y1)):
        t = (y - y0) / max(1, y1 - y0)
        ww = w * (1 + 0.5 * t ** 3) if roots else w
        for x in range(int(cx - ww / 2), int(cx + ww / 2) + 1):
            u = (x - (cx - ww / 2)) / max(1, ww)
            i = 3 if u < 0.25 else 2 if u < 0.5 else 1 if u < 0.8 else 0
            if (y * 3 + x) % 7 == 0: i = max(0, i - 1)
            c.pix(x, y, pal[i])


def canopy(c, cx, cy, R, pal, n, seed, squash=0.85, spread=1.0):
    r = rng(seed)
    blobs = []
    for i in range(n):
        a = r.uniform(0, 2 * math.pi); d = math.sqrt(r.uniform(0, 1)) * R * 0.62 * spread
        bx, by = cx + d * math.cos(a), cy + d * math.sin(a) * squash
        br = R * r.uniform(0.38, 0.55)
        blobs.append((by + br * 0.3, bx, by, br))
    blobs.sort()                                   # back (top) blobs first, front ones over them
    for _, bx, by, br in blobs:
        c.ball(bx, by, br, pal, rough=0.22, seed=int(bx * 7 + by))
    # leaf texture: little dark nicks and light glints
    m = c.a.copy()
    for _ in range(int(R * R * 0.5)):
        x, y = r.integers(0, c.w), r.integers(0, c.h)
        if m[y, x]:
            cur = c.rgb[y, x]
            k = min(range(len(pal)), key=lambda i: np.abs(np.array(pal[i]) - cur).sum())
            if r.random() < 0.5 and k > 0: c.pix(x, y, pal[k - 1])
            elif k < len(pal) - 1: c.pix(x, y, pal[k + 1])


# ------------------------------------------------------------------ trees
def oak(seed=1, size=1.0):
    R = 46 * size; W, H = int(R * 2.4), int(R * 3.2)
    c = Canvas(W, H); cx = W / 2
    trunk(c, cx, H - R * 1.25, H - 2, R * 0.28)
    # two branches into the crown
    for k in (-1, 1):
        for t in np.linspace(0, 1, 30):
            x = cx + k * t * R * 0.45; y = H - R * 1.15 - t * R * 0.5
            c.rect(x - 2, y, x + 2, y + 3, BARK[1] if k > 0 else BARK[2])
    canopy(c, cx, H - R * 1.85, R, LEAF, 16, seed)
    c.outline()
    return shadow(c.image(), int(R * 0.9), int(R * 0.28))


def fruit_tree(seed=2, fruit=(214, 50, 40)):
    img = oak(seed, 0.72)
    d = ImageDraw.Draw(img); r = rng(seed)
    w, h = img.size
    a = np.array(img)[..., 3]
    for _ in range(26):
        x, y = r.integers(10, w - 10), r.integers(8, int(h * 0.62))
        if a[y, x] and a[y - 3, x] and np.array(img)[y, x, 1] > 60:
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=fruit + (255,))
            d.point((x - 1, y - 1), fill=(255, 200, 180, 255))
    return img


def cypress(seed=3):
    W, H = 46, 150
    c = Canvas(W, H); cx = W / 2
    trunk(c, cx, H - 14, H - 2, 6, roots=False)
    r = rng(seed)
    for i in range(22):
        t = i / 21
        y = 12 + t * (H - 30)
        rr = 6 + 15 * math.sin(min(1, t * 1.15) * math.pi * 0.62)
        c.ball(cx + r.uniform(-2, 2), y, rr, LEAF_B, rough=0.25, seed=i + seed, ry=rr * 0.9)
    c.outline()
    return shadow(c.image(), 22, 8)


def pine(seed=4):
    W, H = 110, 170
    c = Canvas(W, H); cx = W / 2
    trunk(c, cx, H - 26, H - 2, 9)
    tiers = 6
    for i in range(tiers):
        t = i / (tiers - 1)
        top = 6 + t * (H - 70)
        half = 12 + t * 40
        hgt = 34 + t * 8
        r = rng(seed + i)
        for y in range(int(top), int(top + hgt)):
            v = (y - top) / hgt
            hw = half * v
            jag = 3 * math.sin(y * 1.7 + i)
            for x in range(int(cx - hw - jag), int(cx + hw + jag) + 1):
                u = (x - cx) / max(1, hw + 3)
                lit = 0.5 - 0.45 * u - 0.25 * v
                k = int(np.clip(lit * len(PINE) + r.uniform(-0.6, 0.6), 0, len(PINE) - 1))
                c.pix(x, y, PINE[k])
        # snowless needle tips on the lower edge
        for x in range(int(cx - half), int(cx + half), 4):
            c.pix(x, top + hgt, PINE[0]); c.pix(x + 1, top + hgt + 1, PINE[0])
    c.outline()
    return shadow(c.image(), 40, 11)


def birch(seed=5):
    W, H = 90, 160
    c = Canvas(W, H); cx = W / 2
    for y in range(H - 80, H - 2):                     # white trunk with black marks
        for x in range(int(cx - 4), int(cx + 4)):
            k = 2 if x < cx - 1 else 1 if x < cx + 2 else 0
            c.pix(x, y, BIRCH[k])
        if (y * 13) % 11 == 0:
            c.rect(cx - 4 + (y % 3), y, cx + (y % 4), y + 1, (40, 40, 40))
    canopy(c, cx, 55, 38, LEAF_Y, 12, seed, squash=1.2, spread=0.9)
    c.outline()
    return shadow(c.image(), 30, 9)


def willow(seed=6):
    W, H = 150, 150
    c = Canvas(W, H); cx = W / 2
    trunk(c, cx, H - 60, H - 2, 14)
    canopy(c, cx, 50, 52, LEAF, 12, seed, squash=0.7)
    r = rng(seed)
    for i in range(44):                                  # hanging strands
        x = cx + r.uniform(-60, 60); y0 = 50 + r.uniform(-8, 20); L = r.uniform(40, 80)
        for t in np.linspace(0, 1, int(L)):
            xx = x + math.sin(t * 3 + i) * 2; yy = y0 + t * L
            if yy < H - 8:
                c.pix(xx, yy, LEAF[1 + (i % 3)]); c.pix(xx + 1, yy, LEAF[1 + ((i + 1) % 3)])
    c.outline()
    return shadow(c.image(), 56, 14)


# ------------------------------------------------------------------ bushes, hedges, flowers
def bush(seed=7, size=1.0, flowers=None, pal=LEAF):
    R = 16 * size; W, H = int(R * 3), int(R * 2.4)
    c = Canvas(W, H)
    r = rng(seed)
    blobs = sorted([(r.uniform(-1, 1) * R * 0.7, r.uniform(-0.5, 0.3) * R) for _ in range(6)], key=lambda p: p[1])
    for bx, by in blobs:
        c.ball(W / 2 + bx, H - R * 0.9 + by, R * r.uniform(0.5, 0.7), pal, rough=0.25, seed=int(bx * 9 + by))
    if flowers:
        pal_f = FLOWERS[flowers]
        m = c.a.copy()
        for _ in range(int(R * 2.2)):
            x, y = r.integers(2, W - 2), r.integers(2, H - 4)
            if m[y, x] and m[y + 2, x]:
                c.pix(x, y, pal_f[1]); c.pix(x + 1, y, pal_f[1]); c.pix(x, y - 1, pal_f[2]); c.pix(x + 1, y + 1, pal_f[0])
    c.outline()
    return shadow(c.image(), int(R * 1.2), int(R * 0.35))


def topiary(kind='ball'):
    W, H = 40, 64
    c = Canvas(W, H); cx = W / 2
    c.rect(cx - 9, H - 14, cx + 9, H - 2, STONE[1]); c.rect(cx - 9, H - 14, cx - 4, H - 2, STONE[3])
    c.rect(cx - 11, H - 16, cx + 11, H - 13, STONE[2])                        # stone planter rim
    c.rect(cx - 2, H - 26, cx + 2, H - 15, BARK[1])
    if kind == 'ball':
        c.ball(cx, H - 36, 14, LEAF_B, rough=0.08, seed=3)
    else:                                                                       # cone
        for y in range(6, H - 22):
            v = (y - 6) / (H - 28); hw = 3 + 14 * v
            for x in range(int(cx - hw), int(cx + hw) + 1):
                u = (x - cx) / hw
                k = int(np.clip((0.55 - 0.45 * u - 0.15 * v) * 5, 0, 4))
                if (x + y) % 5 == 0: k = max(0, k - 1)
                c.pix(x, y, LEAF_B[k])
    c.outline()
    return shadow(c.image(), 14, 5)


def hedge(length=96):
    W, H = length + 8, 40
    c = Canvas(W, H)
    for x in range(4, W - 4):
        for y in range(8, H - 4):
            top = y < 17
            u = (y - 8) / (H - 12)
            if top:
                k = 4 if x < W * 0.3 else 3
            else:
                k = 2 if u < 0.6 else 1
            if ((x * 7 + y * 13) % 9) == 0: k = max(0, k - 1)
            if ((x * 5 + y * 3) % 11) == 0 and k < 4: k += 1
            c.pix(x, y, LEAF_B[k])
    c.outline()
    return shadow(c.image(), W // 2, 5, dx=4)


def flower_patch(kinds=('red', 'gold', 'white'), w=44, seed=8):
    W, H = w, 26
    c = Canvas(W, H); r = rng(seed)
    for i in range(int(w * 0.9)):                                             # leaves
        x, y = r.uniform(3, W - 3), r.uniform(10, H - 3)
        c.ball(x, y, r.uniform(2, 3.5), LEAF, seed=i)
    for i in range(int(w * 0.55)):                                            # blooms
        pal = FLOWERS[kinds[i % len(kinds)]]
        x, y = r.uniform(3, W - 4), r.uniform(5, H - 8)
        c.pix(x, y + 2, LEAF[0]); c.pix(x, y + 3, LEAF[0])
        for dx, dy, k in ((0, 0, 1), (1, 0, 1), (0, 1, 0), (1, 1, 0), (0, -1, 2), (-1, 0, 1), (2, 0, 0)):
            c.pix(x + dx, y + dy, pal[k])
        c.pix(x, y, (255, 236, 150) if kinds[i % len(kinds)] != 'gold' else (140, 70, 10))
    c.outline()
    return c.image()


def tall_flowers(kind='violet', n=5, seed=9):
    W, H = 34, 46
    c = Canvas(W, H); r = rng(seed); pal = FLOWERS[kind]
    for i in range(n):
        x = 5 + i * (W - 10) / max(1, n - 1) + r.uniform(-1, 1); top = r.uniform(4, 14)
        for y in range(int(top), H - 3):
            c.pix(x, y, LEAF[1]);
        for k in range(3):
            c.pix(x - 1, top + 12 + k * 7, LEAF[2]); c.pix(x + 1, top + 15 + k * 7, LEAF[2])
        for y in range(int(top), int(top) + 10):                              # spike of blooms (lupin / foxglove)
            ww = 2 if (y - top) > 3 else 1
            for xx in range(-ww, ww + 1):
                k = 2 if xx < 0 else 1 if xx == 0 else 0
                c.pix(x + xx, y, pal[k])
    for i in range(10):
        c.ball(r.uniform(4, W - 4), H - 5, r.uniform(3, 4), LEAF, seed=i + 40)
    c.outline()
    return c.image()


def grass_tuft(seed=10, w=22):
    W, H = w, 18
    c = Canvas(W, H); r = rng(seed)
    for i in range(int(w * 0.8)):
        x0 = r.uniform(2, W - 2); hgt = r.uniform(7, 15); lean = r.uniform(-4, 4)
        for t in np.linspace(0, 1, int(hgt) + 2):
            c.pix(x0 + lean * t * t, H - 2 - hgt * t, LEAF[1 + int(t * 3)])
    c.outline((36, 58, 22))
    return c.image()


def reeds(seed=11):
    W, H = 30, 44
    c = Canvas(W, H); r = rng(seed)
    for i in range(9):
        x0 = r.uniform(3, W - 3); hgt = r.uniform(24, 40); lean = r.uniform(-3, 3)
        for t in np.linspace(0, 1, int(hgt)):
            c.pix(x0 + lean * t, H - 2 - hgt * t, LEAF_Y[1 + int(t * 2)])
        if i % 2 == 0:                                                        # bulrush heads
            hx, hy = x0 + lean * 0.8, H - 2 - hgt * 0.8
            c.rect(hx - 1, hy - 5, hx + 2, hy + 1, (110, 64, 30)); c.pix(hx - 1, hy - 5, (150, 96, 50))
    c.outline((36, 58, 22))
    return c.image()


def planter(kind='red'):
    W, H = 34, 34
    c = Canvas(W, H); cx = W / 2
    for y in range(H - 14, H - 2):                                            # terracotta pot
        t = (y - (H - 14)) / 12; hw = 10 - 3 * t
        for x in range(int(cx - hw), int(cx + hw) + 1):
            u = (x - cx) / hw
            col = (206, 108, 64) if u < -0.3 else (176, 88, 52) if u < 0.4 else (136, 66, 40)
            c.pix(x, y, col)
    c.rect(cx - 11, H - 16, cx + 11, H - 13, (220, 126, 80))
    c.ball(cx, H - 20, 10, LEAF, rough=0.2, seed=5, ry=7)
    r = rng(12); pal = FLOWERS[kind]
    for i in range(9):
        x, y = cx + r.uniform(-8, 8), H - 24 + r.uniform(-4, 4)
        c.pix(x, y, pal[1]); c.pix(x + 1, y, pal[1]); c.pix(x, y - 1, pal[2]); c.pix(x, y + 1, pal[0])
    c.outline()
    return c.image()


def rose_arbour():
    W, H = 70, 86
    c = Canvas(W, H)
    for x in (8, W - 12):
        c.rect(x, 20, x + 4, H - 2, BARK[2]); c.rect(x, 20, x + 1, H - 2, BARK[3])
    for t in np.linspace(0, math.pi, 80):                                       # arched top
        x = W / 2 - math.cos(t) * (W / 2 - 10); y = 22 - math.sin(t) * 16
        c.rect(x - 1, y, x + 2, y + 3, BARK[2])
    r = rng(13)
    for i in range(28):
        side = r.random()
        if side < 0.5:
            a = r.uniform(0, math.pi); x = W / 2 - math.cos(a) * (W / 2 - 10); y = 22 - math.sin(a) * 16
        else:
            x = r.choice([10, W - 10]) + r.uniform(-3, 3); y = r.uniform(24, H - 8)
        c.ball(x, y, r.uniform(4, 6), LEAF, rough=0.2, seed=i)
    m = c.a.copy()
    for _ in range(40):
        x, y = r.integers(2, W - 2), r.integers(2, H - 2)
        if m[y, x]:
            pal = FLOWERS['red' if _ % 3 else 'pink']
            c.pix(x, y, pal[1]); c.pix(x + 1, y, pal[0]); c.pix(x, y - 1, pal[2])
    c.outline()
    return shadow(c.image(), 30, 6)


def stump_log():
    W, H = 60, 30
    c = Canvas(W, H)
    c.ball(16, 16, 10, BARK, ry=8)
    c.ball(16, 12, 9, [(160, 112, 66), (196, 148, 92), (220, 178, 120)], ry=4)
    for rr in (3, 6): ImageDraw.Draw(Image.new('L', (1, 1)))
    for k, rr in enumerate((2.5, 5.5)):
        for t in np.linspace(0, 2 * math.pi, 40):
            c.pix(16 + rr * math.cos(t), 12 + rr * 0.45 * math.sin(t), (150, 100, 56))
    for x in range(30, 56):
        for y in range(16, 26):
            u = (y - 16) / 10
            c.pix(x, y, BARK[3 if u < 0.25 else 2 if u < 0.6 else 1 if u < 0.85 else 0])
    c.ball(56, 21, 5, [(160, 112, 66), (200, 152, 96)], ry=5)
    c.ball(42, 15, 3, LEAF, seed=2)                                              # moss
    c.outline()
    return c.image()


def mushrooms():
    W, H = 24, 18
    c = Canvas(W, H)
    for x, y, r_ in ((7, 9, 5), (16, 11, 4)):
        c.rect(x - 1, y, x + 2, y + 6, (236, 226, 206))
        c.ball(x, y, r_, [(150, 24, 30), (206, 46, 50), (240, 90, 80)], ry=r_ * 0.6)
        c.pix(x - 2, y - 1, (255, 255, 255)); c.pix(x + 1, y - 2, (255, 255, 255))
    c.outline()
    return c.image()


def stones():
    W, H = 34, 20
    c = Canvas(W, H)
    c.ball(11, 11, 8, STONE, ry=6); c.ball(23, 13, 6, STONE, ry=5); c.ball(18, 7, 4, STONE, ry=3)
    c.ball(8, 7, 2.5, LEAF, seed=1)
    c.outline()
    return c.image()


ITEMS = [
    ('Trees', [('oak', oak(1)), ('oak_small', oak(9, 0.75)), ('apple_tree', fruit_tree(2)), ('pear_tree', fruit_tree(14, (220, 190, 60))),
               ('birch', birch()), ('willow', willow()), ('pine', pine()), ('cypress', cypress())]),
    ('Bushes & garden', [('bush', bush(7)), ('bush_large', bush(15, 1.4)), ('bush_roses', bush(16, 1.1, 'red')),
                         ('bush_white', bush(17, 1.0, 'white')), ('bush_gold', bush(18, 0.9, 'gold')),
                         ('box_ball', topiary('ball')), ('box_cone', topiary('cone')), ('hedge', hedge(96)), ('rose_arbour', rose_arbour())]),
    ('Flowers & ground', [('flowers_red_gold', flower_patch(('red', 'gold', 'white'))), ('flowers_blue', flower_patch(('blue', 'white', 'violet'), seed=21)),
                          ('flowers_pink', flower_patch(('pink', 'white'), seed=22)), ('lupins', tall_flowers('violet')),
                          ('foxgloves', tall_flowers('pink', seed=23)), ('planter_red', planter('red')), ('planter_blue', planter('blue')),
                          ('grass', grass_tuft()), ('reeds', reeds()), ('log_stump', stump_log()), ('mushrooms', mushrooms()), ('stones', stones())]),
]

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    kael = None
    kp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'art/game/kael3')
    try:
        kael = Image.open(os.path.join(kp, sorted(os.listdir(kp))[0])).convert('RGBA').crop((0, 0, 64, 64))
    except Exception:
        pass
    Z = 3
    rows = []
    for title, items in ITEMS:
        for n, im in items: im.save(os.path.join(out, n + '.png'))
        H = max(im.height for _, im in items) + 26
        Wt = sum(im.width for _, im in items) + 14 * len(items) + (70 if kael else 0) + 14
        row = Image.new('RGBA', (Wt, H), (120, 168, 72, 255))
        g = np.array(row); n_ = np.random.default_rng(0).integers(-8, 8, g.shape[:2])
        g[..., 1] = np.clip(g[..., 1].astype(int) + n_, 0, 255); row = Image.fromarray(g)
        x = 14
        if kael: row.alpha_composite(kael, (x, H - 64 - 8)); x += 70
        for _, im in items:
            row.alpha_composite(im, (x, H - im.height - 8)); x += im.width + 14
        rows.append((title, row.resize((row.width * Z, row.height * Z), Image.NEAREST)))
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
    W = max(r.width for _, r in rows) + 40; H = sum(r.height + 56 for _, r in rows) + 80
    S = Image.new('RGB', (W, H), (246, 242, 232)); d = ImageDraw.Draw(S)
    d.text((20, 18), 'Vegetation set (shown 3x; Kael at the left of each row for scale)', font=F, fill=(30, 30, 30))
    y = 70
    for t, r in rows:
        d.text((20, y), t, font=F, fill=(60, 60, 60)); y += 42
        S.paste(r, (20, y)); y += r.height + 14
    S.save(os.path.join(out, '0_vegetation_sheet.png'))
    print(S.size)
