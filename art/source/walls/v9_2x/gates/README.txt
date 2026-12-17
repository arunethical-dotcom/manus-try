CASTLE GATES   /   v9 at 2x
Use one of the two installation methods below. Remove both old gate overlays first.

1. Built-in gates
Replace piece_01.png and piece_19.png with the files in integrated/.
Use the original 2x layout.json and mirror the left half as usual.
The two halves meet at x = 11072. No additional sprites are needed.
The *_joined.png images show the finished joins at native resolution for inspection.

2. Separate gates
Keep all 19 original v9 2x wall tiles. Assemble both halves first.
Place one main_gate.png and one back_gate.png using gate_placement.json.
Coordinates are the top left of the full PNG. Keep its padding.
                   2x map              1x world with 0.5 sprite scale
South main         10488, 10690        5244, 5345
North back         10736, 1756         5368, 878

Key out exact #FF00FF before scaling. Use the same filtering and pixel alignment
for the wall and gates. Do not reuse the old gate coordinates.
The PNGs contain the shared edge pixels. Never scale a gate to its previous size.

pixel_checks.json records comparisons of the two assemblies and of the original
wall edge strips. The artwork is for rendering. Collision and navigation are separate.
