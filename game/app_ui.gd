class_name AppUI
extends Control
## Front end drawn over the live sea: main menu, location map and 3D ship select.
## Works the way the 1805 game's title, map and showcase screens do, in a modern flat style.
## Drags that land on no button fall through to the sea trial, which orbits the camera.

const ACCENT := Color(0.18, 0.78, 0.90)        # cyan: highlights, tags, markers
const ACTION := Color(1.0, 0.62, 0.16)         # amber: the one main action on each screen
const INK := Color(0.03, 0.06, 0.09)
const PANEL := Color(0.04, 0.08, 0.12, 0.9)
const TEXT := Color(0.95, 0.97, 1.0)
const DIM := Color(0.62, 0.70, 0.77)

## Starting ports: name, country, lon, lat: a spot inside the harbour with at least 8 m of water
## in the bundled seabed data (checked against world data, 2026-12-06).
const PORTS := [
	["Kingston", "Jamaica", -76.8, 17.96], ["Miami", "USA", -80.169, 25.7686],
	["New York", "USA", -74.045, 40.67], ["Halifax", "Canada", -63.565, 44.64],
	["San Francisco", "USA", -122.4, 37.81], ["Vancouver", "Canada", -123.1, 49.295],
	["Honolulu", "USA", -157.8731, 21.2946], ["Panama Canal", "Panama", -79.56, 8.9182],
	["Rio de Janeiro", "Brazil", -43.16, -22.88], ["Cape Town", "South Africa", 18.44, -33.9],
	["Southampton", "UK", -1.3672, 50.8573], ["Rotterdam", "Netherlands", 4.0387, 51.9853],
	["Gibraltar", "Gibraltar", -5.38, 36.13], ["Marseille", "France", 5.34, 43.31],
	["Piraeus", "Greece", 23.62, 37.94], ["Istanbul", "Turkey", 29.01, 41.03],
	["Dubai", "UAE", 55.272, 25.2736], ["Mumbai", "India", 72.8681, 18.9137],
	["Singapore", "Singapore", 103.8482, 1.2482], ["Hong Kong", "China", 114.17, 22.29],
	["Tokyo Bay", "Japan", 139.8022, 35.55], ["Sydney", "Australia", 151.24, -33.8518],
	["Auckland", "New Zealand", 174.78, -36.84], ["Oslo", "Norway", 10.72, 59.89],
]

var trial                        # the sea trial (sea_trial.gd)
var screen := "menu"             # menu, map, select, play
var u := 80.0                    # layout unit, pixels
var pad := 24.0
var font: Font
var bold: FontVariation
var buttons: Array = []          # [rect, callable, style] for the current screen
var _down_button := -1
var _down := {}                  # touch index -> press position (map, swipe strip)
var _pts := {}                   # touch index -> current position (map pinch)
var _moved := {}                 # touch index -> furthest distance from its press
var _swipe_idx := -99
var _styles := {}
var map_tex: Texture2D
var map_c := Vector2(-40.0, 25.0)   # map centre, lon/lat
var map_ppd := 6.0                  # pixels per degree
var pick := Vector2(-76.80, 17.96)
var pick_title := "Kingston"
var pick_sub := "Jamaica"
var pick_ok := true
var location_name := "Kingston, Jamaica"
var _t := 0.0
var detail := MapDetail.new()
var toast := ""
var _toast_t := 0.0


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	font = ThemeDB.fallback_font
	bold = FontVariation.new()
	bold.base_font = font
	bold.variation_embolden = 0.9
	map_tex = load("res://ui/world_map.webp")
	get_viewport().size_changed.connect(layout)
	layout()


func show_screen(s: String) -> void:
	screen = s
	visible = s != "play"
	_down.clear()
	_pts.clear()
	_down_button = -1
	if s == "map":
		map_c = Vector2(pick.x, clampf(pick.y, -50.0, 60.0))
		map_ppd = _min_ppd() * 2.2
	layout()


func layout() -> void:
	var vs := get_viewport_rect().size
	u = minf(vs.y, vs.x * 0.56) / 9.0
	pad = u * 0.45
	buttons.clear()
	match screen:
		"menu":
			var y := vs.y - pad - u * 1.0
			_button(Rect2(pad * 2.0, y, u * 3.6, u * 1.0), "FREE SAIL", func(): trial.set_screen("map"), "action")
			_button(Rect2(pad * 2.0 + u * 3.9, y, u * 2.0, u * 1.0), "EXIT", func(): trial.get_tree().quit(), "ghost")
		"map":
			_button(Rect2(pad, pad, u * 2.0, u * 0.8), "‹  BACK", func(): trial.set_screen("menu"), "ghost")
			var card := _pick_card()
			var b := Rect2(card.position.x + u * 0.3, card.end.y - u * 1.1, card.size.x - u * 0.6, u * 0.8)
			_button(b, "CHOOSE VESSEL  ›", _choose_location, "action" if pick_ok else "off")
			_button(Rect2(vs.x - pad - u * 0.8, pad, u * 0.8, u * 0.8), "+", func(): _zoom_map(1.6, vs / 2), "round")
			_button(Rect2(vs.x - pad - u * 1.8, pad, u * 0.8, u * 0.8), "−", func(): _zoom_map(1.0 / 1.6, vs / 2), "round")
		"select":
			_button(Rect2(pad, pad, u * 2.0, u * 0.8), "‹  MAP", func(): trial.set_screen("map"), "ghost")
			var r := u * 0.55
			var cy := vs.y * 0.45
			_button(Rect2(pad, cy - r, r * 2, r * 2), "‹", func(): _step_ship(-1), "round")
			_button(Rect2(vs.x - pad - r * 2, cy - r, r * 2, r * 2), "›", func(): _step_ship(1), "round")
			_button(Rect2(vs.x - pad - u * 3.2, vs.y - pad - u * 1.0, u * 3.2, u * 1.0), "SET SAIL", func(): trial.set_screen("play"), "action")
	queue_redraw()


func _button(r: Rect2, label: String, call: Callable, style: String) -> void:
	buttons.append([r, call, style, label])


func _process(delta: float) -> void:
	_t += delta
	_toast_t -= delta
	if visible and screen == "map":
		detail.start()
		var vs := get_viewport_rect().size
		var sw := _ll_at(Vector2(0, vs.y))
		detail.want(Rect2(map_c.x - vs.x * 0.5 / map_ppd, sw.y, vs.x / map_ppd, vs.y / map_ppd), map_ppd)
	if visible:
		queue_redraw()


func _exit_tree() -> void:
	detail.stop()


# ------------------------------------------------------------- input

func _input(event: InputEvent) -> void:
	if screen == "play" or not visible:
		return
	var idx := -1
	var pos := Vector2.ZERO
	var pressed := false
	var is_drag := false
	if event is InputEventScreenTouch:
		idx = event.index; pos = event.position; pressed = event.pressed
	elif event is InputEventScreenDrag:
		idx = event.index; pos = event.position; is_drag = true
	elif event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	elif event is InputEventMouseButton and screen == "map" and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		_zoom_map(1.2 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / 1.2, event.position)
		get_viewport().set_input_as_handled()
		return
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		idx = 0; pos = event.position; pressed = event.pressed
	elif event is InputEventMouseMotion and (_down.has(0) or _down_button >= 0):
		idx = 0; pos = event.position; is_drag = true
	else:
		return
	if is_drag:
		if _down.has(idx):
			_drag(idx, pos)
			get_viewport().set_input_as_handled()
		return
	if pressed:
		for i in buttons.size():
			if buttons[i][0].grow(u * 0.1).has_point(pos):
				_down_button = i
				get_viewport().set_input_as_handled()
				return
		if screen == "map" or (screen == "select" and _swipe_rect().has_point(pos)):
			_down[idx] = pos
			_pts[idx] = pos
			_moved[idx] = 0.0
			get_viewport().set_input_as_handled()
	else:
		if _down_button >= 0:
			var b: Array = buttons[_down_button]
			_down_button = -1
			get_viewport().set_input_as_handled()
			if b[0].grow(u * 0.3).has_point(pos) and b[2] != "off":
				trial.audio.tap()
				b[1].call()
			return
		if _down.has(idx):
			var start: Vector2 = _down[idx]
			var moved: float = _moved[idx]
			_down.erase(idx)
			_pts.erase(idx)
			get_viewport().set_input_as_handled()
			if screen == "map" and moved < u * 0.2 and _down.is_empty():
				_tap_map(pos)
			elif screen == "select" and absf(pos.x - start.x) > u * 0.6:
				_step_ship(-1 if pos.x > start.x else 1)


func _drag(idx: int, pos: Vector2) -> void:
	_moved[idx] = maxf(_moved[idx], (pos - _down[idx]).length())
	if screen != "map":
		return
	var prev: Vector2 = _pts[idx]
	if _pts.size() >= 2:
		var other := Vector2.ZERO
		for k in _pts:
			if k != idx:
				other = _pts[k]
		var before := prev.distance_to(other)
		var after := pos.distance_to(other)
		if before > 1.0:
			_zoom_map(after / before, (pos + other) * 0.5)
	else:
		map_c += Vector2(-(pos.x - prev.x), pos.y - prev.y) / map_ppd
		_clamp_map()
	_pts[idx] = pos


# ------------------------------------------------------------- map

func _min_ppd() -> float:
	var vs := get_viewport_rect().size
	return maxf(vs.x / 360.0, vs.y / 150.0)


func _clamp_map() -> void:
	var vs := get_viewport_rect().size
	map_ppd = clampf(map_ppd, _min_ppd(), 3000.0)
	var half := vs.y * 0.5 / map_ppd
	map_c.y = clampf(map_c.y, -78.0 + half, 85.0 - half) if half < 81.5 else 3.5
	map_c.x = wrapf(map_c.x, -180.0, 180.0)


func _zoom_map(k: float, about: Vector2) -> void:
	var ll := _ll_at(about)
	map_ppd *= k
	_clamp_map()
	# keep the point under the fingers where it was
	var now := _ll_at(about)
	map_c += ll - now
	_clamp_map()


func _screen_of(lon: float, lat: float) -> Vector2:
	var vs := get_viewport_rect().size
	var dx := wrapf(lon - map_c.x, -180.0, 180.0)
	return vs * 0.5 + Vector2(dx, -(lat - map_c.y)) * map_ppd


func _ll_at(p: Vector2) -> Vector2:
	var vs := get_viewport_rect().size
	return Vector2(wrapf(map_c.x + (p.x - vs.x * 0.5) / map_ppd, -180.0, 180.0), map_c.y - (p.y - vs.y * 0.5) / map_ppd)


func _tap_map(p: Vector2) -> void:
	# a port marker near the finger wins; otherwise the tapped spot itself
	for port in PORTS:
		if _screen_of(port[2], port[3]).distance_to(p) < u * 0.4:
			_set_pick(Vector2(port[2], port[3]), port[0], port[1])
			return
	# only water can be picked: the spot under the finger, or the nearest water within a fingertip
	var r_deg := u * 0.3 / map_ppd
	var best = null
	var best_d := INF
	for j in range(-4, 5):
		for i in range(-4, 5):
			var q := _ll_at(p + Vector2(i, j) * u * 0.3 / 4.0)
			var smp: Vector3 = trial.world.sample(q.x, q.y)
			var d := Vector2(i, j).length()
			if int(smp.z) >= WorldData.CLASS_SEA and smp.y - smp.x >= 1.0 and d < best_d:
				best_d = d
				best = q
	if best == null:
		toast = "That's land. Tap a spot on the water." if map_ppd > 40.0 else "That's land. Tap the water, or zoom in to pick a spot near the shore."
		_toast_t = 2.5
		return
	var smp2: Vector3 = trial.world.sample(best.x, best.y)
	_set_pick(best, "Lake" if int(smp2.z) == WorldData.CLASS_LAKE else ("River" if int(smp2.z) == WorldData.CLASS_RIVER else "Open water"), _ll_text(best))


func _set_pick(ll: Vector2, title: String, sub: String) -> void:
	pick = ll
	pick_title = title
	pick_sub = sub
	pick_ok = true
	layout()


func _ll_text(ll: Vector2) -> String:
	return "%.2f°%s  %.2f°%s" % [absf(ll.y), "N" if ll.y >= 0 else "S", absf(ll.x), "E" if ll.x >= 0 else "W"]


func _choose_location() -> void:
	location_name = pick_title + (", " + pick_sub if not pick_title in ["Open water", "Lake", "River"] else "  " + pick_sub)
	trial.relocate(pick.x, pick.y)
	trial.set_screen("select")


func _pick_card() -> Rect2:
	var vs := get_viewport_rect().size
	return Rect2(vs.x - pad - u * 4.4, vs.y - pad - u * 2.9, u * 4.4, u * 2.9)


# ------------------------------------------------------------- ship select

func _step_ship(d: int) -> void:
	var ids: Array = trial.specs.keys()
	trial.spawn(ids[wrapi(ids.find(trial.ship_id) + d, 0, ids.size())])
	trial.showcase_camera()


func _swipe_rect() -> Rect2:
	var vs := get_viewport_rect().size
	return Rect2(vs.x * 0.5 - u * 2.3, vs.y - pad - u * 1.0, u * 4.6, u * 1.0)


func _propulsion_text(spec: Dictionary) -> String:
	var counts := {}
	var kw := 0.0
	var order := []
	for p in spec.get("propulsors", []):
		var t: String = p.get("type", "propeller")
		if not counts.has(t):
			order.append(t)
		counts[t] = counts.get(t, 0) + 1
		if t != "tunnel":
			kw += float(p.get("power_kw", 0.0))
	var names := {"azimuth": "azimuth pod", "propeller": "propeller", "waterjet": "waterjet",
		"outboard": "outboard", "tunnel": "bow thruster", "sail": "sail"}
	var parts := []
	for t in order:
		var nm: String = names.get(t, t)
		parts.append(("%d %ss" % [counts[t], nm]) if counts[t] > 1 else nm)
	var s := ", ".join(parts)
	if s.is_empty():
		return ""
	return s[0].to_upper() + s.substr(1) + ("  ·  %s kW" % _thousands(int(kw)) if kw > 0 else "")


func _thousands(n: int) -> String:
	var s := str(n)
	var out := ""
	while s.length() > 3:
		out = "," + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return s + out


# ------------------------------------------------------------- drawing

func _style(fill: Color, radius: float, border := Color(0, 0, 0, 0)) -> StyleBoxFlat:
	var key := "%s|%d|%s" % [fill, int(radius), border]
	if not _styles.has(key):
		var sb := StyleBoxFlat.new()
		sb.bg_color = fill
		sb.set_corner_radius_all(int(radius))
		sb.corner_detail = 10
		sb.anti_aliasing = true
		if border.a > 0.0:
			sb.border_color = border
			sb.set_border_width_all(2)
		_styles[key] = sb
	return _styles[key]


func _text(p: Vector2, s: String, size: float, col := TEXT, align := 0, f: Font = null) -> void:
	var fo: Font = f if f else font
	var fs := int(size)
	var w := fo.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var x := p.x - (w * 0.5 if align == 1 else (w if align == 2 else 0.0))
	draw_string(fo, Vector2(x, p.y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, col)


func _fade(y0: float, y1: float, a0: float, a1: float) -> void:
	var w := get_viewport_rect().size.x
	var c0 := Color(INK, a0)
	var c1 := Color(INK, a1)
	draw_polygon(PackedVector2Array([Vector2(0, y0), Vector2(w, y0), Vector2(w, y1), Vector2(0, y1)]),
		PackedColorArray([c0, c0, c1, c1]))


func _draw_buttons() -> void:
	for i in buttons.size():
		var b: Array = buttons[i]
		var r: Rect2 = b[0]
		var down := i == _down_button
		var label: String = b[3]
		match b[2]:
			"action":
				draw_style_box(_style(ACTION.darkened(0.15) if down else ACTION, r.size.y * 0.5), r)
				_text(r.get_center() + Vector2(0, r.size.y * 0.13), label, r.size.y * 0.36, INK, 1, bold)
			"off":
				draw_style_box(_style(Color(0.3, 0.33, 0.36, 0.8), r.size.y * 0.5), r)
				_text(r.get_center() + Vector2(0, r.size.y * 0.13), label, r.size.y * 0.36, DIM, 1, bold)
			"ghost":
				draw_style_box(_style(Color(1, 1, 1, 0.22) if down else PANEL, r.size.y * 0.5, Color(1, 1, 1, 0.35)), r)
				_text(r.get_center() + Vector2(0, r.size.y * 0.13), label, r.size.y * 0.36, TEXT, 1, bold)
			"round":
				draw_circle(r.get_center(), r.size.x * 0.5, Color(1, 1, 1, 0.25) if down else PANEL)
				draw_arc(r.get_center(), r.size.x * 0.5, 0, TAU, 48, Color(1, 1, 1, 0.35), 2.0, true)
				_text(r.get_center() + Vector2(0, r.size.y * 0.2), label, r.size.y * 0.6, TEXT, 1, bold)


func _draw() -> void:
	match screen:
		"menu": _draw_menu()
		"map": _draw_map()
		"select": _draw_select()
	_draw_buttons()


func _draw_menu() -> void:
	var vs := get_viewport_rect().size
	_fade(0, vs.y * 0.3, 0.55, 0.0)
	_fade(vs.y * 0.42, vs.y, 0.0, 0.85)
	var x := pad * 2.0
	var y := vs.y - pad - u * 1.6
	draw_rect(Rect2(x, y - u * 1.75, u * 0.12, u * 1.25), ACCENT)
	_text(Vector2(x + u * 0.35, y - u * 0.95), "SHIP SIMULATOR", u * 0.95, TEXT, 0, bold)
	_text(Vector2(x + u * 0.38, y - u * 0.5), "Modern ships, real seas, anywhere on Earth", u * 0.32, DIM)
	_text(Vector2(vs.x - pad * 2.0, pad * 2.0 + u * 0.2), "v0.3", u * 0.26, DIM, 2)


## Draw a map texture covering span x span degrees from its north-west corner.
func _draw_geo(tex: Texture2D, west: float, north: float, span: float) -> void:
	var vs := get_viewport_rect().size
	var p := _screen_of(west, north)
	var size := Vector2(span, span) * map_ppd
	if p.x > vs.x:
		p.x -= 360.0 * map_ppd
	if p.x + size.x < 0 or p.x > vs.x or p.y > vs.y or p.y + size.y < 0:
		return
	draw_texture_rect(tex, Rect2(p, size), false)


func _draw_map() -> void:
	var vs := get_viewport_rect().size
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.03, 0.09, 0.17))
	if map_tex:
		var size := Vector2(360.0, 180.0) * map_ppd
		var p0 := _screen_of(-180.0, 90.0)
		p0.x = vs.x * 0.5 - (map_c.x + 180.0) * map_ppd
		for k in [-1, 0, 1]:
			var r := Rect2(p0 + Vector2(k * size.x, 0), size)
			if r.end.x > 0 and r.position.x < vs.x:
				draw_texture_rect(map_tex, r, false)
	# sharper 20-degree tiles, then live coastal detail, as the zoom needs them
	if map_ppd >= 14.0:
		for key in detail.baked:
			var xy: PackedStringArray = key.split("_")
			_draw_geo(detail.baked[key], -180.0 + int(xy[0]) * MapDetail.BAKED_DEG, 90.0 - int(xy[1]) * MapDetail.BAKED_DEG, MapDetail.BAKED_DEG)
	if map_ppd >= MapDetail.LIVE_FROM_PPD:
		for k in detail.live:
			if detail.live[k]:
				_draw_geo(detail.live[k], detail.coast_west + k.x * detail.coast_span, detail.coast_north - k.y * detail.coast_span, detail.coast_span)
	# graticule every 30 degrees
	for lon in range(-180, 180, 30):
		var x := _screen_of(lon, 0).x
		draw_line(Vector2(x, 0), Vector2(x, vs.y), Color(1, 1, 1, 0.05), 1.0)
	for lat in range(-60, 90, 30):
		var y := _screen_of(0, lat).y
		draw_line(Vector2(0, y), Vector2(vs.x, y), Color(1, 1, 1, 0.05), 1.0)
	# ports
	var labels := map_ppd >= 9.0
	for port in PORTS:
		var p := _screen_of(port[2], port[3])
		if p.x < -50 or p.x > vs.x + 50 or p.y < -50 or p.y > vs.y + 50:
			continue
		draw_circle(p, u * 0.11, Color(INK, 0.8))
		draw_circle(p, u * 0.07, ACCENT)
		if labels and not _pick_card().grow(u * 0.2).has_point(p):
			_text(p + Vector2(u * 0.18, u * 0.1), port[0], u * 0.26, TEXT, 0, bold)
	# chosen spot: a pulsing ring and pin
	var pp := _screen_of(pick.x, pick.y)
	var pulse := fmod(_t, 1.6) / 1.6
	var col := ACTION if pick_ok else Color(0.9, 0.35, 0.3)
	draw_arc(pp, u * (0.15 + 0.45 * pulse), 0, TAU, 48, Color(col, 1.0 - pulse), 3.0, true)
	draw_colored_polygon(PackedVector2Array([pp, pp + Vector2(-u * 0.16, -u * 0.38), pp + Vector2(u * 0.16, -u * 0.38)]), col)
	draw_circle(pp + Vector2(0, -u * 0.45), u * 0.2, col)
	draw_circle(pp + Vector2(0, -u * 0.45), u * 0.08, INK)
	# header
	_fade(0, u * 1.9, 0.85, 0.0)
	_text(Vector2(vs.x * 0.5, pad + u * 0.45), "WHERE DO YOU WANT TO SAIL?", u * 0.4, TEXT, 1, bold)
	_text(Vector2(vs.x * 0.5, pad + u * 0.9), "Tap a port or any spot on the water  ·  drag to move  ·  pinch to zoom", u * 0.26, DIM, 1)
	# pick card
	var card := _pick_card()
	draw_style_box(_style(PANEL, u * 0.3), card)
	draw_rect(Rect2(card.position + Vector2(u * 0.3, u * 0.35), Vector2(u * 0.08, u * 0.75)), col)
	_text(card.position + Vector2(u * 0.55, u * 0.78), pick_title, u * 0.45, TEXT, 0, bold)
	_text(card.position + Vector2(u * 0.57, u * 1.22), pick_sub, u * 0.28, DIM)
	if _toast_t > 0.0:
		var tw := font.get_string_size(toast, HORIZONTAL_ALIGNMENT_LEFT, -1, int(u * 0.3)).x + u * 0.8
		var tr := Rect2(vs.x * 0.5 - tw * 0.5, vs.y * 0.5 - u * 0.4, tw, u * 0.8)
		draw_style_box(_style(Color(0.55, 0.12, 0.10, 0.92 * clampf(_toast_t, 0.0, 1.0)), u * 0.4), tr)
		_text(tr.get_center() + Vector2(0, u * 0.1), toast, u * 0.3, Color(TEXT, clampf(_toast_t, 0.0, 1.0)), 1, bold)
	if pick_ok and pick_title in ["Open water", "Lake", "River"]:
		pass
	elif pick_ok:
		_text(card.position + Vector2(u * 0.57, u * 1.58), _ll_text(pick), u * 0.24, DIM)


func _draw_select() -> void:
	var vs := get_viewport_rect().size
	_fade(0, vs.y * 0.3, 0.85, 0.0)
	_fade(vs.y * 0.5, vs.y, 0.0, 0.75)
	var ids: Array = trial.specs.keys()
	var i: int = ids.find(trial.ship_id)
	_text(Vector2(vs.x * 0.5, pad + u * 0.45), "CHOOSE YOUR VESSEL", u * 0.4, TEXT, 1, bold)
	_text(Vector2(vs.x * 0.5, pad + u * 0.9), location_name, u * 0.27, Color(TEXT, 0.85), 1)
	_text(Vector2(vs.x - pad, pad + u * 0.55), "%d / %d" % [i + 1, ids.size()], u * 0.32, TEXT, 2, bold)
	# info card
	var s: Dictionary = trial.specs[trial.ship_id]
	var card := Rect2(pad, vs.y - pad - u * 3.1, u * 5.3, u * 3.1)
	draw_style_box(_style(PANEL, u * 0.3), card)
	var x := card.position.x + u * 0.35
	var y := card.position.y
	_text(Vector2(x, y + u * 0.55), String(s.get("class", "")).to_upper(), u * 0.24, ACCENT, 0, bold)
	_text(Vector2(x, y + u * 1.05), s.get("name", trial.ship_id), u * 0.44, TEXT, 0, bold)
	var stats := [["LENGTH", "%.0f m" % s.get("length_m", 0.0)], ["BEAM", "%.1f m" % s.get("beam_m", 0.0)],
		["DRAFT", "%.1f m" % s.get("draft_m", 0.0)], ["TOP SPEED", "%.0f kn" % s.get("max_speed_kn", 0.0)]]
	for k in stats.size():
		var sx := x + k * u * 1.2
		_text(Vector2(sx, y + u * 1.55), stats[k][0], u * 0.19, DIM, 0, bold)
		_text(Vector2(sx, y + u * 1.95), stats[k][1], u * 0.32, TEXT, 0, bold)
	_text(Vector2(x, y + u * 2.45), _propulsion_text(s), u * 0.24, TEXT)
	_text(Vector2(x, y + u * 2.8), "Crew %d  ·  %s t" % [int(s.get("crew", 0)), _thousands(int(s.get("displacement_t", 0)))], u * 0.24, DIM)
	# swipe strip with page dots
	var sr := _swipe_rect()
	draw_style_box(_style(Color(INK, 0.55), sr.size.y * 0.5, Color(1, 1, 1, 0.18)), sr)
	_text(sr.get_center() + Vector2(0, -u * 0.02), "‹    SWIPE    ›", u * 0.28, TEXT, 1, bold)
	var dw := u * 0.2
	var dx0 := sr.get_center().x - dw * (ids.size() - 1) * 0.5
	for k in ids.size():
		draw_circle(Vector2(dx0 + k * dw, sr.end.y - u * 0.22), u * (0.06 if k == i else 0.035), ACTION if k == i else Color(1, 1, 1, 0.4))
