// Sunlight with drifting cumulus cloud shadows, in world space over everything outdoors (ground, walls, buildings).
// Real fair-weather cumulus, at the game's ~15 px/m (Kael 26 px ~ 1.75 m):
//  * clouds ~100-1000 m across -> shadows 1.5k-15k px (most are bigger than a screen), ~30% sky cover
//  * drift with the wind at cloud level, ~5 m/s -> 75 px/s, same heading as the grass wind
//  * shadow ~50% of clear-sky sunlight (measured: ~500 vs ~1000 W/m2), cool tint
//  * sunlit gaps beside clouds read brighter than clear sky (cloud enhancement, ~+10%)
//  * edges softened by the sun's 0.53 deg disc at ~1 km cloud base (~9 m) plus the cloud's fuzzy edge
//  * clouds form and dissolve slowly (~15 min)
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear;
uniform vec2 view_origin = vec2(0.0);        // world position of the screen's top-left
uniform vec2 view_size = vec2(960.0, 540.0); // world size of the screen
uniform float wind_speed = 75.0;             // px/s
uniform float wind_angle = 0.35;
uniform float shadow_strength = 0.50;
uniform float enhancement = 0.10;
uniform float cover_bias = 0.53;             // higher -> fewer clouds

float h(vec2 p, float s) { return fract(sin(dot(p, vec2(127.1, 311.7)) + s * 74.7) * 43758.5453); }
float vn(vec2 p, float s) {
	vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f);
	return mix(mix(h(i, s), h(i + vec2(1, 0), s), u.x), mix(h(i + vec2(0, 1), s), h(i + vec2(1, 1), s), u.x), u.y);
}
float fbm(vec2 p, float s, int oct) {
	float v = 0.0, a = 1.0, t = 0.0, f = 1.0;
	for (int o = 0; o < oct; o++) { v += vn(p * f, s + float(o)) * a; t += a; a *= 0.5; f *= 2.03; }
	return v / t;
}
float cover(vec2 w) {
	vec2 dir = vec2(cos(wind_angle), sin(wind_angle));
	vec2 x = w - dir * wind_speed * TIME;
	float k = 1.0 / 5200.0;
	vec2 q = x * k;
	vec2 warp = vec2(fbm(q * 0.7, 9.0, 3), fbm(q * 0.7 + vec2(5.0, 0.0), 19.0, 3)) - 0.5;
	vec2 p = q + warp * 1.6;
	float e = TIME / 900.0, i = floor(e), fr = smoothstep(0.0, 1.0, fract(e));
	float n = mix(fbm(p + vec2(i * 31.7, -i * 12.3), 3.0, 5), fbm(p + vec2((i + 1.0) * 31.7, -(i + 1.0) * 12.3), 3.0, 5), fr);
	float lob = fbm(q * 4.0, 41.0, 4);
	return clamp((n + (lob - 0.5) * 0.14 - cover_bias) / 0.06, 0.0, 1.0);
}

void fragment() {
	vec2 w = view_origin + SCREEN_UV * view_size;
	// penumbra (~9 m): average over a small disc; enhancement rim: wider ring
	float c = cover(w) * 0.4;
	c += (cover(w + vec2(45.0, 0.0)) + cover(w - vec2(45.0, 0.0)) + cover(w + vec2(0.0, 45.0)) + cover(w - vec2(0.0, 45.0))) * 0.15;
	float ring = (cover(w + vec2(180.0, 60.0)) + cover(w - vec2(180.0, 60.0)) + cover(w + vec2(-60.0, 180.0)) + cover(w + vec2(60.0, -180.0))) * 0.25;
	float L = 1.0 - shadow_strength * c + enhancement * clamp(ring * 2.2, 0.0, 1.0) * (1.0 - c);
	vec3 cool = vec3(0.86, 0.92, 1.06), warm = vec3(1.04, 1.01, 0.94);
	vec3 tint = mix(cool, warm, clamp((L - (1.0 - shadow_strength)) / shadow_strength, 0.0, 1.0));
	vec3 col = texture(screen_tex, SCREEN_UV).rgb;
	COLOR = vec4(clamp(col * L * tint, 0.0, 1.0), 1.0);
}
