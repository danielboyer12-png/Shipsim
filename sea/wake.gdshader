shader_type spatial;
// Ship wake laid on the Gerstner sea: the turbulent propeller wash down the middle and the
// Kelvin wake (two foam arms at about 19.5 degrees, transverse waves between them).
// The ribbon is a strip of trail points; this shader widens it with age and drapes it on the waves.
#include "res://sea/gerstner.gdshaderinc"
render_mode world_vertex_coords, blend_mix, depth_draw_never, cull_disabled, specular_schlick_ggx, shadows_disabled;
uniform float now = 0.0;        // seconds, same clock as the trail's birth times
uniform float odometer = 0.0;   // metres the ship has travelled
uniform float stern_half_beam = 3.0;
uniform float hull_length = 30.0;
uniform float max_age = 80.0;
uniform float tail_odometer = 0.0;  // odometer at the oldest trail point: the tail fades in from there
uniform int fx_quality = 1;
varying float side;     // -1 port edge .. +1 starboard edge
varying float age;
varying float behind;   // metres of the ship's track since this point
varying float halfw;
varying float spd;
varying float from_tail;
varying vec2 apos;      // absolute xz, for noise that sticks to the water
varying vec2 track;     // direction of travel at this point

void vertex() {
	side = UV.x;
	age = now - UV.y;
	behind = odometer - UV2.x;
	from_tail = UV2.x - tail_odometer;
	spd = UV2.y;
	vec2 perp = NORMAL.xz;
	track = vec2(perp.y, -perp.x);
	// Kelvin wedge widens with distance behind the bow; old wake keeps spreading slowly.
	halfw = stern_half_beam + 0.354 * behind + 0.2 * age;
	vec3 w = VERTEX;   // world (scene) coordinates
	w.xz += perp * side * halfw;
	vec2 slope;
	vec2 ab = w.xz + wave_shift;
	vec3 disp = gerstner(ab, 1.0, slope);
	apos = ab + disp.xz;
	w += disp;
	w.y += 0.04;
	vec4 view = VIEW_MATRIX * vec4(w, 1.0);
	// pull slightly toward the camera so the wake never sinks into the coarser far sea mesh
	view.xyz *= 1.0 - clamp(0.06 / max(-view.z, 0.1) + 0.0015, 0.0, 0.2);
	POSITION = PROJECTION_MATRIX * view;
	NORMAL = normalize(vec3(-slope.x, 1.0, -slope.y));
	VERTEX = w;
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;   // the strip can face either way; foam is lit from above
	float life = (1.0 - smoothstep(0.55, 1.0, age / max_age)) * smoothstep(0.0, 0.5 * hull_length + 6.0, from_tail);
	float spd_k = clamp(spd / 6.0, 0.0, 1.0);
	float xm = side * halfw;                      // metres from the track
	float n1 = sea_noise(apos * 0.45 + vec2(0.0, now * 0.15));
	float n2 = sea_noise(apos * 1.7 - vec2(now * 0.3, 0.0));
	float n3 = sea_noise(apos * 4.3 + vec2(now * 0.5));
	float breakup = n1 * 0.5 + n2 * 0.3 + n3 * 0.2;
	// propeller wash: white and churned near the stern, breaking into streaks, then a long
	// pale turquoise scar of stirred-up water
	float wc = stern_half_beam * (0.55 + 0.006 * behind) + 0.05 * age;
	float core = exp(-pow(xm / wc, 2.0));
	float fresh = exp(-age / 5.0);
	float streak = smoothstep(0.55 - 0.3 * fresh, 0.8 - 0.25 * fresh, breakup + 0.2 * core * fresh);
	float wash = core * (fresh + 0.45 * exp(-age / 25.0)) * (0.35 + 0.65 * spd_k) * streak;
	float scar = exp(-pow(xm / (wc * 1.3), 2.0)) * exp(-age / 60.0) * (0.4 + 0.6 * spd_k);
	// Kelvin arms: a foam line along each edge of the wedge
	float edge = (1.0 - abs(side)) * halfw;      // metres in from the arm
	float aw = 0.4 + 0.015 * behind + 0.02 * hull_length;
	float arm = exp(-pow(edge / aw, 2.0)) * exp(-age / 30.0) * spd_k * smoothstep(0.25, 0.7, breakup + 0.1);
	arm *= smoothstep(0.0, hull_length * 0.15, behind);
	// the arm is a row of short breaking crests (the feathered edge of the V), not one line
	float lam_a = max(6.2832 * spd * spd / 9.81, 1.5) * 0.55;
	arm *= 0.35 + 0.65 * smoothstep(-0.2, 0.8, sin(6.2832 * (behind - edge * 1.5) / lam_a));
	float foam = clamp(max(wash, arm * 0.8), 0.0, 1.0) * life;
	// transverse waves between the arms: wavelength 2 pi U^2 / g, curved into the classic cusps
	float rip = 0.0;
	if (fx_quality > 0 && spd > 0.5) {
		float lam = max(6.2832 * spd * spd / 9.81, 1.5);
		float curve = behind - 0.35 * abs(xm) * abs(xm) / max(halfw, 1.0);
		float env = smoothstep(0.0, 0.3, 1.0 - abs(side)) * exp(-age / 35.0) * spd_k * life;
		float tw = sin(6.2832 * curve / lam) * env;
		// short diverging crests near each arm
		float dv = sin(6.2832 * (edge * 0.9 + behind * 0.35) / max(lam * 0.45, 0.8)) * exp(-edge / (aw * 4.0 + 2.0)) * env;
		rip = tw * 0.7 + dv * 0.5;
		float dz = cos(6.2832 * curve / lam) * env;
		vec2 tilt = track * dz * 0.25 + vec2(track.y, -track.x) * sign(side) * dv * 0.15;
		vec3 nv = (VIEW_MATRIX * vec4(tilt.x, 0.0, tilt.y, 0.0)).xyz;
		NORMAL = normalize(NORMAL + nv);
	}
	float edge_fade = smoothstep(1.0, 0.92, abs(side));
	float shade = clamp(rip, -1.0, 1.0);
	vec3 ripple_col = shade > 0.0 ? vec3(0.55, 0.68, 0.72) : vec3(0.01, 0.05, 0.08);
	float ripple_a = abs(shade) * (shade > 0.0 ? 0.10 : 0.16);
	float scar_a = scar * 0.35 * life;
	vec3 base_col = mix(ripple_col, vec3(0.16, 0.42, 0.46), scar_a / max(scar_a + ripple_a, 1e-3));
	ALBEDO = mix(base_col, vec3(0.92, 0.95, 0.95), smoothstep(0.0, 0.25, foam));
	// tint and ripples fade softly toward the wedge edges and in at the stern, so the strip never shows
	float soft = smoothstep(1.0, 0.55, abs(side)) * smoothstep(0.0, 1.5, age);
	ALPHA = clamp(max(foam * 0.95, max(ripple_a, scar_a) * soft), 0.0, 1.0) * edge_fade;
	ROUGHNESS = mix(0.12, 0.75, foam);
	SPECULAR = 0.3;
}
