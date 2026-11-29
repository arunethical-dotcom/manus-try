"""Exterior kit: builds a building as solid shapes on a 1-px ground grid and renders it the way the game draws the
world (top-down 3/4: screen y = 0.62 * ground y - height; tops and south faces visible, east/west faces edge-on),
with afternoon sun from the south-west, cast shadows, and every wall face textured in its own (u, z) coordinates.

Scale (same as the Holdfast prototype): 1 tile = 16 px, one storey = 80 px, Kael 26 px. Palette = the keep's:
golden sandstone, cream tops, gold trim, bright blue slate, oak timber, cream plaster.

    S = Scene(w, h, ground='grass')
    o = S.box(x0, y0, x1, y1, h, wall='ashlar', top='walk')
    S.gable(x0, y0, x1, y1, eave, pitch, axis='x', obj=o)   # roof over a box
    S.window(o, u, z0, kind='lancet') ...
    img = S.render()
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

KY = 0.62
ZB = 40
P = dict(
    stone=(214, 168, 104), stone_top=(236, 202, 142), mortar=(138, 96, 48), gold=(232, 176, 40),
    gold_d=(150, 96, 20), slate=(46, 90, 182), slate_d=(26, 52, 118), ridge=(200, 186, 160),
    plaster=(236, 222, 190), oak=(110, 66, 34), oak_l=(150, 98, 52), grass=(92, 150, 58), dirt=(150, 104, 62),
    cobble=(180, 150, 108), walk=(222, 190, 140), glass=(30, 52, 108), iron=(54, 54, 60), water=(52, 110, 168),
    hay=(222, 186, 90), dark=(40, 30, 28), lead=(150, 150, 160), hedge=(56, 110, 44), bed=(110, 78, 46),
    plank=(168, 116, 64), thatch=(196, 160, 86))
A = {k: np.array(v, np.float32) for k, v in P.items()}
SUN = np.array([-0.62, 0.42, 0.66]); SUN /= np.linalg.norm(SUN)


def hsh(*a):
    v = np.zeros(np.broadcast(*a).shape, np.float64)
    for i, t in enumerate(a):
        v = v + np.asarray(t, np.float64) * (12.9898 + 31.4 * i)
    return (np.sin(v) * 43758.5453) % 1.0


class Scene:
    def __init__(s, w, h, ground='grass', margin=40):
        s.W, s.H = w, h
        s.Hf = np.zeros((h, w), np.float32)
        s.MAT = np.full((h, w), ground, object)
        s.OBJ = np.zeros((h, w), np.int32)
        s.objs = {0: dict(kind='ground', wall='earth')}
        s.YY, s.XX = np.mgrid[0:h, 0:w].astype(np.float32)
        s.deco = []          # (oid, fn) face decorations
        s.post = []          # image-space callbacks
        s.ground = ground

    # ------------------------------------------------------------------ shapes
    def new(s, **kw):
        oid = len(s.objs)
        kw.setdefault('wall', 'ashlar'); kw.setdefault('courses', [])
        s.objs[oid] = kw
        return oid

    def rect(s, x0, y0, x1, y1):
        return (s.XX >= x0) & (s.XX < x1) & (s.YY >= y0) & (s.YY < y1)

    def circ(s, cx, cy, r):
        return (s.XX - cx) ** 2 + (s.YY - cy) ** 2 < r * r

    def put(s, mask, z, mat, oid, mode='max'):
        z = np.broadcast_to(np.asarray(z, np.float32), s.Hf.shape)
        m = mask & (z >= s.Hf) if mode == 'max' else mask
        s.Hf[m] = z[m]; s.MAT[m] = mat; s.OBJ[m] = oid

    def paint_ground(s, mask, mat):
        m = mask & (s.Hf <= 0.5)
        s.MAT[m] = mat

    def box(s, x0, y0, x1, y1, h, wall='ashlar', top='walk', **kw):
        o = s.new(kind='box', wall=wall, eave=h, x0=x0, x1=x1, y0=y0, y1=y1, **kw)
        s.put(s.rect(x0, y0, x1, y1), h, top, o)
        return o

    def cyl(s, cx, cy, r, h, wall='ashlar', top='walk', **kw):
        o = s.new(kind='cyl', wall=wall, eave=h, cx=cx, cy=cy, r=r, **kw)
        s.put(s.circ(cx, cy, r), h, top, o)
        return o

    def gable(s, x0, y0, x1, y1, eave, pitch=0.9, axis='x', obj=None, mat='slate', over=6):
        """Gabled roof. axis='x': ridge runs east-west (south slope faces the camera)."""
        o = obj if obj is not None else s.new(kind='box', wall='plaster', eave=eave, x0=x0, x1=x1, y0=y0, y1=y1)
        s.objs[o].update(eave=eave, roof=mat, ridge_axis=axis)
        X0, Y0, X1, Y1 = x0 - over, y0 - over, x1 + over, y1 + over
        m = s.rect(X0, Y0, X1, Y1)
        if axis == 'x':
            d = np.minimum(s.YY - Y0, Y1 - 1 - s.YY)
        else:
            d = np.minimum(s.XX - X0, X1 - 1 - s.XX)
        s.put(m, eave - 3 + pitch * d, mat, o)
        s.objs[o]['ridge_mask'] = m & (np.abs(d - d[m].max()) < 1.5)
        return o

    def hip(s, x0, y0, x1, y1, eave, pitch=0.9, obj=None, mat='slate', over=6):
        o = obj if obj is not None else s.new(kind='box', wall='plaster', eave=eave)
        s.objs[o].update(eave=eave, roof=mat)
        X0, Y0, X1, Y1 = x0 - over, y0 - over, x1 + over, y1 + over
        m = s.rect(X0, Y0, X1, Y1)
        d = np.minimum.reduce([s.YY - Y0, Y1 - 1 - s.YY, s.XX - X0, X1 - 1 - s.XX])
        s.put(m, eave - 3 + pitch * d, mat, o)
        dm = np.where(m, d, -1)
        s.objs[o]['ridge_mask'] = m & (ndimage.maximum_filter(dm, 3) <= dm + 0.01) & (dm > 4)
        return o

    def cone(s, cx, cy, r, base, height, obj=None, mat='slate', finial=True):
        o = obj if obj is not None else s.new(kind='cyl', wall='ashlar', cx=cx, cy=cy, r=r, eave=base)
        s.objs[o].update(roof=mat)
        d = np.hypot(s.XX - cx, s.YY - cy)
        s.put(d < r, base + height * (1 - d / r), mat, o)
        if finial:
            s.put(d < 2.2, base + height + 10, 'gold', o)
        return o

    def pyramid(s, x0, y0, x1, y1, base, height, obj=None, mat='slate', finial=True):
        o = obj if obj is not None else s.new(kind='box', wall='ashlar', eave=base)
        s.objs[o].update(roof=mat, eave=min(base, s.objs[o].get('eave', base)))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
        t = np.maximum(np.abs(s.XX - cx) / hw, np.abs(s.YY - cy) / hh)
        s.put(s.rect(x0, y0, x1, y1), base + height * (1 - t), mat, o)
        if finial:
            s.put(s.circ(cx, cy, 2.2), base + height + 10, 'gold', o)
        return o

    def battlements(s, mask, z, oid, thick=8, merlon=14, gap=9, mh=14, along=None):
        band = mask & ~ndimage.binary_erosion(mask, iterations=thick)
        s.put(band, z + 16, 'stone_top', oid)
        if along is None:
            along = s.XX + s.YY
        mer = band & ((along % (merlon + gap)) < merlon)
        s.put(mer, z + 16 + mh, 'stone_top', oid)

    # ------------------------------------------------------------------ face details
    def window(s, o, u, z0, kind='lancet', w=12, h=30, **kw):
        s.deco.append((o, dict(kind=kind, u=u, z0=z0, w=w, h=h, **kw)))

    def door(s, o, u, z0=0, w=20, h=38, kind='arched', **kw):
        s.deco.append((o, dict(kind='door_' + kind, u=u, z0=z0, w=w, h=h, **kw)))

    def opening(s, o, u0, u1, z0, z1):
        s.deco.append((o, dict(kind='open', u0=u0, u1=u1, z0=z0, z1=z1)))

    # ------------------------------------------------------------------ render
    def render(s):
        W, H = s.W, s.H
        Hs = np.round(s.Hf).astype(np.int64) + ZB
        YS = np.round(np.arange(H) * KY).astype(np.int64)
        OFF = int(Hs.max()) + 4
        SH = int(YS[-1]) + 1 + OFF
        GY = np.full((SH, W), -1, np.int32); ZS = np.zeros((SH, W), np.int32)
        for y in range(H):
            h = Hs[y]
            z = np.arange(int(h.max()) + 1)[:, None]
            mz, mx = np.nonzero(z <= h[None, :])
            sy = YS[y] + OFF - mz
            GY[sy, mx] = y; ZS[sy, mx] = mz
        valid = GY >= 0
        sy_i, gx = np.nonzero(valid)
        gy = GY[valid]; zz = ZS[valid] - ZB
        htop = Hs[gy, gx] - ZB
        is_top = zz >= htop
        mat = s.MAT[gy, gx]; oid = s.OBJ[gy, gx]
        n = len(gy)
        rng = np.random.default_rng(7)
        col = np.zeros((n, 3), np.float32)

        # sun shadow height map
        step = SUN[:2] / np.hypot(*SUN[:2]); rise = SUN[2] / np.hypot(*SUN[:2])
        Ssh = np.full(s.Hf.shape, -1e9, np.float32)
        for k in range(1, 700):
            dx, dy = int(round(step[0] * k)), int(round(step[1] * k))
            if abs(dx) >= W or abs(dy) >= H: break
            src = np.full(s.Hf.shape, -1e9, np.float32)
            ys0, ys1 = max(0, -dy), min(H, H - dy); xs0, xs1 = max(0, -dx), min(W, W - dx)
            src[ys0:ys1, xs0:xs1] = s.Hf[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx]
            np.maximum(Ssh, src - k * rise, out=Ssh)
            if k * rise > s.Hf.max() + 10: break
        Hsm = ndimage.gaussian_filter(s.Hf, 0.7)
        gyd, gxd = np.gradient(Hsm)
        nl = np.sqrt(gxd ** 2 + gyd ** 2 + 1)
        lam = (-gxd * SUN[0] - gyd * SUN[1] + SUN[2]) / nl

        # ---- tops
        t = is_top
        tx, ty, tz, tm, to = gx[t], gy[t], zz[t], mat[t], oid[t]
        c = np.zeros((t.sum(), 3), np.float32)
        noise = rng.normal(0, 1, (t.sum(), 1)).astype(np.float32)

        def M(name): return tm == name
        m = M('grass'); c[m] = A['grass'] * (0.9 + 0.14 * hsh(tx[m] // 3, ty[m] // 3)[:, None]) + noise[m] * 4
        tuft = m & (hsh(tx, ty) > 0.97); c[tuft] = A['grass'] * 1.22
        m = M('hedge'); c[m] = A['hedge'] * (0.8 + 0.3 * hsh(tx[m] // 2, ty[m] // 2)[:, None])
        m = M('bed'); c[m] = A['bed'] * (0.85 + 0.2 * ((ty[m] % 6) < 3))[:, None]
        flower = m & (hsh(tx // 2, ty // 2) > 0.86); c[flower] = np.array([214, 80, 90]) if flower.any() else c[flower]
        flower2 = m & (hsh(ty // 2, tx // 2) > 0.9); c[flower2] = np.array([240, 220, 110])
        m = M('dirt'); c[m] = A['dirt'] * (0.88 + 0.16 * hsh(tx[m] // 3, ty[m] // 3)[:, None]) + noise[m] * 4
        for nm, base, bw, bh in (('walk', A['walk'], 16, 12), ('stone_top', A['stone_top'], 16, 10),
                                 ('flag', A['walk'] * 0.95, 22, 16)):
            m = M(nm)
            if not m.any(): continue
            row = ty[m] // bh; xo = tx[m] + (row % 2) * (bw // 2)
            cc = base * (0.9 + 0.14 * hsh(xo // bw, row))[:, None]
            j = (ty[m] % bh == 0) | (xo % bw == 0); cc[j] = A['mortar'] * 1.1
            cc[(ty[m] % bh == 1) & ~j] *= 1.07
            c[m] = cc + noise[m] * 2
        m = M('cobble')
        if m.any():
            row = ty[m] // 7; xo = tx[m] + (row % 2) * 4
            ins = ((xo % 8) - 3.5) ** 2 / 12 + ((ty[m] % 7) - 3) ** 2 / 9 < 1
            cc = A['cobble'] * (0.85 + 0.25 * hsh(xo // 8, row))[:, None]; cc[~ins] = A['mortar'] * 0.95
            c[m] = cc + noise[m] * 3
        for nm in ('slate', 'thatch', 'plankroof'):
            m = M(nm)
            if not m.any(): continue
            ax = np.abs(gyd[ty[m], tx[m]]) >= np.abs(gxd[ty[m], tx[m]])
            along = np.where(ax, tx[m], ty[m]).astype(np.int64)
            row = np.floor(tz[m] / 5.0).astype(np.int64)
            ao = along + (row % 2) * 6
            if nm == 'slate':
                cc = A['slate'] * (0.82 + 0.26 * hsh(ao // 12, row))[:, None]
                cc[np.floor(tz[m] / 5.0) != np.floor((tz[m] + 1.0) / 5.0)] = A['slate_d']
                cc[(ao % 12) == 0] = A['slate'] * 0.62
                cc[(np.floor(tz[m]) % 5 == 2)] *= 1.08
                tl = (ao % 12); fr = (tz[m] % 5)
                round_ = (fr < 1.2) & ((tl < 2) | (tl > 9))                    # rounded tile corners
                cc[round_] = A['slate_d'] * 0.9
                hue = hsh(ao // 12, row, 4)[:, None]
                cc = cc + np.array([-10, 6, 18], np.float32) * (hue > 0.75) + np.array([14, 4, -16], np.float32) * (hue < 0.12)
                lich = (hsh(ao // 3, row, 7) > 0.996)
                cc[lich] = np.array([150, 160, 90])
            elif nm == 'thatch':
                cc = A['thatch'] * (0.8 + 0.3 * hsh(along // 2, row * 3 + along % 5))[:, None]
                cc[np.floor(tz[m] / 7.0) != np.floor((tz[m] + 1.0) / 7.0)] *= 0.7
            else:
                cc = A['plank'] * (0.85 + 0.2 * hsh(along // 9, 1))[:, None]
                cc[(along % 9) == 0] = A['oak']
            c[m] = cc + noise[m] * 2
            for oo in np.unique(to[m]):
                rm = s.objs[oo].get('ridge_mask')
                if rm is None: continue
                k2 = m & (to == oo) & rm[ty, tx]
                c[k2] = A['ridge'] * (0.86 + 0.2 * ((tx[k2] + ty[k2]) % 7 == 0))[:, None]
        for nm in ('gold', 'iron', 'water', 'hay', 'dark', 'lead', 'oak', 'plank'):
            m = M(nm)
            if m.any(): c[m] = A[nm] * (0.92 + 0.12 * hsh(tx[m], ty[m]))[:, None]
        m = M('water')
        if m.any():
            c[m] = A['water'] * (0.9 + 0.15 * np.sin(tx[m] * 0.5 + ty[m] * 0.9))[:, None]
            c[m & (hsh(tx // 2, ty) > 0.94)] = np.array([200, 230, 250])
        m = M('plank')
        if m.any(): c[m][(ty[m] % 6) == 0] = A['oak']
        lt = lam[ty, tx]
        shade = 0.6 + 0.5 * np.clip(lt, 0, 1)
        shd = tz < Ssh[ty, tx] - 1
        shade = np.where(shd, 0.62 + 0.06 * np.clip(lt, 0, 1), shade)
        c *= shade[:, None]
        ao = np.clip(ndimage.gaussian_filter(s.Hf, 8) - s.Hf, 0, 50) / 50
        c *= (1 - 0.3 * ao[ty, tx] * (tz < 2))[:, None]
        col[t] = c

        # ---- faces
        f = ~is_top
        fx, fy, fz, fo, fm = gx[f], gy[f], zz[f], oid[f], mat[f]
        nf = f.sum()
        u = fx.astype(np.float32).copy()
        hn = np.tile(np.array([0.0, 1.0], np.float32), (nf, 1))
        for k, o in s.objs.items():
            if o.get('kind') == 'cyl':
                mm = fo == k
                a = np.arctan2(fy[mm] + 0.5 - o['cy'], fx[mm] + 0.5 - o['cx'])
                hn[mm, 0], hn[mm, 1] = np.cos(a), np.sin(a)
                u[mm] = (a - np.pi / 2) * o['r']
        base = np.zeros((nf, 3), np.float32)
        fnoise = rng.normal(0, 2.2, (nf, 1)).astype(np.float32)
        topz = (s.Hf[fy, fx])
        wallk = np.array([s.objs[o].get('wall', 'ashlar') for o in fo]) if nf else np.array([])
        eave = np.array([s.objs[o].get('eave', 1e9) for o in fo], np.float32)
        roofed = np.array(['roof' in s.objs[o] for o in fo])
        # roof underside / eaves lip: face pixels above the eave on roofed objects show the roof edge or a gable
        ax_x = np.array([s.objs[o].get('ridge_axis') == 'x' for o in fo])
        lip = roofed & (fz >= eave - 3)
        gable_end = lip & ~ax_x & (fm == 'slate') & False
        # ashlar
        ash = (wallk == 'ashlar')
        course = np.floor(fz / 8).astype(np.int64); uo = np.floor(u + (course % 2) * 8).astype(np.int64)
        b = A['stone'] * (0.88 + 0.16 * hsh(uo // 16, course, fo))[:, None]
        j = (np.floor(fz) % 8 == 0) | (uo % 16 == 0); b[j] = A['mortar']
        b[(np.floor(fz) % 8 == 7) & ~j] *= 1.10                      # lit top arris
        b[(np.floor(fz) % 8 == 1) & ~j] *= 0.86                      # shaded foot of each block
        b[(uo % 16 == 15) & ~j] *= 0.88                               # shaded right edge
        b[(uo % 16 == 1) & ~j] *= 1.06
        warm = hsh(uo // 16, course, 9)[:, None]
        b = b * (1 - 0.10 * (warm > 0.8)) + np.array([30, 10, -10], np.float32) * (warm > 0.9)
        chip = (hsh(uo // 16, course, 5) > 0.82) & (np.floor(fz) % 8 >= 6) & (uo % 16 >= 13)
        b[chip] = A['mortar'] * 1.05
        base[ash] = b[ash]
        # rubble (kennels, sheds base)
        rb = wallk == 'rubble'
        course2 = np.floor(fz / 6).astype(np.int64); uo2 = np.floor(u + (course2 % 2) * 5).astype(np.int64)
        b = A['stone'] * 0.85 * (0.8 + 0.3 * hsh(uo2 // (7 + course2 % 4), course2, 3))[:, None]
        j = (np.floor(fz) % 6 == 0) | (uo2 % (7 + course2 % 4) == 0); b[j] = A['mortar'] * 0.85
        base[rb] = b[rb]
        # timber frame: stone plinth, plaster panels, oak posts every 26 px, rails, braces
        tf = wallk == 'timber'
        b = np.tile(A['plaster'], (nf, 1)) * (0.94 + 0.06 * hsh(u // 4, fz // 4))[:, None]
        post = (np.floor(u) % 26) < 4
        rail = (np.abs(fz - 34) < 2) | (np.abs(fz - (eave - 4)) < 2)
        uu = np.floor(u) % 26
        brace = ((np.abs((uu - 4) - (fz - 36) * 0.9) < 1.6) & (fz > 36) & (fz < eave - 6)) | \
                ((np.abs((uu - 4) - (34 - fz) * 0.9) < 1.6) & (fz < 34) & (fz > 10))
        b[post | rail | brace] = A['oak'] * (0.9 + 0.15 * hsh(u // 3, fz // 6))[post | rail | brace][:, None]
        b[post & ((np.floor(u) % 26) == 0)] = A['oak_l']
        plinth = fz < 10
        b[plinth] = (A['stone'] * 0.9)[None]
        b[plinth & ((np.floor(fz) % 5 == 0) | (np.floor(u + (fz // 5) * 6) % 12 == 0))] = A['mortar']
        base[tf] = b[tf]
        # plank sheds
        pk = wallk == 'plank'
        b = A['plank'] * (0.85 + 0.2 * hsh(np.floor(u / 7), 2))[:, None]
        b[(np.floor(u) % 7) == 0] = A['oak'] * 0.8
        b[np.abs(fz - 18) < 1.5] = A['oak']
        base[pk] = b[pk]
        # plaster (gable infill)
        pl = wallk == 'plaster'
        base[pl] = A['plaster'] * (0.94 + 0.06 * hsh(u // 4, fz // 4))[pl][:, None]
        # gable triangles above the eave of x-ridged roofs never show; for y-ridged (gable end faces south):
        ge = roofed & ~ax_x & (fz >= eave) & (fm != 'gold')
        gb = np.tile(A['plaster'], (nf, 1))
        if (ge & ash).any(): gb[ge & ash] = base[ge & ash]
        base[ge & ~ash] = gb[ge & ~ash]
        base[ge & ~ash & ((np.floor(u) % 10) < 2)] = A['oak']
        # roof edges: verge / eaves board seen from below (slate pixels on faces)
        sl = ((fm == 'slate') | (fm == 'thatch') | (fm == 'plankroof')) & ((fz >= eave - 4) | ~roofed)
        fm = np.where(((fm == 'slate') | (fm == 'thatch') | (fm == 'plankroof')) & ~sl, 'wallface', fm)
        base[sl & (fm == 'slate')] = A['slate_d']
        base[sl & (fm == 'thatch')] = A['thatch'] * 0.65
        base[sl & (fm == 'plankroof')] = A['oak']
        # eaves shadow just below the roof on the wall
        under = roofed & ~sl & (fz > eave - 9) & (fz < eave)
        base[under] *= 0.62
        for nm in ('gold', 'iron', 'hay', 'dark', 'water', 'stone_top', 'oak', 'plank'):
            mm = fm == nm
            if not mm.any(): continue
            if nm == 'stone_top':
                mm &= ~ash & ~tf
                base[mm] = A['stone'] * (0.9 + 0.12 * hsh(u[mm] // 14, fz[mm] // 8))[:, None]
            else:
                base[mm] = A[nm] * 0.8
        ground = fo == 0
        base[ground] = A['dirt'] * 0.7
        # string courses
        for k, o in s.objs.items():
            mm = fo == k
            for zc in o.get('courses', []):
                band = mm & (fz >= zc - 1) & (fz < zc + 2)
                base[band] = A['gold'] if o.get('gold_course') else A['stone_top'] * 1.03
                base[mm & (fz >= zc - 3) & (fz < zc - 1)] = A['mortar'] * 0.8

        S_ = dict(u=u, fz=fz, base=base, fo=fo)
        for o, d in s.deco:
            _deco(S_, fo == o, d)
        lamf = hn[:, 0] * SUN[0] + hn[:, 1] * SUN[1]
        fsh = 0.55 + 0.42 * np.clip(lamf / np.hypot(*SUN[:2]), 0, 1)
        fshd = fz < Ssh[np.minimum(fy + 1, H - 1), fx] - 1
        fs = np.where(fshd, 0.58, fsh)
        # weathering: grime rising from the ground, moss on stone near the foot, rain streaks down the walls
        stone_like = (wallk == 'ashlar') | (wallk == 'rubble')
        foot = np.clip(1 - fz / 26, 0, 1) * (fz >= 0)
        base *= (1 - 0.22 * foot)[:, None]
        moss = stone_like & (fz < 18) & (hsh(np.floor(u / 3), np.floor(fz / 3), 11) > 0.78 - 0.02 * (18 - fz))
        base[moss] = base[moss] * 0.5 + np.array([70, 110, 50], np.float32) * 0.5
        streak = stone_like & (hsh(np.floor(u / 2), 13)[...] > 0.93)
        base[streak] *= (0.9 + 0.05 * np.sin(fz[streak] * 0.3))[:, None]
        col[f] = base * fs[:, None] + fnoise

        out = np.zeros((SH, W, 4), np.uint8)
        out[sy_i, gx, :3] = np.clip(col, 0, 255).astype(np.uint8)
        out[sy_i, gx, 3] = 255
        out[sy_i[~is_top & (zz < 0) & (oid == 0)], gx[~is_top & (zz < 0) & (oid == 0)], 3] = 0
        img = Image.fromarray(out, 'RGBA')
        s.OFF = OFF
        for fn in s.post:
            img = fn(img, s)
        return stylize(img)

    def screen(s, x, y, z):
        return x, round(y * KY) + s.OFF - (z + ZB)


def _deco(S, m, d):
    u, fz, base = S['u'], S['fz'], S['base']
    k = d['kind']

    def paint(mask, c):
        base[mask] = c

    if k == 'open':
        mm = m & (u >= d['u0']) & (u < d['u1']) & (fz >= d['z0']) & (fz < d['z1'])
        depth = (fz - d['z0']) / max(1, d['z1'] - d['z0'])
        base[mm] = A['dark'] * (0.7 + 0.6 * depth[mm])[:, None]
        paint(m & (u >= d['u0']) & (u < d['u1']) & (np.abs(fz - d['z1']) < 2), A['oak'])
        return
    du = u - d['u']; zr = fz - d['z0']; w, h = d['w'], d['h']; hw = w / 2
    if k == 'lancet':
        sp = h - w * 0.85

        def pointed(e):
            R = w + e
            return (np.abs(du) < hw + e) & (zr >= 0) & ((zr < sp) | ((((du + hw) ** 2 + (zr - sp) ** 2) < R * R) &
                                                         (((du - hw) ** 2 + (zr - sp) ** 2) < R * R)))
        op = m & pointed(0); sur = m & pointed(3) & (zr >= -2)
        hood = m & pointed(5) & ~pointed(3) & (zr >= sp - 2)
        paint(hood, A['gold'] if d.get('gold') else A['stone_top'] * 1.1)
        paint(sur, A['stone_top']); paint(op, A['glass'])
        lead = ((np.floor(du + zr) % 5) == 0) | ((np.floor(du - zr + 40) % 5) == 0)
        paint(op & lead, A['glass'] * 0.5)
        paint(op & (du < -1) & (zr > sp * 0.4) & (zr < sp + 3) & ~lead, A['glass'] * 1.8)
        if d.get('lights', 1) == 2: paint(op & (np.abs(du) < 1.2), A['stone_top'])
        paint(m & (np.abs(du) < hw + 4) & (zr >= -4) & (zr < -1), A['stone_top'] * 1.1)
        paint(m & (np.abs(du) < hw + 4) & (zr >= -6) & (zr < -4), A['mortar'] * 0.6)
    elif k == 'round':
        sp = h - hw
        ins = (np.abs(du) < hw) & (zr >= 0) & ((zr < sp) | ((du ** 2 + (zr - sp) ** 2 < hw * hw) & (k == 'door_arched')))
        sur = (np.abs(du) < hw + 3) & (zr >= -2) & ((zr < sp) | (du ** 2 + (zr - sp) ** 2 < (hw + 3) ** 2))
        paint(m & sur, A['gold'] if d.get('gold') else A['stone_top']); paint(m & ins, A['glass'])
        lead = ((np.floor(du + zr) % 5) == 0) | ((np.floor(du - zr + 40) % 5) == 0)
        paint(m & ins & lead, A['glass'] * 0.5)
        if d.get('rose'):
            rr = np.hypot(du, zr - sp)
            paint(m & ins & (np.abs(rr - hw * 0.55) < 1), A['gold'])
            ang = np.arctan2(zr - sp, du)
            paint(m & ins & (rr < hw - 1) & ((np.floor(ang * 8 / np.pi) % 2) == 0) & (rr > 3), A['glass'] * 1.5)
        paint(m & (np.abs(du) < hw + 4) & (zr >= -4) & (zr < -1), A['stone_top'] * 1.1)
    elif k == 'square':          # timber-frame casement with shutters
        ins = (np.abs(du) < hw) & (zr >= 0) & (zr < h)
        paint(m & (np.abs(du) < hw + 2) & (zr >= -2) & (zr < h + 2), A['oak'])
        paint(m & ins, A['glass'])
        paint(m & ins & ((np.abs(du) < 0.8) | (np.abs(zr - h / 2) < 0.8)), A['oak_l'])
        paint(m & ins & (du < -1) & (zr > h / 2 + 1), A['glass'] * 1.7)
        sh = m & (np.abs(du) >= hw + 2) & (np.abs(du) < hw + 2 + hw * 0.7) & (zr >= 0) & (zr < h)
        paint(sh, np.array([60, 96, 150]) if d.get('blue') else A['oak_l'])
        paint(sh & ((np.floor(zr) % 4) == 0), A['oak'])
        paint(m & (np.abs(du) < hw + 3) & (zr >= -4) & (zr < -2), A['oak'])
    elif k == 'slit':
        paint(m & (np.abs(du) <= 4) & (zr >= -2) & (zr < h + 2), A['stone_top'])
        paint(m & (np.abs(du) <= 1.2) & (zr >= 0) & (zr < h), A['dark'])
        paint(m & (np.abs(zr - h * 0.55) <= 0.8) & (np.abs(du) <= 3.5), A['dark'])
    elif k == 'louvre':          # open bell stage / hay loft opening with slats
        ins = (np.abs(du) < hw) & (zr >= 0) & (zr < h)
        paint(m & ins, A['dark']); paint(m & ins & (np.floor(zr) % 4 == 0), A['oak'])
    elif k.startswith('door'):
        sp = h - hw if k == 'door_arched' else h
        ins = (np.abs(du) < hw) & (zr >= 0) & ((zr < sp) | ((du ** 2 + (zr - sp) ** 2 < hw * hw) & (k == 'door_arched')))
        sur = (np.abs(du) < hw + 3) & (zr >= 0) & ((zr < sp + (0 if k != 'door_arched' else 0)) |
                                                    (du ** 2 + (zr - sp) ** 2 < (hw + 3) ** 2) | (zr < h + 3))
        if k == 'door_arched':
            sur = (np.abs(du) < hw + 3) & (zr >= 0) & ((zr < sp) | (du ** 2 + (zr - sp) ** 2 < (hw + 3) ** 2))
            paint(m & sur, A['gold'] if d.get('gold') else A['stone_top'])
        else:
            paint(m & sur & (zr < h + 3), A['oak'])
        if d.get('open'):
            mm = m & ins
            base[mm] = A['dark'] * (0.7 + 0.5 * np.clip(zr[mm] / h, 0, 1))[:, None]
            return
        paint(m & ins, A['oak'] * 1.15)
        paint(m & ins & (np.floor(du + 100) % 4 == 0), A['oak'] * 0.7)
        paint(m & ins & (np.abs(du) < 0.8) & (w >= 18), A['oak'] * 0.55)
        paint(m & ins & ((np.abs(zr - 8) < 1) | (np.abs(zr - sp + 6) < 1)), A['iron'])
        paint(m & ins & (np.abs(zr - h * 0.45) < 1.3) & (np.abs(np.abs(du) - 3) < 1.3), A['gold'])
        if d.get('cart'):
            paint(m & ins & (np.abs(np.abs(du) - (zr * (hw / h))) < 1.2), A['oak'] * 0.7)


def stylize(img):
    """Pixel-art finish: dark outline round the silhouette and along strong material breaks, colour grading
    (shadows cool violet, lights warm), a soft rim light on top-left edges."""
    a = np.array(img).astype(np.float32)
    al = a[..., 3] > 0
    rgb = a[..., :3]
    lum = rgb.mean(2)
    # colour grade
    sh = np.clip((110 - lum) / 110, 0, 1)[..., None]
    hi = np.clip((lum - 150) / 105, 0, 1)[..., None]
    rgb = rgb + sh * np.array([-6, -10, 14]) + hi * np.array([10, 6, -8])
    rgb = (rgb - 128) * 1.06 + 128
    # interior lines: strong luminance steps get a dark 1 px line on the darker side
    gy = np.zeros_like(lum); gy[1:] = lum[1:] - lum[:-1]
    gx = np.zeros_like(lum); gx[:, 1:] = lum[:, 1:] - lum[:, :-1]
    edge = (np.abs(gy) > 70) | (np.abs(gx) > 70)
    rgb[edge & al] *= 0.72
    # silhouette outline
    out = al & ~ndimage.binary_erosion(al)
    rgb[out] = rgb[out] * 0.35 + np.array([40, 26, 30]) * 0.65
    # rim light on the top-left edges of solid shapes
    up = np.zeros_like(al); up[1:] = al[:-1]
    left = np.zeros_like(al); left[:, 1:] = al[:, :-1]
    rim = al & (~up | ~left) & ~out
    rgb[rim] = rgb[rim] * 0.8 + 255 * 0.2
    a[..., :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')
