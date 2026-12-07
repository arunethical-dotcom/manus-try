#!/usr/bin/env python3
"""Path network inside the walls: every road starts at a gate, a door or the Holdfast's drawbridge.
Writes data/paths.json (polylines in world px with a width) - tools/build_ground.py paints them into the ground with
the supplied mud tiles (ROADS = True) until the user's own path tiles arrive.
    python3 tools/paths_v1.py
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN, LANE, STEP = 110, 80, 64
P = [
    # spine: south gate to the main street, on to the Throne Hall steps
    ('spine', MAIN, [(5608, 5600), (5608, 4310)]),
    ('throne steps', MAIN, [(5340, 4310), (5340, 4232)]),
    # main street, west to east below the great buildings
    ('main street', MAIN, [(1250, 4310), (7960, 4310)]),
    ('service court gate', LANE, [(5796, 1760), (5796, 2000), (6768, 2000), (6768, 2620)]),
    ('great hall door', LANE, [(6700, 4310), (6700, 4205)]),
    ('waiting gallery', LANE, [(4245, 4310), (4245, 4180)]),
    ('stable door', LANE, [(1880, 4310), (1880, 4195)]),
    ('hay barn door', LANE, [(2925, 4310), (2925, 4195)]),
    # barracks: lane along their south front, up to the main street
    ('barracks lane', LANE, [(2450, 4935), (4300, 4935), (4300, 4310)]),
    ('barracks doors', STEP, [(2685, 4935), (2685, 4846)]), ('barracks door c', STEP, [(3112, 4935), (3112, 4846)]),
    ('barracks door e', STEP, [(3540, 4935), (3540, 4846)]),
    # lower street: gate square east to the Kingsguard and the rookery, west to the alarm bell
    ('lower street', LANE, [(4469, 5230), (9220, 5230)]),
    ('alarm bell door', STEP, [(4469, 5230), (4469, 5145)]),
    ('kingsguard door', LANE, [(8270, 5230), (8270, 4850)]),
    ('rookery porch', LANE, [(9220, 5230), (9220, 4640), (9300, 4640)]),
    # west quarter: Sister's Apartment and the Holdfast drawbridge
    ('sister street', LANE, [(2496, 3295), (2496, 3430), (4110, 3430)]),
    ('sister to main', LANE, [(3300, 3430), (3300, 4310)]),
    ('drawbridge road', LANE, [(3985, 1957), (4110, 1957), (4110, 3430)]),
    # north row: steward, servants' hall, washhouse, storehouse, kitchens
    ('north street', LANE, [(4110, 2620), (8815, 2620)]),
    ('steward door', STEP, [(4497, 2620), (4497, 2490)]),
    ('servants door', STEP, [(5407, 2620), (5407, 2490)]),
    ('washhouse door', STEP, [(6358, 2620), (6358, 2565)]),
    ('kennels', STEP, [(4110, 1957), (4110, 1540), (4680, 1540), (4680, 1492)]),
    # kitchens serving door round the Great Hall to the main street
    ('kitchen serving', LANE, [(6799, 3195), (6799, 3370), (7420, 3370), (7420, 4310)]),
    ('storehouse door', STEP, [(7381, 3370), (7381, 3290)]),        # storehouse, right of the kitchens
    # Court of the Hand: north-south from the Hand's steps to the archive door, cross walk council - spymaster
    ('hand steps', LANE, [(8815, 2620), (8815, 2325)]),
    ('court north-south', LANE, [(8815, 2620), (8815, 3638)]),   # to the archive's iron door (north face)
    ('court cross', LANE, [(8410, 3230), (9210, 3230)]),
    ('council porch', LANE, [(8410, 3230), (8410, 3540), (8350, 3540)]),
]
json.dump([dict(name=n, width=w, points=pts) for n, w, pts in P], open(os.path.join(ROOT, 'data/paths.json'), 'w'), indent=1)
print(len(P), 'paths')
