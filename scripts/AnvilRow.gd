extends Node2D
## The city (scenes/City.tscn, data/city.json from tools/city_join.py) and its district test maps (scenes/AnvilRow.tscn, Market.tscn ...), on their own until the city map
## is joined to the castle. Built from data/anvil_row.json (tools/anvil_row_layout.py, tools/anvil_row_ground.py):
## the ground (the keep's green field shader + a painted dirt / mud / street overlay), the buildings (2x painted sprites, linear filtering), Kael's plot with its wall and fences, river and
## edge collision, and Kael. Buildings, plot props and Kael are children of one y-sorted node, each at its ground line.
## A building fades to 0.35 while Kael stands behind it (between the sprite's top and the footprint's back edge).
## Run it on its own: open the scene and press F6, or  godot --path . res://scenes/AnvilRow.tscn
## Test hooks (after --):  --pos=x,y  --walk=up|down|left|right  --frames=N  --shot=/path.png  --zoom=z

const FADE_TO := 0.35
const FADE_TIME := 0.2
@export var data_path := "res://data/anvil_row.json"     # the Market map uses the same script (scenes/Market.tscn)
var world: Node2D = null                                 # scripts/World.gd, when the castle carries this city round it (join)
@export var start_at := Vector2.ZERO                     # where Kael starts (scenes/Warrens.tscn, TannersReach.tscn: the city, started there)
var DIR := "res://art/game/anvil_row/"

var D: Dictionary
var depth: Node2D
var player: CharacterBody2D
var fades: Array = []                 # [sprite, Rect2]
var fade_cells := {}                  # map square -> the entries of fades that touch it
var fading: Array = []                # the ones see-through now, or coming back
const FADE_CELL := 512.0
var args := {}
var frame := 0

## The city round the castle: World.gd adds this node after its own depth group is there. The castle keeps its
## coordinates, the city hangs at -castle_at; buildings go into the castle's depth group, Kael, trees, wind, clouds
## and the picture's grade are the castle's.
func _join() -> void:
	args = world.args
	D = JSON.parse_string(FileAccess.get_file_as_string(data_path))
	DIR = str(D.get("art_dir", DIR))
	position = -Vector2(D["castle_at"][0], D["castle_at"][1])
	_ground()
	depth = Node2D.new(); depth.name = "CityDepth"; depth.y_sort_enabled = true; depth.position = position
	world.depth.add_child(depth)
	_buildings()
	if D.has("kael_plot"):
		_plot()
	_walls()
	_collision()

## A zero start uses the house door when present, otherwise the city spawn.
func place(p: Vector2) -> Vector2:
	if p == Vector2.ZERO and not D.has("kael_plot"):
		p = Vector2(D["spawn"][0], D["spawn"][1])
	elif p == Vector2.ZERO:
		var k: Dictionary = D["kael_plot"]
		p = Vector2(k["x"] + k["house_door"][0], k["y"] + k["house_door"][1] + 26)
	return p + position

func _ready() -> void:
	if world != null:
		_join()
		return
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	_inputs()
	D = JSON.parse_string(FileAccess.get_file_as_string(data_path))
	DIR = str(D.get("art_dir", DIR))
	_ground()
	depth = Node2D.new(); depth.name = "Depth"; depth.y_sort_enabled = true; depth.z_index = 3
	add_child(depth)
	_buildings()
	if D.has("kael_plot"):
		_plot()
	_walls()
	_collision()
	_player()
	_trees()
	_grade()

## the castle's wind trees (scripts/Trees.gd) where the map has a "trees" list; F6 steps the season, as at the keep
var trees: Node2D
var tree_list = null
var walls_body: StaticBody2D
var level := 0
var wind_strength := 1.0
var wind_dir_x := 1.0
func _trees() -> void:
	if not D.has("trees") or args.has("notrees"):
		return
	tree_list = D["trees"]
	walls_body = StaticBody2D.new(); add_child(walls_body)
	trees = Node2D.new(); trees.name = "Trees"; trees.y_sort_enabled = true
	trees.set_script(load("res://scripts/Trees.gd"))
	depth.add_child(trees)
	trees.setup(self)

func _unhandled_input(e: InputEvent) -> void:
	if trees and e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F6:
		trees.next_season()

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
	## 1. the green field: the keep's ground shader, tiles and wind blades, with Anvil Row's own colour / control maps,
	##    drawn into a cached picture round the camera and shown with the living wind (as World.gd does)
	## 2. the painted overlay: dirt, mud, puddles, streets, river (alpha where it covers)
	var root := Node2D.new(); root.name = "Ground"; add_child(root)
	var G: Dictionary = D["ground"]
	var ws := Vector2(D["size"][0], D["size"][1])
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/ground_v3.gdshader")
	m.set_shader_parameter("tiles", load("res://art/game/ground3/tiles.png"))
	m.set_shader_parameter("noise_tex", load("res://art/game/ground3/noise.png"))
	if ResourceLoader.exists("res://art/game/ground3/lawn.png"):
		m.set_shader_parameter("lawn", load("res://art/game/ground3/lawn.png"))
	m.set_shader_parameter("ctrl_a", load(DIR + "ground/ctrl_a.png"))
	m.set_shader_parameter("colour_map", load(DIR + "ground/colour.png"))
	m.set_shader_parameter("world_size", ws)
	if D.has("castle_at"):
		m.set_shader_parameter("noise_origin", Vector2(D["castle_at"][0], D["castle_at"][1]))
	m.set_shader_parameter("tile_world", 512.0)
	var base := ColorRect.new(); base.mouse_filter = Control.MOUSE_FILTER_IGNORE; base.size = ws; base.material = m
	gc_live = base.duplicate(); gc_live.material = m; gc_live.z_index = -1; root.add_child(gc_live)
	gc_vp = SubViewport.new(); gc_vp.disable_3d = true; gc_vp.transparent_bg = false
	gc_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(gc_vp); gc_vp.add_child(base)
	gc_cam = Camera2D.new(); gc_cam.anchor_mode = Camera2D.ANCHOR_MODE_FIXED_TOP_LEFT; gc_vp.add_child(gc_cam)
	gc_sprite = Sprite2D.new(); gc_sprite.centered = false; gc_sprite.texture = gc_vp.get_texture()
	gc_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var wm := ShaderMaterial.new(); wm.shader = load("res://shaders/ground_cache_wind.gdshader")
	wm.set_shader_parameter("ctrl_a", load(DIR + "ground/ctrl_a.png"))
	wm.set_shader_parameter("colour_map", load(DIR + "ground/colour.png"))
	if ResourceLoader.exists("res://art/game/ground3/blades.png"):
		wm.set_shader_parameter("blades", load("res://art/game/ground3/blades.png"))
		wm.set_shader_parameter("bend", load("res://art/game/ground3/bend.png"))
	wm.set_shader_parameter("world_size", ws)
	wm.set_shader_parameter("map_origin", position)
	gc_sprite.material = wm; gc_sprite.visible = false; gc_sprite.z_index = -1; root.add_child(gc_sprite)
	(world.sway_mats if world != null else sway_mats).append(wm); gc_world = ws
	chunk_root = Node2D.new(); chunk_root.name = "Chunks"; root.add_child(chunk_root)
	chunk_size = float(G.get("chunk", 1024))
	for c in G["overlay"]:
		chunks[Vector2i(int(c[0]), int(c[1]))] = null
	for f in D.get("floors", []):                         # painted 2x floors (the terrace's and the college's paving)
		var s := _bsprite(load(f["image"]))
		s.position = Vector2(f["pos"][0], f["pos"][1])
		root.add_child(s)

# the painted ground is streamed: only the chunks round the camera are in memory (the whole city would be 1.2 GB of
# textures). Chunks near the view are read in the background; one that is already in view is loaded at once.
var chunks := {}                      # corner -> Sprite2D, or null while it is not loaded
var chunk_wait := {}                  # corner -> path being read in the background
var chunk_root: Node2D
var chunk_size := 1024.0
var chunk_at := Vector2(INF, INF)
const CHUNK_AHEAD := 700.0            # start reading this far outside the view
const CHUNK_KEEP := 1500.0            # let go beyond this

func _stream_ground() -> void:
	var cam := get_viewport().get_camera_2d()
	if cam == null:
		return
	var vis := get_viewport().get_visible_rect().size / cam.zoom
	var c := cam.get_screen_center_position() - position
	if chunk_wait.is_empty() and c.distance_squared_to(chunk_at) < 64.0 * 64.0:
		return
	chunk_at = c
	var view := Rect2(c - vis * 0.5, vis).grow(80.0)
	for k: Vector2i in chunks:
		var r := Rect2(Vector2(k), Vector2(chunk_size, chunk_size))
		var s: Sprite2D = chunks[k]
		if s != null:
			if not r.intersects(view.grow(CHUNK_KEEP)):
				s.queue_free(); chunks[k] = null
			continue
		var path := DIR + "ground/o_%d_%d.webp" % [k.x, k.y]
		if r.intersects(view):
			chunk_wait.erase(k)
			_show_chunk(k, load(path))    # waits for the background read if there is one
		elif r.intersects(view.grow(CHUNK_AHEAD)):
			if not chunk_wait.has(k):
				ResourceLoader.load_threaded_request(path); chunk_wait[k] = path
			elif ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				chunk_wait.erase(k); _show_chunk(k, ResourceLoader.load_threaded_get(path))
		elif chunk_wait.has(k) and ResourceLoader.load_threaded_get_status(chunk_wait[k]) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			ResourceLoader.load_threaded_get(chunk_wait[k]); chunk_wait.erase(k)      # turned away meanwhile: drop it

func _show_chunk(k: Vector2i, tex: Texture2D) -> void:
	var s := Sprite2D.new()
	s.texture = tex; s.centered = false; s.position = Vector2(k)
	s.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	chunk_root.add_child(s); chunks[k] = s

# ground cache (same as World.gd): the tile ground is drawn into gc_vp round the camera only when the camera nears
# the edge of what is drawn
var gc_vp: SubViewport
var gc_cam: Camera2D
var gc_sprite: Sprite2D
var gc_live: ColorRect
var gc_world := Vector2.ZERO
var gc_rect := Rect2()
var gc_frames := 0
const GC_MARGIN := 256.0

func _ground_cache_update() -> void:
	var cam := get_viewport().get_camera_2d()
	if gc_vp == null or cam == null:
		return
	var vis := get_viewport().get_visible_rect().size / cam.zoom
	var c := cam.get_screen_center_position() - position
	var need := Rect2(c - vis * 0.5, vis).intersection(Rect2(Vector2.ZERO, gc_world))
	if not need.has_area():
		return
	if gc_frames > 0:
		gc_frames -= 1
		if gc_frames == 0:
			gc_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	var e := GC_MARGIN * 0.35                              # at the map's own edge there is nothing further to draw
	var inner := gc_rect.grow_individual(-e if gc_rect.position.x > 0.0 else 0.0, -e if gc_rect.position.y > 0.0 else 0.0,
			-e if gc_rect.end.x < gc_world.x else 0.0, -e if gc_rect.end.y < gc_world.y else 0.0)
	if gc_rect.has_area() and inner.encloses(need):
		if not gc_sprite.visible and gc_frames == 0:
			gc_sprite.visible = true
		gc_live.visible = not gc_sprite.visible
		return
	var size := vis + Vector2(GC_MARGIN, GC_MARGIN) * 2.0
	var sc: float = clamp(cam.zoom.x * float(get_window().size.x) / get_viewport().get_visible_rect().size.x, 0.5, 2.0)
	sc = min(sc, 4096.0 / size.x, 4096.0 / size.y)
	var org := ((c - size * 0.5) / 2.0).floor() * 2.0
	org = org.clamp(Vector2.ZERO, (gc_world - size).max(Vector2.ZERO))
	gc_rect = Rect2(org, size)
	var px := Vector2i(ceil(size.x * sc), ceil(size.y * sc))
	if gc_vp.size != px:
		gc_vp.size = px
		gc_sprite.visible = false
		gc_live.visible = true
	gc_cam.position = org; gc_cam.zoom = Vector2(sc, sc)
	gc_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	gc_frames = 3
	gc_sprite.position = org; gc_sprite.scale = Vector2.ONE / sc
	(gc_sprite.material as ShaderMaterial).set_shader_parameter("cache_world", size)
	(gc_sprite.material as ShaderMaterial).set_shader_parameter("cache_org", org)

# one wind, as at the keep (World.gd _wind): the grass gets the surface wind
const PX_PER_M := 15.0
const WIND_PREVAIL := 0.35
const WIND_ALOFT_MS := 6.5
const SURFACE_FACTOR := 0.45
const SURFACE_TURN := deg_to_rad(25.0)
var wind_t := 0.0
var grass_drift := Vector2.ZERO
var sway_mats: Array = []

func _wind(dt: float) -> void:
	wind_t += dt
	var t := wind_t
	var aloft := WIND_PREVAIL + 0.22 * sin(t / 340.0) + 0.10 * sin(t / 97.0 + 1.7)
	var speed := WIND_ALOFT_MS * PX_PER_M * (1.0 + 0.12 * sin(t / 150.0 + 0.6))
	var surface := aloft - SURFACE_TURN
	wind_dir_x = cos(surface)
	wind_strength = float(args["wind"]) if args.has("wind") else speed * SURFACE_FACTOR / PX_PER_M / 2.9 * (0.8 + 0.45 * sin(t / 53.0 + 1.1) * sin(t / 131.0 + 0.4))
	grass_drift += Vector2(cos(surface), sin(surface)) * speed * SURFACE_FACTOR * dt
	for m in sway_mats:
		m.set_shader_parameter("wind_angle", surface)
		m.set_shader_parameter("drift", grass_drift)
		m.set_shader_parameter("player_pos", player.global_position)
		m.set_shader_parameter("player_vel", player.velocity)

func _process(dt: float) -> void:
	if not _shop_clock_override and not _shutters.is_empty():
		_shop_poll -= dt
		if _shop_poll <= 0.0:
			_shop_poll = 1.0
			_show_shutters(Time.get_time_dict_from_system().hour)
	if player == null:
		return
	_stream_ground()
	_ground_cache_update()
	if world == null:
		_wind(dt)

func _grade() -> void:
	## the keep's colour grade over everything, so both maps look alike
	var cl := CanvasLayer.new(); cl.layer = 5; add_child(cl)
	var r := ColorRect.new(); r.mouse_filter = Control.MOUSE_FILTER_IGNORE; r.set_anchors_preset(Control.PRESET_FULL_RECT)
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/grade.gdshader"); r.material = m
	if args.has("mosaic"):
		m.set_shader_parameter("vignette", 0.0)
	cl.add_child(r)
	r.visible = not args.has("nograde")

# Hatch rectangles in the original 2x PNG coordinates.
const SHOP_HATCHES := {
	"21_market_shop_S.png": Rect2(179, 320, 205, 52),
	"37_bakery_S.png": Rect2(272, 427, 242, 100),
	"30_chandler_shop_S.png": Rect2(42, 417, 282, 86),
}
var _shutters: Array[Sprite2D] = []
var _shop_clock_override := false
var _shop_poll := 0.0

# An in-game clock can call this on hour changes instead of using device time.
func set_shop_hour(hour: int) -> void:
	_shop_clock_override = true
	_show_shutters(hour)

func _show_shutters(hour: int) -> void:
	for shutter in _shutters:
		shutter.visible = hour >= 20 or hour < 6

func _add_shutter(s: Sprite2D, hatch: Rect2) -> void:
	var board := Sprite2D.new()
	board.name = "ShopShutter"
	board.texture = preload("res://art/game/shop_shutter.png")
	board.centered = false
	board.scale = hatch.size / board.texture.get_size()
	board.flip_h = s.flip_h
	if s.flip_h:
		hatch.position.x = s.texture.get_width() - hatch.end.x
	board.position = s.offset + hatch.position
	s.add_child(board)
	_shutters.append(board)

# World pixels at 1/2 texture scale: left and right wall edges, ground line.
# The roof can overhang the walkable area. Keep the original plot depth.
const HOUSE_WALLS := {
	"05_house_medium_W.png": Vector3(23.5, 303.5, 397),
	"06_house_small_W.png": Vector3(11.5, 246.5, 259),
	"08_house_large_W.png": Vector3(9, 246, 410),
	"16_town_house_W.png": Vector3(14.5, 277, 378),
	"27_old_house_W.png": Vector3(15.5, 235.5, 351),
	"51_noble_townhouse_S.png": Vector3(12, 325.5, 339),
	"53_noble_townhouse_E.png": Vector3(7, 316.5, 407),
	"03_house_medium_N.png": Vector3(14, 295, 327.5),
	"07_house_small_N.png": Vector3(12.5, 303.5, 232),
	"08_house_large_N.png": Vector3(14.5, 388, 352),
	"14_town_house_N.png": Vector3(10.5, 305, 397),
	"25_old_house_N.png": Vector3(7.5, 299, 330.5),
	"39_timber_house_S.png": Vector3(17, 302.5, 395.5),
	"42_warren_tenement_S.png": Vector3(22.5, 237, 344.5),
}

# Index the original plots before fitting any houses so draw order cannot
# affect the space each neighbour receives. Each entry owns half a free gap.
func _house_plots() -> Dictionary:
	var rows := {}
	for b in D["buildings"]:
		var plot := Rect2(b.x, b.y - b.fd, b.fw, b.fd)
		if b.sprite == "42_warren_tenement_S.png":
			# The old tenement had a detached laundry line and barrel.
			plot.position.x -= 7
			plot.size.x += 7
		elif b.has("solids"):
			for r in b.solids:
				plot = plot.merge(Rect2(b.x + r[0], b.y + r[1], r[2] - r[0], r[3] - r[1]))
		for row in range(floori(plot.position.y / 256), floori(plot.end.y / 256) + 1):
			rows.get_or_add(row, []).append(plot)
	return rows

func _fit_house(b: Dictionary, s: Sprite2D, rows: Dictionary) -> void:
	var wall: Vector3 = HOUSE_WALLS[b.sprite]
	var start := -7.0 if b.sprite == "42_warren_tenement_S.png" else 0.0
	var left: float = b.x + start
	var right: float = b.x + b.fw
	var target := wall.y - wall.x
	var extra := maxf(0, target - (right - left))
	var west := extra
	var east := extra
	# Leave at least 20 px between walls for Kael's 12 px collider.
	# In already narrower alleys neither wall can expand into the gap.
	for row in range(floori((b.y - b.fd) / 256.0), floori(b.y / 256.0) + 1):
		for p: Rect2 in rows[row]:
			if p.end.y <= b.y - b.fd or p.position.y >= b.y:
				continue
			if p.get_center().x < left:
				west = minf(west, maxf(0, (left - p.end.x - 20) * 0.5))
			elif p.get_center().x > right:
				east = minf(east, maxf(0, (p.position.x - right - 20) * 0.5))
	var grow := minf(extra, west + east)
	var x := start - clampf(grow * 0.5, grow - east, west)
	var width := right - left + grow
	var factor := width / target
	var size := s.texture.get_size() * 0.5
	var inset := size.x - wall.y if s.flip_h else wall.x
	s.scale.x = factor * 0.5
	s.offset = Vector2((x / factor - inset) * 2, -wall.z * 2)
	b.solids = [[x, -float(b.fd), x + width, 0]]
	b.sw = size.x * factor
	b.sh = size.y
	b.base = wall.z
	b.eaves = inset * factor - x
	b.fade = [b.x - b.eaves, b.y - b.base, b.x - b.eaves + b.sw, b.y - b.fd]
	if b.sprite == "42_warren_tenement_S.png":
		for effect in b.get("effects", []):
			if effect.kind == "smoke":
				effect.x = (size.x - 164 if s.flip_h else 164) * factor - b.eaves
				effect.y = 4 - wall.z
	elif b.sprite == "51_noble_townhouse_S.png":
		# Smoke entries are ordered by chimney in the unflipped artwork.
		var chimney := 86.5
		for effect in b.get("effects", []):
			if effect.kind == "smoke":
				effect.x = (size.x - chimney if s.flip_h else chimney) * factor - b.eaves
				effect.y = 2 - wall.z
				chimney = 260.0

func _buildings() -> void:
	var plots := _house_plots()
	for b in D["buildings"]:
		var h := Node2D.new()
		h.name = "%s_%d_%d" % [b["sprite"].get_basename(), int(b["x"]), int(b["y"])]
		h.position = Vector2(b["x"], b["y"])             # base-left corner of the footprint, on the ground line
		var tex: Texture2D = load(str(b.get("art", DIR)) + b["sprite"])
		var eaves := float(b.get("eaves", 14))
		var f: Array = b["fade"]
		var fr := Rect2(f[0], f[1], f[2] - f[0], f[3] - f[1])
		if b.has("parts"):
			# a picture cut into depth slices, each with its own ground line: [x, y, w, h, z] in world px from the
			# corner (the tanning pits: hide racks, back row, front row - Kael walks between them)
			for q in b["parts"]:
				var hp := Node2D.new(); hp.position = h.position + Vector2(0, q[4])
				var ps := _bsprite(tex)
				ps.region_enabled = true
				ps.region_rect = Rect2((float(q[0]) + eaves) * 2.0, (float(q[1]) + float(b["base"])) * 2.0, float(q[2]) * 2.0, float(q[3]) * 2.0)
				ps.offset = Vector2(float(q[0]) * 2.0, (float(q[1]) - float(q[4])) * 2.0)
				hp.add_child(ps); depth.add_child(hp)
				if q == b["parts"][0]:
					fades.append([ps, fr])
		else:
			var s := _bsprite(tex)
			s.offset = Vector2(-eaves * 2.0, -float(b["base"]) * 2.0)  # the eaves stick out left of the footprint
			if b.get("flip", false):                           # a mirrored house, for variety
				s.flip_h = true
			if HOUSE_WALLS.has(b.sprite):
				_fit_house(b, s, plots)
				fr = Rect2(b.x - b.eaves, b.y - b.base, b.sw, b.base - b.fd)
			if SHOP_HATCHES.has(b["sprite"]):
				_add_shutter(s, SHOP_HATCHES[b["sprite"]])
			h.add_child(s)
			fades.append([s, fr])
		if b.has("solids"):                                    # measured ground shapes: [x0, y0, x1, y1] from the corner
			for r in b["solids"]:
				_wall(h, Rect2(r[0], r[1], float(r[2]) - float(r[0]), float(r[3]) - float(r[1])))
		else:
			_wall(h, Rect2(0, -float(b["fd"]), b["fw"], b["fd"]))
		depth.add_child(h)
	if not _shutters.is_empty():
		if args.has("hour"):
			set_shop_hour(posmod(int(args["hour"]), 24))
		else:
			_show_shutters(Time.get_time_dict_from_system().hour)

func _bsprite(tex: Texture2D) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = tex; s.centered = false; s.scale = Vector2(0.5, 0.5)
	s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	return s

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
	var stone: Texture2D = load("res://art/game/anvil_row/wall_stone.png")
	var wattle: Texture2D = load("res://art/game/anvil_row/fence_wattle.png")
	var stake: Texture2D = load("res://art/game/anvil_row/fence_stake.png")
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

func _walls() -> void:
	## low stone walls (e.g. round Temple Rise's graveyard): [x, y, length] along the ground line y; walls_v are the
	## walls running north-south, seen end-on, collision and a row of wall caps
	## a 4th entry "fence" draws a wattle fence (pens) instead of stone
	var stone: Texture2D = load("res://art/game/anvil_row/wall_stone.png")
	var wattle: Texture2D = load("res://art/game/anvil_row/fence_wattle.png")
	var stake: Texture2D = load("res://art/game/anvil_row/fence_stake.png")
	for w in D.get("walls", []):
		var fence: bool = w.size() > 3 and str(w[3]) == "fence"
		_strip(wattle if fence else stone, Vector2(w[0], w[1]), float(w[2]), 5 if fence else 6)
	var side := Node2D.new(); add_child(side)
	for w in D.get("walls_v", []):
		var fence: bool = w.size() > 3 and str(w[3]) == "fence"
		_wall(side, Rect2(float(w[0]) - 3, w[1], 6, w[2]))
		var y := float(w[1]) + (22.0 if fence else 10.0)
		while y < float(w[1]) + float(w[2]):
			if fence:
				var h := Node2D.new(); h.position = Vector2(w[0], y)
				var sp := Sprite2D.new(); sp.texture = stake; sp.centered = false; sp.scale = Vector2(0.5, 0.5)
				sp.offset = Vector2(-5, -stake.get_height()); sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
				h.add_child(sp); depth.add_child(h)
				y += 22.0
			else:
				_strip(stone, Vector2(float(w[0]) - 4, y), 8, 0)
				y += 12.0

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
	if args.has("nolimits"):
		cam.limit_left = -100000; cam.limit_top = -100000; cam.limit_right = 100000; cam.limit_bottom = 100000
	player.add_child(cam)
	if start_at != Vector2.ZERO:
		player.position = start_at
	elif D.has("kael_plot"):
		var k: Dictionary = D["kael_plot"]
		player.position = Vector2(k["x"] + k["house_door"][0], k["y"] + k["house_door"][1] + 26)
	elif D.has("spawn"):
		player.position = Vector2(D["spawn"][0], D["spawn"][1])
	if args.has("pos"):
		var q := str(args["pos"]).split(",")
		player.position = Vector2(float(q[0]), float(q[1]))
	player.collision_mask = 1
	if args.has("hideplayer"):
		sp.visible = false
	depth.add_child(player)
	if args.has("mosaic"):
		_mosaic(cam)
	if args.has("walk"):
		Input.action_press("move_" + str(args["walk"]))

func _mosaic(cam: Camera2D) -> void:
	## --mosaic=/dir --zoom=z : photographs the whole map in overlapping screens (m_<row>_<column>.png) and quits
	cam.top_level = true
	cam.limit_left = -100000; cam.limit_top = -100000; cam.limit_right = 100000; cam.limit_bottom = 100000
	await get_tree().process_frame
	var vis := get_viewport().get_visible_rect().size / cam.zoom
	var row := 0
	var y := 0.0
	while y < float(D["size"][1]):
		var x := 0.0
		var col := 0
		while x < float(D["size"][0]):
			cam.global_position = position + Vector2(x, y) + vis * 0.5
			for i in 8: await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/m_%d_%d.png" % [str(args["mosaic"]), row, col])
			x += vis.x - 120.0; col += 1
		y += vis.y - 120.0; row += 1
	get_tree().quit()

func _physics_process(dt: float) -> void:
	if player == null:
		return
	var p := player.global_position - position
	if world != null and world.level == 1:                # up on the castle wall nothing of the city hides him
		p = Vector2(-9999, -9999)
	var step := (1.0 - FADE_TO) / FADE_TIME * dt
	if fade_cells.is_empty():                             # which buildings can hide Kael, by map square
		for f in fades:
			var fr: Rect2 = f[1]
			for cy in range(floori(fr.position.y / FADE_CELL), floori(fr.end.y / FADE_CELL) + 1):
				for cx in range(floori(fr.position.x / FADE_CELL), floori(fr.end.x / FADE_CELL) + 1):
					fade_cells.get_or_add(Vector2i(cx, cy), []).append(f)
	for f in fade_cells.get(Vector2i((p / FADE_CELL).floor()), []):
		if (f[1] as Rect2).has_point(p) and not args.has("nofade") and not f in fading:
			fading.append(f)
	for i in range(fading.size() - 1, -1, -1):
		var s: Sprite2D = fading[i][0]
		var target := FADE_TO if (fading[i][1] as Rect2).has_point(p) else 1.0
		s.modulate.a = move_toward(s.modulate.a, target, step)
		if target == 1.0 and is_equal_approx(s.modulate.a, 1.0):
			fading.remove_at(i)
	frame += 1
	if world == null and args.has("shot") and frame == int(args.get("frames", "30")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(str(args["shot"]))
		get_tree().quit()
