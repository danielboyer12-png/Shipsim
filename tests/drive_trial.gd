extends SceneTree
## Scripted sea trial in the real scene: spawns a ship in Kingston Harbour, drives it and
## captures screenshots from the chase, bridge and overhead cameras.
var trial: Node3D
var f := 0
var shots := []
var ship := "feeder"

func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--ship="): ship = a.substr(7)
	trial = load("res://game/sea_trial.gd").new()
	trial.ship_id = ship
	root.add_child(trial)
	DirAccess.make_dir_recursive_absolute("user://trial")

func _process(_d: float) -> bool:
	f += 1
	if f == 2:
		trial.telegraph = 0.75
	if f == 600:
		trial.rudder_deg = 20.0
	for k: Array in [[120, 0], [300, 1], [420, 2], [700, 0]]:
		if f == k[0]:
			trial.cam_mode = k[1]
		if f == k[0] + 3:
			var img := root.get_viewport().get_texture().get_image()
			var p := "user://trial/%s_%d.png" % [ship, f]
			img.save_png(p)
			print("shot ", ProjectSettings.globalize_path(p), "  ", trial.hud.text.replace("\n", " | "))
	if f > 710:
		quit()
	return false
