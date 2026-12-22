#!/usr/bin/env python3
"""Hand-measured ground boundaries for the keep's buildings (data/keep_buildings.json: collision, z_line, mask, parts).

Each building blocks only the ground it stands on: straight walls, round tower bases, buttresses, porch posts and
stair cheeks are solid; steps, door recesses and the drawbridge stay open. All numbers are world px measured on the
picture, from its top-left corner. z = depth line: Kael with his feet north of it is drawn behind the building.
mask = the picture's outline on a CELL px grid (rows of 0/1): World.gd fades a building while it hides Kael behind it.
parts = a piece of the picture with its own depth line (the Throne Hall's front stands 600 px south of its wings).

  python3 tools/keep_collision.py           write data/keep_buildings.json (safe to re-run)
  python3 tools/keep_collision.py --check   only report picture pixels south of z that are neither solid nor open ground
"""
import json, math, os, sys
import numpy as np
from PIL import Image
from shapely.geometry import Polygon, MultiPolygon, box
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL = 16


def R(x0, y0, x1, y1): return box(x0, y0, x1, y1)
def P(*pts): return Polygon(pts)
def M(p, cx): return Polygon([(2 * cx - x, y) for x, y in p.exterior.coords])      # mirrored about x = cx
def E(cx, cy, rx, front, back=None, n=28):                                        # round base: front / back half-depths
    back = front if back is None else back
    a = [2 * math.pi * i / n for i in range(n)]
    return Polygon([(cx + rx * math.cos(t), cy + (front if math.sin(t) > 0 else back) * math.sin(t)) for t in a])


# name: (z, [solid shapes], [open ground cut out of them: steps, door recesses, flat paving])
S = {
 'barracks_armory': (446, [R(40, 340, 1402, 461), R(18, 352, 88, 467), R(1360, 352, 1424, 467), R(522, 440, 590, 468), R(855, 440, 922, 468),
        R(177, 430, 228, 467), R(367, 430, 410, 467), R(629, 430, 664, 467), R(784, 430, 819, 467), R(1065, 430, 1106, 467), R(1197, 430, 1239, 467)],
       [R(230, 450, 365, 480), R(684, 450, 764, 480), R(1112, 450, 1192, 480)]),
 'royal_stable': (460, [R(12, 352, 1430, 467)], []),
 'alarm_bell_tower': (392, [P((12, 322), (120, 322), (130, 384), (130, 401), (1, 401), (1, 384))], []),
 'storehouse': (394, [R(14, 268, 592, 360), R(6, 300, 598, 402)], []),
 'washhouse': (466, [R(34, 350, 690, 476), R(468, 470, 674, 499)], [R(306, 470, 416, 500)]),
 'servants_hall': (356, [R(22, 252, 1110, 370)], [R(518, 360, 618, 377)]),
 'stewards_house': (594, [R(30, 480, 634, 614), R(620, 540, 664, 609)], [R(290, 600, 374, 618)]),
 'hay_barn': (324, [R(17, 212, 533, 342)], [R(180, 329, 368, 344)]),
 'kennels': (222, [R(4, 150, 516, 236)], []),
 'hand_tower': (936, [E(256, 940, 254, 110, 155), P((2, 940), (0, 988), (24, 1020), (48, 1053), (72, 1066), (96, 1074), (140, 1083), (366, 1080), (408, 1069), (456, 1049), (480, 1040), (504, 1005), (512, 988), (510, 940)), R(410, 900, 480, 1048), P((143, 1000), (186, 1000), (175, 1138), (133, 1138)),
        P((306, 1000), (347, 1000), (358, 1138), (322, 1138))], [P((186, 1034), (306, 1034), (321, 1139), (363, 1139), (363, 1177), (127, 1177), (127, 1139), (175, 1139))]),
 'kingsguard_hall': (872, [E(237, 922, 209, 119), E(391, 985, 71, 42), R(322, 860, 461, 986), P((128, 955), (178, 955), (166, 1031), (128, 1021)), P((288, 955), (336, 940), (336, 1024), (304, 1031))],
       [P((177, 969), (289, 969), (308, 1052), (285, 1172), (184, 1172), (158, 1052))]),
 'council_chamber': (686, [R(10, 552, 386, 882), E(50, 872, 46, 26), E(343, 872, 46, 26), R(380, 600, 430, 713), R(428, 650, 543, 713)], [R(430, 692, 467, 714)]),
 'spymasters_house': (672, [R(22, 552, 674, 688), R(125, 600, 588, 697), R(126, 660, 220, 706)], [R(42, 680, 94, 700)]),
 'archive_vault': (600, [R(12, 430, 942, 560), R(1, 540, 953, 612), R(15, 560, 145, 638), R(810, 560, 940, 638), R(100, 560, 860, 625)], []),
 'maesters_rookery': (1106, [E(337, 1110, 177, 61, 117), R(50, 1020, 200, 1127), R(470, 1020, 590, 1131), R(588, 1106, 635, 1133)], [R(498, 1112, 552, 1132)]),
 'kitchens': (464, [R(36, 340, 680, 522), R(4, 380, 60, 476), P((670, 420), (712, 420), (733, 440), (733, 466), (715, 477), (670, 477)), R(62, 470, 86, 534), R(154, 470, 176, 534)],
       [R(86, 470, 154, 535)]),
 'throne_hall': (845, [R(2, 780, 420, 871), R(405, 700, 600, 871), R(490, 560, 1325, 1461), R(1215, 700, 1421, 867), R(1400, 740, 1458, 852),
        R(475, 860, 600, 1100), R(1215, 860, 1336, 1100), E(540, 1530, 98, 62), E(1277, 1530, 98, 62), R(388, 1452, 465, 1553), R(1352, 1452, 1428, 1553)]
       + [q for p in (R(590, 1440, 684, 1576), P((555, 1520), (640, 1520), (614, 1606), (555, 1606)), P((518, 1545), (614, 1545), (614, 1606), (600, 1606), (582, 1642), (566, 1662), (566, 1688), (518, 1688)))
          for q in (p, M(p, 909))], []),
 'waiting_gallery': (380, [R(4, 245, 1438, 379), R(5, 300, 40, 429), R(1343, 300, 1431, 429), R(1184, 370, 1294, 398)] + [R(x - 19, 370, x + 19, 414) for x in (58, 204, 361, 516, 672, 828, 987, 1144, 1322)], []),
 'sisters_apartment': (742, [R(60, 632, 1030, 776), E(80, 745, 71, 40), E(1015, 745, 71, 40), P((10, 752), (150, 752), (142, 778), (110, 785), (40, 785), (14, 778)), P((945, 752), (1085, 752), (1080, 778), (1050, 785), (985, 785), (950, 778)),
        R(364, 740, 392, 778), R(560, 740, 584, 778), R(750, 740, 776, 778), R(390, 740, 418, 793), R(530, 740, 563, 793)], [R(418, 768, 530, 809)]),
 'great_hall': (646, [R(60, 400, 1070, 681), R(1, 470, 1098, 652), R(20, 640, 1096, 681)] + [R(a, 640, b, 694) for a, b in ((32, 82), (202, 252), (370, 420), (540, 590), (700, 752), (1034, 1086))]
       + [R(738, 640, 802, 717), R(892, 640, 952, 717)], [R(802, 662, 892, 722)]),
 'chapel': (640, [R(85, 480, 548, 905), R(77, 600, 556, 890), R(523, 545, 657, 659), R(57, 884, 577, 995), R(200, 860, 248, 1007), R(388, 860, 437, 1007)], [R(248, 954, 388, 1051)]),
 # the moat square, its corners rounded; the drawbridge deck is open up to the gatehouse
 'holdfast': (455, [R(2, 452, 1555, 1896).buffer(-40).buffer(40), P((1550, 1056), (1597, 1056), (1597, 1150), (1580, 1150), (1550, 1112))], [P((1372, 1008), (1602, 1008), (1602, 1056), (1440, 1056), (1405, 1038), (1372, 1030))]),
 # the service court's sheds and well
 'sc_firewood_store': (146, [R(6, 92, 309, 157)], []),
 'sc_cart_shed': (150, [R(8, 92, 309, 171)], []),
 'sc_thatched_barn': (206, [R(9, 126, 309, 220)], []),
 'sc_stall_shed': (146, [R(4, 92, 314, 161)], []),
 'sc_well': (164, [R(3, 158, 124, 209)], []),
}
PARTS = {'throne_hall': [{'rect': [380, 871, 1079, 828], 'z': 1455}]}


def local(name):
    z, solid, opened = S[name]
    g = unary_union(solid)
    if opened: g = g.difference(unary_union(opened))
    g = g.buffer(0).simplify(.4)
    return [p for p in (g.geoms if isinstance(g, MultiPolygon) else [g]) if p.area > 12]


def alpha(b):
    im = Image.open(os.path.join(ROOT, b['image'][6:])).convert('RGBA').getchannel('A')
    return np.asarray(im.resize((round(b['size'][0]), round(b['size'][1])), Image.BOX)) > 110


def main():
    from PIL import ImageDraw
    path = os.path.join(ROOT, 'data/keep_buildings.json'); B = json.load(open(path))
    for k, (z, solid, opened) in S.items():
        b = B[k]; ps = local(k); x0, y0 = b['pos']; a = alpha(b); h, w = a.shape
        assert all(not p.interiors for p in ps), k
        m = Image.new('L', (w, h)); d = ImageDraw.Draw(m)
        for p in ps + opened: d.polygon(list(p.exterior.coords), fill=1)
        left = a & (np.asarray(m) == 0); left[:z + 6] = False
        for q in PARTS.get(k, []): r = q['rect']; left[r[1]:q['z'], r[0]:r[0] + r[2]] = False
        ys, xs = np.nonzero(left)
        print(f'{k:20s} polys {len(ps)}  points {sum(len(p.exterior.coords) - 1 for p in ps):3d}  loose px {len(ys):5d}', (xs.min(), ys.min(), xs.max(), ys.max()) if len(ys) else '')
        b.pop('collision_base', None)
        b['collision'] = [[[round(x0 + x, 1), round(y0 + y, 1)] for x, y in list(p.exterior.coords)[:-1]] for p in ps]
        b['z_line'] = y0 + z
        g = np.zeros((-(-h // CELL) * CELL, -(-w // CELL) * CELL)); g[:h, :w] = a
        g = g.reshape(g.shape[0] // CELL, CELL, -1, CELL).mean((1, 3)) > .5
        b['mask'] = [''.join('01'[int(v)] for v in row) for row in g]; b['mask_cell'] = CELL
        if k in PARTS: b['parts'] = [{'rect': q['rect'], 'z_line': y0 + q['z']} for q in PARTS[k]]
    B['throne_hall']['door'] = [B['throne_hall']['pos'][0] + 907, B['throne_hall']['pos'][1] + 1470]     # in front of the golden doors
    B['holdfast']['enter'] = [B['holdfast']['pos'][0] + 1400, B['holdfast']['pos'][1] + 1028]            # on the drawbridge, at the gatehouse
    if '--check' not in sys.argv:
        s = json.dumps(B, indent=1) if INDENT else json.dumps(B)
        open(path, 'w').write(s)


INDENT = open(os.path.join(ROOT, 'data/keep_buildings.json')).read(3).startswith('{\n')
if __name__ == '__main__': main()
