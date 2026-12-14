extends Node2D
## The fantasy bushes and flowers (data/plants.json, planted by tools/plants_v1.py by habitat and in groups).
##
## One Sprite2D per plant, its painted layers put together and moved by shaders/plant.gdshader (wind, flutter,
## nodding flowers, seasons). The plants live in the same y-sorted parent as the trees, so a fern behind a trunk
## is behind it and the glowcaps in the roots are in front. Like the trees they are drawn under Kael (z 2) and
## lifted over him (z 4) while he is behind them; whatever a lifted plant overlaps in front of it is lifted with it,
## and so are plants in front of a lifted tree or of a wall / building that is being redrawn over the ground.
## Kael brushing through a plant bends it away from him (a damped spring per plant, only near him); a plant tall
## enough to hide him turns see-through while he is behind it.
## Bushes block him: a small ellipse at the foot. Seasons follow the trees (F6, --season=).

const SEASONS := ["spring", "summer", "autumn", "winter"]
const SEASON_CHANGE_S := 10.0
## per kind: tip sway in a full gust, leaf flutter, flower nod (sprite px, 4 per world px), how stiff, season look
const KIND := {
	"moonberry": {"sway": 4.0, "flutter": 1.2, "bob": 1.5, "stiff": 1.6, "look": "bush"},
	"thornbloom": {"sway": 4.0, "flutter": 1.0, "bob": 1.5, "stiff": 1.6, "look": "bush"},
	"emberleaf": {"sway": 5.0, "flutter": 1.5, "bob": 0.0, "stiff": 1.5, "look": "bush"},
	"boxball": {"sway": 1.5, "flutter": 0.5, "bob": 0.0, "stiff": 2.0, "look": "ever"},
	"fern": {"sway": 9.0, "flutter": 2.5, "bob": 0.0, "stiff": 1.0, "look": "fern"},
	"wispgrass": {"sway": 14.0, "flutter": 2.5, "bob": 4.0, "stiff": 0.8, "look": "grass"},
	"starbell": {"sway": 12.0, "flutter": 1.5, "bob": 5.0, "stiff": 0.9, "look": "flower"},
	"lanternbloom": {"sway": 8.0, "flutter": 1.5, "bob": 4.0, "stiff": 1.0, "look": "flower"},
	"skylily": {"sway": 13.0, "flutter": 1.5, "bob": 5.0, "stiff": 0.9, "look": "flower"},
	"sunpetal": {"sway": 8.0, "flutter": 1.5, "bob": 3.0, "stiff": 1.0, "look": "flower"},
	"wildtuft": {"sway": 9.0, "flutter": 2.5, "bob": 3.0, "stiff": 0.9, "look": "grass"},
	"glowcaps": {"sway": 0.5, "flutter": 0.3, "bob": 0.2, "stiff": 3.0, "look": "caps"},
}
## season looks: [colour, how much] for the leaves and stems, and the share of flowers showing
const LOOK := {
	"bush": {"spring": [Color(0.62, 0.86, 0.36), 0.15, 1.0], "summer": [Color(1, 1, 1), 0.0, 1.0],
		"autumn": [Color(0.96, 0.52, 0.22), 0.55, 0.75], "winter": [Color(0.56, 0.44, 0.34), 0.6, 0.0]},
	"ever": {"spring": [Color(0.62, 0.86, 0.36), 0.1, 1.0], "summer": [Color(1, 1, 1), 0.0, 1.0],
		"autumn": [Color(0.7, 0.72, 0.4), 0.12, 1.0], "winter": [Color(0.5, 0.58, 0.46), 0.25, 1.0]},
	"fern": {"spring": [Color(0.66, 0.9, 0.38), 0.2, 1.0], "summer": [Color(1, 1, 1), 0.0, 1.0],
		"autumn": [Color(0.86, 0.5, 0.24), 0.55, 1.0], "winter": [Color(0.6, 0.48, 0.36), 0.65, 1.0]},
	"grass": {"spring": [Color(0.66, 0.9, 0.38), 0.15, 0.8], "summer": [Color(1, 1, 1), 0.0, 1.0],
		"autumn": [Color(0.86, 0.74, 0.36), 0.4, 0.6], "winter": [Color(0.66, 0.6, 0.46), 0.55, 0.15]},
	"flower": {"spring": [Color(0.62, 0.88, 0.36), 0.12, 1.0], "summer": [Color(1, 1, 1), 0.0, 1.0],
		"autumn": [Color(0.84, 0.74, 0.34), 0.35, 0.45], "winter": [Color(0.6, 0.58, 0.46), 0.5, 0.0]},
	"caps": {"spring": [Color(1, 1, 1), 0.0, 0.6], "summer": [Color(1, 1, 1), 0.0, 0.8],
		"autumn": [Color(1, 1, 1), 0.0, 1.0], "winter": [Color(0.7, 0.66, 0.56), 0.3, 0.25]},
}
const PAD := 24.0
const CELL := 64.0
const KAEL := Vector2(18.0, 28.0)          # his drawn box (world px), feet at the bottom middle

var W: Node2D
var host: Node2D                           # the y-sorted parent shared with the trees
var plants: Array = []                     # [Sprite2D, rect, y, zb, fr(PackedInt32Array), bush, phase, stiff]
var mats := {}                             # sprite name -> ShaderMaterial
var mat_delay := {}                        # ShaderMaterial -> season delay (s)
var grid := {}                             # Vector2i -> Array of plant indices
var tree_front := {}                       # tree index -> PackedInt32Array
var zb_order := PackedInt32Array()         # plants with a wall / building behind, by zb, largest first
var zb_set := {}                           # the lifted set that comes from walls / buildings (+ what they overlap)
var zb_k := -1
var lifted := {}                           # plant index -> true
var push := {}                             # plant index -> [value, velocity]
var fading := {}                           # plant index -> how see-through it is now (1 = solid)
var t := 0.0
var cur := Vector2i(-1, -1)                # (from, season) the materials show
var tau_own := 99.0
var last_foot := Vector2(-99999, -99999)

func setup(world: Node2D) -> void:
	W = world
	var D: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/plants.json"))
	if W.trees:
		host = W.trees
	else:
		host = Node2D.new(); host.name = "Flora"; W.add_child(host)
	host.y_sort_enabled = true
	var sh: Shader = load("res://shaders/plant.gdshader")
	var tex := {}
	var rng := RandomNumberGenerator.new(); rng.seed = 7
	for nm in D["sprites"]:
		var S: Dictionary = D["sprites"][nm]
		var sz := Vector2(S["size"][0], S["size"][1])
		var kind := String(nm).rsplit("_", true, 1)[0]
		var K: Dictionary = KIND.get(kind, KIND["fern"])
		var m := ShaderMaterial.new()
		m.shader = sh
		m.set_shader_parameter("size", sz)
		m.set_shader_parameter("base_v", (sz.y - 8.0) / sz.y)
		m.set_shader_parameter("sway", K["sway"])
		m.set_shader_parameter("flutter", K["flutter"])
		m.set_shader_parameter("bob", K["bob"])
		m.set_shader_parameter("pad", PAD)
		var layers: Array = S["layers"]
		tex[nm] = _mip("res://art/game/plants/%s_leaves.png" % nm)
		m.set_shader_parameter("leaves", tex[nm])
		m.set_shader_parameter("has_stems", layers.has("stems"))
		m.set_shader_parameter("has_flowers", layers.has("flowers"))
		if layers.has("stems"):
			m.set_shader_parameter("stems", _mip("res://art/game/plants/%s_stems.png" % nm))
		if layers.has("flowers"):
			m.set_shader_parameter("flowers", _mip("res://art/game/plants/%s_flowers.png" % nm))
		m.set_meta("look", K["look"])
		mats[nm] = m
		mat_delay[m] = rng.randf() * SEASON_CHANGE_S * 0.45
	var P: Array = D["plants"]
	for i in P.size():
		var p: Dictionary = P[i]
		var nm: String = p["name"]
		var S: Dictionary = D["sprites"][nm]
		var sz := Vector2(S["size"][0], S["size"][1])
		var f: float = 0.25 * float(p["scale"])
		var sp := Sprite2D.new()
		sp.texture = tex[nm]
		sp.centered = false
		sp.offset = Vector2(-sz.x * 0.5, -(sz.y - 8.0))
		sp.position = Vector2(p["x"], p["y"])
		sp.scale = Vector2(-f if p["flip"] else f, f)
		sp.material = mats[nm]
		sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		sp.z_index = 2
		var r := RandomNumberGenerator.new(); r.seed = int(p["seed"])
		var ph := r.randf(); var st := r.randf()
		sp.self_modulate = Color(ph, st, 0.5, 1.0)
		host.add_child(sp)
		var rc: Array = p["rect"]
		var rect := Rect2(rc[0], rc[1], rc[2] - rc[0], rc[3] - rc[1])
		plants.append([sp, rect, float(p["y"]), float(p["zb"]), PackedInt32Array(p["fr"]), bool(p["bush"]), ph, st])
		for gx in range(int(floor(rect.position.x / CELL)), int(floor(rect.end.x / CELL)) + 1):
			for gy in range(int(floor(rect.position.y / CELL)), int(floor(rect.end.y / CELL)) + 1):
				var key := Vector2i(gx, gy)
				if not grid.has(key):
					grid[key] = []
				(grid[key] as Array).append(i)
		if p["bush"]:
			# a bush blocks Kael: a low ellipse at its foot
			var rx: float = rect.size.x * 0.32
			var ry: float = maxf(4.0, rx * 0.42)
			var cp := CollisionPolygon2D.new()
			var pts := PackedVector2Array()
			for k in 10:
				var a := TAU * k / 10.0
				pts.append(Vector2(p["x"] + cos(a) * rx, p["y"] - ry * 0.3 + sin(a) * ry))
			cp.polygon = pts
			W.walls_body.add_child(cp)
	for k in D.get("tree_front", {}):
		tree_front[int(k)] = PackedInt32Array(D["tree_front"][k])
	var zs: Array = []
	for i in plants.size():
		if float(plants[i][3]) > 0.0:
			zs.append(i)
	zs.sort_custom(func(a, b): return float(plants[a][3]) > float(plants[b][3]))
	zb_order = PackedInt32Array(zs)
	_season_looks(true)

## the imported pictures may come without mipmaps (imports are not kept in git): make them here, plants are
## drawn at about half their painted size, and without mipmaps they would shimmer
func _mip(path: String) -> Texture2D:
	var src: Texture2D = load(path)
	var img := src.get_image()
	if img == null:
		return src
	if img.is_compressed():
		img.decompress()
	if not img.has_mipmaps():
		img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

func _season_looks(force: bool) -> void:
	var tr = W.trees
	var fr: int = tr.from if tr else 1
	var se: int = tr.season if tr else 1
	if not force and cur == Vector2i(fr, se):
		return
	cur = Vector2i(fr, se)
	for nm in mats:
		var m: ShaderMaterial = mats[nm]
		var L: Dictionary = LOOK[m.get_meta("look")]
		var a: Array = L[SEASONS[fr]]; var b: Array = L[SEASONS[se]]
		var ca: Color = a[0]; var cb: Color = b[0]
		m.set_shader_parameter("look_a", Vector4(ca.r, ca.g, ca.b, a[1]))
		m.set_shader_parameter("look_b", Vector4(cb.r, cb.g, cb.b, b[1]))
		m.set_shader_parameter("fl_a", a[2])
		m.set_shader_parameter("fl_b", b[2])
		m.set_shader_parameter("smx", 0.0 if fr != se else 1.0)

func _process(dt: float) -> void:
	if W == null or W.player == null:
		return
	dt = minf(dt, 0.05)
	t += dt
	_season_looks(false)
	var tau: float = W.trees.tau if W.trees else 99.0
	var ws: float = W.wind_strength
	var wd: float = W.wind_dir_x
	for nm in mats:
		var m: ShaderMaterial = mats[nm]
		m.set_shader_parameter("t", t)
		m.set_shader_parameter("wind", ws)
		m.set_shader_parameter("wdir", wd)
		if cur.x != cur.y:
			m.set_shader_parameter("smx", clampf((tau - float(mat_delay[m])) / (SEASON_CHANGE_S * 0.55), 0.0, 1.0))
	var foot: Vector2 = W.player.global_position
	_brush(foot, dt)
	_lift(foot)

## Kael brushing through: plants near him lean away, and spring back once he has passed
func _brush(foot: Vector2, dt: float) -> void:
	var near := {}
	if W.level == 0:
		for gx in range(int(floor((foot.x - 40.0) / CELL)), int(floor((foot.x + 40.0) / CELL)) + 1):
			for gy in range(int(floor((foot.y - 24.0) / CELL)), int(floor((foot.y + 24.0) / CELL)) + 1):
				var key := Vector2i(gx, gy)
				if grid.has(key):
					for i in grid[key]:
						near[i] = true
	for i in near:
		if not push.has(i):
			push[i] = [0.0, 0.0]
	var done: Array = []
	for i in push:
		var e: Array = plants[i]
		var sp: Sprite2D = e[0]
		var target := 0.0
		if near.has(i):
			var rect: Rect2 = e[1]
			var half: float = maxf(6.0, rect.size.x * 0.5)
			var dx: float = sp.position.x - foot.x
			var dy: float = (sp.position.y - foot.y) * 2.2
			var d := sqrt(dx * dx + dy * dy)
			var reach: float = half * 0.8 + 8.0
			if d < reach:
				target = clampf(dx / (half * 0.6 + 4.0), -1.0, 1.0) * (1.0 - d / reach) * (0.35 if e[5] else 1.0)
		var pv: Array = push[i]
		var k := 60.0
		pv[1] = float(pv[1]) + ((target - float(pv[0])) * k - 2.0 * 0.35 * sqrt(k) * float(pv[1])) * dt
		pv[0] = float(pv[0]) + float(pv[1]) * dt
		var c := sp.self_modulate
		c.b = clampf(0.5 + 0.5 * float(pv[0]), 0.0, 1.0)
		sp.self_modulate = c
		if not near.has(i) and absf(float(pv[0])) < 0.002 and absf(float(pv[1])) < 0.01:
			done.append(i)
	for i in done:
		push.erase(i)
		var sp: Sprite2D = plants[i][0]
		var c := sp.self_modulate; c.b = 0.5; sp.self_modulate = c

## which plants are drawn over Kael this frame
func _lift(foot: Vector2) -> void:
	var on_ground: bool = W.level == 0
	var ey: float = foot.y + (W.walk_h if W.level == 1 else 0.0) - 1.0
	# 1) walls / buildings behind a plant are redrawn over the ground while Kael is north of their ground line:
	# the plant (and what it overlaps in front) goes over them. Changes only when he crosses one of those lines.
	var k := 0
	while k < zb_order.size() and float(plants[zb_order[k]][3]) > ey:
		k += 1
	if k != zb_k:
		zb_k = k
		var seeds: Array = []
		for j in k:
			seeds.append(zb_order[j])
		zb_set = _spread(seeds)
	# 2) plants Kael is behind, and plants in front of a tree that is over him
	var seeds2: Array = []
	var fade_to := {}
	if on_ground:
		var kr := Rect2(foot.x - KAEL.x * 0.5, foot.y - KAEL.y, KAEL.x, KAEL.y)
		var body := Rect2(foot.x - 5.0, foot.y - 22.0, 10.0, 16.0)
		for gx in range(int(floor(kr.position.x / CELL)), int(floor(kr.end.x / CELL)) + 1):
			for gy in range(int(floor(kr.position.y / CELL)), int(floor(kr.end.y / CELL)) + 1):
				var key := Vector2i(gx, gy)
				if grid.has(key):
					for i in grid[key]:
						var e: Array = plants[i]
						if float(e[2]) > foot.y and (e[1] as Rect2).intersects(kr):
							seeds2.append(i)
							# tall enough to hide him (not just his feet): it turns see-through, like the walls and crowns
							if (e[1] as Rect2).intersects(body) and (e[1] as Rect2).position.y < foot.y - 12.0:
								fade_to[i] = 0.42 if e[5] else 0.55
		if W.trees:
			var TT: Array = W.trees.trees
			for ti in tree_front:
				if ti < TT.size() and (TT[ti]["node"] as Node2D).z_index == 4:
					for i in tree_front[ti]:
						seeds2.append(i)
	var want: Dictionary = _spread(seeds2) if seeds2.size() > 0 else {}
	for i in zb_set:
		want[i] = true
	for i in lifted:
		if not want.has(i):
			(plants[i][0] as Sprite2D).z_index = 2
	for i in want:
		if not lifted.has(i):
			(plants[i][0] as Sprite2D).z_index = 4
	lifted = want
	# see-through plants ease in and out
	for i in fade_to:
		if not fading.has(i):
			fading[i] = 1.0
	var gone: Array = []
	for i in fading:
		var target: float = fade_to.get(i, 1.0)
		var v: float = move_toward(float(fading[i]), target, get_process_delta_time() * 3.0)
		fading[i] = v
		var sp: Sprite2D = plants[i][0]
		var c := sp.self_modulate; c.a = v; sp.self_modulate = c
		if v >= 1.0 and not fade_to.has(i):
			gone.append(i)
	for i in gone:
		fading.erase(i)

## a lifted plant takes with it the plants in front that overlap it (and theirs, and so on)
func _spread(seeds: Array) -> Dictionary:
	var out := {}
	var stack: Array = seeds.duplicate()
	while stack.size() > 0:
		var i: int = stack.pop_back()
		if out.has(i):
			continue
		out[i] = true
		for j in (plants[i][4] as PackedInt32Array):
			if not out.has(j):
				stack.append(j)
	return out
