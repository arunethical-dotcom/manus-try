shader_type canvas_item;
render_mode blend_mul;
// Ground shade under a tree. The texture is a multiply map (white = no change).
// The sprite's alpha (self_modulate.a) is how much shade there is: full in summer, little when bare.
void fragment() {
	vec4 t = texture(TEXTURE, UV);
	COLOR = vec4(mix(vec3(1.0), t.rgb, COLOR.a), 1.0);
}
