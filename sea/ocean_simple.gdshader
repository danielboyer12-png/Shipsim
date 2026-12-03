shader_type spatial;
// Gerstner sea from the 1805 build (same six waves as Waves.gd), with depth tint and crest foam.
#include "res://sea/water_depth.gdshaderinc"
render_mode cull_back, specular_schlick_ggx;
uniform vec4 wave_a[6];
uniform vec4 wave_b[6];
uniform float wave_time = 0.0;
uniform float steep = 0.6;
uniform float depth_m = 60.0;
uniform vec2 wave_shift = vec2(0.0);     // ship's absolute position: waves stay fixed to the world
uniform vec2 depth_shift = vec2(0.0);    // ship's position in the depth patch's frame
uniform sampler2D depth_tex : filter_linear, repeat_disable;
uniform vec2 depth_origin = vec2(0.0);
uniform float depth_span = 0.0;
varying float vdepth;
uniform vec3 deep_col : source_color = vec3(0.045, 0.19, 0.34);
uniform vec3 mid_col : source_color = vec3(0.055, 0.40, 0.52);
uniform vec3 shallow_col : source_color = vec3(0.12, 0.48, 0.47);
uniform vec3 sand_col : source_color = vec3(0.42, 0.55, 0.45);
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
	vdepth = depth_m;
	if (depth_span > 0.0) {
		vec2 uv = (w.xz + depth_shift - depth_origin) / depth_span;
		if (uv.x > 0.0 && uv.y > 0.0 && uv.x < 1.0 && uv.y < 1.0) vdepth = textureLod(depth_tex, uv, 0.0).r * 2000.0;
	}
	float amp_k = smoothstep(0.0, 8.0, vdepth);
	w.xz += wave_shift;
	vec3 disp = vec3(0.0);
	float dhx = 0.0, dhz = 0.0;
	for (int i = 0; i < 6; i++) {
		vec2 d = wave_a[i].xy; float k = wave_a[i].z; float a = wave_a[i].w * amp_k;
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
	vec3 col = bathymetry_tone(vdepth, sand_col, shallow_col, mid_col, deep_col);
	float shore = (1.0 - smoothstep(0.2, 2.5, vdepth)) * smoothstep(0.0, 0.6, n2 + 0.3 * sin(wave_time * 1.3 + vdepth * 3.0));
	col *= 1.0 + clamp(crest * 0.12, -0.15, 0.25);
	float foam = clamp(smoothstep(0.85, 1.1, crest * 0.45 + n1 * 0.5) * 0.6 + shore * 0.6, 0.0, 1.0);
	if (vdepth < -0.5) discard;
	ALBEDO = mix(col, vec3(0.95), foam);
	ROUGHNESS = mix(0.06, 0.7, foam);
	SPECULAR = 0.55;
}
