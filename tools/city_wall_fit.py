#!/usr/bin/env python3
"""The measured city wall (the user's City_Wall_Complete, tools/city_src/city_wall_plan.json: world px of the original city
plan) set round the city as it stands in the game, where the plan is opened up round the castle (tools/city_join.py).

Every measured section, tower, gate, merlon, chain link and solid is kept as it is and only moved: the ring is cut at three
of its towers into arcs, each moved with its part of the city (ARCS), and the openings are closed with straight runs built
by the same rules as the measured sections (section()), with towers in between.

    python3 tools/city_wall_fit.py       # writes city_wall/city_wall.json, in the game's world px (castle corner = 0, 0),
                                         # so the CityWall node stays at (0, 0); 'check' compares section() with the original
"""
import json, math, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OX, OY, CASTLE = 5608, 1958, (5120, 1536)                                        # as in tools/city_join.py
C0 = (17000, 12500)                                                              # a point inside, to go round by
CUT = {'NW': (1024, 582), 'E': (2570, 1214), 'SW': (1212, 1953)}                 # towers (plan px) where the ring is cut
MOVE = {'W': (-1680, -500), 'N': (0, -2100), 'S': (0, 0)}
F = .55                                                                          # depth on the ground is drawn at 0.55
T, HI, PAR = 96., 232., 55.                                                      # thickness, face height with parapet, parapet
ang = lambda p: math.atan2(p[1] - C0[1], p[0] - C0[0])


def section(a, b, outer, u0):
    """one wall section; a, b = the ends of its near face's ground line (west to east, or north to south when upright),
    outer = the near face is the outside of the ring; u0 = where its texture starts, texture px"""
    a, b = np.array(a, float), np.array(b, float); d = np.array([b[0] - a[0], (b[1] - a[1]) / F]); ln = float(np.hypot(*d)); d /= ln
    n = np.array([d[1], -d[0] * F]) * T                                          # to the far face
    ang_ = math.degrees(math.atan2(abs(d[1]), abs(d[0]))); steep = ang_ > 60.0
    if n[1] > 0 or (steep and n[0] < 0 and abs(d[0]) < 1e-9): n = -n
    m = (a + b) / 2; pos = np.round(m); A, B = a - pos, b - pos; u1 = u0 + 2 * ln; up = lambda p, h: [round(float(p[0]), 2), round(float(p[1] - h), 2)]
    w = HI - PAR; polys = []; Af, Bf = A + n, B + n
    if not steep: polys.append(dict(tex='wall_rear_crenels', pts=[up(Af, w), up(Bf, w), up(Bf, w + 53), up(Af, w + 53)], uv=[[u0, 108], [u1, 108], [u1, 2], [u0, 2]]))
    polys.append(dict(tex='wall_walk', pts=[up(Af, w), up(Bf, w), up(B, w), up(A, w)], uv=[[u0, 0], [u1, 0], [u1, 192], [u0, 192]]))
    h, v = (w, 110) if steep else (HI, 0)
    polys.append(dict(tex='wall_outer' if outer else 'wall_inner', pts=[up(A, 0), up(B, 0), up(B, h), up(A, h)], uv=[[u0, 464], [u1, 464], [u1, v], [u0, v]]))
    cop = [[up(A, w), up(B, w)], [up(Af, w), up(Bf, w)]] if steep else []
    fade = [up(A, w), up(Af, w), up(Bf, w), up(B, 0), up(A, 0)] if steep else [up(A, HI), up(Af, w + 53), up(Bf, w + 53), up(Bf, w), up(B, 0), up(A, 0)]
    if not steep and n[0] < 0: fade = [up(Af, w + 53), up(Bf, w + 53), up(B, HI), up(B, 0), up(A, 0), up(Af, w)]
    return dict(fade=fade, pos=[int(pos[0]), int(pos[1])], polys=polys, coping=cop, angle_deg=round(ang_, 1), gate=None), n, ln


def load():
    return json.load(open(os.path.join(ROOT, 'tools/city_src/city_wall_plan.json')))


def fit():
    D = load(); cut = {k: ang((x * 10, y * 10)) for k, (x, y) in CUT.items()}
    def arc(p):
        a = ang(p)
        if cut['NW'] < a <= cut['E']: return 'N'
        if cut['E'] < a <= cut['SW']: return 'S'
        return 'W'
    ox, oy = OX + CASTLE[0], OY + CASTLE[1]
    def mv(p, k=None): k = k or arc(p); return [p[0] - ox + MOVE[k][0], p[1] - oy + MOVE[k][1]]
    out = dict(D); cutt = {}; tw = []
    for t in D['towers']:
        c = next((k for k, (x, y) in CUT.items() if math.hypot(t['pos'][0] - x * 10, t['pos'][1] - y * 10) < 12), None)
        if c: cutt[c] = t
        else: tw.append(dict(t, pos=mv(t['pos'])))
    circ = lambda p: dict(circle=[p[0], p[1]], r=66)
    pieces = [dict(p, pos=mv(p['pos'])) for p in D['pieces']]
    mer = [dict(m, pos=mv(m['pos'])) for m in D['merlons']]; chain = [mv(c) for c in D['chain']]; solids = []; tc = list(cutt.values())
    for s in D['solids']:
        if 'circle' in s:
            hit = [t for t in tc if math.hypot(s['circle'][0] - t['pos'][0], s['circle'][1] - t['pos'][1]) < 45]
            if hit: hit[0]['mid'] = [s['circle'][i] - hit[0]['pos'][i] for i in (0, 1)]; continue
            solids.append(dict(s, circle=mv(s['circle'])))
        else:
            k = arc(np.mean(s['poly'], 0)); solids.append(dict(poly=[mv(p, k) for p in s['poly']]))
    new = []; ring = {k: sorted(((ang(t['pos']), mv(t['pos'])) for t in D['towers'] if arc(t['pos']) == k and t not in tc), key=lambda v: (v[0] - cut['SW']) % (2 * math.pi) if k == 'W' else v[0]) for k in 'NSW'}; ins = {}
    for c, (k0, k1) in dict(NW=('W', 'N'), E=('N', 'S'), SW=('W', 'S')).items():
        t = cutt[c]; a, b = np.array(mv(t['pos'], k0), float), np.array(mv(t['pos'], k1), float)
        outer = c == 'SW'                                                        # in the south one sees the wall's outside
        if a[0] > b[0] or (a[0] == b[0] and a[1] > b[1]): a, b = b, a
        n_ = max(1, round(math.hypot(*(b - a)) / 980)); P = [a + (b - a) * i / n_ for i in range(n_ + 1)]
        for i, p in enumerate(P):
            p = [round(float(v)) for v in p]; tw.append(dict(sprite=t['sprite'] if i in (0, n_) else ('tower_open' if i % 2 else 'tower_round'), pos=p)); solids.append(circ([p[0] + t['mid'][0], p[1] + t['mid'][1]]))
        u = 0.
        for p, q in zip(P[:-1], P[1:]):
            mid = np.array(t['mid'], float); p, q = p + mid, q + mid              # the tower's own middle, a little up from its ground line
            pc, n, ln = section(p, q, outer, 0.); gap = np.interp(pc['angle_deg'], (0, 28, 43, 62, 88), (58, 54.5, 50, 43, 36))      # as measured: the walls stop short of the towers
            v = (q - p) / math.hypot(*(q - p)) * gap; f0, f1 = p + v - n / 2, q - v - n / 2; m = max(1, math.ceil(ln * (1 - 2 * gap / math.hypot(*(q - p))) / 128))
            for j in range(m):
                s0, s1 = f0 + (f1 - f0) * j / m, f0 + (f1 - f0) * (j + 1) / m; pc, n, l_ = section(s0, s1, outer, round(u, 1)); u += 2 * l_; pieces.append(pc)
                if pc['angle_deg'] > 60:
                    e = n if c == 'E' else 0 * n; cnt = max(1, round(l_ / 42.4))           # merlons stand on the outside edge
                    for i in range(cnt): q_ = s0 + e + (s1 - s0) * (i + .5) / cnt; mer.append(dict(pos=[round(float(q_[0]) + (-2 if c == 'E' else 2)), round(float(q_[1]) + 2)], lift=186))
            solids.append(dict(poly=[[round(float(v)) for v in w] for w in (f0, f1, f1 + n, f0 + n)]))
        new.append((c, a.tolist(), b.tolist())); ins[c] = [p.tolist() for p in P]
    out.update(towers=tw, pieces=pieces, merlons=mer, chain=chain, solids=solids, gates=[dict(g, pos=mv(g['pos'])) for g in D['gates']])
    out['fitted'] = dict(moved=MOVE, plan_to_world=[-ox, -oy], added_runs=[dict(at=c, a=a, b=b) for c, a, b in new])
    # the ring as a line through its towers, on the city map (tools/city_join.py); gates stand off the line a little
    line = ins['NW'][::1] + [p for _, p in ring['N']] + ins['E'] + [p for _, p in ring['S']] + ins['SW'][::-1] + [p for _, p in ring['W']]
    return out, new, [[p[0] + CASTLE[0], p[1] + CASTLE[1]] for p in line]


def main():
    if 'check' in sys.argv:
        err = []; D = load()
        for p in D['pieces']:
            f = p['polys'][-1]
            if p['gate'] or f['tex'] == 'wall_walk': continue
            a, b = [np.array(f['pts'][i]) + p['pos'] for i in (0, 1)]; q, n, l = section(a, b, f['tex'] == 'wall_outer', f['uv'][0][0])
            if [x['tex'] for x in q['polys']] != [x['tex'] for x in p['polys']]: err.append((99, p['angle_deg'], p['pos'])); continue
            o = np.array(q['pos']) - p['pos']
            err.append((max(np.abs(np.array(x['pts']) + o - np.array(y['pts'])).max() for x, y in zip(q['polys'], p['polys'])), p['angle_deg'], p['pos'], np.abs(np.array(q['polys'][-1]['uv']) - f['uv']).max()))
        def cyc(a, b):
            a, b = np.array(a), np.array(b); return min((np.abs(np.roll(a, k, 0) - b).max() for k in range(len(a))), default=99) if a.shape == b.shape else 99
        bad = 0
        for p in D['pieces']:
            f = p['polys'][-1]
            if p['gate'] or f['tex'] == 'wall_walk': continue
            a, b = [np.array(f['pts'][i]) + p['pos'] for i in (0, 1)]; q = section(a, b, True, 0.)[0]; bad += cyc((np.array(q['fade']) + q['pos'] - p['pos']).tolist(), p['fade']) > .1
        print('fade shapes that differ:', bad)
        e = sorted(err, key=lambda v: -v[0]); print(len(e), 'sections rebuilt; largest differences px:', e[:4], 'median', e[len(e) // 2][0], 'uv', max(v[3] for v in e if len(v) > 3)); return
    out, new, _ = fit(); json.dump(out, open(os.path.join(ROOT, 'city_wall/city_wall.json'), 'w'))
    print('towers', len(out['towers']), 'sections', len(out['pieces']), 'merlons', len(out['merlons']), 'solids', len(out['solids'])); print(new)
    for g in out['gates']: print(g['name'], g['pos'])


if __name__ == '__main__': main()
