#ifndef WATER_DEPTH_CUES
#define WATER_DEPTH_CUES
// Broad optical attenuation, not depth bands. Bottom reflectance fades first;
// the shelf tint remains visible further down. Continuous at every depth.
vec3 bathymetry_tone(float metres, vec3 bottom, vec3 inner, vec3 shelf, vec3 deep) {
	float h = max(metres, 0.);
	float bottom_light = exp2(-h * .178);
	float shelf_light = exp2(-h * .029);
	vec3 bottom_colour = mix(inner, bottom, bottom_light);
	vec3 open_colour = mix(deep, shelf, shelf_light);
	return mix(open_colour, bottom_colour, exp2(-h * .073));
}
#endif
