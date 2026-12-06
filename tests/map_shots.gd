extends SceneTree
## Map screenshots at several zooms around a port, plus a land tap. Args after --: <out_dir>
var trial: Node3D
var f := 0
var out := "/tmp"
var zooms := [8.0, 60.0, 300.0, 1200.0]
var zi := 0

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: out = a[0]
	trial = load("res://game/sea_trial.gd").new()
	root.add_child(trial)

func _process(_d: float) -> bool:
	f += 1
	if f == 5:
		trial.set_screen("map")
	if f > 5 and (f - 5) % 120 == 1 and zi < zooms.size():
		trial.ui.map_c = Vector2(-80.17, 25.77)
		trial.ui.map_ppd = zooms[zi]
		trial.ui._clamp_map()
		trial.ui._set_pick(Vector2(-80.169, 25.7686), "Miami", "USA")
	if f > 5 and (f - 5) % 120 == 119 and zi < zooms.size():
		root.get_viewport().get_texture().get_image().save_png("%s/map_z%d.png" % [out, int(zooms[zi])])
		print("saved zoom ", zooms[zi], " ppd ", trial.ui.map_ppd, " live tiles ", trial.ui.detail.live.size(), " baked ", trial.ui.detail.baked.size())
		zi += 1
	if zi >= zooms.size() and f > 5:
		var before: Vector2 = trial.ui.pick
		trial.ui.map_c = Vector2(-98.0, 39.0)
		trial.ui.map_ppd = 60.0
		trial.ui._tap_map(root.get_viewport().get_visible_rect().size * 0.5)
		print("land tap: pick unchanged ", trial.ui.pick == before, " toast: ", trial.ui.toast)
		f = -100000
		root.get_viewport().get_texture().get_image().save_png("%s/map_land.png" % out)
		return true
	return false
