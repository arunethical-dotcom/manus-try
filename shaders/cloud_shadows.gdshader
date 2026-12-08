// Applies the cloud light map (shaders/cloud_light.gdshader, rendered small in World.gd _clouds) to the screen:
// one smooth texture lookup per pixel instead of nine cloud evaluations.
shader_type canvas_item;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear;
uniform sampler2D light_map : filter_linear;
uniform float shadow_strength = 0.34;

void fragment() {
	float L = texture(light_map, SCREEN_UV).r * 1.2;
	vec3 cool = vec3(0.86, 0.92, 1.06), warm = vec3(1.04, 1.01, 0.94);
	vec3 tint = mix(cool, warm, clamp((L - (1.0 - shadow_strength)) / shadow_strength, 0.0, 1.0));
	COLOR = vec4(clamp(texture(screen_tex, SCREEN_UV).rgb * L * tint, 0.0, 1.0), 1.0);
}
