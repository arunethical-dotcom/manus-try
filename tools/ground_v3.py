#!/usr/bin/env python3
"""Ground v3: layered live ground built from the user's Holdfast Ground Tiles (art/source/ground/v3), planned in the
"Holdfast Ground Tiles - Generation Spec" doc after studying the example game:

  open ground is calm; colour drifts in hue over large zones; detail gathers at edges (walls, buildings, paths);
  patches have ragged edges; trees / items come in clusters.

  1. control maps (1 texel = Q world px): where each ground type goes, warm / cool light, contact shade
  2. 18 seamless tiles in one texture array, mixed live by shaders/ground_v3.gdshader
  3. hand-painted ground patches (Group D) as sprites
  4. scatter (Group C items) packed in one atlas, placed by rules, drawn by one MultiMesh (shaders/scatter_v3.gdshader)
  5. the paving (paths, the avenue) from build_ground.py as alpha chunks at 1x, only where there is paving

  GROUND_DUMP=/tmp/g.npz python3 tools/build_ground.py     (paving + paved mask, leaves the old chunks alone)
  python3 tools/ground_v3.py /tmp/g.npz

Writes art/game/ground3/* and data/ground3.json. Deterministic.
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/ground/v3')
OUT = os.path.join(ROOT, 'art/game/ground3')
Q = 8                    # world px per control texel
CH = 1024                # paving chunk (world px)
TILE_WORLD = 512         # one 1024 px tile covers 512 world px (1 tile px = 1 screen px at the game's 2x)

# texture-array layers (order of the A files)
LAYERS = ['A01-lush-meadow-1', 'A02-lush-meadow-2', 'A03-lush-meadow-3',
          'A04-golden-meadow-1', 'A05-golden-meadow-2', 'A06-golden-meadow-3',
          'A07-deep-grass-1', 'A08-deep-grass-2', 'A09-deep-grass-3',
          'A10-olive-moss-1', 'A11-olive-moss-2',
          'A12-worn-earth-1', 'A13-worn-earth-2', 'A14-worn-earth-3',
          'A15-path-dust-1', 'A16-path-dust-2',
          'A17-clover-1', 'A18-clover-2']
SHEETS = ['C01-grass-tufts', 'C02-tall-grass', 'C03-pebbles', 'C04-leaf-litter', 'C05-low-plants']


def to8n(x):
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def main(dump):
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if not f.endswith('.import'):
            os.remove(os.path.join(OUT, f))
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
    WW, WH = L['world']
    d = np.load(dump); g8, paved = d['g8'], d['paved']
    qw, qh = (WW + Q - 1) // Q, (WH + Q - 1) // Q
    rng = np.random.RandomState(31)

    # ------------------------------------------------------------ 1. tiles -> one 6 x 3 atlas, imported as a texture array
    # tiles stored at the game's own pixel size (512 px = 512 world px) and uncompressed: every GPU can read them,
    # no compression stripes, same memory as compressed 1024 px tiles
    T = 512
    atlas = Image.new('RGB', (T * 6, T * 3))
    RF = os.path.join(SRC, 'lawn_refined', 'wind-ready', '512')
    means = {}
    for i, n in enumerate(LAYERS):
        lay = os.path.join(RF, n, 'ground.png')          # refined lawn: ground layer only, blades drawn live on top
        im = Image.open(lay if os.path.exists(lay) else os.path.join(SRC, n + '.png')).convert('RGB').resize((T, T), Image.LANCZOS)
        atlas.paste(im, ((i % 6) * T, (i // 6) * T))
        means[n] = [round(float(v), 4) for v in np.asarray(im, np.float32).reshape(-1, 3).mean(0) / 255.0]
    # refined lawn at its full 1024 px (2 texels per world px = one per screen px): ground layer, blade tufts (RGBA)
    # and bend masks, 3 variants side by side, never resized
    RF2 = os.path.join(SRC, 'lawn_refined', 'wind-ready', '1024')
    if os.path.isdir(RF2):
        F = 1024
        lg = Image.new('RGB', (F * 3, F)); bl = Image.new('RGBA', (F * 3, F)); bd = Image.new('L', (F * 3, F))
        for i, n in enumerate(LAYERS[:3]):
            lg.paste(Image.open(os.path.join(RF2, n, 'ground.png')).convert('RGB'), (i * F, 0))
            bl.paste(Image.open(os.path.join(RF2, n, 'blades.png')).convert('RGBA'), (i * F, 0))
            bd.paste(Image.open(os.path.join(RF2, n, 'bend.png')).convert('L'), (i * F, 0))
        lg.save(os.path.join(OUT, 'lawn.png')); bl.save(os.path.join(OUT, 'blades.png')); bd.save(os.path.join(OUT, 'bend.png'))
        for nm in ('lawn', 'blades', 'bend'):
            ip = os.path.join(OUT, nm + '.png.import')
            if os.path.exists(ip) and '2d_array_texture' in open(ip).read():
                continue
            open(ip, 'w').write('[remap]\n\nimporter="2d_array_texture"\ntype="CompressedTexture2DArray"\n\n[params]\n\n'
                'compress/mode=0\ncompress/high_quality=false\ncompress/lossy_quality=0.7\ncompress/hdr_compression=1\n'
                'compress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nslices/horizontal=3\nslices/vertical=1\n')
    json.dump(means, open(os.path.join(OUT, 'tile_means.json'), 'w'))
    atlas.save(os.path.join(OUT, 'tiles.png'))
    imp = os.path.join(OUT, 'tiles.png.import')
    if not os.path.exists(imp) or '2d_array_texture' not in open(imp).read():
        open(imp, 'w').write('[remap]\n\nimporter="2d_array_texture"\ntype="CompressedTexture2DArray"\n\n[params]\n\n'
                             'compress/mode=0\ncompress/high_quality=false\ncompress/lossy_quality=0.7\n'
                             'compress/hdr_compression=1\ncompress/channel_pack=0\nmipmaps/generate=true\n'
                             'mipmaps/limit=-1\nslices/horizontal=6\nslices/vertical=3\n')

    # ------------------------------------------------------------ tileable noise for the shader (replaces per-pixel maths)
    def tnoise(n, period, seed):
        r = np.random.RandomState(seed); k = n // period
        g = r.rand(k, k).astype(np.float32)
        big = cv2.resize(np.tile(g, (3, 3)), (n * 3, n * 3), interpolation=cv2.INTER_CUBIC)
        return big[n:2 * n, n:2 * n]
    N = 256
    ragn = tnoise(N, 4, 51) * 0.30 + tnoise(N, 8, 52) * 0.40 + tnoise(N, 32, 53) * 0.30
    ragn = (ragn - ragn.min()) / (ragn.max() - ragn.min())
    seln = tnoise(N, 64, 54); seln = (seln - seln.min()) / (seln.max() - seln.min())
    Image.fromarray(np.dstack([to8n(ragn), to8n(seln), to8n(np.random.RandomState(55).rand(N, N)), np.full((N, N), 255, np.uint8)]), 'RGBA').save(os.path.join(OUT, 'noise.png'))

    # ------------------------------------------------------------ masks + distances at control resolution
    pm = cv2.resize(paved.astype(np.uint8), (qw, qh), interpolation=cv2.INTER_AREA) > 0
    bm = np.zeros((qh, qw), np.uint8)
    for b in B.values():
        for poly in b.get('collision', []):
            cv2.fillPoly(bm, [(np.array(poly) / Q).astype(np.int32)], 1)
    wm = np.zeros((qh, qw), np.uint8)
    for c in L['chunks']:
        if not c.get('wall'):
            continue
        a = np.array(Image.open(os.path.join(ROOT, 'art/game/walls/depth_%d_%d.png' % (c['x'], c['y']))))[..., 2]   # wall piece ids (walls_v9.py)
        a = cv2.resize((a > 0).astype(np.uint8), (max(1, a.shape[1] // Q), max(1, a.shape[0] // Q)), interpolation=cv2.INTER_NEAREST)
        x, y = c['x'] // Q, c['y'] // Q; hh, ww = min(a.shape[0], qh - y), min(a.shape[1], qw - x)
        wm[y:y + hh, x:x + ww] |= a[:hh, :ww]
    dist = lambda m: cv2.distanceTransform((1 - (m > 0)).astype(np.uint8), cv2.DIST_L2, 5) * Q
    dP, dB, dW = dist(pm), dist(bm), dist(wm)

    def noise(cell, seed):
        r = np.random.RandomState(seed); c = max(1, cell // Q)
        a = r.rand(qh // c + 4, qw // c + 4).astype(np.float32)
        return cv2.resize(a, (a.shape[1] * c, a.shape[0] * c), interpolation=cv2.INTER_CUBIC)[c:c + qh, c:c + qw]

    def warped(cell, seed, amp):
        n = noise(cell, seed)
        wx = (noise(cell * 2, seed + 40) - 0.5) * amp / Q; wy = (noise(cell * 2, seed + 41) - 0.5) * amp / Q
        gx, gy = np.meshgrid(np.arange(qw, dtype=np.float32), np.arange(qh, dtype=np.float32))
        return cv2.remap(n, gx + wx, gy + wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # ------------------------------------------------------------ 2. control maps (the rules)
    near_w, near_b, near_p = np.exp(-dW / 160), np.exp(-dB / 90), np.exp(-dP / 40)
    golden = smooth(warped(2600, 3, 3000) * 0.6 + warped(900, 4, 900) * 0.3 + warped(320, 5, 300) * 0.1, 0.36, 0.62) * (1 - 0.35 * near_w) * (1 - 0.25 * near_b)
    deep = np.clip(smooth(warped(1800, 7, 2000) * 0.7 + warped(600, 8, 500) * 0.3, 0.58, 0.90) * 0.6 + near_w * 0.55 + near_b * 0.30, 0, 1)
    moss = smooth(warped(260, 9, 240), 0.70, 0.78) * smooth(noise(1400, 10), 0.45, 0.6) * np.clip(0.3 + deep, 0, 1) * (1 - golden)
    clover = smooth(warped(110, 13, 120) * 0.75 + noise(40, 15) * 0.25, 0.62, 0.84) * smooth(noise(1200, 14), 0.5, 0.65) * (1 - 0.7 * golden)
    earth = np.clip(np.exp(-dP / 26) * 0.95 + np.exp(-dB / 14) * 0.55 * (noise(120, 17) > 0.45)
                    + smooth(warped(140, 19, 140) * 0.8 + noise(40, 18) * 0.2, 0.68, 0.86) * smooth(noise(1500, 20), 0.55, 0.7) * 0.9, 0, 1)
    dust = np.exp(-dP / 11) * 0.9
    lit = smooth(noise(4200, 11) * 0.75 + noise(1500, 12) * 0.25, 0.25, 0.75)
    shade = np.clip(np.exp(-dW / 70) * 0.55 + np.exp(-dB / 36) * 0.45, 0, 1)
    solid = (bm > 0) | pm
    to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(np.dstack([to8(golden), to8(deep), to8(moss), to8(clover)]), 'RGBA').save(os.path.join(OUT, 'ctrl_a.png'))
    Image.fromarray(np.dstack([to8(earth), to8(dust), to8(lit), to8(shade)]), 'RGBA').save(os.path.join(OUT, 'ctrl_b.png'))

    # ------------------------------------------------------------ 2b. colour map: all the colour, airbrush-soft (from the example game:
    # half-saturated yellow-greens, light / shade / olive / dry drifting over 100-400 px, earth fading in near paths)
    hexc = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    # a royal keep's grounds are tended: one healthy lawn green, mown, no dry or scorched places, no moss blotches;
    # only soft light / shade drift, slightly richer green in sheltered spots, and tidy edges at paths and walls
    KEPT = os.environ.get('GROUND_WILD', '0') != '1'
    if KEPT:
        MEADOW, SUNNY, SHADE, DRY, OLIVE, EARTH, DUST = (hexc(h) for h in
            ('#88AE48', '#A2C25A', '#6C9440', '#9CB052', '#78A044', '#9A8A58', '#B8A878'))
    else:
        MEADOW, SUNNY, SHADE, DRY, OLIVE, EARTH, DUST = (hexc(h) for h in
            ('#97AB46', '#BCCA62', '#6E8640', '#B09F5A', '#7E8840', '#A08A52', '#C2AD72'))
    light = smooth(warped(2200, 61, 2400) * 0.45 + warped(700, 62, 650) * 0.35 + warped(240, 63, 200) * 0.20, 0.32, 0.68)
    blot = smooth(warped(380, 64, 360) * 0.7 + warped(140, 65, 120) * 0.3, 0.62, 0.70)
    dryp = smooth(warped(520, 66, 480) * 0.75 + warped(160, 67, 140) * 0.25, 0.70, 0.76) * (1 - near_w)
    lushp = smooth(warped(460, 68, 420) * 0.75 + warped(150, 69, 130) * 0.25, 0.70, 0.77) * (1 - dryp)
    col = MEADOW * (1 - np.abs(light - 0.5)[..., None] * 2) + np.where((light > 0.5)[..., None], SUNNY, SHADE) * (np.abs(light - 0.5)[..., None] * 2)
    lerp = lambda a, b, t: a * (1 - t[..., None]) + b * t[..., None]
    if KEPT:
        col = lerp(col, DRY, smooth(golden, 0.4, 0.8) * 0.35)                 # faint sun-warmed lawn, never dry
        col = lerp(col, hexc('#62903C'), cv2.GaussianBlur(lushp, (0, 0), 6) * 0.45)   # sheltered richer green, soft
        # no darker / richer grass at wall and building feet (user: no dark green stuck to the buildings)
        earth_soft = np.clip(np.exp(-dP / 9) * 0.7 + np.exp(-dB / 6) * 0.25, 0, 1) * (~pm)   # tidy, narrow edges
        col = lerp(col, EARTH, earth_soft)
        golden = golden * 0.3; deep = deep * 0.0; moss = moss * 0.0
    else:
        col = lerp(col, DRY, smooth(golden, 0.25, 0.6) * 0.85)
        col = lerp(col, hexc('#B8A162'), dryp * 0.8)
        col = lerp(col, hexc('#5F8A3A'), lushp * 0.7)
        col = lerp(col, hexc('#6F7C3C'), blot * 0.75)
        col = lerp(col, SHADE * 0.92, np.clip(deep, 0, 1) * 0.75)
        col = lerp(col, OLIVE, moss * 0.6)
        earth_soft = np.clip(np.exp(-dP / 34) * 0.9 + np.exp(-dB / 22) * 0.35, 0, 1) * (~pm)
        col = lerp(col, EARTH, earth_soft)
    # under the trees the ground itself changes (no shade decal): the crown's outline laid flat on the ground,
    # straight under it (no sun), becomes deep, lusher grass with a ragged edge; olive moss gathers round the trunk
    under, near_trunk = under_trees(qw, qh, noise)
    col = lerp(col, hexc('#4A7A34'), under * 0.95)
    col = lerp(col, hexc('#64803A'), near_trunk * 0.35)
    golden = golden * (1 - under); deep = np.maximum(deep, under); moss = np.maximum(moss, near_trunk * 0.7)
    col = lerp(col, DUST, np.exp(-dP / (5 if KEPT else 12)) * (0.4 if KEPT else 0.7) * (~pm))
    col = cv2.GaussianBlur(col, (0, 0), 1.1)                       # ~9 world px: soft but defined edges
    # warm / cool light and contact shade baked in (one less map for the shader to read)
    col = col * (np.array([0.96, 0.98, 1.01], np.float32) * (1 - lit[..., None]) + np.array([1.03, 1.02, 0.97], np.float32) * lit[..., None])
    if not KEPT: col = col * (1 - 0.18 * cv2.GaussianBlur(shade, (0, 0), 1.0))[..., None]
    # alpha: slow noise that picks which version of a tile shows (sampled with the colour)
    sel_f = smooth(noise(1300, 71), 0.0, 1.0)
    Image.fromarray(np.dstack([np.clip(col, 0, 255).astype(np.uint8), to8(sel_f)]), 'RGBA').save(os.path.join(OUT, 'colour.png'))
    # detail weights for the shader (soft): which tile's marks show
    Image.fromarray(np.dstack([to8(golden), to8(deep), to8(moss), to8(np.maximum(earth_soft, np.exp(-dP / (5 if KEPT else 12)) * (~pm)))]), 'RGBA').save(os.path.join(OUT, 'ctrl_a.png'))

    # ------------------------------------------------------------ 3. paving at 1x, alpha chunks only where paved
    pave = []
    soft = cv2.GaussianBlur(paved.astype(np.float32), (0, 0), 0.7)
    for cy in range(0, WH, CH):
        for cx in range(0, WW, CH):
            a = soft[cy:cy + CH, cx:cx + CH]
            if a.max() < 0.02:
                continue
            rgba = np.dstack([g8[cy:cy + CH, cx:cx + CH], (np.clip(a, 0, 1) * 255).astype(np.uint8)])
            Image.fromarray(rgba, 'RGBA').save(os.path.join(OUT, 'pave_%d_%d.webp' % (cx, cy)), quality=90, method=6)
            pave.append([cx, cy])

    # ------------------------------------------------------------ 4. scatter atlas (all Group C items, tight crops)
    items = []
    for si, sn in enumerate(SHEETS):
        im = Image.open(os.path.join(SRC, sn + '.png')).convert('RGBA')
        for k in range(16):
            r, c = divmod(k, 4)
            cell = im.crop((c * 512, r * 512, c * 512 + 512, r * 512 + 512))
            a = np.array(cell.split()[3]); a[a < 12] = 0
            ys, xs = np.nonzero(a)
            if len(xs) == 0:
                continue
            bb = (xs.min() - 1, ys.min() - 1, xs.max() + 2, ys.max() + 2)
            items.append((si, cell.crop(bb)))
    AW, x, y, rowh, rects = 1024, 1, 1, 0, []
    for si, im in items:
        if x + im.width + 1 > AW:
            x, y, rowh = 1, y + rowh + 1, 0
        rects.append([int(x), int(y), im.width, im.height]); x += im.width + 1; rowh = max(rowh, im.height)
    AH = 1 << int(np.ceil(np.log2(y + rowh + 1)))
    sa = Image.new('RGBA', (AW, AH))
    for (si, im), r in zip(items, rects):
        sa.paste(im, (r[0], r[1]))
    sa.save(os.path.join(OUT, 'scatter.png'))
    kind = [si for si, _ in items]
    by_kind = {k: [i for i, s in enumerate(kind) if s == k] for k in range(len(SHEETS))}

    # ------------------------------------------------------------ 5. patches (Group D), 4 per sheet
    patches_img = []
    for pi, pn in enumerate(['D01-earth-patches', 'D02-moss-clover-patches']):
        im = Image.open(os.path.join(SRC, pn + '.png')).convert('RGBA')
        for k in range(4):
            r, c = divmod(k, 2)
            cell = im.crop((c * 1024, r * 1024, c * 1024 + 1024, r * 1024 + 1024))
            cell = cell.crop(cell.getbbox())
            name = 'patch_%d_%d.png' % (pi, k)
            cell.save(os.path.join(OUT, name)); patches_img.append((pi, name, cell.size))

    def free(xq, yq, pad_q):
        y0, y1, x0, x1 = max(0, yq - pad_q), min(qh, yq + pad_q + 1), max(0, xq - pad_q), min(qw, xq + pad_q + 1)
        return not solid[y0:y1, x0:x1].any() and not wm[y0:y1, x0:x1].any()

    patches = []
    tries = 0
    while len(patches) < 160 and tries < 20000:
        tries += 1
        wx, wy = rng.uniform(200, WW - 200), rng.uniform(200, WH - 200)
        xq, yq = int(wx / Q), int(wy / Q)
        earth_like = dP[yq, xq] < 260 or dB[yq, xq] < 200
        pi = 0 if (earth_like and rng.rand() < 0.7) else 1
        if pi == 1 and golden[yq, xq] > 0.6:
            continue
        if not free(xq, yq, 18):
            continue
        if any((p['pos'][0] - wx) ** 2 + (p['pos'][1] - wy) ** 2 < 420 ** 2 for p in patches):
            continue
        cand = [i for i, (pp, _, _) in enumerate(patches_img) if pp == pi]
        k = cand[rng.randint(len(cand))]
        patches.append({'tex': patches_img[k][1], 'pos': [int(round(wx)), int(round(wy))], 'rot': round(rng.uniform(0, 6.283), 3),
                        'flip': int(rng.rand() < 0.5), 'scale': round(0.25 * rng.uniform(0.8, 1.2), 3)})

    # ------------------------------------------------------------ 6. scatter placement: sparse in the open, dense at edges, clustered
    cluster = smooth(noise(260, 23), 0.45, 0.85) ** 1.5
    edge_mat = np.zeros((qh, qw), np.float32)
    for m in (golden, deep, clover, earth):
        gy_, gx_ = np.gradient(m); edge_mat = np.maximum(edge_mat, np.sqrt(gx_ ** 2 + gy_ ** 2) * 6)
    edge = np.clip(np.maximum.reduce([np.exp(-dW / 70), np.exp(-dB / 45), np.exp(-dP / 26) * 0.8, np.clip(edge_mat, 0, 1) * 0.6]), 0, 1)
    dens = 0.006 + 0.16 * edge * (0.35 + 0.65 * cluster) + 0.03 * cluster          # items per (8 px)^2 cell ... scaled below
    dens *= 64 / 64.0
    inst = []
    # one candidate per control texel, accepted with probability dens * k
    K = 0.55
    ys, xs = np.nonzero(rng.rand(qh, qw) < dens * K)
    for yq, xq in zip(ys, xs):
        if solid[yq, xq] or wm[yq, xq]:
            continue
        # keep off the paving edge and building / wall footprints by a few px
        if dP[yq, xq] < 6 or dB[yq, xq] < 4 or dW[yq, xq] < 4:
            continue
        wx = xq * Q + rng.uniform(0, Q); wy = yq * Q + rng.uniform(0, Q)
        e_w, e_b, e_p = np.exp(-dW[yq, xq] / 70), np.exp(-dB[yq, xq] / 45), np.exp(-dP[yq, xq] / 26)
        r = rng.rand()
        if e_p > 0.4 and r < 0.45:
            k = 2                                           # pebbles by paths
        elif (e_w > 0.35 or e_b > 0.35) and r < 0.45:
            k = 1                                           # tall grass at wall and building feet
        elif (clover[yq, xq] > 0.4 or moss[yq, xq] > 0.4) and r < 0.6:
            k = 4                                           # low plants in clover / moss
        elif r < 0.07:
            k = 2
        elif r < 0.11:
            k = 4
        elif r < 0.125 and deep[yq, xq] > 0.5:
            k = 3                                           # a few fallen leaves in the deep grass
        else:
            k = 0                                           # tufts
        it = by_kind[k][rng.randint(len(by_kind[k]))]
        g = golden[yq, xq]; dp = deep[yq, xq]
        tint = [1.0 + 0.10 * g - 0.10 * dp, 1.0 - 0.02 * g - 0.08 * dp, 0.95 - 0.12 * g - 0.04 * dp]
        inst.append([round(float(wx), 1), round(float(wy), 1), int(it), int(rng.rand() < 0.5)] + [round(float(v), 3) for v in tint])
    inst.sort(key=lambda v: v[1])

    json.dump({'world': [WW, WH], 'q': Q, 'tile_world': TILE_WORLD, 'pave_chunk': CH, 'pave': pave,
               'atlas_size': [AW, AH], 'rects': rects, 'kind': kind, 'patches': [], 'scatter': []},
              open(os.path.join(ROOT, 'data/ground3.json'), 'w'), separators=(',', ':'))
    print('ground v3: pave chunks', len(pave), 'patches', len(patches), 'scatter', len(inst), 'items', len(items))


def under_trees(qw, qh, noise):
    """Lusher, deeper grass under the trees (0..1, control resolution) and moss at some trunk feet.

    Balanced, never the same twice: each tree gets its own amount (some barely any), its own size (a part of the
    crown, not all of it), a small drift off the trunk, and an outline that breaks into clumps and islands towards
    its edge. Thin crowns (silverbark) shelter less than full ones; the tended lawns get less than the wild woods.
    """
    p = os.path.join(ROOT, 'data/trees.json')
    under = np.zeros((qh, qw), np.float32); trunk = np.zeros((qh, qw), np.float32)
    if not os.path.exists(p):
        return under, trunk
    D = json.load(open(p))
    KIND = {'elder_oak': (0.78, 1.0), 'weeping_heart': (0.72, 1.0), 'silverbark': (0.72, 0.92)}   # (size, amount)
    rag = noise(48, 81) * 0.6 + noise(16, 82) * 0.4                  # ragged grassy edge
    clump = noise(56, 84) * 0.6 + noise(18, 85) * 0.4                 # where the outer part breaks into islands
    mossn = noise(24, 83)
    alpha = {}
    for t in D['trees']:
        S = D['sprites'][t['name']]
        r = np.random.RandomState(int(t['seed']) % 100000 + 7)
        if t['name'] not in alpha:
            a = Image.open(os.path.join(ROOT, S['crown_image'][6:])).split()[-1]
            alpha[t['name']] = a.crop(tuple(S['crown']))
        x0, y0, x1, y1 = S['crown']
        sc = t['scale'] * 0.5; fx = -1.0 if t.get('flip') else 1.0
        size_k, amt_k = KIND.get(t['kind'], (0.65, 0.8))
        amount = amt_k * (r.uniform(0.3, 0.45) if r.rand() < 0.18 else r.uniform(0.72, 1.0))
        if t['zone'] != 'woods':
            amount *= 0.85                                           # tended lawns: gentler
        cw = (x1 - x0) * sc * size_k * r.uniform(0.85, 1.15); dp = cw * 0.62 * r.uniform(0.85, 1.1)
        w, h = max(3, int(cw / Q)), max(2, int(dp / Q))
        m = np.asarray(alpha[t['name']].resize((w, h), Image.LANCZOS), np.float32) / 255.0
        if t.get('flip'):
            m = m[:, ::-1]
        if r.rand() < 0.5:
            m = m[:, ::-1]
        cx = t['x'] + ((x0 + x1) * 0.5 - S['size'][0] * 0.5) * sc * fx + r.uniform(-0.12, 0.12) * cw
        cy = t['y'] - dp * r.uniform(0.0, 0.25)
        ox, oy = int(round(cx / Q - w / 2)), int(round(cy / Q - h / 2))
        X0, Y0, X1, Y1 = max(0, ox), max(0, oy), min(qw, ox + w), min(qh, oy + h)
        if X1 <= X0 or Y1 <= Y0:
            continue
        m = cv2.GaussianBlur(m, (0, 0), 1.0)[Y0 - oy:Y1 - oy, X0 - ox:X1 - ox]
        yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
        d = np.sqrt(((xx - t['x'] / Q) / (w / 2)) ** 2 + ((yy - t['y'] / Q) / (h / 2)) ** 2)
        core = np.clip(1.0 - d, 0, 1)
        m = m * smooth(clump[Y0:Y1, X0:X1] + core * 0.8, 0.40, 0.58)            # solid near the trunk, islands outside
        m = smooth(m + (rag[Y0:Y1, X0:X1] - 0.5) * 0.45, 0.22, 0.52) * amount * (0.6 + 0.4 * smooth(core, 0.0, 0.6))   # richest near the trunk
        under[Y0:Y1, X0:X1] = np.maximum(under[Y0:Y1, X0:X1], m)
        # moss at the trunk foot of about half the trees, more in the woods
        if r.rand() < (0.55 if t['zone'] == 'woods' else 0.3):
            rx, ry = max(2.0, cw * 0.30 / Q), max(1.5, cw * 0.14 / Q)
            dd = np.sqrt(((xx - t['x'] / Q) / rx) ** 2 + ((yy - t['y'] / Q) / ry) ** 2)
            mm = smooth(np.clip(1.3 - dd, 0, 1) + (mossn[Y0:Y1, X0:X1] - 0.5) * 0.7, 0.3, 0.7) * r.uniform(0.4, 0.9)
            trunk[Y0:Y1, X0:X1] = np.maximum(trunk[Y0:Y1, X0:X1], mm)
    return under, trunk

if __name__ == '__main__':
    main(sys.argv[1])
