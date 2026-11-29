"""Hand-drawn pixel props for tools/exterior_kit.py scenes: trees, bushes, flower boxes, banners, lanterns, ivy,
barrels, crates, carts, wood piles, hay, flags. Each prop is placed at a world point (x, y, z) and drawn in screen
space after the building is rendered (so the kit's outline/grade pass finishes them too).

    S.post.append(prop(tree, x, y))          # base of the trunk at ground point x, y
"""
import numpy as np
from PIL import Image, ImageDraw

OL = (40, 26, 22, 255)


def prop(fn, x, y, z=0, **kw):
    def draw(img, S):
        sx, sy = S.screen(x, y, z)
        fn(ImageDraw.Draw(img), img, sx, sy, **kw)
        return img
    return draw


def _rng(*a):
    return np.random.default_rng(abs(hash(a)) % (2 ** 32))


def _blob(d, cx, cy, r, base, rng, n=14, dark=0.72, light=1.22):
    """A clump of leaves: dark base disc, mid clusters, lit clusters to the upper-left, a few highlight dots."""
    d.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=OL)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tuple(int(c * dark) for c in base) + (255,))
    for _ in range(n):
        a = rng.uniform(0, 2 * np.pi); rr = rng.uniform(0, r * 0.65)
        x, y = cx + rr * np.cos(a), cy + rr * np.sin(a)
        k = r * rng.uniform(0.28, 0.42)
        lit = (x - cx) + (y - cy) < 0
        c = tuple(int(min(255, v * (light if lit else 1.0))) for v in base)
        d.ellipse((x - k, y - k, x + k, y + k), fill=c + (255,))
    for _ in range(n // 2):
        a = rng.uniform(np.pi, 1.6 * np.pi); rr = rng.uniform(r * 0.3, r * 0.8)
        x, y = cx + rr * np.cos(a), cy + rr * np.sin(a)
        d.point((x, y), fill=tuple(min(255, int(v * 1.45)) for v in base) + (255,))


def tree(d, img, x, y, h=70, r=30, kind='oak', seed=1):
    rng = _rng('tree', x, y, seed)
    # ground shadow
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((x - r + 6, y - 6, x + r + 14, y + 8), fill=(20, 30, 10, 90))
    img.alpha_composite(sh)
    d.rectangle((x - 4, y - h * 0.55, x + 4, y), fill=OL)
    d.rectangle((x - 3, y - h * 0.55, x + 3, y - 1), fill=(110, 72, 40, 255))
    d.line((x - 1, y - h * 0.55, x - 1, y - 2), fill=(150, 104, 62, 255))
    d.line((x - 3, y - 2, x - 7, y + 1), fill=(110, 72, 40, 255), width=2)
    d.line((x + 3, y - 2, x + 7, y + 1), fill=(110, 72, 40, 255), width=2)
    base = (70, 128, 52) if kind == 'oak' else (54, 110, 70)
    cy = y - h * 0.55 - r * 0.6
    for (dx, dy, k) in ((-r * 0.5, 4, 0.7), (r * 0.5, 2, 0.72), (0, -r * 0.35, 0.8), (0, 4, 0.9)):
        _blob(d, x + dx, cy + dy, r * k, base, rng)
    if kind == 'blossom':
        for _ in range(30):
            a = rng.uniform(0, 2 * np.pi); rr = rng.uniform(0, r * 0.9)
            d.point((x + rr * np.cos(a), cy + rr * np.sin(a) * 0.8), fill=(250, 200, 220, 255))


def bush(d, img, x, y, r=9, seed=1, flowers=None):
    rng = _rng('bush', x, y, seed)
    _blob(d, x, y - r * 0.8, r, (76, 136, 56), rng, n=8)
    if flowers:
        for _ in range(int(r)):
            a = rng.uniform(0, 2 * np.pi); rr = rng.uniform(0, r * 0.8)
            d.point((x + rr * np.cos(a), y - r * 0.8 + rr * np.sin(a)), fill=flowers + (255,))


def flower_box(d, img, x, y, w=18, seed=1):
    rng = _rng('fb', x, y, seed)
    d.rectangle((x - w / 2 - 1, y - 1, x + w / 2 + 1, y + 6), fill=OL)
    d.rectangle((x - w / 2, y, x + w / 2, y + 5), fill=(130, 82, 42, 255))
    d.line((x - w / 2, y, x + w / 2, y), fill=(170, 116, 64, 255))
    for i in range(int(w // 3)):
        px = x - w / 2 + 2 + i * 3
        d.ellipse((px - 2, y - 5, px + 2, y - 1), fill=(66, 124, 48, 255))
        c = [(220, 70, 80), (250, 220, 90), (240, 240, 240), (200, 110, 200)][int(rng.integers(0, 4))]
        d.point((px, y - 4), fill=c + (255,)); d.point((px + 1, y - 3), fill=c + (255,))


def banner(d, img, x, y, w=14, h=38, c=(46, 80, 170), trim=(232, 176, 40)):
    """Hanging cloth banner (plain, no heraldry): pole, cloth with gold border and chevron, swallow-tail foot."""
    d.rectangle((x - w / 2 - 3, y - 2, x + w / 2 + 3, y + 1), fill=(90, 60, 30, 255), outline=OL)
    pts = [(x - w / 2, y + 1), (x + w / 2, y + 1), (x + w / 2, y + h), (x, y + h - 6), (x - w / 2, y + h)]
    d.polygon(pts, fill=c + (255,), outline=OL)
    d.line((x - w / 2 + 1, y + 2, x - w / 2 + 1, y + h - 2), fill=trim + (255,))
    d.line((x + w / 2 - 1, y + 2, x + w / 2 - 1, y + h - 2), fill=trim + (255,))
    d.line((x - w / 2 + 2, y + h * 0.35, x, y + h * 0.5, x + w / 2 - 2, y + h * 0.35), fill=trim + (255,), width=2)
    d.line((x - w / 2 + 2, y + h * 0.55, x, y + h * 0.7, x + w / 2 - 2, y + h * 0.55), fill=trim + (255,), width=1)
    d.line((x - w / 2 + 2, y + 3, x - w / 2 + 2, y + h - 4), fill=tuple(min(255, v + 40) for v in c) + (255,))


def flag(d, img, x, y, c=(46, 80, 170)):
    d.line((x, y, x, y - 22), fill=(60, 50, 40, 255), width=1)
    d.polygon([(x + 1, y - 22), (x + 15, y - 19), (x + 12, y - 16), (x + 16, y - 13), (x + 1, y - 13)], fill=c + (255,), outline=OL)
    d.line((x + 2, y - 18, x + 11, y - 17), fill=(232, 176, 40, 255))


def lantern(d, img, x, y):
    gl = Image.new('RGBA', img.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse((x - 14, y - 10, x + 14, y + 16), fill=(255, 200, 90, 60))
    img.alpha_composite(gl)
    d.line((x - 5, y - 6, x, y - 6), fill=(50, 50, 56, 255), width=2)
    d.rectangle((x - 3, y - 4, x + 3, y + 5), fill=(255, 214, 120, 255), outline=(40, 40, 46, 255))
    d.line((x, y - 4, x, y + 5), fill=(40, 40, 46, 255))
    d.polygon([(x - 4, y - 4), (x + 4, y - 4), (x, y - 8)], fill=(40, 40, 46, 255))


def ivy(d, img, x, y, w=20, h=40, seed=1):
    rng = _rng('ivy', x, y, seed)
    for _ in range(int(w * h / 10)):
        px = x + rng.uniform(-w / 2, w / 2) * (1 - rng.uniform(0, 0.5) * (rng.random() < 0.5))
        py = y - rng.uniform(0, h) ** 1.0
        if abs(px - x) > (w / 2) * (1 - (y - py) / h * 0.6): continue
        c = (60, 110, 46) if rng.random() < 0.6 else (90, 150, 60)
        d.rectangle((px, py, px + 1, py + 1), fill=c + (255,))


def barrel(d, img, x, y):
    d.ellipse((x - 7, y - 3, x + 7, y + 3), fill=(30, 20, 14, 120))
    d.rectangle((x - 6, y - 16, x + 6, y - 1), fill=(140, 88, 46, 255), outline=OL)
    d.line((x - 6, y - 12, x + 6, y - 12), fill=(60, 60, 66, 255), width=2)
    d.line((x - 6, y - 4, x + 6, y - 4), fill=(60, 60, 66, 255), width=2)
    d.line((x - 3, y - 15, x - 3, y - 2), fill=(176, 120, 70, 255))
    d.ellipse((x - 6, y - 19, x + 6, y - 13), fill=(160, 104, 56, 255), outline=OL)


def crate(d, img, x, y, s=12):
    d.rectangle((x - s / 2, y - s, x + s / 2, y), fill=(176, 128, 74, 255), outline=OL)
    d.line((x - s / 2, y - s, x + s / 2, y), fill=(120, 80, 40, 255))
    d.rectangle((x - s / 2, y - s - 5, x + s / 2, y - s), fill=(196, 150, 92, 255), outline=OL)


def sacks(d, img, x, y):
    for i, (dx, dy) in enumerate(((-6, 0), (5, 0), (0, -6))):
        d.ellipse((x + dx - 6, y + dy - 9, x + dx + 6, y + dy), fill=(200, 176, 128, 255), outline=OL)
        d.line((x + dx - 2, y + dy - 7, x + dx + 2, y + dy - 7), fill=(120, 90, 50, 255))


def woodpile(d, img, x, y, n=4):
    for r_ in range(3):
        for i in range(n - r_):
            cx = x - (n - r_) * 4 + i * 8 + 4; cy = y - 4 - r_ * 6
            d.ellipse((cx - 4, cy - 4, cx + 4, cy + 3), fill=(176, 130, 80, 255), outline=OL)
            d.point((cx, cy), fill=(120, 80, 40, 255))


def cart(d, img, x, y):
    d.rectangle((x - 22, y - 16, x + 18, y - 6), fill=(150, 98, 52, 255), outline=OL)
    d.line((x - 22, y - 12, x + 18, y - 12), fill=(110, 70, 36, 255))
    d.line((x + 18, y - 10, x + 34, y - 4), fill=(110, 70, 36, 255), width=2)
    for wx in (-14, 8):
        d.ellipse((x + wx - 7, y - 12, x + wx + 7, y + 2), fill=(90, 58, 30, 255), outline=OL)
        d.ellipse((x + wx - 2, y - 7, x + wx + 2, y - 3), fill=(60, 60, 66, 255))
    d.rectangle((x - 18, y - 22, x + 12, y - 16), fill=(222, 186, 90, 255), outline=OL)


def hay(d, img, x, y):
    d.rectangle((x - 9, y - 9, x + 9, y), fill=(222, 186, 90, 255), outline=OL)
    for i in range(-7, 8, 3): d.line((x + i, y - 8, x + i, y - 1), fill=(190, 150, 60, 255))
    d.line((x - 9, y - 5, x + 9, y - 5), fill=(150, 104, 50, 255))


def bench(d, img, x, y, w=26):
    d.rectangle((x - w / 2, y - 7, x + w / 2, y - 4), fill=(150, 98, 52, 255), outline=OL)
    d.line((x - w / 2 + 2, y - 4, x - w / 2 + 2, y), fill=OL); d.line((x + w / 2 - 2, y - 4, x + w / 2 - 2, y), fill=OL)


def anvil(d, img, x, y):
    d.rectangle((x - 4, y - 8, x + 4, y), fill=(110, 72, 40, 255), outline=OL)
    d.polygon([(x - 10, y - 12), (x + 8, y - 12), (x + 12, y - 10), (x + 6, y - 8), (x - 8, y - 8)], fill=(70, 70, 78, 255), outline=OL)


def dog(d, img, x, y):
    d.ellipse((x - 7, y - 7, x + 5, y - 1), fill=(150, 104, 64, 255), outline=OL)
    d.ellipse((x + 3, y - 10, x + 10, y - 4), fill=(150, 104, 64, 255), outline=OL)
    d.point((x + 8, y - 8), fill=OL)
    d.line((x - 7, y - 5, x - 11, y - 8), fill=(150, 104, 64, 255), width=2)


def path_stones(d, img, x0, y0, x1, y1, seed=1):
    rng = _rng('ps', x0, y0, seed)
    for _ in range(int(abs(x1 - x0) * abs(y1 - y0) / 40)):
        x = rng.uniform(x0, x1); y = rng.uniform(y0, y1)
        d.ellipse((x - 3, y - 2, x + 3, y + 2), fill=(200, 184, 150, 255), outline=(120, 100, 76, 255))
