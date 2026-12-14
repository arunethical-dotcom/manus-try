"""Fantasy tree painter for Keep Layout.

Draws one tree as two layers on a transparent canvas:
  <name>_branches.png  the full bare tree (trunk, limbs, twigs, roots)
  <name>_crown.png     the leaves only, summer green, 6 brightness steps

View is the game's 3/4 view in HD px: 30 px per m across and up,
20 px per m of ground depth.  Light is neutral (from above and the
front, no left/right sun), no cast shadows.

Tree space: x right, d away from the viewer, h up.  Screen:
  sx = cx + x,   sy = by - h - (2/3) d
"""
import math, random, json, sys, os
import numpy as np
import cairocffi as cairo

SQ = 2.0 / 3.0
TH = math.asin(SQ)                       # camera elevation
VIEW = np.array([0.0, -math.cos(TH), math.sin(TH)])   # toward camera
LIGHT = np.array([0.0, -0.35, 0.94]); LIGHT /= np.linalg.norm(LIGHT)

def hexc(s):
    s = s.lstrip('#'); return tuple(int(s[i:i+2], 16) / 255 for i in (0, 2, 4))

# leaf greens, dark to light (crown is recoloured by these steps per season)
GREENS = [hexc(c) for c in ('#16301A', '#234A22', '#2F5A22', '#4C7A2E', '#6E9A3A', '#9DBE55', '#C9DB7A')]

BARK = {
    'brown': [hexc(c) for c in ('#24150D', '#3A2416', '#4A2E1E', '#6B4630', '#8E6542', '#B08A62')],
    'silver': [hexc(c) for c in ('#26262B', '#3E3E44', '#5E5D62', '#85827D', '#ABA69C', '#D2CCBF')],
    'dark': [hexc(c) for c in ('#1E1410', '#30211A', '#432F24', '#5C4234', '#7A5A45', '#9A7A60')],
}
MOSS = [hexc(c) for c in ('#2C4A1E', '#45692A', '#6A8C38', '#93B04C')]

def ramp(cols, t):
    t = min(max(t, 0.0), 0.9999) * (len(cols) - 1)
    i = int(t); f = t - i
    a, b = cols[i], cols[i + 1]
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))

def norm(v):
    n = np.linalg.norm(v); return v / n if n > 1e-9 else v

def rot(v, axis, ang):
    axis = norm(axis); c, s = math.cos(ang), math.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1 - c)

def perp_any(v):
    a = np.array([1.0, 0, 0]) if abs(v[0]) < 0.9 else np.array([0, 1.0, 0])
    return norm(np.cross(v, a))

# ---------------------------------------------------------------- skeleton
class Branch:
    def __init__(s, pts, rad, level):
        s.pts, s.rad, s.level = pts, rad, level
        s.children = []; s.root = False

class Tree:
    def __init__(s, P, seed):
        s.P = P; s.R = random.Random(seed); s.branches = []; s.tips = []

    def grow(s, p, d, length, r0, level, gnarl, twist_phase=0.0):
        P, R = s.P, s.R
        seg = P.get('seg', 10.0)
        n = max(3, int(length / seg))
        pts = [p.copy()]; rad = [r0]
        r_end = r0 * P['taper'][min(level, len(P['taper']) - 1)]
        d = norm(d)
        for i in range(1, n + 1):
            t = i / n
            # gnarl: random bend, plus a slow S-curve on the trunk
            d = d + np.array([R.gauss(0, gnarl), R.gauss(0, gnarl), R.gauss(0, gnarl * 0.5)])
            if level == 0 and P.get('s_curve'):
                a = P['s_curve']
                d = d + np.array([a * math.cos(t * math.pi * 1.6 + twist_phase), 0.3 * a * math.sin(t * 5 + twist_phase), 0])
            up = P['tropism'][min(level, len(P['tropism']) - 1)]
            d = d + np.array([0, 0, up])
            if P.get('droop') and level >= P['droop'][0]:
                d = d + np.array([0, 0, -P['droop'][1] * t])
            if level < P.get('no_dive', 3) and d[2] < -0.05 * level:
                d[2] = -0.05 * level
            d = norm(d)
            p = p + d * (length / n)
            pts.append(p.copy())
            rad.append(r0 + (r_end - r0) * (t ** P.get('taper_pow', 0.8)))
        b = Branch(pts, rad, level); s.branches.append(b)
        maxl = P['levels']
        if level >= maxl:
            s.tips.append((pts[-1], d, level)); return b
        # side shoots along the branch
        ns = P['side'][min(level, len(P['side']) - 1)]
        for k in range(ns):
            i = R.randint(int(n * 0.45), n - 1)
            az = R.uniform(0, 2 * math.pi)
            ax = rot(perp_any(d), d, az)
            cd = rot(d, ax, math.radians(R.uniform(*P['side_ang'])))
            c = s.grow(pts[i], cd, length * R.uniform(*P['side_len']), rad[i] * R.uniform(0.45, 0.6),
                       level + 1, gnarl * P['gnarl_decay'])
            b.children.append(c)
        # fork at the end
        k = R.choice(P['fork'][min(level, len(P['fork']) - 1)])
        az0 = R.uniform(0, 2 * math.pi)
        for j in range(k):
            az = az0 + 2 * math.pi * j / k + R.uniform(-0.4, 0.4)
            ax = rot(perp_any(d), d, az)
            ang = math.radians(R.uniform(*P['fork_ang'][min(level, len(P['fork_ang']) - 1)]))
            cd = rot(d, ax, ang)
            if P.get('spread') and level < 2:
                horiz = norm(np.array([cd[0], cd[1], 0]) + 1e-6)
                cd = norm(cd + horiz * P['spread'])
            c = s.grow(pts[-1], cd, length * R.uniform(*P['len_ratio']), r_end / math.sqrt(k) * 1.12,
                       level + 1, gnarl * P['gnarl_decay'])
            b.children.append(c)
        return b

    def roots(s, r_trunk):
        """buttress roots: they leave the trunk high, spread over the ground and sink at the tip."""
        P, R = s.P, s.R
        n = P.get('roots', 0)
        az0 = R.uniform(0, 2 * math.pi)
        for j in range(n):
            az = az0 + 2 * math.pi * j / n + R.uniform(-0.25, 0.25)
            out = np.array([math.cos(az), math.sin(az), 0.0]); side = np.array([-out[1], out[0], 0.0])
            front = -math.sin(az)                              # > 0: toward the viewer
            L = r_trunk * R.uniform(*P['root_len']) * (1.0 - 0.4 * max(0.0, front))   # front roots look shorter from above
            r0 = r_trunk * R.uniform(0.55, 0.72)
            curl = R.uniform(-0.3, 0.3)
            m = 14; pts = []; rad = []
            for i in range(m + 1):
                t = i / m
                p = out * (r_trunk * 0.55 + L * t) + side * curl * L * t * t
                p = p + np.array([R.gauss(0, 0.8), R.gauss(0, 0.8), 0])
                h = r_trunk * 1.25 * (1 - t) ** 2.0 + r0 * 0.45 * (1 - t) ** 0.7
                if t > 0.8:
                    h -= (t - 0.8) / 0.2 * r0 * 0.3                # the tip dives under the soil
                pts.append(np.array([p[0], p[1], h])); rad.append(r0 * (0.28 + 0.72 * (1 - t) ** 1.1))
            b = Branch(pts, rad, 0); b.root = True; s.branches.append(b)
            if R.random() < 0.4:                               # a smaller root forking off
                k = R.randint(5, 8); ang = R.choice([-1, 1]) * R.uniform(0.5, 0.9)
                d2 = out * math.cos(ang) + side * math.sin(ang); L2 = L * R.uniform(0.35, 0.55)
                q0 = pts[k]; pts2 = []; rad2 = []
                for i in range(9):
                    t = i / 8
                    q = q0 + d2 * L2 * t
                    pts2.append(np.array([q[0], q[1], max(-1.5, q0[2] * (1 - t) ** 2 - (t > 0.8) * 1.5)])); rad2.append(rad[k] * 0.55 * (1 - t) ** 0.9 + 0.6)
                b2 = Branch(pts2, rad2, 1); b2.root = True; s.branches.append(b2)
        s.root_r = r_trunk

# ---------------------------------------------------------------- drawing
class Painter:
    def __init__(s, W, H, cx, by):
        s.W, s.H, s.cx, s.by = W, H, cx, by
    def proj(s, p):
        return (s.cx + p[0], s.by - p[2] - SQ * p[1])
    def depth(s, p):    # larger = farther from camera
        return p[1] * math.cos(TH) - p[2] * math.sin(TH)

def shade_tube(t3, lightw=0.75, amb=0.28):
    """brightness across a tube, a from -90..90 deg; returns list of (pos, b)."""
    n0 = norm(VIEW - np.dot(VIEW, t3) * t3)
    sd = norm(np.cross(t3, n0))
    out = []
    for a in np.linspace(-math.pi / 2, math.pi / 2, 9):
        n = math.cos(a) * n0 + math.sin(a) * sd
        b = amb + lightw * max(0.0, float(np.dot(n, LIGHT))) * (0.55 + 0.45 * math.cos(a))
        out.append(((math.sin(a) + 1) / 2, b))
    return out, sd

def draw_branches(tree, pnt, bark, out_png, moss=0.0, seed=0):
    R = random.Random(seed + 7)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pnt.W, pnt.H)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    OUT = bark[0]
    blist0 = sorted(tree.branches, key=lambda b: -pnt.depth(sum(b.pts) / len(b.pts)))
    # pass 1: outlines (skip the first segment of a child so forks stay clean)
    def seg_poly(b, i, grow):
        p0, p1 = pnt.proj(b.pts[i]), pnt.proj(b.pts[i + 1])
        r0, r1 = b.rad[i] + grow, b.rad[i + 1] + grow
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1e-6
        px, py = -dy / L, dx / L
        return p0, p1, r0, r1, px, py
    def path_seg(b, i, grow):
        return seg_poly(b, i, grow)
    def fill_seg(b, i, grow, src):
        p0, p1, r0, r1, px, py = seg_poly(b, i, grow)
        if isinstance(src, tuple): ctx.set_source_rgb(*src)
        else: ctx.set_source(src)
        ctx.new_path()
        ctx.move_to(p0[0] + px * r0, p0[1] + py * r0); ctx.line_to(p1[0] + px * r1, p1[1] + py * r1)
        ctx.line_to(p1[0] - px * r1, p1[1] - py * r1); ctx.line_to(p0[0] - px * r0, p0[1] - py * r0)
        ctx.close_path(); ctx.fill()
        ctx.new_path(); ctx.arc(p1[0], p1[1], r1, 0, 2 * math.pi); ctx.fill()
        if i == 0 and (b.root or b.level > 0):        # the trunk's foot stays flat: the roots make the flare
            ctx.new_path(); ctx.arc(p0[0], p0[1], r0, 0, 2 * math.pi); ctx.fill()
    for b in blist0:
        for i in range(len(b.pts) - 1):
            if i == 0 and b.level > 0 and not b.root: continue
            fill_seg(b, i, min(1.1, 0.35 + 0.3 * b.rad[i + 1]), tuple(OUT))
        for i in range(len(b.pts) - 1):
            p0, p1, r0, r1, px, py = path_seg(b, i, 0)
            t3 = norm(b.pts[i + 1] - b.pts[i])
            stops, sd = shade_tube(t3)
            sp = pnt.proj(sd); o = pnt.proj(np.zeros(3))
            sx, sy = sp[0] - o[0], sp[1] - o[1]
            sgn = 1 if (sx * px + sy * py) >= 0 else -1
            cxm, cym = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2; r = (r0 + r1) / 2 + 0.5
            g = cairo.LinearGradient(cxm - sgn * px * r, cym - sgn * py * r, cxm + sgn * px * r, cym + sgn * py * r)
            for pos, br in stops:
                g.add_color_stop_rgb(pos, *ramp(bark[1:], br))
            fill_seg(b, i, 0, g)
    # pass 2: bark grooves and highlights, per branch, farthest first
    blist = sorted(tree.branches, key=lambda b: -pnt.depth(b.pts[len(b.pts) // 2]))
    for b in blist:
        if max(b.rad) < 3.2 or len(b.pts) < 2: continue
        sc = [pnt.proj(p) for p in b.pts]
        nstr = max(2, int(b.rad[0] / 2.6))
        for k in range(nstr):
            o = -0.82 + 1.64 * (k + R.random() * 0.6) / nstr
            ph = R.uniform(0, 6.28); wob = R.uniform(0.03, 0.09)
            pts = []
            for i in range(len(sc)):
                if b.rad[i] < 2.5: break
                if i < len(sc) - 1: dx, dy = sc[i + 1][0] - sc[i][0], sc[i + 1][1] - sc[i][1]
                L = math.hypot(dx, dy) or 1
                px, py = -dy / L, dx / L
                oo = o + wob * math.sin(i * 1.3 + ph)
                pts.append((sc[i][0] + px * oo * b.rad[i], sc[i][1] + py * oo * b.rad[i]))
            if len(pts) < 2: continue
            ctx.new_path(); ctx.move_to(*pts[0])
            for q in pts[1:]: ctx.line_to(*q)
            edge = abs(o)
            ctx.set_source_rgba(*bark[1], 0.55 + 0.3 * edge); ctx.set_line_width(1.1 + 0.5 * (b.rad[0] > 12)); ctx.stroke()
            if edge < 0.55 and R.random() < 0.6:
                ctx.new_path(); ctx.move_to(pts[0][0] + 1.2, pts[0][1])
                for q in pts[1:]: ctx.line_to(q[0] + 1.2, q[1])
                ctx.set_source_rgba(*bark[5], 0.22); ctx.set_line_width(0.9); ctx.stroke()
        # knots on big limbs
        if b.rad[0] > 10 and not b.root and len(sc) >= 3:
            for _ in range(R.randint(0, 2)):
                i = R.randint(1, max(1, len(sc) - 2)); rr = b.rad[i] * 0.28
                ctx.new_path(); ctx.save(); ctx.translate(*sc[i]); ctx.scale(1, 1.5)
                ctx.arc(R.uniform(-0.3, 0.3) * b.rad[i], 0, rr, 0, 6.283); ctx.restore()
                ctx.set_source_rgba(*bark[0], 0.8); ctx.set_line_width(1.4); ctx.stroke_preserve()
                ctx.set_source_rgba(*bark[2], 0.9); ctx.fill()
        # moss on the top side of roots and the lower trunk
        if moss > 0 and (b.root or (b.level == 0)):
            for i in range(len(sc)):
                h = b.pts[i][2]
                if not b.root and h > 120: break
                for _ in range(int(moss * b.rad[i] * 0.3)):
                    ox = R.uniform(-0.8, 0.8) * b.rad[i]
                    oy = -b.rad[i] * R.uniform(0.25, 0.9) if b.root else R.uniform(-1, 1) * 6
                    if not b.root and abs(ox) > 0.7 * b.rad[i]: continue
                    c = MOSS[R.randint(0, 3)]
                    ctx.new_path(); ctx.arc(sc[i][0] + ox, sc[i][1] + oy, R.uniform(1.0, 2.3), 0, 6.283)
                    ctx.set_source_rgba(*c, 0.9); ctx.fill()
    surf.flush(); surf.write_to_png(out_png)

GRASS = [hexc(c) for c in ('#3A5A22', '#5F7F40', '#78994F', '#87A85A', '#9CBC68', '#B4D07A')]
LITTER = [hexc(c) for c in ('#6B4A2A', '#8A6A34', '#9A7A3A', '#6E7A34')]
PEBBLE = [hexc(c) for c in ('#5A5650', '#8A857C', '#B5AFA4')]

def tuft(ctx, x, y, R, size=1.0):
    """a small clump of grass blades rooted at (x, y)."""
    blades = [(R.uniform(-6, 6) * size, R.uniform(-1.4, 1.4)) for _ in range(R.randint(7, 11))]
    for bx, lean in sorted(blades, key=lambda b: abs(b[0])):
        Lb = R.uniform(9, 17) * size * (1 - abs(bx) / (14 * size))
        tx, ty = x + bx + lean * Lb * 0.5, y - Lb
        for w, col in ((3.2 * size, GRASS[0]), (1.8 * size, GRASS[R.randint(2, 5)])):
            ctx.new_path(); ctx.move_to(x + bx * 0.4, y + 1); ctx.curve_to(x + bx * 0.7, y - Lb * 0.5, tx - lean, ty + Lb * 0.2, tx, ty)
            ctx.set_source_rgb(*col); ctx.set_line_width(w); ctx.stroke()

def draw_ground(tree, pnt, png, seed=0):
    """where the tree meets the ground: grass over the root tips and between the roots, moss pillows,
    a few fallen leaves and pebbles. Front half only, so nothing sits on top of the trunk."""
    R = random.Random(seed + 101)
    surf = cairo.ImageSurface.create_from_png(png); ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    rr = getattr(tree, 'root_r', 20.0)
    spots = []
    for b in tree.branches:
        if not b.root:
            continue
        tip = b.pts[-1]
        if tip[1] < rr * 0.6 and b.level == 0 and R.random() < 0.7:   # tips on the sides and in front
            o = (tip - b.pts[-3]); o = o / (np.linalg.norm(o) + 1e-6)
            spots.append(('clod', tip, b.rad[-1]))
            if R.random() < 0.6:
                spots.append(('tuft', tip + o * rr * 0.1, 0.6 + rr / 90.0))
        mid = b.pts[len(b.pts) * 2 // 3]
        if mid[1] < 0 and R.random() < 0.6:
            spots.append(('moss', mid, 1.0))
    for k in range(R.randint(2, 3)):                       # between the roots, in front of the trunk
        a = R.uniform(-2.4, -0.7)
        spots.append(('tuft', np.array([math.cos(a) * rr * 1.3, math.sin(a) * rr * 1.2, 0.0]), 0.7 + rr / 90.0))
    for k in range(R.randint(6, 10)):                      # litter on the ground in front
        a = R.uniform(-3.0, -0.1); d = rr * R.uniform(1.0, 2.6)
        spots.append(('leaf' if R.random() < 0.7 else 'pebble', np.array([math.cos(a) * d, math.sin(a) * d * 0.9, 0.0]), 1.0))
    for kind, p, sz in sorted(spots, key=lambda s: -pnt.depth(s[1])):
        x, y = pnt.proj(np.array([p[0], p[1], max(0.0, p[2])]))
        if kind == 'tuft':
            tuft(ctx, x, y + 2, R, sz)
        elif kind == 'clod':                                # the root tip disappears into a low mound of soil and moss
            w = sz * 1.9 + 3
            ctx.new_path(); ctx.save(); ctx.translate(x, y + 1); ctx.scale(w, w * 0.55); ctx.arc(0, 0, 1, math.pi, 2 * math.pi); ctx.restore()
            ctx.close_path()
            g = cairo.LinearGradient(x, y - w * 0.5, x, y + 1); g.add_color_stop_rgb(0, *hexc('#7A5A3A')); g.add_color_stop_rgb(1, *hexc('#4A3220'))
            ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*BARK['brown'][0]); ctx.set_line_width(0.8); ctx.stroke()
            for _ in range(3):
                ctx.new_path(); ctx.arc(x + R.uniform(-w * 0.6, w * 0.6), y - R.uniform(0, w * 0.35), R.uniform(1.4, 2.4), 0, 6.283)
                ctx.set_source_rgb(*MOSS[R.randint(1, 3)]); ctx.fill()
        elif kind == 'moss':
            for _ in range(5):
                mx, my = x + R.gauss(0, 4), y + R.gauss(0, 2)
                ctx.new_path(); ctx.save(); ctx.translate(mx, my); ctx.scale(1, 0.7); ctx.arc(0, 0, R.uniform(2.5, 4.5), 0, 6.283); ctx.restore()
                ctx.set_source_rgb(*MOSS[R.randint(1, 3)]); ctx.fill_preserve(); ctx.set_source_rgb(*MOSS[0]); ctx.set_line_width(0.7); ctx.stroke()
        elif kind == 'leaf':
            leaf_path(ctx, x, y, R.uniform(0, 6.28), R.uniform(6, 9), R.uniform(3.5, 5))
            ctx.set_source_rgb(*LITTER[R.randint(0, 3)]); ctx.fill_preserve(); ctx.set_source_rgb(*BARK['brown'][0]); ctx.set_line_width(0.7); ctx.stroke()
        else:
            ctx.new_path(); ctx.save(); ctx.translate(x, y); ctx.scale(1, 0.65); ctx.arc(0, 0, R.uniform(2.5, 4.0), 0, 6.283); ctx.restore()
            g = cairo.LinearGradient(x, y - 3, x, y + 3); g.add_color_stop_rgb(0, *PEBBLE[2]); g.add_color_stop_rgb(1, *PEBBLE[1])
            ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgb(*PEBBLE[0]); ctx.set_line_width(0.8); ctx.stroke()
    surf.flush(); surf.write_to_png(png)

def leaf_path(ctx, x, y, ang, L, W):
    ca, sa = math.cos(ang), math.sin(ang)
    hx, hy = ca * L / 2, sa * L / 2
    nx, ny = -sa * W / 2, ca * W / 2
    ctx.new_path()
    ctx.move_to(x - hx, y - hy)
    ctx.curve_to(x - hx * 0.3 + nx * 1.3, y - hy * 0.3 + ny * 1.3, x + hx * 0.4 + nx * 1.1, y + hy * 0.4 + ny * 1.1, x + hx, y + hy)
    ctx.curve_to(x + hx * 0.4 - nx * 1.1, y + hy * 0.4 - ny * 1.1, x - hx * 0.3 - nx * 1.3, y - hy * 0.3 - ny * 1.3, x - hx, y - hy)
    ctx.close_path()

def kmeans(pts, K, R, it=12):
    pts = np.array(pts); K = min(K, len(pts))
    cen = pts[R.sample(range(len(pts)), K)].copy()
    for _ in range(it):
        lab = np.argmin(((pts[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
        for k in range(K):
            m = pts[lab == k]
            if len(m): cen[k] = m.mean(0)
    return cen, lab

def draw_crown(tree, pnt, P, out_png, seed=0):
    """Crown as a few big leaf lobes (fantasy style): each lobe is a bumpy
    ellipsoid covered in painted leaves, lit from above, dark underneath."""
    R = random.Random(seed + 11)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pnt.W, pnt.H)
    ctx = cairo.Context(surf)
    hmax = max(t[0][2] for t in tree.tips)
    tips = np.array([t[0] for t in tree.tips if t[0][2] > hmax * P.get('crown_base', 0.0)])
    cr = P['clump_r']
    lobes = []
    lo, hi = tips.min(0), tips.max(0)
    CC = (lo + hi) / 2 + np.array([0, 0, cr * P.get('clump_lift', 0.1)])
    CR = np.maximum((hi - lo) / 2, cr) * P.get('crown_scale', 0.9)
    K = P['lobes']; ga = math.pi * (3 - math.sqrt(5)); ph = R.uniform(0, 6.28)
    pts = []
    for i in range(K):
        z = 1 - P.get('lobe_reach', 1.6) * (i + 0.5) / K   # top cap down past the middle
        rr = math.sqrt(max(0, 1 - z * z)); th = ga * i + ph
        pts.append(np.array([rr * math.cos(th), rr * math.sin(th), z]))
    for u in pts:
        rl = cr * R.uniform(0.75, 1.25) * P.get('lobe_size', 1.0)
        if u[2] < 0.1:                         # low lobes go to the sides and back, so the trunk shows
            u = norm(np.array([u[0] * 1.25, abs(u[1]) + 0.35, u[2]]))
        c = CC + u * CR * np.array([0.78, 0.78, 0.7]) + np.array([R.gauss(0, cr * 0.15) for _ in range(3)])
        ax = np.array([rl, rl, rl * P.get('lobe_flat', 0.75)])
        bumps = []
        for _ in range(R.randint(*P.get('bump_n', (14, 22)))):
            v = norm(np.array([R.gauss(0, 1), R.gauss(0, 1), abs(R.gauss(0.5, 1))]))
            bumps.append((v, R.uniform(0.07, 0.15), R.uniform(0.03, 0.07)))
        lobes.append((c, ax, bumps))
    # one big filler lobe in the middle so no hole shows through
    lobes.append((CC.copy(), CR * 0.72, []))
    hz = [l[0][2] for l in lobes]; h0, h1 = min(hz), max(hz) + 1e-6
    items = []
    spacing = P.get('leaf_spacing', 4.2)
    for li, (c, ax, bumps) in enumerate(lobes):
        hf = (c[2] - h0) / (h1 - h0)
        items.append((pnt.depth(c) + ax[1] * 0.55, 'core', c, ax, hf))
        area = 4 * math.pi * ((ax[0] * ax[1]) ** 1.6 + (ax[0] * ax[2]) ** 1.6 + (ax[1] * ax[2]) ** 1.6) ** (1 / 1.6) / 3 ** (1 / 1.6)
        N = int(area / (spacing * spacing))
        ga = math.pi * (3 - math.sqrt(5)); ph = R.uniform(0, 6.28)
        for i in range(N):
            z = 1 - 2 * (i + 0.5) / N; rr = math.sqrt(max(0, 1 - z * z)); th = ga * i + ph
            n = np.array([rr * math.cos(th), rr * math.sin(th), z])
            bump = 0.0; tilt = np.zeros(3)
            for u, a, w in bumps:
                du = float(np.dot(n, u)); e = a * math.exp(-(1 - du) / w)
                bump += e; tilt += (e / w) * (u - du * n)
            n0 = norm(n / ax); nn = norm(n0 - P.get('tilt', 0.15) * tilt)   # ellipsoid normal, tilted by the leaf clusters
            if np.dot(n0, VIEW) < -0.2: continue
            jit = R.uniform(0.94, 1.04)
            q = c + n * ax * (1 + bump) * jit
            items.append((pnt.depth(q), 'leaf', q, nn, hf, bump, jit, float(np.dot(n0, VIEW)), 1.0))
    if P.get('strands'):
        ns, Lmin, Lmax = P['strands']
        for _ in range(ns):
            c, ax, bumps = R.choice(lobes)
            az = R.uniform(0, 2 * math.pi)
            n0 = np.array([math.cos(az), math.sin(az) * 0.8 - 0.2, -0.45]); n0 = norm(n0)
            if n0[1] < -0.35 and abs(n0[0]) < 0.45 and R.random() < 0.7: continue   # keep a gap in front of the trunk
            p = c + n0 * ax * 0.92
            L = R.uniform(Lmin, Lmax); k = int(L / 2.4)
            curl = R.uniform(-0.3, 0.3)
            for j in range(k):
                t = j / max(1, k - 1)
                q = p + np.array([n0[0] * 8 * t + curl * 16 * t * t, n0[1] * 8 * t, -L * t])
                nn = norm(np.array([n0[0], n0[1] - 0.6, 0.3]) + np.array([R.gauss(0, 0.3), R.gauss(0, 0.3), R.gauss(0, 0.2)]))
                q = q + np.array([2.2 * (1 if j % 2 else -1) * (1 - 0.5 * t), 0, 0])
                items.append((pnt.depth(q) - 1.0, 'leaf', q, nn, 0.35 * (1 - t), 0.0, 1.0, 1.0, 0.7 - 0.25 * t))
    items.sort(key=lambda x: -x[0])
    Ls, Ws = P.get('leaf_size', (9.0, 5.0))
    NG = len(GREENS)
    for it in items:
        if it[1] == 'core':
            _, _, c, ax, hf = it
            x, y = pnt.proj(c)
            ctx.new_path(); ctx.save(); ctx.translate(x, y + ax[2] * 0.05)
            ctx.scale(ax[0] * 0.95, ax[2] * 0.93 + ax[1] * SQ * 0.3)
            ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
            ctx.set_source_rgb(*GREENS[0]); ctx.fill()
            continue
        _, _, q, n, hf, bump, jit, facing, lsz = it
        x, y = pnt.proj(q)
        lam = max(0.0, float(np.dot(n, LIGHT)))
        b = 0.03 + 0.70 * (0.5 + 0.5 * n[2]) ** 2.6 + 0.08 * hf + 0.9 * bump + 1.2 * (jit - 1.0)
        b -= 0.30 * max(0.0, 0.3 - facing)      # dark rim where a lobe turns away
        b -= 0.10 * max(0.0, -n[2])
        b += R.gauss(0, 0.045)
        b = min(max(b, 0), 0.999)
        idx = min(1 + int(b * (NG - 1)), NG - 1)
        col = GREENS[idx]
        sx, sy = n[0], -(n[2] + SQ * n[1])
        ang = math.atan2(sy, sx) + R.gauss(0, 0.9) if sx * sx + sy * sy > 0.05 else R.uniform(0, 6.283)
        L = Ls * lsz * R.uniform(0.8, 1.15); W = Ws * lsz * R.uniform(0.85, 1.15)
        leaf_path(ctx, x, y, ang, L, W)
        ctx.set_source_rgb(*col); ctx.fill_preserve()
        ctx.set_source_rgba(*GREENS[max(0, idx - 2)], 0.8); ctx.set_line_width(0.7); ctx.stroke()
        if idx >= 4 and R.random() < 0.5:
            ca, sa = math.cos(ang), math.sin(ang)
            ctx.new_path(); ctx.move_to(x - ca * L * 0.3, y - sa * L * 0.3); ctx.line_to(x + ca * L * 0.3, y + sa * L * 0.3)
            ctx.set_source_rgba(*GREENS[min(idx + 1, NG - 1)], 0.7); ctx.set_line_width(0.8); ctx.stroke()
    surf.flush(); surf.write_to_png(out_png)

def outline_png(path, col, width=1):
    """put a dark 1 px rim outside the sprite's alpha, like the buildings."""
    from PIL import Image, ImageFilter
    im = Image.open(path).convert('RGBA')
    a = im.split()[3]
    grown = a.point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(2 * width + 1))
    rim = Image.new('RGBA', im.size, tuple(int(c * 255) for c in col) + (255,))
    base = Image.new('RGBA', im.size, (0, 0, 0, 0)); base.paste(rim, (0, 0), grown)
    base.alpha_composite(im); base.save(path)

def build(name, P, seed, W, H, outdir):
    tree = Tree(P, seed)
    base = np.array([0.0, 0.0, 0.0])
    tree.grow(base, np.array([P.get('lean', 0.0), 0.0, 1.0]), P['trunk_len'], P['trunk_r'], 0, P['gnarl'],
              twist_phase=random.Random(seed).uniform(0, 6))
    tree.roots(P['trunk_r'])
    BW, BH = 1400, 1400
    pnt = Painter(BW, BH, BW / 2, BH - 8)
    bp = os.path.join(outdir, name + '_branches.png'); cp = os.path.join(outdir, name + '_crown.png')
    draw_branches(tree, pnt, BARK[P['bark']], bp, moss=P.get('moss', 0), seed=seed)
    outline_png(bp, BARK[P['bark']][0])
    draw_crown(tree, pnt, P, cp, seed=seed)
    outline_png(cp, GREENS[0])
    from PIL import Image
    a = Image.open(bp); c = Image.open(cp)
    import numpy as _np
    al = _np.maximum(_np.array(a)[..., 3], _np.array(c)[..., 3])
    ys, xs = _np.nonzero(al)
    half = int(max(BW / 2 - xs.min(), xs.max() + 1 - BW / 2)) + 4
    top = max(0, ys.min() - 4)
    box = (int(BW / 2 - half), top, int(BW / 2 + half), BH)
    a.crop(box).save(bp); c.crop(box).save(cp)
    return bp, cp


# ------------------------------------------------- space-colonisation skeleton
def colonise(P, seed):
    """Grow a tree that fills a crown envelope (space colonisation), with a
    hand-shaped gnarled trunk below it.  Returns a Tree whose branches are
    chains between forks, with pipe-model radii."""
    R = random.Random(seed); rs = np.random.RandomState(seed)
    T = Tree(P, seed)
    # trunk polyline
    H0 = P['trunk_len']; n = int(H0 / 8)
    ph = R.uniform(0, 6.28); pts = [np.zeros(3)]
    for i in range(1, n + 1):
        t = i / n
        a = P.get('s_curve', 0.2)
        pts.append(np.array([a * 40 * math.sin(t * math.pi * 1.3 + ph) * t, a * 18 * math.cos(t * 4 + ph) * t, H0 * t]))
    # crown envelope
    ex, ed, ez = P['crown']                     # half sizes (x, depth, height)
    cz = H0 + ez * P.get('crown_drop', 0.75)
    C = np.array([pts[-1][0] * 0.5, 0, cz])
    N = P.get('attract', 700); A = []
    while len(A) < N:
        v = rs.uniform(-1, 1, 3)
        if (v ** 2).sum() > 1: continue
        if v[2] < P.get('crown_floor', -0.55): continue
        A.append(C + v * np.array([ex, ed, ez]))
    A = np.array(A)
    nodes = [p.copy() for p in pts]; parent = [-1] + list(range(len(pts) - 1))
    D = P.get('step', 9.0); infl = P.get('infl', 70.0); kill = P.get('kill', 14.0)
    for it in range(220):
        if len(A) == 0: break
        Nn = np.array(nodes)
        d2 = ((A[:, None, :] - Nn[None, len(pts) - 2:, :]) ** 2).sum(-1)   # only crown nodes (and trunk top) grow
        j = np.argmin(d2, 1); dm = np.sqrt(d2[np.arange(len(A)), j])
        ok = dm < infl
        if not ok.any(): break
        grow = {}
        for ai in np.nonzero(ok)[0]:
            ni = j[ai] + len(pts) - 2
            grow.setdefault(ni, []).append(A[ai] - nodes[ni])
        added = 0
        for ni, dirs in grow.items():
            v = sum(norm(x) for x in dirs)
            v = norm(v + np.array([0, 0, P.get('up', 0.15)]) + rs.normal(0, P.get('jitter', 0.12), 3))
            q = nodes[ni] + v * D
            nodes.append(q); parent.append(ni); added += 1
        Nn = np.array(nodes)
        d2 = ((A[:, None, :] - Nn[None, -added:, :]) ** 2).sum(-1).min(1)
        A = A[d2 > kill * kill]
    # pipe-model radii
    M = len(nodes); kids = [[] for _ in range(M)]
    for i, p in enumerate(parent):
        if p >= 0: kids[p].append(i)
    rad = [0.0] * M; tip_r = 1.0
    depth_to_tip = [0] * M
    for i in range(M - 1, -1, -1):
        if not kids[i]: rad[i] = tip_r
        else:
            rad[i] = sum(rad[k] ** 2.1 for k in kids[i]) ** (1 / 2.1)
            depth_to_tip[i] = 1 + max(depth_to_tip[k] for k in kids[i])
    top = len(pts) - 1
    scale = P['trunk_r'] * P.get('limb_frac', 0.62) / rad[top]
    for i in range(M):
        r = rad[i] * scale
        dt = depth_to_tip[i]
        if dt < 6: r = min(r, 0.35 + 0.3 * dt)      # pointed twigs
        rad[i] = max(0.35, r)
    for i in range(len(pts)):
        t = i / (len(pts) - 1)
        rad[i] = max(rad[i], P['trunk_r'] * (1 - (1 - P.get('limb_frac', 0.62)) * t) * (1 + 0.15 * max(0, 0.18 - t) / 0.18))
    # chains between forks
    def chain(start, level):
        cur = start; cp = [nodes[parent[start]]] if parent[start] >= 0 else []
        cr_ = [rad[parent[start]]] if parent[start] >= 0 else []
        while True:
            cp.append(nodes[cur]); cr_.append(rad[cur])
            k = kids[cur]
            if len(k) == 1: cur = k[0]; continue
            b = Branch(cp, cr_, level); T.branches.append(b)
            if not k: T.tips.append((nodes[cur], norm(nodes[cur] - cp[max(0, len(cp) - 3)]), level))
            ks = sorted(k, key=lambda x: -rad[x])
            for m, kk in enumerate(ks):
                chain(kk, level + (0 if m == 0 and rad[kk] > rad[cur] * 0.8 else 1))
            return
    import sys; sys.setrecursionlimit(10000)
    chain(0, 0)
    T.roots(P['trunk_r'])
    # smooth chain points a little
    for b in T.branches:
        if b.root or len(b.pts) < 4: continue
        q = [p.copy() for p in b.pts]
        for _ in range(2):
            q = [q[0]] + [(q[i - 1] + 2 * q[i] + q[i + 1]) / 4 for i in range(1, len(q) - 1)] + [q[-1]]
        b.pts = q
    return T

def build2(name, P, seed, outdir):
    """returns the two pngs and the trunk's ground point (x, y) in the cropped canvas."""
    tree = colonise(P, seed)
    BW, BH = 1400, 1400
    pnt = Painter(BW, BH, BW / 2, BH - 200)
    bp = os.path.join(outdir, name + '_branches.png'); cp = os.path.join(outdir, name + '_crown.png')
    draw_branches(tree, pnt, BARK[P['bark']], bp, moss=P.get('moss', 0), seed=seed)
    draw_ground(tree, pnt, bp, seed=seed)
    outline_png(bp, BARK[P['bark']][0])
    draw_crown(tree, pnt, P, cp, seed=seed)
    outline_png(cp, GREENS[0])
    from PIL import Image
    a = Image.open(bp); c = Image.open(cp)
    al = np.maximum(np.array(a)[..., 3], np.array(c)[..., 3])
    ys, xs = np.nonzero(al)
    half = int(max(BW / 2 - xs.min(), xs.max() + 1 - BW / 2)) + 4
    box = (int(BW / 2 - half), max(0, ys.min() - 4), int(BW / 2 + half), int(ys.max()) + 7)
    a.crop(box).save(bp); c.crop(box).save(cp)
    return bp, cp, (int(BW / 2 - box[0]), int(BH - 200 - box[1]))
