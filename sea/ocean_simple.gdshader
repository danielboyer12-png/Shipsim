shader_type spatial;
// Gerstner sea from the 1805 build (same six waves as Waves.gd), with depth tint and crest foam.
#include "res://sea/water_depth.gdshaderinc"
render_mode cull_back, specular_schlick_ggx;
uniform vec4 wave_a[6];
uniform vec4 wave_b[6];
uniform float wave_time = 0.0;
uniform float steep = 0.6;
uniform float depth_m = 60.0;
uniform vec3 deep_col : source_color = vec3(0.045, 0.19, 0.34);
uniform vec3 mid_col : source_color = vec3(0.055, 0.40, 0.52);
uniform vec3 shallow_col : source_color = vec3(0.23, 0.68, 0.58);
uniform vec3 sand_col : source_color = vec3(0.67, 0.78, 0.60);
varying vec3 wnorm;
varying float crest;
varying vec3 wpos;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 disp = vec3(0.0);
	float dhx = 0.0, dhz = 0.0;
	for (int i = 0; i < 6; i++) {
		vec2 d = wave_a[i].xy; float k = wave_a[i].z; float a = wave_a[i].w;
		float th = k * dot(d, w.xz) - wave_b[i].x * wave_time + wave_b[i].y;
		float s = sin(th); float c = cos(th);
		disp.y += a * s; disp.xz += steep * a * d * c;
		dhx += a * k * d.x * c; dhz += a * k * d.y * c;
	}
	VERTEX += disp;
	wnorm = normalize(vec3(-dhx, 1.0, -dhz));
	NORMAL = wnorm;
	crest = disp.y;
	wpos = w + disp;
}
void fragment() {
	vec2 xz = wpos.xz;
	float n1 = noise(xz * 0.35 + vec2(wave_time * 0.3, 0.0));
	float n2 = noise(xz * 1.3 - vec2(0.0, wave_time * 0.5));
	vec3 nw = normalize(wnorm + vec3(n1 - 0.5, 0.0, n2 - 0.5) * 0.18);
	NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	vec3 col = bathymetry_tone(depth_m, sand_col, shallow_col, mid_col, deep_col);
	col *= 1.0 + clamp(crest * 0.12, -0.15, 0.25);
	float foam = smoothstep(0.75, 1.0, crest * 0.5 + n1 * 0.6) * 0.8;
	ALBEDO = mix(col, vec3(0.95), foam);
	ROUGHNESS = mix(0.06, 0.7, foam);
	SPECULAR = 0.55;
}
