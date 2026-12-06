extends SceneTree
## Checks the ship sounds react: engine pitch and volume with the levers, wash with speed, horn.
var trial: Node3D
var f := 0
func _initialize() -> void:
	trial = load("res://game/sea_trial.gd").new()
	root.add_child(trial)
func _process(_d: float) -> bool:
	f += 1
	var a = trial.audio
	if f == 5:
		trial.set_screen("play")
		print("idle: engine ", a.engine.playing, " ", a._engine_kind, " pitch %.2f vol %.1f dB" % [a.engine.pitch_scale, a.engine.volume_db])
		trial.spawn("coaster")
		trial.telegraph = 1.0
	if f == 400:
		print("full: kind ", a._engine_kind, " pitch %.2f vol %.1f dB  wash %.1f dB  speed %.1f kn" % [a.engine.pitch_scale, a.engine.volume_db, a.wash.volume_db, trial.sim.speed_knots()])
		a.set_horn(true)
	if f == 430:
		print("horn: playing ", a.horn.playing, " vol %.1f dB  stream loops %s" % [a.horn.volume_db, a.horn.stream.loop_mode])
		return true
	return false
