extends SceneTree
# Run headless after importing the project. Only load CityWall and a player-sized probe.
var errors := 0
var player := CharacterBody2D.new()
var wall = preload("res://city_wall/city_wall.gd").new()

func check(ok: bool, what: String) -> void:
	if not ok:
		errors += 1
		push_error(what)

func _initialize() -> void:
	call_deferred("run")

func travel(p: Vector2, d: Vector2) -> bool:
	player.global_position = p - d
	return player.move_and_collide(2.0 * d) == null

func check_wall_regions(art: Dictionary) -> void:
	# Inspect each sprite once, including pages outside the initial viewport.
	var count := 0
	for i in art.pages.size():
		var page: Dictionary = wall._pages[i]
		var atlas := load(page.path) as Texture2D
		check(atlas != null, "Missing atlas " + page.path)
		if atlas == null:
			continue
		var bounds := Rect2(Vector2.ZERO, atlas.get_size())
		for j in page.sprites.size():
			var s: Sprite2D = page.sprites[j]
			var row: Array = art.pages[i].entries[j]
			var origin := Vector2(row[2], row[3])
			var label := "%s at %s" % [page.path, origin]
			check(s.region_enabled and s.region_filter_clip_enabled, "Unclipped region " + label)
			check(s.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST, "Filtered edge " + label)
			check(s.texture_repeat == CanvasItem.TEXTURE_REPEAT_DISABLED, "Wrapping " + label)
			check(not s.centered and s.position + s.offset == origin and origin == origin.round(),
				"Off-grid wall " + label)
			check(s.region_rect == Rect2(row[4], row[5], row[6], row[7])
				and bounds.encloses(s.region_rect), "Wrong region " + label)
			count += 1
	print(count, " wall regions checked")

func run() -> void:
	var depth := Node2D.new()
	depth.y_sort_enabled = true
	root.add_child(wall)
	root.add_child(depth)
	wall.reparent(depth)
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = Vector2(12, 6)
	shape.shape = rect
	shape.position = Vector2(0, -3)
	player.add_child(shape)
	player.add_to_group("player")
	root.add_child(player)
	var data = JSON.parse_string(FileAccess.get_file_as_string("res://city_wall/city_wall.json"))
	var art = JSON.parse_string(FileAccess.get_file_as_string("res://city_wall/v7/ring.json"))
	await physics_frame
	await physics_frame
	check(wall.get_node("WallCollision").get_child_count() == data.solids.size(), "Collision count")
	check(wall._barriers.size() == 7, "Road gates")
	check(art.river.size() == 2, "River crossings")
	check_wall_regions(art)
	var max_pages := 0
	var count := 0
	for t in data.towers:
		var pos := Vector2(t.pos[0], t.pos[1])
		root.canvas_transform = Transform2D(0.0, root.get_visible_rect().size * 0.5 - pos)
		wall._process(0)
		var active := 0
		for page in wall._pages:
			if page.active:
				active += 1
				check(page.sprites[0].texture != null, "Texture missing: " + page.path)
			for sprite in page.sprites:
				if sprite.position.distance_to(pos) < 480:
					check(sprite.texture != null, "Unloaded near " + str(pos))
		max_pages = maxi(active, max_pages)
		check(active > 0, "No atlas at " + str(pos))
		count += 1
	print(count, " locations, peak nearby atlas count ", max_pages)
	for state in [false, true, false]:
		wall.gates_closed = state
		await physics_frame
		await physics_frame
		for g in art.gates:
			var p := Vector2(g[0],g[1])
			var d := Vector2(-sin(g[2]),cos(g[2])*0.55)*165.0
			for side in [-1.0,1.0]:
				check(travel(p,d*side) != state, "Gate at %s closed=%s" % [p, state])
		print("Both directions at seven gates, closed=", state, " failures so far ", errors)
	for r in art.river:
		var p := Vector2(r[0],r[1])
		var d := Vector2(cos(r[2]),sin(r[2])*.55)
		var cross := Vector2(-sin(r[2]),cos(r[2])*.55)*105
		for i in range(1,16):
			var mid: Vector2 = p + d*r[3]*i/16.0
			check(not travel(mid,cross) and not travel(mid,-cross), "River leak")
	var tested := 0
	for piece in data.pieces:
		if piece.gate != null: continue
		for quad in piece.polys:
			if quad.tex != "wall_walk": continue
			var a: Array = quad.pts
			var mid := Vector2(piece.pos[0],piece.pos[1]+177)
			for q in a:
				mid += Vector2(q[0],q[1])*.25
			var normal := Vector2(a[3][0]-a[0][0],a[3][1]-a[0][1]).normalized()*100
			for sign_ in [1,-1]:
				check(not travel(mid,sign_*normal),"Wall leak " + str(mid))
				tested += 1
	print(tested, " wall approaches")
	var target = wall._pages[0].sprites[0]
	player.global_position = target.position + target.offset + target.region_rect.size * 0.5
	for i in 22: await physics_frame
	check(target.modulate.a < 0.45, "Player behind wall")
	player.global_position = target.position + Vector2(0,85)
	for i in 22: await physics_frame
	check(target.modulate.a > 0.95, "Player in front")
	wall.build()
	await physics_frame
	check(wall._barriers.size() == 7, "Rebuild gate count")
	print("Outer ring check failures: ",errors)
	quit(1 if errors else 0)
