// The grass growing over building and wall bases (tools/base_grass.py), swaying in the shared wind
// (World.gd _wind): every blade pixel is shifted sideways by an amount that grows with its height above the root line
// (root_tex), so blades bend from the base; gusts travel downwind at the surface-wind speed, stems sway at ~0.55 Hz,
// and the grass is pushed aside around Kael.
shader_type canvas_item;

uniform sampler2D root_tex : filter_linear;      // per column: root line, as a fraction of the strip height
uniform vec2 size_world = vec2(100.0, 20.0);     // strip size in world px
uniform float wind_angle = 0.0;
uniform vec2 drift = vec2(0.0);
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);

varying vec2 world;

void vertex() { world = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy; }

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void fragment() {
	float root = texture(root_tex, vec2(UV.x, 0.5)).r;
	float hgt = clamp((root - UV.y) * size_world.y / 14.0, 0.0, 1.0);     // 0 at the root, 1 at ~14 world px up
	float bend = hgt * hgt;
	vec2 dir = vec2(cos(wind_angle), sin(wind_angle));
	vec2 adv = world - drift;
	float gust = smoothstep(0.35, 0.85, vnoise(adv / 520.0)) * smoothstep(0.3, 0.8, vnoise(adv / 40.0));
	float sway = sin(TIME * 3.4557 + world.x * 0.19 + sin(world.x * 0.031) * 2.0);
	float dx = dir.x * (1.2 + 2.6 * gust) + sway * (0.8 + 0.8 * gust);
	vec2 d = world - player_pos;
	float r = 26.0, dl = length(d);
	if (dl < r) dx += sign(d.x) * 5.0 * pow(1.0 - dl / r, 1.3) - player_vel.x * 0.015 * (1.0 - dl / r);
	vec4 c = texture(TEXTURE, UV - vec2(dx * bend / size_world.x, 0.0));
	c.rgb *= 1.0 + 0.06 * gust * bend;
	COLOR = c;
}
