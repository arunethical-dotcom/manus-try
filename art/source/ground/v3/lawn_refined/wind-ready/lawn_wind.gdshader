shader_type canvas_item;
render_mode unshaded;

uniform sampler2D grass_blades : source_color, repeat_enable, filter_linear;
uniform sampler2D grass_bend : repeat_enable, filter_linear;
uniform vec2 wind_direction = vec2(0.969, -0.246);
uniform float strength_px : hint_range(0.0, 3.0, 0.1) = 2.7;
uniform float wave_frequency : hint_range(0.005, 0.12, 0.001) = 0.055;
uniform float wind_speed : hint_range(0.0, 5.0, 0.1) = 2.4;
varying vec2 position_in_world;

void vertex() {
    position_in_world = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

void fragment() {
    vec2 wind = wind_direction / max(length(wind_direction), 0.0001);
    float phase = dot(position_in_world, wind) * wave_frequency;
    float gust = 0.56 + 0.29 * sin(phase - TIME * wind_speed)
        + 0.15 * sin(phase * 0.43 - TIME * wind_speed * 0.542 + 0.8);

    // Strength is expressed in 512-pixel tile units at either export size.
    vec2 flow = wind * gust * (strength_px / 512.0);
    vec2 blade_uv = UV;
    for (int i = 0; i < 3; i++) {
        float flexibility = texture(grass_bend, blade_uv).r;
        blade_uv = UV - flow * flexibility;
    }

    vec4 ground = texture(TEXTURE, UV);
    vec4 blade = texture(grass_blades, blade_uv);
    COLOR = vec4(mix(ground.rgb, blade.rgb, blade.a), ground.a);
}
