extends SceneTree
## Ships in the game camera with the window glass. Args: <out_dir> ids...
var trial: Node3D
var f := 0
var out := "/tmp"
var ids := ["sportfish", "sailyacht", "coaster", "ferry", "tanker", "pilot"]
var i := 0
func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: out = a[0]
	if a.size() > 1: ids = a.slice(1)
	trial = load("res://game/sea_trial.gd").new()
	root.add_child(trial)
func _process(_d: float) -> bool:
	f += 1
	if f == 3:
		trial.set_screen("select")
		trial.spawn(ids[i])
		trial.showcase_camera()
		trial.cam_yaw = 2.4
		trial.cam_pitch = 0.2
		trial.cam_dist *= 0.75
	if f == 70:
		root.get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, ids[i]])
		i += 1
		f = 0
		if i >= ids.size():
			return true
	return false
