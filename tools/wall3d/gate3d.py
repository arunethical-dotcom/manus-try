"""Gatehouses for the ring wall, in the same 3D model and renderer as the walls (ring_left.py).

  main (south, where the road comes in): a tall gate block projecting 3 m in front of the wall, a 5 m round-arched
        gateway with a half-raised portcullis, machicolations, arrow slits, a shield above the arch and two corner
        turrets with blue cone roofs.
  back (north): a plain postern - the wall continues across, with a 3.6 m arched passage and portcullis on the
        courtyard side.
Each is rendered on the left of the gate axis and mirrored, like the right half of the wall.

  GATE=main|back python3 gate3d.py
"""
import os, sys, math, numpy as np, cv2
os.environ.setdefault('DOOR', 'pointed'); os.environ.setdefault('TOPDOOR', 'now')
os.environ.setdefault('FIXCANVAS', '1'); os.environ.setdefault('WESTCENTER', '1')
sys.argv = ['x']
NS = {'__name__': 'gate3d'}
exec(open('/home/claude/wallhd/ring_left.py').read(), NS)
g = NS
m_ = g['m_']; HW = g['HW']; PH = g['PH']; PO = g['PO']; PI = g['PI']; HALF = g['HALF']; ML = g['ML']; MG = g['MG']; MH = g['MH']
MX = 5607.5
GATE = os.environ.get('GATE', 'main')
prism = g['prism']; cylinder = g['cylinder']; cone = g['cone']; sphere = g['sphere']; build_door = g['build_door']


def merlon_row(xa, xb, y, w_vec, z):
    pitch = ML + MG; n = int(((xb - xa) - MG) // pitch)
    out = []
    for j in range(n):
        x = (xa + xb) / 2 + (j - (n - 1) / 2) * pitch
        out.append((x, y, z, pitch, np.array([1.0, 0.0]), np.array(w_vec, float)))
    return out


def slab(x0, x1, y, o, z0, z1, depth, mat):
    """a thin box on a face at plan y, sticking out by depth along o (+1 / -1 in y)"""
    prism([(x0, y - o * 0.02 * m_), (x1, y - o * 0.02 * m_), (x1, y + o * depth), (x0, y + o * depth)], z0, z1, mat, mat)


def portcullis(y, o, w, hs, z_low):
    R = w / 2
    def top(x): return hs + math.sqrt(max(R * R - x * x, 0))
    bw = 0.13 * m_
    for xb in np.arange(-R + 0.35 * m_, R - 0.2 * m_, 0.5 * m_):
        slab(MX + xb - bw / 2, MX + xb + bw / 2, y, o, z_low, top(xb) - 0.05 * m_, 0.12 * m_, g['M_IRON'])
        prism([(MX + xb - bw, y), (MX + xb + bw, y), (MX + xb + bw, y + o * 0.12 * m_), (MX + xb - bw, y + o * 0.12 * m_)],
              z_low - 0.35 * m_, z_low, g['M_IRON'], g['M_IRON'])                     # the spikes at the bottom edge
    for zb in np.arange(z_low + 0.3 * m_, hs + R, 0.6 * m_):
        xr = R if zb <= hs else math.sqrt(max(R * R - (zb - hs) ** 2, 0))
        slab(MX - xr + 0.1 * m_, MX + xr - 0.1 * m_, y, o, zb, zb + 0.11 * m_, 0.14 * m_, g['M_IRON'])


def turret(cx, cy, z0, z1):
    r = 2.1 * m_
    for k in range(-6, 7):                                  # corbelling under the turret
        a = math.pi / 2 + k * 0.42
        o = np.array([math.cos(a), math.sin(a)]); tt = np.array([-o[1], o[0]]); b = np.array([cx, cy]) + o * (r - 0.1 * m_)
        prism([b + tt * 0.25 * m_, b - tt * 0.25 * m_, b - tt * 0.25 * m_ + o * 0.35 * m_, b + tt * 0.25 * m_ + o * 0.35 * m_],
              z0 - 1.0 * m_, z0, g['M_COPE'], g['M_COPE'])
    cylinder(cx, cy, r, z0, z1, g['M_TOWER'], g['M_DARK'],
             holes=[(math.pi / 2 - 0.12, math.pi / 2 + 0.12, z0 + 1.0 * m_, z0 + 2.1 * m_)])
    rb = r + 0.5 * m_; zb = z1; za = zb + math.tan(math.radians(58)) * rb
    cone(cx, cy, rb, zb, za, g['M_ROOF'])
    sphere(cx, cy, za + 0.45 * m_, 0.45 * m_, g['M_GOLD'])


def main_gate():
    T = g['TOWERS'][-1]; c = T['c']; r = T['r']
    y0 = c[1] - (HALF + PI) - 0.5 * m_; y1 = c[1] + (HALF + PO) + 3.0 * m_
    x0 = c[0] + 0.55 * r; x1 = 2 * MX - x0
    zt = HW + 5.5 * m_
    prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0, zt, g['M_WALL'], g['M_WALK'])
    # plinth course and string course on the front
    slab(x0, x1, y1, 1, 0, 0.9 * m_, 0.35 * m_, g['M_COPE'])
    slab(x0, x1, y1, 1, HW - 0.4 * m_, HW, 0.3 * m_, g['M_COPE'])
    # machicolations under the front parapet
    for xc in np.arange(x0 + 0.8 * m_, x1 - 0.5 * m_, 1.3 * m_):
        slab(xc - 0.3 * m_, xc + 0.3 * m_, y1, 1, zt - 1.2 * m_, zt, 0.6 * m_, g['M_COPE'])
    prism([(x0, y1 - PO), (x1, y1 - PO), (x1, y1 + 0.6 * m_), (x0, y1 + 0.6 * m_)], zt, zt + PH, g['M_COPE'], g['M_COPE'])
    prism([(x0, y0), (x1, y0), (x1, y0 + PI), (x0, y0 + PI)], zt, zt + PH, g['M_COPE'], g['M_COPE'])
    for xs in (x0, x1 - PO):
        prism([(xs, y0), (xs + PO, y0), (xs + PO, y1), (xs, y1)], zt, zt + PH, g['M_COPE'], g['M_COPE'])
    tx = x0 + 2.3 * m_
    g['MERLONS'] += merlon_row(tx + 2.6 * m_, 2 * MX - tx - 2.6 * m_, y1 - PO / 2 + 0.3 * m_, (0, -PO), zt + PH)
    g['MERLONS'] += merlon_row(x0 + 1.0 * m_, x1 - 1.0 * m_, y0 + PI / 2, (0, PI), zt + PH)
    # the gateway: 5 m round arch, half-raised portcullis
    w = 5.8 * m_
    build_door(np.array([MX, y1]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), 'arch_open', z0=0.0, w=w)
    hs = 1.9 * m_ * w / (1.6 * m_)
    portcullis(y1 + 0.05 * m_, 1, w, hs, 0.68 * hs)
    # shield over the arch, arrow slits either side
    top = hs + w / 2 + 0.45 * m_ + 0.6 * m_
    slab(MX - 1.1 * m_, MX + 1.1 * m_, y1, 1, top, top + 2.6 * m_, 0.25 * m_, g['M_COPE'])
    slab(MX - 0.8 * m_, MX + 0.8 * m_, y1 + 0.25 * m_, 1, top + 0.3 * m_, top + 2.3 * m_, 0.08 * m_, g['M_ROOF'])
    slab(MX - 0.12 * m_, MX + 0.12 * m_, y1 + 0.33 * m_, 1, top + 0.5 * m_, top + 2.1 * m_, 0.06 * m_, g['M_GOLD'])
    slab(MX - 0.6 * m_, MX + 0.6 * m_, y1 + 0.33 * m_, 1, top + 1.45 * m_, top + 1.65 * m_, 0.06 * m_, g['M_GOLD'])
    for dx in (-5.2 * m_, 5.2 * m_):
        slab(MX + dx - 0.12 * m_, MX + dx + 0.12 * m_, y1, 1, 4.0 * m_, 5.6 * m_, 0.06 * m_, g['M_DARK'])
        slab(MX + dx - 0.12 * m_, MX + dx + 0.12 * m_, y1, 1, HW + 1.2 * m_, HW + 2.8 * m_, 0.06 * m_, g['M_DARK'])
    turret(tx, y1 - 0.6 * m_, zt - 0.5 * m_, zt + 3.2 * m_)
    turret(2 * MX - tx, y1 - 0.6 * m_, zt - 0.5 * m_, zt + 3.2 * m_)


def back_gate():
    T = g['TOWERS'][0]; c = T['c']; r = T['r']
    y0 = c[1] - (HALF + PO); y1 = c[1] + (HALF + PI)
    x0 = c[0] + 0.55 * r; x1 = 2 * MX - x0
    prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0, HW, g['M_WALL'], g['M_WALK'])
    prism([(x0, y0), (x1, y0), (x1, y0 + PO), (x0, y0 + PO)], HW, HW + PH, g['M_COPE'], g['M_COPE'])
    prism([(x0, y1 - PI), (x1, y1 - PI), (x1, y1), (x0, y1)], HW, HW + PH, g['M_COPE'], g['M_COPE'])
    g['MERLONS'] += merlon_row(x0 + 0.6 * m_, x1 - 0.6 * m_, y0 + PO / 2, (0, PO), HW + PH)
    g['MERLONS'] += merlon_row(x0 + 0.6 * m_, x1 - 0.6 * m_, y1 - PI / 2, (0, PI), HW + PH)
    slab(x0, x1, y1, 1, 0, 0.7 * m_, 0.3 * m_, g['M_COPE'])
    w = 3.6 * m_
    build_door(np.array([MX, y1]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), 'arch_open', z0=0.0, w=w)
    hs = 1.9 * m_ * w / (1.6 * m_)
    portcullis(y1 + 0.05 * m_, 1, w, hs, 0.68 * hs)
    for dx in (-1, 1):                                       # stone pilasters framing the postern, with a cap
        xc = MX + dx * (w / 2 + 1.4 * m_)
        slab(xc - 0.45 * m_, xc + 0.45 * m_, y1, 1, 0, hs + w / 2 + 1.6 * m_, 0.35 * m_, g['M_COPE'])
    slab(MX - w / 2 - 2.0 * m_, MX + w / 2 + 2.0 * m_, y1, 1, hs + w / 2 + 1.2 * m_, hs + w / 2 + 1.8 * m_, 0.45 * m_, g['M_COPE'])


base_scene = g['scene']
def scene():
    base_scene()
    (main_gate if GATE == 'main' else back_gate)()
g['scene'] = scene

if __name__ == '__main__':
    base_m = list(g['MERLONS'])
    T = g['TOWERS'][-1] if GATE == 'main' else g['TOWERS'][0]; c = T['c']; r = T['r']; SE_ = g['SE']
    if GATE == 'main':
        hx0 = int(2 * (c[0] - 1.6 * r)); hy0 = int(((c[1] - 6 * m_) * SE_ - HW - 22 * m_) * 2); hy1 = int(((c[1] + 9 * m_) * SE_ + 2 * m_) * 2)
    else:
        hx0 = int(2 * (c[0] - 1.6 * r)); hy0 = int(((c[1] - 6 * m_) * SE_ - HW - 26 * m_) * 2); hy1 = int(((c[1] + 7 * m_) * SE_ + 2 * m_) * 2)
    def scene3():
        g['MERLONS'][:] = base_m
        base_scene()
        if os.environ.get('ONLYBASE') != '1': (main_gate if GATE == 'main' else back_gate)()
    g['scene'] = scene3
    hx1 = int(round(2 * MX))                                            # hd column of the gate axis
    MARG = 24
    img, a, px_, py_ = g['render_tile'](hx0 - MARG, hy0 - MARG, hx1 - hx0 + MARG, hy1 - hy0 + 2 * MARG)
    img = img[MARG:-MARG, MARG:]; a = a[MARG:-MARG, MARG:]
    gl = np.where(a > 0, np.round(py_[MARG:-MARG, MARG:] * g['SE']), 0).astype(np.uint16)
    full = np.dstack([img, a])
    both = np.hstack([full, full[:, ::-1]])
    OUTN = '/tmp/gate_%s%s' % (GATE, '_base' if os.environ.get('ONLYBASE') == '1' else '')
    cv2.imwrite(OUTN + '.png', cv2.cvtColor(both, cv2.COLOR_RGBA2BGRA))
    mag = both[..., :3].copy(); mag[both[..., 3] == 0] = (255, 0, 255)
    cv2.imwrite(OUTN + '_mag.png', cv2.cvtColor(mag, cv2.COLOR_RGB2BGR))
    print('gate', GATE, 'window hd', hx0, hy0, hx1, hy1, both.shape)
    cv2.imwrite(OUTN + '_groundline.png', np.hstack([gl, gl[:, ::-1]]))
    np.save(OUTN + '_win.npy', np.array([hx0, hy0, hx1, hy1]))
