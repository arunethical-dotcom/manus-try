def screen_box(pts3):
    xs = [p[0] for p in pts3]; ys = [p[1] * SE - p[2] * CE for p in pts3]
    x0 = max(0, int(min(xs) * SCALE - OX) - 2); x1 = min(W, int(max(xs) * SCALE - OX) + 3)
    y0 = max(0, int(min(ys) * SCALE - OY) - 2); y1 = min(H, int(max(ys) * SCALE - OY) + 3)
    return x0, x1, y0, y1


def commit(win, z, hit, oid, face, nx, ny, nz, u, v, mat):
    x0, x1, y0, y1 = win
    zb = ZB[y0:y1, x0:x1]
    m = hit & (z > zb)
    if not m.any(): return
    zb[m] = z[m]; OBJ[y0:y1, x0:x1][m] = oid; FACE[y0:y1, x0:x1][m] = face[m] if np.ndim(face) else face
    for A, a in ((NX, nx), (NY, ny), (NZ, nz), (U, u), (V, v)):
        A[y0:y1, x0:x1][m] = a[m] if np.ndim(a) else a
    MAT[y0:y1, x0:x1][m] = mat[m] if np.ndim(mat) else mat


# ------------------------------------------------------------------ primitives
def prism(poly, z0, z1, mat, top_mat=None, tex='wall'):
    """convex footprint polygon (list of (x,y), any winding), vertical from z0 to z1"""
    oid = len(objs) if OID_FORCE is None else OID_FORCE; objs.append(('prism', mat))
    P = np.array(poly, float)
    pass                                                                # outward normals are found per edge below
    pts3 = [(x, y, z) for x, y in P for z in (z0, z1)]
    win = screen_box(pts3); x0, x1, y0, y1 = win
    if x1 <= x0 or y1 <= y0: return
    sx = SX[x0:x1][None, :]; sy = SY[y0:y1][:, None]
    lo = np.full((y1 - y0, x1 - x0), z0, np.float64); hi = np.full_like(lo, z1); hface = np.full(lo.shape, -1, np.int16)
    n = len(P); cen = P.mean(0)
    edges = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; e = b - a
        nrm = np.array([e[1], -e[0]]); nrm /= np.linalg.norm(nrm)
        if np.dot(nrm, cen - a) > 0: nrm = -nrm                     # outward
        d = np.dot(nrm, a)
        # nrm.(sx, (sy + Z CE)/SE) <= d
        A = nrm[0] * sx + nrm[1] * sy / SE; B = nrm[1] * CE / SE
        edges.append((a, b, nrm))
        if abs(B) < 1e-9:
            bad = A > d; lo[np.broadcast_to(bad, lo.shape)] = 1e9
        elif B > 0:
            ub = (d - A) / B; ub = np.broadcast_to(ub, lo.shape)
            better = ub < hi; hi = np.where(better, ub, hi); hface = np.where(better, i, hface)
        else:
            lb = (d - A) / B; lo = np.maximum(lo, lb)
    hit = lo <= hi
    z = hi
    X = np.broadcast_to(sx, z.shape); Y = (sy + z * CE) / SE
    nx = np.zeros(z.shape); ny = np.zeros(z.shape); nz = np.zeros(z.shape); u = np.zeros(z.shape); v = np.zeros(z.shape)
    mat_a = np.full(z.shape, mat, np.int8)
    top = hface < 0
    nz[top] = 1
    for i, (a, b, nrm) in enumerate(edges):
        m = hface == i
        if not m.any(): continue
        nx[m] = nrm[0]; ny[m] = nrm[1]
        t = (b - a) / np.linalg.norm(b - a)
        u[m] = (X[m] - a[0]) * t[0] + (Y[m] - a[1]) * t[1]; v[m] = z[m]
    if top.any():
        # top texture: along the longest edge direction
        ei = max(range(n), key=lambda i: np.linalg.norm(P[(i + 1) % n] - P[i]))
        t = (P[(ei + 1) % n] - P[ei]); t /= np.linalg.norm(t); w = np.array([-t[1], t[0]])
        u[top] = (X[top] - P[ei][0]) * t[0] + (Y[top] - P[ei][1]) * t[1]
        v[top] = (X[top] - P[ei][0]) * w[0] + (Y[top] - P[ei][1]) * w[1]
        if top_mat is not None: mat_a[top] = top_mat
    face = np.where(top, 0, hface + 1).astype(np.int16)
    commit(win, z, hit, oid, face, nx, ny, nz, u, v, mat_a)



def hull(planes, corner_pts, mat, top_mat=None, side_mat=None):
    """convex solid: planes (a, b, c, d) meaning a*x + b*y + c*z <= d. corner_pts: 3D points bounding it on screen."""
    oid = len(objs); objs.append(('hull', mat))
    win = screen_box(corner_pts); x0, x1, y0, y1 = win
    if x1 <= x0 or y1 <= y0: return
    sx = SX[x0:x1][None, :]; sy = SY[y0:y1][:, None]
    shp = (y1 - y0, x1 - x0)
    lo = np.full(shp, -1e9); hi = np.full(shp, 1e9); hf = np.full(shp, -1, np.int16)
    for i, (a, b, c, d) in enumerate(planes):
        A = np.broadcast_to(a * sx + b * sy / SE, shp); B = b * CE / SE + c
        if abs(B) < 1e-12:
            lo = np.where(A > d, 1e9, lo)
        elif B > 0:
            ub = (d - A) / B; better = ub < hi; hi = np.where(better, ub, hi); hf = np.where(better, i, hf)
        else:
            lo = np.maximum(lo, (d - A) / B)
    hit = (lo <= hi) & (hf >= 0)
    z = hi; X = np.broadcast_to(sx, shp); Y = (sy + z * CE) / SE
    nx = np.zeros(shp); ny = np.zeros(shp); nz = np.zeros(shp); u = np.zeros(shp); v = np.zeros(shp)
    mat_a = np.full(shp, mat, np.int8)
    for i, (a, b, c, d) in enumerate(planes):
        m = hf == i
        if not m.any(): continue
        L = math.sqrt(a * a + b * b + c * c); nx[m], ny[m], nz[m] = a / L, b / L, c / L
        h = math.hypot(a, b)
        if h < 1e-9:                                   # horizontal top
            u[m] = X[m]; v[m] = Y[m]
            if top_mat is not None: mat_a[m] = top_mat
        else:
            u[m] = (-b * X[m] + a * Y[m]) / h; v[m] = z[m]
            if side_mat is not None: mat_a[m] = side_mat
    commit(win, z, hit, oid, (hf + 1).astype(np.int16), nx, ny, nz, u, v, mat_a)

def cylinder(cx, cy, r, z0, z1, mat, top_mat=None, holes=()):
    oid = len(objs); objs.append(('cyl', mat))
    pts3 = [(cx + dx, cy + dy, z) for dx in (-r, r) for dy in (-r, r) for z in (z0, z1)]
    win = screen_box(pts3); x0, x1, y0, y1 = win
    if x1 <= x0 or y1 <= y0: return
    sx = SX[x0:x1][None, :]; sy = SY[y0:y1][:, None]
    dx = np.broadcast_to(sx - cx, (y1 - y0, x1 - x0)); h2 = r * r - dx * dx
    h = np.sqrt(np.maximum(h2, 0))
    base = sy / SE - cy
    ub = (h - base) * SE / CE; lb = (-h - base) * SE / CE
    hi = np.minimum(ub, z1); lo = np.maximum(lb, z0)
    hit = (h2 >= 0) & (lo <= hi)
    z = hi; top = ub > z1
    X = np.broadcast_to(sx, z.shape); Y = (sy + z * CE) / SE
    nx = np.where(top, 0, (X - cx) / r); ny = np.where(top, 0, (Y - cy) / r); nz = np.where(top, 1.0, 0)
    ang = np.arctan2(Y - cy, X - cx)
    u = np.where(top, X, ang * r); v = np.where(top, Y, z)
    mat_a = np.full(z.shape, mat, np.int8)
    if top_mat is not None: mat_a[top] = top_mat
    for (a0, a1, hz0, hz1) in holes:          # dark openings (windows/doors) on the side
        da = (ang - (a0 + a1) / 2 + np.pi) % (2 * np.pi) - np.pi; inr = np.abs(da) <= (a1 - a0) / 2
        hm = ~top & inr & (z >= hz0) & (z <= hz1)
        arch = ~top & inr & (z > hz1) & ((da * r) ** 2 + (z - hz1) ** 2 <= ((a1 - a0) * r / 2) ** 2)
        mat_a[hm | arch] = M_DARK
    face = np.where(top, 0, 1).astype(np.int16)
    commit(win, z, hit, oid, face, nx, ny, nz, u, v, mat_a)


def cone(cx, cy, rb, zb, za, mat, ztop=None):
    oid = len(objs); objs.append(('cone', mat))
    pts3 = [(cx + dx, cy + dy, zb) for dx in (-rb, rb) for dy in (-rb, rb)] + [(cx, cy, za)]
    win = screen_box(pts3); x0, x1, y0, y1 = win
    if x1 <= x0 or y1 <= y0: return
    sx = SX[x0:x1][None, :]; sy = SY[y0:y1][:, None]
    k = rb / (za - zb)
    dx = np.broadcast_to(sx - cx, (y1 - y0, x1 - x0)); base = np.broadcast_to(sy / SE - cy, dx.shape)
    # (base + Z c)^2 + dx^2 = k^2 (za - Z)^2 ; c = CE/SE
    c = CE / SE
    A = c * c - k * k; B = 2 * base * c + 2 * k * k * za; C = base * base + dx * dx - k * k * za * za
    disc = B * B - 4 * A * C
    sq = np.sqrt(np.maximum(disc, 0))
    r1 = (-B + sq) / (2 * A); r2 = (-B - sq) / (2 * A)
    zmax = np.maximum(r1, r2); zmin = np.minimum(r1, r2)
    # inside the cone between the roots when A<0 ... choose the largest root within [zb, za]
    zt_ = za if ztop is None else ztop
    z = np.where((zmax <= zt_) & (zmax >= zb), zmax, np.where((zmin <= zt_) & (zmin >= zb), zmin, np.nan))
    hit = (disc >= 0) & np.isfinite(z)
    z = np.nan_to_num(z, nan=-1e9)
    X = np.broadcast_to(sx, z.shape); Y = (sy + z * CE) / SE
    rr = np.maximum(np.hypot(X - cx, Y - cy), 1e-3)
    n = np.stack([(X - cx) / rr, (Y - cy) / rr, np.full(z.shape, k)]); n /= np.linalg.norm(n, axis=0)
    ang = np.arctan2(Y - cy, X - cx)
    t = (za - z) / (za - zb)                       # 0 at apex .. 1 at eave
    if mat in (M_PLINTH, M_TOWER): commit(win, z, hit, oid, np.ones(z.shape, np.int16), n[0], n[1], n[2], ang * rb, z, np.full(z.shape, mat, np.int8))
    else: commit(win, z, hit, oid, np.ones(z.shape, np.int16), n[0], n[1], n[2], ang, t, np.full(z.shape, mat, np.int8))


def sphere(cx, cy, cz, rho, mat):
    oid = len(objs); objs.append(('sph', mat))
    win = screen_box([(cx + a, cy + b, cz + c_) for a in (-rho, rho) for b in (-rho, rho) for c_ in (-rho, rho)]); x0, x1, y0, y1 = win
    if x1 <= x0 or y1 <= y0: return
    sx = SX[x0:x1][None, :]; sy = SY[y0:y1][:, None]
    c = CE / SE; dx = np.broadcast_to(sx - cx, (y1 - y0, x1 - x0)); base = np.broadcast_to(sy / SE - cy, dx.shape)
    A = c * c + 1; B = 2 * base * c - 2 * cz; C = base * base + dx * dx + cz * cz - rho * rho
    disc = B * B - 4 * A * C; z = (-B + np.sqrt(np.maximum(disc, 0))) / (2 * A); hit = disc >= 0
    X = np.broadcast_to(sx, z.shape); Y = (sy + z * CE) / SE
    commit(win, z, hit, oid, np.ones(z.shape, np.int16), (X - cx) / rho, (Y - cy) / rho, (z - cz) / rho, X, z,
           np.full(z.shape, mat, np.int8))

