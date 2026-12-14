extends Node2D
## The fantasy trees (data/trees.json, planted by tools/trees_v1.py): wind, seasons, falling leaves.
##
## Each tree = two bending grid meshes (bare branches, leafy crown) with shaders/tree.gdshader, drawn among the
## buildings: z 2 like a building, z 4 (over Kael) while his feet are north of the trunk base and within the
## tree's width. Its crown fades when Kael is behind it, like the walls.
## Wind: one field for the map (steady push + gusts that travel along the wind) + each tree's own turbulence.
## The trunk is a damped spring with the tree's own frequency, damping and stiffness; the crown top is a second,
## quicker spring. The push comes from the leaves: a bare tree catches about an eighth of the wind.
## Seasons: spring, summer, autumn, winter. F6 steps to the next one (until the game has a calendar);
## --season=autumn on the command line starts in it. Trees change one by one over SEASON_CHANGE_S, silverbarks
## leafing out first and elder oaks last.
## Falling leaves: one small pool near the camera (MultiMesh in the air, MultiMesh on the ground), each leaf
## tumbling with drag, swinging, drifting with the wind; in autumn the leaves the crowns lose are the ones that fall.

const SEASONS := ["spring", "summer", "autumn", "winter"]
const THIN := [0.10, 0.0, 0.36, 1.02]
const SEASON_CHANGE_S := 10.0
const GRID := Vector2i(14, 20)
const MAX_AIR := 220
const MAX_GROUND := 320
const RAMPS := {
	"base": {"spring": "1E3A1A 2F5826 467A30 68A03E 90C452 BCE070 E2F2A4", "summer": "16301A 234A22 2F5A22 4C7A2E 6E9A3A 9DBE55 C9DB7A",
		"autumn": "2E160C 55240F 843812 B25419 D47C22 E9A63A F4CF6E", "winter": "2E1A10 4A2C1A 6B4228 8A5A34 A47544 BC9058 D2AC74"},
	"silverbark": {"spring": "1A3A34 2A5A50 3F7D6E 5FA08C 88C2AA B6DEC8 E0F4E6", "summer": "14302E 1F4A45 2E6560 47857A 6AA597 9CC9B6 CFE8D8",
		"autumn": "2E2410 4E3C16 78601E A2862C C8AA44 E2C86A F4E4A0"},
	"weeping_heart": {"spring": "183A2A 24563A 34744C 4E9662 74B87C A6D69C D2EEC4", "summer": "0F2A22 173F30 21573F 2F7350 4A9466 7AB984 B4DDA8",
		"autumn": "2A0E12 4C1420 74202E 9E3240 C2525A DE8080 F0B4AA"},
}
## per kind: trunk spring frequency (Hz), stiffness, branch bob (sprite px), hanging curtains, leaf-out order (0 first)
const KIND := {
	"elder_oak": {"f": 0.30, "stiff": 1.25, "det": 2.6, "hang": 0.0, "order": 1.0, "leaf": 0},
	"silverbark": {"f": 0.48, "stiff": 1.0, "det": 2.0, "hang": 0.0, "order": 0.0, "leaf": 1},
	"weeping_heart": {"f": 0.36, "stiff": 1.1, "det": 2.2, "hang": 7.0, "order": 0.5, "leaf": 2},
}
const PETALS := [Color("F7DCE6"), Color("FCEFF4"), Color("EFC2D4"), Color("F4D0DE")]
const DRY := [Color("6b4a2a"), Color("7d5a34"), Color("5a3c22")]

var W: Node2D                     # World
var trees: Array = []             # Dictionary per tree
var season := 1
var from := 1
var tau := 99.0
var t := 0.0
var NG := PackedFloat32Array()
var ramp_cache := {}
var air: MultiMesh
var ground: MultiMesh
var leaves_air: Array = []        # [pos, vel, angle, spin, flip, phase, kind, size, color, gy, swing]
var leaves_ground: Array = []     # [pos, angle, size, color, life, lie]
var view := Rect2()

func _n1(x: float) -> float:
	var i := int(floor(x)); var f := x - float(i); var s := f * f * (3.0 - 2.0 * f)
	var a: float = NG[i & 1023]; var b: float = NG[(i + 1) & 1023]
	return a + (b - a) * s

func _ramp(kind: String, se: String) -> PackedVector3Array:
	var key := kind + ":" + se
	if ramp_cache.has(key):
		return ramp_cache[key]
	var src: String = RAMPS.get(kind, {}).get(se, RAMPS["base"][se])
	var out := PackedVector3Array()
	for h in src.split(" "):
		var c := Color(h)
		out.append(Vector3(c.r, c.g, c.b))
	ramp_cache[key] = out
	return out

func _grid_mesh(sz: Vector2) -> ArrayMesh:
	var v := PackedVector2Array(); var uv := PackedVector2Array(); var idx := PackedInt32Array()
	var base := sz.y - 8.0
	for y in GRID.y + 1:
		for x in GRID.x + 1:
			var u := Vector2(float(x) / GRID.x, float(y) / GRID.y)
			uv.append(u)
			v.append(Vector2(u.x * sz.x - sz.x * 0.5, u.y * sz.y - base))
	for y in GRID.y:
		for x in GRID.x:
			var i := y * (GRID.x + 1) + x
			idx.append_array([i, i + 1, i + GRID.x + 1, i + 1, i + GRID.x + 2, i + GRID.x + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func setup(world: Node2D) -> void:
	W = world
	var rng := RandomNumberGenerator.new(); rng.seed = 11
	NG.resize(1024)
	for i in 1024:
		NG[i] = rng.randf()
	var D: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/trees.json"))
	var sh: Shader = load("res://shaders/tree.gdshader")
	var meshes := {}; var texb := {}; var texc := {}
	var shade_layer := Node2D.new(); shade_layer.name = "TreeShade"; shade_layer.z_index = 1; add_child(shade_layer)
	var canopy_tex: Texture2D = load("res://art/game/trees/canopyshade.png")
	var bed_tex: Texture2D = load("res://art/game/trees/rootbed.png")
	var mul_mat := CanvasItemMaterial.new(); mul_mat.blend_mode = CanvasItemMaterial.BLEND_MODE_MUL
	var tuft_tex: Array = [load("res://art/game/plants/wildtuft_1_leaves.png"), load("res://art/game/plants/wildtuft_2_leaves.png")]
	if W.args.has("season"):
		season = maxi(0, SEASONS.find(String(W.args["season"])))
		from = season
	# building pictures a tree stands in front of: while Kael is behind such a building, the tree flips with it
	var brects: Array = []
	for e in W.keep_sprites:
		var sp: Sprite2D = e[0]
		brects.append(Rect2(sp.position, sp.texture.get_size() * sp.scale))
	for T in D["trees"]:
		var nm: String = T["name"]
		var S: Dictionary = D["sprites"][nm]
		var sz := Vector2(S["size"][0], S["size"][1])
		if not meshes.has(nm):
			meshes[nm] = _grid_mesh(sz)
			texb[nm] = load(String(S["branches"]))
			texc[nm] = load(String(S["crown_image"]))
		var kind: String = T["kind"]
		var K: Dictionary = KIND[kind]
		var sc: float = float(T["scale"]) * 0.5
		var flip: bool = T["flip"]
		var node := Node2D.new()
		node.position = Vector2(T["x"], T["y"])
		node.scale = Vector2(-sc if flip else sc, sc)
		node.z_index = 2
		add_child(node)
		var r := RandomNumberGenerator.new(); r.seed = int(T["seed"])
		var cb: Array = S["crown"]
		var cc := Vector2((cb[0] + cb[2]) * 0.5, (cb[1] + cb[3]) * 0.5)
		var cr := Vector2((cb[2] - cb[0]) * 0.5, (cb[3] - cb[1]) * 0.5)
		var mats: Array = []
		for layer in 2:
			var mi := MeshInstance2D.new()
			mi.mesh = meshes[nm]
			mi.texture = texb[nm] if layer == 0 else texc[nm]
			mi.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			var m := ShaderMaterial.new()
			m.shader = sh
			m.set_shader_parameter("size", sz)
			m.set_shader_parameter("base_h", sz.y - 8.0)
			m.set_shader_parameter("flipx", -1.0 if flip else 1.0)
			m.set_shader_parameter("crown", layer == 1)
			m.set_shader_parameter("seed", float(int(T["seed"]) % 997) * 0.37)
			m.set_shader_parameter("crown_c", cc)
			m.set_shader_parameter("crown_r", cr)
			m.set_shader_parameter("ph", r.randf() * 20.0)
			m.set_shader_parameter("dsc", 60.0 + r.randf() * 50.0)
			m.set_shader_parameter("dsp", 0.75 + r.randf() * 0.5)
			if layer == 1 and K["hang"] > 0.0:
				m.set_shader_parameter("hang", K["hang"] * (0.8 + 0.4 * r.randf()))
				m.set_shader_parameter("hy0", cb[1] + (cb[3] - cb[1]) * 0.42)
				m.set_shader_parameter("hy1", float(cb[3]))
			mi.material = m
			node.add_child(mi)
			mats.append(m)
		# tie the tree to the ground (ambient only, no sun direction): a soft shade under the crown, a bed of
		# darker soil and moss round the roots, and grass tufts growing over the root ends
		var cw: float = (cb[2] - cb[0]) * sc
		var shd := Sprite2D.new()
		shd.texture = canopy_tex; shd.material = mul_mat
		shd.position = node.position + Vector2(0, -cw * 0.06)
		shd.scale = Vector2(cw * 1.05 / canopy_tex.get_width(), cw * 0.42 / canopy_tex.get_height())
		shade_layer.add_child(shd)
		var rs: Array = S["roots"]["span"]
		var rw: float = (float(rs[1]) - float(rs[0])) * sc
		var bed := Sprite2D.new()
		bed.texture = bed_tex; bed.material = mul_mat
		bed.position = node.position + Vector2(((float(rs[0]) + float(rs[1])) * 0.5 - sz.x * 0.5) * sc * (-1.0 if flip else 1.0), -rw * 0.04)
		bed.scale = Vector2(rw * 1.35 / bed_tex.get_width(), rw * 0.5 / bed_tex.get_height())
		bed.rotation = (r.randf() - 0.5) * 0.2
		shade_layer.add_child(bed)
		var edge: Array = S["roots"]["edge"]
		var nt := 3 + r.randi() % 3
		for k in nt:
			var e: Array = edge[int((k + 0.3 + r.randf() * 0.4) / nt * (edge.size() - 1))]
			var tuft := Sprite2D.new()
			var tt: Texture2D = tuft_tex[r.randi() % tuft_tex.size()]
			tuft.texture = tt
			tuft.centered = false
			tuft.offset = Vector2(-tt.get_width() * 0.5, -(tt.get_height() - 8.0))
			var ws: float = (0.55 + r.randf() * 0.35) * 0.25 / sc        # world size of a tuft, in the tree's own px
			tuft.scale = Vector2(ws * (-1.0 if r.randf() < 0.5 else 1.0), ws)
			tuft.position = Vector2(float(e[0]) - sz.x * 0.5, float(e[1]) - (sz.y - 8.0) + 3.0 + r.randf() * 5.0)
			tuft.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			node.add_child(tuft)
		# trunk: an ellipse on the ground blocks Kael
		var tr_r: float = float(D["kinds"][kind]["trunk_r"]) * float(T["scale"]) * 0.85
		var cp := CollisionPolygon2D.new()
		var pts := PackedVector2Array()
		for k in 10:
			var a := TAU * k / 10.0
			pts.append(node.position + Vector2(cos(a) * tr_r, sin(a) * tr_r * 0.55))
		cp.polygon = pts
		W.walls_body.add_child(cp)
		# world rect of the picture, and the width over which the tree flips above Kael
		var wr := Rect2(node.position - Vector2(sz.x * 0.5 * sc, (sz.y - 8.0) * sc), sz * sc)
		var span := Vector2(wr.position.x, wr.end.x)
		for br in brects:
			var b: Rect2 = br
			if b.intersects(wr) and b.end.y - 1.0 <= node.position.y + 400.0:
				span.x = minf(span.x, b.position.x); span.y = maxf(span.y, b.end.x)
		var crect := Rect2(node.position + Vector2((cb[0] - sz.x * 0.5) * sc, (cb[1] - (sz.y - 8.0)) * sc),
			Vector2(cb[2] - cb[0], cb[3] - cb[1]) * sc)
		if flip:
			crect.position.x = 2.0 * node.position.x - crect.end.x
		var delay: float = (K["order"] * 0.6 + r.randf() * 0.4) * SEASON_CHANGE_S * 0.6
		var trunk := Rect2(node.position + Vector2(-sz.x * 0.14 * sc, -(sz.y - 8.0) * 0.55 * sc), Vector2(sz.x * 0.28 * sc, (sz.y - 8.0) * 0.55 * sc + 4.0))
		trees.append({"node": node, "mb": mats[0], "mc": mats[1], "kind": kind, "K": K, "rect": wr, "crect": crect, "trunk": trunk,
			"span": span, "pts": S["pts"], "sz": sz, "sc": sc, "flip": flip,
			"f": K["f"] * (0.8 + r.randf() * 0.45), "zeta": 0.10 + r.randf() * 0.15, "stiff": K["stiff"] * (0.8 + r.randf() * 0.4),
			"det": K["det"] * (0.7 + r.randf() * 0.6), "tseed": r.randf() * 900.0, "lean": (r.randf() - 0.5) * 3.0,
			"delay": delay, "mx": 1.0, "thin": THIN[season], "bend": 0.0, "vel": 0.0, "b2": 0.0, "v2": 0.0, "fade": 1.0, "load": 1.0})
	_apply_season_ramps()
	if W.args.has("season_next"):            # captures: start a season change right away
		next_season()
	# leaves: one quad mesh, a white leaf picture tinted per leaf
	var leaf_tex := _leaf_texture()
	for i in 2:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_2D
		mm.use_colors = true
		var q := QuadMesh.new(); q.size = Vector2(1, 1)
		mm.mesh = q
		mm.instance_count = MAX_AIR if i == 0 else MAX_GROUND
		mm.visible_instance_count = 0
		var mmi := MultiMeshInstance2D.new()
		mmi.multimesh = mm
		mmi.texture = leaf_tex
		mmi.z_index = 5 if i == 0 else 1
		add_child(mmi)
		if i == 0:
			air = mm
		else:
			ground = mm

func _shade_texture() -> Texture2D:
	var gr := Gradient.new()
	gr.set_color(0, Color(0.09, 0.15, 0.06, 0.48))
	gr.set_color(1, Color(0.09, 0.15, 0.06, 0.0))
	var gt := GradientTexture2D.new(); gt.gradient = gr; gt.fill = GradientTexture2D.FILL_RADIAL
	gt.fill_from = Vector2(0.5, 0.5); gt.fill_to = Vector2(1.0, 0.5); gt.width = 128; gt.height = 128
	return gt

func _leaf_texture() -> Texture2D:
	var img := Image.create(32, 32, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	for y in 32:
		for x in 32:
			var u := (x - 15.5) / 15.5; var v := (y - 15.5) / 15.5
			var w := 0.62 * (1.0 - u * u)                # pointed at both ends
			if absf(v) < w:
				var edge := absf(v) > w - 0.18 or absf(u) > 0.9
				var c := 0.78 if edge else 1.0
				if absf(v) < 0.05 and absf(u) < 0.7:
					c = 0.88                             # midrib
				img.set_pixel(x, y, Color(c, c, c, 1))
	return ImageTexture.create_from_image(img)

func next_season() -> void:
	from = season
	season = (season + 1) % 4
	tau = 0.0
	for T in trees:
		T["mx"] = 0.0
		(T["mc"] as ShaderMaterial).set_shader_parameter("mx", 0.0)
	_apply_season_ramps()

func _apply_season_ramps() -> void:
	for T in trees:
		var k: String = T["kind"]
		var a := _ramp(k, SEASONS[from])
		var b := _ramp(k, SEASONS[season])
		if SEASONS[from] == "winter":
			a = b                                     # new leaves come in pale green, never brown
		var m: ShaderMaterial = T["mc"]
		m.set_shader_parameter("ra", a)
		m.set_shader_parameter("rb", b)
		m.set_shader_parameter("thin_a", THIN[from])
		m.set_shader_parameter("thin_b", THIN[season])

## one wind field for the whole map
func wind_at(x: float) -> float:
	var ws: float = W.wind_strength
	var dirx: float = W.wind_dir_x
	return ws * (0.45 + 0.35 * _n1(t * 0.17 + x * 0.0006) + 1.6 * pow(maxf(0.0, (_n1(x * 0.0011 * dirx - t * 0.28) - 0.5) * 2.0), 2.0))

func _turb(s: float, tt: float) -> float:
	return (_n1(tt * 0.9 + s) - 0.5) * 2.0 * 0.65 + (_n1(tt * 2.3 + s * 1.7) - 0.5) * 2.0 * 0.35

func _process(dt: float) -> void:
	if W == null or W.player == null:
		return
	dt = minf(dt, 0.05)
	t += dt
	tau += dt
	var inv := get_viewport().get_canvas_transform().affine_inverse()
	var vs := get_viewport().get_visible_rect().size
	var o: Vector2 = inv * Vector2.ZERO
	var e: Vector2 = inv * vs
	view = Rect2(o, e - o).grow(260.0)
	var foot: Vector2 = W.player.global_position
	var on_ground: bool = W.level == 0
	var dirx: float = W.wind_dir_x
	var ws: float = W.wind_strength
	for T in trees:
		var wr: Rect2 = T["rect"]
		var node: Node2D = T["node"]
		if not wr.intersects(view):
			continue
		var x: float = node.position.x
		# season change, tree by tree
		var mx: float = clampf((tau - float(T["delay"])) / (SEASON_CHANGE_S * 0.55), 0.0, 1.0)
		var thin: float = lerpf(THIN[from], THIN[season], mx)
		var lost: float = maxf(0.0, thin - float(T["thin"]))
		T["thin"] = thin
		var fol: float = clampf(1.0 - thin, 0.0, 1.0)
		var load: float = 0.12 + 0.88 * fol
		# trunk spring: steady push + gusts + this tree's turbulence, scaled by the leaves it carries
		var w := wind_at(x)
		var tb := _turb(float(T["tseed"]), t)
		var target: float = ((w * 7.0 * dirx + tb * (2.2 + 2.4 * ws)) / float(T["stiff"]) + float(T["lean"])) * load
		var k: float = pow(TAU * float(T["f"]) * (1.0 + 0.35 * (1.0 - fol)), 2.0)
		T["vel"] = float(T["vel"]) + ((target - float(T["bend"])) * k - 2.0 * float(T["zeta"]) * sqrt(k) * float(T["vel"])) * dt
		T["bend"] = float(T["bend"]) + float(T["vel"]) * dt
		var t2: float = (_turb(float(T["tseed"]) + 333.0, t * 1.6) * (1.5 + 1.8 * ws) + w * 1.5 * dirx) / float(T["stiff"]) * load
		var k2: float = pow(TAU * float(T["f"]) * 2.7, 2.0)
		T["v2"] = float(T["v2"]) + ((t2 - float(T["b2"])) * k2 - 2.0 * 0.12 * sqrt(k2) * float(T["v2"])) * dt
		T["b2"] = float(T["b2"]) + float(T["v2"]) * dt
		var wl: float = w * (0.85 + 0.3 * _n1(t * 1.3 + float(T["tseed"])))
		var mb: ShaderMaterial = T["mb"]; var mc: ShaderMaterial = T["mc"]
		mb.set_shader_parameter("bend", T["bend"]); mc.set_shader_parameter("bend", T["bend"])
		mb.set_shader_parameter("bend2", T["b2"]); mc.set_shader_parameter("bend2", T["b2"])
		mb.set_shader_parameter("wnd", wl * (0.4 + 0.6 * load)); mc.set_shader_parameter("wnd", wl)
		mb.set_shader_parameter("det", float(T["det"]) * (0.08 + 0.47 * fol)); mc.set_shader_parameter("det", T["det"])
		if absf(float(T["mx"]) - mx) > 0.0001:
			mc.set_shader_parameter("mx", mx)
			T["mx"] = mx
		# over or under Kael, and see-through when he is behind the crown
		var sp: Vector2 = T["span"]
		var behind: bool = on_ground and foot.y < node.position.y and foot.x >= sp.x and foot.x <= sp.y
		node.z_index = 4 if behind else 2
		# Kael hidden behind the crown or the trunk: the tree turns see-through, like the walls
		var cr: Rect2 = T["crect"]
		var tk: Rect2 = T["trunk"]
		var body := foot + Vector2(0, -14)
		var hidden: bool = behind and (cr.grow(6.0).has_point(body) or tk.has_point(body))
		var fd: float = move_toward(float(T["fade"]), 0.0 if hidden else 1.0, dt * 4.0)
		if fd != float(T["fade"]):
			T["fade"] = fd
			mc.set_shader_parameter("fade", lerpf(0.38, 1.0, fd))
			mb.set_shader_parameter("fade", lerpf(0.5, 1.0, fd))
		# leaves drop: a few always, many in autumn and in gusts, and every leaf the season thins away
		var rate: float = [0.10, 0.05, 0.8, 0.0][season] * (0.3 + 0.7 * w) * float(T["sc"]) * 2.0
		if randf() < rate * dt:
			_spawn(T, false)
		var n := lost * 60.0
		while n > 0.0:
			if randf() < n:
				_spawn(T, true)
			n -= 1.0
	_leaves(dt)

func _spawn(T: Dictionary, burst: bool) -> void:
	if leaves_air.size() >= MAX_AIR:
		return
	var se: String = SEASONS[season]
	var pts: Array = T["pts"]
	var p: Array = pts[randi() % pts.size()]
	var sz: Vector2 = T["sz"]; var sc: float = T["sc"]
	var node: Node2D = T["node"]
	var lx: float = (float(p[0]) - sz.x * 0.5) * (-1.0 if T["flip"] else 1.0)
	var ly: float = float(p[1]) - (sz.y - 8.0)
	var hh := clampf(-ly / (sz.y - 8.0), 0.0, 1.0)
	var pos := node.position + Vector2(lx * sc + float(T["bend"]) * hh * hh * sc, ly * sc)
	var col: Color
	var r := randf()
	if se == "spring" and not burst:
		col = PETALS[randi() % 4]
	elif se == "autumn" and r < 0.12:
		col = DRY[randi() % 3]
	elif se == "autumn" and r < 0.2:
		var g := _ramp(T["kind"], "summer")[3 + randi() % 2]
		col = Color(g.x, g.y, g.z)
	else:
		var rp := _ramp(T["kind"], "summer" if se == "spring" else ("autumn" if se == "winter" else se))
		var v: Vector3 = rp[2 + randi() % 4] * (0.9 + randf() * 0.2)
		col = Color(v.x, v.y, v.z)
	var kinds := ["tumble", "tumble", "spiral", "glide", "drop"]
	var kd: String = "glide" if (se == "spring" and not burst) else kinds[randi() % kinds.size()]
	var lsz: float = (2.2 if (se == "spring" and not burst) else 3.0) * (0.7 + randf() * 0.7) * sc * 2.0
	leaves_air.append([pos, Vector2.ZERO, randf() * TAU, (randf() - 0.5) * (9.0 if kd == "spiral" else 5.0), randf() * TAU,
		randf() * TAU, kd, lsz, col, node.position.y + randf() * 46.0 - 12.0, 0.6 + randf() * 0.9])

func _leaves(dt: float) -> void:
	var i := 0
	var ws: float = W.wind_strength
	var dirx: float = W.wind_dir_x
	while i < leaves_air.size():
		var L: Array = leaves_air[i]
		var pos: Vector2 = L[0]; var vel: Vector2 = L[1]
		var w := wind_at(pos.x)
		var face := absf(cos(float(L[4])))
		var drag: float = (1.2 + 2.8 * face) * float(L[10])
		var swing: float = 40.0 * face * float(L[10])
		if L[6] == "drop":
			drag *= 0.45; swing *= 0.3
		elif L[6] == "glide":
			drag *= 1.35; swing *= 1.8
		L[4] = float(L[4]) + dt * (1.8 + 1.6 * w) * (2.2 if L[6] == "spiral" else 1.0)
		L[2] = float(L[2]) + float(L[3]) * dt
		vel.x += ((w * 18.0 * dirx) - vel.x) * drag * dt + sin(float(L[4]) + float(L[5])) * swing * dt
		if L[6] == "spiral":
			vel.x += cos(t * 5.0 + float(L[5])) * 30.0 * dt
		vel.y += (75.0 - vel.y * drag * 1.1) * dt
		pos += vel * dt
		L[0] = pos; L[1] = vel
		if pos.y >= float(L[9]) or not view.has_point(pos):
			leaves_air.remove_at(i)
			if pos.y >= float(L[9]) and view.has_point(pos):
				if leaves_ground.size() >= MAX_GROUND:
					leaves_ground.remove_at(0)
				var lie: float = (16.0 + randf() * 14.0) if season == 2 else (5.0 + randf() * 5.0)
				leaves_ground.append([Vector2(pos.x, float(L[9])), L[2], L[7], L[8], 0.0, lie])
			continue
		i += 1
	var j := 0
	while j < leaves_ground.size():
		var G: Array = leaves_ground[j]
		G[4] = float(G[4]) + dt
		if ws > 1.6 and randf() < dt * 0.6:            # skitter along the grass in strong gusts
			G[0] = (G[0] as Vector2) + Vector2(wind_at((G[0] as Vector2).x) * dirx * (1.0 + randf() * 3.0), 0)
		if float(G[4]) > float(G[5]) + 1.5:
			leaves_ground.remove_at(j)
			continue
		j += 1
	air.visible_instance_count = leaves_air.size()
	for k in leaves_air.size():
		var L: Array = leaves_air[k]
		var s: float = L[7]
		var xf := Transform2D(float(L[2]), Vector2(s * maxf(0.15, absf(cos(float(L[4])))) * 1.6, s), 0.0, L[0])
		air.set_instance_transform_2d(k, xf)
		air.set_instance_color(k, L[8])
	ground.visible_instance_count = leaves_ground.size()
	for k in leaves_ground.size():
		var G: Array = leaves_ground[k]
		var s: float = G[2]
		var c: Color = G[3]
		c.a = clampf(1.0 - maxf(0.0, float(G[4]) - float(G[5])) / 1.5, 0.0, 1.0)
		ground.set_instance_transform_2d(k, Transform2D(float(G[1]), Vector2(s * 1.6, s * 0.62), 0.0, G[0]))
		ground.set_instance_color(k, c)
