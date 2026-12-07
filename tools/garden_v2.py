#!/usr/bin/env python3
"""The Hand's Garden v2 - a tended royal garden, assembled from the user's garden pieces
(art/source/keep/garden) and the ground detail sheets (art/source/ground/v3/C0*.png).

What makes it read as a real garden rather than pieces on grass:
  * every piece casts a soft shadow (light from the upper left) and has a contact shade at its foot
  * the lawn is mown in stripes; the orchard stands in uncut meadow with tufts and windfalls
  * walls have piers every ~6 m; the ivy is varied (flipped / offset segments) so it never repeats
  * a planted border runs along the inside of the walls with a ragged, plant-softened front edge
  * symmetric formal layout: one axis gate -> pond -> fountain, a cross walk, topiary at every bed corner
  * the orchard is an irregular quincunx with varied tree sizes; a pergola walk with benches
  * gravel has a darker edge line and a soft blend into the lawn

  python3 tools/garden_v2.py preview <ground.png> <x0> <y0> <out.png>
"""
import json, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/garden')
DET = os.path.join(ROOT, 'art/source/ground/v3')

NX0, NX1, NY = 6340, 8500, 1390          # north wall ground line
WY = 1900                                # west wing south wall
SX0, SY = 6850, 2540                     # south part west wall x, south wall ground line
AX = 7650                                # main north-south axis: gate, pond, fountain
FY = 1700                                # fountain ground line
MY = 1640                                # east-west walk centre
PY = 2300                                # pond ground line
WALK = 50


def layout(seed=7):
    R = random.Random(seed)
    P = []

    def flat(tile, rect, **k):
        P.append(dict(kind='flat', tile=tile, rect=rect, **k))

    def spr(piece, x, y, **k):
        P.append(dict(kind='sprite', piece=piece, x=x, y=y, **k))

    def run_x(piece, x0, x1, y, w=128, vary=False, piers=None):
        x, i = x0, 0
        while x < x1:
            cw = min(w, x1 - x)
            k = {}
            if vary:
                k = dict(flip=(i % 2 == 1), off=R.choice([0, 32, 64, 96]) if cw == w else 0)
            spr(piece, x + cw / 2, y, crop_w=cw, **k)
            x += w; i += 1
        if piers:
            n = max(1, round((x1 - x0) / piers))
            for j in range(1, n):
                spr('A3-wall-pier', x0 + (x1 - x0) * j / n, y + 2, shadow=True)

    def run_y(piece, x, y0, y1, h=128):
        y = y0
        while y < y1:
            ch = min(h, y1 - y)
            spr(piece, x, y + ch, crop_h=ch, shadow=False)
            y += h

    # ---- lawn treatment: mown stripes over the whole garden, meadow under the orchard
    P.append(dict(kind='stripes', rects=[[NX0 + 20, NY, NX1 - 20, WY - 10], [SX0 + 20, WY - 20, NX1 - 20, SY - 10]]))
    ORCH = [7960, 1960, 8460, 2500]
    P.append(dict(kind='meadow', rect=ORCH))

    # ---- gravel: east-west walk, axis walk from the gate to the north border, round fountain place,
    #      oval pond terrace, pergola walk
    flat('gravel', [NX0 + 40, MY - WALK // 2, NX1 - 40, MY + WALK // 2])
    flat('gravel', [AX - WALK // 2, NY + 70, AX + WALK // 2, SY + 70])
    flat('gravel', [AX - 120, MY - 110, AX + 120, MY + 110], shape='oval')
    flat('gravel', [AX - 255, PY - 320, AX + 255, PY + 55], shape='oval')
    flat('gravel', [6900, 2400, AX, 2450])

    # ---- planted border along the inside of the north wall and the east wall (ragged front)
    flat('rose', [NX0 + 30, NY + 4, AX - 60, NY + 52], ragged=True)
    flat('herb', [AX + 60, NY + 4, NX1 - 30, NY + 52], ragged=True)
    flat('herb', [NX1 - 70, WY + 40, NX1 - 26, SY - 60], ragged=True)

    # ---- parterre beds (hedged), mirrored about the axis
    beds = []
    for (x0, x1, t) in ((6400, 6800, 'herb'), (6900, 7460, 'rose')):
        beds.append((t, x0, 1470, x1, 1595))
        beds.append((t, x0, 1688, x1, 1860))
        mx0, mx1 = 2 * AX - x1, 2 * AX - x0
        if mx1 < NX1 - 60:
            beds.append(('rose' if t == 'rose' else 'herb', mx0, 1470, mx1, 1595))
            beds.append(('rose' if t == 'rose' else 'herb', mx0, 1688, mx1, 1860))
    beds.append(('herb', 6920, 1990, 7330, 2170))
    beds.append(('rose', 6920, 2210, 7330, 2350))
    for t, x0, y0, x1, y1 in beds:
        flat(t, [x0, y0, x1, y1])
        run_x('B1-hedge-straight', x0, x1, y0 + 14)
        run_x('B1-hedge-straight', x0, x1, y1 + 6)
        run_y('B2-hedge-side', x0 + 5, y0 + 6, y1 - 14)
        run_y('B2-hedge-side', x1 - 5, y0 + 6, y1 - 14)
        for cx, cy in ((x0, y0 + 16), (x1, y0 + 16), (x0, y1 + 10), (x1, y1 + 10)):
            spr('E3-topiary-cone', cx, cy, scale=0.8)

    # ---- walls with piers; ivy varied
    run_x('A2-wall-ivy', NX0, NX1, NY, vary=True, piers=96)
    run_y('A4-wall-side', NX0 + 12, NY - 20, WY - 30)
    run_x('A1-wall-straight', NX0, SX0, WY, piers=96)
    run_y('A4-wall-side', SX0 + 12, WY - 20, SY - 30)
    run_y('A4-wall-side', NX1 - 12, NY - 20, SY - 30)
    run_x('A1-wall-straight', SX0, AX - 56, SY, piers=96)
    run_x('A1-wall-straight', AX + 56, NX1, SY, piers=96)
    spr('A5-gate', AX, SY + 2)
    for x, y in ((NX0, NY), (NX1, NY), (NX0, WY), (SX0, WY + 2), (SX0, SY), (NX1, SY)):
        spr('A3-wall-pier', x, y + 2)

    # ---- fountain with four cones, balls along the walk, pond, urns at the gate
    spr('D2-fountain', AX, FY)
    for dx, dy in ((-96, -70), (96, -70), (-96, 70), (96, 70)):
        spr('E4-topiary-ball', AX + dx, MY + dy + 26)
    spr('D1-pond', AX, PY)
    for x in (AX - 72, AX + 72):
        spr('F3-urn', x, SY - 30)
    spr('F2-bench', AX - 160, PY + 48)
    spr('F2-bench', AX + 160, PY + 48)

    # ---- pergola walk with benches
    spr('F2-bench', 7000, 2440)
    spr('F2-bench', 7260, 2440)
    spr('F1-pergola', 7130, 2462)

    # ---- orchard: irregular quincunx, varied sizes and flips
    rows = [2060, 2200, 2340, 2480]
    for j, y in enumerate(rows):
        xs = [8010, 8200, 8390] if j % 2 == 0 else [8105, 8295]
        for x in xs:
            p = 'E1-apple-tree' if R.random() < 0.55 else 'E2-pear-tree'
            spr(p, x + R.uniform(-18, 18), y + R.uniform(-10, 10), scale=R.uniform(0.85, 1.08), flip=R.random() < 0.5,
                windfall=(p == 'E1-apple-tree'))
    return P


# ------------------------------------------------------------------------------------------------ rendering
def load(name, folder=SRC):
    return Image.open(os.path.join(folder, name + '.png')).convert('RGBA')


def sheet_items(name):
    im = load(name, DET); out = []
    for k in range(16):
        r, c = divmod(k, 4)
        cell = im.crop((c * 512, r * 512, c * 512 + 512, r * 512 + 512))
        bb = cell.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
        if bb:
            it = cell.crop(bb)
            out.append(it.resize((max(1, it.width // 4), max(1, it.height // 4)), Image.LANCZOS))
    return out


def preview(ground_path, x0, y0, out, seed=7):
    R = random.Random(seed + 1)
    G = Image.open(ground_path).convert('RGBA')
    W, H = G.size
    P = layout(seed)
    tiles = {'gravel': 'C1-gravel', 'rose': 'C2-rose-bed', 'herb': 'C3-herb-bed'}
    cache = {}

    def to_local(r):
        return [r[0] - x0, r[1] - y0, r[2] - x0, r[3] - y0]

    # mown stripes (light / dark bands, 2.4 m) and meadow
    lawn = Image.new('L', (W, H), 0); d = ImageDraw.Draw(lawn)
    for p in P:
        if p['kind'] == 'stripes':
            for r in p['rects']:
                d.rectangle(to_local(r), fill=255)
    lawn = lawn.filter(ImageFilter.GaussianBlur(2))
    yy = np.arange(H)[:, None] + y0
    band = (np.sin(yy / 36.0 * np.pi) > 0).astype(np.float32)
    band = np.asarray(Image.fromarray((band * 255).astype(np.uint8)).resize((1, H)).resize((W, H)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
    g = np.asarray(G, np.float32)
    lm = np.asarray(lawn, np.float32)[..., None] / 255
    k = (1.0 + (band[..., None] - 0.5) * 0.10)
    g[..., :3] = g[..., :3] * (1 - lm) + g[..., :3] * k * lm
    for p in P:
        if p['kind'] == 'meadow':
            m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).rounded_rectangle(to_local(p['rect']), 60, fill=255)
            m = np.asarray(m.filter(ImageFilter.GaussianBlur(14)), np.float32)[..., None] / 255
            g[..., :3] = g[..., :3] * (1 - m) + (g[..., :3] * np.array([1.02, 0.97, 0.80])) * m
    G = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), 'RGBA')

    # flat tiles (gravel, beds); gravel gets a dark edge and a soft blend, ragged borders get a broken front
    for p in P:
        if p['kind'] != 'flat':
            continue
        t = cache.setdefault(p['tile'], load(tiles[p['tile']]).resize((512, 512), Image.LANCZOS))
        a, b, c, e = p['rect']
        ta = np.asarray(t)
        reps = ((e - b) // 512 + 3, (c - a) // 512 + 3, 1)
        big = np.tile(ta, reps)
        ox, oy = a % 512, b % 512
        layer = Image.fromarray(big[oy:oy + (e - b), ox:ox + (c - a)].copy(), 'RGBA')
        mask = Image.new('L', layer.size, 0); md = ImageDraw.Draw(mask)
        if p.get('shape') == 'oval':
            md.ellipse([0, 0, layer.width - 1, layer.height - 1], fill=255)
        else:
            md.rectangle([0, 0, layer.width - 1, layer.height - 1], fill=255)
        if p.get('ragged'):
            arr = np.asarray(mask, np.float32)
            n = np.random.RandomState(a).rand(layer.width // 6 + 2)
            n = np.repeat(n, 6)[:layer.width]
            cut = (layer.height - 4 - n * 14).astype(int)
            for xx in range(layer.width):
                arr[cut[xx]:, xx] = 0
            mask = Image.fromarray(arr.astype(np.uint8))
        if p['tile'] == 'gravel':
            edge = mask.filter(ImageFilter.MinFilter(5))
            ring = Image.fromarray(np.clip(np.asarray(mask, np.int16) - np.asarray(edge, np.int16), 0, 255).astype(np.uint8))
            dark = Image.new('RGBA', layer.size, (120, 104, 76, 255))
            layer = Image.composite(dark, layer, ring.point(lambda v: int(v * 0.55)))
            mask = mask.filter(ImageFilter.GaussianBlur(0.8))
        layer.putalpha(mask)
        G.alpha_composite(layer, (a - x0, b - y0))

    # sprites, with the detail items (border plants, orchard tufts, windfalls) mixed in for y-sorting
    tufts, tall, low = sheet_items('C01-grass-tufts'), sheet_items('C02-tall-grass'), sheet_items('C05-low-plants')
    items = [p for p in P if p['kind'] == 'sprite']
    extra = []
    for p in P:
        if p['kind'] == 'flat' and p.get('ragged'):
            a, b, c, e = p['rect']
            for xx in range(a + 6, c - 6, 9):
                extra.append(dict(img=R.choice(tall + low), x=xx + R.uniform(-3, 3), y=e - R.uniform(2, 12)))
        if p['kind'] == 'meadow':
            a, b, c, e = p['rect']
            for _ in range(int((c - a) * (e - b) / 900)):
                extra.append(dict(img=R.choice(tufts + tufts + low), x=R.uniform(a + 20, c - 20), y=R.uniform(b + 20, e - 20)))
    for p in items:                                       # tufts at the foot of the walls
        if p['piece'].startswith('A1') or p['piece'].startswith('A2'):
            for _ in range(2):
                extra.append(dict(img=R.choice(tufts), x=p['x'] + R.uniform(-60, 60), y=p['y'] + R.uniform(3, 8)))

    def sprite_img(p):
        key = (p['piece'], p.get('scale', 1.0), p.get('flip', False))
        if key not in cache:
            src = load(p['piece'])
            s = p.get('scale', 1.0) / 4
            im = src.resize((max(1, round(src.width * s)), max(1, round(src.height * s))), Image.LANCZOS)
            if p.get('flip'):
                im = im.transpose(Image.FLIP_LEFT_RIGHT)
            cache[key] = im
        im = cache[key]
        if 'off' in p and p['off']:
            im = Image.fromarray(np.roll(np.asarray(im), -int(p['off']), axis=1))
        if 'crop_w' in p:
            im = im.crop((0, 0, int(p['crop_w']), im.height))
        if 'crop_h' in p:
            im = im.crop((0, im.height - int(p['crop_h']), im.width, im.height))
        return im

    # shadows first (all of them, under everything standing)
    sh = Image.new('L', (W, H), 0)
    for p in items:
        if p.get('shadow') is False:
            continue
        im = sprite_img(p)
        a = im.getchannel('A')
        tall_ = p['piece'][0] in 'DEF' or p['piece'].startswith('A3') or p['piece'].startswith('A5')
        squash = 0.32 if tall_ else 0.45
        hh = max(1, int(im.height * squash))
        sa = a.resize((im.width, hh))
        shear = 0.55 if tall_ else 0.25                    # light from the upper left: shadow to the lower right
        sa = sa.transform((im.width + int(hh * shear) + 2, hh), Image.AFFINE, (1, shear, -hh * shear, 0, 1, 0))
        bx = int(p['x'] - im.width / 2) - x0
        by = int(p['y'] - hh * 0.9) - y0
        if p['piece'].startswith('D1'):
            continue                                       # the pond is flat
        sh.paste(Image.fromarray(np.maximum(np.asarray(sh.crop((bx, by, bx + sa.width, by + sa.height))), np.asarray(sa))), (bx, by))
    for p in items:                                       # contact shade along the foot of walls and hedges
        if p['piece'][0] in 'AB' and 'crop_h' not in p:
            im = sprite_img(p)
            ImageDraw.Draw(sh).rectangle([int(p['x'] - im.width / 2) - x0, int(p['y']) - y0 - 2,
                                          int(p['x'] + im.width / 2) - x0, int(p['y']) - y0 + 5], fill=200)
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    shade = Image.new('RGBA', (W, H), (20, 40, 25, 0)); shade.putalpha(sh.point(lambda v: int(v * 0.38)))
    G.alpha_composite(shade)

    # windfalls under apple trees
    d = ImageDraw.Draw(G)
    for p in items:
        if p.get('windfall'):
            for _ in range(5):
                xx, yy2 = p['x'] + R.uniform(-30, 30) - x0, p['y'] + R.uniform(-6, 10) - y0
                d.ellipse([xx - 1.5, yy2 - 1.2, xx + 1.5, yy2 + 1.2], fill=(180, 30, 25, 255))

    allspr = [(p['y'], 'p', p) for p in items] + [(e['y'], 'e', e) for e in extra]
    allspr.sort(key=lambda t: t[0])
    for _, kind, p in allspr:
        im = sprite_img(p) if kind == 'p' else p['img']
        G.alpha_composite(im, (int(p['x'] - im.width / 2) - x0, int(p['y'] - im.height) - y0))
    G.convert('RGB').save(out)
    print('pieces', len(items), 'details', len(extra))


if __name__ == '__main__':
    preview(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
