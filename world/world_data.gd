class_name WorldData
extends RefCounted
## Reads the bundled whole-world seabed packs (SWLD v3).
## world_1m.swld: whole Earth, 1 arc-minute (about 1.85 km), 2-degree tiles.
## coast_15s.swld: coastal band only, 15 arc-seconds (about 460 m), half-degree tiles.
## Heights are metres above sea level (seabed negative). Classes: 0 inland, 1 coastal land, 2 sea, 3 lake, 4 river.

const CLASS_INLAND := 0
const CLASS_COAST := 1
const CLASS_SEA := 2
const CLASS_LAKE := 3
const CLASS_RIVER := 4

class Pack:
	var file: FileAccess
	var ts := 0
	var cells_per_deg := 0
	var ntx := 0
	var nty := 0
	var west := -180.0
	var north := 90.0
	var index := PackedInt32Array()  # offset, length, max class per tile

	func open(path: String) -> bool:
		file = FileAccess.open(path, FileAccess.READ)
		if file == null:
			return false
		if file.get_buffer(4).get_string_from_ascii() != "SWLD" or file.get_32() != 3:
			return false
		ts = file.get_32()
		cells_per_deg = file.get_32()
		ntx = file.get_32()
		nty = file.get_32()
		west = file.get_double()
		north = file.get_double()
		index = file.get_buffer(ntx * nty * 12).to_int32_array()
		return true

	func has_tile(tx: int, ty: int) -> bool:
		return tx >= 0 and ty >= 0 and tx < ntx and ty < nty and index[(ty * ntx + tx) * 3 + 1] > 0

	func read_tile(tx: int, ty: int) -> Tile:
		var i := (ty * ntx + tx) * 3
		file.seek(index[i])
		var n := ts * ts
		var raw := file.get_buffer(index[i + 1]).decompress(n * 5, FileAccess.COMPRESSION_ZSTD)
		var t := Tile.new()
		t.size = ts
		t.height = _decode_heights(raw, ts)
		t.cls = raw.slice(n * 2, n * 3)
		t.surface = _i16(raw.slice(n * 3, n * 5))
		return t

	static func _i16(b: PackedByteArray) -> PackedFloat32Array:
		var out := PackedFloat32Array()
		out.resize(b.size() / 2)
		for k in out.size():
			out[k] = b.decode_s16(k * 2)
		return out

	static func _decode_heights(raw: PackedByteArray, s: int) -> PackedFloat32Array:
		var n := s * s
		var c := PackedInt32Array()
		c.resize(n)
		for y in s:
			for x in s:
				var k := y * s + x
				var u := raw[k] | (raw[n + k] << 8)
				var r := (u >> 1) ^ -(u & 1)
				var p := 0
				if y == 0:
					p = 0 if x == 0 else c[k - 1]
				else:
					var b := c[k - s]
					var a := c[k - 1] if x > 0 else b
					var d := c[k - s - 1] if x > 0 else b
					var mx := maxi(a, b)
					var mn := mini(a, b)
					p = mn if d >= mx else (mx if d <= mn else a + b - d)
				c[k] = r + p
		var h := PackedFloat32Array()
		h.resize(n)
		for k in n:
			h[k] = WorldData.dequant(c[k])
		return h

class Tile:
	var size := 0
	var height := PackedFloat32Array()
	var cls := PackedByteArray()
	var surface := PackedFloat32Array()

static func dequant(c: int) -> float:
	if c >= 0:
		return float(c) if c <= 100 else 100.0 + (c - 100) * 5.0
	if c >= -200:
		return c * 0.5
	if c >= -650:
		return -100.0 + (c + 200) * 2.0
	return -1000.0 + (c + 650) * 10.0

var base := Pack.new()
var coast := Pack.new()
var has_coast := false
var cache := {}
var lru: Array = []
var cache_limit := 48

func open(base_path := "res://world/world_1m.swld", coast_path := "res://world/coast_15s.swld") -> bool:
	if not base.open(base_path):
		return false
	has_coast = coast.open(coast_path)
	return true

func _tile(pack: Pack, key: String, tx: int, ty: int) -> Tile:
	if cache.has(key):
		lru.erase(key)
		lru.append(key)
		return cache[key]
	var t := pack.read_tile(tx, ty)
	cache[key] = t
	lru.append(key)
	while lru.size() > cache_limit:
		cache.erase(lru.pop_front())
	return t

## Returns Vector3(seabed or ground height m, water surface m, class) at lon/lat, bilinear on height.
func sample(lon: float, lat: float) -> Vector3:
	lon = fposmod(lon + 180.0, 360.0) - 180.0
	lat = clampf(lat, -89.999, 89.999)
	var pack := base
	var tag := "b"
	if has_coast:
		var cx := int(floor((lon - coast.west) * coast.cells_per_deg / coast.ts))
		var cy := int(floor((coast.north - lat) * coast.cells_per_deg / coast.ts))
		if coast.has_tile(cx, cy):
			pack = coast
			tag = "c"
	var fx := (lon - pack.west) * pack.cells_per_deg - 0.5
	var fy := (pack.north - lat) * pack.cells_per_deg - 0.5
	var x0 := int(floor(fx))
	var y0 := int(floor(fy))
	var h := 0.0
	var wsum := 0.0
	var near_cls := 0
	var near_surf := 0.0
	var best_w := -1.0
	for j in 2:
		for i in 2:
			var gx := posmod(x0 + i, pack.ntx * pack.ts)
			var gy := clampi(y0 + j, 0, pack.nty * pack.ts - 1)
			var tx := gx / pack.ts
			var ty := gy / pack.ts
			if not pack.has_tile(tx, ty):
				continue
			var t := _tile(pack, "%s%d_%d" % [tag, tx, ty], tx, ty)
			var k := (gy % pack.ts) * pack.ts + (gx % pack.ts)
			var w := (1.0 - absf(fx - (x0 + i))) * (1.0 - absf(fy - (y0 + j)))
			h += t.height[k] * w
			wsum += w
			if w > best_w:
				best_w = w
				near_cls = t.cls[k]
				near_surf = t.surface[k]
	return Vector3(h / maxf(wsum, 0.0001), near_surf, near_cls)

## Depth of water under a point (positive metres), 0 on land.
func depth_at(lon: float, lat: float) -> float:
	var s := sample(lon, lat)
	if int(s.z) < CLASS_SEA:
		return 0.0
	return maxf(0.0, s.y - s.x)


## Nearest-cell raster for the chart map: w x h cells starting at (west, north), step degrees
## per cell. Uses the coastal pack where it has a tile. Returns [heights, classes, surfaces].
func raster(west: float, north: float, step: float, w: int, h: int, use_coast := true) -> Array:
	var hs := PackedFloat32Array()
	var cl := PackedByteArray()
	var sf := PackedFloat32Array()
	hs.resize(w * h)
	cl.resize(w * h)
	sf.resize(w * h)
	var last_id := -1
	var t: Tile = null
	for j in h:
		var lat := clampf(north - (j + 0.5) * step, -89.999, 89.999)
		for i in w:
			var lon := fposmod(west + (i + 0.5) * step + 180.0, 360.0) - 180.0
			var pack := base
			var tag := "b"
			if use_coast and has_coast:
				var cx := int(floor((lon - coast.west) * coast.cells_per_deg / coast.ts))
				var cy := int(floor((coast.north - lat) * coast.cells_per_deg / coast.ts))
				if coast.has_tile(cx, cy):
					pack = coast
					tag = "c"
			var gx := clampi(int((lon - pack.west) * pack.cells_per_deg), 0, pack.ntx * pack.ts - 1)
			var gy := clampi(int((pack.north - lat) * pack.cells_per_deg), 0, pack.nty * pack.ts - 1)
			var tx := gx / pack.ts
			var ty := gy / pack.ts
			var k := j * w + i
			if not pack.has_tile(tx, ty):
				hs[k] = -4000.0
				cl[k] = CLASS_SEA
				continue
			var tid := (ty * 100000 + tx) * 2 + (1 if tag == "c" else 0)
			if tid != last_id:
				t = _tile(pack, "%s%d_%d" % [tag, tx, ty], tx, ty)
				last_id = tid
			var c := (gy % pack.ts) * pack.ts + (gx % pack.ts)
			hs[k] = t.height[c]
			cl[k] = t.cls[c]
			sf[k] = t.surface[c]
	return [hs, cl, sf]
