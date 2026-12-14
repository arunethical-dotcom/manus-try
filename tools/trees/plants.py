"""Fantasy bushes and flowering plants for Keep Layout: reference drawings.

Every plant is drawn as up to three layers on one canvas (2x HD: 4 px per world px; the game draws them at
half size, like HD art, so they stay sharp when zoomed in):
  <name>_stems.png    woody stems / branches (bushes), shown alone in winter
  <name>_leaves.png   leaves and green stems, plain summer greens only (the game recolours them per season)
  <name>_flowers.png  blossoms, berries, plumes, caps: their own colours (the game shows them in their season)
Anchor: the front of the plant where it meets the ground, bottom centre, 8 px up (like the trees).
Same 3/4 view and neutral light from above as the trees; no sun, no cast shadow, no glow.

    python3 plants.py OUTDIR [name ...]
"""
import math, random, os, sys
import numpy as np
import cairocffi as cairo
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
import fantasy_tree as ft

G = ft.GREENS
SQ = ft.SQ
hexc = ft.hexc
OUTLINE = {'stems': ft.BARK['brown'][0], 'leaves': G[0], 'flowers': hexc('#2A1626')}


def cramp(cols, t):
    return ft.ramp([hexc(c) if isinstance(c, str) else c for c in cols], t)


class Canvas:
    def __init__(s, W=900, H=900):
        s.W, s.H = W, H
        s.cx, s.by = W / 2, H - 120
        s.surf = {k: cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H) for k in ('stems', 'leaves', 'flowers')}
        s.ctx = {k: cairo.Context(v) for k, v in s.surf.items()}
        for c in s.ctx.values():
            c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)

    def P(s, x, h, d=0.0):
        """tree space (x right, h up, d away) -> canvas px"""
        return (s.cx + x, s.by - h - SQ * d)

    def paste(s, layer, png):
        im = cairo.ImageSurface.create_from_png(png)
        c = s.ctx[layer]; c.save(); c.set_source_surface(im, 0, 0); c.paint(); c.restore()

    def save(s, name, outdir):
        paths = {}
        for k, sf in s.surf.items():
            sf.flush(); p = os.path.join(outdir, '%s_%s.png' % (name, k)); sf.write_to_png(p)
            ft.outline_png(p, OUTLINE[k], 1)
            paths[k] = p
        ims = {k: Image.open(p).convert('RGBA') for k, p in paths.items()}
        al = np.zeros((s.H, s.W), np.uint8)
        for im in ims.values():
            al = np.maximum(al, np.array(im)[..., 3])
        ys, xs = np.nonzero(al > 0)
        half = int(max(s.cx - xs.min(), xs.max() + 1 - s.cx)) + 4
        box = (int(s.cx - half), max(0, ys.min() - 4), int(s.cx + half), min(s.H, ys.max() + 1 + 8))
        empty = []
        for k, im in ims.items():
            c = im.crop(box)
            if np.array(c)[..., 3].max() == 0:
                empty.append(k)
            c.save(paths[k])
        for k in empty:                      # a plant without stems or flowers has no such file
            os.remove(paths[k])
        return box[2] - box[0], box[3] - box[1]


def leaf(ctx, x, y, ang, L, W, idx, vein=True, cols=None):
    cols = cols or G
    idx = int(min(max(idx, 1), len(cols) - 1))
    ft.leaf_path(ctx, x, y, ang, L, W)
    ctx.set_source_rgb(*cols[idx]); ctx.fill_preserve()
    ctx.set_source_rgba(*cols[max(0, idx - 2)], 0.85); ctx.set_line_width(0.8); ctx.stroke()
    if vein and idx >= 3:
        ca, sa = math.cos(ang), math.sin(ang)
        ctx.new_path(); ctx.move_to(x - ca * L * 0.35, y - sa * L * 0.35); ctx.line_to(x + ca * L * 0.35, y + sa * L * 0.35)
        ctx.set_source_rgba(*cols[min(idx + 1, len(cols) - 1)], 0.7); ctx.set_line_width(0.9); ctx.stroke()


def gidx(b):
    return 1 + int(min(max(b, 0), 0.999) * (len(G) - 1))


def stem(ctx, pts, w0, w1, cols, steps=24):
    """tapered curved stem through bezier control points (canvas px), shaded light down its middle."""
    def bez(t):
        p = [np.array(q, float) for q in pts]
        while len(p) > 1:
            p = [p[i] * (1 - t) + p[i + 1] * t for i in range(len(p) - 1)]
        return p[0]
    q = [bez(i / steps) for i in range(steps + 1)]
    for pass_, grow in ((0, 1.0), (1, 0.0)):
        for i in range(steps):
            a, b = q[i], q[i + 1]; t = i / steps
            w = w0 + (w1 - w0) * t
            ctx.new_path(); ctx.move_to(*a); ctx.line_to(*b)
            ctx.set_line_width(w + 2 * grow)
            if pass_ == 0:
                ctx.set_source_rgb(*cols[0])
            else:
                ctx.set_source_rgb(*cols[min(len(cols) - 1, 2 + int(2 * (1 - t)))])
            ctx.stroke()
    return q


# ------------------------------------------------------------------ bushes (space colonisation + leaf lobes)
def bush(cv, seed, ex, ed, ez, lobes, clump_r, leaf_size=(12, 8.5), spacing=6.2, bark='brown', up=0.3, flat=0.78,
         trunk=10, trunk_r=7.0, tmp='/tmp/_bush'):
    P = dict(levels=99, step=8.0, infl=70.0, kill=14.0, jitter=0.15, tip_r=1.0, roots=0, root_len=(1, 1),
             trunk_len=trunk, trunk_r=trunk_r, s_curve=0.15, crown=(ex, ed, ez), crown_drop=0.95, crown_floor=-0.95,
             attract=300, up=up, moss=0, bark=bark, lobes=lobes, clump_r=clump_r, lobe_flat=flat, crown_scale=1.02,
             lobe_reach=2.0, leaf_spacing=spacing, leaf_size=leaf_size, limb_frac=0.85, bump_n=(10, 16))
    tree = ft.colonise(P, seed)
    pnt = ft.Painter(cv.W, cv.H, cv.cx, cv.by)
    ft.draw_branches(tree, pnt, ft.BARK[bark], tmp + '_b.png', seed=seed)
    ft.draw_crown(tree, pnt, P, tmp + '_c.png', seed=seed)
    cv.paste('stems', tmp + '_b.png'); cv.paste('leaves', tmp + '_c.png')
    return np.array(Image.open(tmp + '_c.png').convert('RGBA'))


def crown_spots(crown, n, R, top_bias=0.6, min_lum=0.35, sep=10):
    """points on the lit, front part of a crown picture, spread apart."""
    a = crown[..., 3] > 0
    lum = (0.3 * crown[..., 0] + 0.59 * crown[..., 1] + 0.11 * crown[..., 2]) / 255.0
    ys, xs = np.nonzero(a & (lum > min_lum))
    if len(xs) == 0:
        return []
    y0, y1 = ys.min(), ys.max()
    out = []
    for _ in range(n * 40):
        if len(out) >= n:
            break
        i = R.randrange(len(xs)); x, y = xs[i], ys[i]
        if R.random() > (1 - top_bias) + top_bias * (1 - (y - y0) / max(1, y1 - y0)):
            continue
        if all((x - p[0]) ** 2 + (y - p[1]) ** 2 > sep * sep for p in out):
            out.append((float(x), float(y)))
    return out


def berry_cluster(ctx, x, y, R, cols, n=(3, 6), r=(3.2, 4.6)):
    pts = [(x + R.gauss(0, 4), y + R.gauss(0, 3)) for _ in range(R.randint(*n))]
    for px, py in sorted(pts, key=lambda p: p[1]):
        rr = R.uniform(*r)
        ctx.new_path(); ctx.arc(px, py, rr, 0, 6.283)
        g = cairo.RadialGradient(px - rr * 0.35, py - rr * 0.4, rr * 0.1, px, py, rr)
        g.add_color_stop_rgb(0, *cols[3]); g.add_color_stop_rgb(0.55, *cols[2]); g.add_color_stop_rgb(1, *cols[1])
        ctx.set_source(g); ctx.fill_preserve()
        ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.9); ctx.stroke()
        ctx.new_path(); ctx.arc(px - rr * 0.35, py - rr * 0.4, rr * 0.28, 0, 6.283)
        ctx.set_source_rgba(1, 1, 1, 0.85); ctx.fill()


def rose(ctx, x, y, r, cols, R):
    """an open rose seen from above-front: five outer petals, a cupped middle, a tight spiral."""
    sq = 0.78
    for k in range(5):                         # outer petals
        a = k * 1.2566 + R.uniform(-0.2, 0.2)
        px, py = x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55 * sq
        ctx.new_path(); ctx.save(); ctx.translate(px, py); ctx.rotate(a); ctx.scale(1.0, 0.85)
        ctx.arc(0, 0, r * 0.55, 0, 6.283); ctx.restore()
        ctx.set_source_rgb(*cols[2 if math.sin(a) > 0 else 3]); ctx.fill_preserve()
        ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.9); ctx.stroke()
    ctx.new_path(); ctx.save(); ctx.translate(x, y); ctx.scale(1, sq); ctx.arc(0, 0, r * 0.62, 0, 6.283); ctx.restore()
    ctx.set_source_rgb(*cols[1]); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.9); ctx.stroke()
    for k in range(3):                         # inner cup
        a = k * 2.094 + 0.5
        ctx.new_path(); ctx.save(); ctx.translate(x + math.cos(a) * r * 0.2, y + math.sin(a) * r * 0.15)
        ctx.scale(1, sq); ctx.arc(0, 0, r * 0.38, a - 1.4, a + 1.4); ctx.restore()
        ctx.set_source_rgb(*cols[4]); ctx.set_line_width(1.6); ctx.stroke()
    ctx.new_path()
    for i in range(30):                        # spiral heart
        t = i / 29; a = t * 9; rr = r * 0.32 * (1 - t)
        ctx.line_to(x + math.cos(a) * rr, y + math.sin(a) * rr * sq)
    ctx.set_source_rgb(*cols[0]); ctx.set_line_width(1.0); ctx.stroke()


def draw_moonberry(cv, seed):
    """Moonberry: a round evergreen dome with clusters of pale moon-blue berries."""
    R = random.Random(seed)
    crown = bush(cv, seed, 120, 90, 70, 7, 48, leaf_size=(19, 13), spacing=9.0)
    cols = [hexc(c) for c in ('#1C2E4A', '#3E6E9E', '#8EC7E8', '#E6F7FF')]
    for x, y in crown_spots(crown, 16, R, sep=22):
        berry_cluster(cv.ctx['flowers'], x, y, R, cols)


def draw_emberleaf(cv, seed):
    """Emberleaf: an airy, upright shrub on red-brown stems (turns fiery in autumn)."""
    bush(cv, seed, 85, 60, 110, 8, 38, leaf_size=(17, 11), spacing=9.5, bark='dark', up=0.7, flat=0.85, trunk=9, trunk_r=4)


def draw_thornbloom(cv, seed):
    """Thornbloom: a low rambling rose mound covered in big crimson-pink blossoms."""
    R = random.Random(seed)
    crown = bush(cv, seed, 150, 100, 55, 8, 46, leaf_size=(18, 13), spacing=9.0, up=0.1, flat=0.7)
    cols = [hexc(c) for c in ('#4A0E22', '#8E1D45', '#C8325E', '#E8668A', '#FFB0C4')]
    for x, y in crown_spots(crown, 14, R, sep=30):
        rose(cv.ctx['flowers'], x, y, R.uniform(9, 13), cols, R)


def draw_boxball(cv, seed):
    """Clipped box ball: a neat round topiary for the courts."""
    bush(cv, seed, 72, 64, 66, 1, 34, leaf_size=(13, 9), spacing=6.5, up=0.4, flat=0.95, trunk=9, trunk_r=4)
    c = cv.ctx['stems']; c.save(); c.set_operator(cairo.OPERATOR_CLEAR); c.paint(); c.restore()   # clipped solid: no twigs show


# ------------------------------------------------------------------ fern and grass
def draw_fern(cv, seed):
    """Giant fern: arching fronds from a crown, with curled fiddleheads in the middle."""
    R = random.Random(seed); c = cv.ctx['leaves']
    n = R.randint(11, 14)
    fronds = []
    for k in range(n):
        az = k * 6.283 / n + R.uniform(-0.2, 0.2)
        fronds.append((math.sin(az), az))
    for _, az in sorted(fronds, key=lambda f: -f[0]):            # far fronds first
        L = R.uniform(150, 190); rise = R.uniform(0.75, 1.0)
        pts3 = []
        for i in range(25):
            t = i / 24
            r = L * t
            h = L * rise * (1.1 * t - 1.05 * t * t) + 6
            pts3.append((math.cos(az) * r, h, math.sin(az) * r * 0.8))
        q = [cv.P(x, h, d) for x, h, d in pts3]
        facing = -math.sin(az)                                   # toward the viewer
        for i in range(1, 24):
            t = i / 24
            dx, dy = q[i + 1][0] - q[i - 1][0], q[i + 1][1] - q[i - 1][1]
            ang = math.atan2(dy, dx)
            pl = 26 * (1 - t) ** 0.8 * (0.5 + 0.5 * math.sin(min(1, t * 4) * 1.57)) + 3
            for side in (-1, 1):
                a = ang + side * (1.25 - 0.4 * t)
                lx, ly = q[i][0] + math.cos(a) * pl * 0.5, q[i][1] + math.sin(a) * pl * 0.5
                b = 0.35 + 0.35 * (1 - t) * 0 + 0.25 * facing + 0.3 * (side * math.sin(ang) < 0) + R.gauss(0, 0.05)
                leaf(c, lx, ly, a, pl, max(3.0, pl * 0.32), gidx(b), vein=False)
        stem(c, [q[0], q[8], q[16], q[24]], 2.6, 1.0, G)
    for k in range(3):                                           # fiddleheads
        x = R.uniform(-14, 14); h = R.uniform(30, 55)
        stem(c, [cv.P(x, 4), cv.P(x * 1.2, h * 0.6), cv.P(x * 1.3, h)], 3.2, 2.6, G)
        X, Y = cv.P(x * 1.3, h)
        c.new_path()
        for i in range(40):
            t = i / 39; a = -1.5 + t * 9.0; rr = 9 * (1 - t) + 1.5
            c.line_to(X + 5 + math.cos(a) * rr, Y - 3 + math.sin(a) * rr)
        c.set_source_rgb(*G[0]); c.set_line_width(5.0); c.stroke_preserve()
        c.set_source_rgb(*G[5]); c.set_line_width(3.0); c.stroke()


def draw_wispgrass(cv, seed):
    """Wisp grass: a tall ornamental tuft with feathery cream plumes."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    blades = []
    for k in range(70):
        az = R.uniform(0, 6.283); lean = R.uniform(0.15, 0.9); L = R.uniform(90, 170)
        blades.append((math.sin(az), az, lean, L))
    plumes = []
    for _, az, lean, L in sorted(blades, key=lambda b: -b[0]):
        x0, d0 = math.cos(az) * R.uniform(0, 10), math.sin(az) * R.uniform(0, 8)
        tip = (x0 + math.cos(az) * L * lean, L * (1 - 0.45 * lean * lean), d0 + math.sin(az) * L * lean * 0.6)
        mid = (x0 + math.cos(az) * L * lean * 0.3, L * 0.62, d0)
        q = [cv.P(x0, 0, d0), cv.P(*mid), cv.P(*tip)]
        b = 0.3 + 0.4 * R.random() - 0.2 * math.sin(az)
        stem(c, q, 4.2, 0.6, [G[0], G[1], G[gidx(b) - 1], G[gidx(b)], G[min(6, gidx(b) + 1)]], steps=14)
        if R.random() < 0.14 and len(plumes) < 9:
            plumes.append(q)
    cols = [hexc(x) for x in ('#6E5A3A', '#B9A27A', '#E8DDB8', '#FFF8E2')]
    for q in plumes:
        X, Y = q[2]
        stem(f, [q[1], ((q[1][0] + X) / 2, Y - 25), (X, Y - 40)], 1.6, 1.2, [cols[0], cols[1], cols[1], cols[2], cols[2]], steps=10)
        for i in range(60):                                       # feathery head
            t = R.random(); px = X + R.gauss(0, 4) * (1 - t * 0.5); py = Y - 40 - t * 34
            ang = -1.57 + R.gauss(0, 0.6)
            f.new_path(); f.move_to(px, py); f.line_to(px + math.cos(ang) * 7, py + math.sin(ang) * 7)
            f.set_source_rgba(*cols[2 + (R.random() < 0.4)], 0.9); f.set_line_width(1.6); f.stroke()


# ------------------------------------------------------------------ flowers
def rosette(cv, R, n, L, W, spread=1.0):
    c = cv.ctx['leaves']
    ls = []
    for k in range(n):
        az = k * 6.283 / n + R.uniform(-0.3, 0.3)
        ls.append((math.sin(az), az))
    for s, az in sorted(ls, key=lambda l: -l[0]):
        ll = L * R.uniform(0.8, 1.1)
        x, h, d = math.cos(az) * ll * 0.5 * spread, ll * 0.18, math.sin(az) * ll * 0.5 * spread
        X, Y = cv.P(x, h, d); X0, Y0 = cv.P(0, 2, 0)
        ang = math.atan2(Y - Y0, X - X0)
        leaf(c, X, Y, ang, ll, W * R.uniform(0.85, 1.1), gidx(0.45 - 0.25 * s + R.gauss(0, 0.06)))


def bell(ctx, x, y, s, cols, tilt=0.0):
    """a hanging bell flower, mouth down."""
    ctx.save(); ctx.translate(x, y); ctx.rotate(tilt)
    ctx.new_path(); ctx.move_to(-s * 0.25, 0)
    ctx.curve_to(-s * 0.35, s * 0.6, -s * 0.75, s * 1.0, -s * 0.7, s * 1.25)
    ctx.curve_to(-s * 0.3, s * 1.1, s * 0.3, s * 1.1, s * 0.7, s * 1.25)
    ctx.curve_to(s * 0.75, s * 1.0, s * 0.35, s * 0.6, s * 0.25, 0)
    ctx.close_path()
    g = cairo.LinearGradient(-s * 0.7, 0, s * 0.7, 0)
    g.add_color_stop_rgb(0, *cols[1]); g.add_color_stop_rgb(0.45, *cols[3]); g.add_color_stop_rgb(1, *cols[2])
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(1.0); ctx.stroke()
    ctx.new_path(); ctx.save(); ctx.translate(0, s * 1.2); ctx.scale(s * 0.62, s * 0.16); ctx.arc(0, 0, 1, 0, 6.283); ctx.restore()
    ctx.set_source_rgb(*cols[0]); ctx.fill()
    for k in (-1, 0, 1):                       # lighter scalloped rim
        ctx.new_path(); ctx.arc(k * s * 0.42, s * 1.22, s * 0.2, 0, 3.14)
        ctx.set_source_rgb(*cols[4]); ctx.set_line_width(1.2); ctx.stroke()
    ctx.restore()


def draw_starbell(cv, seed):
    """Starbell: tall stems hung with violet-blue bells, over a rosette of broad leaves."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    rosette(cv, R, 9, 60, 22)
    cols = [hexc(x) for x in ('#1E1A4A', '#3B3F9E', '#5A63D6', '#8C9BFF', '#D9DEFF')]
    stems = []
    for k in range(R.randint(3, 4)):
        x = R.uniform(-22, 22); d = R.uniform(-10, 10); h = R.uniform(170, 240); lean = R.uniform(-18, 18)
        q = stem(c, [cv.P(x, 4, d), cv.P(x + lean * 0.3, h * 0.5, d), cv.P(x + lean, h, d)], 4.0, 2.0, G)
        stems.append((d, q, h))
    for d, q, h in sorted(stems, key=lambda s: -s[0]):
        for i in range(9, 24, 2):
            X, Y = q[i]
            side = 1 if i % 4 == 1 else -1
            sz = 11 * (1 - (i - 9) / 22) + 5
            f.new_path(); f.move_to(X, Y); f.line_to(X + side * sz * 0.5, Y + 2)
            f.set_source_rgb(*G[2]); f.set_line_width(1.4); f.stroke()
            bell(f, X + side * sz * 0.55, Y + 2, sz, cols, tilt=-side * 0.25)
        X, Y = q[24]                            # buds at the tip
        for k in range(3):
            f.new_path(); f.arc(X + R.uniform(-3, 3), Y - k * 6, 3.2, 0, 6.283)
            f.set_source_rgb(*cols[2]); f.fill_preserve(); f.set_source_rgb(*cols[0]); f.set_line_width(0.8); f.stroke()


def lantern(ctx, x, y, s, cols):
    ctx.save(); ctx.translate(x, y)
    ctx.new_path(); ctx.move_to(0, 0)
    ctx.curve_to(-s * 0.9, s * 0.25, -s * 0.85, s * 1.25, 0, s * 1.6)
    ctx.curve_to(s * 0.85, s * 1.25, s * 0.9, s * 0.25, 0, 0)
    ctx.close_path()
    g = cairo.RadialGradient(-s * 0.15, s * 0.7, s * 0.1, 0, s * 0.8, s * 0.95)
    g.add_color_stop_rgb(0, *cols[4]); g.add_color_stop_rgb(0.5, *cols[3]); g.add_color_stop_rgb(1, *cols[1])
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(1.0); ctx.stroke()
    for k in (-0.5, 0, 0.5):                   # papery ribs
        ctx.new_path(); ctx.move_to(0, 0); ctx.curve_to(k * s * 1.1, s * 0.5, k * s * 1.0, s * 1.2, 0, s * 1.6)
        ctx.set_source_rgba(*cols[1], 0.8); ctx.set_line_width(1.0); ctx.stroke()
    ctx.new_path(); ctx.move_to(-s * 0.3, 0); ctx.line_to(0, -s * 0.25); ctx.line_to(s * 0.3, 0); ctx.close_path()
    ctx.set_source_rgb(*G[3]); ctx.fill()
    ctx.restore()


def draw_lanternbloom(cv, seed):
    """Lanternbloom: arching stems hung with papery orange lanterns."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    cols = [hexc(x) for x in ('#5A1E08', '#B8461A', '#E8782A', '#FFB050', '#FFE6A0')]
    items = []
    for k in range(R.randint(6, 8)):
        az = k * 6.283 / 7 + R.uniform(-0.4, 0.4); L = R.uniform(110, 160)
        p0 = cv.P(0, 4); p1 = cv.P(math.cos(az) * L * 0.25, L * 0.95, math.sin(az) * 20)
        p2 = cv.P(math.cos(az) * L * 0.75, L * 0.75, math.sin(az) * 40)
        items.append((math.sin(az), [p0, p1, p2], az))
    for s, q, az in sorted(items, key=lambda i: -i[0]):
        qq = stem(c, q, 3.6, 1.6, G)
        for i in range(4, 22, 3):              # leaves along the stem
            X, Y = qq[i]; dx, dy = qq[i + 1][0] - qq[i - 1][0], qq[i + 1][1] - qq[i - 1][1]
            a = math.atan2(dy, dx) + (0.9 if i % 2 else -0.9)
            leaf(c, X + math.cos(a) * 9, Y + math.sin(a) * 9, a, 22, 10, gidx(0.5 - 0.2 * s + R.gauss(0, 0.06)))
        for i in (10, 16, 22):
            X, Y = qq[min(i, 24)]
            f.new_path(); f.move_to(X, Y); f.line_to(X + 2, Y + 6); f.set_source_rgb(*G[2]); f.set_line_width(1.4); f.stroke()
            lantern(f, X + 2, Y + 6, R.uniform(11, 14), cols)


def daisy(ctx, x, y, r, R, cols, center):
    sq = 0.72
    n = 13
    for k in range(n):
        a = k * 6.283 / n + R.uniform(-0.08, 0.08)
        px, py = x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55 * sq
        ctx.new_path(); ctx.save(); ctx.translate(px, py); ctx.rotate(math.atan2(math.sin(a) * sq, math.cos(a)))
        ctx.scale(r * 0.55, r * 0.17); ctx.arc(0, 0, 1, 0, 6.283); ctx.restore()
        ctx.set_source_rgb(*cols[2 if math.sin(a) < 0 else 3]); ctx.fill_preserve()
        ctx.set_source_rgba(*cols[0], 0.9); ctx.set_line_width(0.8); ctx.stroke()
    ctx.new_path(); ctx.save(); ctx.translate(x, y); ctx.scale(r * 0.3, r * 0.3 * sq); ctx.arc(0, 0, 1, 0, 6.283); ctx.restore()
    g = cairo.RadialGradient(x - r * 0.08, y - r * 0.08, 0, x, y, r * 0.3)
    g.add_color_stop_rgb(0, *center[2]); g.add_color_stop_rgb(1, *center[1])
    ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*center[0]); ctx.set_line_width(0.9); ctx.stroke()


def draw_sunpetal(cv, seed):
    """Sunpetal daisies: a low cushion of leaves starred with white-and-gold daisies."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    for k in range(70):                         # cushion of small leaves
        az = R.uniform(0, 6.283); rr = R.uniform(0, 1) ** 0.6 * 95
        x, d = math.cos(az) * rr, math.sin(az) * rr * 0.7
        X, Y = cv.P(x, R.uniform(4, 22) * (1 - rr / 140), d)
        leaf(c, X, Y, R.uniform(0, 6.28), R.uniform(14, 20), R.uniform(6, 8), gidx(0.4 + R.gauss(0, 0.12) - 0.15 * math.sin(az)))
    cols = [hexc(x) for x in ('#6A6470', '#C9C3D0', '#F2EEF6', '#FFFFFF')]
    center = [hexc(x) for x in ('#7A4A08', '#E0A21E', '#FFE27A')]
    pts = []
    for k in range(17):
        az = R.uniform(0, 6.283); rr = R.uniform(0, 1) ** 0.7 * 85
        pts.append((math.sin(az) * rr, math.cos(az) * rr, R.uniform(18, 36)))
    for d, x, h in sorted(pts, key=lambda p: -p[0]):
        q = stem(c, [cv.P(x, 4, d), cv.P(x, h * 0.6, d), cv.P(x + R.uniform(-4, 4), h, d)], 2.2, 1.6, G, steps=8)
        daisy(f, q[-1][0], q[-1][1], R.uniform(13, 17), R, cols, center)


def lily(ctx, x, y, s, R, cols, ang):
    """a trumpet lily facing out and up: six pointed, recurved petals and stamens."""
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang)
    for k in range(6):
        a = -1.57 + (k - 2.5) * 0.42
        ctx.save(); ctx.rotate(a + 1.57)
        ctx.new_path(); ctx.move_to(0, 0)
        ctx.curve_to(-s * 0.32, -s * 0.5, -s * 0.28, -s * 1.0, 0, -s * 1.35)
        ctx.curve_to(s * 0.28, -s * 1.0, s * 0.32, -s * 0.5, 0, 0)
        g = cairo.LinearGradient(0, 0, 0, -s * 1.35)
        g.add_color_stop_rgb(0, *cols[1]); g.add_color_stop_rgb(0.5, *cols[3]); g.add_color_stop_rgb(1, *cols[4])
        ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.9); ctx.stroke()
        ctx.new_path(); ctx.move_to(0, -s * 0.15); ctx.line_to(0, -s * 1.1)
        ctx.set_source_rgba(*cols[2], 0.8); ctx.set_line_width(1.0); ctx.stroke()
        ctx.restore()
    for k in range(5):
        a = -1.57 + (k - 2) * 0.25
        ex, ey = math.cos(a) * s * 0.9, math.sin(a) * s * 0.9
        ctx.new_path(); ctx.move_to(0, 0); ctx.line_to(ex, ey); ctx.set_source_rgb(*hexc('#C8B27A')); ctx.set_line_width(0.9); ctx.stroke()
        ctx.new_path(); ctx.arc(ex, ey, 1.8, 0, 6.283); ctx.set_source_rgb(*hexc('#B8641A')); ctx.fill()
    ctx.restore()


def draw_skylily(cv, seed):
    """Sky lilies: tall stems with pale sky-blue trumpet lilies."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    cols = [hexc(x) for x in ('#24405E', '#6C9CCB', '#9CC6EC', '#CFE7FF', '#FFFFFF')]
    stems = []
    for k in range(3):
        x = R.uniform(-26, 26); d = R.uniform(-12, 12); h = R.uniform(150, 215); lean = R.uniform(-20, 20)
        stems.append((d, x, h, lean))
    for d, x, h, lean in sorted(stems, key=lambda s: -s[0]):
        q = stem(c, [cv.P(x, 4, d), cv.P(x + lean * 0.2, h * 0.5, d), cv.P(x + lean, h, d)], 4.4, 2.6, G)
        for i in range(2, 20, 3):              # narrow leaves up the stem
            X, Y = q[i]; side = 1 if i % 2 else -1
            leaf(c, X + side * 12, Y - 6, -1.57 + side * 0.9, 34 * (1 - i / 30), 7, gidx(0.45 + R.gauss(0, 0.08)))
        for j, i in enumerate((24, 19)):
            X, Y = q[i]
            if j == 1 and R.random() < 0.4:
                continue
            side = -1 if j else 1
            lily(f, X + side * 6, Y + 4, R.uniform(17, 21), R, cols, side * 0.55)


def poppy(ctx, x, y, r, R):
    cols = [hexc(c) for c in ('#4A0A08', '#A8161A', '#D8302A', '#F2604A')]
    for k in range(4):
        a = k * 1.5708 + 0.4
        ctx.new_path(); ctx.save(); ctx.translate(x + math.cos(a) * r * 0.35, y + math.sin(a) * r * 0.25)
        ctx.scale(1, 0.8); ctx.arc(0, 0, r * 0.6, 0, 6.283); ctx.restore()
        ctx.set_source_rgb(*cols[2 + (k % 2)]); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.9); ctx.stroke()
    ctx.new_path(); ctx.arc(x, y, r * 0.22, 0, 6.283); ctx.set_source_rgb(*hexc('#1A1410')); ctx.fill()


def cornflower(ctx, x, y, r, R):
    cols = [hexc(c) for c in ('#10204A', '#2A56B8', '#4C86F0', '#8FB8FF')]
    for k in range(11):
        a = k * 6.283 / 11
        ctx.new_path(); ctx.move_to(x, y)
        ctx.line_to(x + math.cos(a - 0.18) * r, y + math.sin(a - 0.18) * r * 0.75)
        ctx.line_to(x + math.cos(a) * r * 1.15, y + math.sin(a) * r * 0.85)
        ctx.line_to(x + math.cos(a + 0.18) * r, y + math.sin(a + 0.18) * r * 0.75)
        ctx.close_path(); ctx.set_source_rgb(*cols[2 + (k % 2)]); ctx.fill_preserve()
        ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.8); ctx.stroke()
    ctx.new_path(); ctx.arc(x, y, r * 0.25, 0, 6.283); ctx.set_source_rgb(*cols[1]); ctx.fill()


def buttercup(ctx, x, y, r, R):
    cols = [hexc(c) for c in ('#6A4A04', '#D8A010', '#FFD23A', '#FFF09A')]
    for k in range(5):
        a = k * 1.2566 - 1.57
        ctx.new_path(); ctx.arc(x + math.cos(a) * r * 0.45, y + math.sin(a) * r * 0.35, r * 0.5, 0, 6.283)
        ctx.set_source_rgb(*cols[2 if k else 3]); ctx.fill_preserve(); ctx.set_source_rgb(*cols[0]); ctx.set_line_width(0.8); ctx.stroke()
    ctx.new_path(); ctx.arc(x, y, r * 0.22, 0, 6.283); ctx.set_source_rgb(*cols[1]); ctx.fill()


def draw_wildtuft(cv, seed):
    """Wildflower tuft: meadow grass with poppies, cornflowers and buttercups."""
    R = random.Random(seed); c = cv.ctx['leaves']; f = cv.ctx['flowers']
    blades = [(math.sin(az), az) for az in (R.uniform(0, 6.283) for _ in range(46))]
    heads = []
    for s, az in sorted(blades, key=lambda b: -b[0]):
        L = R.uniform(40, 80); lean = R.uniform(0.1, 0.6); x0 = R.uniform(-30, 30); d0 = R.uniform(-14, 14)
        q = [cv.P(x0, 0, d0), cv.P(x0 + math.cos(az) * L * lean * 0.3, L * 0.6, d0), cv.P(x0 + math.cos(az) * L * lean, L * (1 - 0.3 * lean), d0)]
        b = 0.35 + 0.35 * R.random() - 0.2 * s
        stem(c, q, 3.6, 0.6, [G[0], G[1], G[gidx(b) - 1], G[gidx(b)], G[min(6, gidx(b) + 1)]], steps=10)
    for k in range(11):
        x = R.uniform(-40, 40); d = R.uniform(-16, 16); h = R.uniform(45, 90)
        heads.append((d, x, h, R.choice(['poppy', 'poppy', 'corn', 'corn', 'butter', 'butter', 'butter'])))
    for d, x, h, kd in sorted(heads, key=lambda p: -p[0]):
        q = stem(c, [cv.P(x, 3, d), cv.P(x + R.uniform(-6, 6), h * 0.6, d), cv.P(x + R.uniform(-8, 8), h, d)], 2.0, 1.4, G, steps=8)
        X, Y = q[-1]
        {'poppy': poppy, 'corn': cornflower, 'butter': buttercup}[kd](f, X, Y, R.uniform(9, 12) if kd == 'poppy' else R.uniform(7, 9), R)


def mushroom(cv, x, d, h, r, R, cols):
    f = cv.ctx['flowers']
    X0, Y0 = cv.P(x, 0, d); X1, Y1 = cv.P(x + R.uniform(-3, 3), h, d)
    sw = r * 0.32
    f.new_path(); f.move_to(X0 - sw, Y0); f.curve_to(X0 - sw * 1.1, (Y0 + Y1) / 2, X1 - sw * 0.8, Y1, X1 - sw * 0.8, Y1)
    f.line_to(X1 + sw * 0.8, Y1); f.curve_to(X1 + sw * 0.8, Y1, X0 + sw * 1.1, (Y0 + Y1) / 2, X0 + sw, Y0); f.close_path()
    g = cairo.LinearGradient(X0 - sw, 0, X0 + sw, 0)
    g.add_color_stop_rgb(0, *hexc('#B8A78A')); g.add_color_stop_rgb(0.45, *hexc('#FFF4DC')); g.add_color_stop_rgb(1, *hexc('#D8C8A8'))
    f.set_source(g); f.fill_preserve(); f.set_source_rgb(*hexc('#4A3A2A')); f.set_line_width(1.0); f.stroke()
    # cap underside (gills) then dome
    f.new_path(); f.save(); f.translate(X1, Y1); f.scale(r, r * 0.3); f.arc(0, 0, 1, 0, 6.283); f.restore()
    f.set_source_rgb(*cols[0]); f.fill()
    f.new_path(); f.save(); f.translate(X1, Y1 - r * 0.05); f.scale(r, r * 0.8); f.arc(0, 0, 1, math.pi, 2 * math.pi); f.restore()
    f.save(); f.translate(X1, Y1); f.scale(r, r * 0.3); f.arc(0, 0, 1, 0, math.pi); f.restore()
    g = cairo.RadialGradient(X1 - r * 0.3, Y1 - r * 0.55, r * 0.05, X1, Y1 - r * 0.2, r * 1.1)
    g.add_color_stop_rgb(0, *cols[3]); g.add_color_stop_rgb(0.5, *cols[2]); g.add_color_stop_rgb(1, *cols[1])
    f.set_source(g); f.fill_preserve(); f.set_source_rgb(*cols[0]); f.set_line_width(1.1); f.stroke()
    for k in range(int(r / 2.2)):              # spots
        a = R.uniform(math.pi * 1.1, math.pi * 1.9); rr = R.uniform(0.25, 0.8)
        sx, sy = X1 + math.cos(a) * r * rr, Y1 - r * 0.05 + math.sin(a) * r * 0.8 * rr
        f.new_path(); f.save(); f.translate(sx, sy); f.scale(1, 0.7); f.arc(0, 0, R.uniform(1.6, 3.2), 0, 6.283); f.restore()
        f.set_source_rgb(*hexc('#FFF4E0')); f.fill()


def draw_glowcaps(cv, seed):
    """Glowcaps: a fairy cluster of spotted mushrooms in moss."""
    R = random.Random(seed); c = cv.ctx['leaves']
    for k in range(40):                         # moss and clover at the foot
        az = R.uniform(0, 6.283); rr = R.uniform(0, 1) ** 0.5 * 60
        X, Y = cv.P(math.cos(az) * rr, R.uniform(2, 8), math.sin(az) * rr * 0.7)
        leaf(c, X, Y, R.uniform(0, 6.28), R.uniform(9, 13), R.uniform(6, 8), gidx(0.35 + R.gauss(0, 0.12)), vein=False)
    red = [hexc(x) for x in ('#3A0A0C', '#8E1A1E', '#C8322E', '#F06A50')]
    teal = [hexc(x) for x in ('#0C2E34', '#1E6A72', '#36A6A8', '#8EE6DC')]
    ms = [(R.uniform(-10, 10), R.uniform(-8, 0), R.uniform(40, 52), R.uniform(22, 26), red),
          (R.uniform(-48, -30), R.uniform(-4, 8), R.uniform(24, 32), R.uniform(14, 17), red),
          (R.uniform(28, 44), R.uniform(-6, 6), R.uniform(30, 38), R.uniform(16, 19), teal),
          (R.uniform(-30, -16), R.uniform(10, 18), R.uniform(14, 20), R.uniform(9, 11), teal),
          (R.uniform(14, 26), R.uniform(12, 20), R.uniform(12, 16), R.uniform(8, 10), red)]
    for x, d, h, r, cols in sorted(ms, key=lambda m: -m[1]):
        mushroom(cv, x, d, h, r, R, cols)


PLANTS = {
    'moonberry': (draw_moonberry, [3, 17, 29]),
    'emberleaf': (draw_emberleaf, [5, 23]),
    'thornbloom': (draw_thornbloom, [7, 31]),
    'boxball': (draw_boxball, [2]),
    'fern': (draw_fern, [4, 19]),
    'wispgrass': (draw_wispgrass, [6]),
    'starbell': (draw_starbell, [8, 21]),
    'lanternbloom': (draw_lanternbloom, [9]),
    'sunpetal': (draw_sunpetal, [10, 27]),
    'skylily': (draw_skylily, [11]),
    'wildtuft': (draw_wildtuft, [12, 33]),
    'glowcaps': (draw_glowcaps, [13]),
}

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(PLANTS)
    for nm in names:
        fn, seeds = PLANTS[nm]
        for v, sd in enumerate(seeds[:int(os.environ.get('NVAR', '1'))]):
            cv = Canvas()
            fn(cv, sd)
            print(nm, v + 1, cv.save('%s_%d' % (nm, v + 1), out))
