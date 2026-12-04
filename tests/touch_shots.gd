extends SceneTree
## Screenshots of the touch controls on a few ships, with the controls set as if a player had
## moved them. Args after --: <out_dir> [id ...]
var trial: Node3D
var f := 0
var out := "/tmp"
var ids := ["coaster", "tug", "osv", "pilot"]
var i := 0
var phase := 0


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: out = a[0]
	if a.size() > 1: ids = a.slice(1)
	trial = load("res://game/sea_trial.gd").new()
	trial.ship_id = ids[0]
	root.add_child(trial)


func _setup(id: String) -> void:
	var t = trial
	match id:
		"tug", "fireboat":
			t.touch.link_pods = false
			t.touch.set_pod_dir(0, 315.0)
			t.touch.set_pod_dir(1, 45.0)
			t.touch.set_pod_power(0, 0.6)
			t.touch.set_pod_power(1, -0.35)
		"osv", "cruise":
			t.touch.link_pods = true
			t.touch.set_pod_dir(0, 90.0)
			t.touch.set_pod_power(0, 0.5)
			t.thruster = 0.7
			t.touch.thruster.value = 0.7
		_:
			t.telegraph = 0.5
			t.rudder_deg = 20.0
			t.thruster = -0.6 if t.touch.thruster else 0.0
			if t.touch.thruster:
				t.touch.thruster.value = -0.6


func _process(_d: float) -> bool:
	f += 1
	if f == 3:
		if i > 0:
			trial.spawn(ids[i])
		trial.cam_mode = 0
		_setup(ids[i])
	if f == 150:
		_shot("chase")
		trial.cam_mode = 1
	if f == 160:
		_shot("bridge")
		i += 1
		f = 0
		if i >= ids.size():
			return true
	return false


func _shot(view: String) -> void:
	var img := root.get_viewport().get_texture().get_image()
	img.save_png("%s/touch_%s_%s.png" % [out, ids[i], view])
	print("saved ", ids[i], " ", view)
