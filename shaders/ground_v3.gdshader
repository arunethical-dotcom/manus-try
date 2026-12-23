// Ground v3, land only (tools/ground_v3.py), rebuilt after measuring the example game:
//   colour  = a soft painted colour map (half-saturated yellow-greens, light / shade / olive / dry, earth fading in
//             near paths) - no hard edge anywhere
//   texture = the user's tiles, used only for their faint marks: each tile minus its own average colour, at low
//             strength, so you feel the grass more than see it
// Grass marks crossfade lush -> golden -> deep -> moss by soft weights; earth and dust marks fade in by path.
// Only layers with weight are sampled (usually 1-2 tiles a pixel).
shader_type canvas_item;

uniform sampler2DArray tiles : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray lawn : filter_linear_mipmap, repeat_enable;   // refined lawn ground, full 1024 px
uniform sampler2D colour_map : filter_linear;   // rgb: the land's colour (light + contact shade baked in), a: version noise
uniform sampler2D ctrl_a : filter_linear;       // r golden, g deep, b moss, a earth / dust by the paths (detail weights)
uniform sampler2D noise_tex : repeat_enable, filter_linear;
uniform vec2 world_size = vec2(11072.0, 6640.0);
uniform float tile_world = 512.0;
uniform vec2 noise_origin = vec2(0.0);           // the castle's corner on the city map: its ground keeps its own marks
uniform float detail = 0.8;                    // strength of the tile marks
uniform float bands = 16.0;                    // painted tone steps across the land's brightness
uniform float sat = 0.90;                      // the game's colour grade adds saturation; this brings the land back to the example's
uniform float contrast = 1.0;                  // around the land's mid tone
uniform float hue_shift = 0.0;                 // lit areas lean warm yellow, shade leans cool blue-green
uniform float band_mix = 0.20;                 // how strongly the brightness snaps to painted steps
uniform float rag_amp = 0.9;                   // how ragged the step borders are
uniform float edge_marks = 0.9;                // extra grass marks along step borders
uniform float rough_share = 0.4;               // share of the land that gets the painted, stepped look (rest stays smooth)
uniform float depth = 1.0;                     // how much of the tone-range match below applies (0 = off)
uniform float tone_mid = 0.52;                 // land brightness that stays put ...
uniform float tone_target = 0.565;             // ... and where it moves to
uniform float dark_k = 3.0;                    // stretch below the mid tone (deeper darks)
uniform float light_k = 1.3;                   // stretch above it (brighter lights)
uniform float dark_sat = 1.25;                 // colour strength kept in the darks
uniform float light_sat = 0.70;                // colour strength in the lights (paler, airier)

// average colour of each ground type (measured from the tiles), so only the marks are kept
const vec3 M_LUSH = vec3(0.4052, 0.6289, 0.2214);           // refined lawn ground layer (tile_means.json)
const vec3 M_GOLD = vec3(169.0, 187.0, 61.0) / 255.0;
const vec3 M_DEEP = vec3(62.0, 137.0, 43.0) / 255.0;
const vec3 M_MOSS = vec3(110.0, 137.0, 47.0) / 255.0;
const vec3 M_EARTH = vec3(184.0, 141.0, 87.0) / 255.0;
const vec3 M_DUST = vec3(214.0, 189.0, 133.0) / 255.0;

// tile pixels are snapped to their centres (1 tile px = 1 screen px, so an in-between camera position would
// otherwise blur every other row); mip level still follows the real footprint
// tile marks are read at the game's own pixel size (1 world px = 2 screen px): the 512 px tiles have one
// texel per world px, sampled at world-pixel centres, so marks are crisp game pixels with no row beating
vec3 tex(float layer, vec2 tuv) {
	return textureLod(tiles, vec3(tuv + layer * vec2(0.37, 0.61), layer), 0.0).rgb;
}

// marks of one ground type: its versions crossfade smoothly (a second read only inside the narrow crossfade band)
vec3 marks(float base, float count, vec3 mean, vec2 tuv, float sel) {
	float s = sel * (count - 1.0);
	float i0 = min(floor(s), count - 1.0);
	float f = smoothstep(0.40, 0.60, fract(s));
	vec3 a = tex(base + i0, tuv);
	if (f > 0.02 && i0 + 1.0 < count) a = mix(a, tex(base + i0 + 1.0, tuv), f);
	return a - mean;
}

// the refined lawn is read at full resolution (fine = unsnapped tile coords)
vec3 lawn_marks(float sel, vec2 g_tuv_fine) {
	float s = sel * 2.0;
	float i0 = min(floor(s), 2.0);
	float f = smoothstep(0.40, 0.60, fract(s));
	vec3 a = texture(lawn, vec3(g_tuv_fine + i0 * vec2(0.37, 0.61), i0)).rgb;
	if (f > 0.02 && i0 + 1.0 < 3.0) a = mix(a, texture(lawn, vec3(g_tuv_fine + (i0 + 1.0) * vec2(0.37, 0.61), i0 + 1.0)).rgb, f);
	return a - M_LUSH;
}

vec3 grass_marks(float k, vec2 tuv, float sel, vec2 fine) {
	if (k < 0.5) return lawn_marks(sel, fine);
	if (k < 1.5) return marks(3.0, 3.0, M_GOLD, tuv, 1.0 - sel);
	if (k < 2.5) return marks(6.0, 3.0, M_DEEP, tuv, sel);
	return marks(9.0, 2.0, M_MOSS, tuv, sel);
}

varying highp vec2 wpos;
void vertex() {
	wpos = VERTEX;                 // the ground rect sits at the world origin, so local = world px (full precision)
}

void fragment() {
	highp vec2 w = wpos;
	vec2 tuv = (floor(w) + 0.5) / tile_world;
	vec2 fine = w / tile_world;
	vec4 cm = texture(colour_map, UV);
	vec3 col = cm.rgb;
	float sel = cm.a;
	vec4 A = texture(ctrl_a, UV);

	// joins blend smoothly: the two strongest grass types are crossfaded by their soft weights (two reads only
	// where types meet, one elsewhere); earth and dust fade in over them the same way
	float wg = A.r, wd = A.g * (1.0 - A.r * 0.5), wm = A.b * 0.8;
	float wl = max(0.0, 1.0 - wg - wd - wm);
	vec4 wv = vec4(wl, wg, wd, wm);
	float k1 = 0.0, w1 = wl;
	if (wg > w1) { k1 = 1.0; w1 = wg; }
	if (wd > w1) { k1 = 2.0; w1 = wd; }
	if (wm > w1) { k1 = 3.0; w1 = wm; }
	float k2 = -1.0, w2 = 0.0;
	for (int i = 0; i < 4; i++) {
		float wi = wv[i];
		if (float(i) != k1 && wi > w2) { k2 = float(i); w2 = wi; }
	}
	vec3 d = grass_marks(k1, tuv, sel, fine);
	float t2 = w2 / max(w1 + w2, 1e-4);
	if (t2 > 0.03) d = mix(d, grass_marks(k2, tuv, sel, fine), t2);
	float we = clamp(A.a * 1.2, 0.0, 1.0), wu = smoothstep(0.7, 0.95, A.a);
	if (we > 0.03) d = mix(d, marks(11.0, 3.0, M_EARTH, tuv, sel), we);
	if (wu > 0.03) d = mix(d, marks(14.0, 2.0, M_DUST, tuv, sel), wu);

	// mixed land: a slow field decides where the ground is smooth and where it is painted in steps
	float rough = smoothstep(0.62 - rough_share * 0.5, 0.78 - rough_share * 0.5, texture(noise_tex, (w - noise_origin) / 3400.0 + vec2(0.31, 0.17)).g);
	float bm = band_mix * rough;
	float rb = texture(noise_tex, (floor(w) + 0.5) / 256.0).r;      // smooth fractal noise (no per-pixel speckle)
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
