#!/usr/bin/env python3
"""Pack every game asset into one tidy folder, each asset split into
    joined/    the finished image(s) the game uses (and the full-resolution joined source where there is one)
    separate/  the pieces it was made from (generated quarters, tile sheets, raw character pack, wall chunks ...)
then zip it into exports/assets/ (one zip per section, each under GitHub's 100 MB file limit).

Pieces deleted from the working tree in the cleanup commit (8c82fe3) are taken from git history (8c82fe3~1).
Run:  python3 tools/pack_assets.py [outdir]
"""
import os, sys, shutil, subprocess, zipfile, glob, io
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'exports/assets/build')
PACK = os.path.join(OUT, 'castle_assets')
HIST = '8c82fe3~1'
ATT = '/mnt/user-data/attachments/e59396bc-cfb6-5546-9a15-3ded7e6db8e8'


def cp(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(os.path.join(ROOT, src), dst)


def hist(path, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    data = subprocess.run(['git', '-C', ROOT, 'show', f'{HIST}:{path}'], capture_output=True, check=True).stdout
    open(dst, 'wb').write(data)


def hist_ls(prefix):
    r = subprocess.run(['git', '-C', ROOT, 'ls-tree', '-r', '--name-only', HIST, '--', prefix], capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l]


def P(*a):
    return os.path.join(PACK, *a)


shutil.rmtree(OUT, ignore_errors=True)

# ---------------------------------------------------------------- buildings
B = 'buildings'
# Holdfast
cp('art/game/keep/holdfast.png', P(B, 'holdfast/joined/holdfast.png'))
cp('art/game/keep/holdfast_shadow.png', P(B, 'holdfast/joined/holdfast_shadow.png'))
cp('art/source/keep/v10/holdfast_v10_src.png', P(B, 'holdfast/joined/holdfast_full_res.png'))
cp('art/source/keep/v10/holdfast_v10_base.png', P(B, 'holdfast/joined/holdfast_full_res_before_courtyard.png'))
for q in ('top-left', 'top-right', 'bottom-left', 'bottom-right'):
    cp(f'art/source/keep/v10/{q}.png', P(B, f'holdfast/separate/{q}.png'))
cp('art/source/keep/v10/courtyard.png', P(B, 'holdfast/separate/courtyard.png'))
# Throne Hall
cp('art/game/keep/throne_hall.png', P(B, 'throne_hall/joined/throne_hall.png'))
cp('art/game/keep/throne_hall_shadow.png', P(B, 'throne_hall/joined/throne_hall_shadow.png'))
cp('art/source/keep/v7/throne_hall_v4_src.png', P(B, 'throne_hall/joined/throne_hall_full_res.png'))
names = {'Top-left ivory throne hall tile-2.png': 'top-left.png', 'Blue and gold throne hall quarter-1.png': 'top-right.png',
         'Restored Ivory-Gold Throne Hall Detail-4.png': 'bottom-left.png',
         'Restored Ivory, Gold, and Blue Throne Hall-3.png': 'bottom-right.png'}
for p in hist_ls('art/source/keep/v7'):
    b = os.path.basename(p)
    if b in names: hist(p, P(B, 'throne_hall/separate', names[b]))
# Waiting gallery
cp('art/game/keep/waiting_gallery.png', P(B, 'waiting_gallery/joined/waiting_gallery.png'))
cp('art/game/keep/waiting_gallery_shadow.png', P(B, 'waiting_gallery/joined/waiting_gallery_shadow.png'))
cp('art/source/keep/v9/waiting_gallery_src.png', P(B, 'waiting_gallery/joined/waiting_gallery_full_res.png'))
k = 1
for p in hist_ls('art/source/keep/v9'):
    if 'waiting_gallery_src' in p: continue
    hist(p, P(B, 'waiting_gallery/separate', f'piece_{k}.png')); k += 1
# Great Hall
cp('art/game/keep/great_hall.webp', P(B, 'great_hall/joined/great_hall.webp'))
Image.open(os.path.join(ROOT, 'art/game/keep/great_hall.webp')).save(P(B, 'great_hall/joined/great_hall.png'))
gz = os.path.join(ATT, '86a0f194-great__hall.zip')
if os.path.exists(gz):
    with zipfile.ZipFile(gz) as z:
        for i, n in enumerate(sorted(z.namelist()), 1):
            d = P(B, 'great_hall/separate', f'piece_{i}.png'); os.makedirs(os.path.dirname(d), exist_ok=True)
            open(d, 'wb').write(z.read(n))
# Sister's apartment, Barracks & Armory (single images, no pieces)
cp('art/game/keep/sisters_apartment.png', P(B, 'sisters_apartment/joined/sisters_apartment.png'))
cp('art/source/keep/sisters_apartment.png', P(B, 'sisters_apartment/joined/sisters_apartment_full_res.png'))
cp('art/game/keep/sisters_approach.png', P(B, 'sisters_apartment/joined/sisters_approach.png'))
cp('art/game/keep/barracks_armory.png', P(B, 'barracks_armory/joined/barracks_armory.png'))

# ---------------------------------------------------------------- interiors
I = 'interiors'
cp('art/game/holdfast/gf_art.png', P(I, 'holdfast_ground_floor/joined/holdfast_ground_floor.png'))
for f in glob.glob(os.path.join(ROOT, 'art/source/holdfast/gf_v1/*.png')):
    b = os.path.basename(f)
    if b == 'interior_gf_joined.png':
        cp(os.path.relpath(f, ROOT), P(I, 'holdfast_ground_floor/joined/holdfast_ground_floor_full_res.png'))
    else:
        cp(os.path.relpath(f, ROOT), P(I, 'holdfast_ground_floor/separate', b.replace(' ', '_')))
for lv, nm in (('Lm1', 'underground'), ('L0', 'ground_floor'), ('L1', 'upper_floor')):
    cp(f'art/game/keep/{lv}.png', P(I, f'throne_hall_prototype/joined/{nm}.png'))
for f in glob.glob(os.path.join(ROOT, 'art/source/keep/gen/*.png')):
    cp(os.path.relpath(f, ROOT), P(I, 'throne_hall_prototype/separate', os.path.basename(f)))

# ---------------------------------------------------------------- characters
for f in glob.glob(os.path.join(ROOT, 'art/game/kael3/*.png')):
    cp(os.path.relpath(f, ROOT), P('characters/kael/joined', os.path.basename(f)))
cp('art/game/kael.png', P('characters/kael/joined/kael_keep_interior.png'))
for p in hist_ls('art/source/kael3'):
    if p.endswith('.png'):
        hist(p, P('characters/kael/separate', os.path.relpath(p, 'art/source/kael3/Swordsman_lvl3')))

# ---------------------------------------------------------------- effects & overlays
for f in glob.glob(os.path.join(ROOT, 'art/game/keep/fx_*.png')):
    cp(os.path.relpath(f, ROOT), P('effects', os.path.basename(f)))
for f in glob.glob(os.path.join(ROOT, 'art/game/keep/ov_*.png')):
    cp(os.path.relpath(f, ROOT), P('effects/overlays', os.path.basename(f)))

# ---------------------------------------------------------------- walls
cp('art/source/walls/ring_world_v2.png', P('walls/joined/ring_wall_full.png'))
for f in glob.glob(os.path.join(ROOT, 'art/game/walls/*.png')):
    kind = os.path.basename(f).split('_')[0]               # wall / shadow / depth
    cp(os.path.relpath(f, ROOT), P('walls/joined/chunks_512px', kind, os.path.basename(f)))
for f in glob.glob(os.path.join(ROOT, 'art/source/walls/chunks_orig/*')):
    cp(os.path.relpath(f, ROOT), P('walls/separate/original_chunks', os.path.basename(f)))
cp('art/source/walls/barrier_reference.png', P('walls/separate/barrier_reference.png'))

# ---------------------------------------------------------------- ground
cp('art/game/minimap.png', P('ground/joined/minimap.png'))
for f in glob.glob(os.path.join(ROOT, 'art/game/ground/*.webp')):
    cp(os.path.relpath(f, ROOT), P('ground/joined/chunks_1024px', os.path.basename(f)))
for f in glob.glob(os.path.join(ROOT, 'art/source/ground/*.png')):
    cp(os.path.relpath(f, ROOT), P('ground/separate', os.path.basename(f)))
cp('art/source/floor_tile.png', P('ground/separate/floor_tile.png'))
cp('art/game/floor_atlas.png', P('ground/separate/floor_atlas.png'))

README = """# Castle assets

Every image the game uses, sorted by what it is. Inside each asset:

- `joined/`   - the finished image the game shows (same file as in `art/game/`), plus the full-resolution
                joined original where there is one (`*_full_res.png`) and its baked shadow (`*_shadow.png`).
- `separate/` - the pieces it was made from: generated quarters (top-left, top-right, bottom-left,
                bottom-right), extra pieces (e.g. the Holdfast courtyard), tile sheets, raw character parts,
                original wall chunks.

| Folder | What |
|---|---|
| buildings/holdfast | The Holdfast exterior (v10). separate: the 4 seamless quarters + courtyard piece |
| buildings/throne_hall | Throne Hall. separate: its 4 quarters |
| buildings/waiting_gallery | Waiting gallery. separate: its 3 pieces |
| buildings/great_hall | Great Hall. separate: its 4 pieces |
| buildings/sisters_apartment | Sister's apartment + approach path (single image, no pieces) |
| buildings/barracks_armory | Barracks & Armory (single image, no pieces) |
| interiors/holdfast_ground_floor | Painted Holdfast ground floor. separate: its 4 quarters |
| interiors/throne_hall_prototype | Throne Hall interior prototype levels. separate: generated tile/prop sheets |
| characters/kael | Kael's animation sheets (64x64 frames, rows down/left/right/up). separate: raw craftpix parts |
| effects | Fire, smoke, scorch animations; overlays/ = bridge, portcullis, locked door |
| walls | Ring wall: full image + 512 px game chunks (wall / shadow / depth). separate: original chunks |
| ground | Ground: 1024 px game chunks + minimap. separate: grass/mud tile sheets, road plan, floor tile |

Scale: 1 tile = 16 px, Kael is 26 px tall.
"""
open(P('README.md'), 'w').write(README)

# ---------------------------------------------------------------- zip (one per section, each < 95 MB)
ZIPDIR = os.path.join(ROOT, 'exports/assets')
os.makedirs(ZIPDIR, exist_ok=True)
for old in glob.glob(os.path.join(ZIPDIR, '*.zip')): os.remove(old)
def zip_dir(name, rel):
    zp = os.path.join(ZIPDIR, f'castle_assets_{name}.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(P('README.md'), 'castle_assets/README.md')
        for dp, _, fs in os.walk(P(rel)):
            for f in sorted(fs):
                full = os.path.join(dp, f)
                z.write(full, os.path.join('castle_assets', os.path.relpath(full, PACK)))
    print(f'{os.path.getsize(zp) / 1e6:7.1f} MB  {os.path.relpath(zp, ROOT)}')


def size(rel):
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(P(rel)) for f in fs)


for sec in sorted(d for d in os.listdir(PACK) if os.path.isdir(P(d))):
    if size(sec) < 85e6:
        zip_dir(sec, sec)
    else:                                   # too big for one GitHub file: one zip per asset inside it
        for sub in sorted(os.listdir(P(sec))):
            zip_dir(f'{sec}_{sub}', os.path.join(sec, sub))
