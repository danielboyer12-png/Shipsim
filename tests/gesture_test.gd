extends SceneTree
## Feeds touch events through the real input path and checks the camera, map and ship select react.
var trial: Node3D
var f := 0
var ok := true

func _initialize() -> void:
	trial = load("res://game/sea_trial.gd").new()
	root.add_child(trial)

func touch(i: int, p: Vector2, down: bool) -> void:
	var e := InputEventScreenTouch.new(); e.index = i; e.position = p; e.pressed = down
	Input.parse_input_event(e)

func drag(i: int, p: Vector2, rel: Vector2) -> void:
	var e := InputEventScreenDrag.new(); e.index = i; e.position = p; e.relative = rel
	Input.parse_input_event(e)

func check(name: String, cond: bool) -> void:
	print(("PASS " if cond else "FAIL ") + name)
	ok = ok and cond

func _process(_d: float) -> bool:
	f += 1
	var vs := root.get_viewport().get_visible_rect().size
	var c := Vector2(vs.x * 0.5, vs.y * 0.3)
	match f:
		5:
			trial.set_screen("play")
			set_meta("yaw", trial.cam_yaw)
			touch(0, c, true); drag(0, c + Vector2(40, 0), Vector2(40, 0)); drag(0, c + Vector2(120, 0), Vector2(80, 0)); touch(0, c + Vector2(120, 0), false)
		8:
			check("one-finger drag orbits", absf(trial.cam_yaw - get_meta("yaw")) > 0.3)
			set_meta("dist", trial.cam_dist)
			touch(0, c - Vector2(50, 0), true); touch(1, c + Vector2(50, 0), true)
			drag(1, c + Vector2(150, 0), Vector2(100, 0)); touch(0, c, false); touch(1, c, false)
		11:
			check("pinch out zooms in", trial.cam_dist < get_meta("dist") * 0.9)
			var wp: Vector2 = trial.touch.wheel.centre if trial.touch.wheel else Vector2(-1, -1)
			set_meta("yaw2", trial.cam_yaw)
			if wp.x >= 0:
				touch(2, wp + Vector2(0, -trial.touch.wheel.radius * 0.8), true); drag(2, wp + Vector2(60, -40), Vector2(60, 40)); touch(2, wp, false)
		14:
			check("drag on a control does not orbit", absf(trial.cam_yaw - get_meta("yaw2")) < 0.001)
			trial.set_screen("map")
		16:
			set_meta("pick", trial.ui.pick)
			var p: Vector2 = trial.ui._screen_of(-30.0, 30.0)   # mid Atlantic
			touch(0, p, true); touch(0, p, false)
		19:
			check("map tap picks a spot", trial.ui.pick.distance_to(Vector2(-30, 30)) < 1.0 and trial.ui.pick_ok)
			trial.ui._set_pick(Vector2(-76.835, 17.955), "Kingston", "Jamaica")
			trial.ui._choose_location()
			set_meta("ship", trial.ship_id)
			var sr: Rect2 = trial.ui._swipe_rect()
			touch(0, sr.get_center() + Vector2(60, 0), true); drag(0, sr.get_center() - Vector2(80, 0), Vector2(-140, 0)); touch(0, sr.get_center() - Vector2(80, 0), false)
		24:
			check("swipe changes ship", trial.ship_id != get_meta("ship"))
			check("screen is select", trial.screen == "select")
			print("ALL OK" if ok else "SOME FAILED")
			return true
	return false
