"""Fantasy tree species for Keep Layout (HD px).  Run: python3 species.py OUTDIR [name ...]"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from fantasy_tree import build2

COMMON = dict(levels=99, step=9.0, infl=80.0, kill=16.0, jitter=0.12, tip_r=1.0, roots=6, root_len=(2.0, 3.0))
SPECIES = {
    # Elder oak: massive twisting trunk, buttress roots with moss, wide cloud crown
    'elder_oak': dict(seed=[11, 23, 37], P=dict(COMMON,
        trunk_len=150, trunk_r=31, s_curve=0.45, crown=(175, 120, 115), crown_drop=0.7, crown_floor=-0.5,
        attract=650, up=0.05, roots=7, root_len=(2.2, 3.2), moss=1.0, bark='brown',
        lobes=12, clump_r=48, lobe_flat=0.72, crown_scale=1.08, lobe_reach=1.75, leaf_spacing=4.6, leaf_size=(10.0, 7.0))),
    # Silverbark: tall pale trunk, upswept limbs, narrow crown in stacked lobes
    'silverbark': dict(seed=[5, 19, 41], P=dict(COMMON,
        trunk_len=190, trunk_r=17, s_curve=0.25, crown=(95, 75, 140), crown_drop=0.8, crown_floor=-0.6,
        attract=550, up=0.25, roots=5, root_len=(2.0, 3.0), moss=0.4, bark='silver',
        lobes=12, clump_r=38, lobe_flat=0.7, crown_scale=1.15, lobe_reach=2.0, leaf_spacing=4.3, leaf_size=(9.0, 6.0))),
    # Weeping heartwood: round dome with hanging leaf curtains
    'weeping_heart': dict(seed=[3, 29, 53], P=dict(COMMON,
        trunk_len=130, trunk_r=26, s_curve=0.35, crown=(135, 100, 95), crown_drop=0.65, crown_floor=-0.4,
        attract=550, up=0.08, roots=6, root_len=(2.0, 3.0), moss=0.7, bark='dark',
        lobes=10, clump_r=42, lobe_flat=0.65, crown_scale=1.08, lobe_reach=1.75, leaf_spacing=4.6, leaf_size=(9.5, 6.5),
        strands=(150, 50, 140))),
}

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(SPECIES)
    for nm in names:
        S = SPECIES[nm]
        for v, sd in enumerate(S['seed'][:int(os.environ.get('NVAR', '1'))]):
            print(*build2('%s_%d' % (nm, v + 1), S['P'], sd, out))
