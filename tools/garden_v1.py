#!/usr/bin/env python3
"""The Hand's Garden, assembled from the user's separate garden pieces (art/source/keep/garden/*.png, see the
"Hand's Garden - Asset Generation Spec" doc). Pieces are 4x world size, tiles 2x.

L-shaped walled garden north of the north street, between the Service Court and the Tower of the Hand (the
storehouse's old spot): north part x 6340-8500, y 1340-1900 (+ west wing), south part x 6850-8500, y 1900-2540.

  layout()                    -> list of placements (world px), also written to data/garden_layout.json
  python3 tools/garden_v1.py preview <ground.png> <x0> <y0> <out.png>
        renders the garden over a picture of the game ground whose top-left is world (x0, y0), 1 px = 1 world px
"""
import json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'art/source/keep/garden')

# outline (wall ground lines)
NX0, NX1, NY = 6340, 8500, 1390          # north wall
WY = 1900                                # west wing's south wall
SX0, SY = 6850, 2540                     # south part: west side wall x, south wall ground line
GATE_X = 7650                            # garden gate in the south wall, onto the north street
FX, FY = 7650, 1700                      # fountain (ground line) at the cross of the walks
PX, PY = 7650, 2330                      # pond (ground line = bottom of its rim)

WALK = 50                                # gravel walk width (3.3 m)


def layout():
    P = []                               # (kind, piece, x, y, w, h)  sprites: x,y = bottom-centre; flat: rect

    def flat(tile, x0, y0, x1, y1):
        P.append(dict(kind='flat', tile=tile, rect=[x0, y0, x1, y1]))

    def spr(piece, x, y, **k):
        P.append(dict(kind='sprite', piece=piece, x=x, y=y, **k))

    def run_x(piece, x0, x1, y, w=128):  # repeat a left-right tiling piece along a ground line
        x = x0
        while x < x1:
            spr(piece, x + min(w, x1 - x) / 2, y, crop_w=min(w, x1 - x))
            x += w

    def run_y(piece, x, y0, y1, h=128):  # repeat a top-bottom tiling piece down a column
        y = y0
        while y < y1:
            spr(piece, x, y + min(h, y1 - y), crop_h=min(h, y1 - y))
            y += h

    # gravel walks (flat): main east-west walk, north-south walk from the fountain to the gate, round the pond
    my = 1640
    flat('gravel', NX0 + 40, my - WALK // 2, NX1 - 30, my + WALK // 2)
    flat('gravel', GATE_X - WALK // 2, my, GATE_X + WALK // 2, SY + 60)      # through the gate to the north street
    flat('gravel', FX - 95, my - 85, FX + 95, FY + 25)                       # square round the fountain
    P.append(dict(kind='flat', tile='gravel', rect=[PX - 250, PY - 330, PX + 250, PY + 50], shape='oval'))   # oval terrace round the pond
    # beds: (tile, x0, y0, x1, y1), each edged with a clipped box hedge
    beds = [('herb', 6400, 1440, 6800, 1600), ('herb', 6400, 1690, 6800, 1860),
            ('rose', 6920, 1440, 7520, 1600), ('rose', 7780, 1440, 8420, 1600),
            ('rose', 6920, 1690, 7520, 1860), ('rose', 7780, 1690, 8420, 1860),
            ('herb', 6920, 1960, 7340, 2160)]
    for t, x0, y0, x1, y1 in beds:
        flat(t, x0, y0, x1, y1)
    # walls: ivy on the north side, plain elsewhere, piers at corners; side walls run toward the viewer
    run_x('A2-wall-ivy', NX0, NX1, NY)
    run_y('A4-wall-side', NX0 + 12, NY - 20, WY - 30)
    run_x('A1-wall-straight', NX0, SX0, WY)
    run_y('A4-wall-side', SX0 + 12, WY - 20, SY - 30)
    run_y('A4-wall-side', NX1 - 12, NY - 20, SY - 30)
    run_x('A1-wall-straight', SX0, GATE_X - 56, SY)
    run_x('A1-wall-straight', GATE_X + 56, NX1, SY)
    spr('A5-gate', GATE_X, SY + 2)
    for x, y in ((NX0, NY), (NX1, NY), (NX0, WY), (SX0, WY + 2), (SX0, SY), (NX1, SY)):
        spr('A3-wall-pier', x, y + 2)
    # hedges round each bed
    for t, x0, y0, x1, y1 in beds:
        run_x('B1-hedge-straight', x0, x1, y0 + 14)
        run_x('B1-hedge-straight', x0, x1, y1 + 6)
        run_y('B2-hedge-side', x0 + 5, y0 + 6, y1 - 14)
        run_y('B2-hedge-side', x1 - 5, y0 + 6, y1 - 14)
    # fountain, topiary at the corners of its square, pond, orchard, pergola, benches, urns
    spr('D2-fountain', FX, FY)
    for x, y, p in ((FX - 82, my - 60, 'E3-topiary-cone'), (FX + 82, my - 60, 'E3-topiary-cone'),
                    (FX - 82, FY + 22, 'E3-topiary-cone'), (FX + 82, FY + 22, 'E3-topiary-cone')):
        spr(p, x, y)
    for x in range(6520, 8420, 380):                                            # balls along the main walk
        if abs(x - FX) > 160:
            spr('E4-topiary-ball', x, my - 30)
    spr('D1-pond', PX, PY)
    for i, x in enumerate((7960, 8140, 8320)):
        for j, y in enumerate((2080, 2260, 2440)):
            spr('E1-apple-tree' if (i + j) % 2 == 0 else 'E2-pear-tree', x + (j % 2) * 30 - 15, y, sway=1)
    spr('F2-bench', 7130, 2420)
    spr('F1-pergola', 7120, 2470)
    spr('F2-bench', PX - 150, PY + 42)                                       # on the pond terrace, facing the water
    spr('F2-bench', PX + 150, PY + 42)
    for x in (GATE_X - 70, GATE_X + 70):
        spr('F3-urn', x, SY - 40)
    json.dump(P, open(os.path.join(ROOT, 'data/garden_layout.json'), 'w'), indent=0)
    return P


def load(piece):
    return Image.open(os.path.join(SRC, piece + '.png')).convert('RGBA')


def preview(ground_path, x0, y0, out):
    G = Image.open(ground_path).convert('RGBA')
    P = layout()
    tiles = {'gravel': 'C1-gravel', 'rose': 'C2-rose-bed', 'herb': 'C3-herb-bed'}
    cache = {}
    for p in P:
        if p['kind'] != 'flat':
            continue
        t = cache.setdefault(p['tile'], load(tiles[p['tile']]).resize((512, 512), Image.LANCZOS))
        a, b, c, d = p['rect']
        for ty in range((b // 512) * 512, d, 512):
            for tx in range((a // 512) * 512, c, 512):
                cx0, cy0, cx1, cy1 = max(a, tx), max(b, ty), min(c, tx + 512), min(d, ty + 512)
                if cx1 <= cx0 or cy1 <= cy0:
                    continue
                piece = t.crop((cx0 - tx, cy0 - ty, cx1 - tx, cy1 - ty))
                if p.get('shape') == 'oval':
                    from PIL import ImageDraw
                    m = Image.new('L', (c - a, d - b), 0); ImageDraw.Draw(m).ellipse([0, 0, c - a - 1, d - b - 1], fill=255)
                    piece = piece.copy(); piece.putalpha(m.crop((cx0 - a, cy0 - b, cx1 - a, cy1 - b)))
                G.alpha_composite(piece, (cx0 - x0, cy0 - y0))
    sprites = sorted([p for p in P if p['kind'] == 'sprite'], key=lambda p: p['y'])
    for p in sprites:
        im = cache.get(p['piece'])
        if im is None:
            src = load(p['piece'])
            im = cache[p['piece']] = src.resize((src.width // 4, src.height // 4), Image.LANCZOS)
        if 'crop_w' in p:
            im = im.crop((0, 0, int(p['crop_w']), im.height))
        if 'crop_h' in p:
            im = im.crop((0, im.height - int(p['crop_h']), im.width, im.height))
        G.alpha_composite(im, (int(p['x'] - im.width / 2) - x0, int(p['y'] - im.height) - y0))
    G.convert('RGB').save(out)
    print('garden pieces', len(sprites), 'flat areas', len(P) - len(sprites))


if __name__ == '__main__':
    if sys.argv[1:2] == ['preview']:
        preview(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        print(len(layout()), 'placements')
