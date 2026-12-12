def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
SAND = np.stack([hexc(c) for c in ('#FFF4DA', '#FBDDAF', '#F1C089', '#DB9E69', '#B5774B', '#7E4A30')])
STONE = np.stack([hexc(c) for c in ('#D6DCE4', '#AEB6C2', '#8A93A1', '#69717F', '#4A505C')])
ROOFP = np.stack([hexc(c) for c in ('#A8D0FF', '#5A97F2', '#2F67D6', '#1D459E', '#102A6B')])
GOLDP = np.stack([hexc(c) for c in ('#FFF6C0', '#F7CB4A', '#C98F1E', '#7A5210')])
OUTC = hexc('#2E1712'); DARKC = hexc('#1A0D0A')

hit = OBJ >= 0
lam = np.clip(NX * LIGHT[0] + NY * LIGHT[1] + NZ * LIGHT[2], 0, 1)
light = 0.30 + 0.70 * lam                          # 0.3 .. 1


def ramp(pal, t):
    t = np.clip(t, 0, len(pal) - 1.001); i = t.astype(np.int32); f = (t - i)[..., None]
    return pal[i] * (1 - f) + pal[i + 1] * f


def hash2(a, b): return (np.sin(a * 12.9898 + b * 78.233) * 43758.5453) % 1.0


img = np.zeros((H, W, 3), np.float32); img[:] = (255, 0, 255)

# masonry (wall faces, tower sides, copings, merlons): running bond in world units
def masonry(m, course, length, base_t, jitter=0.5, corner=None):
    global U, V
    U0, V0 = U, V
    """ashlar in running bond. Block index per pixel; a joint is drawn where the index changes between
    neighbouring pixels, so every joint is a clean 1-2 px line whatever the angle of the face. Faces that turn
    away from the camera use taller blocks (up to 3 courses) so the blocks stay readable."""
    # Screen geometry of a block on a vertical face with horizontal tangent t = (tx, ty): its end joints are vertical
    # lines (width on screen = length*|tx|) and its courses run along the screen direction (tx, ty*SE).
    # On faces that run away from the camera (|tx| < 0.35) the true courses crowd into hairlines, so there the
    # blocks are laid out in screen space instead: courses parallel to the face's top edge, a constant 13 units
    # (26 px) apart measured square to the course, blocks 30 units (60 px) wide - same size as the blocks on the front faces.
    h_ = np.maximum(np.hypot(NX, NY), 1e-6); tx = -NY / h_; ty = NX / h_
    away = (np.abs(tx) < 0.35) & (NZ < 0.9)
    slope = np.where(np.abs(tx) > 1e-3, ty * SE / np.where(np.abs(tx) > 1e-3, tx, 1), 0)
    gx = np.broadcast_to(SX[None, :], NX.shape); gy = np.broadcast_to(SY[:, None], NX.shape)
    nrm_ = np.sqrt(1 + slope * slope)
    U = np.where(away, (gx + slope * gy) / nrm_ * 1.0, U); V = np.where(away, (gy - slope * gx) / nrm_ * 1.0, V)
    k = np.ones_like(NX); crs = course * k
    length = np.where(away, 96.0 * course / 26.0, length)
    shift = np.zeros_like(NX)
    if corner is not None:
        # Bond the two faces at the wall corner (vertical edge through P on screen x = Px):
        #  - front face: block length measured from the corner, so every course starts at the corner edge
        #    (full block / half block alternating = a proper corner bond);
        #  - away face: its rows are re-spaced so each row line meets the corner edge exactly where a course
        #    line of the front face meets it (one away-row = GROUP front courses), and its blocks are measured
        #    from the corner edge too.
        Px, Py = corner; GROUP = 4
        hx, hy = np.where(np.abs(NX) + np.abs(NY) > 0, NX, 1), NY
        Uc = (-hy * Px + hx * Py) / h_
        fr = ~away
        U = np.where(fr, np.abs(U - Uc), U)
        y0 = Py * SE                                     # screen y of the corner at ground level
        vs = ((gy - slope * gx) - (y0 - slope * Px))      # vertical offset from the ground course, at the corner
        crs_scr = GROUP * course * CE                     # screen height of GROUP courses
        V = np.where(away, -vs / crs_scr * course, V)      # one row = `course` units, ground course at 0
        U = np.where(away, np.abs((gx - Px) + slope * (gy - y0)) / nrm_ * 2.0, U)   # along the rows, from the corner
        shift = np.where(fr, 0.0, 0.0)
        jit_on = 0.0
    else:
        jit_on = 1.0
    row = np.floor(V / crs) + k * 1000
    off = (np.mod(row, 2)) * length * 0.5 + (hash2(row, 7.0) - 0.5) * length * 0.3 * jit_on
    col = np.floor((U + off) / length)
    fv = (V - np.floor(V / crs) * crs) / crs; fu = (U + off - col * length) / length
    t = base_t + (1 - light) * 4.0 + (hash2(row, col) - 0.5) * jitter
    c_ = ramp(SAND, t[m])
    full = np.zeros((H, W, 3), np.float32); full[m] = c_
    # bevel: lit upper edge, shaded lower edge, in screen pixels (2 px each)
    key = (row * 4096 + col)
    jr = np.zeros((H, W), bool); jd = np.zeros((H, W), bool)
    same_face = (OBJ[:, 1:] == OBJ[:, :-1]) & (FACE[:, 1:] == FACE[:, :-1])
    jr[:, :-1] = (key[:, 1:] != key[:, :-1]) & same_face
    same_face_d = (OBJ[1:, :] == OBJ[:-1, :]) & (FACE[1:, :] == FACE[:-1, :])
    jd[:-1, :] = (key[1:, :] != key[:-1, :]) & same_face_d
    joint = (jr | jd) & m & ~(away & (MAT == M_TOWER))          # no crowded joints on the drum's turning-away edge
    # pixels just above/below a joint (screen space) get the bevel
    below = np.zeros_like(joint); below[1:, :] = joint[:-1, :]; below2 = np.zeros_like(joint); below2[2:, :] = joint[:-2, :]
    above = np.zeros_like(joint); above[:-1, :] = joint[1:, :]; above2 = np.zeros_like(joint); above2[:-2, :] = joint[2:, :]
    lit = (below | below2) & m & ~joint; dark = (above | above2) & m & ~joint
    full[lit] = full[lit] * 0.5 + SAND[0] * 0.5
    full[dark] = full[dark] * 0.55 + SAND[4] * 0.45
    full[joint] = SAND[5] * 0.4 + OUTC * 0.6
    chip = m & (hash2(np.floor(U / 5), np.floor(V / 5)) > 0.988) & ~joint
    full[chip] = full[chip] * 0.7 + SAND[4] * 0.3
    img[m] = full[m]
    U, V = U0, V0

m = hit & (MAT == M_WALL) & (NZ < 0.9); masonry(m, 10, 24, -0.2)
m = hit & (MAT == M_PLINTH); masonry(m, 15, 74, 0.5, 0.35)
m = hit & (MAT == M_TOWER) & (NZ < 0.9); masonry(m, 9, 20, -0.3)
m = hit & (MAT == M_TOWER) & (NZ >= 0.5); img[m] = ramp(SAND, np.full(m.sum(), 1.2))
m = hit & np.isin(MAT, [M_COPE, M_MERL]) & (NZ < 0.5); masonry(m, 8, 15, -0.4, 0.35)
m = hit & np.isin(MAT, [M_COPE, M_MERL]) & (NZ >= 0.5)
uu, vv = U[m], V[m]; tt = 0.15 + (hash2(np.floor(uu / 16), np.floor(vv / 12)) - 0.5) * 0.4
c_ = ramp(SAND, tt); e_ = ((uu % 16) < 0.6); c_[e_] = SAND[3]; img[m] = c_

# merlon arrow slits: on vertical merlon faces, centre of the face
m = hit & (MAT == M_MERL) & (NZ < 0.5)
fu = np.mod(U, 1e9)
ys, xs = np.nonzero(m)
# u along the face from its start: slit where |u - ML/2| < 2.6 and v in the middle of the merlon
cz = HW + COPE_H
sl = (np.abs(U[ys, xs] - ML / 2) < 2.6) & (V[ys, xs] > cz + 8) & (V[ys, xs] < cz + MH - 12)
img[ys[sl], xs[sl]] = DARKC

# walkway and turret floor: square slabs in the walk plane
m = hit & np.isin(MAT, [M_WALK, M_FLOOR]) & (NZ >= 0.5)
uu, vv = U[m], V[m]
row = np.floor(vv / 13.5); off = (row % 2) * 9; col = np.floor((uu + off) / 18)
fv = vv - row * 13.5; fu = uu + off - col * 18
t = 1.1 + (hash2(row, col) - 0.5) * 1.1
c_ = ramp(STONE, t)
c_[(fv > 12.4) | (fu > 17.0)] = STONE[0] * 0.6 + c_[(fv > 12.4) | (fu > 17.0)] * 0.4
c_[(fv < 0.7) | (fu < 0.7)] = STONE[4]
cr = (hash2(row * 3, col * 7) > 0.85) & (np.abs(fv - fu * 0.5 - 3) < 0.3) & (fu > 3) & (fu < 14)
c_[cr] = STONE[4]
img[m] = c_

# roofs: shingle rows on the cone, scalloped
m = hit & (MAT == M_ROOF)
ang, t = U[m], V[m]
rows_n = 9
row = np.floor(t * rows_n); fr = t * rows_n - row
ncol = np.maximum(6, (row + 1) * 7)
cf = (ang / (2 * math.pi) + 0.5) * ncol + (row % 2) * 0.5
fc = cf - np.floor(cf)
lt = (1 - light[m]) * 4.0 + (hash2(row, np.floor(cf)) - 0.5) * 0.5
c_ = ramp(ROOFP, lt)
scal = fr > 0.80 + 0.16 * np.sin(fc * math.pi)
c_[scal] = ROOFP[4]
c_[(fc < 0.05)] = ROOFP[3]
hl = (fr < 0.22) & ~scal; c_[hl] = c_[hl] * 0.65 + ROOFP[0] * 0.35
img[m] = c_

m = hit & (MAT == M_GOLD); img[m] = ramp(GOLDP, (1 - light[m]) * 3.0)
m = hit & (MAT == M_DARK); img[m] = DARKC
WOODP = np.stack([hexc(c) for c in ('#B9814C', '#9A6437', '#7C4B27', '#5C351B', '#3D2211')])
m = hit & (MAT == M_WOOD)
if m.any():
    uu = U[m]; pl = np.floor(uu / 4.5); fu = uu - pl * 4.5
    tt = 0.9 + (1 - light[m]) * 1.6 + (hash2(pl * 5, pl * 3) - 0.5) * 0.6
    c_ = ramp(WOODP, tt); c_[fu < 0.7] = WOODP[4]; img[m] = c_
m = hit & (MAT == M_IRON); img[m] = ramp(STONE, 3.2 + (1 - light[m]))

# ambient occlusion at the foot of walls and towers (ground contact) and under the parapets
m = hit & (NZ < 0.5)
foot = np.clip(1 - ZB / 30.0, 0, 1)
img[m] = img[m] * (1 - 0.28 * foot[m][:, None])
# moss at the foot
mm = m & (ZB < 30 + 14 * np.sin(U * 0.05) + 8 * np.sin(U * 0.19)) & np.isin(MAT, [M_WALL, M_TOWER])
pass  # (no moss band)


# ------------------------------------------------------------------ parapet merlons (hand-built sprites, first-draft style)
DEPTH = np.where(hit, ((SY[:, None] + ZB * CE) / SE) * CE + ZB * SE, -1e9)       # distance toward the viewer
SP_OUT = np.zeros((H, W), bool)
SPX = np.full((H, W), np.nan, np.float32); SPY = np.full((H, W), np.nan, np.float32)
YYp, XXp = np.mgrid[0:H, 0:W]
order = sorted(MERLONS, key=lambda m: m[1] * CE + m[2] * SE)                         # back to front
VIEW = np.array([0.0, CE, SE]); VIEW /= np.linalg.norm(VIEW)                                                        # toward the viewer
def proj(p): return np.array([p[0] * SCALE - OX, (p[1] * SE - p[2] * CE) * SCALE - OY])
for mer in order:
    (mx, my, mz, pitch, t, wv) = mer[:6]; ml_ = mer[6] if len(mer) > 6 else ML; mh_ = mer[7] if len(mer) > 7 else MH
    # a real block turned with its wall: ml_ long along the wall, as thick as the parapet, mh_ tall
    c = np.array([mx, my]); hl = t * ml_ / 2; hw = wv / 2 * 0.92
    base = [c - hl - hw, c + hl - hw, c + hl + hw, c - hl + hw]
    P0 = [np.array([p[0], p[1], mz]) for p in base]; P1 = [np.array([p[0], p[1], mz + mh_]) for p in base]
    faces = [('top', P1, np.array([0, 0, 1.0]))]
    for i in range(4):
        a_, b_ = base[i], base[(i + 1) % 4]; e = b_ - a_
        n = np.array([e[1], -e[0]]); n /= np.linalg.norm(n)
        if np.dot(n, (a_ + b_) / 2 - c) < 0: n = -n
        faces.append(('side', [P0[i], P0[(i + 1) % 4], P1[(i + 1) % 4], P1[i]], np.array([n[0], n[1], 0.0])))
    pts_all = np.array([proj(p) for p in P0 + P1])
    x_lo, y_lo = np.floor(pts_all.min(0)).astype(int) - 3; x_hi, y_hi = np.ceil(pts_all.max(0)).astype(int) + 4
    x_lo, y_lo = max(x_lo, 0), max(y_lo, 0); x_hi, y_hi = min(x_hi, W), min(y_hi, H)
    if x_hi <= x_lo or y_hi <= y_lo: continue
    d0 = my * CE + mz * SE + 6
    vis_z = DEPTH[y_lo:y_hi, x_lo:x_hi] <= d0 + 4
    tile = img[y_lo:y_hi, x_lo:x_hi]; allm = np.zeros((y_hi - y_lo, x_hi - x_lo), np.uint8)
    front = None; best = -1
    for kind, quad, n in faces:
        if np.dot(n, VIEW) <= 1e-6: continue
        q2 = np.array([proj(p) - [x_lo, y_lo] for p in quad]); fm = np.zeros_like(allm)
        cv2.fillPoly(fm, [np.round(q2).astype(np.int32)], 1); fm = fm.astype(bool)
        if kind == 'top': tbase = 0.25
        else:
            lam_ = max(0.0, float(np.dot(n, LIGHT))); tbase = 3.6 - 2.6 * lam_
            u_, v_ = q2[1] - q2[0], q2[3] - q2[0]; area = abs(u_[0] * v_[1] - u_[1] * v_[0])
            if abs(np.dot(n[:2], t)) < 0.5 and area > best: best, front = area, (q2, n)   # slit only on a long face
        # --- cut-stone masonry on every face: (s, v) = position across / up the face, 0..1
        A_ = np.array([q2[1] - q2[0], q2[3] - q2[0]]).T
        if abs(np.linalg.det(A_)) < 1e-6: tile[fm & vis_z] = ramp(SAND, np.array([tbase]))[0]; allm |= fm.astype(np.uint8); continue
        yy_, xx_ = np.nonzero(fm); rel = np.stack([xx_ + 0.5 - q2[0][0], yy_ + 0.5 - q2[0][1]])
        sv = np.linalg.solve(A_, rel); s_, v_ = sv[0], sv[1]
        Ls = np.linalg.norm(q2[1] - q2[0]); Lv = np.linalg.norm(q2[3] - q2[0])
        if kind == 'top':
            nblk = max(1, int(round(ml_ / (0.9 * m_)))); row_ = np.zeros_like(s_); col_ = np.floor(s_ * nblk)
            jv = np.zeros(len(s_), bool); js = (np.abs(s_ * nblk - np.round(s_ * nblk)) * Ls / nblk < 0.6) & (np.round(s_ * nblk) > 0) & (np.round(s_ * nblk) < nblk)
            lit_ = np.zeros(len(s_), bool)
        else:
            long_face = abs(np.dot(n[:2], t)) < 0.5
            courses = (0.0, 0.42, 0.80, 1.0)                  # two courses + a cap stone
            row_ = np.searchsorted(courses, v_, side='right') - 1
            nblk = max(1, int(round(ml_ / (0.9 * m_)))) if long_face else 1
            off_ = np.where(row_ == 1, 0.5 / nblk, 0.0)
            col_ = np.floor((s_ + off_) * nblk) if nblk > 1 else np.zeros_like(s_)
            fr_ = (s_ + off_) * nblk
            jv = np.zeros(len(s_), bool); lit_ = np.zeros(len(s_), bool)
            for cv_ in courses[1:-1]:
                jv |= np.abs(v_ - cv_) * Lv < 0.6
                lit_ |= ((v_ - cv_) * Lv >= 0.6) & ((v_ - cv_) * Lv < 1.8)
            js = (nblk > 1) & (row_ < 2) & (np.abs(fr_ - np.round(fr_)) * Ls / nblk < 0.6) & (np.round(fr_) > 0) & (np.round(fr_) < nblk + (row_ == 1))
        tt_ = tbase + (hash2(row_ * 7 + mx * 0.13, col_ * 3 + my * 0.11) - 0.5) * 0.5
        cc = ramp(SAND, tt_)
        cc[lit_] = cc[lit_] * 0.5 + SAND[0] * 0.5
        cc[jv | js] = OUTC * 0.55 + SAND[5] * 0.45
        vz = vis_z[yy_, xx_]; tile[yy_[vz], xx_[vz]] = cc[vz]; allm |= fm.astype(np.uint8)
        e8 = (cv2.dilate(fm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~fm)
    if front is not None and best > 200:                       # arrow slit, centred
        q2, n = front; ctr = q2.mean(0); up = (q2[3] - q2[0]) / np.linalg.norm(q2[3] - q2[0])
        along = (q2[1] - q2[0]) / max(np.linalg.norm(q2[1] - q2[0]), 1e-6)
        hgt = np.linalg.norm(q2[3] - q2[0]); wid = min(4.0, np.linalg.norm(q2[1] - q2[0]) * 0.22)
        sl = np.array([ctr - along * wid / 2 - up * hgt * 0.30, ctr + along * wid / 2 - up * hgt * 0.30,
                       ctr + along * wid / 2 + up * hgt * 0.25, ctr - along * wid / 2 + up * hgt * 0.25])
        sm = np.zeros_like(allm); cv2.fillPoly(sm, [np.round(sl).astype(np.int32)], 1)
        tile[sm.astype(bool) & vis_z] = DARKC
    am = allm.astype(bool)
    ring = (cv2.dilate(allm, np.ones((5, 5), np.uint8)).astype(bool) & ~am) & vis_z
    inner = am & (cv2.dilate((~am).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool))
    tile[ring] = OUTC
    vis = am & vis_z
    hit[y_lo:y_hi, x_lo:x_hi] |= vis | ring
    OBJ[y_lo:y_hi, x_lo:x_hi][vis | ring] = 10 ** 6
    SP_OUT[y_lo:y_hi, x_lo:x_hi] |= vis | ring
    SPX[y_lo:y_hi, x_lo:x_hi][vis | ring] = mx; SPY[y_lo:y_hi, x_lo:x_hi][vis | ring] = my

# ------------------------------------------------------------------ outlines
key = (OBJ.astype(np.int64) * 16 + FACE)
edge_o = np.zeros((H, W), bool); edge_f = np.zeros((H, W), bool)
for dy, dx in ((0, 1), (1, 0)):
    a = OBJ[:H - dy, :W - dx]; b = OBJ[dy:, dx:]
    za = ZB[:H - dy, :W - dx]; zb_ = ZB[dy:, dx:]
    diffo = (a != b)
    diffz = np.abs(za - zb_) > 3
    near_is_a = za >= zb_
    eo = diffo | (diffz & (key[:H - dy, :W - dx] != key[dy:, dx:]))
    # mark the pixel on the nearer surface, plus silhouette against the background
    edge_o[:H - dy, :W - dx] |= eo & near_is_a & (a >= 0)
    edge_o[dy:, dx:] |= eo & ~near_is_a & (b >= 0)
    kf = (key[:H - dy, :W - dx] != key[dy:, dx:]) & ~eo
    edge_f[:H - dy, :W - dx] |= kf
edge_o = cv2.dilate(edge_o.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool) & hit
edge_f &= ~SP_OUT; edge_o &= ~SP_OUT
img[edge_f & hit] = img[edge_f & hit] * 0.62
img[edge_o] = OUTC

OUT_IMG = np.clip(img, 0, 255).astype(np.uint8); OUT_A = (hit * 255).astype(np.uint8)
_gx = np.broadcast_to(SX[None, :], (H, W)); _gy = (SY[:, None] + ZB * CE) / SE
OUT_PX = np.where(np.isnan(SPX), _gx, SPX).astype(np.float32); OUT_PY = np.where(np.isnan(SPY), _gy, SPY).astype(np.float32)
