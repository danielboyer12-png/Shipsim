extends Node3D
## Drivable sea trial: one ship on the recovered Gerstner sea, over real seabed and coast
## from the bundled world data. Floating origin keeps Godot's 32-bit positions precise.
##
## Touch: see game/touch_controls.gd (wheel, throttle, bow thruster, azimuth dials).
## Keys: W/S telegraph, A/D rudder, Q/E bow thruster, Z autopilot hold, 1-6 change ship,
## T cycle time compression (1x, 10x, 100x, 1000x; the sea and ship motion stay at 1x),
## C change camera, F cycle water effects quality (low, medium, high), K cycle weather
## (clear, overcast, storm), L cycle time of day.

const SHIP_IDS := ["rib", "pilot", "tug", "ferry", "coaster", "feeder"]
const M_PER_DEG_LAT := 110540.0
const TERRAIN_CELLS := 128
const TERRAIN_SPAN := 24000.0
const REBASE_M := 4000.0
## Eye position on each bridge: (metres forward of midships, metres above the waterline).
const BRIDGE_EYE := {"rib": Vector2(-0.2, 2.0), "pilot": Vector2(2.0, 3.3), "tug": Vector2(4.6, 6.6),
	"ferry": Vector2(40.0, 19.85), "coaster": Vector2(-27.6, 11.95), "feeder": Vector2(-55.6, 21.7),
	"sportfish": Vector2(1.4, 4.7), "sailyacht": Vector2(-3.5, 2.7), "watertaxi": Vector2(4.75, 2.35),
	"trawler": Vector2(6.5, 5.2), "ctv": Vector2(5.6, 6.15), "fireboat": Vector2(7.1, 6.05),
	"superyacht": Vector2(11.0, 7.65), "osv": Vector2(26.1, 12.5), "tanker": Vector2(-65.7, 22.45),
	"bulker": Vector2(-71.7, 21.95), "cruise": Vector2(92.0, 27.5), "ulcv": Vector2(68.6, 53.6)}

@export var ship_id := "tug"
@export var start_lon := -76.80   # Kingston Harbour, Jamaica
@export var start_lat := 17.96
@export var start_heading_deg := 270.0
@export var sea_state := 0.7

var specs: Dictionary
var world := WorldData.new()
var sim: VesselSim
var ship_node: Node3D
var origin_ll := Vector2.ZERO        # lon/lat of the floating origin
var sea: MeshInstance3D
var sea_mat: ShaderMaterial
var terrain: MeshInstance3D
var terrain_center := Vector2(INF, INF)
var depth_tex: ImageTexture
var cam: Camera3D
var cam_mode := 0            # 0 orbit (drag to swing round, pinch to zoom), 1 bridge (drag to look round)
var cam_yaw := 0.3           # orbit angle round the ship from astern, rad, + = toward starboard
var cam_pitch := 0.24        # orbit height angle, rad
var cam_dist := 40.0
var fp_yaw := 0.0            # bridge look-round
var fp_pitch := 0.0
var cam_fov := 70.0
var screen := "menu"         # menu, map, select, play (see game/app_ui.gd)
var ui: AppUI
var _pts := {}               # touch index -> position, for camera drags and pinch
var _idle := 0.0             # seconds since the last camera drag (the menus turn slowly when idle)
var telegraph := 0.0
var rudder_deg := 0.0
var thruster := 0.0
var pod_dir: Array = []       # per azimuth pod: direction it pushes the ship (deg, 0 ahead)
var pod_power: Array = []     # per azimuth pod: lever -1..1 (minus = pushes the opposite way)
var touch: TouchControls
var audio: ShipAudio
## One glass material per ship. Seen from outside it is dark, reflective and nearly opaque, so every
## window reads as a window (much of the glass sits on solid superstructure walls); from the bridge
## it turns clear so the view out is open.
var glass_mat := StandardMaterial3D.new()
var time_scale_i := 0
var hud: Label
var waterline: Waterline
var water_colour := WaterColour.new()
var colour_tex: ImageTexture
var sun: DirectionalLight3D
var env_res: Environment
var weather := 0          # 0 clear, 1 overcast, 2 storm
var sun_elev_deg := 40.0
var cloud_now := 0.0
var storm_now := 0.0
const TIME_SCALES := [1, 10, 100, 1000]


func _ready() -> void:
	specs = JSON.parse_string(FileAccess.get_file_as_string("res://ships/specs.json"))
	world.open("res://world/world_1m.swld", "res://world/coast_15s.swld")
	water_colour.open()
	origin_ll = Vector2(start_lon, start_lat)
	_environment()
	_sea()
	waterline = Waterline.new()
	add_child(waterline)
	terrain = MeshInstance3D.new()
	add_child(terrain)
	cam = Camera3D.new()
	cam.far = 30000.0
	cam.near = 0.25   # more depth precision on phones: hull names and deck fittings stay put, no flicker
	add_child(cam)
	cam.current = true
	hud = Label.new()
	hud.position = Vector2(16, 12)
	hud.add_theme_font_size_override("font_size", 20)
	hud.add_theme_color_override("font_color", Color.WHITE)
	hud.add_theme_color_override("font_outline_color", Color.BLACK)
	hud.add_theme_constant_override("outline_size", 6)
	var layer := CanvasLayer.new()
	layer.add_child(hud)
	touch = TouchControls.new()
	touch.trial = self
	touch.camera_pressed.connect(func(): cam_mode = (cam_mode + 1) % 2; fp_yaw = 0.0; fp_pitch = 0.0; cam_fov = 70.0)
	touch.ship_pressed.connect(func(): set_screen("select"))
	touch.menu_pressed.connect(func(): set_screen("menu"))
	touch.time_pressed.connect(func(): time_scale_i = (time_scale_i + 1) % TIME_SCALES.size())
	layer.add_child(touch)
	audio = ShipAudio.new()
	audio.trial = self
	add_child(audio)
	ui = AppUI.new()
	ui.trial = self
	layer.add_child(ui)
	add_child(layer)
	spawn(ship_id)
	set_screen(screen)


## Switch between the front-end screens and sailing.
func set_screen(s: String) -> void:
	screen = s
	var play := s == "play"
	touch.visible = play
	hud.visible = play
	ui.show_screen(s)
	if play:
		cam_mode = 0
		cam_yaw = 0.3
		cam_pitch = 0.24
		cam_dist = _default_dist()
	else:
		telegraph = 0.0
		rudder_deg = 0.0
		thruster = 0.0
		for i in pod_power.size():
			pod_power[i] = 0.0
			pod_dir[i] = 0.0
		time_scale_i = 0
		sim.autopilot = false
		cam_mode = 0
		touch.build()
		showcase_camera()


## Camera for the menu and ship select: a three-quarter view that turns slowly.
func showcase_camera() -> void:
	cam_yaw = 2.3 if screen == "menu" else 2.0
	cam_pitch = 0.12 if screen == "menu" else 0.16
	cam_dist = _default_dist() * (1.25 if screen == "menu" else 1.0)
	cam_fov = 60.0


func _default_dist() -> float:
	return sim.length * 1.15 + 10.0


## Move the voyage to a new place on Earth (from the location map).
func relocate(lon: float, lat: float) -> void:
	origin_ll = Vector2(lon, lat)
	sim.pos = Vector2.ZERO
	terrain_center = Vector2(INF, INF)
	spawn(ship_id)
	sim.heading = _open_water_heading(sim.pos, sim.nav_draft + 2.0)


## Heading with the longest clear run of water (up to 3 km), so a new voyage starts pointing
## down the harbour, not at the quay.
func _open_water_heading(at: Vector2, need: float) -> float:
	var best := 0.0
	var best_run := -1.0
	for k in 24:
		var h := TAU * k / 24.0
		var d := Vector2(sin(h), cos(h))
		var run := 0.0
		while run < 3000.0 and depth_at_local(at.x + d.x * (run + 100.0), at.y + d.y * (run + 100.0)) >= need:
			run += 100.0
		if run > best_run:
			best_run = run
			best = h
	return best


## Nearest water to a lon/lat within max_m metres (null when there is none, e.g. far inland).
func find_water_ll(ll: Vector2, max_m: float):
	var step := 300.0
	var m_lon := 111320.0 * maxf(cos(deg_to_rad(ll.y)), 0.05)
	for ring in int(max_m / step) + 1:
		var n := maxi(1, ring * 6)
		for k in n:
			var a := TAU * k / n
			var off := Vector2(cos(a), sin(a)) * ring * step
			var q := ll + Vector2(off.x / m_lon, off.y / M_PER_DEG_LAT)
			var smp := world.sample(q.x, q.y)
			if int(smp.z) >= WorldData.CLASS_SEA and smp.y - smp.x >= 3.0:
				return q
	return null


func _next_ship() -> void:
	var ids: Array = specs.keys()
	spawn(ids[(ids.find(ship_id) + 1) % ids.size()])


func spawn(id: String) -> void:
	ship_id = id
	var keep_pos := Vector2.ZERO
	var keep_heading := deg_to_rad(start_heading_deg)
	if sim:
		keep_pos = sim.pos
		keep_heading = sim.heading
	sim = VesselSim.new(id, specs)
	sim.pos = keep_pos
	sim.heading = keep_heading
	sim.sea_state = sea_state
	sim.wind = Vector2(-6.0, 2.0)
	sim.depth_fn = depth_at_local
	# start where there is the ship's draft plus a couple of metres under the keel: close to the
	# chosen spot (inside the harbour), not out where the water is deep
	var need := sim.nav_draft + 2.0
	if depth_at_local(sim.pos.x, sim.pos.y) < need:
		sim.pos = find_deep_water(sim.pos, need)
	if ship_node:
		ship_node.queue_free()
	ship_node = load_ship_model(id, specs)
	add_child(ship_node)
	_use_ship_glass(ship_node)
	if audio:
		audio.ship_changed()
	waterline.attach(ship_node, sim)
	telegraph = 0.0
	rudder_deg = 0.0
	thruster = 0.0
	pod_dir.clear()
	pod_power.clear()
	if touch:
		touch.build()
	_rebuild_terrain(true)
	if screen != "play":
		cam_dist = _default_dist()
	fp_yaw = 0.0
	fp_pitch = 0.0


func _use_ship_glass(n: Node) -> void:
	glass_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
	glass_mat.metallic = 0.6
	glass_mat.roughness = 0.06
	glass_mat.metallic_specular = 0.8
	for mi in n.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = mi.mesh
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i)
			if mat and mat.resource_name.begins_with("glass"):
				mi.set_surface_override_material(i, glass_mat)
	_glass_for_view()


func _glass_for_view() -> void:
	glass_mat.albedo_color = Color(0.05, 0.08, 0.1, 0.22) if cam_mode == 1 else Color(0.03, 0.06, 0.08, 0.94)


## Blender-built model (ships/models/<id>.glb) when there is one, else the procedural hull.
static func load_ship_model(id: String, all_specs: Dictionary) -> Node3D:
	var path := "res://ships/models/%s.glb" % id
	if ResourceLoader.exists(path):
		return (load(path) as PackedScene).instantiate()
	return HullBuilder.new().build(id, all_specs)


# ------------------------------------------------------------- geography

func ll_of_local(p: Vector2) -> Vector2:
	var m_per_deg_lon := 111320.0 * cos(deg_to_rad(origin_ll.y))
	return Vector2(origin_ll.x + p.x / m_per_deg_lon, origin_ll.y + p.y / M_PER_DEG_LAT)


func depth_at_local(east: float, north: float) -> float:
	var ll := ll_of_local(Vector2(east, north))
	var s := world.sample(ll.x, ll.y)
	if int(s.z) < WorldData.CLASS_SEA:
		return -maxf(s.x, 0.5)
	return s.y - s.x


## Nearest point (spiral search out to 15 km) with at least min_depth metres of water.
func find_deep_water(around: Vector2, min_depth: float) -> Vector2:
	var step := 150.0
	for ring in 100:
		var n := maxi(1, ring * 6)
		for k in n:
			var a := TAU * k / n
			var p := around + Vector2(cos(a), sin(a)) * ring * step
			if depth_at_local(p.x, p.y) >= min_depth:
				return p
	return around


func _rebase() -> void:
	# Floating origin: move the lon/lat origin to the ship and shift local coordinates.
	if sim.pos.length() < REBASE_M:
		return
	origin_ll = ll_of_local(sim.pos)
	terrain_center -= sim.pos
	sim.wave_offset += sim.pos
	sim.pos = Vector2.ZERO


func _rebuild_terrain(force := false) -> void:
	var c := sim.pos if sim else Vector2.ZERO
	if not force and terrain_center.distance_to(c) < TERRAIN_SPAN * 0.25:
		return
	terrain_center = c
	var n := TERRAIN_CELLS
	var step := TERRAIN_SPAN / n
	var heights := PackedFloat32Array()
	heights.resize((n + 1) * (n + 1))
	var img := Image.create(n + 1, n + 1, false, Image.FORMAT_RH)
	for j in n + 1:
		for i in n + 1:
			var p := c + Vector2((i - n * 0.5) * step, (n * 0.5 - j) * step)
			var ll := ll_of_local(p)
			var s := world.sample(ll.x, ll.y)
			var h := s.x if int(s.z) < WorldData.CLASS_SEA else s.x - s.y
			heights[j * (n + 1) + i] = h
			img.set_pixel(i, j, Color(clampf(-h, -50.0, 2000.0) / 2000.0, 0, 0))
	depth_tex = ImageTexture.create_from_image(img)
	sea_mat.set_shader_parameter("depth_tex", depth_tex)
	_rebuild_colour(c, step)
	sea_mat.set_shader_parameter("depth_origin", Vector2(c.x - TERRAIN_SPAN * 0.5, -c.y - TERRAIN_SPAN * 0.5))
	sea_mat.set_shader_parameter("depth_span", TERRAIN_SPAN)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# shared vertices + indices, so generate_normals() smooths the seabed and hills (no facets)
	for j in n + 1:
		for i in n + 1:
			var h := heights[j * (n + 1) + i]
			st.set_color(_ground_colour(h))
			st.add_vertex(Vector3((i - n * 0.5) * step, h, (j - n * 0.5) * step))
	for j in n:
		for i in n:
			var a := j * (n + 1) + i
			for k: int in [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]:
				st.add_index(k)
	st.generate_normals()
	var mesh := st.commit()
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.95
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mesh.surface_set_material(0, m)
	terrain.mesh = mesh


## Regional water colour for the same patch as the depth texture (a coarser grid is plenty:
## the satellite map is ~14 km per pixel).
func _rebuild_colour(c: Vector2, _step: float) -> void:
	if water_colour.img == null:
		sea_mat.set_shader_parameter("water_colour_on", false)
		return
	var n := 32
	var cimg := Image.create(n + 1, n + 1, false, Image.FORMAT_RGBA8)
	for j in n + 1:
		for i in n + 1:
			var p := c + Vector2((float(i) / n - 0.5) * TERRAIN_SPAN, (0.5 - float(j) / n) * TERRAIN_SPAN)
			var ll := ll_of_local(p)
			cimg.set_pixel(i, j, water_colour.sample(ll.x, ll.y))
	colour_tex = ImageTexture.create_from_image(cimg)
	sea_mat.set_shader_parameter("water_colour_tex", colour_tex)
	sea_mat.set_shader_parameter("water_colour_on", true)


func _ground_colour(h: float) -> Color:
	if h < -2.0:
		return Color(0.55, 0.52, 0.42).darkened(clampf(-h / 60.0, 0.0, 0.7))
	if h < 3.0:
		return Color(0.62, 0.58, 0.44)
	if h < 400.0:
		return Color(0.30, 0.45, 0.20).lerp(Color(0.25, 0.38, 0.18), h / 400.0)
	return Color(0.42, 0.40, 0.33).lerp(Color(0.6, 0.6, 0.58), clampf((h - 400.0) / 1500.0, 0.0, 1.0))


# ------------------------------------------------------------- scene

func _environment() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	env_res = e
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.22, 0.42, 0.72)
	sm.sky_horizon_color = Color(0.72, 0.80, 0.86)
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_ACES
	e.tonemap_exposure = 0.85
	e.fog_enabled = true
	e.fog_density = 0.00012
	e.fog_light_color = Color(0.72, 0.8, 0.86)
	env.environment = e
	add_child(env)
	sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, -30, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 800.0
	add_child(sun)


func _sea() -> void:
	sea = MeshInstance3D.new()
	sea.mesh = Waterline.sea_mesh()   # rings centred on the ship: fine at the hull, coarse far off
	sea_mat = ShaderMaterial.new()
	sea_mat.shader = load("res://sea/ocean_simple.gdshader")
	sea_mat.set_shader_parameter("wave_a", Waves.shader_a(sea_state))
	sea_mat.set_shader_parameter("wave_b", Waves.shader_b())
	sea.material_override = sea_mat
	sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sea)
	# far sea beyond the detailed patch
	# a ring with a hole where the detailed sea is: a full plane under the detailed sea poked up
	# through the wave troughs as flat, straight-edged patches
	var far := MeshInstance3D.new()
	far.mesh = _far_ring(3600.0, 30000.0, 64)
	far.position.y = -0.4
	far.material_override = sea_mat
	far.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(far)


## Android back button steps back through the screens.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		match screen:
			"play", "map": set_screen("menu")
			"select": set_screen("map")
			_: get_tree().quit()


static func _far_ring(r0: float, r1: float, seg: int) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_normal(Vector3.UP)
	for k in seg:
		var a0 := TAU * k / seg
		var a1 := TAU * (k + 1) / seg
		var p := [Vector3(cos(a0) * r0, 0, sin(a0) * r0), Vector3(cos(a0) * r1, 0, sin(a0) * r1),
			Vector3(cos(a1) * r1, 0, sin(a1) * r1), Vector3(cos(a1) * r0, 0, sin(a1) * r0)]
		for i in [0, 1, 2, 0, 2, 3]:
			st.add_vertex(p[i])
	return st.commit()


func _unhandled_input(event: InputEvent) -> void:
	_camera_input(event)
	if event is InputEventKey and not event.pressed and event.keycode == KEY_H:
		audio.set_horn(false)
	if event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_W: telegraph = minf(telegraph + 0.25, 1.0); _keys_to_pods()
			KEY_S: telegraph = maxf(telegraph - 0.25, -1.0); _keys_to_pods()
			KEY_A: rudder_deg = maxf(rudder_deg - 5.0, -35.0); _keys_to_pods()
			KEY_D: rudder_deg = minf(rudder_deg + 5.0, 35.0); _keys_to_pods()
			KEY_X: rudder_deg = 0.0; _keys_to_pods()
			KEY_Q: thruster = maxf(thruster - 0.5, -1.0)
			KEY_E: thruster = minf(thruster + 0.5, 1.0)
			KEY_Z:
				sim.autopilot = not sim.autopilot
				sim.autopilot_heading = sim.heading
			KEY_T: time_scale_i = (time_scale_i + 1) % TIME_SCALES.size()
			KEY_C: cam_mode = (cam_mode + 1) % 2
			KEY_F: waterline.quality = (waterline.quality + 1) % 3
			KEY_H: audio.set_horn(true)
			KEY_K: weather = (weather + 1) % 3
			KEY_L: sun_elev_deg = [40.0, 12.0, 3.0, 65.0][([40.0, 12.0, 3.0, 65.0].find(sun_elev_deg) + 1) % 4]
			KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6:
				spawn(SHIP_IDS[event.keycode - KEY_1])


func apply_controls() -> void:
	sim.set_telegraph(telegraph)
	if not sim.autopilot:
		sim.set_rudder_deg(rudder_deg)
	sim.set_bow_thruster(thruster)
	var n := 0
	for q in sim.propulsors:
		if q.kind == VesselSim.Kind.AZIMUTH:
			# the lever sets thrust; a lever below stop turns the push round to the opposite way
			var p: float = pod_power[n] if n < pod_power.size() and pod_power[n] != null else 0.0
			var d: float = pod_dir[n] if n < pod_dir.size() and pod_dir[n] != null else 0.0
			sim.set_azimuth(n, absf(p), d + (180.0 if p < 0.0 else 0.0))
			n += 1


## Keyboard on azimuth ships: W/S drive both pod levers, A/D swing both pods like a rudder.
func _keys_to_pods() -> void:
	for i in pod_power.size():
		pod_power[i] = telegraph
		pod_dir[i] = -rudder_deg


func _physics_process(delta: float) -> void:
	apply_controls()
	sim.step(delta)
	var extra := float(TIME_SCALES[time_scale_i] - 1) * delta
	if extra > 0.0:
		sim.fast_forward(extra)   # voyage moves on; waves and ship motion stay at 1x
	_rebase()
	_rebuild_terrain()
	for e in sim.events:
		print("event: ", e)


func _process(_delta: float) -> void:
	_idle += _delta
	if screen in ["menu", "select"] and _idle > 2.5:
		cam_yaw = wrapf(cam_yaw + _delta * (0.045 if screen == "menu" else 0.08), -PI, PI)
	sea_mat.set_shader_parameter("wave_time", sim.time)
	ship_node.transform = sim.transform_from(sim.pos)
	var shift := Vector3(-sim.pos.x, 0.0, sim.pos.y)
	terrain.position = Vector3(terrain_center.x, 0, -terrain_center.y) + shift
	var abs_pos := sim.pos + sim.wave_offset
	sea_mat.set_shader_parameter("wave_shift", Vector2(abs_pos.x, -abs_pos.y))
	sea_mat.set_shader_parameter("depth_shift", Vector2(sim.pos.x, -sim.pos.y))
	waterline.update(sim, abs_pos, sea_mat, _delta)
	_weather_and_light(_delta)
	_camera()
	touch.refresh()
	var ll := ll_of_local(sim.pos)
	hud.add_theme_font_size_override("font_size", int(get_viewport().get_visible_rect().size.y / 38.0))
	hud.text = "%s\n%.1f kn   HDG %03d°   rudder %+.0f°   depth %.1f m   keel %.1f m%s\n%.4f%s %.4f%s   time x%d%s%s" % [
		sim.display_name, sim.speed_knots(), int(rad_to_deg(sim.heading)), rad_to_deg(sim.rudder),
		sim.water_depth, sim.keel_clearance, "   AGROUND" if sim.aground else "",
		absf(ll.y), "N" if ll.y >= 0 else "S", absf(ll.x), "E" if ll.x >= 0 else "W", TIME_SCALES[time_scale_i],
		"   autopilot" if sim.autopilot else "", "   bow thruster %+d%%" % int(thruster * 100) if thruster != 0.0 else ""]


## Simple weather and sun for the sea trial (a real weather system can drive the same uniforms).
func _weather_and_light(delta: float) -> void:
	var cloud_t: float = [0.0, 0.85, 1.0][weather]
	var storm_t: float = [0.0, 0.0, 1.0][weather]
	var k := clampf(delta * 0.5, 0.0, 1.0)
	cloud_now = lerpf(cloud_now, cloud_t, k)
	storm_now = lerpf(storm_now, storm_t, k)
	var cloud := cloud_now
	var storm := storm_now
	sea_mat.set_shader_parameter("cloud_cover", cloud)
	sea_mat.set_shader_parameter("storm", storm)
	sun.rotation_degrees = Vector3(-sun_elev_deg, -30, 0)
	sun.light_energy = lerpf(1.0, 0.5, cloud) * lerpf(1.0, 0.8, storm) * clampf(sin(deg_to_rad(sun_elev_deg)) * 3.0, 0.15, 1.0)
	sun.light_color = Color(1.0, 0.78, 0.55).lerp(Color.WHITE, clampf((sun_elev_deg - 3.0) / 30.0, 0.0, 1.0))
	sea_mat.set_shader_parameter("sun_height", sin(deg_to_rad(sun_elev_deg)))
	var env := env_res
	if env and env.sky and env.sky.sky_material is ProceduralSkyMaterial:
		var sm := env.sky.sky_material as ProceduralSkyMaterial
		var grey := Color(0.55, 0.58, 0.6)
		sm.sky_top_color = Color(0.22, 0.42, 0.72).lerp(grey * 0.9, cloud).lerp(grey * 0.7, storm)
		sm.sky_horizon_color = Color(0.72, 0.80, 0.86).lerp(grey * 1.1, cloud).lerp(grey * 0.85, storm)
		sm.ground_horizon_color = sm.sky_horizon_color
		env.ambient_light_energy = lerpf(1.0, 1.3, cloud)   # overcast light comes from the whole sky


## One finger on open water swings the camera round (1805 style), two fingers pinch to zoom.
## Touches that start on a control never get here: the controls mark them handled.
func _camera_input(event: InputEvent) -> void:
	if screen == "map":
		return
	if event is InputEventScreenTouch:
		if event.pressed:
			_pts[event.index] = event.position
		else:
			_pts.erase(event.index)
		return
	if event is InputEventScreenDrag:
		if not _pts.has(event.index):
			return
		var prev: Vector2 = _pts[event.index]
		if _pts.size() >= 2:
			var other := Vector2.ZERO
			for k in _pts:
				if k != event.index:
					other = _pts[k]
			var before := prev.distance_to(other)
			var after: float = (event.position as Vector2).distance_to(other)
			if before > 1.0 and after > 1.0:
				_zoom(before / after)
		else:
			_orbit((event.position as Vector2) - prev)
		_pts[event.index] = event.position
		return
	if event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		_orbit(event.relative)
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(1.0 / 1.12)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(1.12)


func _orbit(rel: Vector2) -> void:
	_idle = 0.0
	if cam_mode == 1:
		fp_yaw = wrapf(fp_yaw - rel.x * 0.005, -PI, PI)
		fp_pitch = clampf(fp_pitch - rel.y * 0.004, -0.6, 0.6)
	else:
		cam_yaw = wrapf(cam_yaw - rel.x * 0.006, -PI, PI)
		cam_pitch = clampf(cam_pitch + rel.y * 0.004, 0.02, 1.45)


func _zoom(k: float) -> void:
	_idle = 0.0
	if cam_mode == 1:
		cam_fov = clampf(cam_fov * k, 25.0, 75.0)
	else:
		var L := sim.length
		cam_dist = clampf(cam_dist * k, L * 0.55 + 5.0, L * 6.0 + 400.0)


func _camera() -> void:
	var L := sim.length
	var fwd := Vector3(sin(sim.heading), 0, -cos(sim.heading))
	cam.fov = cam_fov
	_glass_for_view()
	if cam_mode == 1:
		var e: Vector2 = BRIDGE_EYE.get(sim.id, Vector2(0.0, 5.0))
		# eye rides the hull, so heave, pitch and roll move the view with the ship
		var t := ship_node.global_transform
		var bridge := t * Vector3(0.0, e.y, -e.x)
		var dir := Basis(Vector3.UP, fp_yaw) * Basis(Vector3.RIGHT, fp_pitch) * Vector3(0.0, -e.y * 0.6 / 200.0, -1.0)
		cam.look_at_from_position(bridge, bridge + t.basis * dir * 200.0, t.basis.y)
		return
	var target := Vector3(ship_node.global_position.x, L * 0.06 + 1.0, ship_node.global_position.z)
	var horiz := Basis(Vector3.UP, cam_yaw) * -fwd
	var p := target + horiz * cos(cam_pitch) * cam_dist + Vector3.UP * sin(cam_pitch) * cam_dist
	p.y = maxf(p.y, 2.0 + sea_state)
	cam.look_at_from_position(p, target)
