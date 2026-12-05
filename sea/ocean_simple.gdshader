shader_type spatial;
// Gerstner sea from the 1805 build (same six waves as Waves.gd), with depth tint, crest foam,
// and the hull contact effects (no water inside hulls, waterline foam, bow wave, ripples).
#include "res://sea/water_depth.gdshaderinc"
#include "res://sea/water_colour.gdshaderinc"
#include "res://sea/gerstner.gdshaderinc"
#include "res://sea/hull_contact.gdshaderinc"
render_mode cull_back, specular_schlick_ggx;
uniform float depth_m = 60.0;
uniform vec2 depth_shift = vec2(0.0);    // ship's position in the depth patch's frame
uniform sampler2D depth_tex : filter_linear, repeat_disable;
uniform vec2 depth_origin = vec2(0.0);
uniform float depth_span = 0.0;
varying float vdepth;
varying vec2 vuv;      // this water's place in the depth / colour patch
varying vec2 vuv_raw;  // same, unclamped, for the per-pixel depth read
// Harbour-water palette: less saturated than the original so shallow bays read as
// green-blue water rather than glowing cyan.
uniform vec3 deep_col : source_color = vec3(0.03, 0.15, 0.23);
uniform vec3 mid_col : source_color = vec3(0.05, 0.27, 0.31);
uniform vec3 shallow_col : source_color = vec3(0.08, 0.32, 0.31);
uniform vec3 sand_col : source_color = vec3(0.30, 0.38, 0.30);
varying vec3 wnorm;
varying float crest;
varying vec3 wpos;
varying vec2 spos;   // scene xz of this bit of water, for the hull effects

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vdepth = depth_m;
	vuv = vec2(0.5);
	vuv_raw = vec2(-1.0);
	if (depth_span > 0.0) {
		vec2 uv = (w.xz + depth_shift - depth_origin) / depth_span;
		vuv = clamp(uv, vec2(0.0), vec2(1.0));
		vuv_raw = uv;
		if (uv.x > 0.0 && uv.y > 0.0 && uv.x < 1.0 && uv.y < 1.0) vdepth = textureLod(depth_tex, uv, 0.0).r * 2000.0;
	}
	float amp_k = smoothstep(0.0, 8.0, vdepth);
	vec2 scene = w.xz;
	w.xz += wave_shift;
	vec2 slope;
	vec3 disp = gerstner(w.xz, amp_k, slope);
	VERTEX += disp;
	wnorm = normalize(vec3(-slope.x, 1.0, -slope.y));
	NORMAL = wnorm;
	crest = disp.y;
	wpos = w + disp;
	spos = scene + disp.xz;
}

void fragment() {
	// depth per pixel, so shore lines and shallows follow the chart, not the sea mesh's triangles
	float fdepth = vdepth;
	if (vuv_raw.x > 0.0 && vuv_raw.y > 0.0 && vuv_raw.x < 1.0 && vuv_raw.y < 1.0) fdepth = textureLod(depth_tex, vuv_raw, 0.0).r * 2000.0;
	if (fdepth < -0.5) discard;
	vec2 xz = wpos.xz;
	float dist = length(VERTEX);
	// Small-scale chop: fades out with distance so far water doesn't glitter.
	float near = 1.0 - smoothstep(40.0, 500.0, dist);
	float n1 = sea_noise(xz * 0.35 + vec2(wave_time * 0.3, 0.0));
	float n2 = sea_noise(xz * 1.3 - vec2(0.0, wave_time * 0.5));
	vec3 nw = wnorm + vec3(n1 - 0.5, 0.0, n2 - 0.5) * 0.14 * near;
	float glow = 0.0;
	vec3 col = water_colour_on ? water_colour(texture(water_colour_tex, vuv), fdepth, sand_col, glow)
		: bathymetry_tone(fdepth, sand_col, shallow_col, mid_col, deep_col);
	float shore = (1.0 - smoothstep(0.2, 2.5, fdepth)) * smoothstep(0.0, 0.6, n2 + 0.3 * sin(wave_time * 1.3 + fdepth * 3.0));
	col *= 1.0 + clamp(crest * 0.12, -0.15, 0.25);
	float foam = clamp(smoothstep(0.85, 1.1, crest * 0.45 + n1 * 0.5) * 0.6 + shore * 0.6, 0.0, 1.0);

	// ---- hulls
	for (int i = 0; i < MAX_HULLS; i++) {
		if (i >= hull_count) break;
		float hb = hull_dims[i].w;
		float len = hull_dims[i].y - hull_dims[i].x;
		vec2 rel = spos - hull_pose[i].xy;
		if (dot(rel, rel) > pow(len * 0.75 + 25.0, 2.0)) continue;
		vec2 l = hull_local(i, spos);
		float d = hull_sdf(i, l);
		if (hull_hides_water(i, l)) discard;   // inside the hull: the hull is there, not the sea
		float spd = hull_dims[i].z;
		float spd_k = clamp(spd / 6.0, 0.0, 1.0);
		float bob = clamp(abs(hull_motion[i].x) * 0.8, 0.0, 1.0);
		float bn = sea_noise(xz * 2.2 + vec2(0.0, wave_time * 1.7));
		float bn2 = sea_noise(xz * 5.0 - vec2(wave_time * 2.3, 0.0));
		float breakup = bn * 0.65 + bn2 * 0.35;
		// waterline contact: a thin, broken foam line hugging the hull, wider when moving or bobbing
		float cw = 0.2 + 0.03 * hb + 0.6 * spd_k + 0.5 * bob;
		float contact = (1.0 - smoothstep(0.0, cw, d)) * smoothstep(0.15, 0.55, breakup + 0.35 - d / cw * 0.3);
		contact *= 0.55 + 0.45 * max(spd_k, bob);
		// bow wave: a foam crest peeling off each side of the stem, spreading out at Kelvin's angle
		float from_bow = l.y - hull_dims[i].x;
		float bow = 0.0;
		if (from_bow > -2.0 && spd > 0.4) {
			float arm_d = max(from_bow, 0.0) * 0.36 * (0.6 + 0.4 * spd_k);
			float width = 0.3 + 0.03 * len * spd_k;
			bow = exp(-pow((d - arm_d) / width, 2.0)) * exp(-max(from_bow, 0.0) / (0.18 * len + 2.0));
			bow *= spd_k * smoothstep(0.2, 0.6, breakup + 0.25);
			bow += (1.0 - smoothstep(-1.0, 1.5 + 2.0 * spd_k, from_bow)) * (1.0 - smoothstep(0.0, 0.6 + spd_k, d)) * spd_k;
		}
		// stern wash at the transom while the props are turning
		float aft = l.y - hull_dims[i].y;
		float wash = hull_motion[i].y * (1.0 - smoothstep(-0.05 * len, 0.25 * len + 4.0, aft))
			* (1.0 - smoothstep(0.0, hb * 1.4 + 0.5, abs(l.x) - max(aft, 0.0) * 0.08)) * smoothstep(0.25, 0.7, breakup + 0.2);
		foam = max(foam, clamp(max(contact, max(bow, wash * step(-0.1 * len, aft))), 0.0, 1.0));
		// ripples running out from the hull: normal ripples only, brighter as the ship moves or bobs
		if (fx_quality > 0) {
			float rd = d;
			float amp = (0.06 + 0.22 * max(spd_k, bob)) * exp(-rd / (2.0 + 0.08 * len)) * (1.0 - smoothstep(0.0, 1.0, -rd));
			amp *= smoothstep(0.15, 0.75, sea_noise(xz * 0.6 + vec2(wave_time * 0.4, -wave_time * 0.2)));
			float k = 6.2832 / (0.9 + 0.03 * len);
			float ph = rd * k - wave_time * 5.0;
			float rip = cos(ph + bn * 2.5) * amp;
			// gradient of d in scene xz from screen derivatives (no extra texture reads)
			vec2 dpx = dFdx(spos); vec2 dpy = dFdy(spos);
			float ddx = dFdx(d); float ddy = dFdy(d);
			float det = dpx.x * dpy.y - dpx.y * dpy.x;
			if (abs(det) > 1e-6) {
				vec2 g = vec2(ddx * dpy.y - ddy * dpx.y, ddy * dpx.x - ddx * dpy.x) / det;
				float gl = length(g);
				if (gl > 1e-3) nw.xz -= (g / gl) * rip * near;
			}
			col *= 1.0 + rip * 0.15;
		}
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(nw), 0.0)).xyz);
	ALBEDO = mix(col, vec3(0.92, 0.95, 0.95), foam);
	ROUGHNESS = mix(mix(0.07, 0.22, smoothstep(60.0, 900.0, dist)), 0.75, foam);
	SPECULAR = mix(0.45, 0.2, foam);
	EMISSION = col * glow * 0.2 * (1.0 - foam);   // light back up from a bright, clear-water bottom
}
