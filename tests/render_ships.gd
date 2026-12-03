extends SceneTree
## Builds each ship model, saves it as a scene, and renders a preview on the recovered sea.
var ids: Array = []
var specs: Dictionary
var stage := 0
var frame := 0
var cam: Camera3D
var current: Node3D
var sea: MeshInstance3D
var mat: ShaderMaterial
var root3d: Node3D
var t := 0.0
var views := ["hero", "side"]
var view_i := 0

func _initialize() -> void:
	specs = JSON.parse_string(FileAccess.get_file_as_string("res://ships/specs.json"))
	ids = specs.keys()
	DirAccess.make_dir_recursive_absolute("res://ships/models")
	DirAccess.make_dir_recursive_absolute("user://previews")
	root3d = Node3D.new()
	root.add_child(root3d)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.22, 0.42, 0.72)
	sm.sky_horizon_color = Color(0.72, 0.80, 0.86)
	sm.ground_horizon_color = Color(0.5, 0.6, 0.66)
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.fog_enabled = true
	e.fog_density = 0.00025
	e.fog_light_color = Color(0.72, 0.8, 0.86)
	env.environment = e
	root3d.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-38, -35, 0)
	sun.light_energy = 1.25
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 600.0
	root3d.add_child(sun)
	sea = MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(3000, 3000)
	pm.subdivide_width = 400
	pm.subdivide_depth = 400
	sea.mesh = pm
	mat = ShaderMaterial.new()
	mat.shader = load("res://sea/ocean_simple.gdshader")
	mat.set_shader_parameter("wave_a", Waves.shader_a(0.9))
	mat.set_shader_parameter("wave_b", Waves.shader_b())
	mat.set_shader_parameter("depth_m", 600.0)
	sea.material_override = mat
	root3d.add_child(sea)
	cam = Camera3D.new()
	cam.far = 6000.0
	root3d.add_child(cam)
	cam.current = true
	call_deferred("_next")

func _next() -> void:
	if current:
		current.queue_free()
		current = null
	if stage >= ids.size():
		quit()
		return
	var id: String = ids[stage]
	var hb := HullBuilder.new()
	current = hb.build(id, specs)
	var ps := PackedScene.new()
	ps.pack(current)
	ResourceSaver.save(ps, "res://ships/models/%s.scn" % id)
	root3d.add_child(current)
	current.position = Vector3(0, -0.1 * float(specs[id].draft_m), 0)
	frame = 0
	view_i = 0
	_place()

func _place() -> void:
	var L: float = specs[ids[stage]].length_m
	var d := L * 0.78 + 5.0
	if views[view_i] == "hero":
		cam.fov = 40.0
		cam.look_at_from_position(Vector3(d * 0.8, L * 0.16 + 2.0, -d * 0.6), Vector3(0, L * 0.04, -L * 0.04))
	else:
		cam.fov = 32.0
		cam.look_at_from_position(Vector3(d * 1.45, L * 0.06 + 1.5, 0.0), Vector3(0, L * 0.05, 0))

func _process(delta: float) -> bool:
	t += 1.0 / 30.0
	mat.set_shader_parameter("wave_time", t)
	frame += 1
	if frame == 12:
		var img := root.get_viewport().get_texture().get_image()
		var path := "user://previews/%s_%s.png" % [ids[stage], views[view_i]]
		img.save_png(path)
		print("saved ", ProjectSettings.globalize_path(path))
		view_i += 1
		frame = 0
		if view_i >= views.size():
			stage += 1
			_next()
		else:
			_place()
	return false
