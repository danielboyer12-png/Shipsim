extends SceneTree
## Screenshots of one ship underway in Kingston Harbour from several angles.
## Args after --: <id> <out_dir> [speed fraction]
var trial: Node3D
var f := 0
var id := "tug"
var out := "/tmp"
var shots := [
	["chase", 0, Vector3.ZERO, Vector3.ZERO],
	["bow_quarter", 99, Vector3(0.55, 0.14, -0.62), Vector3(0, 0.07, -0.05)],
	["stern_quarter", 99, Vector3(-0.5, 0.26, 0.62), Vector3(0, 0.08, -0.05)],
	["beam_low", 99, Vector3(0.95, 0.06, -0.1), Vector3(0, 0.08, 0)],
	["deck", 99, Vector3(0.35, 0.38, 0.6), Vector3(0, 0.12, -0.15)],
	["bridge", 1, Vector3.ZERO, Vector3.ZERO],
]
var si := 0

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: id = a[0]
	if a.size() > 1: out = a[1]
	trial = load("res://game/sea_trial.gd").new()
	trial.ship_id = id
	root.add_child(trial)

func _process(_d: float) -> bool:
	f += 1
	if f == 2:
		var frac := 0.45
		var a := OS.get_cmdline_user_args()
		if a.size() > 2: frac = float(a[2])
		trial.telegraph = frac
		trial.sim.u = trial.sim.max_speed * frac
	if f < 120:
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
	if (f - 120) % 8 == 7:
		root.get_viewport().get_texture().get_image().save_png("%s/%s_%s.png" % [out, id, s[0]])
		si += 1
		if si >= shots.size():
			quit()
	return false
