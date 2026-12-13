"""Season preview: recolour a summer crown by brightness and thin it, the way
the game shader will.  season(crown RGBA array, name) -> RGBA array."""
import numpy as np

def hx(s): return [int(s[i:i + 2], 16) for i in (1, 3, 5)]
RAMPS = {
    'summer': ['#16301A', '#234A22', '#2F5A22', '#4C7A2E', '#6E9A3A', '#9DBE55', '#C9DB7A'],
    'spring': ['#1E3A1A', '#2F5826', '#467A30', '#68A03E', '#90C452', '#BCE070', '#E2F2A4'],
    'autumn': ['#2E160C', '#55240F', '#843812', '#B25419', '#D47C22', '#E9A63A', '#F4CF6E'],
    'winter': ['#2E1A10', '#4A2C1A', '#6B4228', '#8A5A34', '#A47544', '#BC9058', '#D2AC74'],
}
# per-species summer/autumn colours (the painted crown is always the plain summer greens)
SPECIES_RAMPS = {
    'silverbark': {'summer': ['#14302E', '#1F4A45', '#2E6560', '#47857A', '#6AA597', '#9CC9B6', '#CFE8D8'],
                   'spring': ['#1A3A34', '#2A5A50', '#3F7D6E', '#5FA08C', '#88C2AA', '#B6DEC8', '#E0F4E6'],
                   'autumn': ['#2E2410', '#4E3C16', '#78601E', '#A2862C', '#C8AA44', '#E2C86A', '#F4E4A0']},
    'weeping_heart': {'summer': ['#0F2A22', '#173F30', '#21573F', '#2F7350', '#4A9466', '#7AB984', '#B4DDA8'],
                      'spring': ['#183A2A', '#24563A', '#34744C', '#4E9662', '#74B87C', '#A6D69C', '#D2EEC4'],
                      'autumn': ['#2A0E12', '#4C1420', '#74202E', '#9E3240', '#C2525A', '#DE8080', '#F0B4AA']},
}
THIN = {'summer': 0.0, 'spring': 0.12, 'autumn': 0.35, 'winter': 0.97}

def lum(c): return 0.3 * c[..., 0] + 0.59 * c[..., 1] + 0.11 * c[..., 2]

def season(crown, name, seed=1, species=None):
    src = np.array([hx(c) for c in RAMPS['summer']], float)
    ramp = SPECIES_RAMPS.get(species, {}).get(name, RAMPS[name])
    dst = np.array([hx(c) for c in ramp], float)
    L = lum(src); a = crown[..., :3].astype(float); l = lum(a)
    t = np.interp(l, L, np.arange(len(L)))
    i0 = np.clip(np.floor(t).astype(int), 0, len(L) - 2); f = (t - i0)[..., None]
    out = crown.copy()
    out[..., :3] = np.clip(dst[i0] * (1 - f) + dst[i0 + 1] * f, 0, 255).astype(np.uint8)
    # thinning: leaf-sized blocks drop out by a fixed noise pattern
    th = THIN[name]
    if th > 0:
        import cv2
        rs = np.random.RandomState(seed); H, W = crown.shape[:2]
        def blobs(cell):
            g = rs.rand(H // cell + 3, W // cell + 3).astype(np.float32)
            return cv2.resize(g, (g.shape[1] * cell, g.shape[0] * cell), interpolation=cv2.INTER_CUBIC)[:H, :W]
        keep = (0.55 * blobs(5) + 0.45 * blobs(22)) >= th
        out[..., 3] = np.where(keep, out[..., 3], 0)
    return out
