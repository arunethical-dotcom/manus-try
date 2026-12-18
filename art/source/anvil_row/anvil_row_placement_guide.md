# Anvil Row placement guide (batch 1)

For the Claude session working in the Godot project. Place the 11 Anvil Row building sprites into the city. Attached with this guide:

- `anvil_row_batch1.zip`: the 11 sprites, transparent PNGs at **2× game size**
- `anvil_row_placement_map.png`: a marked crop of the city plan around Anvil Row
- `kael_property_scene.png`: how Kael's plot is meant to look when assembled
- `city_clean.png`: the whole city plan (1 map px = 10 world px)

Ask Arun before restructuring existing scenes, moving the castle, or editing the art itself.

---

## 1. Where Anvil Row is

The city plan is 4,098 × 2,588 map px, which is **40,980 × 25,880 world px** when built out. The current Godot map (9,200 × 5,152) only covers the castle, so the map has to be extended before the city goes in.

- **Anchor:** line the city up by the castle's **south gate**, the centre of the castle's south wall. In city coordinates the south gate is at about **(16,220, 10,220)** world px, with a tolerance of about ±100 px. Measure everything else from it.
- **Anvil Row:** the smiths' district with dark sooty roofs, south-east of the castle. On the city plan it spans roughly map px x 1,700–2,450 and y 1,300–1,560. That is world x 17,000–24,500 and y 13,000–15,600, about 50–520 tiles east and 175–335 tiles south of the south gate.
- **Streets in Anvil Row:**
  - **Tradeway:** the wide main street, running east–west along the north of the district.
  - **Strand Road:** east–west along the south, with the river just beyond it.
  - Several narrower north–south lanes link the two, plus one east–west lane in between.

## 2. Kael's plot (most important)

Kael's plot is the red box on `anvil_row_placement_map.png`, on the **north side of Strand Road**. It replaces the generic houses drawn there on the plan.

- **Plot size:** 760 px wide (east–west). The yard takes about 240 px of screen depth above the street edge, and the roofs rise higher.
- **Plot position:** bottom-left corner (street edge, west end) at about world **(20,750, 15,300)**.

Positions below are each sprite's **base-left corner**, relative to the plot's bottom-left corner. y is negative upward, in world px:

| Sprite | Base-left at | Notes |
|---|---|---|
| `01b_kael_smithy_S` | (20, -20) | Faces the street. Customers walk up to the open forge front. |
| `01a_kael_house_S` | (520, -69) | Faces the yard, set back from the street. |
| `10_coal_iron_store_S` | (262, -146) | Against the back fence, between smithy and house. |
| Well (prop, not in batch) | centre (330, -48) | |
| Gate in the street wall | x 368–414 at y 0 | Low stone wall along the street. Wattle fence on the sides and back (back at y ≈ -227). |

A stone path runs from the gate to the house door and to the smithy's side door. Ground, fences and paths are drawn in Godot, not in the sprites.

## 3. Setting up each sprite in Godot 4

These are **painted illustrations, not pixel art**:

- **Filtering:** use **Linear** texture filtering with mipmaps, not Nearest.
- **Sprite2D:** `centered = false`, `scale = (0.5, 0.5)`, because the PNGs are 2×.
- **Origin:** the node's position is the building's **base-left corner** on the ground line. Set the sprite `offset` to `(x0 × 2, y0 × 2)` using the values below, which puts the base line exactly at the node's origin.
- **Y-sort:** put buildings, props and Kael under one node with Y-sort enabled, so sorting happens at the base line.

| Sprite | Sprite size in world px | x0, y0 (world px) | Footprint width | Footprint depth on screen |
|---|---|---|---|---|
| 01a_kael_house_S | 248 × 297 | -14, -291 | 220 | 105 |
| 01b_kael_smithy_S | 248 × 262 | -14, -256 | 220 | 98 |
| 02_smith_medium_S | 268 × 308 | -14, -302 | 240 | 112 |
| 03_smith_medium_N | 268 × 308 | -14, -302 | 240 | 112 |
| 04_smith_medium_E | 188 × 384 | -14, -378 | 160 | 168 |
| 05_smith_medium_W | 188 × 421 | -14, -415 | 160 | 168 |
| 06_smith_small_S | 278 × 230 | -14, -224 | 180 (+ lean-to 72 on the right) | 91 (lean-to 63) |
| 07_smith_small_N | 260 × 230 | -66, -224 | 180 (+ lean-to 72 on the left) | 91 (lean-to 63) |
| 08_smith_large_S | 348 × 324 | -14, -318 | 320 | 126 |
| 09_smith_large_E | 208 × 448 | -14, -442 | 180 | 224 |
| 10_coal_iron_store_S | 248 × 151 | -14, -145 | 220 | 63 |

**Collision:**
- Use a StaticBody2D with one rectangle from (0, -depth) to (width, 0), relative to the base-left corner.
- Only the footprint blocks Kael. The roof above it doesn't.
- The coal store's open front is not walkable, so block the whole footprint.

**Doors and interaction points**, relative to the base-left corner:

| Sprite | Door | Note |
|---|---|---|
| 01a | x 74, y 0 | Kael's front door |
| 01b | open front x 34–176, y 0; side door x 200 | |
| 02 | door x 56; shop counter x 116–212 | |
| 03 | back door x 176 | Main door is on the hidden north wall, x 120, y -112 |
| 04 | x 160, y -84 | Hidden on the east wall; lantern at the right corner |
| 05 | x 0, y -84 | Hidden on the west wall; lantern at the left corner |
| 06 | x 48 | |
| 07 | back door x 132 | |
| 08 | arched door x 52; shop x 104–228 | |
| 09 | cart doors x 57–123, y 0; main door x 180, y -112 | Main door hidden on the east wall |

## 4. Which facing goes where

"Facing" is the side with the front door. Pick by where the house stands relative to its street:

| House stands | Its door faces | Use |
|---|---|---|
| North of an east–west street | south | `_S` |
| South of an east–west street | north | `_N` (the camera sees the back) |
| West of a north–south lane | east | `_E` (gable end, door on the right) |
| East of a north–south lane | west | `_W` (gable end, door on the left) |
| On a corner | the side street | `_E` or `_W` |

Mixing these on every street is the point. Don't make one row all south-facing.

## 5. Filling the rest of Anvil Row

- **Mix:** about 50% medium houses, 30% small and 20% large. Never the same sprite twice in a row.
- **Alleys:** leave a 32–48 px gap (2–3 tiles) every 2–4 houses, so Kael can slip between buildings. This is an infiltration game, so back routes matter.
- **Setback:** vary it by 0–24 px from the street edge, so rows don't look ruled.
- **Coal stores:** one per 5–6 houses, in back yards, never on the street front.
- **Stay in scope:** this batch is Anvil Row only. Leave other districts as placeholders. Their sprites come in later batches.

## 6. Fade when Kael walks behind

- Give each building an Area2D covering the screen region **behind** it, from the top of the sprite down to the footprint's back edge.
- When Kael enters it, tween the sprite's `modulate.a` to about **0.35 over 0.2 s**. When he leaves, tween it back to 1.0.
- Fade only for Kael. Guards behind a building should not become visible just because it fades.
- For now the whole sprite fades. Later the sprites will be split into base and roof layers, and only the roof layer will fade.

## 7. Check before finishing

- Place Kael next to Kael's house and confirm the door is about twice his height. If buildings look too big or too small, report it. Don't rescale individual sprites.
- Walk Kael behind a house on each side of a street and check the fade and the sorting.
- Screenshot Kael's plot and the length of Strand Road for Arun.
