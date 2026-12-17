shader_type canvas_item;
// One depth-sort piece of the ring wall (World.gd _wall_pieces). The sprite shows a region of an HD wall chunk;
// only the pixels of its own piece are drawn (piece id in the depth texture's B channel, the sprite's own id in
// self_modulate.r; 0 = draw every wall pixel, for older rings drawn as whole chunks). Walls Kael stands behind
// fade (CrossCode style): fade_tex.r[id] = 0 (solid) .. 1 (fully see-through), the same for every id.
uniform sampler2D depth_tex : filter_nearest;
uniform sampler2D fade_tex : filter_nearest;
uniform float see_alpha = 0.25;
varying float want;

void vertex() {
	want = floor(COLOR.r * 255.0 + 0.5);       // in fragment() COLOR is already multiplied by the texture
}

void fragment() {
	vec4 d = texture(depth_tex, UV);
	float id = floor(d.b * 255.0 + 0.5);
	if (want > 0.5 && abs(id - want) > 0.5) {
		// a pixel right on the edge of the piece: draw it if a neighbouring texel is ours, so no hairline of
		// ground shows between two pieces (the edge is then drawn by both, with the same colour)
		vec2 tx = vec2(1.0 / 512.0);
		bool ours = false;
		for (int k = 0; k < 4; k++) {
			vec2 o = k == 0 ? vec2(tx.x, 0.0) : k == 1 ? vec2(-tx.x, 0.0) : k == 2 ? vec2(0.0, tx.y) : vec2(0.0, -tx.y);
			ours = ours || abs(floor(texture(depth_tex, UV + o).b * 255.0 + 0.5) - want) < 0.5;
		}
		if (!ours) {
			discard;
		}
	}
	vec4 c = texture(TEXTURE, UV);
	float f = texture(fade_tex, vec2((id + 0.5) / 256.0, 0.5)).r;
	// see-through by an ordered dither (a fine screen-door pattern) instead of alpha: the pieces overlap by a
	// pixel, and with alpha those overlaps would show as lines across the faded wall
	ivec2 q = ivec2(FRAGCOORD.xy) % 4;
	int bi = q.x + q.y * 4;
	float bayer[16] = float[16](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
	if ((bayer[bi] + 0.5) / 16.0 < f * (1.0 - see_alpha)) {
		discard;
	}
	COLOR = vec4(c.rgb, c.a);
}
