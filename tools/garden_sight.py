#!/usr/bin/env python3
"""Sight lines in the Hand's Garden: which public spots can see which private ones. Walls and tall hedges (46 / 41 px)
block a man's eyes (Kael is 26 px); flower beds, benches and box edging do not.   python3 tools/garden_sight.py"""
import json, os
import numpy as np, cv2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json'))); X0, Y0, S = 6300, 1400, 1
m = np.zeros((1300, 2600), np.uint8)
for k, b in B.items():
    n = os.path.basename(b['image'])
    if k.startswith('hg_') and n.startswith(('hedge', 'wall', 'pier', 'pavilion_top')) and 'mask' in b:      # (low box edging has no mask)
        for c in b['collision']: cv2.fillPoly(m, [(np.array(c) - [X0, Y0]).astype(np.int32)], 1)
def sees(a, b):
    n = int(max(abs(a[0] - b[0]), abs(a[1] - b[1]))); xs = np.linspace(a[0], b[0], n) - X0; ys = np.linspace(a[1], b[1], n) - Y0
    return not m[ys.astype(int), xs.astype(int)].any()
PUB = dict(gate=(7617, 2520), axis=(7617, 2380), fountain_S=(7617, 2200), fountain_W=(7470, 2120), fountain_E=(7764, 2120), terrace=(7617, 1740), north_street=(7617, 2620))
PRIV = dict(table=(8150, 2430), listening=(8150, 2276), west_seat=(7064, 2188), east_seat=(7212, 2188), weeping_bench=(8150, 1880), letter_drop=(7164, 1816), hands_walk=(8452, 2000), orchard=(6600, 1740), rose_walk=(7100, 2390))
for p, q in PRIV.items(): print('%-14s seen from: %s' % (p, ', '.join(k for k, v in PUB.items() if sees(v, q)) or '-'))
print('control, must be True: gate sees axis', sees(PUB['gate'], PUB['axis']), '| gate sees fountain', sees(PUB['gate'], PUB['fountain_S']), '| west seat sees its own path', sees(PRIV['west_seat'], (7051, 2050)), '| wicket way sees table', sees((8400, 2380), PRIV['table']))
print('west seat sees east seat:', sees(PRIV['west_seat'], PRIV['east_seat']), '| listener sees table:', sees(PRIV['listening'], PRIV['table']), '| terrace sees fountain west/east:', sees(PUB['terrace'], PUB['fountain_W']), sees(PUB['terrace'], PUB['fountain_E']))
court = [(x, y) for x in range(7396, 7842, 8) for y in range(1806, 2500, 8) if not m[y - Y0, x - X0]] + [(x, 2600) for x in range(6880, 8480, 8)]
for p in ('table', 'listening', 'west_seat', 'east_seat', 'weeping_bench', 'letter_drop', 'hands_walk'):
    h = [c for c in court if sees(c, PRIV[p])]; print('%-14s seen from %4.1f %% of the %d court and street spots %s' % (p, 100 * len(h) / len(court), len(court), h[:1]))
