import sys, json, math, os, numpy as np, cv2
sys.argv = ['x']
src = open('/home/claude/wallhd/ring_left.py').read()
src = src[:src.index("exec(open('/tmp/prims.py')")]
exec(src)
OUT = os.environ.get('PIECES_OUT', '/tmp/wall_left_19'); os.makedirs(OUT, exist_ok=True)
img = cv2.imread(os.environ.get('IMG', '/tmp/ring_left.png'), cv2.IMREAD_UNCHANGED)          # BGRA
A = img[..., 3] > 0
PX = np.load('/tmp/ring_px.npy'); PY = np.load('/tmp/ring_py.npy')
H_, W_ = A.shape
# ---- cut list: every tower is a piece; runs between towers split so no piece is longer than ~2000 HD px on screen
MAXLEN = 2000 / SCALE
ts = sorted(TOWERS, key=lambda T: T['s'])
def screen_s(s):            # metric arc -> screen arc
    i = max(0, min(len(C) - 2, int(np.searchsorted(CUM, s, side='right') - 1)))
    return SCUM[i] + (SCUM[i + 1] - SCUM[i]) * (s - CUM[i]) / (CUM[i + 1] - CUM[i])
NPIECE = 19
pieces = []
cuts = [s_from_screen(SCUM[-1] * j / NPIECE) for j in range(NPIECE + 1)]
for j in range(1, NPIECE):                      # never cut through a tower: slide the cut to the nearer side of it
    for T in TOWERS:
        half = T['r'] + 2.5 * m_
        if abs(cuts[j] - T['s']) < half:
            cuts[j] = T['s'] - half if cuts[j] < T['s'] else T['s'] + half
cuts[0], cuts[-1] = -1e9, 1e9
for j in range(NPIECE): pieces.append(('wall', (cuts[j], cuts[j + 1])))
# ---- label every pixel (in bands of rows to keep memory low)
def label(px, py):
    best = np.full(px.shape, 1e18); sarc = np.zeros(px.shape)
    for i in range(len(C) - 1):
        a, b = C[i], C[i + 1]; d = b - a; L2 = d @ d
        t = np.clip(((px - a[0]) * d[0] + (py - a[1]) * d[1]) / L2, 0, 1)
        dist = (px - a[0] - t * d[0]) ** 2 + (py - a[1] - t * d[1]) ** 2
        u = dist < best; best[u] = dist[u]; sarc[u] = CUM[i] + t[u] * math.sqrt(L2)
    tdist = np.full(px.shape, 1e18)
    for T in TOWERS:
        dd = np.hypot(px - T['c'][0], py - T['c'][1]); u = (dd < T['r'] + 1.6 * m_) & (dd < tdist)
        sarc[u] = T['s']; tdist[u] = dd[u]
    lab = np.full(px.shape, -1, np.int16)
    for pid, (kind, data) in enumerate(pieces):
        s0, s1 = data; lab[(sarc >= s0) & (sarc < s1)] = pid
    return lab
LAB = np.full(A.shape, -1, np.int16)
for y in range(0, H_, 512):
    mm_ = A[y:y + 512]
    if mm_.any():
        sub = LAB[y:y + 512]; sub[mm_] = label(PX[y:y + 512][mm_].astype(np.float64), PY[y:y + 512][mm_].astype(np.float64))
del PX, PY
lab = LAB[A]
print("unlabelled px", int((lab < 0).sum()), flush=True)
# ---- write pieces
names = []; wn = 0; tn = 0; meta = []
check = np.zeros_like(img)
for pid, (kind, data) in enumerate(pieces):
    pm = (LAB == pid)
    if not pm.any(): continue
    ys, xs = np.nonzero(pm); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = img[y0:y1, x0:x1].copy(); mk = pm[y0:y1, x0:x1]; crop[~mk] = 0
    name = f'piece_{len(names) + 1:02d}'
    names.append(name)
    cv2.imwrite(f'{OUT}/transparent/{name}.png' if os.makedirs(f'{OUT}/transparent', exist_ok=True) is None else '', crop)
    mag = crop[..., :3].copy(); mag[~mk] = (255, 0, 255)
    os.makedirs(f'{OUT}/magenta', exist_ok=True); cv2.imwrite(f'{OUT}/magenta/{name}.png', mag)
    meta.append(dict(piece=name, x=int(x0), y=int(y0), width=int(x1 - x0), height=int(y1 - y0),
                     world_x=round((x0 + GX0) / SCALE, 1), world_y_screen=round((y0 + GY0) / SCALE, 1)))
    check[y0:y1, x0:x1][mk] = crop[mk]
json.dump(dict(canvas_width=W_, canvas_height=H_, scale='2 HD px per world px', origin_world_px=[GX0 / SCALE, GY0 / SCALE],
               pieces=meta), open(f'{OUT}/layout.json', 'w'), indent=1)
print('pieces', len(names), 'join diff', int(cv2.absdiff(check, img).max()))
for mm in meta: print(mm['piece'], mm['width'], mm['height'])
# ---- numbered map
small = img[..., :3].copy(); small[~A] = (255, 0, 255)
del check
cols = [(40, 40, 200), (40, 160, 40), (200, 120, 0), (160, 0, 160), (0, 140, 200)]
over = small.copy()
for k_, mm in enumerate(meta):
    pm = (LAB == k_) if False else None
for pid in range(len(pieces)):
    over[LAB == pid] = (np.array(cols[pid % len(cols)]) * 0.45 + small[LAB == pid] * 0.55).astype(np.uint8)
sm = cv2.resize(over, (W_ // 5, H_ // 5), interpolation=cv2.INTER_AREA)
for pid, mm in enumerate(meta):
    ys, xs = np.nonzero(LAB == pid); cx, cy = int(xs.mean() / 5), int(ys.mean() / 5)
    cv2.putText(sm, mm['piece'][-2:], (cx - 18, cy + 10), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(sm, mm['piece'][-2:], (cx - 18, cy + 10), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
cv2.imwrite(f'{OUT}/piece_map.png', sm)
