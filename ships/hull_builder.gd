class_name HullBuilder
extends RefCounted
## Builds a detailed, game-ready model for each ship from its spec: a lofted hull with
## bow and stern shapes, paint lines, deck, and a superstructure kit for its type.
## Godot axes: +X starboard, +Y up (0 = design waterline), -Z forward. Origin at midships.

const SEG := 48          # hull stations
const RING := 12         # points per half section, keel to deck edge

var st := SurfaceTool.new()
var spec: Dictionary
var id := ""
var L := 10.0
var B := 3.0
var T := 1.0
var D := 2.0
var cb := 0.5
var planing := false
var rng := RandomNumberGenerator.new()

# paint
var c_bottom := Color(0.55, 0.13, 0.11)
var c_boot := Color(0.08, 0.08, 0.09)
var c_side := Color(0.10, 0.17, 0.32)
var c_deck := Color(0.36, 0.40, 0.36)
var c_house := Color(0.93, 0.93, 0.91)
var c_window := Color(0.10, 0.14, 0.18)
var c_funnel := Color(0.85, 0.55, 0.12)
var c_metal := Color(0.45, 0.47, 0.49)
var c_black := Color(0.07, 0.07, 0.08)
var c_rail := Color(0.85, 0.85, 0.85)


func build(ship_id: String, specs: Dictionary) -> Node3D:
	id = ship_id
	spec = specs[ship_id]
	L = float(spec.length_m)
	B = float(spec.beam_m)
	T = float(spec.draft_m)
	D = float(spec.depth_m)
	cb = float(spec.block_coefficient)
	planing = String(spec.get("hull_form", "")) == "planing"
	rng.seed = hash(ship_id)
	_palette()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_hull()
	call("_kit_" + id)
	st.generate_normals()
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.62
	mat.metallic_specular = 0.35
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mesh := st.commit()
	mesh.surface_set_material(0, mat)
	var root := Node3D.new()
	root.name = String(spec.name).replace(" ", "_").replace("(", "").replace(")", "")
	var mi := MeshInstance3D.new()
	mi.name = "Model"
	mi.mesh = mesh
	root.add_child(mi)
	mi.owner = root
	return root


func _palette() -> void:
	match id:
		"rib":
			c_side = Color(0.14, 0.14, 0.15)
			c_bottom = Color(0.14, 0.14, 0.15)
			c_boot = Color(0.14, 0.14, 0.15)
			c_deck = Color(0.25, 0.26, 0.27)
		"pilot":
			c_side = Color(0.07, 0.08, 0.10)
			c_house = Color(0.92, 0.42, 0.10)
			c_deck = Color(0.3, 0.32, 0.33)
		"tug":
			c_side = Color(0.07, 0.10, 0.22)
			c_house = Color(0.95, 0.95, 0.94)
			c_funnel = Color(0.88, 0.62, 0.10)
		"ferry":
			c_side = Color(0.95, 0.95, 0.95)
			c_funnel = Color(0.10, 0.30, 0.62)
		"coaster":
			c_side = Color(0.12, 0.30, 0.22)
			c_funnel = Color(0.90, 0.80, 0.20)
			c_deck = Color(0.45, 0.25, 0.18)
		"feeder":
			c_side = Color(0.62, 0.12, 0.10)
			c_funnel = Color(0.95, 0.95, 0.95)


# ---------------------------------------------------------------- hull loft

func _deck_y(s: float) -> float:
	# freeboard with sheer; tugs and pilot boats carry a high bow
	var fb := D - T
	var sheer := (0.06 if not planing else 0.12) * D
	if id in ["tug", "pilot"]:
		sheer = 0.28 * D
	return fb + sheer * pow(maxf(s, 0.0), 2.0) + 0.02 * D * pow(minf(s, 0.0), 2.0)


func _keel_y(s: float) -> float:
	if planing:
		return -T * (1.0 - smoothstep(0.35, 1.0, s) * 0.85)
	var stem0 := 0.82 if cb > 0.65 else 0.7
	var k := -T * (1.0 - pow(clampf((s - stem0) / (1.0 - stem0), 0.0, 1.0), 2.0) * 0.55)
	# run aft: the hull lifts to the transom (propeller aperture)
	k += T * 0.55 * pow(clampf((-s - 0.78) / 0.22, 0.0, 1.0), 1.6)
	return k


func _plan(s: float) -> float:
	# half-beam fraction at the deck edge
	var bow0 := 0.25 + 0.45 * clampf((cb - 0.4) / 0.35, 0.0, 1.0)
	if planing:
		bow0 = 0.2
	var p := 1.0
	if s > bow0:
		var t := (s - bow0) / (1.0 - bow0)
		p = sqrt(maxf(1.0 - pow(t, 1.8 if not planing else 1.5), 0.0))
		p = maxf(p, 0.02)
	elif s < -0.6:
		var t := (-s - 0.6) / 0.4
		var transom := 0.95 if planing else (0.82 if id != "tug" else 0.9)
		p = lerpf(1.0, transom, t * t)
	return p


func _half_breadth(s: float, f: float) -> float:
	# f: 0 at keel, 1 at deck edge
	var hb := 0.5 * B * _plan(s)
	if planing:
		var chine := 0.35
		var deadrise := 0.85 if s < 0.4 else lerpf(0.85, 0.5, (s - 0.4) / 0.6)
		if f < chine:
			return hb * deadrise * (f / chine)
		return hb * lerpf(deadrise, 1.0, pow((f - chine) / (1.0 - chine), 0.7))
	var fullness := lerpf(2.0, 9.0, clampf((cb - 0.45) / 0.3, 0.0, 1.0))
	var ends := clampf(1.0 - absf(s) * 1.25, 0.0, 1.0)
	var n := lerpf(1.6, fullness, ends)
	var bilge := 1.0 - pow(1.0 - clampf(f * 1.6, 0.0, 1.0), n)
	var flare := 1.0 + 0.08 * smoothstep(0.5, 1.0, s) * f
	return hb * bilge * flare


func _bulb(s: float, y: float) -> float:
	if not id in ["feeder", "coaster", "ferry"]:
		return 0.0
	var by := -0.55 * T
	var r := 0.13 * B
	var d := (y - by) / (r * 1.4)
	return r * sqrt(maxf(1.0 - d * d, 0.0)) * smoothstep(0.85, 0.97, s) * (1.0 - smoothstep(1.0, 1.05, s))


func _paint(y: float) -> Color:
	if y < -0.05:
		return c_bottom
	if y < 0.35 + 0.02 * L * 0.05:
		return c_boot
	return c_side


func _section(s: float) -> PackedVector3Array:
	var pts := PackedVector3Array()
	var ky := _keel_y(s)
	var dy := _deck_y(s)
	var z := -s * 0.5 * L
	for i in RING + 1:
		var f := float(i) / RING
		var y := lerpf(ky, dy, f)
		var x := _half_breadth(s, f) + _bulb(s, y)
		pts.append(Vector3(x, y, z))
	return pts


func _hull() -> void:
	var secs: Array[PackedVector3Array] = []
	var ss: PackedFloat32Array = []
	for i in SEG + 1:
		var t := float(i) / SEG
		var s := -1.0 + 2.0 * t
		ss.append(s)
		secs.append(_section(s))
	# skin, both sides
	for side: float in [1.0, -1.0]:
		for i in SEG:
			for j in RING:
				var a := secs[i][j] * Vector3(side, 1, 1)
				var b := secs[i + 1][j] * Vector3(side, 1, 1)
				var c := secs[i + 1][j + 1] * Vector3(side, 1, 1)
				var d := secs[i][j + 1] * Vector3(side, 1, 1)
				if side > 0:
					_quad(a, b, c, d, _paint((a.y + c.y) * 0.5))
				else:
					_quad(a, d, c, b, _paint((a.y + c.y) * 0.5))
	# deck (slight camber)
	for i in SEG:
		var a := secs[i][RING]
		var b := secs[i + 1][RING]
		var camber := 0.012 * B
		var ca := Vector3(0, a.y + camber, a.z)
		var cbv := Vector3(0, b.y + camber, b.z)
		_quad(Vector3(-a.x, a.y, a.z), Vector3(-b.x, b.y, b.z), cbv, ca, c_deck)
		_quad(ca, cbv, b, a, c_deck)
	# transom
	var tr := secs[0]
	for j in RING:
		var p := tr[j]
		var q := tr[j + 1]
		_quad(Vector3(-p.x, p.y, p.z), Vector3(p.x, p.y, p.z), Vector3(q.x, q.y, q.z), Vector3(-q.x, q.y, q.z), _paint((p.y + q.y) * 0.5))
	# bulwark / rail along the sheer
	var bh := clampf(0.06 * D, 0.25, 1.2)
	for side: float in [1.0, -1.0]:
		for i in range(2, SEG - 1):
			var a := secs[i][RING] * Vector3(side, 1, 1)
			var b := secs[i + 1][RING] * Vector3(side, 1, 1)
			var col := c_side if not id in ["ferry"] else c_house
			if planing:
				col = c_rail
				_box(Vector3((a.x + b.x) * 0.5, a.y + 0.45, (a.z + b.z) * 0.5), Vector3(0.04, 0.04, absf(b.z - a.z) + 0.02), col)
				continue
			_quad_2s(a, b, b + Vector3(0, bh, 0), a + Vector3(0, bh, 0), col)
	if id == "rib":
		_rib_tubes(secs)
	if id == "tug":
		_fender_band(secs)


func _quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color) -> void:
	st.set_color(col)
	st.add_vertex(a)
	st.add_vertex(b)
	st.add_vertex(c)
	st.add_vertex(a)
	st.add_vertex(c)
	st.add_vertex(d)


func _quad_2s(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color) -> void:
	_quad(a, b, c, d, col)
	_quad(a, d, c, b, col)


func _box(center: Vector3, size: Vector3, col: Color, yaw := 0.0) -> void:
	var h := size * 0.5
	var bs := Basis(Vector3.UP, yaw)
	var p := func(x: float, y: float, z: float) -> Vector3:
		return center + bs * Vector3(x * h.x, y * h.y, z * h.z)
	var v: Array = [p.call(-1, -1, -1), p.call(1, -1, -1), p.call(1, 1, -1), p.call(-1, 1, -1), p.call(-1, -1, 1), p.call(1, -1, 1), p.call(1, 1, 1), p.call(-1, 1, 1)]
	_quad(v[0], v[3], v[2], v[1], col)  # front (-z)
	_quad(v[5], v[6], v[7], v[4], col)  # back
	_quad(v[4], v[7], v[3], v[0], col)  # left
	_quad(v[1], v[2], v[6], v[5], col)  # right
	_quad(v[3], v[7], v[6], v[2], col)  # top
	_quad(v[0], v[1], v[5], v[4], col)  # bottom


func _cyl(a: Vector3, b: Vector3, r0: float, r1: float, col: Color, sides := 12, caps := true) -> void:
	var axis := (b - a).normalized()
	var ref := Vector3.UP if absf(axis.y) < 0.9 else Vector3.RIGHT
	var u := axis.cross(ref).normalized()
	var w := axis.cross(u)
	for i in sides:
		var t0 := TAU * i / sides
		var t1 := TAU * (i + 1) / sides
		var d0 := u * cos(t0) + w * sin(t0)
		var d1 := u * cos(t1) + w * sin(t1)
		_quad(a + d0 * r0, a + d1 * r0, b + d1 * r1, b + d0 * r1, col)
		if caps:
			st.set_color(col)
			st.add_vertex(b)
			st.add_vertex(b + d0 * r1)
			st.add_vertex(b + d1 * r1)
			st.add_vertex(a)
			st.add_vertex(a + d1 * r0)
			st.add_vertex(a + d0 * r0)


## A deckhouse with banded windows on every face.
func _house(center: Vector3, size: Vector3, decks: int, window_rows := true, col := Color()) -> void:
	if col == Color():
		col = c_house
	_box(center, size, col)
	if not window_rows:
		return
	var deck_h := size.y / decks
	for k in decks:
		var y := center.y - size.y * 0.5 + deck_h * (k + 0.55)
		var wh := deck_h * 0.32
		_box(Vector3(center.x, y, center.z), Vector3(size.x + 0.04, wh, size.z * 0.86), c_window)
		_box(Vector3(center.x, y, center.z), Vector3(size.x * 0.86, wh, size.z + 0.04), c_window)


## Bridge: a wider top deck with wraparound windows and wings.
func _bridge(z: float, y: float, width: float, depth: float, height := 2.8, wings := true) -> void:
	_box(Vector3(0, y + height * 0.5, z), Vector3(width * 0.72, height, depth), c_house)
	_box(Vector3(0, y + height * 0.6, z), Vector3(width * 0.72 + 0.05, height * 0.42, depth * 0.9), c_window)
	_box(Vector3(0, y + height * 0.6, z), Vector3(width * 0.66, height * 0.42, depth + 0.05), c_window)
	if wings:
		_box(Vector3(0, y + 1.0, z - depth * 0.25), Vector3(width, 0.25, depth * 0.45), c_house)
		for sx: float in [-1.0, 1.0]:
			_box(Vector3(sx * width * 0.5, y + 1.35, z - depth * 0.25), Vector3(0.12, 0.9, depth * 0.45), c_house)
	_box(Vector3(0, y + height + 0.1, z), Vector3(width * 0.74, 0.2, depth * 1.05), c_house)
	# radar mast
	_cyl(Vector3(0, y + height, z + depth * 0.2), Vector3(0, y + height + 3.0 + 0.02 * L, z + depth * 0.2), 0.12, 0.08, c_house)
	_box(Vector3(0, y + height + 2.2 + 0.02 * L, z + depth * 0.2), Vector3(minf(width * 0.4, 4.5), 0.12, 0.35), c_black)


func _funnel(z: float, y: float, w: float, h: float, col := Color()) -> void:
	if col == Color():
		col = c_funnel
	_box(Vector3(0, y + h * 0.5, z), Vector3(w, h, w * 1.5), col, 0.0)
	_box(Vector3(0, y + h - 0.3, z), Vector3(w * 1.02, 0.6, w * 1.52), c_black)


func _rails(z0: float, z1: float, y: float, half_w: float) -> void:
	var n := maxi(2, int(absf(z1 - z0) / 1.5))
	for sx: float in [-1.0, 1.0]:
		_box(Vector3(sx * half_w, y + 1.0, (z0 + z1) * 0.5), Vector3(0.05, 0.05, absf(z1 - z0)), c_rail)
		_box(Vector3(sx * half_w, y + 0.5, (z0 + z1) * 0.5), Vector3(0.03, 0.03, absf(z1 - z0)), c_rail)
		for i in n + 1:
			var z := lerpf(z0, z1, float(i) / n)
			_box(Vector3(sx * half_w, y + 0.5, z), Vector3(0.04, 1.0, 0.04), c_rail)


func _deck_at(zpos: float) -> float:
	return _deck_y(-zpos / (0.5 * L))


func _beam_at(zpos: float) -> float:
	return 0.5 * B * _plan(-zpos / (0.5 * L))


# ---------------------------------------------------------------- type kits

func _rib_tubes(secs: Array[PackedVector3Array]) -> void:
	var c := Color(0.95, 0.42, 0.08)
	for side: float in [1.0, -1.0]:
		var prev := Vector3.ZERO
		for i in range(1, SEG + 1):
			var p := secs[i][RING] * Vector3(side, 1, 1)
			var s := -1.0 + 2.0 * float(i) / SEG
			var r := 0.24 * (1.0 - 0.35 * smoothstep(0.5, 1.0, s))
			var q := p + Vector3(side * 0.05, 0.1 + 0.15 * smoothstep(0.5, 1.0, s), 0)
			if i > 1:
				_cyl(prev, q, r, r, c, 10, false)
			prev = q
		# tube ends at the transom
		_cyl(prev, prev + Vector3(0, 0.02, 0.0), 0.16, 0.16, c, 10, true)


func _kit_rib() -> void:
	var y := _deck_y(0.0)
	# console with windscreen
	_box(Vector3(0, y + 0.55, 0.3), Vector3(0.9, 1.1, 0.8), Color(0.9, 0.9, 0.9))
	_box(Vector3(0, y + 1.25, -0.05), Vector3(0.95, 0.45, 0.06), Color(0.2, 0.25, 0.3, 1.0))
	# jockey seats
	for z: float in [1.3, 2.1]:
		_box(Vector3(0, y + 0.5, z), Vector3(0.6, 0.8, 0.55), Color(0.12, 0.12, 0.13))
	# A-frame with lights and antenna
	var az := 2.9
	for sx: float in [-1.0, 1.0]:
		_cyl(Vector3(sx * 0.95, y, az), Vector3(sx * 0.55, y + 1.9, az), 0.04, 0.04, c_rail, 8)
	_cyl(Vector3(-0.55, y + 1.9, az), Vector3(0.55, y + 1.9, az), 0.04, 0.04, c_rail, 8)
	_box(Vector3(0, y + 1.98, az), Vector3(0.6, 0.1, 0.15), Color(0.1, 0.3, 0.9))
	_cyl(Vector3(0.4, y + 1.9, az), Vector3(0.4, y + 3.0, az), 0.015, 0.01, c_black, 6)
	# twin outboards
	for sx: float in [-0.45, 0.45]:
		var zz := 0.5 * L + 0.15
		_box(Vector3(sx, y + 0.1, zz + 0.25), Vector3(0.45, 0.7, 0.6), Color(0.08, 0.08, 0.08))
		_box(Vector3(sx, y - 0.55, zz + 0.3), Vector3(0.14, 0.7, 0.3), Color(0.15, 0.15, 0.15))
		_box(Vector3(sx, y - 0.9, zz + 0.3), Vector3(0.1, 0.12, 0.5), Color(0.2, 0.2, 0.2))


func _kit_pilot() -> void:
	var y := _deck_at(-1.0)
	# wheelhouse with steep forward windows and an aft door
	_box(Vector3(0, y + 1.3, -0.5), Vector3(B * 0.66, 2.6, 6.0), c_house)
	_box(Vector3(0, y + 1.9, -0.5), Vector3(B * 0.67, 0.75, 5.2), c_window)
	_box(Vector3(0, y + 1.9, -3.52), Vector3(B * 0.6, 0.85, 0.08), c_window)
	_box(Vector3(0, y + 2.65, -0.5), Vector3(B * 0.7, 0.15, 6.4), c_house)
	# mast with lights, searchlight, radar
	_cyl(Vector3(0, y + 2.7, 0.8), Vector3(0, y + 5.4, 0.8), 0.08, 0.05, c_house, 8)
	_box(Vector3(0, y + 4.4, 0.8), Vector3(1.6, 0.1, 0.3), c_black)
	_box(Vector3(0, y + 3.1, 1.6), Vector3(1.8, 0.45, 0.5), c_black)
	# rubbing strake and side boarding platforms
	for sx: float in [-1.0, 1.0]:
		for i in 10:
			var z := lerpf(6.5, -6.5, i / 9.0)
			var hb := _beam_at(z)
			_box(Vector3(sx * (hb + 0.1), _deck_at(z) - 0.25, z), Vector3(0.3, 0.3, 1.5), c_black)
	_rails(-7.5, 4.0, _deck_at(-6.0), B * 0.45)


func _fender_band(secs: Array[PackedVector3Array]) -> void:
	for side: float in [1.0, -1.0]:
		for i in range(1, SEG):
			var a := secs[i][RING] * Vector3(side, 1, 1)
			var b := secs[i + 1][RING] * Vector3(side, 1, 1)
			_cyl(a + Vector3(side * 0.25, -0.4, 0), b + Vector3(side * 0.25, -0.4, 0), 0.45, 0.45, c_black, 8, false)
	# bow push fender
	_cyl(Vector3(-2.0, _deck_y(1.0) - 0.7, -0.5 * L - 0.3), Vector3(2.0, _deck_y(1.0) - 0.7, -0.5 * L - 0.3), 0.8, 0.8, c_black, 10)


func _kit_tug() -> void:
	var y := _deck_at(0.0)
	# main deckhouse, then the elevated all-round wheelhouse
	_house(Vector3(0, y + 1.6, 1.0), Vector3(B * 0.62, 3.2, 11.0), 1)
	_box(Vector3(0, y + 3.6, -0.5), Vector3(B * 0.55, 0.8, 7.0), c_house)
	_box(Vector3(0, y + 5.4, -1.0), Vector3(B * 0.58, 2.8, 5.2), c_house)
	_box(Vector3(0, y + 5.6, -1.0), Vector3(B * 0.59, 1.5, 5.0), c_window)
	_box(Vector3(0, y + 5.6, -1.0), Vector3(B * 0.55, 1.5, 5.25), c_window)
	_box(Vector3(0, y + 6.9, -1.0), Vector3(B * 0.62, 0.2, 5.6), c_house)
	# twin funnels aft of the wheelhouse
	for sx: float in [-1.0, 1.0]:
		_box(Vector3(sx * B * 0.2, y + 4.8, 4.6), Vector3(1.1, 3.4, 1.6), c_funnel)
		_box(Vector3(sx * B * 0.2, y + 6.3, 4.6), Vector3(1.12, 0.4, 1.62), c_black)
	# mast and lights
	_cyl(Vector3(0, y + 7.0, -1.0), Vector3(0, y + 11.0, -1.0), 0.15, 0.1, c_house)
	_box(Vector3(0, y + 9.0, -1.0), Vector3(2.4, 0.15, 0.4), c_black)
	# bow towing winch and staple
	var zw := -0.5 * L + 8.0
	var yw := _deck_at(zw)
	_cyl(Vector3(-1.6, yw + 1.0, zw), Vector3(1.6, yw + 1.0, zw), 0.9, 0.9, Color(0.75, 0.1, 0.1))
	_box(Vector3(0, yw + 0.4, zw), Vector3(4.2, 0.8, 2.4), c_metal)
	_cyl(Vector3(-1.2, yw, zw - 4.0), Vector3(-1.2, yw + 1.4, zw - 4.0), 0.25, 0.25, c_metal, 8)
	_cyl(Vector3(1.2, yw, zw - 4.0), Vector3(1.2, yw + 1.4, zw - 4.0), 0.25, 0.25, c_metal, 8)
	_cyl(Vector3(-1.2, yw + 1.4, zw - 4.0), Vector3(1.2, yw + 1.4, zw - 4.0), 0.25, 0.25, c_metal, 8)
	# aft towing hook
	_box(Vector3(0, y + 0.6, 0.5 * L - 5.0), Vector3(1.2, 1.2, 1.0), c_metal)
	# azimuth pods (visible below the hull)
	for sx: float in [-3.4, 3.4]:
		var zp := 0.5 * L - 3.5
		_cyl(Vector3(sx, _keel_y(-zp / (0.5 * L)), zp), Vector3(sx, -T - 1.3, zp), 0.35, 0.35, c_metal, 8)
		_cyl(Vector3(sx, -T - 1.6, zp - 0.9), Vector3(sx, -T - 1.6, zp + 0.9), 1.3, 1.3, c_metal, 14)


func _kit_ferry() -> void:
	var y := _deck_at(0.0)
	var decks := 5
	var deck_h := 2.9
	var z0 := -0.5 * L + 22.0
	var z1 := 0.5 * L - 8.0
	for k in decks:
		var shrink := 1.0 - 0.06 * k
		var zf := z0 + 4.0 * k
		var zb := z1 - 3.0 * k
		var c := Vector3(0, y + deck_h * (k + 0.5), (zf + zb) * 0.5)
		_house(c, Vector3(B * 0.98 * shrink, deck_h, zb - zf), 1)
		# open promenade rails on the upper decks
		if k >= 3:
			_rails(zf, zb, y + deck_h * (k + 1), B * 0.49 * shrink)
	var top := y + deck_h * decks
	_bridge(z0 + 6.0, top - deck_h, B * 1.02, 6.0, 2.9)
	# twin funnels and a mast
	for sx: float in [-1.0, 1.0]:
		_box(Vector3(sx * 4.0, top + 3.0, z1 - 18.0), Vector3(2.4, 6.0, 7.0), c_funnel)
		_box(Vector3(sx * 4.0, top + 5.7, z1 - 18.0), Vector3(2.42, 0.6, 7.02), c_black)
	_cyl(Vector3(0, top, z0 + 18.0), Vector3(0, top + 8.0, z0 + 18.0), 0.25, 0.15, c_house)
	# lifeboats in davits along both sides
	for sx: float in [-1.0, 1.0]:
		for i in 4:
			var zl := lerpf(z0 + 20.0, z1 - 30.0, i / 3.0)
			_cyl(Vector3(sx * (B * 0.47), y + deck_h * 2.4, zl - 4.0), Vector3(sx * (B * 0.47), y + deck_h * 2.4, zl + 4.0), 1.2, 1.1, Color(0.95, 0.45, 0.05), 10)
	# stern ramp and bow visor line
	_box(Vector3(0, y - 2.0, 0.5 * L - 0.2), Vector3(B * 0.5, 4.0, 0.3), c_metal)
	_box(Vector3(0, _deck_at(-0.5 * L + 6.0) - 0.5, -0.5 * L + 6.0), Vector3(B * 0.4, 0.08, 0.1), c_black)


func _kit_coaster() -> void:
	var y := _deck_at(0.0)
	var aft := 0.5 * L
	# hatch coamings and covers
	var h0 := -0.5 * L + 12.0
	var h1 := aft - 20.0
	_box(Vector3(0, y + 0.8, (h0 + h1) * 0.5), Vector3(B * 0.76, 1.6, h1 - h0), c_side)
	var panels := 6
	for i in panels:
		var a := lerpf(h0, h1, float(i) / panels)
		var b := lerpf(h0, h1, float(i + 1) / panels)
		_box(Vector3(0, y + 1.75, (a + b) * 0.5), Vector3(B * 0.78, 0.35, b - a - 0.2), Color(0.55, 0.32, 0.12))
	# two deck cranes
	for zc: float in [h0 + 18.0, h0 + 42.0]:
		_cyl(Vector3(-B * 0.42, y, zc), Vector3(-B * 0.42, y + 7.0, zc), 0.8, 0.7, c_funnel)
		_box(Vector3(-B * 0.42, y + 7.5, zc), Vector3(1.8, 1.6, 2.4), c_funnel)
		_cyl(Vector3(-B * 0.42, y + 7.6, zc), Vector3(-B * 0.2, y + 14.0, zc - 14.0), 0.3, 0.2, c_funnel, 8)
	# accommodation aft with bridge
	var za := aft - 11.0
	_house(Vector3(0, y + 4.0, za), Vector3(B * 0.9, 8.0, 12.0), 3)
	_bridge(za - 3.0, y + 8.0, B * 1.0, 5.5)
	_funnel(za + 4.5, y + 8.0, 2.2, 5.0)
	# fo'c'sle and foremast
	var zf := -0.5 * L + 5.0
	_box(Vector3(0, _deck_at(zf) + 1.2, zf), Vector3(B * 0.7, 2.4, 9.0), c_side)
	_cyl(Vector3(0, _deck_at(zf) + 2.4, zf + 3.0), Vector3(0, _deck_at(zf) + 10.0, zf + 3.0), 0.25, 0.15, c_house)
	_rails(h0, aft - 2.0, y, B * 0.48)


func _kit_feeder() -> void:
	var y := _deck_at(0.0)
	var aft := 0.5 * L
	var za := aft - 20.0
	# accommodation block: tall and narrow, bridge on top for view over the stacks
	_house(Vector3(0, y + 8.0, za), Vector3(B * 0.7, 16.0, 12.0), 6)
	_bridge(za - 3.0, y + 16.0, B * 1.02, 6.5, 3.0)
	_funnel(za + 10.0, y + 1.0, 4.5, 17.0)
	# container bays fore and aft of the house: 20 ft (6.1 m) slots, 9 rows, tiered by bay
	var cont := [Color(0.75, 0.15, 0.12), Color(0.10, 0.35, 0.65), Color(0.15, 0.50, 0.30), Color(0.85, 0.75, 0.15), Color(0.85, 0.85, 0.85), Color(0.45, 0.30, 0.20), Color(0.55, 0.12, 0.45), Color(0.95, 0.45, 0.10)]
	var rows := 9
	var row_w := 2.44
	var z := -0.5 * L + 16.0
	var bay := 0
	while z < za - 12.0:
		var width := minf(rows, int((2.0 * _beam_at(z) - 1.0) / row_w))
		var tiers := 3 + int(clampf((z + 0.5 * L) / (0.25 * L), 0.0, 2.0))
		# hatch cover under each bay
		_box(Vector3(0, y + 0.4, z + 6.1), Vector3(width * row_w + 0.4, 0.8, 12.6), c_side)
		for rr in width:
			var x := (rr - (width - 1) * 0.5) * row_w
			var stack := tiers - (1 if rr == 0 or rr == width - 1 else 0) - rng.randi_range(0, 1)
			for tt in stack:
				var col: Color = cont[rng.randi() % cont.size()]
				col = col.darkened(rng.randf_range(0.0, 0.2))
				_box(Vector3(x, y + 0.8 + 2.59 * (tt + 0.5), z + 6.1), Vector3(row_w - 0.06, 2.53, 12.1), col)
		# lashing bridge
		_box(Vector3(0, y + 2.5, z + 12.4), Vector3(width * row_w + 0.6, 0.3, 0.6), c_funnel)
		z += 13.0
		bay += 1
	# fo'c'sle with breakwater and mast
	var zf := -0.5 * L + 6.0
	_box(Vector3(0, _deck_at(zf) + 1.5, zf), Vector3(B * 0.75, 3.0, 10.0), c_side)
	_box(Vector3(0, _deck_at(zf) + 3.5, zf + 5.5), Vector3(B * 0.8, 3.0, 0.4), c_side)
	_cyl(Vector3(0, _deck_at(zf) + 3.0, zf), Vector3(0, _deck_at(zf) + 14.0, zf), 0.3, 0.2, c_funnel)
	_rails(za + 6.0, aft - 1.0, y, B * 0.48)
