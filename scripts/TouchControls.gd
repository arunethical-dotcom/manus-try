extends CanvasLayer
## On-screen controls for phones and tablets. Hidden on desktop unless run with --touch.
## Left half of the screen: a floating joystick (appears where the thumb lands).
## Right side: Attack, Use (E), Run (toggle) and Map buttons. Multi-touch safe.

const BASE := Vector2(960, 540)
const STICK_R := 46.0          # how far the knob can travel
const DEAD := 0.18

var stick_touch := -1
var stick_origin := Vector2(110, 430)
var stick_knob := Vector2.ZERO
var running := false
var buttons := []               # [{name, action, pos, r, label, touch, toggle}]
var canvas: Control

func _ready() -> void:
	layer = 100
	var on := OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios") \
		or "--touch" in OS.get_cmdline_user_args()
	if not on:
		set_process_input(false)
		visible = false
		return
	buttons = [
		{"name": "attack", "action": "attack", "pos": Vector2(880, 440), "r": 40.0, "label": "ATK", "touch": -1, "toggle": false},
		{"name": "use", "action": "interact", "pos": Vector2(800, 486), "r": 30.0, "label": "USE", "touch": -1, "toggle": false},
		{"name": "run", "action": "run", "pos": Vector2(904, 352), "r": 26.0, "label": "RUN", "touch": -1, "toggle": true},
		{"name": "map", "action": "toggle_map", "pos": Vector2(912, 200), "r": 22.0, "label": "MAP", "touch": -1, "toggle": false},
	]
	canvas = Control.new()
	canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	canvas.draw.connect(_draw_ui)
	add_child(canvas)
	if "--touchtest" in OS.get_cmdline_user_args():
		_touch_test()

func _touch_test() -> void:
	# simulate a thumb on the stick and one on ATK, in window pixels
	await get_tree().create_timer(0.3).timeout
	var sc := Vector2(get_window().size) / BASE
	var t := InputEventScreenTouch.new(); t.index = 0; t.pressed = true; t.position = Vector2(200, 430) * sc
	Input.parse_input_event(t)
	var d := InputEventScreenDrag.new(); d.index = 0; d.position = Vector2(236, 400) * sc
	Input.parse_input_event(d)
	var a := InputEventScreenTouch.new(); a.index = 1; a.pressed = true; a.position = Vector2(880, 440) * sc
	Input.parse_input_event(a)
	await get_tree().process_frame
	await get_tree().process_frame
	print("TOUCHTEST stick=", stick_touch, " knob=", stick_knob, " atk=", buttons[0].touch)

func _to_base(p: Vector2) -> Vector2:
	# Godot already maps touches into the 960x540 canvas space
	return p

func _input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		var p := _to_base(e.position)
		if e.pressed:
			for b in buttons:
				if b.touch == -1 and p.distance_to(b.pos) < b.r * 1.35:
					b.touch = e.index
					_press(b, true)
					get_viewport().set_input_as_handled()
					canvas.queue_redraw()
					return
			if stick_touch == -1 and p.x < BASE.x * 0.5:
				stick_touch = e.index
				stick_origin = p
				stick_knob = Vector2.ZERO
				get_viewport().set_input_as_handled()
		else:
			if e.index == stick_touch:
				stick_touch = -1
				stick_knob = Vector2.ZERO
				_apply_stick()
			for b in buttons:
				if b.touch == e.index:
					b.touch = -1
					_press(b, false)
		canvas.queue_redraw()
	elif e is InputEventScreenDrag and e.index == stick_touch:
		var d: Vector2 = _to_base(e.position) - stick_origin
		stick_knob = d.limit_length(STICK_R)
		_apply_stick()
		get_viewport().set_input_as_handled()
		canvas.queue_redraw()

func _apply_stick() -> void:
	var v := stick_knob / STICK_R
	var dirs := {"move_right": v.x, "move_left": -v.x, "move_down": v.y, "move_up": -v.y}
	for act in dirs:
		if not InputMap.has_action(act):
			continue
		var s: float = clamp(dirs[act], 0.0, 1.0)
		if s > DEAD:
			Input.action_press(act, s)
		else:
			Input.action_release(act)
	# push the stick far = run, unless the RUN toggle already holds it
	if InputMap.has_action("run") and not running:
		if v.length() > 0.97:
			Input.action_press("run")
		else:
			Input.action_release("run")

func _press(b: Dictionary, down: bool) -> void:
	if not InputMap.has_action(b.action):
		return
	if b.toggle:
		if not down:
			return
		running = not running
		if running:
			Input.action_press(b.action)
		else:
			Input.action_release(b.action)
		return
	var ev := InputEventAction.new()
	ev.action = b.action
	ev.pressed = down
	Input.parse_input_event(ev)

func _draw_ui() -> void:
	var font := ThemeDB.fallback_font
	if stick_touch != -1:
		canvas.draw_circle(stick_origin, STICK_R + 14, Color(0, 0, 0, 0.22))
		canvas.draw_arc(stick_origin, STICK_R + 14, 0, TAU, 48, Color(1, 1, 1, 0.45), 2.0, true)
		canvas.draw_circle(stick_origin + stick_knob, 22, Color(1, 1, 1, 0.55))
	else:
		canvas.draw_arc(Vector2(110, 430), STICK_R + 14, 0, TAU, 48, Color(1, 1, 1, 0.18), 2.0, true)
		canvas.draw_circle(Vector2(110, 430), 22, Color(1, 1, 1, 0.16))
	for b in buttons:
		var lit: bool = b.touch != -1 or (b.toggle and running)
		canvas.draw_circle(b.pos, b.r, Color(0, 0, 0, 0.38 if lit else 0.24))
		canvas.draw_arc(b.pos, b.r, 0, TAU, 40, Color(1, 0.9, 0.6, 0.9) if lit else Color(1, 1, 1, 0.5), 2.0, true)
		var fs := 11 if b.r < 30 else 13
		var tw := font.get_string_size(b.label, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		canvas.draw_string(font, b.pos + Vector2(-tw / 2, fs * 0.36), b.label, HORIZONTAL_ALIGNMENT_LEFT, -1, fs,
			Color(1, 0.95, 0.8, 0.95) if lit else Color(1, 1, 1, 0.8))
