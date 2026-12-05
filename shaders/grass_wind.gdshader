// Living wind on the painted grass (ground v2 chunks), plus grass pushed aside where Kael walks.
//
// Based on field measurements of wind over grass and crops:
//  * light breeze ~3 m/s at grass height (measured honami range 2.6-4.4 m/s); with Kael 26 px ~ 1.75 m the world
//    scale is ~15 px/m, so gusts travel downwind at ~45 px/s
//  * single stems sway at ~0.5-0.6 Hz (period ~1.8 s)
//  * gusts are slow, low-frequency events (< 0.1 Hz: one every 10+ s) that sweep across the field as travelling
//    patches ("honami"): bands of grass bent together, showing a lighter sheen where the blades lie over
//  * one shared wind with the clouds (World.gd _wind): the surface wind is the cloud-level wind turned ~25 deg to
//    the left (friction near the ground, northern hemisphere) at ~45% of its speed (~2.9 m/s)
// The grass is baked into the texture, so motion is a small, smoothly varying sampling offset along the wind
// (blades lean and spring back) plus the honami sheen. A world mask keeps paving and earth still.
shader_type canvas_item;

uniform sampler2D sway_mask : filter_linear;   // grass = 1, paving / earth = 0, covers the whole world
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform float chunk_world = 1024.0;             // world px covered by one chunk texture
uniform float wind_angle = 0.0;                 // surface wind direction (radians from +x), from World.gd
uniform vec2 drift = vec2(0.0);                 // how far the surface air has carried the gust field (world px)
uniform float sway_hz = 0.55;
uniform float lean_px = 1.6;                    // steady lean + sway amplitude in world px
uniform float gust_px = 2.6;                    // extra bend inside a gust
uniform float sheen = 0.07;                     // honami brightening
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);
uniform float player_radius = 22.0;             // ~1.5 m
uniform float player_push = 3.0;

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
	float m = texture(sway_mask, world / world_size).r;
	vec4 col;
	if (m < 0.01) {
		col = texture(TEXTURE, UV);
	} else {
		// surface turbulence: the direction flickers +-~8 deg over a few seconds around the mean surface wind
		float a = wind_angle + 0.10 * sin(TIME * 0.9 + world.x * 0.002) + 0.05 * sin(TIME * 2.3 + world.y * 0.003);
		vec2 dir = vec2(cos(a), sin(a));
		vec2 adv = world - drift;                                          // field carried downwind
		// gusts: big slow envelope (tens of metres, one every 10+ s) times honami patches (2-5 m)
		float env = smoothstep(0.35, 0.85, vnoise(adv / 520.0));
		float patch = vnoise(adv / 40.0);                                   // one octave (cheaper)
		float gust = env * smoothstep(0.30, 0.80, patch);
		// stem sway: ~0.55 Hz, phase varies over the field so neighbours are not in lockstep
		float ph = sin(world.x * 0.183) * 2.1 + sin(world.y * 0.231 + world.x * 0.07) * 2.1 + dot(world, dir) * 0.012;   // no noise lookup
		float sway = sin(TIME * 6.2832 * sway_hz + ph) * (0.45 + 0.55 * env);
		vec2 off = dir * (lean_px * (0.35 + 0.65 * sway) + gust_px * gust);
		// player: grass pressed outward around the feet, a little further behind while walking
		vec2 d = world - player_pos;
		float r = player_radius + 6.0 * clamp(length(player_vel) / 120.0, 0.0, 1.0);
		float dl = length(d);
		float press = 0.0;
		if (dl < r) {
			press = pow(1.0 - dl / r, 1.5);
			off += normalize(d + vec2(0.001)) * player_push * press;
			off -= player_vel * 0.012 * press;
		}
		// stay inside this chunk's texture: ease the offset out over the last few px of each chunk edge
		vec2 lp = UV * chunk_world;
		float edge = min(min(lp.x, chunk_world - lp.x), min(lp.y, chunk_world - lp.y));
		off *= m * smoothstep(0.0, 8.0, edge);
		// sample from upwind so the blades appear to lean downwind
		col = texture(TEXTURE, UV - off / chunk_world);
		col.rgb *= 1.0 + sheen * gust * m - 0.10 * press * m;          // sheen in gusts, flattened grass darker
	}
	COLOR = col;
}
