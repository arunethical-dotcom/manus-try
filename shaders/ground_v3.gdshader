// Ground v3, land only (tools/ground_v3.py), rebuilt after measuring the example game:
//   colour  = a soft painted colour map (half-saturated yellow-greens, light / shade / olive / dry, earth fading in
//             near paths) - no hard edge anywhere
//   texture = the user's tiles, used only for their faint marks: each tile minus its own average colour, at low
//             strength, so you feel the grass more than see it
// Grass marks crossfade lush -> golden -> deep -> moss by soft weights; earth and dust marks fade in by path.
// Only layers with weight are sampled (usually 1-2 tiles a pixel).
shader_type canvas_item;

uniform sampler2DArray tiles : filter_linear_mipmap, repeat_enable;
uniform sampler2D colour_map : filter_linear;   // rgb: the land's colour (light + contact shade baked in), a: version noise
uniform sampler2D ctrl_a : filter_linear;       // r golden, g deep, b moss, a earth / dust by the paths (detail weights)
uniform sampler2D noise_tex : repeat_enable, filter_linear;
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform float tile_world = 512.0;
uniform float detail = 0.8;                    // strength of the tile marks
uniform float bands = 16.0;                    // painted tone steps across the land's brightness
uniform float sat = 0.90;                      // the game's colour grade adds saturation; this brings the land back to the example's
uniform float contrast = 1.0;                  // around the land's mid tone
uniform float hue_shift = 0.0;                 // lit areas lean warm yellow, shade leans cool blue-green
uniform float band_mix = 0.80;                 // how strongly the brightness snaps to painted steps
uniform float rag_amp = 0.9;                   // how ragged the step borders are
uniform float edge_marks = 0.9;                // extra grass marks along step borders
uniform float rough_share = 0.4;               // share of the land that gets the painted, stepped look (rest stays smooth)
uniform float depth = 1.0;                     // how much of the tone-range match below applies (0 = off)
uniform float tone_mid = 0.52;                 // land brightness that stays put ...
uniform float tone_target = 0.565;             // ... and where it moves to
uniform float dark_k = 3.0;                    // stretch below the mid tone (deeper darks)
uniform float light_k = 1.5;                   // stretch above it (brighter lights)
uniform float dark_sat = 1.25;                 // colour strength kept in the darks
uniform float light_sat = 0.62;                // colour strength in the lights (paler, airier)

// average colour of each ground type (measured from the tiles), so only the marks are kept
const vec3 M_LUSH = vec3(110.0, 178.0, 46.0) / 255.0;
const vec3 M_GOLD = vec3(169.0, 187.0, 61.0) / 255.0;
const vec3 M_DEEP = vec3(62.0, 137.0, 43.0) / 255.0;
const vec3 M_MOSS = vec3(110.0, 137.0, 47.0) / 255.0;
const vec3 M_EARTH = vec3(184.0, 141.0, 87.0) / 255.0;
const vec3 M_DUST = vec3(214.0, 189.0, 133.0) / 255.0;

vec3 tex(float layer, vec2 tuv) {
	return texture(tiles, vec3(tuv + layer * vec2(0.37, 0.61), layer)).rgb;
}

// marks of one ground type: its versions are mixed by a fine dither (one tile read per pixel)
vec3 marks(float base, float count, vec3 mean, vec2 tuv, float sel, float dz) {
	float s = sel * (count - 1.0);
	float i0 = min(floor(s), count - 1.0);
	float f = smoothstep(0.35, 0.65, fract(s));
	float i = (dz < f && i0 + 1.0 < count) ? i0 + 1.0 : i0;
	return tex(base + i, tuv) - mean;
}

void fragment() {
	vec2 w = UV * world_size;
	vec2 tuv = w / tile_world;
	vec4 cm = texture(colour_map, UV);
	vec3 col = cm.rgb;
	float sel = cm.a;
	vec4 A = texture(ctrl_a, UV);

	// one tile read per pixel: the ground type whose marks show is picked by a fine dither against the soft weights,
	// so mixes come out as a pixel stipple, like the example's painted ground
	vec2 wq = floor(w) + 0.5;
	float dz = texture(noise_tex, wq / 256.0).b;
	float dz2 = fract(dz * 7.31 + 0.37);
	float wg = A.r, wd = A.g * (1.0 - A.r * 0.5), wm = A.b * 0.8;
	float we = clamp(A.a * 1.2, 0.0, 1.0), wu = smoothstep(0.7, 0.95, A.a);
	vec3 d;
	if (dz2 < wu) d = marks(14.0, 2.0, M_DUST, tuv, sel, dz);
	else if (dz2 < max(we, wu)) d = marks(11.0, 3.0, M_EARTH, tuv, sel, dz);
	else {
		float tot = max(wg + wd + wm, 1e-4);
		float pick = fract(dz * 3.7) * max(1.0, tot + max(0.0, 1.0 - tot));
		if (pick < wg) d = marks(3.0, 3.0, M_GOLD, tuv, 1.0 - sel, dz);
		else if (pick < wg + wd) d = marks(6.0, 3.0, M_DEEP, tuv, sel, dz);
		else if (pick < wg + wd + wm) d = marks(9.0, 2.0, M_MOSS, tuv, sel, dz);
		else d = marks(0.0, 3.0, M_LUSH, tuv, sel, dz);
	}

	// painted tone steps: the land's brightness snaps to bands whose borders step in 2-px blocks (pixel-art edges),
	// and the grass marks gather along those borders, as in the example
	vec2 wb = floor(w / 2.0) * 2.0 + 1.0;
	float rb = texture(noise_tex, wb / 256.0).r * 0.7 + texture(noise_tex, wb / 256.0).b * 0.3;
	// mixed land: a slow field decides where the ground is smooth and where it is painted in steps
	float rough = smoothstep(0.62 - rough_share * 0.5, 0.78 - rough_share * 0.5, texture(noise_tex, w / 3400.0 + vec2(0.31, 0.17)).g);
	float bm = band_mix * rough;
	float cl = dot(col, vec3(0.333));
	float t = cl * bands + (rb - 0.5) * rag_amp;
	float lq = (floor(t) + 0.5) / bands;
	col *= mix(1.0, lq / max(cl, 0.01), bm);
	float fb = fract(t);
	float edge = 1.0 - smoothstep(0.0, 0.28, min(fb, 1.0 - fb));

	// marks follow the land's brightness: weaker in shade, stronger at tone borders, never coloured on their own
	float lum = dot(d, vec3(0.333));
	vec3 c = col + mix(vec3(lum), d, 0.35) * detail * (0.7 + 0.6 * cl) * (1.0 + 0.25 * rough) * (1.0 + edge_marks * (edge - 0.2) * bm);

	// tone range matched to the example game: darks stretched deeper (rich dark green kept saturated),
	// lights lifted brighter and paler / airier; mid tone slightly up
	float dl = dot(c, vec3(0.299, 0.587, 0.114));
	float k = dl < tone_mid ? dark_k : light_k;
	float tl = clamp(tone_target + (dl - tone_mid) * mix(1.0, k, depth), 0.04, 0.95);
	c *= tl / max(dl, 0.02);
	float sl = mix(dark_sat, light_sat, smoothstep(0.38, 0.80, tl));
	c = mix(vec3(tl), c, mix(1.0, sl, depth));

	// colour ramp (pixel-art hue shifting): warm light, cool shade, a touch more contrast
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	float lt = smoothstep(0.30, 0.68, l);
	vec3 ramp = mix(vec3(0.89, 0.97, 1.09), vec3(1.04, 1.02, 0.91), lt);
	c *= mix(vec3(1.0), ramp, hue_shift);
	c = (c - 0.46) * contrast + 0.46;
	l = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(vec3(l), c, sat);
	COLOR = vec4(c, 1.0);
}
