#!/usr/bin/env python3
"""Check the planting of trees and plants against the rules, and fail loudly if any is broken.

Run after tools/trees_v1.py and tools/plants_v1.py (both need /tmp/g.npz, the paved mask):

    python3 tools/check_flora.py

Checks (the draw order itself needs no check: buildings, trees, plants and Kael are one y-sorted group in the
game, World.gd "Depth", so any two of them are always drawn by their ground lines):
  1. no tree or plant is overlapped by a wall or building standing in front of it (it would look cut);
  2. no tree's picture lies over a building or wall behind it (no tree drawn over a roof or a facade),
     beyond a touch at the very edge;
  3. no tree in front of another covers the other's trunk foot (the trunk must be seen standing on the ground);
  4. every trunk and plant stands on free ground: not on paving, a footprint, or a path.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trees_v1 as TV

ROOT = TV.ROOT
Q = TV.Q


def main():
    M = TV.load_masks()
    S = TV.sprites()
    D = json.load(open(os.path.join(ROOT, 'data/trees.json')))
    T = D['trees']
    bad = []
    occ = M['occ']
    for t in T:
        s = S[t['name']]
        m, x0, y0 = TV.placed_mask(s, t['x'], t['y'], t['flip'], t['scale'])
        ya, xa = max(0, y0), max(0, x0)
        sub = m[ya - y0:, xa - x0:]
        oc = occ[ya:ya + sub.shape[0], xa:xa + sub.shape[1]]
        sub = sub[:oc.shape[0], :oc.shape[1]]
        if (oc[sub] > t['y'] + 6).any():
            bad.append('tree %d %s at %d,%d: a wall or building in front overlaps it' % (t['id'], t['name'], t['x'], t['y']))
        if sub.any() and (oc[sub] > 0).mean() > 0.05:
            bad.append('tree %d %s at %d,%d: %.0f%% of it lies over a building / wall' % (t['id'], t['name'], t['x'], t['y'], 100 * (oc[sub] > 0).mean()))
        cx, cy = int(t['x'] / Q), int(t['y'] / Q)
        if M['bad'][cy, cx]:
            bad.append('tree %d %s at %d,%d: trunk on paving / path / footprint' % (t['id'], t['name'], t['x'], t['y']))
        t['_pm'] = (m, x0, y0)
    for a in T:                                    # a in front of b
        for b in T:
            if a is b or a['y'] < b['y'] or abs(a['x'] - b['x']) > 700 or a['y'] - b['y'] > 900:
                continue
            part = 0.25 if b['zone'] == 'woods' else 0.75
            if TV.covers(dict(pm=a['_pm']), dict(tb=TV.trunk_box(S[b['name']], b['x'], b['y'], b['flip'], b['scale'], part))):
                bad.append('tree %d covers the trunk of tree %d (%d,%d)' % (a['id'], b['id'], b['x'], b['y']))
    pp = os.path.join(ROOT, 'data/plants.json')
    P = json.load(open(pp))['plants'] if os.path.exists(pp) else []     # no plants planted right now
    import plants_v1 as PV
    import cv2
    PS = PV.sprites()
    paved = np.load('/tmp/g.npz')['paved']
    solid = np.zeros((M['h'], M['w']), np.uint8)
    L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
    for sec in L['colliders']['ground']:
        cv2.fillPoly(solid, [np.round(np.array(sec['poly']) / Q).astype(np.int32)], 1)
    for b in M['B'].values():
        for poly in b['collision']:
            cv2.fillPoly(solid, [np.round(np.array(poly) / Q).astype(np.int32)], 1)
    for p in P:
        sp = PS[p['name']]
        m = sp['mask'][:, ::-1] if p['flip'] else sp['mask']
        m = cv2.resize(m.astype(np.uint8), (max(1, int(round(m.shape[1] * p['scale']))), max(1, int(round(m.shape[0] * p['scale'])))), interpolation=cv2.INTER_NEAREST) > 0
        x0, y0 = int(round(p['x'] / Q - sp['ax'] * p['scale'])), int(round(p['y'] / Q - sp['ay'] * p['scale']))
        ya, xa = max(0, y0), max(0, x0)
        sub = m[ya - y0:, xa - x0:]
        oc = occ[ya:ya + sub.shape[0], xa:xa + sub.shape[1]]
        sub = sub[:oc.shape[0], :oc.shape[1]]
        if (oc[sub] > p['y'] + 6).any():
            bad.append('plant %s at %d,%d: a wall or building in front overlaps it' % (p['name'], p['x'], p['y']))
        if paved[int(p['y']), int(p['x'])] or solid[int(p['y'] / Q), int(p['x'] / Q)]:
            bad.append('plant %s at %d,%d: stands on paving or inside a building / wall' % (p['name'], p['x'], p['y']))
    print('trees %d, plants %d' % (len(T), len(P)))
    if bad:
        print('PROBLEMS (%d):' % len(bad))
        for b in bad[:60]:
            print('  ' + b)
        sys.exit(1)
    print('all checks pass')


if __name__ == '__main__':
    main()
