class_name Waterline
extends Node3D
## Where the sea meets the ships: feeds the ocean shader each hull's waterline plan (sliced
## from the model's own mesh, so every GLB works without hand data), lays the wake ribbon
## (propeller wash plus Kelvin V) on the waves, and throws bow spray at speed.
##
## Use: add as a child of the scene, call attach(ship_node, sim) after each spawn and
## update(sim, abs_pos, sea_mat) every frame. Quality: 0 low, 1 medium, 2 high.

const PROFILE_BINS := 64
const MAX_HULLS := 4
const MAX_POINTS := 160
const ACROSS := 9                    # vertices across the wake ribbon
const WAKE_AGE := [40.0, 80.0, 120.0]

@export_range(0, 2) var quality := 1:
	set(v):
		quality = clampi(v, 0, 2)
		_apply_quality()

var hull_bow := -10.0                # model z of the stem (negative: -Z is forward)
var hull_stern := 10.0
var hull_half_beam := 3.0
var stern_half_beam := 3.0
var bow_half_beam := 1.0
var profile := PackedFloat32Array()        # half-beam at the waterline / hull_half_beam
var mask_profile := PackedFloat32Array()   # half-beam a little below it, where water is hidden

var _profile_img: Image
var _profile_tex: ImageTexture
var _ship: Node3D
var _wake: MeshInstance3D
var _wake_mat: ShaderMaterial
var _anchor := Vector2.ZERO          # absolute position the wake mesh is built around
var _pts: Array[Dictionary] = []
var _odo := 0.0
var _last_abs := Vector2(INF, INF)
var _clock := 0.0
var _spray: Array[GPUParticles3D] = []
var _spray_mat: Array[ParticleProcessMaterial] = []


func _ready() -> void:
	_profile_img = Image.create(PROFILE_BINS, MAX_HULLS, false, Image.FORMAT_RGH)
	_profile_tex = ImageTexture.create_from_image(_profile_img)
	_wake = MeshInstance3D.new()
	_wake.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_wake_mat = ShaderMaterial.new()
	_wake_mat.shader = load("res://sea/wake.gdshader")
	_wake.material_override = _wake_mat
	_wake.extra_cull_margin = 50.0
	add_child(_wake)
	for side in [-1.0, 1.0]:
		var p := GPUParticles3D.new()
		p.amount = 128
		p.lifetime = 1.1
		p.local_coords = false
		p.fixed_fps = 30
		p.visibility_aabb = AABB(Vector3(-60, -20, -60), Vector3(120, 60, 120))
		var m := ParticleProcessMaterial.new()
		m.spread = 22.0
		m.gravity = Vector3(0, -9.8, 0)
		m.damping_min = 0.6
		m.damping_max = 1.2
		m.scale_min = 0.5
		m.scale_max = 1.3
		var ramp := Gradient.new()
		ramp.set_color(0, Color(1, 1, 1, 0.75))
		ramp.set_color(1, Color(1, 1, 1, 0.0))
		var rt := GradientTexture1D.new()
		rt.gradient = ramp
		m.color_ramp = rt
		var sc := Curve.new()
		sc.add_point(Vector2(0, 0.4))
		sc.add_point(Vector2(1, 1.6))
		var st := CurveTexture.new()
		st.curve = sc
		m.scale_curve = st
		p.process_material = m
		var q := QuadMesh.new()
		q.size = Vector2.ONE
		var dm := StandardMaterial3D.new()
		dm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		dm.vertex_color_use_as_albedo = true
		dm.albedo_color = Color(1.0, 1.0, 1.0)
		dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 1))
		g.set_color(1, Color(1, 1, 1, 0))
		var gt := GradientTexture2D.new()
		gt.gradient = g
		gt.fill = GradientTexture2D.FILL_RADIAL
		gt.fill_from = Vector2(0.5, 0.5)
		gt.fill_to = Vector2(1.0, 0.5)
		gt.width = 32
		gt.height = 32
		dm.albedo_texture = gt
		q.material = dm
		p.draw_pass_1 = q
		p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		p.emitting = false
		add_child(p)
		_spray.append(p)
		_spray_mat.append(m)
	_apply_quality()


## A ship of a new hull: slice its waterline plan from the model and start a fresh wake.
func attach(ship: Node3D, sim: VesselSim) -> void:
	_ship = ship
	_slice_profile(ship, sim)
	for i in PROFILE_BINS:
		_profile_img.set_pixel(i, 0, Color(profile[i], mask_profile[i], 0))
	_profile_tex.update(_profile_img)
	_pts.clear()
	_last_abs = Vector2(INF, INF)
	_wake.mesh = null


func update(sim: VesselSim, abs_pos: Vector2, sea_mat: ShaderMaterial, delta: float) -> void:
	if _ship == null:
		return
	_clock += delta
	var t := _ship.transform
	var h := sim.heading
	var spd := maxf(sim.u, 0.0)
	var wash := 0.0
	for q in sim.propulsors:
		if q.kind != VesselSim.Kind.TUNNEL:
			wash = maxf(wash, absf(q.level))
	sea_mat.set_shader_parameter("hull_count", 1)
	sea_mat.set_shader_parameter("hull_pose", [Vector4(t.origin.x, t.origin.z, cos(h), sin(h)), Vector4(), Vector4(), Vector4()])
	sea_mat.set_shader_parameter("hull_dims", [Vector4(hull_bow, hull_stern, spd, hull_half_beam), Vector4(), Vector4(), Vector4()])
	sea_mat.set_shader_parameter("hull_motion", [Vector4(sim.heave_rate, wash, 0, 0), Vector4(), Vector4(), Vector4()])
	sea_mat.set_shader_parameter("hull_profile", _profile_tex)
	sea_mat.set_shader_parameter("fx_quality", quality)
	_update_wake(sim, abs_pos, sea_mat, spd, wash)
	_update_spray(sim, spd)


# ------------------------------------------------------------- hull plan

## Half-beam along the hull where the model's surfaces cross the waterline, binned along the keel.
## A second, deeper slice is the mask that hides water inside the hull: when the hull lifts
## (heave, planing) the sea meets a narrower part of a V hull, and hiding water out to the
## design waterline would open a gap into the hull.
func _slice_profile(ship: Node3D, sim: VesselSim) -> void:
	var mask_y := -clampf(sim.draft * 0.35, 0.05, 1.5)
	var wl := _slice_at(ship, sim, 0.0, Vector2.ZERO)
	profile = wl[0]
	hull_bow = wl[1].x
	hull_stern = wl[1].y
	var ms := _slice_at(ship, sim, mask_y, wl[1])
	mask_profile = ms[0]
	# twin hulls: open water runs between them, so hide none (each demihull's own closed mesh
	# covers the water inside it)
	if ms[2]:
		mask_profile.fill(0.0)
	hull_half_beam = 0.0
	for i in PROFILE_BINS:
		hull_half_beam = maxf(hull_half_beam, profile[i])
	hull_half_beam = maxf(hull_half_beam, 0.1)
	stern_half_beam = profile[PROFILE_BINS - 3]
	bow_half_beam = profile[int(PROFILE_BINS * 0.12)]
	for i in PROFILE_BINS:
		profile[i] /= hull_half_beam
		mask_profile[i] = minf(mask_profile[i] / hull_half_beam, profile[i])


## Half-beam bins of the hull cut at model height y. span (bow z, stern z) fixes the binning;
## zero means use the slice's own extent. Returns [bins, Vector2(bow z, stern z)].
func _slice_at(ship: Node3D, sim: VesselSim, cut_y: float, span_in: Vector2) -> Array:
	var segs := PackedVector4Array()
	var zlo := INF
	var zhi := -INF
	for mi: MeshInstance3D in _mesh_instances(ship):
		if mi.mesh == null:
			continue
		var xf := Transform3D()
		var n: Node = mi
		while n != ship and n is Node3D:
			xf = (n as Node3D).transform * xf
			n = n.get_parent()
		var box := xf * mi.mesh.get_aabb()
		if box.position.y > cut_y + 0.05 or box.end.y < cut_y - 0.05:
			continue
		for s in mi.mesh.get_surface_count():
			var arr := mi.mesh.surface_get_arrays(s)
			var v: PackedVector3Array = xf * (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array)
			var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			var ntri := (idx.size() if idx.size() > 0 else v.size()) / 3
			for k in ntri:
				var a := v[idx[k * 3]] if idx.size() > 0 else v[k * 3]
				var b := v[idx[k * 3 + 1]] if idx.size() > 0 else v[k * 3 + 1]
				var c := v[idx[k * 3 + 2]] if idx.size() > 0 else v[k * 3 + 2]
				for y: float in [cut_y]:
					var hits: Array[Vector2] = []
					for e in [[a, b], [b, c], [c, a]]:
						var p: Vector3 = e[0]
						var q: Vector3 = e[1]
						if (p.y - y) * (q.y - y) < 0.0:
							var f := (y - p.y) / (q.y - p.y)
							hits.append(Vector2(lerpf(p.x, q.x, f), lerpf(p.z, q.z, f)))
					if hits.size() == 2:
						segs.append(Vector4(hits[0].x, hits[0].y, hits[1].x, hits[1].y))
						zlo = minf(zlo, minf(hits[0].y, hits[1].y))
						zhi = maxf(zhi, maxf(hits[0].y, hits[1].y))
	var bins := PackedFloat32Array()
	bins.resize(PROFILE_BINS)
	bins.fill(0.0)
	var inner := PackedFloat32Array()   # innermost crossing per bin: well off the centreline on a catamaran
	inner.resize(PROFILE_BINS)
	inner.fill(INF)
	if span_in != Vector2.ZERO:
		zlo = span_in.x
		zhi = span_in.y
	if segs.is_empty():
		if span_in == Vector2.ZERO:
			# No mesh at the waterline: fall back to the spec's length and beam.
			zlo = -sim.length * 0.5
			zhi = sim.length * 0.5
			for i in PROFILE_BINS:
				var u := (i + 0.5) / PROFILE_BINS
				bins[i] = sim.beam * 0.5 * sqrt(clampf(u * 3.0, 0.0, 1.0))
	else:
		var span := zhi - zlo
		for sg in segs:
			var steps := maxi(1, int(absf(sg.w - sg.y) / span * PROFILE_BINS * 2.0) + 1)
			for j in steps + 1:
				var f := float(j) / steps
				var x := absf(lerpf(sg.x, sg.z, f))
				var bi := clampi(int((lerpf(sg.y, sg.w, f) - zlo) / span * PROFILE_BINS), 0, PROFILE_BINS - 1)
				bins[bi] = maxf(bins[bi], x)
				inner[bi] = minf(inner[bi], x)
		# fill bins no segment landed in
		for i in range(1, PROFILE_BINS - 1):
			if bins[i] == 0.0:
				bins[i] = 0.5 * (bins[i - 1] + bins[i + 1])
	var split := 0
	var filled := 0
	for i in PROFILE_BINS:
		if inner[i] < INF:
			filled += 1
			if inner[i] > 0.3 and inner[i] < bins[i] * 0.75:
				split += 1
	return [bins, Vector2(zlo, zhi), filled > 0 and split > filled * 0.4]


func _mesh_instances(n: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if n is MeshInstance3D:
		out.append(n)
	for c in n.get_children():
		out.append_array(_mesh_instances(c))
	return out


# ------------------------------------------------------------- wake

func _update_wake(sim: VesselSim, abs_pos: Vector2, sea_mat: ShaderMaterial, spd: float, wash: float) -> void:
	var jump := abs_pos.distance_to(_last_abs)
	if jump > maxf(60.0, spd * 2.0):          # spawn or time compression: start over
		_pts.clear()
		jump = 0.0
	_odo += jump
	_last_abs = abs_pos
	var fwd := sim.forward()
	var stern := abs_pos - fwd * hull_stern
	var spacing := clampf((hull_stern - hull_bow) * 0.06, 0.8, 6.0)
	var max_age: float = WAKE_AGE[quality]
	var add := _pts.is_empty() or _odo - float(_pts[-1].odo) >= spacing
	if add and (spd > 0.3 or wash > 0.15):
		_pts.append({"p": stern, "perp": Vector2(cos(sim.heading), sin(sim.heading)), "t": _clock, "odo": _odo,
			"spd": maxf(spd, wash * 2.0)})
		while _pts.size() > MAX_POINTS or (_pts.size() > 0 and _clock - float(_pts[0].t) > max_age):
			_pts.pop_front()
		_build_wake_mesh(abs_pos)
	_wake.position = Vector3(_anchor.x - abs_pos.x, 0.0, -(_anchor.y - abs_pos.y))
	for k in ["wave_a", "wave_b", "wave_time", "steep", "wave_shift"]:
		_wake_mat.set_shader_parameter(k, sea_mat.get_shader_parameter(k))
	_wake_mat.set_shader_parameter("now", _clock)
	_wake_mat.set_shader_parameter("odometer", _odo)
	_wake_mat.set_shader_parameter("tail_odometer", float(_pts[0].odo) if not _pts.is_empty() else _odo)
	_wake_mat.set_shader_parameter("stern_half_beam", maxf(stern_half_beam, hull_half_beam * 0.6))
	_wake_mat.set_shader_parameter("hull_length", hull_stern - hull_bow)
	_wake_mat.set_shader_parameter("max_age", max_age)
	_wake_mat.set_shader_parameter("fx_quality", quality)


func _build_wake_mesh(abs_pos: Vector2) -> void:
	var n := _pts.size()
	if n < 2:
		_wake.mesh = null
		return
	_anchor = abs_pos
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()
	var idx := PackedInt32Array()
	verts.resize(n * ACROSS)
	norms.resize(n * ACROSS)
	uvs.resize(n * ACROSS)
	uv2s.resize(n * ACROSS)
	for i in n:
		var pt: Dictionary = _pts[i]
		var p: Vector2 = pt.p - _anchor
		var perp: Vector2 = pt.perp
		for j in ACROSS:
			var k := i * ACROSS + j
			var s := -1.0 + 2.0 * j / (ACROSS - 1)
			verts[k] = Vector3(p.x, 0.0, -p.y)
			norms[k] = Vector3(perp.x, 0.0, -perp.y)
			uvs[k] = Vector2(s, pt.t)
			uv2s[k] = Vector2(pt.odo, pt.spd)
	for i in n - 1:
		for j in ACROSS - 1:
			var a := i * ACROSS + j
			var b := a + ACROSS
			idx.append_array([a, b, a + 1, a + 1, b, b + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_TEX_UV2] = uv2s
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-2000, -30, -2000), Vector3(4000, 60, 4000))
	_wake.mesh = m


# ------------------------------------------------------------- spray

func _update_spray(sim: VesselSim, spd: float) -> void:
	var len := hull_stern - hull_bow
	var k := clampf((spd - 5.0) / 8.0, 0.0, 1.0)
	var pitch_hit := clampf(-sim.heave_rate * 0.4 - 0.25, 0.0, 0.5)
	var on := quality >= 2 and (k > 0.02 or pitch_hit > 0.02)
	var size_k := clampf(hull_half_beam / 3.0, 0.4, 3.0)
	for i in 2:
		var side := -1.0 if i == 0 else 1.0
		var p := _spray[i]
		p.emitting = on
		if not on:
			continue
		p.amount_ratio = clampf(k + pitch_hit, 0.0, 1.0)
		var z := hull_bow + len * 0.04
		var off := Vector3(side * maxf(bow_half_beam, 0.3) * 0.8, 0.1, z)
		p.transform = _ship.transform * Transform3D(Basis(), off)
		# velocity in the ship's frame: out and up off the bow, plus the sea streaming aft
		var up := 1.5 + 2.5 * (k + pitch_hit)
		var v := Vector3(side * (1.0 + 2.0 * k), up, spd * 0.9)
		var m := _spray_mat[i]
		m.direction = v.normalized()
		m.initial_velocity_min = v.length() * 0.75
		m.initial_velocity_max = v.length() * 1.15
		m.scale_min = 0.15 * size_k
		m.scale_max = 0.45 * size_k


func _apply_quality() -> void:
	if _spray.is_empty():
		return
	for p in _spray:
		if quality < 2:
			p.emitting = false


# ------------------------------------------------------------- sea mesh

## A sea mesh centred on the ship (which stays at the scene origin): rings spaced
## geometrically, so ~1 m cells at the hull grow to ~100 m at the horizon. Far fewer
## vertices than the old uniform 300 x 300 grid and much finer where the water meets the hull.
static func sea_mesh(outer_radius := 4000.0, segments := 192, inner := 1.0, ratio := 1.045) -> ArrayMesh:
	var radii := PackedFloat32Array([0.0])
	var r := inner
	while r < outer_radius:
		radii.append(r)
		r *= ratio
	radii.append(outer_radius)
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var idx := PackedInt32Array()
	verts.append(Vector3.ZERO)
	norms.append(Vector3.UP)
	for ri in range(1, radii.size()):
		for s in segments:
			var a := TAU * s / segments + (0.5 * TAU / segments if ri % 2 == 0 else 0.0)
			verts.append(Vector3(cos(a) * radii[ri], 0.0, sin(a) * radii[ri]))
			norms.append(Vector3.UP)
	for s in segments:
		idx.append_array([0, 1 + s, 1 + (s + 1) % segments])
	for ri in range(1, radii.size() - 1):
		var base := 1 + (ri - 1) * segments
		var nxt := base + segments
		for s in segments:
			var s1 := (s + 1) % segments
			idx.append_array([base + s, nxt + s, base + s1, base + s1, nxt + s, nxt + s1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.custom_aabb = AABB(Vector3(-outer_radius, -30, -outer_radius), Vector3(outer_radius * 2, 60, outer_radius * 2))
	return m
