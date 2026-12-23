// Ground v3 cache: the live tile ground drawn once around the camera (World.gd _ground_cache_*), shown here with
// the living wind. Same wind as the clouds and the base grass (World.gd _wind).
//
// Precise, not wavy: the grass moves in tufts (clumps of ~7 x 5 game px), each shifted by WHOLE game pixels, each
// with its own stiffness and beat, so blades flick and settle instead of the field warping like water.
// Real near-ground wind is gusty and veers: gusts arrive as fronts travelling downwind, and inside them the local
// direction swings up to ~35 deg either side of the mean wind; between gusts the grass only stirs.
// Earth and path dust stay still.
shader_type canvas_item;

uniform sampler2D ctrl_a : filter_linear;       // r golden, g deep, b moss, a earth / dust by the paths (still)
uniform sampler2D colour_map : filter_linear;   // a: which lawn variant shows (same pick as ground_v3)
uniform sampler2DArray blades : filter_linear, repeat_enable;     // refined lawn blade tufts (RGBA), 3 variants
uniform sampler2DArray bend : filter_linear, repeat_enable;      // how far each tuft can bend (0..1)
uniform float tile_world = 512.0;
uniform vec3 blade_ref = vec3(0.4052, 0.6289, 0.2214);           // lawn ground colour the blades were painted on
uniform float blade_px = 6.0;                                    // tip travel in a full gust (game px)
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform vec2 cache_world = vec2(1536.0, 1024.0);   // world px covered by the cached picture
uniform vec2 map_origin = vec2(0.0);               // where this ground map's corner stands in the world (the city round the castle)
uniform vec2 cache_org = vec2(0.0);                // world position of its top-left corner
uniform float wind_angle = 0.0;
uniform vec2 drift = vec2(0.0);
uniform float sway_hz = 0.6;
uniform float calm_px = 1.6;                    // stirring between gusts (game px)
uniform float gust_px = 3.2;                    // bend inside a gust front
uniform float veer = 0.6;                       // radians the local wind can swing (~35 deg)
uniform float sheen = 0.0; 
uniform float gust_sheen = 0.0;                // no light patches: gusts show only by the blades bending               // whole-lawn brightening inside a gust front
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);
uniform float player_radius = 20.0;
uniform float player_push = 3.0;

varying vec2 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy - map_origin;
}

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

void fragment() {
	vec2 gp = floor(world);                                         // game pixel
	vec4 A = texture(ctrl_a, world / world_size);
	float m = 1.0 - smoothstep(0.25, 0.6, A.a);
	// how much of this spot is plain lawn (where the refined blades grow), and which variant the ground used
	float wg = A.r, wd = A.g * (1.0 - A.r * 0.5), wm = A.b * 0.8;
	float wl = clamp(1.0 - wg - wd - wm, 0.0, 1.0) * m;
	float sel = texture(colour_map, world / world_size).a * 2.0;
	float vi = min(floor(sel) + step(0.5, fract(sel)), 2.0);

	// gusty, veering wind (shared with the clouds): fronts travel downwind, the direction swings in space and time
	vec2 adv = gp + map_origin - drift;
	float a = wind_angle + veer * (vnoise(adv / 700.0 + vec2(TIME * 0.05, 0.0)) * 2.0 - 1.0);
	vec2 dir = vec2(cos(a), sin(a));
	// gust bands ("cat's paws"): stretched across the wind, short along it, in the wind's own frame so they never
	// line up with the screen; two rotated octaves keep the shapes organic
	vec2 wa = vec2(cos(wind_angle), sin(wind_angle));
	vec2 wf = vec2(dot(adv, wa), dot(adv, vec2(-wa.y, wa.x)));
	float gn = vnoise(wf / vec2(70.0, 300.0)) * 0.7 + vnoise(mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * wf / vec2(35.0, 110.0) + 7.0) * 0.3;
	float front = smoothstep(0.58, 0.78, gn);
	float gust = front * (0.6 + 0.4 * vnoise(adv / 60.0));
	float beat = sin(TIME * 6.2832 * sway_hz + dot(gp, vec2(0.071, 0.113)) + vnoise(gp / 9.0) * 6.2832);
	float push = calm_px * (0.5 + 0.5 * beat) + blade_px * gust * (0.75 + 0.25 * beat);
	vec2 flow = vec2(dir.x, dir.y * 0.35) * push;
	float press = 0.0;
	vec2 d = world + map_origin - player_pos;
	float r = player_radius + 6.0 * clamp(length(player_vel) / 120.0, 0.0, 1.0);
	float dl = length(d);
	if (dl < r) {
		press = pow(1.0 - dl / r, 1.2);
		flow += normalize(d + vec2(0.001)) * player_push * press - player_vel * 0.01 * press;
	}

	// the lawn's own painted grass moves too (whole game pixels), so the whole field visibly answers the wind
	vec2 off = round(flow * 1.0 * m);
	vec2 lp = gp - cache_org;
	float edge = min(min(lp.x, cache_world.x - lp.x), min(lp.y, cache_world.y - lp.y));
	if (edge < 6.0) off = vec2(0.0);
	vec4 col = texture(TEXTURE, (gp + 0.5 - off - cache_org) / cache_world);

	// refined lawn blades: bent by the wind in proportion to each tuft's bend mask, tips lean downwind
	if (wl > 0.05) {
		vec2 tuv0 = world / tile_world + vi * vec2(0.37, 0.61);        // same placement as the ground tile, full res
		vec2 buv = tuv0;
		for (int i = 0; i < 3; i++) {
			float fl = texture(bend, vec3(buv, vi)).r;
			buv = tuv0 - round(flow * fl) / tile_world;
		}
		vec4 bl = texture(blades, vec3(buv, vi));
		// blades take the local lawn colour (light, shade, warm zones) from the cached ground
		vec3 tint = clamp(col.rgb / max(blade_ref, vec3(0.05)), vec3(0.55), vec3(1.5));
		vec3 brgb = bl.rgb * tint * (1.0 + sheen * gust * step(0.5, length(flow)));
		col.rgb = mix(col.rgb, brgb, bl.a * smoothstep(0.05, 0.4, wl));
	}
	// gust fronts show as lighter bands sweeping across the lawn (blades laid over show their pale side)
	// laid-over grass shows its pale, sun-catching side; the band edges are crisp so each gust can be followed
	float band = smoothstep(0.05, 0.75, gust) * m;       // soft: a faint sheen, not painted light patches
	col.rgb = mix(col.rgb, col.rgb * vec3(1.0 + gust_sheen, 1.0 + gust_sheen * 0.95, 1.0 + gust_sheen * 0.35), band);
	col.rgb *= 1.0 - 0.10 * press * m;
	COLOR = col;
}
