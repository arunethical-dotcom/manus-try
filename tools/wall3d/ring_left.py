"""Left half of the ring wall, built as a 3D model to real fortress dimensions and ray-cast in the game's 3/4 view.

Units: 1 unit = 1/15 m (= 1 world px east-west). Ground plan: X = world x, Y = 1.5 * ground world y (so plan units
are isotropic metres*15). Projection (world px): screen_x = X, screen_y = Y*SE - Z*CE with SE = 2/3, CE = 1, i.e.
1 m east-west = 15 px, 1 m north-south = 10 px, 1 m of height = 15 px. Output: 2 HD px per world px.
The plan is the current wall line (walk-level centreline) with the wall-walk at 12 m: ground y = walk-level y + 180.
"""
import math, sys, numpy as np, cv2

SE, CE = 2.0 / 3.0, 1.0
SCALE = 2
LIGHT = np.array([-0.55, 0.42, 0.72]); LIGHT /= np.linalg.norm(LIGHT)
M_WALL, M_WALK, M_COPE, M_MERL, M_TOWER, M_ROOF, M_GOLD, M_DARK, M_FLOOR, M_PLINTH, M_WOOD, M_IRON = range(1, 13)
import os
DOOR = os.environ.get('DOOR', 'pointed')
TOPDOOR = os.environ.get('TOPDOOR', 'now')
TOP_DOORS = []
TOWERPOS = os.environ.get('TOWERPOS', 'straddle')
EAVE_ADD = float(os.environ.get('EAVE_ADD', 0))

# ------------------------------------------------------------------ spec (metres -> units)
m_ = 15.0
HW = 12 * m_                 # wall-walk height
WALK = 7.0 * m_              # walk clear width
PO, PI = 1.3 * m_, 1.3 * m_   # inner parapet = outer: crenellated both sides, mirrored  # outer / inner parapet thickness
PH = 1.0 * m_                # parapet height to the crenel sill (outer) / rail (inner)
COPE_H = PH
ML, MG, MH = 1.8 * m_, 0.7 * m_, 1.2 * m_   # merlon length, crenel, height above sill
TOWER_R = {'drum': 7 * m_, 'gate': 8 * m_, 'turret': 4 * m_}
TOWER_EAVE = {'drum': 17 * m_, 'gate': 18 * m_, 'turret': 14 * m_}
import os as _os
TOWER_EAVE = {k: v + float(_os.environ.get('EAVE_ADD', 0)) * m_ for k, v in TOWER_EAVE.items()}

# walk-level centreline (world px), north gate tower 1 -> anticlockwise -> south gate tower 15
PL = [(5174, 860), (4930, 918), (2690, 918), (1930, 1150), (1030, 1790), (930, 2700), (900, 4590), (880, 4840),
      (1300, 5220), (1770, 5421), (4500, 5421), (4660, 5355), (5085, 5107), (5307, 5040)]
def plan(p): return np.array([p[0], (p[1] + HW) * 1.5])   # walk-level screen -> ground plan units
import os as _o2
if _o2.environ.get('HALF', 'left') == 'right':          # right half = the left half's plan mirrored across the gate axis
    PL = [(2 * 5607.5 - x, y) for x, y in PL]
C = [plan(p) for p in PL]
INSIDE = plan((5608, 3000))
TOWER_ART = {1: ((5174, 732), 'gate'), 3: ((2086, 998), 'drum'), 5: ((1533, 1310), 'drum'), 7: ((912, 1868), 'drum'),
11: ((862, 2611), 'drum'), 13: ((776, 5044), 'drum'),
             17: ((1282, 5319), 'drum'), 21: ((1719, 5513), 'drum'), 19: ((4741, 5505), 'drum'),
             15: ((5307, 5208), 'gate')}


def out_normal(a, b):
    d = (b - a) / np.linalg.norm(b - a); n = np.array([d[1], -d[0]])
    mid = (a + b) / 2
    return n if np.dot(n, mid - INSIDE) > 0 else -n


def offset_poly(off):
    """centreline offset by `off` toward the outside, mitred at every vertex"""
    n = len(C); out = []
    for i in range(n):
        if i == 0:   out.append(C[0] + out_normal(C[0], C[1]) * off); continue
        if i == n - 1: out.append(C[-1] + out_normal(C[-2], C[-1]) * off); continue
        n1 = out_normal(C[i - 1], C[i]); n2 = out_normal(C[i], C[i + 1])
        bis = n1 + n2; bis /= np.linalg.norm(bis)
        out.append(C[i] + bis * off / max(np.dot(bis, n1), 0.3))
    return out


HALF = WALK / 2
L_OUT = offset_poly(HALF + PO); L_PO = offset_poly(HALF); L_PI = offset_poly(-HALF); L_IN = offset_poly(-HALF - PI)

# towers: nearest point on the centreline to the art centre (art centre sits ~130 px above the walk)
def nearest(p):
    best = None
    for i in range(len(C) - 1):
        a, b = C[i], C[i + 1]; d = b - a; t = np.clip(np.dot(p - a, d) / np.dot(d, d), 0, 1); q = a + d * t
        dist = np.linalg.norm(p - q)
        if best is None or dist < best[0]: best = (dist, q, i)
    return best
CUM = [0.0]
for i in range(len(C) - 1): CUM.append(CUM[-1] + np.linalg.norm(C[i + 1] - C[i]))
def at(s):
    i = max(0, min(len(C) - 2, int(np.searchsorted(CUM, s, side='right') - 1)))
    return C[i] + (C[i + 1] - C[i]) * ((s - CUM[i]) / (CUM[i + 1] - CUM[i])), i
# balanced set: gate towers at both ends, a tower on every real corner, the straights split evenly (~100 m apart)
# corners pinned; each run between corners split into equal steps *as seen on screen* (north-south runs look 2/3 as long)
SCUM = [0.0]
for i in range(len(C) - 1): SCUM.append(SCUM[-1] + math.hypot(C[i + 1][0] - C[i][0], (C[i + 1][1] - C[i][1]) * SE))
def s_from_screen(t):
    i = max(0, min(len(C) - 2, int(np.searchsorted(SCUM, t, side='right') - 1)))
    return CUM[i] + (CUM[i + 1] - CUM[i]) * (t - SCUM[i]) / (SCUM[i + 1] - SCUM[i])
PINS = [(0, 2), (2, 2), (4, 2), (7, 1), (9, 2), (10, 1), (13, 0)]    # (vertex, number of equal steps to the next pin)
TOWER_S = []
for (va, nsteps), (vb, _) in zip(PINS[:-1], PINS[1:]):
    for j in range(nsteps): TOWER_S.append(s_from_screen(SCUM[va] + (SCUM[vb] - SCUM[va]) * j / nsteps))
TOWER_S.append(CUM[-1])
TOWERS = []
for k, s in enumerate(TOWER_S):
    s = min(s, CUM[-1]); q, i = at(s)
    gate = k in (0, len(TOWER_S) - 1); kind = 'gate' if gate else 'drum'; r = TOWER_R[kind]
    vi = int(np.argmin([abs(c_ - s) for c_ in CUM]))
    if not gate and abs(CUM[vi] - s) < 2 * m_ and 0 < vi < len(C) - 1:          # corner tower: sits on the bisector
        q = C[vi]; n = out_normal(C[vi - 1], C[vi]) + out_normal(C[vi], C[vi + 1]); n /= np.linalg.norm(n); i = vi
        cosh = float(np.dot(n, out_normal(C[vi - 1], C[vi])))
    else:
        n = out_normal(C[i], C[i + 1]); cosh = 1.0
    if gate: off = 0.0
    elif _os.environ.get('TOWERPOS', 'straddle') == 'back': off = (HALF - 0.05 * m_) / cosh + r     # drum's back touches the walkway
    elif _os.environ.get('WESTCENTER') == '1' and abs(n[0]) > 0.85: off = 0.0   # west-wall towers sit centred on the wall
    else: off = r - HALF / cosh                                       # drum stops at the inner parapet: hidden from the courtyard
    TOWERS.append(dict(id=k, kind=kind, c=q + n * off, r=r, seg=i, n=n, off=off, s=s, gate=gate))
print('towers', len(TOWERS), flush=True)

# ------------------------------------------------------------------ canvas (HD px), tiles
def scr(p3): return np.array([p3[0] * SCALE, (p3[1] * SE - p3[2] * CE) * SCALE])
allp = [scr((p[0], p[1], 0)) for p in L_OUT + L_IN] + [scr((t['c'][0], t['c'][1], TOWER_EAVE[t['kind']] + 2.5 * t['r'])) for t in TOWERS] \
     + [scr((t['c'][0] + s * t['r'], t['c'][1] + t['r'], 0)) for t in TOWERS for s in (-1, 1)] + [scr((t['c'][0], t['c'][1] - t['r'], TOWER_EAVE[t['kind']] + 2.5 * t['r'])) for t in TOWERS]
allp = np.array(allp)
GX0, GY0 = (np.floor(allp.min(0)) - 40).astype(int); GX1, GY1 = (np.ceil(allp.max(0)) + 40).astype(int)
GW, GH = GX1 - GX0, GY1 - GY0
if _os.environ.get('FIXCANVAS') == '1': GX0, GY0, GW, GH = 1415, 740, 9479, 10712      # keep the agreed canvas
print('canvas HD', GW, GH, 'origin', GX0, GY0, flush=True)

exec(open('/tmp/prims.py').read())
SHADE = compile(open('/tmp/shade.py').read(), 'shade', 'exec')


def band(la, lb, z0, z1, mat, top_mat=None):
    for i in range(len(la) - 1):
        prism([la[i], la[i + 1], lb[i + 1], lb[i]], z0, z1, mat, top_mat)


OID_FORCE = None
A_COR = 1.6 * m_                 # corner merlon reaches 1.6 m along each wall from the bend (3.2 m round the corner)
MH_COR = MH + 0.45 * m_          # and stands 0.45 m taller than the others
CORNERS = []                     # (vertex, convex?) for every real bend not already held by a tower
for v in range(1, len(C) - 1):
    tp = (C[v] - C[v - 1]) / np.linalg.norm(C[v] - C[v - 1]); tn = (C[v + 1] - C[v]) / np.linalg.norm(C[v + 1] - C[v])
    turn = math.degrees(math.acos(np.clip(np.dot(tp, tn), -1, 1)))
    if turn < 8 or any(abs(T['s'] - CUM[v]) < 3 * m_ for T in TOWERS): continue
    CORNERS.append((v, np.dot(tp, out_normal(C[v], C[v + 1])) > 0, math.tan(math.radians(turn) / 2)))
COR_V = {v: tn_ for v, _, tn_ in CORNERS}

MERLONS = []
CLEAR = 0.4 * m_                                    # gap between a tower drum and the parapet's last merlon slot
ML_COR, MH_COR = 2.5 * m_, MH + 0.45 * m_          # corner merlon: longer and taller than the rest
def even_run(f0, f1, k=None):
    """merlon centres filling [f0, f1] with k merlons and k+1 equal gaps; k chosen so the gap is closest to MG"""
    L = f1 - f0
    if k is None:
        k = max(0, int(round((L - MG) / (ML + MG))))
        while k > 0 and (L - k * ML) / (k + 1) < 0.6 * MG: k -= 1
    if k < 1: return []
    g = (L - k * ML) / (k + 1)
    return [f0 + g + ML / 2 + j * (ML + g) for j in range(k)]


def free_runs(i, LA, LB, th):
    """stretches of segment i of one parapet (chains LA/LB) where merlons may stand, in along-coordinates of LA[i]"""
    a0, a1 = LA[i], LA[i + 1]; L = np.linalg.norm(a1 - a0); t = (a1 - a0) / L
    w = (LB[i] - LA[i] + LB[i + 1] - LA[i + 1]) / 2
    us = np.arange(0, L + 0.01, 0.05 * m_); ok = np.ones(len(us), bool)
    for j_, u in enumerate(us):
        p = a0 + t * u + w / 2
        if any(np.linalg.norm(p - T['c']) < T['r'] + CLEAR for T in TOWERS): ok[j_] = False
    for v in (i, i + 1):
        if v in COR_V:                                   # stop right at the corner merlon's end face
            uc = np.dot((LA[v] + LB[v]) / 2 - a0, t); half = ML_COR / 2 + 0.1 * m_
            ok &= (us > uc + half) if v == i else (us < uc - half)
    runs, start = [], None
    for j_ in range(len(us)):
        if ok[j_] and start is None: start = us[j_]
        if (not ok[j_] or j_ == len(us) - 1) and start is not None:
            runs.append((start, us[j_] if ok[j_] else us[j_ - 1])); start = None
    return runs, a0, t, w


def build_merlons():
    for i in range(len(C) - 1):
        ro, a0, t, w_out = free_runs(i, L_OUT, L_PO, PO)
        ri, b0, _, w_in = free_runs(i, L_PI, L_IN, PI)
        n = out_normal(C[i], C[i + 1])
        for (f0, f1) in ro:
            cs = even_run(f0, f1)
            for u in cs:
                q = a0 + t * u + w_out / 2; MERLONS.append((q[0], q[1], HW + PH, ML + MG, t.copy(), w_out))
        for (f0, f1) in ri:
            # pair with the outer run straight across (same count => merlons stand opposite each other)
            k = None
            for (g0, g1) in ro:
                cs_o = even_run(g0, g1); mid_o = a0 + t * (g0 + g1) / 2 - n * (WALK + PO)
                um = np.dot(mid_o - b0, t)
                if f0 <= um <= f1 and cs_o:
                    gi = ((f1 - f0) - len(cs_o) * ML) / (len(cs_o) + 1)
                    if 0.5 * MG <= gi <= 1.6 * MG: k = len(cs_o)
            for u in even_run(f0, f1, k):
                q = b0 + t * u + w_in / 2; MERLONS.append((q[0], q[1], HW + PH, ML + MG, t.copy(), w_in))
    # corner merlons: one larger block on each parapet, square to the bend's bisector, centred on the mitre
    for v, convex, _ in CORNERS:
        tp = (C[v] - C[v - 1]) / np.linalg.norm(C[v] - C[v - 1]); tn = (C[v + 1] - C[v]) / np.linalg.norm(C[v + 1] - C[v])
        tb = (tp + tn) / np.linalg.norm(tp + tn)
        for (LA, LB) in ((L_OUT, L_PO), (L_PI, L_IN)):
            c = (LA[v] + LB[v]) / 2
            MERLONS.append((c[0], c[1], HW + PH, ML_COR + MG, tb, LB[v] - LA[v], ML_COR, MH_COR))
build_merlons()


def corner_merlons():
    global OID_FORCE
    for v, convex, _ in CORNERS:
        tp = (C[v] - C[v - 1]) / np.linalg.norm(C[v] - C[v - 1]); tn = (C[v + 1] - C[v]) / np.linalg.norm(C[v + 1] - C[v])
        np_, nn = out_normal(C[v - 1], C[v]), out_normal(C[v], C[v + 1])
        for (LA, LB, th) in ((L_OUT, L_PO, PO), (L_PI, L_IN, PI)):
            if convex: A, B, s = LA[v], LB[v], 1
            else:      A, B, s = LB[v], LA[v], -1
            OID_FORCE = len(objs)
            prism([A - tp * A_COR, A, B, A - tp * A_COR - s * np_ * th], HW + PH, HW + PH + MH_COR, M_MERL, M_COPE)
            prism([A, A + tn * A_COR, A + tn * A_COR - s * nn * th, B], HW + PH, HW + PH + MH_COR, M_MERL, M_COPE)
            OID_FORCE = None


def build_door(dn, d, o, style, z0=0.0, w=1.6 * m_):
    """courtyard doorway in the wall face. dn: point on the face, d: along the wall, o: out of the face"""
    global OID_FORCE
    hs = 1.9 * m_ * w / (1.6 * m_); fw = 0.45 * m_; N = 36       # opening width, springing height, frame width
    def top(x, extra=0.0):                                    # top of the opening (extra>0: outer edge of the frame ring)
        if style in ('arch_open', 'arch_wood'):
            R = w / 2 + extra; return hs + math.sqrt(max(R * R - x * x, 0)) if abs(x) <= R else None
        if style.startswith('pointed'):
            R = w + extra; c = w / 2 if x < 0 else -w / 2   # equilateral arch: each side drawn from the opposite springing
            dd = R * R - (x - c) ** 2
            return hs + math.sqrt(dd) if dd >= 0 and abs(x) <= w / 2 + extra else None
        return (2.6 * m_ + (0.0 if extra == 0 else 0.0)) if abs(x) <= w / 2 + extra else None   # square
    z0_ = z0
    def slab(x0, x1, z0, z1, depth, mat):
        a0_, b0_ = dn + d * x0, dn + d * x1
        prism([a0_ - o * 0.05 * m_, b0_ - o * 0.05 * m_, b0_ + o * depth, a0_ + o * depth], z0_ + z0, z0_ + z1, mat, mat)
    fill = M_DARK if style.endswith('open') else M_WOOD
    # the door leaf / dark passage, set back behind the frame
    OID_FORCE = len(objs)
    xs = np.linspace(-w / 2, w / 2, N + 1)
    for x0, x1 in zip(xs[:-1], xs[1:]):
        t_ = top((x0 + x1) / 2) if style != 'square' else 2.6 * m_
        slab(x0, x1, 0, t_, 0.06 * m_, fill)
    OID_FORCE = None
    # stone frame (jambs + arch ring of voussoirs, or jambs + heavy lintel)
    OID_FORCE = len(objs)
    if style == 'square':
        slab(-w / 2 - fw, -w / 2, 0, 2.6 * m_, 0.3 * m_, M_COPE); slab(w / 2, w / 2 + fw, 0, 2.6 * m_, 0.3 * m_, M_COPE)
        OID_FORCE = None
        slab(-w / 2 - fw - 0.15 * m_, w / 2 + fw + 0.15 * m_, 2.6 * m_, 3.3 * m_, 0.38 * m_, M_COPE)      # lintel
        slab(-w / 2 - 0.3 * m_, w / 2 + 0.3 * m_, 0, 0.22 * m_, 0.7 * m_, M_COPE)                        # door step
    else:
        xs = np.linspace(-w / 2 - fw, w / 2 + fw, N + 13)
        for x0, x1 in zip(xs[:-1], xs[1:]):
            xm = (x0 + x1) / 2; to = top(xm, fw); ti = top(xm)
            if to is None: continue
            if ti is None or abs(xm) > w / 2: slab(x0, x1, 0, to, 0.3 * m_, M_COPE)
            else: slab(x0, x1, ti, to, 0.3 * m_, M_COPE)
        OID_FORCE = None
        if style.startswith('pointed'):                                                   # little drip hood
            slab(-w / 2 - fw - 0.1 * m_, -w / 2 - fw + 0.25 * m_, hs - 0.1 * m_, hs + 0.1 * m_, 0.4 * m_, M_COPE)
            slab(w / 2 + fw - 0.25 * m_, w / 2 + fw + 0.1 * m_, hs - 0.1 * m_, hs + 0.1 * m_, 0.4 * m_, M_COPE)
    if style in ('arch_wood', 'pointed', 'square'):                                       # iron straps across the leaf
        for zb in (0.55 * m_, 1.5 * m_):
            slab(-w / 2 + 0.05 * m_, w / 2 - 0.05 * m_, zb, zb + 0.12 * m_, 0.09 * m_, M_IRON)


def scene():
    del TOP_DOORS[:]
    band(L_OUT, L_IN, 0, HW, M_WALL, M_WALK)                    # wall body, walk on top
    if TOWERPOS == 'back':
        for i in range(len(C) - 1):
            ts_ = np.linspace(0, 1, 400); keep = np.ones(len(ts_), bool)
            for j_, t_ in enumerate(ts_):
                pc = (L_OUT[i] + (L_OUT[i + 1] - L_OUT[i]) * t_ + L_PO[i] + (L_PO[i + 1] - L_PO[i]) * t_) / 2
                if any(np.linalg.norm(pc - T['c']) < T['r'] for T in TOWERS if not T['gate']): keep[j_] = False
            j_ = 0
            while j_ < len(ts_):
                if not keep[j_]: j_ += 1; continue
                k_ = j_
                while k_ + 1 < len(ts_) and keep[k_ + 1]: k_ += 1
                t0, t1 = ts_[j_], ts_[k_]
                P = lambda Lc, t_: Lc[i] + (Lc[i + 1] - Lc[i]) * t_
                prism([P(L_OUT, t0), P(L_OUT, t1), P(L_PO, t1), P(L_PO, t0)], HW, HW + PH, M_COPE, M_COPE)
                j_ = k_ + 1
    else:
        band(L_OUT, L_PO, HW, HW + PH, M_COPE, M_COPE)                # outer parapet (merlons stand on it)
    band(L_PI, L_IN, HW, HW + PH, M_COPE, M_COPE)                 # inner parapet
    for T in TOWERS:
        cx, cy = T['c']; r = T['r']; zt = TOWER_EAVE[T['kind']]; kind = T['kind']
        holes = []
        # doors onto the wall-walk: exactly where the walk's centreline runs into the drum, facing along the walk
        sides = (1,) if T['s'] == 0 else (-1,) if T['s'] >= CUM[-1] - 1 else (-1, 1)
        if TOWERPOS == 'back' and not T['gate']:
            ro = -T['n']
            if os.environ.get('TOPTURN') == '1' and -0.5 < ro[1] < 0.7:
                cand = ro + np.array([0.0, 1.0]); cand /= np.linalg.norm(cand)
                ang = math.acos(np.clip(np.dot(cand, ro), -1, 1))
                if ang > math.radians(45):
                    s_ = 1 if (ro[0] * cand[1] - ro[1] * cand[0]) > 0 else -1; a_ = math.atan2(ro[1], ro[0]) + s_ * math.radians(45)
                    cand = np.array([math.cos(a_), math.sin(a_)])
                ro = cand
            tg = np.array([-ro[1], ro[0]])
            TOP_DOORS.append((np.array([cx, cy]) + ro * (r - 0.05 * m_), tg, ro, 'pointed_wood'))
            sides = ()
        for sd in sides:
            ss = T['s']
            while 0 <= ss <= CUM[-1]:
                p, _ = at(ss)
                if np.linalg.norm(p - T['c']) >= r: break
                ss += sd * 0.1 * m_
            a = math.atan2(p[1] - cy, p[0] - cx)
            if TOPDOOR == 'now':
                hw_ = 1.0 * m_ / r; holes.append((a - hw_, a + hw_, HW, HW + 2.3 * m_))   # 2.0 m wide, 3.3 m to the arch top
            elif TOPDOOR == 'passage':                      # the walkway runs straight through: wide open arch
                hw_ = (HALF - 0.4 * m_) / r; holes.append((a - hw_, a + hw_, HW, HW + 2.2 * m_))
            else:                                           # framed door matching the courtyard door
                ro = np.array([math.cos(a), math.sin(a)]); tg = np.array([-ro[1], ro[0]])
                TOP_DOORS.append((np.array([cx, cy]) + ro * (r - 0.05 * m_), tg, ro, TOPDOOR))
        # ground entrance: a doorway in the wall's courtyard face, leading through the wall into the tower
        if not T['gate']:
            ss = T['s'] + (2.5 * m_ if any(abs(T['s'] - c_) < 2 * m_ for c_ in CUM) else 0)
            p, i = at(ss); d = (C[i + 1] - C[i]) / np.linalg.norm(C[i + 1] - C[i]); nn = out_normal(C[i], C[i + 1])
            dn = p - nn * (HALF + PI); o = -nn
            if DOOR == 'frame':
                for (w_, h_, dep, mat) in ((1.7 * m_, 2.9 * m_, 0.25 * m_, M_COPE), (1.1 * m_, 2.3 * m_, 0.32 * m_, M_DARK)):
                    a0_, b0_ = dn + d * w_ / 2, dn - d * w_ / 2
                    prism([a0_ - o * 0.05 * m_, b0_ - o * 0.05 * m_, b0_ + o * dep, a0_ + o * dep], 0, h_, mat, mat)
            else:
                build_door(dn, d, o, DOOR)
        a_out = math.atan2(T['n'][1], T['n'][0])                           # arrow loops on the field side
        for dz in (0.35, 0.65):
            holes.append((a_out - 0.12 * m_ / r, a_out + 0.12 * m_ / r, zt * dz, zt * dz + 1.0 * m_))
        band_h = 1.6 * m_
        if str(T['id']) == os.environ.get('HIDE_TOWER', ''): continue
        cylinder(cx, cy, r, 0, zt - band_h, M_TOWER, M_DARK, holes)
        cylinder(cx, cy, r + 0.6 * m_, zt - band_h, zt, M_TOWER, M_FLOOR if kind == 'turret' else M_DARK)
        for k in range(-9, 10):                                              # corbels under the crown
            a = math.pi / 2 + k * 0.17
            bx, by = cx + math.cos(a) * (r + 0.2 * m_), cy + math.sin(a) * (r + 0.2 * m_)
            tt = np.array([-math.sin(a), math.cos(a)]); o = np.array([math.cos(a), math.sin(a)])
            prism([(bx, by) + tt * 0.35 * m_, (bx, by) - tt * 0.35 * m_, (bx, by) - tt * 0.35 * m_ + o * 0.5 * m_,
                   (bx, by) + tt * 0.35 * m_ + o * 0.5 * m_], zt - band_h - 0.8 * m_, zt - band_h, M_COPE, M_COPE)
        rr = r + 0.6 * m_; nm = max(8, int(2 * math.pi * rr / (2.2 * m_)))
        for k in range(nm):
            a = 2 * math.pi * k / nm
            o = np.array([math.cos(a), math.sin(a)]); tt = np.array([-o[1], o[0]])
            c0 = np.array([cx, cy]) + o * rr; c1 = np.array([cx, cy]) + o * (rr - 0.7 * m_)
            hw_ = 0.65 * m_
            prism([c0 + tt * hw_, c0 - tt * hw_, c1 - tt * hw_, c1 + tt * hw_], zt, zt + 1.3 * m_, M_MERL, M_COPE)
        if kind != 'turret':
            rb = r + 1.2 * m_; zb = zt + 0.5 * m_; za = zb + math.tan(math.radians(55)) * rb
            cone(cx, cy, rb, zb, za, M_ROOF)
            sphere(cx, cy, za + 0.6 * m_, 0.6 * m_, M_GOLD)

    PORCH = os.environ.get('PORCH', 'none')
    for (dn_, tg_, ro_, st_) in TOP_DOORS:
        if PORCH == 'porch':                            # small stone vestibule standing out onto the walkway
            pw, pd = float(os.environ.get('PORCH_W', 1.5)) * m_, float(os.environ.get('PORCH_D', 1.6)) * m_; base = dn_ - ro_ * 0.8 * m_; front = dn_ + ro_ * pd
            prism([base - tg_ * pw, base + tg_ * pw, front + tg_ * pw, front - tg_ * pw], HW, HW + 3.9 * m_, M_TOWER, M_COPE)
            prism([base - tg_ * (pw + 0.2 * m_), base + tg_ * (pw + 0.2 * m_), front + ro_ * 0.25 * m_ + tg_ * (pw + 0.2 * m_),
                   front + ro_ * 0.25 * m_ - tg_ * (pw + 0.2 * m_)], HW + 3.9 * m_, HW + 4.3 * m_, M_COPE, M_COPE)
            for k_ in ((-1, 0, 1) if os.environ.get('PORCH_MERL', '1') == '1' else ()):   # little merlons on the porch top
                c_ = front - ro_ * 0.3 * m_ + tg_ * k_ * 1.0 * m_
                prism([c_ - tg_ * 0.35 * m_ - ro_ * 0.3 * m_, c_ + tg_ * 0.35 * m_ - ro_ * 0.3 * m_, c_ + tg_ * 0.35 * m_ + ro_ * 0.3 * m_,
                       c_ - tg_ * 0.35 * m_ + ro_ * 0.3 * m_], HW + 4.3 * m_, HW + 5.0 * m_, M_MERL, M_COPE)
            if os.environ.get('PORCHTURN') == '1' and ro_[1] < 0.5:
                sgn = 1 if tg_[1] > 0 else -1
                mid = (base + front) / 2 + ro_ * 0.1 * m_
                build_door(mid + tg_ * sgn * pw, ro_ * sgn * -1 if False else ro_, tg_ * sgn, 'pointed', z0=HW, w=1.4 * m_)
                continue
            dn_ = front
        elif PORCH == 'hood':                           # deep stone surround with a projecting canopy
            for sd_ in (-1, 1):
                c_ = dn_ + tg_ * sd_ * 1.15 * m_
                prism([c_ - tg_ * 0.3 * m_, c_ + tg_ * 0.3 * m_, c_ + tg_ * 0.3 * m_ + ro_ * 0.9 * m_, c_ - tg_ * 0.3 * m_ + ro_ * 0.9 * m_],
                      HW, HW + 3.3 * m_, M_COPE, M_COPE)
            prism([dn_ - tg_ * 1.6 * m_, dn_ + tg_ * 1.6 * m_, dn_ + tg_ * 1.6 * m_ + ro_ * 1.2 * m_, dn_ - tg_ * 1.6 * m_ + ro_ * 1.2 * m_],
                  HW + 3.3 * m_, HW + 3.8 * m_, M_COPE, M_ROOF)
        build_door(dn_, tg_, ro_, 'pointed' if st_ == 'pointed_wood' else st_, z0=HW, w=float(os.environ.get('TOPW', 1.6)) * m_)


def render_tile(ox, oy, w, h):
    global OX, OY, W, H, SX, SY, ZB, OBJ, FACE, NX, NY, NZ, U, V, MAT, objs
    OX, OY, W, H = ox, oy, w, h
    SX = (np.arange(W) + 0.5 + OX) / SCALE; SY = (np.arange(H) + 0.5 + OY) / SCALE
    ZB = np.full((H, W), -1e9, np.float32); OBJ = np.full((H, W), -1, np.int32); FACE = np.zeros((H, W), np.int16)
    NX = np.zeros((H, W), np.float32); NY = np.zeros_like(NX); NZ = np.zeros_like(NX); U = np.zeros_like(NX); V = np.zeros_like(NX)
    MAT = np.zeros((H, W), np.int8); objs = []
    scene()
    exec(SHADE, globals())
    if os.environ.get('MAPS') == '1':
        return OUT_IMG, OUT_A, (MAT.copy(), ZB.copy(), NX.copy(), NZ.copy(), SP_OUT.copy()), None
    return OUT_IMG, OUT_A, OUT_PX, OUT_PY


if __name__ == '__main__':
    TS, MARG = 1024, 24
    MAPS = os.environ.get('MAPS') == '1'
    full = np.zeros((GH, GW, 4), np.uint8)
    if MAPS:
        M_MAT = np.zeros((GH, GW), np.int8); M_Z = np.zeros((GH, GW), np.float16); M_NX = np.zeros((GH, GW), np.int8); M_NZ = np.zeros((GH, GW), np.int8); M_SP = np.zeros((GH, GW), bool)
    else:
        PXF = np.zeros((GH, GW), np.float32); PYF = np.zeros((GH, GW), np.float32)
    only = sys.argv[1:] and tuple(map(int, sys.argv[1].split(',')))      # x,y,w,h of a preview window (canvas px)
    X0, Y0, X1, Y1 = (only[0], only[1], only[0] + only[2], only[1] + only[3]) if only else (0, 0, GW, GH)
    for ty in range(Y0, Y1, TS):
        for tx in range(X0, X1, TS):
            tw, th = min(TS, X1 - tx), min(TS, Y1 - ty)
            img, a, px_, py_ = render_tile(GX0 + tx - MARG, GY0 + ty - MARG, tw + 2 * MARG, th + 2 * MARG)
            full[ty:ty + th, tx:tx + tw, :3] = img[MARG:MARG + th, MARG:MARG + tw]
            full[ty:ty + th, tx:tx + tw, 3] = a[MARG:MARG + th, MARG:MARG + tw]
            S_ = (slice(ty, ty + th), slice(tx, tx + tw)); s_ = (slice(MARG, MARG + th), slice(MARG, MARG + tw))
            if MAPS:
                mt, zb, nx, nz, sp = px_
                M_MAT[S_] = mt[s_]; M_Z[S_] = np.clip(zb[s_], -10, 600); M_NX[S_] = (nx[s_] * 100).astype(np.int8); M_NZ[S_] = (nz[s_] * 100).astype(np.int8); M_SP[S_] = sp[s_]
            else:
                PXF[S_] = px_[s_]; PYF[S_] = py_[s_]
        print('row', ty, flush=True)
    out = full[Y0:Y1, X0:X1]
    if MAPS:
        np.savez('/tmp/ring_maps.npz', mat=M_MAT, z=M_Z, nx=M_NX, nz=M_NZ, sp=M_SP)
    elif not only: np.save('/tmp/ring_px.npy', PXF); np.save('/tmp/ring_py.npy', PYF)
    OUTP = os.environ.get('OUTP', '/tmp/ring_left')
    np.save(OUTP + '_origin.npy', np.array([GX0, GY0]))
    cv2.imwrite(OUTP + '.png', cv2.cvtColor(out, cv2.COLOR_RGBA2BGRA))
    bg = out[..., :3].copy(); bg[out[..., 3] == 0] = (255, 0, 255)
    cv2.imwrite(OUTP + '_mag.png', cv2.cvtColor(bg, cv2.COLOR_RGB2BGR))
