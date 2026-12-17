#!/usr/bin/env python3
"""Full-quality building art. The game is drawn at 960x540 and stretched x2 to the screen, so a sprite stored at its
world size shows only half the detail of the user's source art. This pass re-saves each building's sprite at up to 2x
its world size (capped by the source's own resolution), from the same source the building's tool uses; the world
size, position, collision, z_line and doors in data/keep_buildings.json stay unchanged, and World.gd draws any sprite
whose file is larger than its world size scaled down with mipmaps.

Each high-resolution image is checked: shrunk back to the world size it must match the current sprite (mean
difference < 6 / 255), so a building whose tool does extra work at world scale is left alone and reported.

Run after any building tool (build_keep_buildings.py calls it at the end):
    python3 tools/hires_buildings.py
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'art/game/keep')
K = 'art/source/keep/'
SRC = {
    'holdfast': K + 'holdfast_upright/holdfast_upright_2x_unlit.png',
    'kingsguard_hall': K + 'kingsguard/kingsguard_hall_joined.png',
    'royal_stable': K + 'royal_stable/royal_stable_joined.png',
    'alarm_bell_tower': K + 'alarm_bell_tower/alarm_bell_tower_joined.png',
    'service_court': K + 'service_court/service_court_final.png',
    'storehouse': K + 'storehouse/storehouse_2bay.png',
    'washhouse': K + 'washhouse/washhouse_joined.png',
    'servants_hall': K + 'servants_hall/servants_hall_joined.png',
    'stewards_house': K + 'stewards_house/stewards_house_joined.png',
    'hay_barn': K + 'hay_barn/hay_barn_joined.png',
    'kennels': K + 'kennels/kennels_joined.png',
    'hand_tower': K + 'hand_tower/hand_tower_joined.png',
    'council_chamber': K + 'council_chamber/council_chamber_joined.png',
    'spymasters_house': K + 'spymasters_house/spymasters_house_joined.png',
    'archive_vault': K + 'archive_vault/archive_vault_joined.png',
    'maesters_rookery': K + 'maesters_rookery/maesters_rookery_joined.png',
    'kitchens': K + 'kitchens/kitchens_joined.png',
    'throne_hall': K + 'v7/throne_hall_v4_src.png',
    'waiting_gallery': K + 'v9/waiting_gallery_src.png',
    'chapel': K + 'chapel/chapel_joined.png',
}
MAX = 2.0           # the screen shows the world at x2: more than that adds memory, not detail


def scaled(rgba, w, h):
    a = rgba[..., 3:4].astype(np.float32) / 255
    pm = np.dstack([rgba[..., :3] * a, a * 255]).astype(np.uint8)
    x = np.asarray(Image.fromarray(pm, 'RGBA').resize((w, h), Image.LANCZOS)).astype(np.float32)
    al = x[..., 3:4] / 255
    col = np.where(al > 0.01, x[..., :3] / np.maximum(al, 1e-3), 0)
    return np.dstack([np.clip(col, 0, 255), np.where(x[..., 3] > 120, 255, 0)]).astype(np.uint8)


def run():
    B = json.load(open(os.path.join(ROOT, 'data/keep_buildings.json')))
    done, skipped = [], []
    for k, src_path in SRC.items():
        if k not in B: continue
        b = B[k]; w, h = b['size']
        game = np.array(Image.open(os.path.join(ROOT, b['image'].replace('res://', ''))).convert('RGBA'))
        if game.shape[1] > w:                          # already high resolution
            continue
        src = np.array(Image.open(os.path.join(ROOT, src_path)).convert('RGBA'))
        src[..., 3] = np.where(src[..., 3] > 128, 255, 0)
        f = min(MAX, src.shape[1] / w)
        if f < 1.05:
            skipped.append((k, 'source is no bigger than the world size')); continue
        hi = scaled(src, round(w * f), round(h * f))
        back = scaled(hi, w, h)
        both = (back[..., 3] > 0) & (game[..., 3] > 0)
        diff = np.abs(back[..., :3].astype(int) - game[..., :3].astype(int))[both].mean()
        shape = ((back[..., 3] > 0) != (game[..., 3] > 0)).mean()
        if diff > 6 or shape > 0.01:
            skipped.append((k, f'differs from the game sprite (colour {diff:.1f}, outline {shape:.3f})')); continue
        if k == 'throne_hall':                         # the joined source's stair seam, repaired as at world size
            import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from throne_stairs import align_treads; align_treads(hi); align_treads(back)
        Image.fromarray(hi).save(os.path.join(OUT, os.path.basename(b['image'].replace('res://', ''))))
        done.append((k, round(f, 2)))
    for k, f in done: print('hi-res', k, f'x{f}')
    for k, why in skipped: print('left as is', k, '-', why)


if __name__ == '__main__':
    run()
