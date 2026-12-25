# Outer city fortifications

Main.tscn already contains CityWall. World.gd reparents it under Depth when the city is enabled. Launch the regular game with the city enabled. The existing --test and --nocity launch options omit the outer city.

The game reads city_wall/city_wall.json for the measured ground solids and city_wall/v7/ring.json for the artwork and road barriers. Set CityWall.gates_closed to switch the seven road gates and their physics. The east and west openings are edge-on and obscured by their towers. The two three-arch grilles are fixed water defences. Water collision and the original river boundary remain in place. The guard walk and courtyard doors are artwork. The inner wall traversal and navigation systems are unchanged.

## Artwork

The offline kit shares an arch bay, merlon, tower, road gate and water gate. The render cache preserves the individual projected angles and depth at the joints. It packs ground-sorted regions into 18 WebP atlas pages. The game loads nearby pages and releases offscreen pages, with an extra margin for rapid camera movement. RGB uses quality 94 and alpha is lossless. The art replaces the old optional decal pass. All positions in the manifest are in world pixels. Each entry stores ground pivot, sprite origin, texture rectangle, gate flag and optional closed texture origin.

## Tower connections

Each ordinary wall spans two tower centres. The plan leaves 60 units at each end. The baker finds both octagons and intersects their faces with the wall and parapet lines. It spaces the arches between the two supports and keeps the merlon caps clear of the tower. Keep the 60-unit inset in plan.cjs and bake.cpp in sync.

The shared model in abutment.inc builds each end from stone courses, a splayed footing, a stepped capital and a shoulder under the cornice. It uses the tower's foundation levels and the spring height of the adjacent arch. The geometry is projected with the rest of the wall before packing the regions for depth sorting. It needs no extra connector sprite or runtime node. Water gates and road openings keep their own geometry.

## Rebuild

The generated art is committed. Normal gameplay needs only Godot. For regeneration install Node.js with Sharp (tested with 0.35.6), GNU C++17 and Bash. Run from the project root with a clean working tree.

    bash tools/battlements/rebuild.sh
    godot --headless --editor --import
    godot --headless -s tools/test_outer_ring.gd

The generator replaces the atlas pages and manifest. plan.cjs uses the tower indices and extension order of the current fitted layout. Update these if the topology changes. bake.cpp projects the kit, with river.inc providing the pointed arches and wedge piers. Rebuilds compare the overlapping raster margins and validate all visible pixels' alpha after unpacking both gate states.

The headless test uses an isolated CityWall and a character with Kael's footprint. Use tools/city_wall_test.gd in the full game for city integration checks.
