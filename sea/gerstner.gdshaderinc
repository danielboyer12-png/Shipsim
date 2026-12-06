#ifndef GERSTNER_SEA
#define GERSTNER_SEA
// The six Gerstner waves shared by the ocean and anything that must sit on it (wake, foam).
// Same maths as Waves.gd so ships, water and effects agree.
uniform vec4 wave_a[6];
uniform vec4 wave_b[6];
uniform float wave_time = 0.0;
uniform float steep = 0.6;
uniform vec2 wave_shift = vec2(0.0);     // ship's absolute position: waves stay fixed to the world

// p: absolute world xz. Returns displacement; slope gets d(height)/dx, d(height)/dz.
vec3 gerstner(vec2 p, float amp_k, out vec2 slope) {
	vec3 disp = vec3(0.0);
	slope = vec2(0.0);
	for (int i = 0; i < 6; i++) {
		vec2 d = wave_a[i].xy; float k = wave_a[i].z; float a = wave_a[i].w * amp_k;
		float th = k * dot(d, p) - wave_b[i].x * wave_time + wave_b[i].y;
		float s = sin(th); float c = cos(th);
		disp.y += a * s; disp.xz += steep * a * d * c;
		slope += a * k * d * c;
	}
	return disp;
}

// Sin-free hash (Hoskins). The usual fract(sin(...) * 43758.5) hash falls apart on phone GPUs,
// whose sin() loses precision for big arguments, and the noise turns into square blocks.
float sea_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float sea_noise(vec2 p) {
	// wrap each corner after stepping to it: wrapping only the cell made the +1 neighbour of
	// cell 2047 read cell 2048 instead of 0, a hard seam along x = 0, z = 0 and every 2048 cells
	vec2 i = floor(p); vec2 f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
	vec2 i0 = mod(i, 2048.0); vec2 i1 = mod(i + 1.0, 2048.0);
	return mix(mix(sea_hash(i0), sea_hash(vec2(i1.x, i0.y)), u.x), mix(sea_hash(vec2(i0.x, i1.y)), sea_hash(i1), u.x), u.y);
}
#endif
