#!/usr/bin/env python3
"""The Hand's Garden v3 - a garden for unofficial meetings and secret exchanges.

Every part has a job, from public to secret:
  court      fountain court on the gate axis: anyone at court may walk here; the falling water covers low talk
  pavilion   the Hand's terrace: he receives "by chance" and sees the whole court, and only the court
  whisper    two benches with a hedge between them, each reached by its own path: two people talk, nobody sees them meet
  rosewalk   a roof of roses: hides walkers from the wall-walk guards and the tower windows
  oak        the old oak lawn: a hollow between the roots is the letter drop
  cabinet    the hedge room with the private table, beside the Hand's tower: two ways out, no straight line of sight in
  tryst      the weeping tree and its bench: lovers' meeting place - the perfect excuse; behind the cabinet hedge
  handswalk  the Hand's own way: tower -> wicket -> along the wall behind the hedge -> postern -> the ring wall's door
  orchard    fruit trees, physic beds and the gardener's door: messengers come and go as servants
Gravel (the public paths) crunches underfoot, the secret ways are turf with stepping stones: silent.
All furniture is at Kael's scale (26 px tall). Hedges and walls are taller than a man; World.gd fades them over Kael.
No cast shadows (the day and night light comes later).

Pieces: art/source/keep/garden (walls, hedge, gravel, trees, bench, urn) and garden_hd (pavilion, fountain, arbor,
flowers, table). Writes art/game/keep/garden/*, the 'hg_*' entries of data/keep_buildings.json, the garden's two trees
in data/trees.json and data/garden_spots.json (the places Kael can examine).

  python3 tools/garden_v3.py
"""
import json, math, os, random, glob
import numpy as np, cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'art/source/keep/garden/'); HD = os.path.join(ROOT, 'art/source/keep/garden_hd/')
OUT = os.path.join(ROOT, 'art/game/keep/garden/'); RES = 'res://art/game/keep/garden/'
rnd = random.Random(12); nr = np.random.default_rng(12)
NAME = "Hand's Garden"; CELL = 16
E = {}; TEX = {}

# ------------------------------------------------------------------ helpers
def img(p): return Image.open(p).convert('RGBA')
def scaled(im, k):                                             # premultiplied, so edges stay clean
    w, h = max(1, round(im.width * k)), max(1, round(im.height * k))
    a = np.asarray(im).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    a[..., :3] = a[..., :3] / np.maximum(a[..., 3:], 1) * 255
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
def trim(im): return im.crop(im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox())
def save(name, im):
    if name not in TEX: im.save(OUT + name + '.png'); TEX[name] = im
    return RES + name + '.png'
def R(x0, y0, x1, y1): return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
n_ = [0]
def put(tex, im, x, y, z=None, col=(), mask=False, key=None, **kw):
    """im: picture at 2 px per world px, x, y its top-left in the world; z the ground line it is sorted by"""
    w, h = im.width / 2, im.height / 2; n_[0] += 1
    k = 'hg_%s' % (key or n_[0])
    e = dict(name=NAME, image=save(tex, im), pos=[round(x, 1), round(y, 1)], size=[w, h], z_line=round(y + h if z is None else z, 1),
             collision=[[[round(p, 1) for p in q] for q in c] for c in col], **kw)
    if mask:
        a = (np.asarray(im.getchannel('A')) > 110).astype(np.float32); H, W = -(-im.height // 32) * 32, -(-im.width // 32) * 32
        g = np.zeros((H, W)); g[:a.shape[0], :a.shape[1]] = a; g = g.reshape(H // 32, 32, W // 32, 32).mean((1, 3)) > .45
        e['mask'] = [''.join('01'[int(v)] for v in r) for r in g]; e['mask_cell'] = CELL
    E[k] = e; return e
def stand(tex, im, cx, base, col=None, **kw):                  # a piece standing at (cx, base)
    w = im.width / 2; c = [] if col is None else [R(cx - col[0], base - col[1], cx + col[0], base)]
    return put(tex, im, cx - w / 2, base - im.height / 2, base, c, **kw)

def stonetone(im, k=1.0):                                      # the old pack's orange stone, brought to the castle wall's sand
    a = np.asarray(im).astype(np.float32); c = a[..., :3]; r, g, b = c[..., 0], c[..., 1], c[..., 2]
    warm = ((r - b) / 110).clip(0, 1)[..., None] * (r > g)[..., None] * k; l = c.mean(-1, keepdims=True)
    t = l * np.array([1.21, 1.02, .70]) + np.array([6, 3, 0]); a[..., :3] = (c * (1 - warm * .72) + t * warm * .72).clip(0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')

# ------------------------------------------------------------------ hedges
B1 = np.asarray(img(A + 'B1-hedge-straight.png'))[..., :3].astype(np.float32)
TOPS, FACE = B1[1:28], B1[30:112]                              # sunlit top leaves, the clipped face
def top_plane(w, h, x0, y0):
    """leafy top, w x h px, anchored to the world so joining hedges match"""
    o = np.zeros((h + 60, w, 3), np.float32); wt = np.zeros((h + 60, w, 1), np.float32); r = random.Random(int(y0))
    ramp = np.minimum(np.minimum(np.arange(27) + 1, 27 - np.arange(27)) / 7.0, 1)[:, None, None]
    for y in range(-6, h + 20, 19):
        sh = int(x0 + (y0 + y) * 7.3) % 512; s = np.roll(np.tile(TOPS, (1, w // 512 + 2, 1)), -sh, 1)[:, :w]
        if (y // 19) % 2: s = s[::-1]
        a, b = max(0, y), min(h + 40, y + 27); o[a:b] = o[a:b] * (1 - ramp[a - y:b - y]) + s[a - y:b - y] * ramp[a - y:b - y] if wt[a:b].any() else s[a - y:b - y]; wt[a:b] = 1
    return o[:h]
def rough(mask, amp, seed):                                    # leafy edge: push the outline by smooth noise
    h, w = mask.shape; g = np.random.default_rng(seed)
    n = [cv2.resize(cv2.GaussianBlur(g.standard_normal((h // 3 + 3, w // 3 + 3)).astype(np.float32), (0, 0), 1.0), (w, h)) for _ in range(2)]
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    return cv2.remap(mask.astype(np.float32), xx + n[0] * amp * 2.6, yy + n[1] * amp * 2.6, cv2.INTER_LINEAR)
def hedge(x0, y0, x1, y1, H=41, key=None, scale=1.0, solid=True, mask=True):
    """a clipped hedge on the ground rectangle, H world px tall"""
    P = 5; w, d, h = round((x1 - x0) * 2), round((y1 - y0) * 2), round(H * 2); W, Hh = w + 2 * P, d + h + 2 * P
    t = top_plane(round(W / scale), round((d + P) / scale) + 1, x0 / scale, y0 / scale)
    f = np.tile(FACE, (1, int(W / scale) // 512 + 2, 1)); sh = int(x0 * 2 / scale) % 512; f = f[:, sh:sh + round(W / scale)]
    if f.shape[1] < round(W / scale): f = np.tile(f, (1, 2, 1))[:, :round(W / scale)]
    t = cv2.resize(t, (W, d + P), interpolation=cv2.INTER_AREA); f = cv2.resize(f, (W, h + P), interpolation=cv2.INTER_AREA)
    c = np.zeros((Hh, W, 3), np.float32); c[:d + P] = t; c[d + P:] = f[:Hh - d - P]
    # soften the line between top and face
    for i in range(6): a = (i + 1) / 7; c[d + P - 3 + i] = c[d + P - 3 + i] * (1 - a * .5) + f[min(i, h)] * a * .5
    c = c * np.array([1.06, .99, 1.1]) + np.array([12, 11, 8])                # a touch calmer, to sit with the lawn
    m = np.zeros((Hh, W), np.uint8); r = 7
    cv2.rectangle(m, (P + r, P), (W - P - r, Hh - P - 1), 255, -1); cv2.rectangle(m, (P, P + r), (W - P, Hh - P - 1), 255, -1)
    for cx in (P + r, W - P - r): cv2.circle(m, (cx, P + r), r, 255, -1)
    m = rough(m, 1.0 * max(.6, scale), int(x0 * 3 + y0))
    im = Image.fromarray(np.dstack([c, m]).clip(0, 255).astype(np.uint8), 'RGBA')
    col = [R(x0, y0, x1, y1)] if solid else []
    return put('hedge_%d_%d_%d_%d' % (x0, y0, x1, y1), im, x0 - P / 2, y0 - H - P / 2, y1, col, mask=mask, key=key)

# ------------------------------------------------------------------ walls
WK = .575; WH = 46                                              # wall height in the world
W1 = stonetone(scaled(img(A + 'A1-wall-straight.png'), WK)); W2 = stonetone(scaled(img(A + 'A2-wall-ivy.png'), WK))
PIER = stonetone(scaled(trim(img(A + 'A3-wall-pier.png')), .55)); SIDE = stonetone(scaled(trim(img(A + 'A4-wall-side.png')), .5))
def wall_h(x0, x1, y, ivy=(), piers=True):
    n = max(1, round((x1 - x0) / 172)); s = (x1 - x0) / n
    for i in range(n):
        a, b = x0 + i * s, x0 + (i + 1) * s; iv = i in ivy; src = W2 if iv else W1; w = round((b - a) * 2)
        o = 0 if iv else rnd.randrange(0, 200); t = Image.new('RGBA', (w, src.height))
        for q in range(-o, w, src.width): t.paste(src, (q, 0))
        put('wall_%d_%d' % (a, y), t, a, y - t.height / 2, y, [R(a, y - 9, b, y)], mask=True)
    if piers:
        for i in range(n + 1): stand('pier', PIER, x0 + i * s, y + 2, (PIER.width / 4, 11), mask=True)
def wall_v(x, y0, y1, piers=()):
    h = round((y1 - y0) * 2); t = Image.new('RGBA', (SIDE.width, h))
    for q in range(0, h, SIDE.height): t.paste(SIDE, (0, q))
    put('wallv_%d_%d' % (x, y0), t, x - SIDE.width / 4, y0 - WH, y1, [R(x - 10, y0 - 9, x + 10, y1)], mask=True)
    for y in piers: stand('pier', PIER, x, y, (PIER.width / 4, 11), mask=True)

# ------------------------------------------------------------------ the ground
FX0, FY0, FX1, FY1 = 6300, 1270, 8860, 2600                    # everything painted on the ground
GW, GH = (FX1 - FX0) * 2, (FY1 - FY0) * 2
def newm(): return np.zeros((GH, GW), np.uint8)
def T(p): return (np.array(p, float) - [FX0, FY0]) * 2
def line(m, pts, w):                                            # smooth path through the points
    p = np.array(pts, float); q = [p[0]]
    if len(p) > 2:
        pp = np.vstack([p[0] * 2 - p[1], p, p[-1] * 2 - p[-2]])
        for i in range(1, len(pp) - 2):
            for t in np.linspace(0, 1, 24)[1:]:
                a, b, c, d = pp[i - 1:i + 3]; q.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    else: q = [p[0], p[1]]
    cv2.polylines(m, [T(q).round().astype(np.int32)], False, 255, int(w * 2), cv2.LINE_AA)
def rect(m, x0, y0, x1, y1, r=0):
    a, b = T([x0, y0]).astype(int), T([x1, y1]).astype(int); r = int(r * 2)
    if r:
        cv2.rectangle(m, (a[0] + r, a[1]), (b[0] - r, b[1]), 255, -1); cv2.rectangle(m, (a[0], a[1] + r), (b[0], b[1] - r), 255, -1)
        for cx in (a[0] + r, b[0] - r):
            for cy in (a[1] + r, b[1] - r): cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    else: cv2.rectangle(m, tuple(a), tuple(b), 255, -1)
def ell(m, cx, cy, rx, ry): c = T([cx, cy]).astype(int); cv2.ellipse(m, tuple(int(v) for v in c), (int(rx * 2), int(ry * 2)), 0, 0, 360, 255, -1, cv2.LINE_AA)
def tile(p, k): t = np.asarray(scaled(img(p), k))[..., :3].astype(np.float32); return np.tile(t, (GH // t.shape[0] + 1, GW // t.shape[1] + 1, 1))[:GH, :GW]
def noise(s, seed):
    g = np.random.default_rng(seed).standard_normal((GH // s + 2, GW // s + 2)).astype(np.float32)
    n = cv2.resize(cv2.GaussianBlur(g, (0, 0), 1.1), (GW, GH), interpolation=cv2.INTER_CUBIC); return n / n.std()

gravel, stone, soil, lawn, steps_ = newm(), newm(), newm(), newm(), []
AX = 7617                                                       # the axis: gate - fountain - pavilion
exec(open(os.path.join(ROOT, 'tools/garden_v3_plan.py')).read())

def ground():
    O = np.zeros((GH, GW, 4), np.float32)
    n1, n2 = noise(5, 3), noise(40, 4)
    def lay(tex, m, a=1.0):
        al = (m.astype(np.float32) / 255 * a)[..., None]; ao = O[..., 3:] / 255
        out = al + ao * (1 - al); O[..., :3] = np.where(out > 0, (tex * al + O[..., :3] * ao * (1 - al)) / np.maximum(out, 1e-6), O[..., :3]); O[..., 3:] = out * 255
    def ragged(m, amp):                                         # grass creeps over the edge
        d = cv2.GaussianBlur(m, (0, 0), 3.2).astype(np.float32) / 255 + n1 * .055 * amp; return ((d - .5) * 7 + .5).clip(0, 1) * 255
    # the lawn: the castle meadow, mown - soft stripes over the real ground, no second green
    yy, xx = np.mgrid[:GH, :GW]
    band = (((xx + yy * .0) // 56) % 2).astype(np.float32); lm = cv2.GaussianBlur(lawn, (0, 0), 6)
    lay(np.full((GH, GW, 3), (106, 158, 52), np.float32), lm * band, .13); lay(np.full((GH, GW, 3), (196, 214, 104), np.float32), lm * (1 - band), .10)
    g = tile(A + 'C1-gravel.png', .72); g = g * np.array([.935, .895, .83]) + n2[..., None] * 3.2
    gm = ragged(gravel, 1.0)
    edge = (ragged(cv2.dilate(gravel, np.ones((5, 5), np.uint8)), 1.2) - gm).clip(0, 255)
    lay(np.full((GH, GW, 3), (126, 118, 66), np.float32) + n1[..., None] * 8, edge, .75); lay(g, gm)
    s = tile(HD + 'ground/paving_tile.png', .5) * np.array([.95, .925, .88]) + n2[..., None] * 3
    k = cv2.dilate(stone, np.ones((9, 9), np.uint8)); lay(np.full((GH, GW, 3), (176, 142, 84), np.float32) + n1[..., None] * 5, k); lay(s, stone)
    # soil of the beds
    sm = ragged(soil, .8); lay(np.stack([104 + n1 * 9 + n2 * 4, 78 + n1 * 7 + n2 * 3, 50 + n1 * 5 + n2 * 2], -1), sm)
    # stepping stones: cut from the paving, worn round, grass between
    base = tile(HD + 'ground/paving_tile.png', .5) * np.array([.86, .86, .80])
    for q_ in steps_:
        x, y, r = (*q_, 9.5)[:3]
        c = T([x, y]); a = [2 * math.pi * i / 9 for i in range(9)]; q = [[c[0] + math.cos(t) * r * 2 * rnd.uniform(.86, 1.1), c[1] + math.sin(t) * r * 1.35 * rnd.uniform(.86, 1.1)] for t in a]
        m = newm(); cv2.fillPoly(m, [np.array(q).astype(np.int32)], 255, cv2.LINE_AA); x0, y0 = int(c[0] - 50), int(c[1] - 40); sl = np.s_[max(0, y0):y0 + 80, max(0, x0):x0 + 100]
        for tex, mm, al in ((np.full((GH, GW, 3), (88, 104, 48), np.float32)[sl], cv2.GaussianBlur(cv2.dilate(m[sl], np.ones((5, 5), np.uint8)), (0, 0), 1), .8), (None, m[sl], 1.0)):
            col = tex if tex is not None else np.full(m[sl].shape + (3,), 1.0, np.float32) * (np.array([196, 180, 142]) + rnd.uniform(-10, 8)) + n1[sl][..., None] * 5
            al_ = (mm.astype(np.float32) / 255 * al)[..., None]; ao = O[sl][..., 3:] / 255; out = al_ + ao * (1 - al_)
            O[sl][..., :3] = np.where(out > 0, (col * al_ + O[sl][..., :3] * ao * (1 - al_)) / np.maximum(out, 1e-6), O[sl][..., :3]); O[sl][..., 3:] = out * 255
    for p, cx, cy, k in decals: im = np.asarray(scaled(trim(img(p)) if cx is not None else img(p), k)).astype(np.float32); c = T([cx, cy]).astype(int); y0, x0 = c[1] - im.shape[0] // 2, c[0] - im.shape[1] // 2; sl = np.s_[y0:y0 + im.shape[0], x0:x0 + im.shape[1]]; al = im[..., 3:] / 255; O[sl][..., :3] = O[sl][..., :3] * (1 - al) + im[..., :3] * al; O[sl][..., 3:] = np.maximum(O[sl][..., 3:], im[..., 3:])
    # colour under the clear parts, so no dark rim shows when the game filters the picture
    c = O[..., :3].copy(); w = (O[..., 3] > 8).astype(np.float32); cc = cv2.GaussianBlur(c * w[..., None], (0, 0), 6); ww = cv2.GaussianBlur(w, (0, 0), 6)
    O[..., :3] = np.where(w[..., None] > 0, c, cc / np.maximum(ww, 1e-3)[..., None])
    im = Image.fromarray(O.clip(0, 255).astype(np.uint8), 'RGBA'); F = {}
    for i in range(4):
        x0, y0 = (i % 2) * GW // 2, (i // 2) * GH // 2; t = im.crop((x0, y0, x0 + GW // 2, y0 + GH // 2)); t.save(OUT + 'floor_%d.png' % i)
        F['hg_floor_%d' % i] = dict(name=NAME, image=RES + 'floor_%d.png' % i, pos=[FX0 + x0 / 2, FY0 + y0 / 2], size=[GW / 4, GH / 4], z_line=-100000, floor=True, collision=[])
    return F


def main():
    keep = {'floor_%d' % i for i in range(4)} | set(TEX)
    F = ground()
    for f in glob.glob(OUT + '*.png'):
        if os.path.basename(f)[:-4] not in keep:
            os.remove(f)
            if os.path.exists(f + '.import'): os.remove(f + '.import')
    p = os.path.join(ROOT, 'data/keep_buildings.json'); B = {k: v for k, v in json.load(open(p)).items() if not k.startswith('hg_')}
    out = dict(F); out.update(B); out.update(dict(sorted(E.items(), key=lambda q: q[1]['z_line'])))
    json.dump(out, open(p, 'w'), indent=1)
    p = os.path.join(ROOT, 'data/trees.json'); D = json.load(open(p)); D['trees'] = [t for t in D['trees'] if t.get('zone') != 'garden']
    i = max(t['id'] for t in D['trees']) + 1
    for q, t in enumerate(TREES): D['trees'].append(dict(t, zone='garden', id=i + q))
    json.dump(D, open(p, 'w'))
    json.dump(SPOTS, open(os.path.join(ROOT, 'data/garden_spots.json'), 'w'), indent=1)
    print('entries', len(E) + 4, 'textures', len(TEX) + 4, 'MB %.1f' % (sum(os.path.getsize(f) for f in glob.glob(OUT + '*.png')) / 1e6))


if __name__ == '__main__': main()
