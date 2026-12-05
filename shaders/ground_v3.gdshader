// Ground v3 (tools/ground_v3.py): the 18 Holdfast ground tiles mixed live from two small control maps.
// Layers, bottom to top: lush meadow, golden zones (soft), deep grass (soft), olive moss, clover (ragged pixel edge
// with a darker rim), worn earth (ragged), path dust (soft); then warm / cool light and contact shade.
// Each type has 2-3 versions crossfaded by slow noise, each version offset, so no repeat lines up.
// Speed: every layer's cover is worked out first, then only the layers that still show are sampled (a pixel under
// full earth reads 1 tile, not 7); versions crossfade over a narrow band so most pixels read one version.
shader_type canvas_item;

uniform sampler2DArray tiles : filter_linear_mipmap, repeat_enable;
uniform sampler2D ctrl_a : filter_linear;     // r golden, g deep, b moss, a clover
uniform sampler2D ctrl_b : filter_linear;     // r earth, g dust, b warm light, a contact shade
uniform sampler2D noise_tex : repeat_enable, filter_linear;   // r ragged-edge noise (1 texel = 1 world px), g slow
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform float tile_world = 512.0;

vec3 mat(float base, float count, vec2 tuv, float sel) {
	float s = sel * (count - 1.0);
	float i0 = min(floor(s), count - 1.0);
	float f = smoothstep(0.42, 0.58, fract(s));
	vec3 a = texture(tiles, vec3(tuv + i0 * vec2(0.37, 0.61), base + i0)).rgb;
	if (f < 0.01 || i0 + 1.0 >= count) return a;
	vec3 b = texture(tiles, vec3(tuv + (i0 + 1.0) * vec2(0.37, 0.61), base + i0 + 1.0)).rgb;
	return mix(a, b, f);
}

void fragment() {
	vec2 w = UV * world_size;
	vec2 tuv = w / tile_world;
	vec2 wq = floor(w) + 0.5;                                   // ragged edges step in whole world px
	float rag = texture(noise_tex, wq / 256.0).r;
	float sel = texture(noise_tex, w / 2560.0).g;
	vec4 A = texture(ctrl_a, UV);
	vec4 Bm = texture(ctrl_b, UV);

	// cover of each layer (0..1), bottom to top
	float a1 = clamp(A.r + (rag - 0.5) * 0.08, 0.0, 1.0);                 // golden
	float a2 = clamp(A.g + (rag - 0.5) * 0.08, 0.0, 1.0);                 // deep
	float a3 = smoothstep(0.42, 0.58, A.b + (rag - 0.5) * 0.4);           // moss
	float ce = A.a + (rag - 0.5) * 0.9;
	float a4 = step(0.5, ce);                                             // clover, hard pixel edge
	float rim4 = 0.14 * (1.0 - step(0.555, ce));
	float ee = Bm.r + (rag - 0.5) * 0.8;
	float a5 = smoothstep(0.47, 0.53, ee);                                // worn earth
	float pre5 = 0.10 * (1.0 - smoothstep(0.40, 0.5, ee)) * step(0.3, ee);
	float a6 = smoothstep(0.25, 0.85, Bm.g + (rag - 0.5) * 0.2);          // path dust

	// how much of each layer still shows through the ones above it
	float r6 = 1.0 - a6;
	float v5 = a5 * r6;           float r5 = r6 * (1.0 - a5);
	float v4 = a4 * r5;           float r4 = r5 * (1.0 - a4);
	float v3 = a3 * r4;           float r3 = r4 * (1.0 - a3);
	float v2 = a2 * r3;           float r2 = r3 * (1.0 - a2);
	float v1 = a1 * r2;
	float v0 = r2 * (1.0 - a1);

	const float EPS = 0.004;
	vec3 grass = vec3(0.0);
	float gs = 0.0;
	if (v0 > EPS) { grass += v0 * mat(0.0, 3.0, tuv, sel); gs += v0; }
	if (v1 > EPS) { grass += v1 * mat(3.0, 3.0, tuv, 1.0 - sel); gs += v1; }
	if (v2 > EPS) { grass += v2 * mat(6.0, 3.0, tuv, sel); gs += v2; }
	if (v3 > EPS) { grass += v3 * mat(9.0, 2.0, tuv, sel); gs += v3; }
	if (v4 > EPS) { grass += v4 * mat(16.0, 2.0, tuv, sel) * (1.0 - rim4); gs += v4; }
	vec3 c = grass * (1.0 - pre5) / max(gs, 1e-4) * (1.0 - a5) * r6;    // darker grass just outside the earth edge
	if (v5 > EPS) c += v5 * mat(11.0, 3.0, tuv, sel);
	if (a6 > EPS) c += a6 * mat(14.0, 2.0, tuv, sel);
	if (gs <= EPS) c /= max(v5 + a6, 1e-4);

	c *= mix(vec3(0.93, 0.96, 1.01), vec3(1.05, 1.03, 0.95), Bm.b);
	c *= 1.0 - 0.20 * Bm.a;
	COLOR = vec4(c, 1.0);
}
