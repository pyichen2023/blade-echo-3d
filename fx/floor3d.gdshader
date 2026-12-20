shader_type spatial;
uniform vec3 base_color : source_color = vec3(0.045, 0.04, 0.075);
uniform vec3 line_color : source_color = vec3(0.3, 0.75, 1.0);
uniform float tile = 2.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world_pos.xz / tile;
	vec2 f = fract(p) - 0.5;
	float edge = max(abs(f.x), abs(f.y));
	float line = smoothstep(0.47, 0.5, edge);
	float glow = smoothstep(0.06, 0.0, 0.5 - edge);
	vec3 col = base_color + line_color * (line * 0.22 + glow * 0.12);
	ALBEDO = col;
	ROUGHNESS = 0.8;
	METALLIC = 0.15;
}
