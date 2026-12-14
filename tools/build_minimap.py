#!/usr/bin/env python3
"""Minimap (art/game/minimap.png, world / 8): the whole map as the game draws it - ground chunks, the
buildings' ground details (approach paths), wall and building shadows, every building from data/keep_buildings.json
(painted in z_line order), drawn after the ring wall, since every building stands in front of its inner face.
Run after any building is added or moved:  python3 tools/build_minimap.py
"""
import json, os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(ROOT, 'data/layout.json')))
B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
WW, WH = L['world']
F = 4                                    # work at world / 4, save at world / 8
mm = Image.new('RGBA', (WW // F, WH // F), (0, 0, 0, 255))


def res(p):
    return os.path.join(ROOT, p.replace('res://', ''))


def put(path, x, y, size=None):
    im = Image.open(path).convert('RGBA')
    w, h = size if size else im.size
    im = im.resize((max(1, round(w / F)), max(1, round(h / F))), Image.LANCZOS)
    mm.alpha_composite(im, (round(x / F), round(y / F)))


for x, y in L['ground_chunks']:
    put(os.path.join(ROOT, f'art/game/ground/g_{x}_{y}.webp'), x, y)
for b in B.values():
    if 'approach' in b:
        put(res(b['approach']['image']), *b['approach']['pos'])
for c in L['chunks']:
    p = os.path.join(ROOT, 'art/game/walls/shadow_%d_%d.png' % (c['x'], c['y']))
    if c.get('shadow') and os.path.exists(p):
        put(p, c['x'], c['y'])
for b in B.values():
    if 'shadow' in b:
        put(res(b['shadow']['image']), *b['shadow']['pos'])
for c in L['chunks']:
    if c.get('wall'):
        put(os.path.join(ROOT, 'art/game/walls/wall_%d_%d.png' % (c['x'], c['y'])), c['x'], c['y'])
# buildings after the wall: every building stands inside the ring, in front of the wall's inner face (as the game sorts them)
# trees (data/trees.json, summer) are painted among them by their trunk line
items = [(b['z_line'], 'b', b) for b in B.values()]
TP = os.path.join(ROOT, 'data/trees.json')
T = json.load(open(TP)) if os.path.exists(TP) else {'trees': [], 'sprites': {}}
for t in T['trees']:
    items.append((t['y'], 't', t))
tree_img = {}
for z, kind, o in sorted(items, key=lambda i: i[0]):
    if kind == 'b':
        put(res(o['image']), o['pos'][0], o['pos'][1], tuple(o['size']))
        continue
    nm = o['name']
    if nm not in tree_img:
        im = Image.open(res(T['sprites'][nm]['branches'])).convert('RGBA')
        im.alpha_composite(Image.open(res(T['sprites'][nm]['crown_image'])).convert('RGBA'))
        tree_img[nm] = im
    im = tree_img[nm].transpose(Image.FLIP_LEFT_RIGHT) if o['flip'] else tree_img[nm]
    sc = o['scale'] * 0.5
    w, h = im.size
    im = im.resize((max(1, round(w * sc / F)), max(1, round(h * sc / F))), Image.LANCZOS)
    mm.alpha_composite(im, (round((o['x'] - w * sc / 2) / F), round((o['y'] - T['sprites'][nm]['base'] * sc) / F)))

out = mm.convert('RGB').resize((WW // 8, WH // 8), Image.LANCZOS)
out.save(os.path.join(ROOT, 'art/game/minimap.png'))
mm.convert('RGB').save('/tmp/minimap_x4.png')
print('minimap', out.size, len(B), 'buildings', len(T['trees']), 'trees')
