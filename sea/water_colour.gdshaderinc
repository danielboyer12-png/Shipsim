#ifndef WATER_COLOUR
#define WATER_COLOUR
// Regional water colour: the water's own body colour and clarity, from satellite ocean
// colour (ESA Ocean Colour CCI, baked by tools/bake_water_colour.py into a small patch
// around the ship by WaterColour.gd), shaded by depth, weather and the sun.
// Clear Caribbean water shows the sand through 10-20 m and glows turquoise; a muddy river
// plume like the Mississippi's hides the bottom within a metre or two.
uniform sampler2D water_colour_tex : source_color, filter_linear, repeat_disable; // RGB body colour, A log Kd490
uniform bool water_colour_on = false;
uniform float cloud_cover = 0.0;   // 0 clear .. 1 overcast
uniform float storm = 0.0;         // 0 calm .. 1 full gale (stirs up the shallows, greys the sea)
uniform float sun_height = 0.6;    // sine of the sun's elevation (negative at night)

// Kd490 (m^-1) from the map's alpha.
float wc_kd(float a) { return 0.015 * pow(10.0, a * 2.3); }

// Colour of the water at this spot: body colour mixed with the sea floor seen through it.
// depth in metres, bottom = sand colour. Returns linear albedo; glow gets light that comes
// back up from a bright bottom (adds to EMISSION).
vec3 water_colour(vec4 region, float depth, vec3 bottom, out float glow) {
	vec3 body = region.rgb;
	float kd = wc_kd(region.a);
	float shallow = 1.0 - smoothstep(4.0, 30.0, depth);
	kd += storm * 0.35 * shallow + storm * 0.03;              // gales stir up the bottom
	float d = max(depth, 0.0);
	// light down to the bottom and back: red goes first, then green
	vec3 k = kd * vec3(1.6, 1.0, 0.85) + vec3(0.35, 0.06, 0.02);
	vec3 seen = bottom * exp(-2.0 * k * d);
	float vis = exp(-2.0 * kd * d);
	vec3 col = mix(body, seen + body * (1.0 - vis), vis);
	// sky and weather: overcast skies flatten and grey the sea, storms darken it
	float lum = dot(col, vec3(0.3, 0.55, 0.15));
	col = mix(col, vec3(lum) * vec3(0.85, 0.95, 1.0), 0.35 * cloud_cover + 0.3 * storm);
	col *= mix(1.0, 0.92, cloud_cover) * mix(1.0, 0.85, storm);
	float sun = clamp(sun_height, 0.0, 1.0);
	col *= mix(0.55, 1.0, smoothstep(-0.05, 0.35, sun_height));
	glow = vis * smoothstep(0.05, 0.5, sun) * (1.0 - 0.8 * cloud_cover) * (1.0 - storm);
	return col;
}
#endif
