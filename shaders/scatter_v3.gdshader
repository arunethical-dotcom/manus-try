// Ground v3 scatter: every tuft, pebble, leaf and low plant (tools/ground_v3.py) in one MultiMesh.
// INSTANCE_CUSTOM = the item's rectangle in the atlas (px); instance colour rgb = tint, alpha = how much it sways.
// Grass sways in the shared wind (World.gd _wind) like the base grass, bending from the root, and parts around Kael.
shader_type canvas_item;

uniform vec2 atlas_size = vec2(1024.0, 512.0);
uniform float wind_angle = 0.0;
uniform vec2 drift = vec2(0.0);
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void vertex() {
	vec4 r = INSTANCE_CUSTOM;
	float h = 1.0 - UV.y;                       // 0 at the root, 1 at the top
	float amt = COLOR.a;
	COLOR.a = 1.0;
	UV = (r.xy + UV * r.zw) / atlas_size;
	if (amt > 0.0) {
		vec2 world = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
		float wpx = max(length(MODEL_MATRIX[0].xy), 0.001);       // local units -> world px
		vec2 dir = vec2(cos(wind_angle), sin(wind_angle));
		vec2 adv = world - drift;
		float gust = smoothstep(0.35, 0.85, vnoise(adv / 520.0)) * smoothstep(0.3, 0.8, vnoise(adv / 40.0));
		float sway = sin(TIME * 3.4557 + world.x * 0.19 + sin(world.x * 0.031) * 2.0);
		float dx = dir.x * (1.2 + 2.6 * gust) + sway * (0.8 + 0.8 * gust);
		vec2 d = world - player_pos;
		float rr = 28.0, dl = length(d);
		if (dl < rr) dx += sign(d.x) * 6.0 * pow(1.0 - dl / rr, 1.3) - player_vel.x * 0.015 * (1.0 - dl / rr);
		VERTEX.x += dx * h * h * amt / wpx * sign(MODEL_MATRIX[0].x);
	}
}

void fragment() {
	COLOR = texture(TEXTURE, UV) * COLOR;
}
