import numpy as np


def align_treads(sprite):
    """Repair the vertical join in the Throne Hall exterior (coordinates set on the 1459 px sprite; any width that is a
    scaled copy of it works, e.g. the full-quality one from tools/hires_buildings.py)."""
    f = sprite.shape[1] / 1459
    left, right, top, off = round(729 * f), round(815 * f), round(1466 * f), round(104 * f)
    source = sprite[top:, left+off:right+off].astype(float)
    target = sprite[top:, left:right]
    x = np.arange(left, right)
    mix = np.minimum(np.clip((x-left)/(45*f), 0, 1), np.clip((right-1-x)/(12*f), 0, 1))
    blend = mix[None, :, None]
    target[:] = np.rint(target * (1-blend) + source * blend)
