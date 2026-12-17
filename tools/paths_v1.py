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
    ('throne steps', MAIN, [(5520, 4310), (5520, 4232)]),          # to the foot of the steps, under the golden door
    # main street, west to east below the great buildings
    ('main street', MAIN, [(1250, 4310), (7960, 4310)]),
    ('service court gate', LANE, [(5796, 1872), (5796, 2000), (6768, 2000), (6768, 2620)]),
    # back gate (north wall): along the lane behind the Service Court, round its west side to the court gate path
    ('back gate lane', LANE, [(5608, 1215), (5608, 1275), (5270, 1275), (5270, 2000), (5796, 2000)]),
    ('great hall door', LANE, [(6977, 4310), (6977, 4207)]),       # the porch steps
    ('waiting gallery', LANE, [(4245, 4310), (4245, 4180)]),
    ('stable door', LANE, [(1880, 4310), (1880, 4195)]),
    ('stable tack door', STEP, [(2329, 4310), (2329, 4199)]), ('stable groom door', STEP, [(2479, 4310), (2479, 4199)]),
    ('hay barn door', LANE, [(2925, 4310), (2925, 4195)]),
    # barracks: lane along their south front, up to the main street
    ('barracks lane', LANE, [(2450, 4935), (4300, 4935), (4300, 4310)]),
    ('barracks doors', STEP, [(2685, 4935), (2685, 4846)]), ('barracks door c', STEP, [(3112, 4935), (3112, 4846)]),
    ('barracks door e', STEP, [(3540, 4935), (3540, 4846)]),
    # lower street: gate square east to the Kingsguard and the rookery, west to the alarm bell
    ('lower street', LANE, [(4469, 5230), (9220, 5230)]),
    ('alarm bell door', STEP, [(4469, 5230), (4469, 5145)]),
    ('kingsguard door', LANE, [(8262, 5230), (8262, 4850)]),
    ('chapel door', STEP, [(6839, 5230), (6839, 5165)]),
    ('rookery porch', LANE, [(9220, 5230), (9220, 4795), (9783, 4795), (9783, 4697)]),   # round the tower to the annex door
    # west quarter: Sister's Apartment and the Holdfast drawbridge
    ('sister street', LANE, [(2425, 3292), (2425, 3430), (4110, 3430)]),
    ('sister to main', LANE, [(3300, 3430), (3300, 4310)]),
    ('drawbridge road', LANE, [(3985, 1957), (4110, 1957), (4110, 3430)]),
    # north row: steward, servants' hall, washhouse, storehouse, kitchens
    ('north street', LANE, [(4110, 2620), (8815, 2620)]),
    ('steward door', STEP, [(4497, 2620), (4497, 2490)]),
    ('servants door', STEP, [(5407, 2620), (5407, 2490)]),
    ('washhouse door', STEP, [(6358, 2620), (6358, 2565)]),
    ('kennels', STEP, [(4110, 1957), (4110, 1540), (4680, 1540), (4680, 1492)]),
    # kitchens serving door round the Great Hall to the main street
    ('kitchen serving', LANE, [(6529, 3197), (6529, 3370), (7420, 3370), (7420, 4310)]),   # from the foot of the kitchen steps
    ('kitchen side door', STEP, [(6704, 3370), (6704, 3188)]), ('bakehouse door', STEP, [(6941, 3370), (6941, 3188)]),
    ('storehouse door', STEP, [(7362, 3370), (7362, 3299)]), ('storehouse east door', STEP, [(7420, 3370), (7585, 3370), (7585, 3299)]),
    # Court of the Hand: north-south from the Hand's steps to the archive door, cross walk council - spymaster
    ('hand steps', LANE, [(8815, 2620), (8815, 2325)]),
    ('court north-south', LANE, [(8815, 2620), (8815, 3300)]),   # to the archive's north gate
    ('court cross', LANE, [(8410, 3230), (9150, 3230), (9150, 3312), (9277, 3312), (9277, 3262)]),   # council alley - spymaster's door
    ('council porch', LANE, [(7420, 3810), (8272, 3810), (8272, 3588)]),   # from the kitchen serving path to the foot of the council stair
]
json.dump([dict(name=n, width=w, points=pts) for n, w, pts in P], open(os.path.join(ROOT, 'data/paths.json'), 'w'), indent=1)
print(len(P), 'paths')
