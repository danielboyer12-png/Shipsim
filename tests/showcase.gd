extends SceneTree
## Captures chase and bridge views of every ship underway in Kingston Harbour.
var trial: Node3D
var f := 0
var ids := ["rib", "pilot", "tug", "ferry", "coaster", "feeder"]
var i := 0

func _initialize() -> void:
	trial = load("res://game/sea_trial.gd").new()
	trial.ship_id = ids[0]
	root.add_child(trial)
	DirAccess.make_dir_recursive_absolute("user://showcase")

func _process(_d: float) -> bool:
	f += 1
	if f == 2:
		trial.telegraph = 0.5
		trial.sim.u = trial.sim.max_speed * 0.5
	if f == 150:
		trial.cam_mode = 0
	if f == 153 or f == 183:
		var img := root.get_viewport().get_texture().get_image()
		img.save_png("user://showcase/%s_%s.png" % [ids[i], "chase" if f == 153 else "bridge"])
	if f == 180:
		trial.cam_mode = 1
	if f == 190:
		i += 1
		if i >= ids.size():
			quit()
			return false
		trial.spawn(ids[i])
		trial.cam_mode = 0
		f = 1
	return false
