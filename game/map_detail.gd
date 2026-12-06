class_name MapDetail
extends RefCounted
## Chart map imagery at three levels of detail:
##  - ui/world_map.webp: whole world, 12 px per degree (zoomed out)
##  - ui/map/<x>_<y>.webp: 20 x 20 degree tiles at 60 px per degree (the 1' world data)
##  - live: coastal tiles drawn from coast_15s.swld (240 cells per degree) on a worker thread
## Same palette as tools/bake_map_tiles.py.

const BAKED_DEG := 20.0
const BAKED_PPD := 60.0
const LIVE_FROM_PPD := 250.0     # below this the baked tiles are sharp enough
const MAX_BAKED := 24
const MAX_LIVE := 160

var baked := {}          # "x_y" -> Texture2D
var _baked_order: Array = []
var _baked_wanted := {}  # path -> key, being loaded
var live := {}           # coast tile id (Vector2i) -> ImageTexture (or false when it has no data)
var _live_order: Array = []
var _queue: Array = []   # Vector2i coast tiles to draw, most wanted first
var _done: Array = []    # [Vector2i, Image] from the worker
var _mutex := Mutex.new()
var _sem := Semaphore.new()
var _thread: Thread
var _quit := false
var world := WorldData.new()     # the worker's own reader (files are not shared across threads)
var coast_west := -180.0
var coast_north := 90.0
var coast_span := 0.5


func start() -> void:
	if _thread:
		return
	world.open("res://world/world_1m.swld", "res://world/coast_15s.swld")
	world.cache_limit = 4
	if world.has_coast:
		coast_west = world.coast.west
		coast_north = world.coast.north
		coast_span = float(world.coast.ts) / world.coast.cells_per_deg
	_thread = Thread.new()
	_thread.start(_worker)


func stop() -> void:
	if _thread:
		_quit = true
		_sem.post()
		_thread.wait_to_finish()
		_thread = null


## Ask for what the current view needs; call every frame while the map is shown.
## view: lon/lat rectangle (position = west/south corner, size in degrees; west may be < -180).
func want(view: Rect2, ppd: float) -> void:
	# baked tiles
	if ppd >= 14.0:
		for k in _tiles_in(view, BAKED_DEG, -180.0, 90.0, 18, 9):
			var key := "%d_%d" % [k.x, k.y]
			if baked.has(key):
				_baked_order.erase(key)
				_baked_order.append(key)
				continue
			var path := "res://ui/map/%s.webp" % key
			if not _baked_wanted.has(path):
				_baked_wanted[path] = key
				ResourceLoader.load_threaded_request(path)
	for path in _baked_wanted.keys():
		var st := ResourceLoader.load_threaded_get_status(path)
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			baked[_baked_wanted[path]] = ResourceLoader.load_threaded_get(path)
			_baked_order.append(_baked_wanted[path])
			_baked_wanted.erase(path)
		elif st != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			_baked_wanted.erase(path)
	while _baked_order.size() > MAX_BAKED:
		baked.erase(_baked_order.pop_front())
	# live coastal tiles
	_mutex.lock()
	for d in _done:
		live[d[0]] = ImageTexture.create_from_image(d[1]) if d[1] else false
		_live_order.append(d[0])
	_done.clear()
	_queue.clear()
	if ppd >= LIVE_FROM_PPD and world.has_coast:
		var nx := int(round(360.0 / coast_span))
		var ny := int(round(180.0 / coast_span))
		var c := view.get_center()
		var ks := _tiles_in(view, coast_span, coast_west, coast_north, nx, ny)
		ks.sort_custom(func(a, b): return _tile_centre(a).distance_squared_to(c) < _tile_centre(b).distance_squared_to(c))
		for k in ks:
			if live.has(k):
				_live_order.erase(k)
				_live_order.append(k)
			elif world.coast.has_tile(k.x, k.y):
				_queue.append(k)
	_mutex.unlock()
	if not _queue.is_empty():
		_sem.post()
	while _live_order.size() > MAX_LIVE:
		live.erase(_live_order.pop_front())


func _tile_centre(k: Vector2i) -> Vector2:
	return Vector2(coast_west + (k.x + 0.5) * coast_span, coast_north - (k.y + 0.5) * coast_span)


## Tile indices covering a lon/lat view, wrapping in longitude.
static func _tiles_in(view: Rect2, span: float, west: float, north: float, nx: int, ny: int) -> Array:
	var out := []
	var x0 := int(floor((view.position.x - west) / span))
	var x1 := int(floor((view.end.x - west) / span))
	var y0 := clampi(int(floor((north - view.end.y) / span)), 0, ny - 1)
	var y1 := clampi(int(floor((north - view.position.y) / span)), 0, ny - 1)
	if x1 - x0 > nx:
		x1 = x0 + nx
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			out.append(Vector2i(posmod(x, nx), y))
	return out


func _worker() -> void:
	while true:
		_sem.wait()
		if _quit:
			return
		while true:
			_mutex.lock()
			var k = _queue.pop_front() if not _queue.is_empty() else null
			_mutex.unlock()
			if k == null or _quit:
				break
			var img := _draw_tile(k)
			_mutex.lock()
			_done.append([k, img])
			_mutex.unlock()


func _draw_tile(k: Vector2i) -> Image:
	var t: WorldData.Tile = world.coast.read_tile(k.x, k.y)
	var n := t.size
	var img := Image.create(n, n, false, Image.FORMAT_RGB8)
	var deep := Color(0.03, 0.09, 0.17)
	var mid := Color(0.07, 0.25, 0.38)
	var shallow := Color(0.20, 0.52, 0.60)
	var coastline := Color(0.55, 0.80, 0.86)
	var cell_m := 111000.0 / world.coast.cells_per_deg
	for y in n:
		for x in n:
			var i := y * n + x
			var c := t.cls[i]
			var h := t.height[i]
			var water := c >= WorldData.CLASS_SEA
			if water:
				var d := clampf(t.surface[i] - h, 0.0, 6000.0)
				var tt := clampf(log(1.0 + d) / log(6001.0), 0.0, 1.0)
				img.set_pixel(x, y, shallow.lerp(mid, tt / 0.55) if tt < 0.55 else mid.lerp(deep, (tt - 0.55) / 0.45))
				continue
			# land next to sea or lake gets the coastline colour
			var edge := false
			for o in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				var qx: int = x + o.x
				var qy: int = y + o.y
				if qx >= 0 and qy >= 0 and qx < n and qy < n:
					var qc := t.cls[qy * n + qx]
					if qc == WorldData.CLASS_SEA or qc == WorldData.CLASS_LAKE:
						edge = true
			if edge:
				img.set_pixel(x, y, coastline)
				continue
			var hx := t.height[y * n + mini(x + 1, n - 1)] - t.height[y * n + maxi(x - 1, 0)]
			var hy := t.height[mini(y + 1, n - 1) * n + x] - t.height[maxi(y - 1, 0) * n + x]
			var sh := clampf(1.0 + (hx - hy) / (2.0 * cell_m) * 6.0, 0.82, 1.18)
			var hl := clampf(h / 3000.0, 0.0, 1.0)
			img.set_pixel(x, y, Color(0.17 + 0.10 * hl, 0.20 + 0.10 * hl, 0.22 + 0.09 * hl) * sh)
	return img
