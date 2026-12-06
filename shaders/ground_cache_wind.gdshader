// Ground v3 cache: the live tile ground drawn once around the camera (World.gd _ground_cache_*), shown here with
// the living wind. Same wind as the clouds and the base grass (World.gd _wind).
//
// Precise, not wavy: the grass moves in tufts (clumps of ~7 x 5 game px), each shifted by WHOLE game pixels, each
// with its own stiffness and beat, so blades flick and settle instead of the field warping like water.
// Real near-ground wind is gusty and veers: gusts arrive as fronts travelling downwind, and inside them the local
// direction swings up to ~35 deg either side of the mean wind; between gusts the grass only stirs.
// Earth and path dust stay still.
shader_type canvas_item;

uniform sampler2D ctrl_a : filter_linear;       // a: earth / dust by the paths (still)
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform vec2 cache_world = vec2(1536.0, 1024.0);   // world px covered by the cached picture
uniform vec2 cache_org = vec2(0.0);                // world position of its top-left corner
uniform float wind_angle = 0.0;
uniform vec2 drift = vec2(0.0);
uniform float sway_hz = 0.6;
uniform float calm_px = 0.7;                    // stirring between gusts (game px)
uniform float gust_px = 3.2;                    // bend inside a gust front
uniform float veer = 0.6;                       // radians the local wind can swing (~35 deg)
uniform float sheen = 0.11;                     // blades lying over in a gust show their lighter side
uniform vec2 player_pos = vec2(-9999.0);
uniform vec2 player_vel = vec2(0.0);
uniform float player_radius = 20.0;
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
	vec2 gp = floor(world);                                         // game pixel
	float m = 1.0 - smoothstep(0.25, 0.6, texture(ctrl_a, world / world_size).a);
	vec2 off = vec2(0.0);
	float lay = 0.0, press = 0.0;
	if (m > 0.01) {
		// tuft this pixel belongs to (rows staggered so tufts do not line up in a grid)
		vec2 tc = floor(vec2(gp.x + 3.0 * mod(floor(gp.y / 5.0), 2.0), gp.y) / vec2(7.0, 5.0));
		float h1 = hash(tc), h2 = hash(tc + 17.3);
		// gusty, veering wind: the field is carried downwind; direction swings slowly in space and time
		vec2 adv = gp - drift;
		float a = wind_angle + veer * (vnoise(adv / 700.0 + vec2(TIME * 0.05, 0.0)) * 2.0 - 1.0);
		vec2 dir = vec2(cos(a), sin(a));
		float front = smoothstep(0.55, 0.80, vnoise(adv / 230.0));      // gust fronts: sharp-edged, travelling
		float gust = front * (0.6 + 0.4 * vnoise(adv / 60.0));
		// each tuft: own stiffness and beat; a gust bends it over, then it flicks back and forth
		float stiff = 0.6 + 0.8 * h1;
		float beat = sin(TIME * 6.2832 * sway_hz * (0.85 + 0.3 * h2) + h1 * 6.2832);
		float bend = (calm_px * (0.5 + 0.5 * beat) + gust_px * gust * (0.75 + 0.25 * beat)) / stiff;
		off = vec2(dir.x, dir.y * 0.35) * bend;
		lay = gust;
		vec2 d = world - player_pos;
		float r = player_radius + 6.0 * clamp(length(player_vel) / 120.0, 0.0, 1.0);
		float dl = length(d);
		if (dl < r) {
			press = pow(1.0 - dl / r, 1.2);
			off += normalize(d + vec2(0.001)) * player_push * press - player_vel * 0.01 * press;
		}
		off = round(off * m);                                       // whole game pixels: crisp, pixel-art motion
		vec2 lp = gp - cache_org;
		float edge = min(min(lp.x, cache_world.x - lp.x), min(lp.y, cache_world.y - lp.y));
		if (edge < 6.0) off = vec2(0.0);
	}
	vec2 src = gp + 0.5 - off;                                       // sample from upwind: blades lean downwind
	vec4 col = texture(TEXTURE, (src - cache_org) / cache_world);
	col.rgb *= 1.0 + sheen * lay * m * step(0.5, length(off)) - 0.10 * press * m;
	COLOR = col;
}
