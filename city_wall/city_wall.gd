@tool
extends Node2D
## Builds the measured city wall from city_wall.json.
## Keep this node at (0, 0): all coordinates are world pixels (1 map px = 10 world px).

@export_dir var folder := "res://city_wall"
@export var player_group := "player"
@export var fade_alpha := 0.35
@export var gates_closed := false
@export var weathering := false
@export_range(0.0, 2.0) var weathering_amount := 1.0
@export var rebuild := false:
	set(value):
		if value and is_inside_tree():
			build()

const H_CORBEL := 154.0

var _slots := {}
var _damp := FastNoiseLite.new()
var _info: Dictionary
var _cache := {}

func _ready() -> void:
	y_sort_enabled = true
	build()

func build() -> void:
	_damp.frequency = 0.0016
	for child in get_children():
		remove_child(child)
		child.queue_free()
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/city_wall.json"))
	_info = JSON.parse_string(FileAccess.get_file_as_string(folder + "/textures.json"))
	for piece in data["pieces"]:
		_piece(piece)
	for tower in data["towers"]:
		var sprite := _sprite(tower["sprite"], _v(tower["pos"]))
		var top: float = -float(_info["sprites"][tower["sprite"]]["offset"][1]) * 0.5
		var left := -70.0
		var right := 70.0
		if tower["sprite"] == "gate_great":
			left = 0.0
			right = 440.0
		_fade_area(sprite, PackedVector2Array([Vector2(left, -top + 40), Vector2(right, -top + 40),
				Vector2(right, -60), Vector2(left, -60)]), 2.0)
		if gates_closed and tower["sprite"] == "gate_great":
			_close_gate(_v(tower["pos"]))
	for merlon in data["merlons"]:
		var m := _sprite("wall_merlon", _v(merlon["pos"]) + Vector2(0, 1))
		m.offset.y -= float(merlon["lift"]) * 2.0
	for link in data["chain"]:
		_sprite("chain_float", _v(link))
	_solids(data["solids"])

func _v(a: Array) -> Vector2:
	return Vector2(a[0], a[1])

func _points(a: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in a:
		out.append(_v(p))
	return out

func _load(texture_name: String) -> Texture2D:
	if not _cache.has(texture_name):
		_cache[texture_name] = load("%s/%s.png" % [folder, texture_name])
	return _cache[texture_name]

func _sprite(sprite_name: String, at: Vector2) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = _load(sprite_name)
	s.centered = false
	s.scale = Vector2(0.5, 0.5)
	s.offset = _v(_info["sprites"][sprite_name]["offset"])
	s.position = at
	s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(s)
	return s

func _piece(piece: Dictionary) -> void:
	var node := Node2D.new()
	node.position = _v(piece["pos"])
	add_child(node)
	for quad in piece["polys"]:
		var poly := Polygon2D.new()
		poly.texture = _load(quad["tex"])
		poly.polygon = _points(quad["pts"])
		poly.uv = _points(quad["uv"])
		poly.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		poly.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		node.add_child(poly)
	if weathering:
		_weather(node, piece)
	for edge in piece["coping"]:
		for style in [[11.0, Color("#8a5a28")], [8.0, Color("#fde1aa")]]:
			var line := Line2D.new()
			line.points = _points(edge)
			line.width = style[0]
			line.default_color = style[1]
			node.add_child(line)
	if piece["fade"].size() > 0:
		_fade_area(node, _points(piece["fade"]), 1.0)

## Moss, stains, cracks and repairs. All decals of one section are one node
## reading one small sheet, so they cost almost no memory.
func _weather(node: Node2D, piece: Dictionary) -> void:
	if _slots.is_empty():
		_slots = JSON.parse_string(FileAccess.get_file_as_string(folder + "/decals.json"))
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(str(piece["pos"]))
	var verts := PackedVector2Array()
	var uvs := PackedVector2Array()
	var shapes := []
	# add(name, corner positions: top-left, top-right, bottom-right, bottom-left)
	var add := func(slot: String, c: Array, mirror := false) -> void:
		var r: Array = _slots[slot]
		var u0: float = r[0] * 2.0
		var v0: float = r[1] * 2.0
		var u1: float = (r[0] + r[2]) * 2.0
		var v1: float = (r[1] + r[3]) * 2.0
		if mirror:
			var t := u0
			u0 = u1
			u1 = t
		var n := verts.size()
		verts.append_array(PackedVector2Array(c))
		uvs.append_array(PackedVector2Array([Vector2(u0, v0), Vector2(u1, v0), Vector2(u1, v1), Vector2(u0, v1)]))
		shapes.append(PackedInt32Array([n, n + 1, n + 2, n + 3]))

	for quad in piece["polys"]:
		var pts: Array = quad["pts"]
		if quad["tex"] == "wall_walk":
			# only steep runs show a wide walk: a little moss down its middle
			if piece["angle_deg"] > 60.0 and rng.randf() < 0.3 * weathering_amount:
				var a := _v(pts[0]).lerp(_v(pts[1]), rng.randf())
				var b := _v(pts[3]).lerp(_v(pts[2]), rng.randf())
				var p := a.lerp(b, rng.randf_range(0.35, 0.65))
				add.call("walkmoss", [p + Vector2(-18, -9), p + Vector2(18, -9), p + Vector2(18, 9), p + Vector2(-18, 9)])
			continue
		if quad["tex"] != "wall_outer" and quad["tex"] != "wall_inner":
			continue
		var p0 := _v(pts[0])
		var p1 := _v(pts[1])
		var run := absf(p1.x - p0.x)
		if run < 4.0:
			continue
		var flat: bool = piece["angle_deg"] <= 60.0
		# a quad "w" wide centred at fraction t of the section, "low" to "high" above the ground line
		var at := func(t: float, w: float, low: float, high: float) -> Array:
			var half := w * 0.5 / run
			var a := p0.lerp(p1, t - half)
			var b := p0.lerp(p1, t + half)
			return [a + Vector2(0, -high), b + Vector2(0, -high), b + Vector2(0, -low), a + Vector2(0, -low)]
		var room := func(w: float) -> float:
			var half := minf(w * 0.5 / run, 0.5)
			return rng.randf_range(half, 1.0 - half)
		# soft contact shade where stone meets soil (ambient, not a sun shadow)
		add.call("ao", at.call(0.5, run, -13.0, 11.0))
		if flat:
			# repairs and cracks sit on solid stone: between the arrow slits of the outer face
			var gap_t := -1.0
			if quad["tex"] == "wall_outer":
				var ua: float = quad["uv"][0][0] / 2.0
				var ub: float = quad["uv"][1][0] / 2.0
				var gap := ceilf(minf(ua, ub) / 128.0) * 128.0
				if gap < maxf(ua, ub) and fmod(gap, 512.0) != 0.0:
					gap_t = (gap - ua) / (ub - ua)
			if gap_t >= 0.0 and rng.randf() < 0.30 * weathering_amount:
				var w := minf(rng.randf_range(48.0, 72.0), run)
				var low := rng.randf_range(48.0, 80.0)
				add.call("patch_a" if rng.randf() < 0.5 else "patch_b", at.call(gap_t, w, low, low + w * 0.72))
			elif gap_t >= 0.0 and rng.randf() < 0.15 * weathering_amount:
				add.call("crack", at.call(gap_t, minf(34.0, run), 34.0, 124.0), rng.randf() < 0.5)
			if rng.randf() < 0.55 * weathering_amount:
				var w := minf(30.0, run)
				add.call("stain_a" if rng.randf() < 0.5 else "stain_b", at.call(room.call(w), w, rng.randf_range(50.0, 80.0), H_CORBEL), rng.randf() < 0.5)
			if rng.randf() < 0.09 * weathering_amount:
				var w := minf(70.0, run)
				add.call("creeper", at.call(room.call(w), w, -4.0, rng.randf_range(80.0, 130.0)), rng.randf() < 0.5)
		# growth gathers in damp clumps: long bare stretches, then thick ones
		var damp := _damp.get_noise_2d(node.position.x, node.position.y) * 1.8 + 0.35
		damp = clampf(damp, 0.0, 1.0) * weathering_amount
		if rng.randf() < 0.8 * damp:
			var w := minf(rng.randf_range(44.0, 96.0), run)
			add.call("moss_a" if rng.randf() < 0.5 else "moss_b", at.call(room.call(w), w, -3.0, w * rng.randf_range(0.3, 0.46)), rng.randf() < 0.5)
		for i in 2:
			if rng.randf() < 0.55 * damp:
				var w := minf(rng.randf_range(26.0, 52.0), run)
				add.call("tuft_a" if rng.randf() < 0.5 else "tuft_b", at.call(room.call(w), w, -12.0, rng.randf_range(0.0, 8.0)), rng.randf() < 0.5)

	if verts.is_empty():
		return
	var decals := Polygon2D.new()
	decals.texture = _load("wall_decals")
	decals.polygon = verts
	decals.uv = uvs
	decals.polygons = shapes
	decals.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	node.add_child(decals)

## Fades "target" while the player is behind it.
func _fade_area(target: Node2D, points: PackedVector2Array, inverse_scale: float) -> void:
	if Engine.is_editor_hint():
		return
	var area := Area2D.new()
	var shape := CollisionPolygon2D.new()
	var local := PackedVector2Array()
	for p in points:
		local.append(p * inverse_scale)  # sprites are scaled 0.5
	shape.polygon = local
	area.add_child(shape)
	target.add_child(area)
	area.body_entered.connect(_on_body.bind(target, fade_alpha))
	area.body_exited.connect(_on_body.bind(target, 1.0))

func _on_body(body: Node2D, target: Node2D, alpha: float) -> void:
	if not body.is_in_group(player_group):
		return
	if alpha < 1.0 and body.global_position.y >= target.global_position.y:
		return  # the player is in front of it, nothing to fade
	target.create_tween().tween_property(target, "modulate:a", alpha, 0.2)

func _close_gate(at: Vector2) -> void:
	for door in ["prop_gate_door_left", "prop_gate_door_right"]:
		_sprite(door, at + Vector2(0, 1))
	var body := StaticBody2D.new()
	var shape := CollisionPolygon2D.new()
	shape.polygon = PackedVector2Array([at + Vector2(158, -54), at + Vector2(282, -54),
			at + Vector2(282, -2), at + Vector2(158, -2)])
	body.add_child(shape)
	add_child(body)

func _solids(solids: Array) -> void:
	var body := StaticBody2D.new()
	body.name = "WallCollision"
	add_child(body)
	for solid in solids:
		var shape := CollisionPolygon2D.new()
		if solid.has("circle"):
			var points := PackedVector2Array()
			for i in 16:
				var a := TAU * i / 16.0
				points.append(_v(solid["circle"]) + Vector2(cos(a), sin(a) * 0.55) * float(solid["r"]))
			shape.polygon = points
		else:
			shape.polygon = _points(solid["poly"])
		body.add_child(shape)
