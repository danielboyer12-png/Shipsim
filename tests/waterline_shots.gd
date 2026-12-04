extends SceneTree
## Waterline effects check: one ship underway, screenshots from several angles after the
## wake has built up. Args after --: <id> <out_dir> [speed fraction] [quality 0-2] [warmup frames]
var trial: Node3D
var f := 0
var id := "tug"
var out := "/tmp"
var warm := 900
var shots := [
	["chase", 0, Vector3.ZERO, Vector3.ZERO],
	["bow_quarter", 99, Vector3(0.55, 0.14, -0.62), Vector3(0, 0.03, -0.1)],
	["stern_high", 99, Vector3(-0.45, 0.9, 1.3), Vector3(0, 0.0, 0.8)],
	["beam_low", 99, Vector3(0.95, 0.06, -0.1), Vector3(0, 0.05, 0)],
	["aerial", 99, Vector3(0.6, 3.5, 2.2), Vector3(0, 0, 1.4)],
]
var si := 0

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: id = a[0]
	if a.size() > 1: out = a[1]
	if a.size() > 4: warm = int(a[4])
	trial = load("res://game/sea_trial.gd").new()
	trial.ship_id = id
	# optional place, weather and sun for water-colour checks
	if OS.get_environment("START_LON") != "":
		trial.start_lon = float(OS.get_environment("START_LON"))
		trial.start_lat = float(OS.get_environment("START_LAT"))
	root.add_child(trial)

func _process(_d: float) -> bool:
	f += 1
	var a := OS.get_cmdline_user_args()
	if f == 2:
		var frac := 0.45
		if a.size() > 2: frac = float(a[2])
		trial.telegraph = frac
		trial.sim.u = trial.sim.max_speed * frac
		if a.size() > 3 and trial.get("waterline"): trial.waterline.quality = int(a[3])
		if OS.get_environment("WEATHER") != "": trial.weather = int(OS.get_environment("WEATHER"))
		if OS.get_environment("SUN") != "": trial.sun_elev_deg = float(OS.get_environment("SUN"))
		if OS.get_environment("NOWAKE") != "" and trial.get("waterline"): trial.waterline._wake.visible = false
		if trial.get("waterline"):
			var w = trial.waterline
			print("hull bow %.2f stern %.2f half-beam %.2f stern hb %.2f" % [w.hull_bow, w.hull_stern, w.hull_half_beam, w.stern_half_beam])
	if f < warm:
		return false
	var s: Array = shots[si]
	trial.cam_mode = s[1]
	if s[1] == 99:
		var L: float = trial.sim.length
		var t: Transform3D = trial.ship_node.global_transform
		var b := Basis(Vector3.UP, t.basis.get_euler().y)
		var eye: Vector3 = t.origin + b * (s[2] * L)
		eye.y = max(eye.y, 1.5)
		trial.cam.look_at_from_position(eye, t.origin + b * (s[3] * L))
	if (f - warm) % 8 == 7:
		root.get_viewport().get_texture().get_image().save_png("%s/%s_%s.png" % [out, id, s[0]])
		si += 1
		if si >= shots.size():
			quit()
	return false
