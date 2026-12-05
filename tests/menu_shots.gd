extends SceneTree
## Screenshots of the front end: main menu, location map, ship select, and the orbit camera.
## Args after --: <out_dir>
var trial: Node3D
var f := 0
var out := "/tmp"
var steps := []
var si := 0


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: out = a[0]
	trial = load("res://game/sea_trial.gd").new()
	root.add_child(trial)
	steps = [
		[90, func(): pass, "1_menu"],
		[20, func(): trial.set_screen("map"), "2_map"],
		[10, func():
			var ui = trial.ui
			ui._zoom_map(4.0, root.get_viewport().get_visible_rect().size / 2)
			ui.map_c = Vector2(0.0, 48.0)
			ui._clamp_map()
			ui._set_pick(Vector2(-1.32, 50.80), "Southampton", "UK"), "3_map_zoom"],
		[90, func(): trial.ui._choose_location(), "4_select_tug"],
		[90, func(): trial.ui._step_ship(1), "5_select_next"],
		[90, func(): trial.spawn("cruise"); trial.showcase_camera(), "6_select_cruise"],
		[120, func():
			trial.set_screen("play")
			trial.telegraph = 0.5
			trial.cam_yaw = -2.2
			trial.cam_pitch = 0.35, "7_play_orbit"],
		[30, func(): trial.cam_mode = 1; trial.fp_yaw = 0.9, "8_bridge_look"],
	]


func _process(_d: float) -> bool:
	f += 1
	var s: Array = steps[si]
	if f == 1:
		s[1].call()
	if f == s[0]:
		root.get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, s[2]])
		print("saved ", s[2], " ", trial.ship_id)
		si += 1
		f = 0
		if si >= steps.size():
			return true
	return false
