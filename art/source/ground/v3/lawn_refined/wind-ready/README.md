# Holdfast lawn wind

The six PNGs at the root of the ZIP use the same filenames and dimensions as the original lawn pack.

For the layered wind effect in Godot 4, use the three PNGs that share the same resolution and variant folder:

1. Set a Sprite2D texture to `ground.png`.
2. Create a ShaderMaterial using `lawn_wind.gdshader`.
3. Assign `blades.png` to `grass_blades` and `bend.png` to `grass_bend`.
4. Set `wind_direction` to the wind vector in game coordinates. Positive X points right and positive Y points down. A zero vector stops movement.

`strength_px` sets maximum tip travel in 512-pixel tile units. The default is 2.7. The shader samples the ground at its original coordinates and bends grass in proportion to the grayscale mask. Wind phase is based on world position so adjacent sprites share the same gust.

These materials use full-texture UVs. For a TileMap atlas, use the root-level PNGs as ground tiles and place the layered wind material on matching full-texture Sprite2D overlays or adapt the UVs to the atlas region.
