// Light map for the cloud shadows (rendered into a tiny SubViewport, ~1/16 of the screen, then stretched
// smoothly over the screen by cloud_shadows.gdshader).
// Defined cumulus shadows at game scale: each cloud is a separate cluster of round puffs (a big central dome with
// smaller lobes around it, flatter underneath) joined smoothly into one outline, with open sky between clouds -
// the classic fair-weather cumulus shape, not random noise. A faint fluffy wobble softens the outline.
//  * drift with the wind at cloud level; one shared wind with the grass (see World.gd _wind)
//  * shadow ~50% of clear-sky sunlight, cool tint (cloud_shadows.gdshader)
//  * sunlit ground right beside a cloud reads a touch brighter (cloud enhancement)
//  * puffs swell and shrink slowly, clouds form and fade over a few minutes
shader_type canvas_item;

uniform vec2 view_origin = vec2(0.0);
uniform vec2 view_size = vec2(960.0, 540.0);
uniform vec2 drift = vec2(0.0);
uniform float shadow_strength = 0.34;
uniform float enhancement = 0.0;               // no bright halo round a shadow (read as a painted add-on)
uniform float cell = 5600.0;                    // one cloud per cell at most (world px) - real cumulus: ~150-250 m across
uniform float presence = 0.50;                  // share of cells that hold a cloud
uniform float size = 4.2;                       // cloud size multiplier (1 = the old tree-sized puffs)
uniform float edge_px = 90.0;                   // softness of the shadow outline (world px): a wide, soft penumbra

float h1(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec2 h2(vec2 p) { return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453); }
float vn(vec2 p) {
	vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f);
	return mix(mix(h1(i), h1(i + vec2(1, 0)), u.x), mix(h1(i + vec2(0, 1)), h1(i + vec2(1, 1)), u.x), u.y);
}
float smin(float a, float b, float k) {
	float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
	return mix(b, a, h) - k * h * (1.0 - h);
}

// signed distance to the nearest cloud outline (negative inside)
float cloud_dist(vec2 x) {
	vec2 c0 = floor(x / cell);
	float d = 1e5;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 id = c0 + vec2(float(i), float(j));
			// clouds form and fade: each cell's cloud lives through a slow cycle of its own
			float life = sin(TIME / 160.0 + h1(id + 7.1) * 6.2832) * 0.5 + 0.5;
			if (h1(id) > presence) continue;
			float grow = smoothstep(0.0, 0.35, life);
			vec2 ctr = (id + 0.25 + 0.5 * h2(id + 3.3)) * cell;
			float s = size * (0.65 + 0.55 * h1(id + 11.0)) * grow;
			if (s < 0.05) continue;
			// central dome
			float dc = length((x - ctr) / vec2(1.0, 0.8)) - 190.0 * s;
			// 7 lobes around it, larger along the wind-spread long axis, flatter at the base
			for (int k = 0; k < 7; k++) {
				vec2 r = h2(id + float(k) * 1.7 + 5.0);
				float ang = r.x * 6.2832;
				vec2 o = vec2(cos(ang) * 1.3, sin(ang) * 0.8) * (150.0 + 70.0 * r.y) * s;
				float pr = (110.0 + 70.0 * h1(id + float(k) * 2.9)) * s
					* (0.9 + 0.1 * sin(TIME / 40.0 + float(k) * 1.3 + h1(id) * 6.0));
				dc = smin(dc, length(x - ctr - o) - pr, 45.0 * s);
			}
			d = min(d, dc);
		}
	}
	return d;
}

// real cloud shadow: the puff cluster gives the overall cumulus shape; its edge is eaten into by fractal billows
// (bigger bites, smaller bites) so it frays into wisps, and the sun's disc blurs the result into a wide, soft
// penumbra (~0.5 deg at ~1 km up -> several metres). Never a hard or stepped outline.
float fbm(vec2 p) {
	float v = 0.0, a = 0.5;
	for (int o = 0; o < 4; o++) { v += vn(p) * a; p = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p * 2.07 + 3.1; a *= 0.5; }
	return v;
}
float cover(vec2 w) {
	vec2 x = w - drift;
	float d = cloud_dist(x);
	if (d > 260.0 * size) return 0.0;
	// real cumulus outline: big lobes, then smaller and smaller bites (fractal), so the edge is lumpy and frayed
	float billow = (fbm(x / (110.0 * size) + vec2(TIME * 0.004, 0.0)) - 0.47) * 230.0 * size
	             + (fbm(x / 70.0 + 9.0) - 0.47) * 120.0 + (fbm(x / 22.0 + 3.0) - 0.47) * 40.0;      // ragged, slowly changing edge
	float dens = 1.0 - smoothstep(-edge_px, edge_px, d + billow);
	// thinner towards the rim: wisps let some sun through
	float thick = smoothstep(0.0, 1.0, (-(d + billow)) / (160.0 * size) + 0.5);
	return clamp(dens * (0.55 + 0.45 * thick), 0.0, 1.0);
}

void fragment() {
	vec2 w = view_origin + UV * view_size;
	float c = cover(w);
	vec2 x = w - drift;
	float near = enhancement > 0.0 ? 1.0 - smoothstep(0.0, 160.0 * size, cloud_dist(x)) : 0.0;          // sunlit ground just beside a cloud
	float L = 1.0 - shadow_strength * c + enhancement * near * (1.0 - c);
	COLOR = vec4(L / 1.2, 0.0, 0.0, 1.0);          // light level, stored /1.2 so it fits 0..1
}
