extends SceneTree
# drives the real scene and the real Kael: wall solid, gates open, fade
var world
var P: CharacterBody2D
var out := []
func _initialize() -> void:
	world = load("res://scenes/Main.tscn").instantiate()
	root.add_child(world)
	run()
func say(s): print("T: ", s)
func go(a: Vector2, b: Vector2) -> Vector2:      # straight walk, stops at the first thing solid
	P.global_position = a
	var n := int(ceil(a.distance_to(b) / 4.0))
	for i in n:
		if P.move_and_collide((b - a) / n) != null:
			break
	return P.global_position
func run() -> void:
	for i in 10: await physics_frame
	P = world.player
	P.set_physics_process(false)
	var W: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://city_wall/city_wall.json"))
	var cw: Node2D = world.depth.get_node("CityWall")
	say("CityWall at %s under %s (y sort %s), children %d, player in group %s, player layer %d mask %d" % [cw.global_position, cw.get_parent().name, cw.get_parent().y_sort_enabled, cw.get_child_count(), P.is_in_group("player"), P.collision_layer, P.collision_mask])
	# 1. every section, from both sides, straight at it
	var through := 0; var tried := 0
	for p in W["pieces"]:
		if p["gate"] != null: continue
		var q: Dictionary = p["polys"][p["polys"].size() - 1]
		if q["tex"] == "wall_walk": continue
		var o := Vector2(p["pos"][0], p["pos"][1])
		var a := o + Vector2(q["pts"][0][0], q["pts"][0][1]); var b := o + Vector2(q["pts"][1][0], q["pts"][1][1])
		var d := (b - a).normalized(); var nn := Vector2(d.y, -d.x)
		if nn.y > 0 or (absf(nn.y) < 0.01 and nn.x < 0): nn = -nn
		var m := (a + b) * 0.5
		var far := 70.0 * absf(nn.y) * 0.0 + 96.0
		for s in [[m - nn * 60.0, m + nn * (far + 60.0)], [m + nn * (far + 60.0), m - nn * 60.0]]:
			tried += 1
			var e := go(s[0], s[1])
			if e.distance_to(s[1]) < 8.0:
				through += 1; out.append(["wall", m, p["angle_deg"]])
		if tried % 200 == 0: await physics_frame
	say("wall: %d walks straight at it from both sides, got through %d" % [tried, through])
	# 2. river chains
	var ct := 0; var cn := 0
	var C: Array = W["chain"]
	for i in range(1, C.size()):
		var a := Vector2(C[i-1][0], C[i-1][1]); var b := Vector2(C[i][0], C[i][1])
		if a.distance_to(b) > 120: continue
		var d := (b - a).normalized(); var nn := Vector2(-d.y, d.x); var m := (a + b) * 0.5
		for s in [1.0, -1.0]:
			cn += 1
			if go(m - nn * 90.0 * s, m + nn * 90.0 * s).distance_to(m + nn * 90.0 * s) < 8.0:
				ct += 1; out.append(["chain", m])
	say("chain: %d walks, got through %d" % [cn, ct])
	# 3. gates: along the road through each, both ways
	for g in W["gates"]:
		var c := Vector2(g["pos"][0], g["pos"][1]); var an := deg_to_rad(float(g["angle_deg"])); var ok := [false, false]; var used := ""
		for deg in range(0, 180, 5):
			var v := Vector2.from_angle(deg_to_rad(deg)) * 260.0
			if absf(v.y) < 60 and absf(v.x) < 60: continue
			var f := go(c - v, c + v).distance_to(c + v) < 8.0
			var bk := go(c + v, c - v).distance_to(c - v) < 8.0
			if f and bk:
				ok = [true, true]; used += "%d " % deg
		say("gate %s: in %s, out %s   (straight lines that pass, deg: %s)" % [g["name"], ok[0], ok[1], used])
		await physics_frame
	# 4. fade: every 3rd piece / tower
	var fn := 0; var fbad := 0; var front_bad := 0; var others := 0
	var T := []
	for ch in cw.get_children():
		for k in ch.get_children():
			if k is Area2D: T.append([ch, k])
	say("things that can fade: %d" % T.size())
	for i in range(0, T.size(), 3):
		var tg: Node2D = T[i][0]; var ar: Area2D = T[i][1]
		var pts: PackedVector2Array = (ar.get_child(0) as CollisionPolygon2D).polygon
		var c := Vector2.ZERO
		for p in pts: c += p
		c = ar.get_global_transform() * (c / pts.size())
		if c.y >= tg.global_position.y - 4: continue
		fn += 1
		P.global_position = Vector2(-9000, -9000)
		for k in 16: await physics_frame
		P.global_position = c
		for k in 18: await physics_frame
		if tg.modulate.a > 0.4: fbad += 1; out.append(["nofade", tg.global_position, tg.modulate.a])
		for z in T:
			if (z[0] as Node2D).modulate.a < 0.9 and (z[0] as Node2D).global_position.distance_to(c) > 900: others += 1
		P.global_position = Vector2(-9000, -9000)
		for k in 16: await physics_frame
		P.global_position = Vector2(c.x, tg.global_position.y + 60)      # in front of it
		for k in 18: await physics_frame
		if tg.modulate.a < 0.9: front_bad += 1; out.append(["front", tg.global_position, tg.modulate.a])
	say("fade: %d checked, stayed solid while he was behind %d, faded while he was in front %d, far ones faded %d" % [fn, fbad, front_bad, others])
	for o in out.slice(0, 40): say(str(o))
	quit()
