extends SceneTree
## Renders a GLB ship model from several angles. Args after --: <id> <out_dir> [sea 0/1]
var cam: Camera3D
var root3d: Node3D
var sea: MeshInstance3D
var mat: ShaderMaterial
var model: Node3D
var views: Array = []
var vi := 0
var frame := 0
var out_dir := "/tmp"
var id := "tug"
var L := 32.0

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: id = a[0]
	if a.size() > 1: out_dir = a[1]
	var use_sea := a.size() < 3 or a[2] != "0"
	root3d = Node3D.new()
	root.add_child(root3d)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.22, 0.42, 0.72)
	sm.sky_horizon_color = Color(0.72, 0.80, 0.86)
	sm.ground_horizon_color = Color(0.45, 0.5, 0.52)
	sm.ground_bottom_color = Color(0.3, 0.32, 0.33)
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_ACES
	e.tonemap_exposure = 0.85
	e.ssao_enabled = true
	env.environment = e
	root3d.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, -30, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 200.0
	root3d.add_child(sun)
	var specs: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://ships/specs.json"))
	L = float(specs[id].length_m)
	if use_sea:
		sea = MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(2000, 2000)
		pm.subdivide_width = 300
		pm.subdivide_depth = 300
		sea.mesh = pm
		mat = ShaderMaterial.new()
		mat.shader = load("res://sea/ocean_simple.gdshader")
		mat.set_shader_parameter("wave_a", Waves.shader_a(0.5))
		mat.set_shader_parameter("wave_b", Waves.shader_b())
		mat.set_shader_parameter("depth_m", 600.0)
		sea.material_override = mat
		sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root3d.add_child(sea)
	else:
		var g := MeshInstance3D.new()
		var pm2 := PlaneMesh.new()
		pm2.size = Vector2(400, 400)
		g.mesh = pm2
		var gm := StandardMaterial3D.new()
		gm.albedo_color = Color(0.5, 0.5, 0.48)
		g.material_override = gm
		g.position.y = -6.5
		root3d.add_child(g)
	model = (load("res://ships/models/%s.glb" % id) as PackedScene).instantiate()
	if a.size() > 3:
		for h in a[3].split(","):
			var n := model.find_child(h, true, false)
			if n: n.visible = false
	root3d.add_child(model)
	cam = Camera3D.new()
	cam.far = 5000.0
	cam.fov = 50.0
	root3d.add_child(cam)
	cam.current = true
	# name, eye (x right, y up, z = metres aft is +), target
	views = [
		["bow_quarter", Vector3(0.75, 0.32, -0.95), Vector3(0, 0.05, -0.05)],
		["stern_quarter", Vector3(-0.8, 0.3, 0.9), Vector3(0, 0.05, 0.05)],
		["side", Vector3(1.35, 0.08, 0.0), Vector3(0, 0.05, 0)],
		["high", Vector3(0.6, 0.85, -0.6), Vector3(0, 0, 0)],
		["close_bridge", Vector3(0.35, 0.28, -0.42), Vector3(0, 0.17, -0.05)],
		["close_aft", Vector3(-0.32, 0.22, 0.62), Vector3(0, 0.05, 0.2)],
		["name", Vector3(0.45, 0.04, -0.33), Vector3(0, 0.04, -0.33)],
	]
	if not use_sea:
		views.append(["underwater", Vector3(-0.9, -0.12, 0.6), Vector3(0, -0.08, 0.1)])

func _process(dt: float) -> bool:
	if mat:
		mat.set_shader_parameter("wave_time", frame * 0.033 + 3.0)
	if vi >= views.size():
		return true
	var v: Array = views[vi]
	cam.look_at_from_position(v[1] * L, v[2] * L)
	frame += 1
	if frame % 6 == 5:
		var img := root.get_viewport().get_texture().get_image()
		img.save_png("%s/%s_%s.png" % [out_dir, id, v[0]])
		vi += 1
	return false
