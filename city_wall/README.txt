CITY WALL (keep style) - measured ring, built by city_wall.gd (Godot 4)

1. Unzip so the folder is res://city_wall/
2. Add a Node2D, attach city_wall.gd, keep it at position (0, 0).
3. Turn on Y Sort Enabled on its parent. Kael must be under the same parent.
4. Add Kael to the group "player" (towers and wall fade when he is behind them).
5. Scale assumed: 1 map pixel = 10 world pixels.
6. Remove the placeholder wall and gate icons from the map image.
7. Optional: select all PNGs > Import tab > Mipmaps > Generate > Reimport.

Inspector options
  weathering    off by default, to match the clean keep; adds moss, grass, streaks and repairs
  weathering_amount  0 = clean, 1 = default, 2 = old and neglected
  gates_closed  adds doors and collision to the 3 front gatehouses (North, South, South-East).
                The 4 side gates have no doors yet.
  rebuild       tick to redraw in the editor after changing the JSON.

COUNTS
  528 wall sections (max 128 long, average 121.8), 64,291 world px of walling in 59 runs
    4 bridging walks over the side gates
   50 wall towers (33 roofed, 17 open), 8 side-gate towers, 4 river towers
    3 front gatehouses, 4 side gates
  895 merlons on steep sections, 32 river-chain links

The merlon tops, walk and towers were redrawn to match the keep's inner wall.
