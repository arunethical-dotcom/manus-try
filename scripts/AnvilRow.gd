extends Node2D
## Anvil Row test map (scenes/AnvilRow.tscn): the smiths' district from the city plan, on its own until the city map
## is joined to the castle. Built from data/anvil_row.json (tools/anvil_row_layout.py, tools/anvil_row_ground.py):
## ground chunks, the buildings (2x painted sprites, linear filtering), Kael's plot with its wall and fences, river and
## edge collision, and Kael. Buildings, plot props and Kael are children of one y-sorted node, each at its ground line.
## A building fades to 0.35 while Kael stands behind it (between the sprite's top and the footprint's back edge).
## Run it on its own: open the scene and press F6, or  godot --path . res://scenes/AnvilRow.tscn
## Test hooks (after --):  --pos=x,y  --walk=up|down|left|right  --frames=N  --shot=/path.png  --zoom=z

const FADE_TO := 0.35
const FADE_TIME := 0.2
const DIR := "res://art/game/anvil_row/"

var D: Dictionary
var depth: Node2D
var player: CharacterBody2D
var fades: Array = []                 # [sprite, Rect2]
var args := {}
var frame := 0

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	_inputs()
	D = JSON.parse_string(FileAccess.get_file_as_string("res://data/anvil_row.json"))
	_ground()
	depth = Node2D.new(); depth.name = "Depth"; depth.y_sort_enabled = true; depth.z_index = 3
	add_child(depth)
	_buildings()
	_plot()
	_collision()
	_player()

func _inputs() -> void:
	var map := {
		"move_up": [KEY_W, KEY_UP], "move_down": [KEY_S, KEY_DOWN],
		"move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"run": [KEY_SHIFT], "interact": [KEY_E], "attack": [KEY_SPACE],
	}
	for act in map:
		if not InputMap.has_action(act):
			InputMap.add_action(act)
			for k in map[act]:
				var e := InputEventKey.new(); e.physical_keycode = k
				InputMap.action_add_event(act, e)

func _ground() -> void:
	var g := Node2D.new(); g.name = "Ground"; add_child(g)
	for c in D["ground_chunks"]:
		var s := Sprite2D.new()
		s.texture = load(DIR + "ground/g_%d_%d.webp" % [int(c[0]), int(c[1])])
		s.centered = false; s.position = Vector2(c[0], c[1])
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		g.add_child(s)

func _buildings() -> void:
	for b in D["buildings"]:
		var h := Node2D.new()
		h.name = "%s_%d_%d" % [b["sprite"].get_basename(), int(b["x"]), int(b["y"])]
		h.position = Vector2(b["x"], b["y"])             # base-left corner of the footprint, on the ground line
		var s := Sprite2D.new()
		s.texture = load(DIR + b["sprite"])
		s.centered = false; s.scale = Vector2(0.5, 0.5)
		s.offset = Vector2(-28, -float(b["base"]) * 2.0)  # eaves 14 world px left of the footprint
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		h.add_child(s)
		var body := StaticBody2D.new()
		var cs := CollisionShape2D.new(); var rs := RectangleShape2D.new()
		rs.size = Vector2(b["fw"], b["fd"]); cs.shape = rs
		cs.position = Vector2(float(b["fw"]) / 2.0, -float(b["fd"]) / 2.0)
		body.add_child(cs); h.add_child(body)
		depth.add_child(h)
		var f: Array = b["fade"]
		fades.append([s, Rect2(f[0], f[1], f[2] - f[0], f[3] - f[1])])

func _strip(tex: Texture2D, from: Vector2, length: float, block: float) -> void:
	## a horizontal run of a 2x texture tiled across, standing on the line y = from.y
	var h := Node2D.new(); h.position = from
	var s := Sprite2D.new(); s.texture = tex; s.centered = false; s.scale = Vector2(0.5, 0.5)
	s.region_enabled = true; s.region_rect = Rect2(0, 0, length * 2.0, tex.get_height())
	s.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	s.offset = Vector2(0, -tex.get_height())
	h.add_child(s)
	if block > 0:
		_wall(h, Rect2(0, -block, length, block))
	depth.add_child(h)

func _wall(parent: Node, r: Rect2) -> void:
	var body := StaticBody2D.new(); var cs := CollisionShape2D.new(); var rs := RectangleShape2D.new()
	rs.size = r.size; cs.shape = rs; cs.position = r.position + r.size / 2.0
	body.add_child(cs); parent.add_child(body)

func _plot() -> void:
	## Kael's plot: low stone wall along Strand Road with the gate gap, wattle fence along the back and stakes down
	## the sides (guide section 2)
	var k: Dictionary = D["kael_plot"]
	var o := Vector2(k["x"], k["y"]); var w: float = k["w"]; var d: float = k["d"]
	var g0: float = k["gate"][0]; var g1: float = k["gate"][1]
	var stone: Texture2D = load(DIR + "wall_stone.png")
	var wattle: Texture2D = load(DIR + "fence_wattle.png")
	var stake: Texture2D = load(DIR + "fence_stake.png")
	_strip(stone, o, g0, 6)
	_strip(stone, o + Vector2(g1, 0), w - g1, 6)
	_strip(wattle, o + Vector2(0, -d), w, 5)
	for sx in [0.0, w]:
		var y := -d + 22.0
		while y < -4.0:
			var h := Node2D.new(); h.position = o + Vector2(sx, y)
			var s := Sprite2D.new(); s.texture = stake; s.centered = false; s.scale = Vector2(0.5, 0.5)
			s.offset = Vector2(-5, -stake.get_height()); s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
			h.add_child(s); depth.add_child(h)
			y += 22.0
		var side := Node2D.new(); add_child(side)
		_wall(side, Rect2(o.x + sx - 3, o.y - d, 6, d))

func _collision() -> void:
	var sz: Array = D["size"]
	var edges := Node2D.new(); edges.name = "Edges"; add_child(edges)
	_wall(edges, Rect2(-100, -100, sz[0] + 200, 100)); _wall(edges, Rect2(-100, sz[1], sz[0] + 200, 100))
	_wall(edges, Rect2(-100, 0, 100, sz[1])); _wall(edges, Rect2(sz[0], 0, 100, sz[1]))
	for poly in D["river"]:
		var body := StaticBody2D.new(); var cp := CollisionPolygon2D.new()
		var pts := PackedVector2Array()
		for p in poly: pts.append(Vector2(p[0], p[1]))
		cp.polygon = pts; body.add_child(cp); edges.add_child(body)

func _player() -> void:
	player = CharacterBody2D.new(); player.name = "Kael"
	player.set_script(load("res://scripts/Player.gd"))
	var sp := Sprite2D.new(); sp.name = "Sprite"; sp.texture = load("res://art/game/kael3/idle.png")
	sp.hframes = 12; sp.vframes = 4; sp.centered = false; sp.offset = Vector2(-32, -46)
	player.add_child(sp)
	var cs := CollisionShape2D.new(); var rs := RectangleShape2D.new(); rs.size = Vector2(12, 6)
	cs.shape = rs; cs.position = Vector2(0, -3); player.add_child(cs)
	var cam := Camera2D.new(); cam.name = "Cam"; cam.position = Vector2(0, -14)
	var sz: Array = D["size"]
	cam.limit_left = 0; cam.limit_top = 0; cam.limit_right = int(sz[0]); cam.limit_bottom = int(sz[1])
	if args.has("zoom"): cam.zoom = Vector2.ONE * float(args["zoom"])
	player.add_child(cam)
	var k: Dictionary = D["kael_plot"]
	player.position = Vector2(k["x"] + k["house_door"][0], k["y"] + k["house_door"][1] + 26)
	if args.has("pos"):
		var q := str(args["pos"]).split(",")
		player.position = Vector2(float(q[0]), float(q[1]))
	player.collision_mask = 1
	depth.add_child(player)
	if args.has("walk"):
		Input.action_press("move_" + str(args["walk"]))

func _physics_process(dt: float) -> void:
	var p := player.global_position
	var step := (1.0 - FADE_TO) / FADE_TIME * dt
	for f in fades:
		var s: Sprite2D = f[0]
		var target := FADE_TO if (f[1] as Rect2).has_point(p) else 1.0
		if not is_equal_approx(s.modulate.a, target):
			s.modulate.a = move_toward(s.modulate.a, target, step)
	frame += 1
	if args.has("shot") and frame == int(args.get("frames", "30")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(str(args["shot"]))
		get_tree().quit()
