class_name ShipAudio
extends Node
## Engine, bow thruster, water, wind and horn sounds for the ship being sailed.
## Loops come from tools/make_sounds.py. Volumes follow the engine levers, speed and wind, and
## change with the view: quieter and further off in the orbit camera, wind louder on the bridge.

const ENGINE_OF := {"rib": "outboard",
	"feeder": "slow", "tanker": "slow", "bulker": "slow", "ulcv": "slow",
	"tug": "mid", "ferry": "mid", "coaster": "mid", "osv": "mid", "cruise": "mid", "fireboat": "mid"}

var trial
var engine := AudioStreamPlayer.new()
var thruster := AudioStreamPlayer.new()
var wash := AudioStreamPlayer.new()
var sea := AudioStreamPlayer.new()
var wind := AudioStreamPlayer.new()
var horn := AudioStreamPlayer.new()
var click := AudioStreamPlayer.new()
var _horn_on := false
var _horn_v := 0.0
var _engine_kind := ""
var _rpm := 0.0


func _ready() -> void:
	for p in [engine, thruster, wash, sea, wind, horn, click]:
		add_child(p)
		p.volume_db = -80.0
	thruster.stream = _loop("thruster")
	wash.stream = _loop("wash")
	sea.stream = _loop("sea")
	wind.stream = _loop("wind")
	click.stream = load("res://audio/click.wav")
	click.volume_db = -8.0
	for p in [thruster, wash, sea, wind]:
		p.play()


static func _loop(name: String) -> AudioStream:
	var s = load("res://audio/%s.wav" % name)
	if s is AudioStreamWAV:
		s.loop_mode = AudioStreamWAV.LOOP_FORWARD
		s.loop_begin = 0
		s.loop_end = int(s.get_length() * s.mix_rate)
	return s


## Call after a new ship is spawned.
func ship_changed() -> void:
	var kind: String = ENGINE_OF.get(trial.ship_id, "fast")
	if kind != _engine_kind:
		_engine_kind = kind
		engine.stream = _loop("engine_" + kind)
		engine.play()
	var big: bool = trial.sim.length > 25.0
	horn.stream = _loop("horn_ship" if big else "horn_boat")


func set_horn(on: bool) -> void:
	_horn_on = on
	if on and not horn.playing:
		horn.play()


func tap() -> void:
	click.play()


func _process(delta: float) -> void:
	if trial == null or trial.sim == null:
		return
	var sim = trial.sim
	var playing: bool = trial.screen == "play"
	var bridge: bool = trial.cam_mode == 1
	# how far the listener is from the engine room: close on the bridge, further in the orbit view
	var near := 1.0
	if not bridge:
		near = clampf(sim.length * 1.4 / maxf(trial.cam_dist, 1.0), 0.25, 1.0)
	# engine: average of the main propulsors' actual lever (rpm follows the engine's spool-up)
	var lv := 0.0
	var nmain := 0
	var tun := 0.0
	for q in sim.propulsors:
		if q.kind == VesselSim.Kind.TUNNEL:
			tun = maxf(tun, absf(q.level))
		else:
			lv += absf(q.level)
			nmain += 1
	var target := lv / maxi(nmain, 1)
	_rpm = lerpf(_rpm, target, clampf(delta * 1.5, 0.0, 1.0))
	var span := 1.3 if _engine_kind == "outboard" else (0.6 if _engine_kind == "slow" else 0.85)
	engine.pitch_scale = 0.8 + span * _rpm
	var ev := (0.32 + 0.68 * _rpm) * near * (0.55 if bridge else 1.0) * (1.0 if playing else 0.6)
	engine.volume_db = linear_to_db(maxf(ev * 0.8, 0.0001))
	thruster.volume_db = linear_to_db(maxf(tun * near * 0.7, 0.0001))
	thruster.pitch_scale = 0.8 + 0.4 * tun
	# water along the hull grows with speed
	var spd: float = absf(sim.u)
	var sf := clampf(spd / maxf(sim.max_speed * 0.7, 0.5), 0.0, 1.2)
	wash.volume_db = linear_to_db(maxf(sf * 0.65 * lerpf(1.0, near, 0.5), 0.0001))
	wash.pitch_scale = 0.85 + 0.35 * sf
	# the sea itself, busier in heavier weather
	var storm: float = trial.storm_now
	sea.volume_db = linear_to_db(clampf(0.35 + 0.4 * sim.sea_state * 0.5 + 0.4 * storm, 0.05, 1.0))
	# apparent wind over the deck
	var vel: Vector2 = sim.world_velocity()
	var app: float = (sim.wind - vel).length() + storm * 15.0
	wind.volume_db = linear_to_db(clampf(app / 25.0, 0.03, 1.0) * (1.0 if bridge else 0.6))
	wind.pitch_scale = 0.85 + clampf(app / 40.0, 0.0, 0.4)
	# horn swells in and dies away like a real whistle
	_horn_v = move_toward(_horn_v, 1.0 if _horn_on else 0.0, delta * (6.0 if _horn_on else 2.5))
	horn.volume_db = linear_to_db(maxf(_horn_v * 0.9, 0.0001))
	if _horn_v <= 0.0 and horn.playing and not _horn_on:
		horn.stop()
