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
    stone=(232, 182, 92), stone_top=(246, 212, 140), mortar=(92, 54, 22), gold=(232, 176, 40),
    gold_d=(150, 96, 20), slate=(52, 98, 214), slate_d=(22, 36, 110), ridge=(200, 186, 160),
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
    def __init__(s, w, h, ground='grass', margin=40, K=2, clear=False):
        # drawn K times finer than the game (like the painted keep art, which is downscaled into the game);
        # every input stays in game px, heights are stored in fine px
        s.K = K
        s.W, s.H = w * K, h * K
        s.Hf = np.zeros((s.H, s.W), np.float32)
        s.MAT = np.full((s.H, s.W), ground, object)
        s.OBJ = np.zeros((s.H, s.W), np.int32)
        s.objs = {0: dict(kind='ground', wall='earth')}
        gy_, gx_ = np.mgrid[0:s.H, 0:s.W].astype(np.float32)
        s.YY, s.XX = (gy_ + 0.5) / K, (gx_ + 0.5) / K
        s.deco = []          # (oid, fn) face decorations
        s.post = []          # image-space callbacks
        s.ground = ground
        s.clear = clear          # True: grass ground is left transparent (building + its paving only)

    # ------------------------------------------------------------------ shapes
    def new(s, **kw):
        oid = len(s.objs)
        kw.setdefault('wall', 'ashlar'); kw.setdefault('courses', [])
        for key in ('eave', 'x0', 'x1', 'y0', 'y1', 'cx', 'cy', 'r'):
            if key in kw: kw[key] = kw[key] * s.K
        kw['courses'] = [c * s.K for c in kw['courses']]
        s.objs[oid] = kw
        return oid

    def rect(s, x0, y0, x1, y1):
        return (s.XX >= x0) & (s.XX < x1) & (s.YY >= y0) & (s.YY < y1)

    def circ(s, cx, cy, r):
        return (s.XX - cx) ** 2 + (s.YY - cy) ** 2 < r * r

    def put(s, mask, z, mat, oid, mode='max'):
        z = np.broadcast_to(np.asarray(z, np.float32) * s.K, s.Hf.shape)
        m = mask & (z >= s.Hf) if mode == 'max' else mask
        s.Hf[m] = z[m]; s.MAT[m] = mat; s.OBJ[m] = oid

    def paint_ground(s, mask, mat):
        m = mask & (s.Hf <= 0.5 * s.K)
        s.MAT[m] = mat

    def box(s, x0, y0, x1, y1, h, wall='ashlar', top='walk', **kw):
        o = s.new(kind='box', wall=wall, eave=h, x0=x0, x1=x1, y0=y0, y1=y1, **kw)
        s.put(s.rect(x0, y0, x1, y1), h, top, o)
        return o

    def cyl(s, cx, cy, r, h, wall='ashlar', top='walk', **kw):
        o = s.new(kind='cyl', wall=wall, eave=h, cx=cx, cy=cy, r=r, **kw)
        s.put(s.circ(cx, cy, r), h, top, o)
        return o

    def gable(s, x0, y0, x1, y1, eave, pitch=0.9, axis='x', obj=None, mat='slate', over=6, verge=2):
        """Gabled roof. axis='x': ridge runs east-west (south slope faces the camera). 'over' = eaves overhang,
        'verge' = overhang past the gable ends (small, so a south gable wall stays in view)."""
        o = obj if obj is not None else s.new(kind='box', wall='plaster', eave=eave, x0=x0, x1=x1, y0=y0, y1=y1)
        s.objs[o].update(eave=eave * s.K, roof=mat, ridge_axis=axis)
        if axis == 'x':
            X0, Y0, X1, Y1 = x0 - verge, y0 - over, x1 + verge, y1 + over
        else:
            X0, Y0, X1, Y1 = x0 - over, y0 - verge, x1 + over, y1 + verge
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
        s.objs[o].update(eave=eave * s.K, roof=mat)
        X0, Y0, X1, Y1 = x0 - over, y0 - over, x1 + over, y1 + over
        m = s.rect(X0, Y0, X1, Y1)
        d = np.minimum.reduce([s.YY - Y0, Y1 - 1 - s.YY, s.XX - X0, X1 - 1 - s.XX])
        s.put(m, eave - 3 + pitch * d, mat, o)
        dm = np.where(m, d, -1)
        s.objs[o]['ridge_mask'] = m & (ndimage.maximum_filter(dm, 3) <= dm + 0.001) & (dm > 4)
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
        s.objs[o].update(roof=mat, eave=min(base * s.K, s.objs[o].get('eave', base * s.K)))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
        t = np.maximum(np.abs(s.XX - cx) / hw, np.abs(s.YY - cy) / hh)
        s.put(s.rect(x0, y0, x1, y1), base + height * (1 - t), mat, o)
        if finial:
            s.put(s.circ(cx, cy, 2.2), base + height + 10, 'gold', o)
        return o

    def battlements(s, mask, z, oid, thick=8, merlon=14, gap=9, mh=14, along=None):
        band = mask & ~ndimage.binary_erosion(mask, iterations=thick * s.K)
        s.put(band, z + 16, 'stone_top', oid)
        if along is None:
            along = s.XX + s.YY
        mer = band & ((along % (merlon + gap)) < merlon)
        s.put(mer, z + 16 + mh, 'stone_top', oid)

    # ------------------------------------------------------------------ face details
    def _sc(s, d):
        for key in ('u', 'z0', 'w', 'h', 'u0', 'u1', 'z1'):
            if key in d: d[key] = d[key] * s.K
        d['K'] = s.K
        return d

    def window(s, o, u, z0, kind='lancet', w=12, h=30, **kw):
        s.deco.append((o, s._sc(dict(kind=kind, u=u, z0=z0, w=w, h=h, **kw))))

    def door(s, o, u, z0=0, w=20, h=38, kind='arched', **kw):
        s.deco.append((o, s._sc(dict(kind='door_' + kind, u=u, z0=z0, w=w, h=h, **kw))))

    def opening(s, o, u0, u1, z0, z1):
        s.deco.append((o, s._sc(dict(kind='open', u0=u0, u1=u1, z0=z0, z1=z1))))

    # ------------------------------------------------------------------ render
    def render(s):
        W, H = s.W, s.H
        K = s.K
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
        mat = s.MAT[gy, gx]; oid = s.OBJ[gy, gx]
        roofm = (mat == 'slate') | (mat == 'thatch') | (mat == 'plankroof') | (mat == 'stoneslab')
        is_top = zz >= htop - np.where(roofm, 3 * K, 0)          # slopes: the gap rows between cells are roof surface too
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
        Hsm = ndimage.gaussian_filter(s.Hf, 0.7 * K)
        gyd, gxd = np.gradient(Hsm)
        nl = np.sqrt(gxd ** 2 + gyd ** 2 + 1)
        lam = (-gxd * SUN[0] - gyd * SUN[1] + SUN[2]) / nl

        # ---- tops
        t = is_top
        tx, ty, tz, tm, to = gx[t], gy[t], zz[t], mat[t], oid[t]
        c = np.zeros((t.sum(), 3), np.float32)
        noise = rng.normal(0, 1, (t.sum(), 1)).astype(np.float32)

        def M(name): return tm == name
        txr, tyr = tx, ty
        tx, ty = tx // K, ty // K                      # ground textures in game px (blocks stay game-sized)
        m = M('grass') | M('lawn'); c[m] = A['grass'] * (0.9 + 0.14 * hsh(tx[m] // 3, ty[m] // 3)[:, None]) + noise[m] * 4
        tuft = m & (hsh(tx, ty) > 0.97); c[M('lawn')] *= np.array([0.9, 1.04, 0.86], np.float32); c[tuft] = A['grass'] * 1.22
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
        for nm in ('slate', 'thatch', 'plankroof', 'stoneslab'):
            m = M(nm)
            if not m.any(): continue
            ax = np.abs(gyd[tyr[m], txr[m]]) >= np.abs(gxd[tyr[m], txr[m]])
            along = np.where(ax, txr[m], tyr[m]).astype(np.int64)
            TH, TW = 8 * K, 12 * K
            row = np.floor(tz[m] / TH).astype(np.int64)
            ao = along + (row % 2) * (TW // 2)
            if nm == 'slate':
                fr = np.floor(tz[m]).astype(np.int64) % TH; tl = ao % TW
                cc = A['slate'] * (0.84 + 0.26 * hsh(ao // TW, row))[:, None]
                hue = hsh(ao // TW, row, 4)[:, None]
                cc = cc + np.array([-8, 8, 20], np.float32) * (hue > 0.7) + np.array([16, 0, -24], np.float32) * (hue < 0.1)
                grad = (fr / TH)[:, None]
                cc = cc * (0.86 + 0.24 * grad)                                                # each tile lighter at its top
                lip = (fr >= TH - 4) & (fr <= TH - 3)
                cc[lip] = cc[lip] * 0.45 + np.array([160, 200, 255]) * 0.55                  # lit upper lip
                cc[(tl <= 2) & (tl >= 1)] = cc[(tl <= 2) & (tl >= 1)] * 0.8 + np.array([150, 190, 255]) * 0.2
                cc[(fr <= 1) | (tl == 0)] = A['slate_d']                                     # dark outline
                cc[(fr <= 4) & ((tl == 1) | (tl == TW - 1))] = A['slate_d']                  # rounded corners
                cc[(fr <= 2) & ((tl == 2) | (tl == TW - 2))] = A['slate_d']
                crack = (hsh(ao // TW, row, 9) > 0.9) & (np.abs(tl - TW // 2 - (fr - TH // 2)) < 0.6)
                cc[crack] = A['slate_d'] * 1.2
            elif nm == 'stoneslab':
                TH2, TW2 = 10 * K, 18 * K
                row = np.floor(tz[m] / TH2).astype(np.int64); ao = along + (row % 2) * (TW2 // 2)
                fr = np.floor(tz[m]).astype(np.int64) % TH2; tl = ao % TW2
                cc = A['stone_top'] * (0.78 + 0.2 * hsh(ao // TW2, row, 2))[:, None] * (0.88 + 0.16 * (fr / TH2))[:, None]
                cc[(fr >= TH2 - 3) & (fr <= TH2 - 2)] = cc[(fr >= TH2 - 3) & (fr <= TH2 - 2)] * 0.6 + 255 * 0.4
                lich = hsh(ao // 3, tz[m] // 3, 7) > 0.93
                cc[lich] = cc[lich] * 0.6 + np.array([150, 160, 90]) * 0.4
                cc[(fr <= 1) | (tl == 0)] = A['mortar']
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
                k2 = m & (to == oo) & rm[tyr, txr]
                rc = A['stone_top'] if s.objs[oo].get('ridge') == 'stone' else A['gold']
                c[k2] = rc * (0.8 + 0.3 * ((txr[k2] + tyr[k2]) % (8 * K) < 2))[:, None]   # gilded (or stone) ridge capping
        for nm in ('gold', 'iron', 'water', 'hay', 'dark', 'lead', 'oak', 'plank', 'clay'):
            m = M(nm)
            if m.any(): c[m] = A[nm] * (0.92 + 0.12 * hsh(tx[m], ty[m]))[:, None]
        m = M('water')
        if m.any():
            c[m] = A['water'] * (0.9 + 0.15 * np.sin(tx[m] * 0.5 + ty[m] * 0.9))[:, None]
            c[m & (hsh(tx // 2, ty) > 0.94)] = np.array([200, 230, 250])
        m = M('plank')
        if m.any(): c[m][(ty[m] % 6) == 0] = A['oak']
        lt = lam[tyr, txr]
        shade = 0.6 + 0.5 * np.clip(lt, 0, 1)
        shd = tz < Ssh[tyr, txr] - K
        shade = np.where(shd, 0.62 + 0.06 * np.clip(lt, 0, 1), shade)
        c *= shade[:, None]
        ao = np.clip(ndimage.gaussian_filter(s.Hf, 8 * K) - s.Hf, 0, 50 * K) / (50 * K)
        c *= (1 - 0.3 * ao[tyr, txr] * (tz < 2 * K))[:, None]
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
        split = np.array([s.objs[o].get('split', 0) for o in fo], np.float32)        # fine px: below it, 'lower' wall
        lowk = np.array([s.objs[o].get('lower', s.objs[o].get('wall', 'ashlar')) for o in fo]) if nf else np.array([])
        wallk = np.where(fz < split, lowk, wallk)
        eave = np.array([s.objs[o].get('eave', 1e9) for o in fo], np.float32)
        roofed = np.array(['roof' in s.objs[o] for o in fo])
        # roof underside / eaves lip: face pixels above the eave on roofed objects show the roof edge or a gable
        ax_x = np.array([s.objs[o].get('ridge_axis') == 'x' for o in fo])
        lip = roofed & (fz >= eave - 3)
        gable_end = lip & ~ax_x & (fm == 'slate') & False
        # ashlar: blocks 16 x 8 game px, drawn in fine px with 1-px dark joints, lit top edge, shaded foot
        ash = (wallk == 'ashlar')
        BH, BW = 8 * K, 16 * K
        course = np.floor(fz / BH).astype(np.int64); uo = np.floor(u + (course % 2) * (BW // 2)).astype(np.int64)
        fzr = np.floor(fz).astype(np.int64) % BH; ur = uo % BW
        b = A['stone'] * (0.86 + 0.2 * hsh(uo // BW, course, fo))[:, None]
        b = b * (0.92 + 0.14 * (fzr / BH))[:, None]                               # each block lighter toward its top
        speck = hsh(np.floor(u), np.floor(fz), 3)
        b[speck > 0.93] *= 0.86; b[speck < 0.05] *= 1.1                       # sandstone grain
        b[(fzr == BH - 2)] = b[(fzr == BH - 2)] * 0.45 + np.array([255, 238, 176]) * 0.55
        b[(ur == 1)] = b[(ur == 1)] * 0.75 + np.array([255, 232, 160]) * 0.25
        b[(fzr == 1)] *= 0.72
        b[(ur == BW - 1)] *= 0.78
        chip = (hsh(uo // BW, course, 5) > 0.85) & (fzr >= BH - 4) & (ur >= BW - 5) & ((BW - ur) + (BH - fzr) < 7)
        b[chip] = A['mortar'] * 1.3
        b[(fzr == 0) | (ur == 0) | (fzr == BH - 1)] = A['mortar']
        moss_b = (hsh(uo // BW, course, 21) > 0.94) & (fzr < 4)
        b[moss_b] = b[moss_b] * 0.55 + np.array([110, 150, 50]) * 0.45
        base[ash] = b[ash]
        # rubble
        rb = wallk == 'rubble'
        course2 = np.floor(fz / (6 * K)).astype(np.int64); uo2 = np.floor(u + (course2 % 2) * 5 * K).astype(np.int64)
        per = (7 + course2 % 4) * K
        b = A['stone'] * 0.85 * (0.8 + 0.3 * hsh(uo2 // per, course2, 3))[:, None]
        j = (np.floor(fz) % (6 * K) == 0) | (uo2 % per == 0); b[j] = A['mortar'] * 0.85
        base[rb] = b[rb]
        # timber frame: stone plinth, plaster panels, oak posts every 26 game px, rails, braces
        tf = wallk == 'timber'
        ug, zg = u / K, fz / K
        b = np.tile(A['plaster'], (nf, 1)) * (0.93 + 0.07 * hsh(u // 3, fz // 3))[:, None]
        b *= (1 - 0.1 * (hsh(u // 9, fz // 9, 2) > 0.8))[:, None]                 # patchy limewash
        pu = np.floor(ug) % 26
        post = pu < 4
        tb = split / K                                                  # timber starts here (0 = on its own plinth)
        eg = eave / K
        zl = zg - tb
        mid = np.where(tb > 0, (eg - tb) * 0.5, 34)
        rail = (np.abs(zl - mid) < 2) | (np.abs(zg - (eg - 4)) < 2) | ((tb > 0) & (zl >= 0) & (zl < 4))
        brace = ((np.abs((pu - 4) - (zl - mid - 2) * 0.9) < 1.4) & (zl > mid + 2) & (zg < eg - 6)) | \
                ((np.abs((pu - 4) - (mid - zl) * 0.9) < 1.4) & (zl < mid) & (zl > np.where(tb > 0, 4, 10)))
        wood = post | rail | brace
        grain = (0.88 + 0.16 * hsh(np.floor(u / 2), np.floor(fz / 7), 4))
        b[wood] = A['oak'][None] * grain[wood][:, None]
        b[post & (np.floor(u) % (26 * K) < 1)] = A['oak'] * 0.55                     # dark edges of the posts
        b[post & (np.floor(u) % (26 * K) == 4 * K - 1)] = A['oak'] * 0.55
        b[post & (np.floor(u) % (26 * K) == 1)] = A['oak_l'] * 1.1
        b[wood & (hsh(np.floor(u / K), np.floor(fz / K), 8) > 0.97)] = A['iron']            # peg heads
        plinth = (zg < 10) & (tb == 0)
        b[plinth] = (A['stone'] * 0.9)[None] * (0.9 + 0.15 * hsh(np.floor(ug / 12), np.floor(zg / 5)))[plinth][:, None]
        b[plinth & ((np.floor(fz) % (5 * K) == 0) | (np.floor(u + (fz // (5 * K)) * 6 * K) % (12 * K) == 0))] = A['mortar']
        base[tf] = b[tf]
        # plank sheds
        pk = wallk == 'plank'
        b = A['plank'] * (0.82 + 0.24 * hsh(np.floor(u / (7 * K)), 2))[:, None]
        b *= (0.92 + 0.12 * hsh(np.floor(u / 2), np.floor(fz / 9), 6))[:, None]
        b[(np.floor(u) % (7 * K)) == 0] = A['oak'] * 0.6
        b[(np.floor(u) % (7 * K)) == 1] = A['plank'] * 1.12
        b[np.abs(fz / K - 18) < 1.2] = A['oak']
        base[pk] = b[pk]
        # plaster (gable infill)
        pl = wallk == 'plaster'
        base[pl] = A['plaster'] * (0.94 + 0.06 * hsh(u // 4, fz // 4))[pl][:, None]
        # gable triangles above the eave of x-ridged roofs never show; for y-ridged (gable end faces south):
        ge = roofed & ~ax_x & (fz >= eave) & (fm != 'gold')
        gb = np.tile(A['plaster'], (nf, 1))
        if (ge & ash).any(): gb[ge & ash] = base[ge & ash]
        base[ge & ~ash] = gb[ge & ~ash]
        base[ge & ~ash & ((np.floor(u) % (10 * K)) < 2 * K)] = A['oak']
        # roof edges: verge / eaves board seen from below (slate pixels on faces)
        RM = (fm == 'slate') | (fm == 'thatch') | (fm == 'plankroof') | (fm == 'stoneslab')
        sl = RM & ((fz >= eave - 4 * K) | ~roofed)
        sl &= ~(roofed & ~ax_x & (fz < topz - 4 * K))            # south gable of a north-south roof: wall, not slates
        fm = np.where(RM & ~sl, 'wallface', fm)
        base[sl & (fm == 'stoneslab')] = A['stone'] * 0.6
        base[sl & (fm == 'slate')] = A['slate_d']
        base[sl & (fm == 'thatch')] = A['thatch'] * 0.65
        base[sl & (fm == 'plankroof')] = A['oak']
        # eaves shadow just below the roof on the wall
        under = roofed & ~sl & (fz > eave - 9 * K) & (fz < eave)
        base[under] *= 0.62
        for nm in ('gold', 'iron', 'hay', 'dark', 'water', 'stone_top', 'oak', 'plank', 'clay'):
            mm = fm == nm
            if not mm.any(): continue
            if nm == 'stone_top':
                mm &= ~ash & ~tf
                base[mm] = A['stone'] * (0.9 + 0.12 * hsh(u[mm] // (14 * K), fz[mm] // (8 * K)))[:, None]
            else:
                base[mm] = A[nm] * 0.8
        ground = fo == 0
        base[ground] = A['dirt'] * 0.7
        # string courses
        for k, o in s.objs.items():
            mm = fo == k
            for zc in o.get('courses', []):
                band = mm & (fz >= zc - K) & (fz < zc + 2 * K)
                gc = A['gold'] if o.get('gold_course') else A['stone_top'] * 1.03
                base[band] = gc
                base[band & (np.floor(fz) == zc + 2 * K - 1)] = gc * 0.5 + 255 * 0.5          # lit top of the band
                base[band & (np.floor(fz) == zc - K)] = gc * 0.6
                base[mm & (fz >= zc - 3 * K) & (fz < zc - K)] = A['mortar'] * 0.8

        # machicolation: a corbel table carrying the parapet - stepped stone corbels every 14 game px, each with a
        # dark drop-hole between, a lit lip on every step
        for k, o in s.objs.items():
            if 'machi' not in o: continue
            mm = fo == k
            z1 = o['machi'] * K; z0 = z1 - 16 * K
            cz = fz - z0
            cu = np.floor(u) % (14 * K)
            band = mm & (cz >= 0) & (cz < 16 * K)
            step = np.floor(cz / (4 * K))                                  # 3 stepped corbel courses + top slab
            half = np.where(cz >= 12 * K, 99, (3 + 0.75 * step) * K)
            corb = band & (np.abs(cu - 7 * K) < half)
            hole = band & ~corb & (cz >= 2 * K)
            corb |= band & (cz < 2 * K) & False
            hd = np.clip(cz / (16 * K), 0, 1)
            base[hole] = (A['dark'] * (0.6 + 0.5 * hd[hole])[:, None])
            cc = A['stone_top'] * (0.85 + 0.15 * (cz / (16 * K)))[:, None]
            cc[(np.floor(cz) % (4 * K)) == 4 * K - 1] = A['stone_top'] * 0.5 + 255 * 0.5
            cc[(np.floor(cz) % (4 * K)) == 0] = A['mortar']
            cc[np.abs(np.abs(cu - 7 * K) - half + 1) < 1] = A['mortar']
            base[corb] = cc[corb]
            ring = mm & (fz >= z1) & (fz < z1 + 3 * K)                        # moulded string under the parapet
            base[ring] = A['gold'] if o.get('gold_course') else A['stone_top']
            base[ring & (np.floor(fz) == z1 + 3 * K - 1)] = A['gold'] * 0.5 + 255 * 0.5
        for k, o in s.objs.items():
            mm = fo == k
            if not mm.any(): continue
            if o.get('kind') == 'box' and o.get('wall') == 'ashlar' and 'x0' in o:
                for edge, sgn in ((o['x0'], 1), (o['x1'], -1)):
                    du_ = (u - edge) * sgn
                    q = np.floor(fz / (10 * K)).astype(np.int64)
                    wq = np.where(q % 2 == 0, 14 * K, 9 * K)
                    qm = mm & (du_ >= 0) & (du_ < wq) & (fz < o.get('eave', 1e9) - 2 * K)
                    qz = np.floor(fz) % (10 * K)
                    qc = A['stone_top'] * (0.92 + 0.08 * hsh(q, edge))[:, None] * (0.9 + 0.12 * qz / (10 * K))[:, None]
                    qc[(qz == 10 * K - 2)] = qc[(qz == 10 * K - 2)] * 0.5 + 255 * 0.5
                    qc[(qz == 0) | (qz == 10 * K - 1) | (np.abs(du_ - wq + 1) < 1) | (du_ < 1)] = A['mortar']
                    base[qm] = qc[qm]
            if 'roof' in o and o.get('wall') in ('ashlar', 'timber', 'plaster'):
                ev = o['eave']
                cu = np.floor(u) % (22 * K)
                cz = fz - (ev - 10 * K)
                # carved corbel: wider at the top, a rounded foot, lit left face
                width = np.where(cz > 4 * K, 6 * K, 3 * K + cz * 0.75)
                cb = mm & (cz >= 0) & (fz < ev - 3 * K) & (cu < width)
                cc = np.tile(A['oak_l'], (len(u), 1))
                cc[(cu < 1) | (np.abs(cu - width + 1) < 1) | (cz < 1)] = A['oak'] * 0.5
                cc[(cu >= 1) & (cu < 2)] = A['oak_l'] * 1.3
                base[cb] = cc[cb]
                fascia = mm & (fz >= ev - 3 * K) & (fz < ev)
                base[fascia] = A['oak'] * 1.1
                base[fascia & (np.floor(fz) == ev - 1)] = A['oak_l'] * 1.3
                base[mm & (np.floor(fz) == ev - 3 * K)] = A['oak'] * 0.5
        for k, o in s.objs.items():
            if not o.get('jetty'): continue
            mm = fo == k
            zj = o['split']
            bm = mm & (fz >= zj) & (fz < zj + 5 * K)                          # bressumer: the beam the upper floor sits on
            bc = A['oak'] * (0.9 + 0.15 * hsh(np.floor(u / (6 * K)), 3))[:, None]
            bc[np.floor(fz) == zj + 5 * K - 1] = A['oak_l'] * 1.3
            bc[np.floor(fz) == zj] = A['oak'] * 0.45
            base[bm] = bc[bm]
            sh = mm & (fz >= zj - 7 * K) & (fz < zj)
            base[sh] *= (0.55 + 0.45 * ((zj - fz[sh]) / (7 * K)))[:, None]          # the overhang's shadow on the stone
            cu = np.floor(u) % (26 * K)
            cz = zj - fz
            br = mm & (cz > 0) & (cz < 12 * K) & (cu < 4 * K) & (cu > (cz / (12 * K)) * 3 * K)  # curved brackets under each post
            base[br] = A['oak'] * 0.95
            base[br & (cu < (cz / (12 * K)) * 3 * K + K)] = A['oak_l'] * 1.2
        S_ = dict(u=u, fz=fz, base=base, fo=fo)
        for o, d in s.deco:
            _deco(S_, fo == o, d)
        lamf = hn[:, 0] * SUN[0] + hn[:, 1] * SUN[1]
        fsh = 0.55 + 0.42 * np.clip(lamf / np.hypot(*SUN[:2]), 0, 1)
        fshd = fz < Ssh[np.minimum(fy + K, H - 1), fx] - K
        fs = np.where(fshd, 0.58, fsh)
        # weathering: grime rising from the ground, moss on stone near the foot, rain streaks down the walls
        stone_like = (wallk == 'ashlar') | (wallk == 'rubble')
        foot = np.clip(1 - fz / (26 * K), 0, 1) * (fz >= 0)
        base *= (1 - 0.22 * foot)[:, None]
        moss = stone_like & (fz < 18 * K) & (hsh(np.floor(u / (2 * K)), np.floor(fz / (2 * K)), 11) > 0.8 - 0.02 * (18 - fz / K))
        base[moss] = base[moss] * 0.5 + np.array([70, 110, 50], np.float32) * 0.5
        streak = stone_like & (hsh(np.floor(u / (2 * K)), 13)[...] > 0.95)
        base[streak] *= (0.9 + 0.05 * np.sin(fz[streak] * 0.3))[:, None]
        col[f] = base * fs[:, None] + fnoise

        out = np.zeros((SH, W, 4), np.uint8)
        out[sy_i, gx, :3] = np.clip(col, 0, 255).astype(np.uint8)
        out[sy_i, gx, 3] = 255
        out[sy_i[~is_top & (zz < 0) & (oid == 0)], gx[~is_top & (zz < 0) & (oid == 0)], 3] = 0
        if s.clear:
            cl = (oid == 0) & ((mat == 'grass') | ~is_top)
            out[sy_i[cl], gx[cl], 3] = 0
        img = Image.fromarray(out, 'RGBA')
        s.OFF = OFF
        for fn in s.post:
            img = fn(img, s)
        return stylize(img)

    def screen(s, x, y, z):
        return x * s.K, round(y * s.K * KY) + s.OFF - (z * s.K + ZB)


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
        # Gothic lancet set in a thick wall: dressed jamb blocks and voussoirs round the opening, a keystone, a hood
        # mould over the arch ending in label stops, a deep splayed reveal (left jamb and soffit in shadow, right jamb
        # lit by the south-west sun), leaded glass with iron saddle bars, and a projecting sill with its drip shadow.
        Kk = d.get('K', 1)
        sp = h - w * 0.86                                   # springing line of the arch

        def pointed(e):
            R = w + e
            return (np.abs(du) < hw + e) & ((zr < sp) | ((((du + hw) ** 2 + (zr - sp) ** 2) < R * R) &
                                                        (((du - hw) ** 2 + (zr - sp) ** 2) < R * R)))
        E_ = 4 * Kk
        op = m & pointed(0) & (zr >= 0)
        sur = m & pointed(E_) & ~pointed(0) & (zr >= -Kk)
        hood = m & pointed(E_ + 3 * Kk) & ~pointed(E_ + Kk) & (zr >= sp - Kk)
        stops = m & (np.abs(np.abs(du) - (hw + E_ + 2 * Kk)) < 2 * Kk) & (zr >= sp - 4 * Kk) & (zr < sp)
        # surround: jamb blocks (alternating long/short) and arch voussoirs, with mortar joints
        sc = np.tile(A['stone_top'], (len(u), 1)) * (0.92 + 0.1 * hsh(np.floor(zr / (8 * Kk)), np.sign(du), 3))[:, None]
        jamb_joint = (zr < sp) & (np.floor(zr) % (8 * Kk) == 0)
        long_ = (np.floor(zr / (8 * Kk)) % 2) == 0
        jamb_joint |= (zr < sp) & ~long_ & (np.abs(np.abs(du) - hw - 2 * Kk) < 0.6 * Kk)
        ang = np.arctan2(zr - sp, du)
        vous = (zr >= sp) & ((np.floor(ang * 7 / np.pi * 2) % 2) == 0)
        arch_joint = (zr >= sp) & (np.abs(((ang * 14 / np.pi) % 1) - 0.5) > 0.45)
        sc[vous] *= 0.94
        sc[jamb_joint | arch_joint] = A['mortar']
        key = (zr >= h - Kk) & (np.abs(du) < 3 * Kk)
        sc[key] = A['gold'] if d.get('gold') else A['stone_top'] * 1.12
        sc[np.abs(np.abs(du) - (hw + E_)) < 0.7 * Kk] = A['mortar'] * 0.8       # outer edge of the surround
        base[sur] = sc[sur]
        hc = A['gold'] if d.get('gold') else A['stone_top'] * 1.08
        paint(hood | stops, hc)
        paint((hood | stops) & (zr >= sp) & (du < 0) & m, hc * 0.6 + 255 * 0.4)
        # deep reveal
        rv = 2 * Kk
        inner = op & ~pointed(-rv)
        lit_side = inner & (du > 0) & (zr < sp + hw * 0.3)
        base[inner] = A['stone'] * 0.5
        base[lit_side] = A['stone_top'] * 0.92
        glass = op & pointed(-rv)
        gz = zr[glass]; gu = du[glass]
        g = A['glass'] * (0.75 + 0.35 * np.clip(gz / h, 0, 1))[:, None]          # darker low, sky-lit high
        lead = ((np.floor((gu + gz) / Kk) % 5) == 0) | ((np.floor((gu - gz) / Kk + 400) % 5) == 0)
        g[lead] = A['glass'] * 0.45
        bar = (np.floor(gz) % (12 * Kk)) < Kk
        g[bar] = A['iron'] * 1.2
        glint = (gu < -Kk) & (gz > sp * 0.35) & (gz < sp + 2 * Kk) & ~lead
        g[glint] = g[glint] * 0.4 + np.array([200, 225, 255]) * 0.6
        base[glass] = g
        if d.get('belfry'):
            # belfry opening: no glass - open to let the bells be heard. Sloping oak louvre boards fill the lower
            # part (each board: lit top edge, face, dark gap below, so rain is thrown outward); the arch head is open
            # and dark, with the bell's gold shoulder just showing.
            bz = np.floor(zr).astype(np.int64) % (5 * Kk)
            boards = glass & (zr < sp + hw * 0.15)
            bc = np.tile(A['oak'], (len(u), 1)) * 1.1
            bc[bz == 5 * Kk - 1] = A['oak_l'] * 1.35
            bc[bz < Kk] = A['dark'] * 0.8
            bc[(bz >= Kk) & (bz < 2 * Kk)] = A['oak'] * 0.75
            base[boards] = bc[boards]
            head = glass & ~boards
            base[head] = A['dark'] * (0.7 + 0.3 * np.clip((zr[head] - sp) / hw, 0, 1))[:, None]
            bell = head & (np.hypot(du * 1.2, zr - sp - hw * 0.05) < hw * 0.55) & (zr < sp + hw * 0.3)
            base[bell] = A['gold'] * 0.75
            paint(bell & (du < -Kk), A['gold'])
        if d.get('lights', 1) == 2:
            mull = glass & (np.abs(du) < Kk) & (zr < sp + hw * 0.2)
            paint(mull, A['stone_top']); paint(mull & (du > 0), A['stone_top'] * 0.75)
            if d.get('tracery'):
                # two pointed sub-arches under a quatrefoil in the head
                q = hw * 0.5
                for sgn in (-1, 1):
                    c0 = sgn * q
                    sub = glass & (np.abs(np.hypot(du - c0 - sgn * q * 0.5, zr - sp) - q * 1.15) < 0.8 * Kk) & (zr >= sp) & (np.sign(du) == sgn)
                    paint(sub, A['stone_top'])
                hz = sp + hw * 0.95
                rr = np.hypot(du, zr - hz)
                ring = glass & (np.abs(rr - hw * 0.42) < 0.9 * Kk)
                paint(ring, A['stone_top'])
                foil = glass & (rr < hw * 0.42) & (np.minimum(np.abs(du), np.abs(zr - hz)) < 0.7 * Kk)
                paint(foil, A['stone_top'] * 0.9)
                paint(glass & (rr < hw * 0.36) & ~foil, np.array([200, 60, 60]))      # ruby glass in the quatrefoil
        # sill + drip shadow on the wall below
        sw = hw + E_ + 2 * Kk
        paint(m & (np.abs(du) < sw) & (zr >= -3 * Kk) & (zr < -Kk), A['stone_top'] * 1.05)
        paint(m & (np.abs(du) < sw) & (zr >= -Kk) & (zr < 0) & ~op, A['stone_top'] * 0.6 + 255 * 0.4)
        sh = m & (np.abs(du) < sw) & (zr >= -6 * Kk) & (zr < -3 * Kk)
        base[sh] *= 0.6
    elif k == 'rose':
        # rose window: a circle of stone set in a moulded ring; eight petal lights round a central oculus, a gold
        # ring of tracery, ruby and blue glass; centre at z0 + h/2
        Kk = d.get('K', 1)
        R = hw
        cz = d['z0'] + 0 - d['z0']
        zc = h / 2
        rr = np.hypot(du, zr - zc); ang = np.arctan2(zr - zc, du)
        ring = m & (rr < R + 4 * Kk) & (rr >= R)
        paint(ring, A['stone_top']); paint(ring & (np.abs(((ang * 12 / np.pi) % 1) - 0.5) > 0.44), A['mortar'])
        paint(m & (np.abs(rr - R - 4 * Kk) < Kk), A['gold'] if d.get('gold') else A['stone_top'] * 1.1)
        inside = m & (rr < R)
        paint(inside, A['stone_top'] * 0.9)
        petal = inside & (rr > R * 0.38) & (rr < R - 1.5 * Kk) & (np.abs(((ang * 8 / (2 * np.pi)) % 1) - 0.5) < 0.36)
        base[petal] = A['glass'] * (0.8 + 0.5 * (rr[petal] / R))[:, None]
        paint(petal & (np.abs(((ang * 8 / (2 * np.pi)) % 1) - 0.5) < 0.1) & (rr > R * 0.6), np.array([200, 60, 60]))
        paint(inside & (np.abs(rr - R * 0.38) < Kk), A['gold'])
        paint(inside & (rr < R * 0.3), np.array([200, 60, 60]))
        paint(inside & (rr < R * 0.12), A['gold'])
        paint(m & (np.abs(du) < R + 6 * Kk) & (zr >= -3 * Kk) & (zr < -Kk), A['stone_top'] * 1.05)
    elif k == 'cross':
        # mullion-and-transom window: dressed stone surround with long/short jamb blocks, a hood mould with label
        # stops over the head, stone mullion and transom dividing four leaded lights, deep reveal, sill and drip
        Kk = d.get('K', 1)
        E_ = 3 * Kk
        op = m & (np.abs(du) < hw) & (zr >= 0) & (zr < h)
        sur = m & (np.abs(du) < hw + E_) & (zr >= -Kk) & (zr < h + E_) & ~op
        sc = np.tile(A['stone_top'], (len(u), 1)) * (0.9 + 0.1 * hsh(np.floor(zr / (7 * Kk)), np.sign(du), 5))[:, None]
        sc[(np.floor(zr) % (7 * Kk) == 0) & (np.abs(du) >= hw)] = A['mortar']
        sc[np.abs(np.abs(du) - hw - E_ + 0.5) < 0.7 * Kk] = A['mortar'] * 0.8
        base[sur] = sc[sur]
        hood = m & (np.abs(du) < hw + E_ + 2 * Kk) & (zr >= h + E_) & (zr < h + E_ + 2 * Kk)
        stops = m & (np.abs(np.abs(du) - hw - E_ - Kk) < Kk) & (zr >= h - 3 * Kk) & (zr < h + E_)
        hc = A['gold'] if d.get('gold') else A['stone_top'] * 1.08
        paint(hood | stops, hc); paint(hood & (np.floor(zr) == np.floor(h + E_ + 2 * Kk - 1)), hc * 0.5 + 255 * 0.5)
        base[m & (np.abs(du) < hw + E_ + 2 * Kk) & (zr >= h + E_ - 2 * Kk) & (zr < h + E_) & ~sur & ~stops] *= 0.7
        rv = 2 * Kk
        inner = op & ~((np.abs(du) < hw - rv) & (zr < h - rv))
        base[inner] = A['stone'] * 0.5
        base[inner & (du > 0)] = A['stone_top'] * 0.85
        gl = op & ~inner
        gz = zr[gl]; gu = du[gl]
        g = A['glass'] * (0.72 + 0.4 * np.clip(gz / h, 0, 1))[:, None]
        lead = ((np.floor((gu + gz) / Kk) % 4) == 0) | ((np.floor((gu - gz) / Kk + 400) % 4) == 0)
        g[lead] = A['glass'] * 0.45
        glint = (gu < -hw * 0.3) & (gz > h * 0.55) & ~lead
        g[glint] = g[glint] * 0.45 + np.array([200, 225, 255]) * 0.55
        base[gl] = g
        tz = h * (0.62 if d.get('transom', True) else 2)
        mull = op & ((np.abs(du) < 1.2 * Kk) | (np.abs(zr - tz) < 1.2 * Kk))
        if d.get('lights', 2) == 3:
            mull |= op & (np.abs(np.abs(du) - hw / 3) < 1.1 * Kk)
            mull &= ~(op & (np.abs(du) < 1.2 * Kk) & ~(np.abs(zr - tz) < 1.2 * Kk))
        paint(mull, A['stone_top']); paint(mull & (du > 0) & ~(np.abs(zr - tz) < 1.2 * Kk), A['stone_top'] * 0.75)
        sw = hw + E_ + Kk
        paint(m & (np.abs(du) < sw) & (zr >= -3 * Kk) & (zr < -Kk), A['stone_top'] * 1.05)
        base[m & (np.abs(du) < sw) & (zr >= -6 * Kk) & (zr < -3 * Kk)] *= 0.6
        if d.get('bars'):
            paint(op & ~inner & ((np.floor(du + 200 * Kk) % (4 * Kk)) < Kk), A['iron'] * 1.1)
    elif k == 'arcade':
        # open arcade of round/pointed arches on piers; the inside shows the back wall (limewash, lit) and the floor
        Kk = d.get('K', 1)
        n = d['n']; u0, u1 = d['u0'], d['u1']; z1 = d['z1']
        pitch = (u1 - u0) / n
        pw = d.get('pier', 6) * Kk
        within = m & (u >= u0) & (u < u1) & (fz >= 0) & (fz < z1)
        lu = (u - u0) % pitch - pitch / 2                  # position inside a bay, 0 = bay centre
        hwb = pitch / 2 - pw / 2
        spring = z1 - hwb - 4 * Kk
        hole = within & (np.abs(lu) < hwb) & ((fz < spring) | (lu ** 2 + (fz - spring) ** 2 < hwb * hwb))
        dep = np.clip(fz / max(1, spring), 0, 1)
        back = np.tile(A['plaster'], (len(u), 1)) * (0.62 + 0.25 * dep)[:, None]
        back[fz < 6 * Kk] = A['walk'] * 0.75                                   # flagged floor of the walk
        back[(fz < 6 * Kk) & ((np.floor(u) % (12 * Kk)) < Kk)] = A['mortar']
        back[(np.abs(fz - 6 * Kk) < Kk)] = A['stone'] * 0.5                      # skirting shadow
        back[(np.abs(lu + hwb) < 3 * Kk)] *= 0.6                                 # shadow of the left pier
        base[hole] = back[hole]
        pier = within & ~hole
        pc = np.tile(A['stone_top'], (len(u), 1)) * (0.88 + 0.12 * hsh(np.floor(fz / (8 * Kk)), np.floor((u - u0) / pitch)))[:, None]
        pc[(np.floor(fz) % (8 * Kk)) == 0] = A['mortar']
        rr = np.sqrt(lu ** 2 + (fz - spring) ** 2)
        pc[(fz >= spring) & (np.abs(rr - hwb - 2 * Kk) < 0.8 * Kk)] = A['mortar']
        pc[(fz >= spring) & (rr > hwb) & (rr < hwb + 2 * Kk)] *= 1.08
        cap = (np.abs(fz - spring) < 1.5 * Kk) & (np.abs(lu) >= hwb - Kk)
        pc[cap] = A['gold'] if d.get('gold') else A['stone_top'] * 1.12
        base[pier] = pc[pier]
    elif k == 'round':
        sp = h - hw
        ins = (np.abs(du) < hw) & (zr >= 0) & ((zr < sp) | (du ** 2 + (zr - sp) ** 2 < hw * hw))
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
        # cross arrow-loop in a dressed stone frame: tall slit with round oillets at the ends and on the sighting arm,
        # splayed (shaded) reveal, frame blocks with joints
        Kk = d.get('K', 1)
        fr = m & (np.abs(du) <= 5 * Kk) & (zr >= -2 * Kk) & (zr < h + 2 * Kk)
        fc = np.tile(A['stone_top'], (len(u), 1)) * (0.9 + 0.1 * hsh(np.floor(zr / (9 * Kk)), 1))[:, None]
        fc[(np.floor(zr + 2 * Kk) % (9 * Kk)) == 0] = A['mortar']
        fc[np.abs(np.abs(du) - 5 * Kk) < 0.7 * Kk] = A['mortar']
        base[fr] = fc[fr]
        rev = m & (np.abs(du) <= 3 * Kk) & (zr >= 0) & (zr < h)
        base[rev] = A['stone'] * 0.55
        base[rev & (du > Kk)] = A['stone'] * 0.75
        dk = A['dark']
        cy_ = h * 0.55
        slit = (np.abs(du) <= Kk) & (zr >= Kk) & (zr < h - Kk)
        arm = (np.abs(zr - cy_) <= Kk * 0.8) & (np.abs(du) <= 4 * Kk)
        oil = ((du ** 2 + (zr - 2 * Kk) ** 2) < (2.2 * Kk) ** 2) | ((du ** 2 + (zr - h + 2 * Kk) ** 2) < (2.2 * Kk) ** 2)
        paint(m & (slit | arm | oil), dk)
    elif k == 'louvre':          # open bell stage / hay loft opening with slats
        ins = (np.abs(du) < hw) & (zr >= 0) & (zr < h)
        paint(m & ins, A['dark']); paint(m & ins & (np.floor(zr) % 4 == 0), A['oak'])
    elif k.startswith('door'):
        Kk = d.get('K', 1)
        arched = k in ('door_arched', 'door_pointed', 'door_iron')
        sp = h - hw if arched else h
        if k == 'door_pointed' or k == 'door_iron':
            sp = h - w * 0.8
            def shape(e):
                R = w + e
                return (np.abs(du) < hw + e) & (zr >= 0) & ((zr < sp) | ((((du + hw) ** 2 + (zr - sp) ** 2) < R * R) &
                                                               (((du - hw) ** 2 + (zr - sp) ** 2) < R * R)))
        else:
            def shape(e):
                if not arched:
                    return (np.abs(du) < hw + e) & (zr >= 0) & (zr < h + e)
                return (np.abs(du) < hw + e) & (zr >= 0) & ((zr < sp) | (du ** 2 + (zr - sp) ** 2 < (hw + e) ** 2))
        E_ = 4 * Kk
        ins = shape(0)
        sur = shape(E_) & ~ins
        if arched:
            sc = np.tile(A['gold'] if d.get('gold') else A['stone_top'], (len(u), 1))
            ang = np.arctan2(zr - sp, du)
            sc[(zr >= sp) & (np.abs(((ang * 9 / np.pi) % 1) - 0.5) > 0.42)] = A['mortar']      # voussoir joints
            sc[(zr < sp) & ((np.floor(zr) % (9 * Kk)) == 0)] = A['mortar']
            sc[(zr >= h + E_ - 2 * Kk) & (np.abs(du) < 3 * Kk)] = A['gold'] if d.get('gold') else A['stone_top'] * 1.15
            base[m & sur] = sc[m & sur]
            paint(m & shape(E_ + Kk) & ~shape(E_) & (du < 0), A['stone_top'] * 0.6 + 255 * 0.4)
        else:
            paint(m & sur & (zr < h + E_), A['oak'])
            paint(m & sur & (zr >= h) & (zr < h + E_), A['oak_l'] * 1.1)
        if d.get('open'):
            mm = m & ins
            base[mm] = A['dark'] * (0.7 + 0.5 * np.clip(zr[mm] / h, 0, 1))[:, None]
            return
        rv = m & ins & ~shape(-2 * Kk)                                          # the door sits back in its reveal
        if k == 'door_iron':
            plate = np.tile(A['iron'], (len(u), 1)) * (1.0 + 0.25 * hsh(np.floor((du + 100 * Kk) / (7 * Kk)), np.floor(zr / (9 * Kk))))[:, None]
            seams = ((np.floor(du + 100 * Kk) % (7 * Kk)) == 0) | ((np.floor(zr) % (9 * Kk)) == 0)
            plate[seams] = A['dark']
            rivet = ((np.abs(((du + 100 * Kk) % (7 * Kk)) - 1.5 * Kk) < 0.8 * Kk) | (np.abs(((du + 100 * Kk) % (7 * Kk)) - 5.5 * Kk) < 0.8 * Kk)) & \
                    (np.abs((zr % (9 * Kk)) - 4.5 * Kk) < 0.8 * Kk)
            plate[rivet] = np.array([170, 170, 178])
            base[m & ins] = plate[m & ins]
            paint(m & ins & (np.abs(du + hw * 0.4) < 2 * Kk) & (np.abs(zr - h * 0.42) < 2.5 * Kk), A['dark'])   # keyhole plate
            paint(m & ins & (np.abs(du + hw * 0.4) < 0.7 * Kk) & (np.abs(zr - h * 0.42) < 1.5 * Kk), np.array([10, 8, 8]))
            base[rv] = A['stone'] * 0.45
            return
        planks = np.tile(A['oak'], (len(u), 1)) * (1.05 + 0.2 * hsh(np.floor((du + 100 * Kk) / (4 * Kk)), 2))[:, None]
        planks[(np.floor(du + 100 * Kk) % (4 * Kk)) == 0] = A['oak'] * 0.55
        grain = hsh(np.floor((du + 100 * Kk) / Kk), np.floor(zr / (6 * Kk)), 3) > 0.8
        planks[grain] *= 0.85
        base[m & ins] = planks[m & ins]
        if w >= 18 * Kk:
            paint(m & ins & (np.abs(du) < 0.8 * Kk), A['oak'] * 0.45)               # meeting stiles of a double door
        for zs in (8 * Kk, sp - 7 * Kk):                                          # strap hinges with curled ends
            strap = m & ins & (np.abs(zr - zs) < 1.2 * Kk)
            if w >= 18 * Kk:
                strap &= np.abs(du) > 1.5 * Kk
            paint(strap, A['iron'])
            paint(strap & (np.abs(zr - zs - 0.6 * Kk) < 0.5 * Kk), A['iron'] * 1.7)
        studs = m & ins & ((np.abs(((du + 100 * Kk) % (4 * Kk)) - 2 * Kk) < 0.7 * Kk)) & ((np.abs((zr % (6 * Kk)) - 3 * Kk) < 0.7 * Kk)) & \
                (zr > 12 * Kk) & (zr < sp - 10 * Kk)
        if d.get('studs', True):
            paint(studs, A['iron'] * 1.5)
        ring = m & ins & (np.abs(np.hypot(np.abs(du) - (2.5 * Kk if w >= 18 * Kk else -hw * 0.5), zr - h * 0.45) - 2 * Kk) < 0.7 * Kk)
        paint(ring, A['gold'] * 0.9)
        base[rv] = (A['stone'] if arched else A['oak']) * 0.45
        if d.get('cart'):
            paint(m & ins & (np.abs(np.abs(du) - (zr * (hw / h))) < 1.2 * Kk), A['oak'] * 0.7)


def post1x(fn):
    """Run a drawing callback written in game px on a game-px layer, then enlarge it into the fine image."""
    def run(img, S):
        class P_: pass
        p = P_(); p.K = 1
        p.screen = lambda x, y, z: tuple(v // S.K for v in S.screen(x, y, z))
        layer = Image.new('RGBA', (img.width // S.K + 1, img.height // S.K + 1), (0, 0, 0, 0))
        layer = fn(layer, p)
        up = layer.resize((layer.width * S.K, layer.height * S.K), Image.NEAREST).crop((0, 0, img.width, img.height))
        img.alpha_composite(up)
        return img
    return run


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
