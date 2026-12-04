class_name WaterColour
extends RefCounted
## The bundled regional water-colour map (world/water_colour.wcol: a lossless WebP,
## equirectangular lon -180..180, lat 90..-90; RGB body colour, A log Kd490), and the small
## patch of it the ocean shader samples around the ship. See tools/bake_water_colour.py.

const PATH := "res://world/water_colour.wcol"
var img: Image
var west := -180.0
var north := 90.0
var span_lon := 360.0
var span_lat := 180.0


func open(path := PATH) -> bool:
	if not FileAccess.file_exists(path):
		return false
	img = Image.new()
	if img.load_webp_from_buffer(FileAccess.get_file_as_bytes(path)) != OK:
		img = null
		return false
	return true


## Bilinear sample: RGB body colour (sRGB), A = encoded clarity.
func sample(lon: float, lat: float) -> Color:
	if img == null:
		return Color(0.05, 0.25, 0.4, 0.15)
	var w := img.get_width()
	var h := img.get_height()
	var x := fposmod(lon - west, 360.0) / span_lon * w - 0.5
	var y := (north - lat) / span_lat * h - 0.5
	var x0 := floori(x)
	var y0 := clampi(floori(y), 0, h - 1)
	var y1 := clampi(y0 + 1, 0, h - 1)
	var fx := x - x0
	var fy := clampf(y - floor(y), 0.0, 1.0)
	var c00 := img.get_pixel(posmod(x0, w), y0)
	var c10 := img.get_pixel(posmod(x0 + 1, w), y0)
	var c01 := img.get_pixel(posmod(x0, w), y1)
	var c11 := img.get_pixel(posmod(x0 + 1, w), y1)
	return c00.lerp(c10, fx).lerp(c01.lerp(c11, fx), fy)


## Clarity as Kd490 (1/m): about 0.02 in the open Caribbean, 0.5+ in a river plume.
static func kd(c: Color) -> float:
	return 0.015 * pow(10.0, c.a * 2.3)
