shader_type canvas_item;
// Kael is drawn in the depth-sorted group (buildings, trees, plants and Kael, ordered by their ground line), above
// the walls. Where a wall stands in front of him (its ground line - 16 bit, R=high G=low byte - is south of his
// feet), his pixel is left out so the wall shows; walls that are faded (he stands behind them) let him show through.
// Up to 4 wall chunks round him (World.gd sets them each frame). This replaces redrawing the walls over everything,
// which also covered trees and plants standing in front of those walls.
uniform sampler2D wall0 : filter_linear; uniform sampler2D depth0 : filter_nearest; uniform vec2 org0;
uniform sampler2D wall1 : filter_linear; uniform sampler2D depth1 : filter_nearest; uniform vec2 org1;
uniform sampler2D wall2 : filter_linear; uniform sampler2D depth2 : filter_nearest; uniform vec2 org2;
uniform sampler2D wall3 : filter_linear; uniform sampler2D depth3 : filter_nearest; uniform vec2 org3;
uniform int n = 0;
uniform float chunk = 512.0;
uniform sampler2D fade_tex : filter_nearest;
uniform float player_y = -100000.0;

varying vec2 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

bool covers(sampler2D wt, sampler2D dt, vec2 org) {
	vec2 uv = (wpos - org) / chunk;
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x >= 1.0 || uv.y >= 1.0) {
		return false;
	}
	if (texture(wt, uv).a < 0.5) {
		return false;
	}
	vec4 d = texture(dt, uv);
	float g = floor(d.r * 255.0 + 0.5) * 256.0 + floor(d.g * 255.0 + 0.5);
	if (g <= player_y) {
		return false;
	}
	float id = floor(d.b * 255.0 + 0.5);
	return texture(fade_tex, vec2((id + 0.5) / 256.0, 0.5)).r <= 0.02;
}

void fragment() {
	// COLOR already holds the sprite's texture colour (times modulate): leave it as it is
	bool hid = (n > 0 && covers(wall0, depth0, org0)) || (n > 1 && covers(wall1, depth1, org1))
		|| (n > 2 && covers(wall2, depth2, org2)) || (n > 3 && covers(wall3, depth3, org3));
	if (hid) {
		discard;
	}
}
