#ifndef HULL_CONTACT
#define HULL_CONTACT
// Where the sea meets ship hulls. Each hull is described by its waterline plan
// (half-beam along its length, sliced from the model's mesh by Waterline.gd), so the
// water can be hidden inside the hull and dressed with contact foam, a bow wave and
// ripples outside it, all from a cheap signed distance with no depth-buffer reads.
#define MAX_HULLS 4
uniform int hull_count = 0;
uniform vec4 hull_pose[MAX_HULLS];   // scene x, scene z, cos(heading), sin(heading)
uniform vec4 hull_dims[MAX_HULLS];   // bow z (negative, -Z is forward), stern z, speed m/s, max half-beam
uniform vec4 hull_motion[MAX_HULLS]; // heave rate m/s, propeller wash 0..1, unused, unused
uniform sampler2D hull_profile : filter_linear, repeat_disable; // 64 x MAX_HULLS: R waterline, G mask half-beam / max
uniform int fx_quality = 1;          // 0 low, 1 medium, 2 high

// Scene xz to the hull's own frame: x to starboard, y along the keel (negative is forward).
vec2 hull_local(int i, vec2 xz) {
	vec2 r = xz - hull_pose[i].xy;
	float c = hull_pose[i].z; float s = hull_pose[i].w;
	return vec2(r.x * c + r.y * s, -r.x * s + r.y * c);
}

vec2 hull_half_beams(int i, float z) {
	float u = (z - hull_dims[i].x) / (hull_dims[i].y - hull_dims[i].x);
	if (u < 0.0 || u > 1.0) return vec2(0.0);
	return textureLod(hull_profile, vec2(u, (float(i) + 0.5) / float(MAX_HULLS)), 0.0).rg * hull_dims[i].w;
}
float hull_half_beam(int i, float z) { return hull_half_beams(i, z).x; }

// True where the sea should be hidden: inside the hull's below-waterline section.
bool hull_hides_water(int i, vec2 l) {
	if (l.y < hull_dims[i].x || l.y > hull_dims[i].y) return false;
	return abs(l.x) < hull_half_beams(i, l.y).y - 0.02;
}

// Approximate signed distance (m) from the waterline outline; negative inside the hull.
float hull_sdf(int i, vec2 l) {
	float len = hull_dims[i].y - hull_dims[i].x;
	float z = clamp(l.y, hull_dims[i].x, hull_dims[i].y);
	float hb = hull_half_beam(i, z);
	float dz = len * 0.02;
	float z0 = max(z - dz, hull_dims[i].x); float z1 = min(z + dz, hull_dims[i].y);
	float slope = (hull_half_beam(i, z1) - hull_half_beam(i, z0)) / max(z1 - z0, 1e-3);
	float side = (abs(l.x) - hb) / sqrt(1.0 + slope * slope);
	float past = max(hull_dims[i].x - l.y, l.y - hull_dims[i].y);
	if (past > 0.0) return length(vec2(max(abs(l.x) - hb, 0.0), past));
	return max(side, past);
}
#endif
