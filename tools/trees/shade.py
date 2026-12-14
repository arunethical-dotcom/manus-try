"""Ground shade under each tree, made from its own crown.

No sun: the shade lies straight under the crown. The crown's outline is laid flat on the ground (3/4 view,
so a round crown becomes an oval about 0.6 as deep as it is wide), softened, darkest near the trunk, with a
few small dapples of light. The result is a multiply texture: white = no change, dark green = shade.

    python3 tools/trees/shade.py        ->  art/game/trees/<name>_shade.png  (half the sprite resolution)
"""
import json, os
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DEPTH = 0.6                                  # ground depth of the pool / its width
CORE = np.array([0.40, 0.55, 0.47])          # multiply colour at the darkest point (grass -> deep green)
EDGE = np.array([0.66, 0.78, 0.70])          # just inside the outline


def noise(h, w, cell, seed):
    r = np.random.default_rng(seed)
    g = r.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((w + 3 * cell, h + 3 * cell), Image.BICUBIC)
    return np.asarray(im, np.float32)[:h, :w] / 255.0


def make(name, S, seed):
    crown = Image.open(os.path.join(ROOT, S['crown_image'][6:])).split()[-1]
    x0, y0, x1, y1 = S['crown']
    a = crown.crop((x0, y0, x1, y1))
    w = max(8, (x1 - x0) // 2)
    h = max(6, int(w * DEPTH))
    pad = max(6, w // 10)
    m = Image.new('L', (w + 2 * pad, h + 2 * pad), 0)
    m.paste(a.resize((w, h), Image.LANCZOS), (pad, pad))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(max(2.0, w / 55)))
    A = np.asarray(m, np.float32) / 255.0
    H, Wd = A.shape
    # darkest near the trunk (centre of the pool), lighter towards the outline
    yy, xx = np.mgrid[0:H, 0:Wd].astype(np.float32)
    d = np.sqrt(((xx - Wd / 2) / (Wd / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    core = np.clip(1.0 - d, 0.0, 1.0) ** 0.8
    # dapples: small light holes where sunlight gets through the leaves, only in the outer part
    n = noise(H, Wd, max(3, w // 22), seed) * 0.6 + noise(H, Wd, max(2, w // 50), seed + 7) * 0.4
    holes = np.clip((n - 0.70) / 0.08, 0.0, 1.0) * np.clip(d * 1.6 - 0.35, 0.0, 1.0) * 0.75
    k = np.clip(A, 0.0, 1.0) * (1.0 - holes)
    col = EDGE[None, None, :] + (CORE - EDGE)[None, None, :] * core[..., None]
    out = 1.0 - k[..., None] * (1.0 - col)
    rgb = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    rgb = np.asarray(Image.fromarray(rgb).filter(ImageFilter.GaussianBlur(1.2)))      # soft dapple edges
    im = Image.fromarray(np.dstack([rgb, np.full((H, Wd), 255, np.uint8)]), 'RGBA')
    p = os.path.join(ROOT, 'art/game/trees', name + '_shade.png')
    im.save(p)
    return p, im.size


if __name__ == '__main__':
    D = json.load(open(os.path.join(ROOT, 'data/trees.json')))
    for i, (nm, S) in enumerate(sorted(D['sprites'].items())):
        print(*make(nm, S, 11 + i))
