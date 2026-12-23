extends Node2D
## Builds the palace wall ring from data/layout.json (written by tools/build_walls.py):
##   Ground  - TileMapLayer, 16x16 tiles (floor slab inside the ring, earth outside)      z 0
##   Shadows - baked wall shadows, 512 px chunks                                           z 1
##   Walls   - wall art, 512 px chunks                                                     z 2
##   Depth   - everything that stands on the ground, in one y-sorted group ordered by its ground line:   z 3
##             buildings (at their z_line), base grass, trees, bushes and flowers, Kael, and the ring wall cut into
##             small pieces each at its own ground line (tools/walls_v9.py, data/wall_pieces.json). The order is
##             right for every pair at all times, with nothing switching while he walks.
##   Colliders - two levels of sectioned polygons from data/layout.json (tools/build_levels.py), independent of the art:
##               layer 1 = ground (wall / tower footprints), layer 2 = wall-walk (parapets / drop-offs around the
##               battlements). Kael collides with one level at a time; E at a gate tower climbs up / down.
##   UI      - minimap (top-right, M to expand)
## Command line (after --):  --capture --out=f.png [--pos=x,y] [--frames=n] [--bigmap] [--zoom=z] [--hideui] [--hideplayer] [--nofade]
##                           --test   (collision flood-fill from the spawn)

const TILE := 16
## the city round the castle (scripts/AnvilRow.gd, data/city.json); --nocity leaves it out, the walk test runs without it
var city: Node2D
var with_city := false
## where Kael starts when the scene is one of the city's places: city map px, Vector2.ZERO = his own door; INF = the castle
@export var start_city := Vector2.INF
## baked static shadows (walls, buildings, player blob) are off: animated shadows will replace them
const STATIC_SHADOWS := false
var L: Dictionary
var player: CharacterBody2D
var grass_mat: ShaderMaterial
var sway_mats: Array = []
var walls_body: StaticBody2D
var depth: Node2D                     # the y-sorted group (see the header)
var kael_view: Sprite2D               # Kael as drawn in the depth group
var back: Array = []
var wall_chunk := {}                   # "x_y" -> [texture, material]
var sh_layer: Node2D
## CrossCode-style see-through: the whole object (tower / wall stretch / gatehouse) Kael stands behind fades
var objmap: Image
var fade_img: Image
var fade_tex: ImageTexture
var fade := PackedFloat32Array()
const FADE_SPEED := 5.0
var tex := {}
var args := {}
## level 0 = ground, 1 = on the wall-walk
var level := 0
var walk_h := 180.0
var roommap: Image
var hint: Label
var near_access := -1

func t(n: String) -> Texture2D:
	if not tex.has(n):
		tex[n] = load("res://art/game/%s.png" % n)
	return tex[n]

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var s := String(a).trim_prefix("--")
		var kv := s.split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	_inputs()
	if not args.has("capture") and not args.has("test"):
		_fit_window()
	L = JSON.parse_string(FileAccess.get_file_as_string("res://data/layout.json"))
	with_city = FileAccess.file_exists("res://data/city.json") and not args.has("nocity") and not args.has("test") and not args.has("oldground")
	_ground()
	_walls()
	depth = Node2D.new(); depth.name = "Depth"; depth.z_index = 3; depth.y_sort_enabled = true; add_child(depth)
	if with_city:
		city = Node2D.new(); city.name = "City"
		city.set_script(load("res://scripts/AnvilRow.gd"))
		city.world = self
		city.data_path = "res://data/city.json"
		add_child(city)
	# the city wall (node CityWall in the scene, city_wall/city_wall.gd at 0, 0): built by its own script, sorted here
	# with everything else that stands on the ground. Without the city there is no wall either.
	var cw := get_node_or_null("CityWall") as Node2D
	if cw:
		remove_child(cw)
		if with_city:
			depth.add_child(cw)
		else:
			cw.queue_free()
	_wall_pieces()
	_keep_exterior()
	_base_grass()
	_trees()
	_plants()
	_player()
	_clouds()
	_grade()
	var mm = load("res://scripts/Minimap.gd").new()
	mm.setup(self)
	add_child(mm)
	if args.has("mosaic") and city:
		mm.visible = false
		if args.has("zoom"): (player.get_node("Cam") as Camera2D).zoom = Vector2.ONE * float(args["zoom"])
		city._mosaic(player.get_node("Cam"))
	elif args.has("capture"):
		_capture(mm)
	elif args.has("test"):
		_test()

var bench_n := 0
var bench_t := 0.0
func _bench(dt: float) -> void:
	# --bench: average frame time over 300 frames after a 60-frame warm-up, then quit
	bench_n += 1
	if bench_n > 60:
		bench_t += dt
	if bench_n == 360:
		print("BENCH ground=%s frame_ms=%.2f fps=%.1f vram_tex_MB=%.1f static_MB=%.1f" % [
			"v2" if (ground_v2_node and ground_v2_node.visible) else "v3", bench_t / 300.0 * 1000.0, 300.0 / bench_t,
			Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0,
			Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0])
		get_tree().quit()

func _process(dt: float) -> void:
	if player == null:
		return
	_ground_cache_update()
	if args.has("bench"):
		_bench(dt)
	_flicker()
	_wind(dt)
	_cloud_view()
	if grass_mat:
		grass_mat.set_shader_parameter("player_pos", player.global_position)
		grass_mat.set_shader_parameter("player_vel", player.velocity)
	var foot := player.global_position
	var ey := foot.y + (walk_h if level == 1 else 0.0)     # ground line Kael stands on (raised on the wall-walk)
	_update_kael_view(foot, ey)
	_update_fade(foot, ey, dt)
	_update_access(foot)
	_update_keep(foot)
	_update_keep_fade(foot, dt)
	_update_spots(foot, dt)

## Kael in the depth group: a copy of his sprite, sorted by the ground line he stands on (raised on the wall-walk),
func _update_kael_view(foot: Vector2, ey: float) -> void:
	var src := player.get_node("Sprite") as Sprite2D
	var kv := kael_view
	kv.visible = src.is_visible_in_tree()
	kv.texture = src.texture; kv.hframes = src.hframes; kv.vframes = src.vframes; kv.frame = src.frame
	kv.flip_h = src.flip_h; kv.scale = src.scale; kv.modulate = player.modulate
	kv.global_position = Vector2(foot.x, ey)
	kv.offset = src.offset + src.position / src.scale - Vector2(0, (ey - foot.y) / src.scale.y)


## which objects cover Kael: sample his body; a wall pixel there whose ground line is south of his feet hides him
func _update_fade(foot: Vector2, ey: float, dt: float) -> void:
	var hide := {}
	for oy in [-2, -8, -14, -20, -26]:
		for ox in [-6, 0, 6]:
			var p := (foot + Vector2(ox, oy)) * 0.5
			var x := int(p.x); var y := int(p.y)
			if x < 0 or y < 0 or x >= objmap.get_width() or y >= objmap.get_height():
				continue
			var c := objmap.get_pixel(x, y)
			var id := int(round(c.b * 255.0))
			if id == 0:
				continue
			var g := (int(round(c.r * 255.0)) * 256 + int(round(c.g * 255.0))) * 2
			if g > ey + 1:
				hide[id] = int(hide.get(id, 0)) + 1
	# when Kael is behind any wall, ALL walls fade together (rest of the scene stays solid)
	var behind := false
	for k in hide:
		if int(hide[k]) >= 4:
			behind = true
	if level == 1 and _in_tower(foot):
		behind = true                       # inside a tower passage on the wall-walk
	if args.has("nofade"):
		behind = false                      # capture of the whole map: walls always solid
	var target := 1.0 if behind else 0.0
	var v := fade[0]
	var changed := false
	if v != target:
		v = move_toward(v, target, (1000.0 if args.has("capture") else FADE_SPEED) * dt)
		for id in range(256):
			fade[id] = v
		fade_img.fill(Color(v, 0, 0, 1))
		sh_layer.modulate.a = 1.0 - v          # the walls' ground shadows fade with them
		changed = true
	if changed:
		fade_tex.update(fade_img)

func _in_tower(foot: Vector2) -> bool:
	var x := int(foot.x * 0.5); var y := int(foot.y * 0.5)
	if x < 0 or y < 0 or x >= roommap.get_width() or y >= roommap.get_height():
		return false
	return roommap.get_pixel(x, y).r > 0.0

## access points: at every tower, E at its courtyard door climbs the tower stair onto the wall-walk (and back down)
func _update_access(foot: Vector2) -> void:
	near_access = -1
	var acc: Array = L["access"]
	for i in acc.size():
		var a: Dictionary = acc[i]
		var p: Array = a["walk"] if level == 1 else a["ground"]
		if foot.distance_to(Vector2(p[0], p[1])) < 48.0:
			near_access = i
	if hint:
		hint.visible = near_access >= 0
		hint.text = "E: climb down" if level == 1 else "E: climb onto the wall"

func set_level(lv: int) -> void:
	level = lv
	player.collision_mask = 2 if lv == 1 else 1

func _use_access() -> void:
	if near_access < 0:
		return
	var a: Dictionary = L["access"][near_access]
	var to: Array = a["ground"] if level == 1 else a["walk"]
	set_level(0 if level == 1 else 1)
	player.position = Vector2(to[0], to[1])

## Fill the screen: the 960x540 view is scaled up (fractional, aspect kept) to the window, which is sized to the
## usable screen area and maximized. (Running inside the editor's Game tab, the view scales to the tab instead.)
func _fit_window() -> void:
	var win := get_window()
	if win.mode == Window.MODE_FULLSCREEN or win.mode == Window.MODE_EXCLUSIVE_FULLSCREEN:
		return
	var scr := DisplayServer.window_get_current_screen()
	var r := DisplayServer.screen_get_usable_rect(scr)
	if r.size.x > 0 and r.size.y > 0:
		win.size = r.size
		win.position = r.position
	win.mode = Window.MODE_MAXIMIZED

var grade_rect: ColorRect
var cloud_rect: ColorRect
var cloud_vp: SubViewport
var cloud_map: ColorRect

## One wind for the whole world, as in the real atmosphere:
##  * the wind at cloud level (~1 km) carries the clouds, ~6.5 m/s; its direction wanders slowly (tens of degrees
##    over several minutes) around the prevailing heading
##  * near the ground friction slows it to ~45% and turns it ~25 deg to the left of the wind aloft (Ekman turning,
##    northern hemisphere); the grass gets this surface wind, plus its own quick turbulent flicker (in its shader)
## World scale ~15 px/m (Kael 26 px ~ 1.75 m).
const PX_PER_M := 15.0
const WIND_PREVAIL := 0.35                 # cloud-level heading, radians from +x (screen right, y down)
const WIND_ALOFT_MS := 6.5
const SURFACE_FACTOR := 0.45
const SURFACE_TURN := deg_to_rad(25.0)
var wind_t := 0.0
## the trees' wind (scripts/Trees.gd): strength (0 calm .. 1 breeze .. 2.5 gale) and the screen-x share of the heading
var wind_strength := 1.0
var wind_dir_x := 1.0
var trees: Node2D
var tree_list = null
var plants: Node2D
var cloud_drift := Vector2.ZERO
var grass_drift := Vector2.ZERO

func _wind(dt: float) -> void:
	wind_t += dt
	var t := wind_t
	var aloft := WIND_PREVAIL + 0.22 * sin(t / 340.0) + 0.10 * sin(t / 97.0 + 1.7)          # slow meander
	var speed := WIND_ALOFT_MS * PX_PER_M * (1.0 + 0.12 * sin(t / 150.0 + 0.6))
	var surface := aloft - SURFACE_TURN                                                         # left of the wind aloft
	wind_dir_x = cos(surface)
	if args.has("wind"):
		wind_strength = float(args["wind"])
	else:   # gentle weather: the breeze rises and falls over minutes
		wind_strength = speed * SURFACE_FACTOR / PX_PER_M / 2.9 * (0.8 + 0.45 * sin(t / 53.0 + 1.1) * sin(t / 131.0 + 0.4))
	cloud_drift += Vector2(cos(aloft), sin(aloft)) * speed * dt
	grass_drift += Vector2(cos(surface), sin(surface)) * speed * SURFACE_FACTOR * dt
	if cloud_map:
		(cloud_map.material as ShaderMaterial).set_shader_parameter("drift", cloud_drift)
	if grass_mat:
		grass_mat.set_shader_parameter("wind_angle", surface)
		grass_mat.set_shader_parameter("drift", grass_drift)
	for m in sway_mats:
		m.set_shader_parameter("wind_angle", surface)
		m.set_shader_parameter("drift", grass_drift)
		m.set_shader_parameter("player_pos", player.global_position)
		m.set_shader_parameter("player_vel", player.velocity)

## sunlight with drifting cumulus cloud shadows (shaders/cloud_shadows.gdshader), under the colour grade
func _clouds() -> void:
	var cl := CanvasLayer.new()
	cl.layer = 4
	add_child(cl)
	cloud_rect = ColorRect.new()
	cloud_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cloud_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	# the clouds are worked out on a tiny picture (1/16 of the screen) and stretched: they are soft, so it looks
	# the same, at a small fraction of the cost
	cloud_vp = SubViewport.new()
	cloud_vp.size = Vector2i(240, 136)
	cloud_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	cloud_vp.disable_3d = true
	add_child(cloud_vp)
	cloud_map = ColorRect.new()
	cloud_map.size = Vector2(cloud_vp.size)
	var lm := ShaderMaterial.new()
	lm.shader = load("res://shaders/cloud_light.gdshader")
	cloud_map.material = lm
	cloud_vp.add_child(cloud_map)
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/cloud_shadows.gdshader")
	m.set_shader_parameter("light_map", cloud_vp.get_texture())
	cloud_rect.material = m
	cl.add_child(cloud_rect)
	if args.has("noclouds"):
		cloud_rect.visible = false
		cloud_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED

func _cloud_view() -> void:
	if cloud_rect == null or not cloud_rect.visible:
		return
	var inv := get_viewport().get_canvas_transform().affine_inverse()
	var vs := get_viewport().get_visible_rect().size
	var o: Vector2 = inv * Vector2.ZERO
	var e: Vector2 = inv * vs
	var m := cloud_map.material as ShaderMaterial
	m.set_shader_parameter("view_origin", o)
	m.set_shader_parameter("view_size", e - o)

## colour grading over the world (below the minimap); G toggles it to compare
func _grade() -> void:
	var cl := CanvasLayer.new()
	cl.layer = 5
	add_child(cl)
	grade_rect = ColorRect.new()
	grade_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	grade_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/grade.gdshader")
	grade_rect.material = m
	cl.add_child(grade_rect)
	if args.has("nograde"):
		grade_rect.visible = false

func _unhandled_input(e: InputEvent) -> void:
	if e.is_action_pressed("interact"):
		if near_keep:
			get_tree().change_scene_to_file("res://scenes/Keep.tscn")
			return
		if near_holdfast:
			get_tree().change_scene_to_file("res://scenes/HoldfastGF.tscn")
			return
		if near_spot >= 0:
			_show_spot()
			return
		_use_access()
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_G:
		grade_rect.visible = not grade_rect.visible
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F3:
		_toggle_ground()
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F6 and trees:
		trees.next_season()                    # until the game has a calendar
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F11:
		var win := get_window()
		win.mode = Window.MODE_MAXIMIZED if win.mode == Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN

func _inputs() -> void:
	var map := {
		"move_up": [KEY_W, KEY_UP], "move_down": [KEY_S, KEY_DOWN],
		"move_left": [KEY_A, KEY_LEFT], "move_right": [KEY_D, KEY_RIGHT],
		"run": [KEY_SHIFT], "toggle_map": [KEY_M], "interact": [KEY_E], "attack": [KEY_SPACE],
	}
	for act in map:
		if not InputMap.has_action(act):
			InputMap.add_action(act)
		for k in map[act]:
			var e := InputEventKey.new()
			e.physical_keycode = k
			InputMap.action_add_event(act, e)

# ------------------------------------------------------------------ ground
func _atlas(ts: TileSet, name: String, cells: int) -> int:
	var src := TileSetAtlasSource.new()
	src.texture = t(name)
	src.texture_region_size = Vector2i(TILE, TILE)
	for y in cells:
		for x in cells:
			src.create_tile(Vector2i(x, y))
	return ts.add_source(src)

var ground_root: Node2D
# ground v3 cache: the tile ground is drawn into gc_vp around the camera only when the camera nears its edge
var gc_vp: SubViewport
var gc_cam: Camera2D
var gc_sprite: Sprite2D
var gc_live: ColorRect
var gc_world := Vector2.ZERO
var gc_rect := Rect2()          # world rect currently cached
var gc_scale := 0.0             # cache pixels per world px
var gc_frames := 0              # frames left to keep redrawing after a move (some GPUs drop a single-frame update)
const GC_MARGIN := 256.0        # world px of ground kept ready beyond the screen on each side

func _ground_cache_update() -> void:
	if gc_vp == null or not ground_v3_node or not ground_v3_node.visible:
		return
	var cam := get_viewport().get_camera_2d()
	if cam == null:
		return
	var vis := get_viewport().get_visible_rect().size / cam.zoom          # world px on screen
	var c := cam.get_screen_center_position()
	var need := Rect2(c - vis * 0.5, vis)
	if gc_frames > 0:
		gc_frames -= 1
		if gc_frames == 0:
			gc_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if gc_rect.has_area() and gc_rect.grow(-GC_MARGIN * 0.35).encloses(need):
		if not gc_sprite.visible and gc_frames == 0:
			gc_sprite.visible = true
		if gc_live:
			gc_live.visible = not gc_sprite.visible
		return
	var size := vis + Vector2(GC_MARGIN, GC_MARGIN) * 2.0
	var sc: float = clamp(cam.zoom.x * float(get_window().size.x) / get_viewport().get_visible_rect().size.x, 0.5, 2.0)
	sc = min(sc, 4096.0 / size.x, 4096.0 / size.y)
	var org := ((c - size * 0.5) / 2.0).floor() * 2.0                    # whole game pixels, so the marks never shimmer
	org = org.clamp(Vector2.ZERO, (gc_world - size).max(Vector2.ZERO))
	gc_rect = Rect2(org, size)
	gc_scale = sc
	var px := Vector2i(ceil(size.x * sc), ceil(size.y * sc))
	var resized := gc_vp.size != px
	if resized:
		gc_vp.size = px
		gc_sprite.visible = false
		if gc_live:
			gc_live.visible = true          # a new picture is blank until drawn: hide it (the frame shows the
		                                    # drawing underneath) instead of showing GPU garbage
	gc_cam.position = org
	gc_cam.zoom = Vector2(sc, sc)
	gc_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	gc_frames = 3
	gc_sprite.position = org
	gc_sprite.scale = Vector2.ONE / sc
	(gc_sprite.material as ShaderMaterial).set_shader_parameter("cache_world", size)
	(gc_sprite.material as ShaderMaterial).set_shader_parameter("cache_org", org)
var ground_v2_node: Node2D
var ground_v3_node: Node2D

func _ground() -> void:
	# ground v3 (tools/ground_v3.py, live tiles) when built; --oldground or F3 shows the painted v2 chunks to compare
	ground_root = Node2D.new()
	ground_root.name = "Ground"
	add_child(ground_root)
	var tiles_ok := FileAccess.file_exists("res://data/ground3.json") and load("res://art/game/ground3/tiles.png") is TextureLayered
	if not tiles_ok and FileAccess.file_exists("res://data/ground3.json"):
		push_error("ground v3: tiles.png is not imported as a texture array (missing tiles.png.import?) - using the old ground")
	if tiles_ok and not args.has("oldground"):
		ground_v3_node = _ground_v3()
	else:
		ground_v2_node = Node2D.new(); ground_root.add_child(ground_v2_node)
		_ground_v2(ground_v2_node)

func _toggle_ground() -> void:
	if not DirAccess.dir_exists_absolute("res://art/game/ground"):     # phone build carries only the new ground
		return
	if ground_v3_node == null and FileAccess.file_exists("res://data/ground3.json"):
		ground_v3_node = _ground_v3()
	if ground_v2_node == null:
		ground_v2_node = Node2D.new(); ground_root.add_child(ground_v2_node)
		_ground_v2(ground_v2_node)
		ground_v2_node.visible = false
	var to_v2 := not ground_v2_node.visible
	ground_v2_node.visible = to_v2
	if ground_v3_node:
		ground_v3_node.visible = not to_v2
	print("ground: ", "v2 painted chunks" if to_v2 else "v3 live tiles")

func _ground_v3() -> Node2D:
	var G: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/ground3.json"))
	var root := Node2D.new(); root.name = "GroundV3"
	ground_root.add_child(root)
	var ws := Vector2(G["world"][0], G["world"][1])
	# 1+2: tiles mixed live - drawn once into a cached picture around the camera, then shown with the wind on it
	# (--nocache draws it live every frame, for comparison)
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/ground_v3.gdshader")
	m.set_shader_parameter("tiles", load("res://art/game/ground3/tiles.png"))
	m.set_shader_parameter("ctrl_a", load("res://art/game/ground3/ctrl_a.png"))
	m.set_shader_parameter("noise_tex", load("res://art/game/ground3/noise.png"))
	m.set_shader_parameter("colour_map", load("res://art/game/ground3/colour.png"))
	if ResourceLoader.exists("res://art/game/ground3/lawn.png"):
		m.set_shader_parameter("lawn", load("res://art/game/ground3/lawn.png"))
	m.set_shader_parameter("world_size", ws)
	m.set_shader_parameter("tile_world", float(G["tile_world"]))
	for k in args:                                   # --gp_<uniform>=<value>: try ground settings without editing
		if String(k).begins_with("gp_"):
			m.set_shader_parameter(String(k).substr(3), float(args[k]))
	var base := ColorRect.new()
	base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	base.size = ws
	base.material = m
	if with_city:
		base.free()                       # the city's ground map carries the castle's grass too: one ground, no seam
	elif args.has("nocache"):
		root.add_child(base)
		base.visible = not args.has("nobase")
	else:
		gc_live = base.duplicate()        # drawn only while the cached picture is being made
		gc_live.material = m
		root.add_child(gc_live)
		gc_vp = SubViewport.new()
		gc_vp.disable_3d = true
		gc_vp.transparent_bg = false
		gc_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		root.add_child(gc_vp)
		gc_vp.add_child(base)
		gc_cam = Camera2D.new()
		gc_cam.anchor_mode = Camera2D.ANCHOR_MODE_FIXED_TOP_LEFT
		gc_vp.add_child(gc_cam)
		gc_sprite = Sprite2D.new()
		gc_sprite.centered = false
		gc_sprite.texture = gc_vp.get_texture()
		gc_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		var wm := ShaderMaterial.new()
		wm.shader = load("res://shaders/ground_cache_wind.gdshader")
		wm.set_shader_parameter("ctrl_a", load("res://art/game/ground3/ctrl_a.png"))
		wm.set_shader_parameter("colour_map", load("res://art/game/ground3/colour.png"))
		if ResourceLoader.exists("res://art/game/ground3/blades.png"):
			wm.set_shader_parameter("blades", load("res://art/game/ground3/blades.png"))
			wm.set_shader_parameter("bend", load("res://art/game/ground3/bend.png"))
		wm.set_shader_parameter("world_size", ws)
		gc_sprite.material = wm
		gc_sprite.visible = false
		sway_mats.append(wm)
		root.add_child(gc_sprite)
		gc_world = ws
	# 3: hand-painted patches
	for p in G["patches"]:
		var sp := Sprite2D.new()
		sp.texture = load("res://art/game/ground3/" + String(p["tex"]))
		sp.position = Vector2(p["pos"][0], p["pos"][1])
		sp.rotation = float(p["rot"])
		sp.flip_h = int(p["flip"]) == 1
		sp.scale = Vector2.ONE * float(p["scale"])
		sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		root.add_child(sp)
	# 5: paving, only where there is some
	var pc: float = float(G["pave_chunk"])
	for c in G["pave"]:
		var ps := Sprite2D.new()
		ps.texture = load("res://art/game/ground3/pave_%d_%d.webp" % [int(c[0]), int(c[1])])
		ps.centered = false
		ps.position = Vector2(c[0], c[1])
		ps.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		root.add_child(ps)
	# 4: scatter, one MultiMesh (land-only build: none)
	if (G["scatter"] as Array).is_empty():
		return root
	var rects: Array = G["rects"]
	var kinds: Array = G["kind"]
	var inst: Array = G["scatter"]
	var quad := ArrayMesh.new()
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = PackedVector2Array([Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)])
	arr[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)])
	quad.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_2D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = quad
	mm.instance_count = inst.size()
	const SWAY := [1.0, 1.0, 0.0, 0.0, 0.6]          # tufts, tall grass, pebbles, leaves, low plants
	for i in inst.size():
		var v: Array = inst[i]
		var r: Array = rects[int(v[2])]
		var w: float = float(r[2]) * 0.25          # sheet items are drawn ~2x the size the example uses
		var h: float = float(r[3]) * 0.25
		var flip := int(v[3]) == 1
		var x0: float = float(v[0]) + (w * 0.5 if flip else -w * 0.5)
		mm.set_instance_transform_2d(i, Transform2D(Vector2(-w if flip else w, 0), Vector2(0, h), Vector2(x0, float(v[1]) - h)))
		mm.set_instance_custom_data(i, Color(r[0], r[1], r[2], r[3]))
		mm.set_instance_color(i, Color(v[4], v[5], v[6], SWAY[int(kinds[int(v[2])])]))
	var mi := MultiMeshInstance2D.new()
	mi.multimesh = mm
	mi.texture = load("res://art/game/ground3/scatter.png")
	mi.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var sm := ShaderMaterial.new()
	sm.shader = load("res://shaders/scatter_v3.gdshader")
	sm.set_shader_parameter("atlas_size", Vector2(G["atlas_size"][0], G["atlas_size"][1]))
	mi.material = sm
	sway_mats.append(sm)
	root.add_child(mi)
	mi.visible = not args.has("noscatter")
	return root

func _ground_v2(g: Node2D) -> void:
	# stage 2: painted ground (tools/build_ground.py) in 1024 px chunks
	# living wind on the grass (shaders/grass_wind.gdshader), with grass pushed aside around Kael
	if ResourceLoader.exists("res://art/game/ground/sway_mask.png"):
		grass_mat = ShaderMaterial.new()
		grass_mat.shader = load("res://shaders/grass_wind.gdshader")
		grass_mat.set_shader_parameter("sway_mask", load("res://art/game/ground/sway_mask.png"))
		grass_mat.set_shader_parameter("world_size", Vector2(L["world"][0], L["world"][1]))
		grass_mat.set_shader_parameter("chunk_world", float(L.get("ground_chunk", 1024)))
	for c in L["ground_chunks"]:
		var sp := Sprite2D.new()
		sp.texture = load("res://art/game/ground/g_%d_%d.webp" % [int(c[0]), int(c[1])])
		sp.centered = false
		sp.position = Vector2(c[0], c[1])
		var cs: float = float(L.get("ground_chunk", 1024))
		var ts: Vector2 = sp.texture.get_size()
		if ts.x > cs + 1:                       # ground v2 chunks are stored at 2x for full screen detail
			sp.scale = Vector2(cs / ts.x, cs / ts.x)
		if grass_mat:
			sp.material = grass_mat
		g.add_child(sp)

func _rect_col(body: Node, r: Rect2) -> void:
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new()
	rs.size = r.size
	cs.shape = rs
	cs.position = r.position + r.size * 0.5
	body.add_child(cs)

# ------------------------------------------------------------------ walls
func _walls() -> void:
	sh_layer = Node2D.new(); sh_layer.name = "Shadows"; sh_layer.z_index = 1; add_child(sh_layer)
	var w_layer := Node2D.new(); w_layer.name = "Walls"; w_layer.z_index = 2; add_child(w_layer)
	objmap = Image.new()
	objmap.load_png_from_buffer(FileAccess.get_file_as_bytes("res://data/objmap.bin"))   # PNG data, kept un-imported
	fade.resize(256)
	fade_img = Image.create(256, 1, false, Image.FORMAT_RGBA8)
	fade_img.fill(Color(0, 0, 0, 1))
	fade_tex = ImageTexture.create_from_image(fade_img)
	var back_shader: Shader = load("res://shaders/wall_back.gdshader")
	for c in L["chunks"]:
		var pos := Vector2(c["x"], c["y"])
		var id := "%d_%d" % [int(c["x"]), int(c["y"])]
		if STATIC_SHADOWS and c.has("shadow"):
			sh_layer.add_child(_chunk_sprite(t("walls/shadow_" + id), pos))
		if c.has("wall"):
			# the HD wall (1024 px per 512 world px) when it is there, else the old one
			var wt: Texture2D = t("walls/hd/wall_" + id) if ResourceLoader.exists("res://art/game/walls/hd/wall_%s.png" % id) else t("walls/wall_" + id)
			var bm := ShaderMaterial.new()
			bm.shader = back_shader
			bm.set_shader_parameter("depth_tex", t("walls/depth_" + id))
			bm.set_shader_parameter("fade_tex", fade_tex)
			wall_chunk[id] = [wt, bm]
			if not FileAccess.file_exists("res://data/wall_pieces.json"):    # an old ring: whole chunks under everything
				var bs := _chunk_sprite(wt, pos)
				bs.material = bm
				w_layer.add_child(bs)
				back.append(bs)
	roommap = Image.new()
	roommap.load_png_from_buffer(FileAccess.get_file_as_bytes("res://data/roommap.bin"))
	walk_h = float(L.get("walk_height", 180))
	walls_body = _collider_level("GroundColliders", L["colliders"]["ground"], 1)
	_collider_level("WallWalkColliders", L["colliders"]["walk"], 2)
	var ws: Array = L["world"]
	for e in [] if with_city else [Rect2(-64, -64, ws[0] + 128, 64), Rect2(-64, ws[1], ws[0] + 128, 64), Rect2(-64, 0, 64, ws[1]), Rect2(ws[0], 0, 64, ws[1])]:
		_rect_col(walls_body, e)

## one StaticBody2D per level, one CollisionPolygon2D per section (tower / wall stretch piece)
func _collider_level(nm: String, secs: Array, layer_bit: int) -> StaticBody2D:
	var body := StaticBody2D.new()
	body.name = nm
	body.collision_layer = layer_bit
	body.collision_mask = 0
	add_child(body)
	for sec in secs:
		var cp := CollisionPolygon2D.new()
		cp.name = String(sec["sec"])
		var pts := PackedVector2Array()
		for q in sec["poly"]:
			pts.append(Vector2(q[0], q[1]))
		cp.polygon = pts
		body.add_child(cp)
	return body

func _chunk_sprite(tx: Texture2D, pos: Vector2) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tx
	s.centered = false
	s.position = pos
	if tx and tx.get_width() > 512:            # HD chunk: same 512 world px, more detail
		s.scale = Vector2.ONE * (512.0 / tx.get_width())
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	return s

# ------------------------------------------------------------------ Kael
func _player() -> void:
	player = CharacterBody2D.new()
	player.name = "Kael"
	player.set_script(load("res://scripts/Player.gd"))
	var sh := Sprite2D.new(); sh.name = "Shadow"; sh.texture = load("res://art/game/kael3/shadow.png"); sh.position = Vector2(0, -5); sh.visible = STATIC_SHADOWS
	player.add_child(sh)
	var sp := Sprite2D.new(); sp.name = "Sprite"; sp.texture = load("res://art/game/kael3/idle.png"); sp.hframes = 12; sp.vframes = 4
	sp.centered = false; sp.offset = Vector2(-32, -46)
	player.add_child(sp)
	var cs := CollisionShape2D.new()
	var rs := RectangleShape2D.new(); rs.size = Vector2(12, 6)
	cs.shape = rs; cs.position = Vector2(0, -3)
	player.add_child(cs)
	var cam := Camera2D.new(); cam.name = "Cam"; cam.position = Vector2(0, -14)
	var ws: Array = L["world"]
	cam.limit_left = 0; cam.limit_top = 0; cam.limit_right = int(ws[0]); cam.limit_bottom = int(ws[1])
	if city:
		cam.limit_left = int(city.position.x); cam.limit_top = int(city.position.y)
		cam.limit_right = int(city.position.x + city.D["size"][0]); cam.limit_bottom = int(city.position.y + city.D["size"][1])
	player.add_child(cam)
	var sp0: Array = L["spawn"]
	player.position = Vector2(sp0[0], sp0[1])
	if city and start_city != Vector2.INF:
		player.position = city.place(start_city)
	if Engine.has_meta("from_holdfast"):
		Engine.remove_meta("from_holdfast")
		player.position = HOLDFAST_DOOR + Vector2(90, 0)   # on the drawbridge, walking out
	if Engine.has_meta("from_keep") and keep_sprite:
		Engine.remove_meta("from_keep")
		player.position = keep_door + Vector2(0, 40)
	player.z_index = 3
	sp.self_modulate.a = 0.0                     # drawn by kael_view in the depth group instead
	kael_view = Sprite2D.new(); kael_view.name = "KaelView"; kael_view.centered = false
	depth.add_child(kael_view)
	player.add_to_group("player")
	player.collision_layer = 1 if with_city else 0     # layer 1: the city wall's fade areas look for him there
	player.collision_mask = 1
	add_child(player)
	if city:
		city.player = player
	var hl := CanvasLayer.new(); hl.layer = 11; add_child(hl)
	hint = Label.new()
	hint.add_theme_font_size_override("font_size", 14)
	hint.add_theme_color_override("font_outline_color", Color.BLACK)
	hint.add_theme_constant_override("outline_size", 4)
	hint.position = Vector2(400, 500)
	hint.visible = false
	hl.add_child(hint)

# ------------------------------------------------------------------ evidence + test hooks
func _capture(mm) -> void:
	if args.has("pos"):
		var q := str(args["pos"]).split(",")
		player.position = Vector2(float(q[0]), float(q[1]))
	if args.has("city") and city:                    # --city=x,y: a place on the city map
		var q := str(args["city"]).split(",")
		player.position = city.place(Vector2(float(q[0]), float(q[1])))
	if args.has("level"):
		set_level(int(args["level"]))
	if args.has("zoom"):
		var z := float(args["zoom"])
		(player.get_node("Cam") as Camera2D).zoom = Vector2(z, z)
		var c := player.get_node("Cam") as Camera2D
		c.limit_left = -100000; c.limit_top = -100000; c.limit_right = 100000; c.limit_bottom = 100000
	if args.has("hideui"):
		mm.visible = false
	if args.has("bigmap"):
		mm.toggle()
	if args.has("hideplayer"):
		player.get_node("Sprite").visible = false
		player.get_node("Shadow").visible = false
	if args.has("walk"):                           # --walk=up|down|left|right: hold that direction for all frames
		Input.action_press("move_" + str(args["walk"]))
	for i in int(args.get("frames", "8")):
		await get_tree().physics_frame
		await get_tree().process_frame
	if args.has("use") and near_spot >= 0:         # --use: press E at a garden spot
		_show_spot()
		for i in 4: await get_tree().process_frame
	if args.has("walk"):
		print("WALKED_TO ", player.position)
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png(str(args.get("out", "/tmp/cap.png")))
	print("CAPTURED ", args.get("out"), " ", img.get_size())
	get_tree().quit()

## Flood fill over the real collision (Kael's 12x6 box, 8 px steps): ground level from the spawn, wall-walk level
## from the first access point. Checks the gates, the inside, the access points and the whole wall-walk loop.
func _flood(start: Vector2, mask: int) -> Dictionary:
	var space := get_world_2d().direct_space_state
	var q := PhysicsShapeQueryParameters2D.new()
	var rs := RectangleShape2D.new(); rs.size = Vector2(12, 6)
	q.shape = rs
	q.collision_mask = mask
	var seen := {}
	var queue: Array[Vector2i] = [Vector2i(0, 0)]
	seen[Vector2i(0, 0)] = true
	var ws: Array = L["world"]
	while not queue.is_empty():
		var c: Vector2i = queue.pop_back()
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var nc: Vector2i = c + d
			if seen.has(nc):
				continue
			var p := start + Vector2(nc) * 8.0
			if p.x < 0 or p.y < 0 or p.x > ws[0] or p.y > ws[1]:
				continue
			q.transform = Transform2D(0, p + Vector2(0, -3))
			if space.intersect_shape(q, 1).is_empty():
				seen[nc] = true
				queue.append(nc)
	return seen

func _near(seen: Dictionary, start: Vector2, bp: Vector2) -> float:
	var best := 1e9
	for c in seen:
		best = minf(best, (start + Vector2(c) * 8.0).distance_to(bp))
	return best

func _test() -> void:
	await get_tree().physics_frame
	await get_tree().physics_frame
	var fails := 0
	var start := player.position
	var seen := _flood(start, 1)
	var gs: Dictionary = L["gates"]
	var sg: Array = gs["south"]
	var ins: Array = L["inside"]
	var places := {
		"ground: spawn (outside south gate)": Vector2(L["spawn"][0], L["spawn"][1]),
		"ground: south gate passage": Vector2(sg[0], sg[1] - 30),
		"ground: inside the ring": Vector2(ins[0], ins[1]),
	}
	if gs.has("north"):                       # the v9 ring has one gate (south); older rings had a north one too
		var ng: Array = gs["north"]
		places["ground: north gate passage"] = Vector2(ng[0], ng[1] - 20)
		places["ground: outside, north of the north gate"] = Vector2(ng[0], ng[1] - 400)
	var acc: Array = L["access"]
	for i in acc.size():
		places["ground: access point %d (tower %s)" % [i, str(acc[i]["tower"])]] = Vector2(acc[i]["ground"][0], acc[i]["ground"][1])
	# every path end (building doors, yards) and the garden must be reachable too
	if FileAccess.file_exists("res://data/paths.json"):
		for P in JSON.parse_string(FileAccess.get_file_as_string("res://data/paths.json")):
			var pts: Array = P["points"]
			places["path end: %s" % P["name"]] = Vector2(pts[-1][0], pts[-1][1])
			places["path start: %s" % P["name"]] = Vector2(pts[0][0], pts[0][1])
	for g in [["gate", 7617, 2530], ["fountain front", 7617, 2200], ["pavilion terrace", 7617, 1735], ["oak lawn", 7142, 1890], ["west seat", 7064, 2190],
			["east seat", 7212, 2190], ["rose walk", 7100, 2390], ["Hand's cabinet", 8150, 2436], ["weeping tree", 8150, 1884], ["listening place", 8150, 2276],
			["Hand's walk", 8452, 1900], ["wicket", 8482, 2330], ["postern", 8424, 1484], ["gardener's door", 6768, 1911], ["orchard", 6600, 1740]]:
		places["garden: %s" % g[0]] = Vector2(g[1], g[2])
	for k in places:
		var d := _near(seen, start, places[k])
		var ok := d < 40.0
		if not ok:
			fails += 1
		print("%s  %s  (nearest reachable %.0f px)" % ["PASS" if ok else "FAIL", k, d])
	print("ground reachable cells: ", seen.size())
	# wall-walk level: one walk per wall half (the gatehouses between the halves are not built yet)
	var w0 := Vector2(acc[0]["walk"][0], acc[0]["walk"][1])
	var seen1 := _flood(w0, 2)
	var walks := {}
	for i in acc.size():
		var sd: String = str(acc[i].get("side", "all"))
		if not walks.has(sd):
			var ws0 := Vector2(acc[i]["walk"][0], acc[i]["walk"][1])
			walks[sd] = [ws0, _flood(ws0, 2)]
		var wsd: Vector2 = walks[sd][0]
		var d := _near(walks[sd][1], wsd, Vector2(acc[i]["walk"][0], acc[i]["walk"][1]))
		var ok := d < 40.0
		if not ok:
			fails += 1
		print("%s  wall-walk (%s half): access point %d (tower %s)  (nearest reachable %.0f px)" % ["PASS" if ok else "FAIL", sd, i, str(acc[i]["tower"]), d])
	# the wall-walk must stay on the walls: it may not reach the ring interior or the outside ground
	var pz: Array = L["plaza"]                # open courtyard, far from every wall
	var leak := _near(seen1, w0, Vector2(pz[0], pz[1])) < 400.0 or _near(seen1, w0, Vector2(L["spawn"][0], L["spawn"][1])) < 100.0
	print("%s  wall-walk stays on the walls" % ["FAIL" if leak else "PASS"])
	if leak:
		fails += 1
	var xs := []
	for c in seen1:
		xs.append((w0 + Vector2(c) * 8.0))
	var mnx := 1e9; var mxx := -1e9; var mny := 1e9; var mxy := -1e9
	for p in xs:
		mnx = minf(mnx, p.x); mxx = maxf(mxx, p.x); mny = minf(mny, p.y); mxy = maxf(mxy, p.y)
	print("wall-walk reachable cells: ", seen1.size(), "  extent x %d..%d  y %d..%d" % [mnx, mxx, mny, mxy])
	print("failures: ", fails)
	get_tree().quit()

# ------------------------------------------------------------------ Red Keep buildings
## Placed from the master plan (design/keep/red-keep-plan.html) by tools/build_keep_buildings.py -> data/keep_buildings.json.
## Each building blocks only its ground footprint and draws over Kael when his feet are north of its z_line.
## E at the Throne Hall door enters the interior prototype (scenes/Keep.tscn).
var keep_sprites: Array = []          # [Sprite2D, z_line]
var keep_door := Vector2.ZERO
var keep_sprite: Sprite2D             # kept for the return-from-keep spawn
var near_keep := false

var flame_glows: Array = []          # [Sprite2D, base scale, phase] - flickering light of the fires seen from outside

func _add_flame(parent: Node2D, at: Vector2, sc: float, kind: String) -> void:
	# From outside only the light of a fire reads, as in real life: a warm flickering glow, a small bright core,
	# no drawn flame.
	for layer in 2:
		var gr := Gradient.new()
		if layer == 0:
			gr.set_color(0, Color(1.0, 0.6, 0.22, 0.6)); gr.set_color(1, Color(1.0, 0.45, 0.12, 0.0))
		else:
			gr.set_color(0, Color(1.0, 0.85, 0.5, 1.0)); gr.set_color(1, Color(1.0, 0.6, 0.2, 0.0))
		var gt := GradientTexture2D.new(); gt.gradient = gr; gt.fill = GradientTexture2D.FILL_RADIAL
		gt.fill_from = Vector2(0.5, 0.5); gt.fill_to = Vector2(1.0, 0.5); gt.width = 128; gt.height = 128
		var g := Sprite2D.new(); g.texture = gt
		var k: float = (1.7 if layer == 0 else 0.4) * sc * (1.0 if kind == "fire" else 0.7)
		g.position = at + Vector2(0, 3 * sc); g.scale = Vector2(k, k * 0.85)
		var mat := CanvasItemMaterial.new(); mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD; g.material = mat
		parent.add_child(g)
		flame_glows.append([g, k, randf() * 10.0, layer])

func _flicker() -> void:
	var t := Time.get_ticks_msec() * 0.001
	for f in flame_glows:
		var g: Sprite2D = f[0]; var ph: float = f[2]
		var n := 0.82 + 0.1 * sin(t * 7.3 + ph) + 0.06 * sin(t * 17.1 + ph * 2.0) + 0.04 * sin(t * 31.0 + ph)
		g.modulate.a = clampf(n, 0.0, 1.0)
		var k: float = f[1] * (0.96 + 0.05 * sin(t * 5.1 + ph))
		g.scale = Vector2(k, k * 0.85)

## the fantasy trees: data/trees.json (tools/trees_v1.py), scripts/Trees.gd, shaders/tree.gdshader
## the ring wall in the depth group: one sprite per piece (tools/walls_v9.py), each at its own ground line, so the
## wall is in front of whatever stands behind that part of it and behind whatever stands in front
func _wall_pieces() -> void:
	if not FileAccess.file_exists("res://data/wall_pieces.json"):
		return
	var P: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/wall_pieces.json"))
	var holder := Node2D.new(); holder.name = "WallPieces"; holder.y_sort_enabled = true
	depth.add_child(holder)
	for q in P:
		var id := "%d_%d" % [int(q[0]), int(q[1])]
		if not wall_chunk.has(id):
			continue
		var wt: Texture2D = wall_chunk[id][0]
		var k: float = float(wt.get_width()) / 512.0
		var at := Node2D.new()
		at.position = Vector2(float(q[0]) + float(q[3]), float(q[7]) + 0.5)
		var sp := Sprite2D.new()
		sp.texture = wt
		sp.centered = false
		sp.region_enabled = true
		# one world px of overlap round each piece (the shader keeps only its own pixels and their edge), so no
		# hairline of ground shows where two pieces meet
		var x0: float = maxf(0.0, float(q[3]) - 1.0); var y0: float = maxf(0.0, float(q[4]) - 1.0)
		var x1: float = minf(512.0, float(q[5]) + 1.0); var y1: float = minf(512.0, float(q[6]) + 1.0)
		sp.region_rect = Rect2(x0 * k, y0 * k, (x1 - x0) * k, (y1 - y0) * k)
		sp.scale = Vector2.ONE / k
		sp.position = Vector2(x0 - float(q[3]), float(q[1]) + y0 - at.position.y)
		sp.material = wall_chunk[id][1]
		sp.self_modulate = Color(float(q[2]) / 255.0, 0, 0, 1)
		if k > 1.0:
			sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		at.add_child(sp)
		# at the right / bottom edge of a chunk: repeat the last row or column one px further, so the 2D pixel snap
		# can never open a hairline between this chunk and the next
		for e in [[q[5] == 512, Rect2(511, y0, 1, y1 - y0), Vector2(512, y0)], [q[6] == 512, Rect2(x0, 511, x1 - x0, 1), Vector2(x0, 512)]]:
			if not e[0]:
				continue
			var r: Rect2 = e[1]; var at_px: Vector2 = e[2]
			var es := sp.duplicate() as Sprite2D
			es.region_rect = Rect2(r.position * k, r.size * k)
			es.position = Vector2(at_px.x - float(q[3]), float(q[1]) + at_px.y - at.position.y)
			if r.size.x == 1.0:
				es.scale.x = 1.0 / k * 2.0            # 2 world px wide: also covers a gap of one screen px
			else:
				es.scale.y = 1.0 / k * 2.0
			at.add_child(es)
			back.append(es)
		holder.add_child(at)
		back.append(sp)

## put a standing picture into the depth group, sorted by its ground line: a holder at (x, ground line) carries it
## (pieces listed back to front keep that order where their lines are equal)
func _in_depth(sp: Sprite2D, z_line: float) -> void:
	var holder := Node2D.new()
	holder.name = sp.name + "_at"
	holder.position = Vector2(sp.position.x, z_line)
	sp.position = Vector2(0, sp.position.y - z_line)
	holder.add_child(sp)
	depth.add_child(holder)

func _trees() -> void:
	if not FileAccess.file_exists("res://data/trees.json") or args.has("notrees"):
		return
	trees = Node2D.new()
	trees.name = "Trees"
	trees.set_script(load("res://scripts/Trees.gd"))
	if city:                                     # one wood: the castle's trees and the city's
		tree_list = JSON.parse_string(FileAccess.get_file_as_string("res://data/trees.json"))["trees"]
		for T in city.D.get("trees", []):
			T["x"] = float(T["x"]) + city.position.x; T["y"] = float(T["y"]) + city.position.y
			tree_list.append(T)
	trees.y_sort_enabled = true                  # its trees (and the plants) sort with the rest of the depth group
	depth.add_child(trees)
	trees.setup(self)

## the fantasy bushes and flowers (tools/plants_v1.py, scripts/Plants.gd); --noplants leaves them out
func _plants() -> void:
	if not FileAccess.file_exists("res://data/plants.json") or args.has("noplants"):
		return
	plants = Node2D.new()
	plants.name = "Plants"
	plants.set_script(load("res://scripts/Plants.gd"))
	add_child(plants)
	plants.setup(self)

## grass over building / wall bases, swaying in the wind (tools/base_grass.py, shaders/grass_sway.gdshader)
func _base_grass() -> void:
	if not FileAccess.file_exists("res://data/base_grass.json"):
		return
	var sh: Shader = load("res://shaders/grass_sway.gdshader")
	var walls := get_node_or_null("Walls")
	for g in JSON.parse_string(FileAccess.get_file_as_string("res://data/base_grass.json")):
		var sp := Sprite2D.new()
		sp.texture = load(String(g["image"]))
		sp.centered = false
		sp.position = Vector2(g["pos"][0], g["pos"][1])
		var sz := Vector2(g["size"][0], g["size"][1])
		sp.scale = sz / sp.texture.get_size()
		sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		var m := ShaderMaterial.new()
		m.shader = sh
		m.set_shader_parameter("root_tex", load(String(g["root"])))
		m.set_shader_parameter("size_world", sz)
		sp.material = m
		sway_mats.append(m)
		if g.has("wall") and walls:
			walls.add_child(sp)
		else:
			_in_depth(sp, float(g["z_line"]) + 0.5)

func _keep_exterior() -> void:
	if not FileAccess.file_exists("res://data/keep_buildings.json"):
		return
	var B: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/keep_buildings.json"))
	_garden_spots()
	# ground pieces (floor) first, so a yard floor can never be drawn over a wall or a building listed before it
	var order: Array = []
	for id in B:
		if B[id].get("floor", false):
			order.append(id)
	for id in B:
		if not B[id].get("floor", false):
			order.append(id)
	for id in order:
		var b: Dictionary = B[id]
		if b.has("approach"):
			var approach: Dictionary = b["approach"]
			var ground_detail := _chunk_sprite(load(String(approach["image"])), Vector2(approach["pos"][0], approach["pos"][1]))
			add_child(ground_detail)
		if STATIC_SHADOWS and b.has("shadow"):       # baked ground shadow (cast + contact), under the building
			var shs := Sprite2D.new()
			shs.texture = load(String(b["shadow"]["image"]))
			shs.centered = false
			shs.position = Vector2(b["shadow"]["pos"][0], b["shadow"]["pos"][1])
			shs.z_index = 1
			add_child(shs)
		var sp := Sprite2D.new()
		sp.name = String(id)
		sp.texture = load(String(b["image"]))
		if sp.texture.get_size() != Vector2(b["size"][0], b["size"][1]):   # full-quality art, drawn at its world size
			sp.scale = Vector2(b["size"][0], b["size"][1]) / sp.texture.get_size()
			sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		sp.centered = false
		var bp := Vector2(b["pos"][0], b["pos"][1])
		sp.position = bp
		if b.get("floor", false):                    # yard floors lie on the ground: under everything that stands
			sp.z_index = 2
			add_child(sp)
		else:
			_in_depth(sp, float(b["z_line"]))
		keep_sprites.append([sp, float(b["z_line"])])
		var fade_group: Array = [[sp, float(b["z_line"])]]
		for part in b.get("parts", []):              # a piece of the picture with its own depth line (Throne Hall front)
			var q: Array = part["rect"]
			var ps := Sprite2D.new()
			ps.name = String(id) + "_part"
			ps.texture = sp.texture; ps.scale = sp.scale; ps.texture_filter = sp.texture_filter; ps.centered = false
			ps.region_enabled = true
			ps.region_rect = Rect2(Vector2(q[0], q[1]) / sp.scale, Vector2(q[2], q[3]) / sp.scale)
			ps.position = bp + Vector2(q[0], q[1])
			_in_depth(ps, float(part["z_line"]))
			fade_group.append([ps, float(part["z_line"])])
		if b.has("mask"):
			keep_fades.append({"pos": bp, "size": Vector2(b["size"][0], b["size"][1]), "mask": b["mask"], "cell": float(b["mask_cell"]), "group": fade_group})
		if b.has("flames"):                          # animated fire in the braziers / glow in lanterns
			for fl in b["flames"]:
				_add_flame(sp, Vector2(fl[0], fl[1]) - bp, float(fl[2]), String(fl[3]))
		for poly in b["collision"]:
			var cp := CollisionPolygon2D.new()
			var pts := PackedVector2Array()
			for q in poly:
				pts.append(Vector2(q[0], q[1]))
			cp.polygon = pts
			walls_body.add_child(cp)
		if b.has("enter"):
			HOLDFAST_DOOR = Vector2(b["enter"][0], b["enter"][1])
		if b.has("door"):
			keep_door = Vector2(b["door"][0], b["door"][1])
			keep_sprite = sp

## a building turns see-through while it hides Kael (he stands north of its depth line, behind the picture)
var keep_fades: Array = []            # {pos, size, mask, cell, group: [[Sprite2D, z_line], ...]}
const KEEP_FADE_TO := 0.4
func _update_keep_fade(foot: Vector2, dt: float) -> void:
	for f in keep_fades:
		var hidden := false
		var l: Vector2 = foot - f["pos"]
		if level == 0 and not args.has("nofade") and Rect2(Vector2.ZERO, f["size"]).grow(28).has_point(l):
			var south := -1e9
			for g in f["group"]:
				south = maxf(south, g[1])
			# the depth line that counts here: the front part only covers its own rectangle
			var z: float = f["group"][0][1]
			for i in range(1, f["group"].size()):
				var ps: Sprite2D = f["group"][i][0]
				if Rect2(ps.region_rect.position * ps.scale, ps.region_rect.size * ps.scale).has_point(l - Vector2(0, 14)):
					z = south
			if foot.y < z:
				var n := 0
				for oy in [-5.0, -14.0, -22.0]:
					var c: Vector2 = ((l + Vector2(0, oy)) / float(f["cell"])).floor()
					var m: Array = f["mask"]
					if c.x >= 0 and c.y >= 0 and c.y < m.size() and c.x < String(m[int(c.y)]).length() and String(m[int(c.y)])[int(c.x)] == "1":
						n += 1
				hidden = n >= 2
		var to := KEEP_FADE_TO if hidden else 1.0
		var sp0: Sprite2D = f["group"][0][0]
		if sp0.modulate.a != to:
			var a := move_toward(sp0.modulate.a, to, (1000.0 if args.has("capture") else 3.0) * dt)
			for g in f["group"]:
				(g[0] as Sprite2D).modulate.a = a

## the Hand's Garden: places Kael can examine (data/garden_spots.json, written by tools/garden_v3.py): E shows the text
var garden_spots: Array = []
var near_spot := -1
var spot_panel: PanelContainer
var spot_text: Label
var spot_left := 0.0
func _garden_spots() -> void:
	if FileAccess.file_exists("res://data/garden_spots.json"):
		garden_spots = JSON.parse_string(FileAccess.get_file_as_string("res://data/garden_spots.json"))

func _update_spots(foot: Vector2, dt: float) -> void:
	near_spot = -1
	if level == 0:
		for i in garden_spots.size():
			var g: Dictionary = garden_spots[i]
			if foot.distance_to(Vector2(g["pos"][0], g["pos"][1])) < float(g["r"]):
				near_spot = i
	if near_spot >= 0 and hint and not hint.visible:
		hint.visible = true
		hint.text = garden_spots[near_spot]["hint"]
	if spot_left > 0.0:
		spot_left -= dt
		spot_panel.modulate.a = clampf(spot_left * 2.0, 0.0, 1.0)
		spot_panel.visible = spot_left > 0.0

func _show_spot() -> void:
	if spot_panel == null:
		var cl := CanvasLayer.new(); cl.layer = 20; add_child(cl)
		spot_panel = PanelContainer.new()
		var st := StyleBoxFlat.new()
		st.bg_color = Color(0.08, 0.07, 0.06, 0.88); st.border_color = Color(0.78, 0.62, 0.32); st.set_border_width_all(1)
		st.set_corner_radius_all(4); st.set_content_margin_all(12)
		spot_panel.add_theme_stylebox_override("panel", st)
		spot_text = Label.new(); spot_text.add_theme_font_size_override("font_size", 16)
		spot_text.add_theme_color_override("font_color", Color(0.95, 0.91, 0.82))
		spot_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; spot_text.custom_minimum_size = Vector2(430, 0)
		spot_panel.add_child(spot_text); cl.add_child(spot_panel)
		spot_panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 60)
		spot_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH; spot_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	spot_text.text = garden_spots[near_spot]["text"]
	spot_left = 5.0; spot_panel.visible = true; spot_panel.modulate.a = 1.0

var HOLDFAST_DOOR := Vector2(2489, 2443)         # foot of the Holdfast portal steps (data/keep_buildings.json "enter")
var near_holdfast := false

func _update_keep(foot: Vector2) -> void:
	near_holdfast = level == 0 and foot.distance_to(HOLDFAST_DOOR) < 64.0
	if near_holdfast and hint:
		hint.visible = true
		hint.text = "E: enter the Holdfast (ground floor)"
	near_keep = keep_sprite != null and level == 0 and foot.distance_to(keep_door) < 40.0
	if near_keep and hint:
		hint.visible = true
		hint.text = "E: enter the Throne Hall (interior prototype)"
