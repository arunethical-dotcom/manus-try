// Light map for the cloud shadows (rendered into a tiny SubViewport, ~1/16 of the screen, then stretched
// smoothly over the screen by cloud_shadows.gdshader; the shadows are soft, so the low resolution does not show).
// Sunlight with drifting cumulus cloud shadows, in world space over everything outdoors (ground, walls, buildings).
// Real fair-weather cumulus, at the game's ~15 px/m (Kael 26 px ~ 1.75 m):
//  * clouds ~100-1000 m across -> shadows 1.5k-15k px (most are bigger than a screen), ~30% sky cover
//  * drift with the wind at cloud level (~6.5 m/s, ~1 km up); one shared wind with the grass (see World.gd _wind)
//  * shadow ~50% of clear-sky sunlight (measured: ~500 vs ~1000 W/m2), cool tint
//  * sunlit gaps beside clouds read brighter than clear sky (cloud enhancement, ~+10%)
//  * edges softened by the sun's 0.53 deg disc at ~1 km cloud base (~9 m) plus the cloud's fuzzy edge
//  * clouds form and dissolve slowly (~15 min)
shader_type canvas_item;

uniform vec2 view_origin = vec2(0.0);
uniform vec2 view_size = vec2(960.0, 540.0);
uniform vec2 drift = vec2(0.0);
uniform float shadow_strength = 0.50;
uniform float enhancement = 0.10;
uniform float cover_bias = 0.53;               // lower = more cloud (0.47: fair-weather cumulus, a shadow passes every minute or so)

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
	vec2 x = w - drift;
	float k = 1.0 / 650.0;                        // game scale: several shadows on screen, edges visibly drifting
	vec2 q = x * k;
	vec2 warp = vec2(fbm(q * 0.7, 9.0, 3), fbm(q * 0.7 + vec2(5.0, 0.0), 19.0, 3)) - 0.5;
	vec2 p = q + warp * 1.6;
	float e = TIME / 900.0, i = floor(e), fr = smoothstep(0.0, 1.0, fract(e));
	float n = mix(fbm(p + vec2(i * 31.7, -i * 12.3), 3.0, 5), fbm(p + vec2((i + 1.0) * 31.7, -(i + 1.0) * 12.3), 3.0, 5), fr);
	float lob = fbm(q * 4.0, 41.0, 4);
	return clamp((n + (lob - 0.5) * 0.14 - cover_bias) / 0.06, 0.0, 1.0);
}

void fragment() {
	vec2 w = view_origin + UV * view_size;
	float c = cover(w) * 0.4;
	c += (cover(w + vec2(15.0, 0.0)) + cover(w - vec2(15.0, 0.0)) + cover(w + vec2(0.0, 15.0)) + cover(w - vec2(0.0, 15.0))) * 0.15;
	float ring = (cover(w + vec2(60.0, 20.0)) + cover(w - vec2(60.0, 20.0)) + cover(w + vec2(-20.0, 60.0)) + cover(w + vec2(20.0, -60.0))) * 0.25;
	float L = 1.0 - shadow_strength * c + enhancement * clamp(ring * 2.2, 0.0, 1.0) * (1.0 - c);
	COLOR = vec4(L / 1.2, 0.0, 0.0, 1.0);          // light level, stored /1.2 so it fits 0..1
}
