@tool
extends Node2D
## Builds the measured city wall from city_wall.json.
## Keep this node at (0, 0): all coordinates are world pixels (1 map px = 10 world px).

@export_dir var folder := "res://city_wall"
@export var player_group := "player"
@export var fade_alpha := 0.35
@export var gates_closed := false:
	set(value):
		gates_closed = value
		_update_gates()
@export var rebuild := false:
	set(value):
		if value and is_inside_tree():
			build()

# Geometry is built by tools/battlements. Keep the measured game colliders
# independent of the art and page only the nearby atlas textures into memory.
const PAD := 768.0
var _pages: Array[Dictionary] = []
var _doors: Dictionary = {}
var _barriers: Array[CollisionPolygon2D] = []
var _last_view := Rect2()

func _ready() -> void:
	y_sort_enabled = true
	build()

func build() -> void:
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/city_wall.json"))
	var ring: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/v7/ring.json"))
	_pages.clear()
	_doors.clear()
	_barriers.clear()
	for child in get_children():
		remove_child(child)
		child.queue_free()
	for page in ring.pages:
		var sprites: Array[Sprite2D] = []
		var bounds := Rect2()
		for row in page.entries:
			# Ground pivot, artwork origin, atlas rectangle, gate flag,
			# then optional closed-state atlas coordinates.
			var s := Sprite2D.new()
			s.centered = false
			s.position = Vector2(row[0], row[1])
			var origin := Vector2(row[2], row[3])
			s.offset = origin - s.position
			s.region_enabled = true
			s.region_rect = Rect2(row[4], row[5], row[6], row[7])
			# Joined regions share a world-pixel grid. Never sample the transparent
			# gutter or a neighbouring atlas entry at a magnified edge.
			s.region_filter_clip_enabled = true
			s.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			s.texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
			var box := Rect2(origin, s.region_rect.size)
			bounds = box if sprites.is_empty() else bounds.merge(box)
			sprites.append(s)
			add_child(s)
			if row.size() == 11:
				_doors[s] = [s.region_rect.position, Vector2(row[9], row[10])]
			var left := s.offset.x
			var right := left + box.size.x
			var top := s.offset.y + 8.0
			var bottom := minf(-2.0, s.offset.y + box.size.y)
			if top < bottom:
				_fade_area(s, PackedVector2Array([Vector2(left, top), Vector2(right, top),
					Vector2(right, bottom), Vector2(left, bottom)]))
		_pages.append({"path": folder + "/v7/" + page.name, "sprites": sprites,
				"bounds": bounds, "active": false})
	_solids(data.solids)
	var doors := StaticBody2D.new()
	doors.name = "RoadGates"
	add_child(doors)
	for gate in ring.gates:
		var a := float(gate[2])
		var across := Vector2(cos(a), sin(a) * 0.55) * 72.0
		var along := Vector2(-sin(a), cos(a) * 0.55) * 16.0
		var shape := CollisionPolygon2D.new()
		shape.position = Vector2(gate[0], gate[1])
		shape.polygon = PackedVector2Array([-across-along, across-along, across+along, -across+along])
		shape.disabled = not gates_closed
		doors.add_child(shape)
		_barriers.append(shape)
	_update_gates()
	_last_view = Rect2()
	_process(0.0)

func _update_gates() -> void:
	for sprite: Sprite2D in _doors:
		sprite.region_rect = Rect2(_doors[sprite][int(gates_closed)], sprite.region_rect.size)
	for barrier in _barriers:
		barrier.set_deferred("disabled", not gates_closed)

func _process(_delta: float) -> void:
	if not is_inside_tree():
		return
	var view := get_global_transform_with_canvas().affine_inverse() * get_viewport_rect()
	if _last_view.size == view.size and _last_view.position.distance_squared_to(view.position) < 16384.0:
		return
	_last_view = view
	for page in _pages:
		# Wider unloading margin avoids churn when walking along a page edge.
		var nearby := view.grow(PAD * (1.5 if page.active else 1.0)).intersects(page.bounds)
		if nearby == page.active:
			continue
		var texture: Texture2D = load(page.path) if nearby else null
		for sprite: Sprite2D in page.sprites:
			sprite.texture = texture
		page.active = nearby

func _v(a: Array) -> Vector2:
	return Vector2(a[0], a[1])

func _points(a: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in a:
		out.append(_v(p))
	return out

## Fades "target" while the player is behind it.
func _fade_area(target: Node2D, points: PackedVector2Array) -> void:
	if Engine.is_editor_hint():
		return
	var area := Area2D.new()
	var shape := CollisionPolygon2D.new()
	shape.polygon = points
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
