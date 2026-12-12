import numpy as np, cv2, sys, os
HW = 180.0
def h2(ix, iy, seed):
    return (np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453) % 1.0
def vnoise(gx, gy, sc, seed=0):
    x = gx / sc; y = gy / sc; ix = np.floor(x); iy = np.floor(y); fx = x - ix; fy = y - iy
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    a = h2(ix, iy, seed); b = h2(ix + 1, iy, seed); c = h2(ix, iy + 1, seed); d = h2(ix + 1, iy + 1, seed)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
def fbm(gx, gy, sc, seed=0, oct=4):
    s = 0; amp = 1; tot = 0
    for o in range(oct):
        s = s + amp * vnoise(gx, gy, sc / (2 ** o), seed + o * 13); tot += amp; amp *= 0.5
    return s / tot
def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def hexc(h): return np.array([int(h[i:i+2], 16) for i in (5, 3, 1)], np.float32)   # BGR
MOSS = [hexc('#2A3A1C'), hexc('#405A26'), hexc('#5E7A32'), hexc('#869A45')]
ALGAE = hexc('#3E4632'); LICHEN = hexc('#B8B25A')
def process(art, mat, z, nx, nz, sp, X0, Y0, moss_amt=1.0, grade=True):
    H, W = mat.shape
    gy, gx = np.mgrid[Y0:Y0 + H, X0:X0 + W].astype(np.float64)
    ai = art.astype(np.int16); wall = ~((ai[...,2]>200)&(ai[...,0]>200)&(ai[...,1]<90))
    f = art.astype(np.float32); z = z.astype(np.float32); nz = nz.astype(np.float32) / 100
    lum = cv2.cvtColor(art, cv2.COLOR_BGR2GRAY).astype(np.float32)
    lm = cv2.blur(lum, (11, 11)); rel = np.clip(lum / np.maximum(lm, 1), 0.6, 1.4)
    crev = np.clip((lm - lum) / 35.0, 0, 1)
    vert = (np.abs(nz) < 0.5) & ((mat == 1) | (mat == 5))
    hsv = cv2.cvtColor(art, cv2.COLOR_BGR2HSV).astype(np.float32)
    sandpx = wall & (hsv[..., 0] < 32) & (hsv[..., 1] > 50) & (mat != 6) & (mat != 11)
    out = f.copy()
    if grade:
        # sandstone: a touch more golden, less orange, crisper; darker toward the ground
        hs = hsv.copy()
        hs[..., 0] = np.where(sandpx, hs[..., 0] + 1.5, hs[..., 0]); hs[..., 1] = np.where(sandpx, np.clip(hs[..., 1] * 0.97 + 4, 0, 255), hs[..., 1])
        v = hs[..., 2]; v2 = v + 0.16 * (v - lm)
        hgt = np.where(vert, 0.80 + 0.22 * ss(0, 1, z / HW), 1.0)
        hs[..., 2] = np.where(sandpx, np.clip(v2 * hgt + 3, 0, 255), v)
        g = cv2.cvtColor(np.clip(hs, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
        out = np.where(sandpx[..., None], g, out)
        walk = wall & (mat == 2) & (hsv[..., 1] < 60)
        wk = (out - lm[..., None]) * 1.10 + lm[..., None] + np.array([4, 0, -3], np.float32)
        out = np.where(walk[..., None], wk, out)
        roof = wall & (mat == 6)
        hr = hsv.copy(); hr[..., 1] = np.clip(hr[..., 1] * 1.08, 0, 255); hr[..., 2] = np.clip(hr[..., 2] + 0.08 * (hr[..., 2] - lm), 0, 255)
        gr = cv2.cvtColor(hr.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
        out = np.where(roof[..., None], gr, out)
    if moss_amt > 0:
        n1 = fbm(gx, gy, 46, 1); n2 = fbm(gx, gy, 14, 7); n3 = fbm(gx, gy, 5, 21, 2)
        mi = np.clip(n2 * 3.2 - 0.6, 0, 2.999); i0 = np.floor(mi).astype(int); t = (mi - i0)[..., None]
        P = np.stack(MOSS); mc = P[i0] * (1 - t) + P[np.minimum(i0 + 1, 3)] * t
        mc = mc * (0.45 + 0.6 * rel[..., None])
        # 1) foot of walls and towers
        reach = 30 + 55 * fbm(gx, np.zeros_like(gx), 55, 4) ** 1.3
        fb = ss(reach, 0, z) * vert
        damp = ss(reach * 1.5, 0, z) * vert                     # damp, darker stone near the ground
        out = out * (1 - 0.18 * damp[..., None]) + (out.mean(2, keepdims=True) * np.array([0.92, 0.98, 0.95], np.float32)) * 0.18 * damp[..., None]
        bl = fbm(gx, gy, 11, 11) * 0.65 + fbm(gx, gy, 32, 12) * 0.35
        th = 0.8 - 0.38 * fb - 0.2 * crev
        w1 = ss(th - 0.05, th + 0.06, bl) * ss(0.02, 0.2, fb)
        # 2) algae / rain streaks running down from the parapet
        col = fbm(gx + 8 * vnoise(gx, gy, 40, 2), gy * 0.02, 4.0, 3, 3)
        strk = ss(0.6, 0.78, col) * (0.35 + 0.65 * ss(0.3, 0.7, fbm(gx * 0.3, gy, 30, 5)))
        zt = np.where(mat == 5, 228.0, HW)
        Lf = 0.25 + 0.6 * vnoise(gx, np.full_like(gx, 9000.0), 24, 9)
        ws = strk * ss(zt * (1 - Lf), zt - 2, z) ** 1.6 * vert * (z < zt)
        ws = cv2.GaussianBlur(ws.astype(np.float32), (0, 0), sigmaX=2.2, sigmaY=6) * vert
        # 3) tops: parapet copings and merlons
        top = ((mat == 3) & (nz > 0.8)) | ((mat == 1) & (nz > 0.8))
        w3 = ss(0.5, 0.7, n1 * 0.6 + n2 * 0.4) * top * 0.85
        w4 = ss(0.66, 0.82, n1 * 0.5 + n2 * 0.5) * sp * 0.6
        # 4) walkway cracks
        w5 = ss(0.55, 0.72, n1) * np.clip(crev * 1.6, 0, 1) * (mat == 2) * 0.75
        wm = np.clip(np.maximum.reduce([w1, w3, w4, w5]) * moss_amt, 0, 0.92) * wall * ~(mat == 6) * ~(mat == 11) * ~(mat == 8)
        wm = cv2.GaussianBlur(wm.astype(np.float32), (3, 3), 0)
        out = out * (1 - wm[..., None]) + mc * wm[..., None]
        wa = np.clip(ws * 0.45 * moss_amt, 0, 0.5) * wall
        out = out * (1 - wa[..., None]) + (ALGAE * (0.6 + 0.5 * rel[..., None])) * wa[..., None]
        # lichen speckles
        wl = ss(0.8, 0.9, n3) * ss(0.45, 0.7, n1) * ((mat == 3) | sp | vert) * wall * 0.6 * moss_amt
        out = out * (1 - wl[..., None]) + (LICHEN * rel[..., None]) * wl[..., None]
    out = np.where(wall[..., None], out, f)
    return np.clip(out, 0, 255).astype(np.uint8)
if __name__ == '__main__':
    d = np.load('/tmp/ring_maps.npz')
    art = cv2.imread('/tmp/fixed_joined.png')
    if sys.argv[1] == 'crops':
        res = []
        for (y0, y1, x0, x1) in ((1050, 1700, 5900, 7300), (9500, 10700, 3500, 5000), (5300, 6700, 0, 900)):
            a = art[y0:y1, x0:x1]
            o = process(a, d['mat'][y0:y1, x0:x1], d['z'][y0:y1, x0:x1], d['nx'][y0:y1, x0:x1], d['nz'][y0:y1, x0:x1], d['sp'][y0:y1, x0:x1], x0, y0, float(os.environ.get('MOSS', 1)))
            cv2.imwrite('/tmp/wx_%d.png' % y0, np.hstack([a, np.full((y1 - y0, 10, 3), 255, np.uint8), o]))
    else:
        H, W = art.shape[:2]; out = art.copy(); T = 1024; M = 32
        for y in range(0, H, T):
            for x in range(0, W, T):
                y0, x0 = max(0, y - M), max(0, x - M); y1, x1 = min(H, y + T + M), min(W, x + T + M)
                a = art[y0:y1, x0:x1]; mt = d['mat'][y0:y1, x0:x1]
                ai = a.astype(int)
                if ((ai[...,2]>200)&(ai[...,0]>200)&(ai[...,1]<90)).all(): continue
                o = process(a, mt, d['z'][y0:y1, x0:x1], d['nx'][y0:y1, x0:x1], d['nz'][y0:y1, x0:x1], d['sp'][y0:y1, x0:x1], x0, y0, float(os.environ.get('MOSS', 1)))
                out[y:min(H, y + T), x:min(W, x + T)] = o[y - y0:y - y0 + min(T, H - y), x - x0:x - x0 + min(T, W - x)]
            print('row', y, flush=True)
        cv2.imwrite('/tmp/weathered_joined.png', out)
