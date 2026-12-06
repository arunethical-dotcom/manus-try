// Ground v3 cache: the live tile ground is drawn once into a picture around the camera (World.gd _ground_cache_*),
// and this shader shows that picture with the living wind on it - the same wind as grass_wind.gdshader (ground v2)
// and the clouds (World.gd _wind): gust patches travelling downwind, stems swaying ~0.55 Hz, honami sheen, grass
// pressed aside around Kael. Earth and path dust stay still (ctrl_a alpha).
// Cost per pixel: 1 picture read + 1 mask read + 2 noise lookups, instead of the full tile mix.
shader_type canvas_item;

uniform sampler2D ctrl_a : filter_linear;       // a: earth / dust by the paths (still)
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform vec2 cache_world = vec2(1536.0, 1024.0);   // world px covered by the cached picture
uniform float wind_angle = 0.0;
uniform vec2 drift = vec2(0.0);
uniform float sway_hz = 0.55;
uniform float lean_px = 1.0;
uniform float gust_px = 1.8;
uniform float sheen = 0.06;
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);
uniform float player_radius = 22.0;
uniform float player_push = 2.5;

varying vec2 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void fragment() {
	float m = 1.0 - smoothstep(0.25, 0.6, texture(ctrl_a, world / world_size).a);
	vec2 off = vec2(0.0);
	float gust = 0.0, press = 0.0;
	if (m > 0.01) {
		float a = wind_angle + 0.10 * sin(TIME * 0.9 + world.x * 0.002) + 0.05 * sin(TIME * 2.3 + world.y * 0.003);
		vec2 dir = vec2(cos(a), sin(a));
		vec2 adv = world - drift;
		float env = smoothstep(0.35, 0.85, vnoise(adv / 520.0));
		gust = env * smoothstep(0.30, 0.80, vnoise(adv / 40.0));
		float ph = sin(world.x * 0.183) * 2.1 + sin(world.y * 0.231 + world.x * 0.07) * 2.1 + dot(world, dir) * 0.012;
		float sway = sin(TIME * 6.2832 * sway_hz + ph) * (0.45 + 0.55 * env);
		off = dir * (lean_px * (0.35 + 0.65 * sway) + gust_px * gust);
		vec2 d = world - player_pos;
		float r = player_radius + 6.0 * clamp(length(player_vel) / 120.0, 0.0, 1.0);
		float dl = length(d);
		if (dl < r) {
			press = pow(1.0 - dl / r, 1.5);
			off += normalize(d + vec2(0.001)) * player_push * press;
			off -= player_vel * 0.012 * press;
		}
		vec2 lp = UV * cache_world;
		float edge = min(min(lp.x, cache_world.x - lp.x), min(lp.y, cache_world.y - lp.y));
		off *= m * smoothstep(0.0, 8.0, edge);
	}
	vec4 col = texture(TEXTURE, UV - off / cache_world);
	col.rgb *= 1.0 + sheen * gust * m - 0.10 * press * m;
	COLOR = col;
}
