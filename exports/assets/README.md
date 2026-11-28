# Castle assets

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

## Downloads

The pack is split into zips (GitHub limits single files to 100 MB). Unzip them all into one folder: they merge into
one `castle_assets/` tree.

- `castle_assets_buildings_<name>.zip` - one per building
- `castle_assets_interiors.zip`, `castle_assets_characters.zip`, `castle_assets_effects.zip`
- `castle_assets_walls.zip`, `castle_assets_ground.zip`

Rebuild with `python3 tools/pack_assets.py`.
