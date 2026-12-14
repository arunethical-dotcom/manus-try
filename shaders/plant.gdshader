// Fantasy bushes and flowers (scripts/Plants.gd). One sprite per plant: its painted layers (stems, leaves,
// flowers) are put together here, each moving its own way:
//   - the whole plant leans and sways with the wind, more towards the top, rooted at the ground line
//   - stems are stiffer than the leaves, leaves flutter a little, flower heads nod on their own beat
//   - Kael brushing through bends it away from him (push, set per plant by Plants.gd)
//   - seasons: leaves warm up in autumn and dull in winter, flowers come and go one by one
// Per-plant values arrive in self_modulate: r = phase, g = stiffness, b = push (0.5 = none), a = how solid
// (1, less while Kael is behind it).
shader_type canvas_item;

uniform sampler2D leaves : filter_linear_mipmap;      // same picture as the sprite's texture
uniform sampler2D stems : filter_linear_mipmap;
uniform sampler2D flowers : filter_linear_mipmap;
uniform bool has_stems = false;
uniform bool has_flowers = false;
uniform vec2 size = vec2(256.0);        // sprite px
uniform float base_v = 0.95;            // ground line, 0..1 from the top of the sprite
uniform float sway = 8.0;               // tip travel in a full gust (sprite px; 4 sprite px = 1 world px)
uniform float flutter = 1.5;
uniform float bob = 3.0;
uniform float pad = 24.0;               // room round the picture for the tips to move into
uniform float wind = 0.5;               // World.wind_strength
uniform float wdir = 1.0;               // World.wind_dir_x
uniform float t = 0.0;
uniform vec4 look_a = vec4(1.0, 1.0, 1.0, 0.0);   // season colour (rgb) and how much (a), from / to
uniform vec4 look_b = vec4(1.0, 1.0, 1.0, 0.0);
uniform float fl_a = 1.0;               // share of flowers showing, from / to
uniform float fl_b = 1.0;
uniform float smx = 1.0;                // season change progress

varying vec4 P;
varying float wx;
varying float flipx;

float h1(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float n1(float x) { float i = floor(x), f = fract(x); return mix(h1(i), h1(i + 1.0), f * f * (3.0 - 2.0 * f)); }
float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

void vertex() {
	P = COLOR;
	vec2 c = sign(UV - 0.5);
	VERTEX += c * pad;
	UV += c * pad / size;
	wx = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).x;
	flipx = sign(MODEL_MATRIX[0][0]);
}

vec4 layer(sampler2D tex, vec2 uv) {
	vec4 c = texture(tex, uv);
	float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0);
	return c * inside;
}

vec3 seasonal(vec3 c) {
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	vec3 a = mix(c, look_a.rgb * l * 1.9, look_a.a);
	vec3 b = mix(c, look_b.rgb * l * 1.9, look_b.a);
	return mix(a, b, smx);
}

void over(inout vec4 o, vec4 s) {
	o.rgb = s.rgb * s.a + o.rgb * (1.0 - s.a);
	o.a = s.a + o.a * (1.0 - s.a);
}

void fragment() {
	float ph = P.r * 6.2832;
	float stiff = 0.7 + 0.6 * P.g;
	float push = (P.b - 0.5) * 2.0;
	// the same gust fronts as the trees (Trees.gd wind_at): a steady push, slow drift and fronts running downwind
	float g = wind * (0.45 + 0.35 * n1(t * 0.17 + wx * 0.0006) + 1.6 * pow(max(0.0, (n1(wx * 0.0011 * wdir - t * 0.28) - 0.5) * 2.0), 2.0));
	float osc = sin(t * (1.6 + 0.5 * P.g) + ph) * (0.25 + 0.5 * wind) + 0.35 * sin(t * 3.7 + ph * 1.7) * wind;
	float bend = ((g * wdir) * 0.8 + osc * 0.45) / stiff + push * 1.6;
	bend *= flipx;                                          // the picture may be mirrored: bend in world terms
	float h = clamp((base_v - UV.y) / base_v, 0.0, 1.2);   // 0 at the ground, 1 at the top
	float k = h * h;
	vec2 off = vec2(bend * sway * k, abs(bend) * sway * 0.12 * k * h);
	vec2 fl = vec2(flutter * h * sin(t * 6.3 + UV.y * 37.0 + UV.x * 11.0 + ph) * (0.25 + wind), 0.0);
	vec2 nod = vec2(bob * h * sin(t * 2.6 + ph * 2.0 + UV.x * 7.0) * (0.3 + 0.7 * wind), bob * 0.3 * h * cos(t * 2.1 + ph));
	vec2 px = 1.0 / size;

	vec4 o = vec4(0.0);
	if (has_stems) {
		vec4 s = layer(stems, UV - off * 0.7 * px);
		s.rgb = seasonal(s.rgb);
		over(o, s);
	}
	vec4 lv = layer(leaves, UV - (off + fl) * px);
	lv.rgb = seasonal(lv.rgb);
	over(o, lv);
	if (has_flowers) {
		vec2 fuv = UV - (off * 1.1 + nod) * px;
		vec4 f = layer(flowers, fuv);
		// flowers come and go one by one: each little patch of the picture has its own turn
		float share = mix(fl_a, fl_b, smx);
		float turn = h2(floor(fuv * 14.0) + (P.r + P.g * 7.0) * 97.0);
		f *= smoothstep(turn - 0.04, turn + 0.04, share);
		over(o, f);
	}
	COLOR = vec4(o.rgb / max(o.a, 0.0001), o.a * P.a);
}
