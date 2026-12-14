shader_type canvas_item;
// One layer of a fantasy tree (bare branches, or the leafy crown), drawn on a bending grid mesh.
// Wind in three layers, as open-world games do it:
//   1. the trunk bends like a beam (bend: a damped spring driven per tree in scripts/Trees.gd),
//      plus a lighter, quicker second spring for the crown top (bend2) that lags and whips;
//   2. branch clusters bob on their own rhythm (smooth noise over the picture sets each cluster's phase);
//   3. leaves flutter (a small moving offset of the crown picture) and flash in gusts.
// Branches and crown use the same bend, so the crown never slides off the tree.
// Seasons: the crown is painted once in summer green; it is recoloured by brightness into the tree's colours
// for the season (ra -> rb, mixed by mx) and thinned by a fixed noise pattern (thin_a -> thin_b), outer leaves
// first on the way in and inner leaves first on the way out.
// Mesh: one grid per sprite, in sprite pixels, the trunk base at (0, 0); the node scale makes it world size.

uniform vec2 size = vec2(400.0, 400.0);      // sprite px
uniform float base_h = 392.0;                 // trunk base height in the sprite (size.y - 8)
uniform float bend = 0.0;                     // sprite px at the top
uniform float bend2 = 0.0;
uniform float wnd = 1.0;                      // local wind strength (0 calm .. 2.5 gale)
uniform float det = 2.4;                      // branch-cluster bob, sprite px
uniform float dsc = 85.0;                     // cluster size, sprite px
uniform float dsp = 1.0;                      // cluster speed
uniform float ph = 0.0;
uniform float hang = 0.0;                     // hanging curtains (weeping heart)
uniform float hy0 = 0.0;
uniform float hy1 = 1.0;
uniform float flipx = 1.0;                    // -1 when the node is mirrored, so the bend still follows the wind
uniform bool crown = false;
uniform float mx = 1.0;
uniform float thin_a = 0.0;
uniform float thin_b = 0.0;
uniform float seed = 0.0;
uniform vec2 crown_c = vec2(200.0, 150.0);
uniform vec2 crown_r = vec2(200.0, 150.0);
uniform vec3 ra[7];
uniform vec3 rb[7];
uniform float fade = 1.0;
uniform float base_ao = 0.7;                  // bare-tree layer: the trunk foot darkens into the ground

varying vec2 vp;

float hs(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vn(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hs(i), hs(i + vec2(1.0, 0.0)), f.x), mix(hs(i + vec2(0.0, 1.0)), hs(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	vp = UV * size;
	float h = clamp(-VERTEX.y / base_h, 0.0, 1.2);
	float dx = bend * h * h + bend2 * h * h * h * h;
	float q = vn(vp / dsc + ph);
	float w = det * pow(h, 1.3) * (0.3 + wnd);
	dx += w * sin(TIME * dsp * (1.3 + q * 1.5) + q * 6.283);
	float dy = 0.45 * w * sin(TIME * dsp * (1.6 + q * 1.2) + q * 9.0);
	dy += dx * dx / (2.0 * base_h) * h;
	if (hang > 0.0 && vp.y > hy0) {
		float f = clamp((vp.y - hy0) / (hy1 - hy0), 0.0, 1.0);
		dx += f * f * hang * (0.35 + wnd) * sin(TIME * 2.0 + ph * 3.0 - vp.y * 0.028 + vp.x * 0.015);
	}
	VERTEX += vec2(dx * flipx, dy);
}

void fragment() {
	vec2 uv = UV;
	if (crown) {
		vec2 q = vp / 6.0 + vec2(TIME * 2.4, TIME * 1.3);
		uv += (vec2(vn(q), vn(q + 17.0)) - 0.5) * 1.2 * (0.25 + wnd) / size;
	}
	vec4 c = texture(TEXTURE, uv);
	if (c.a < 0.5) discard;
	if (!crown) {
		// the roots sink into the ground: darker at the foot, and the last few px dissolve in a ragged line
		float above = base_h - vp.y;                     // px above the trunk base (negative: roots in front)
		c.rgb *= mix(base_ao, 1.0, smoothstep(-6.0, 0.12 * base_h, above));
		float n = vn(vp * 0.28 + seed) * 0.7 + vn(vp * 0.9 + seed * 3.1) * 0.3;
		if (n > (above + 14.0) / 20.0) discard;
	}
	if (crown) {
		float n = 0.55 * vn(vp / 5.0 + seed) + 0.45 * vn(vp / 22.0 + seed * 1.7);
		float rr = clamp(length((vp - crown_c) / crown_r), 0.0, 1.0);
		n = 0.72 * n + 0.28 * rr;                     // outer twigs keep (and regain) their leaves first
		if (n < mix(thin_a, thin_b, mx)) discard;
		float L = dot(c.rgb, vec3(0.3, 0.59, 0.11));
		float sl[7] = float[7](0.1482, 0.2271, 0.2782, 0.3915, 0.5107, 0.661, 0.7958);
		vec3 a = ra[0]; vec3 b = rb[0];
		for (int k = 0; k < 6; k++) {
			if (L >= sl[k]) {
				float f = clamp((L - sl[k]) / (sl[k + 1] - sl[k]), 0.0, 1.0);
				a = mix(ra[k], ra[k + 1], f); b = mix(rb[k], rb[k + 1], f);
			}
		}
		c.rgb = mix(a, b, mx);
		c.rgb *= 1.0 + 0.06 * wnd * sin(TIME * 7.0 + vp.x * 0.31 + vp.y * 0.23) * step(0.45, L);
	}
	COLOR = vec4(c.rgb, fade);
}
