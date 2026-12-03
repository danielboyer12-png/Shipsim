extends SceneTree
## Sea trials for every ship: top speed, turning circle, crash stop, bollard pull.
const DT := 0.05

func full_ahead(s: VesselSim) -> void:
	s.autopilot = true
	s.autopilot_heading = s.heading
	s.set_telegraph(1.0)
	s.set_rudder_deg(0.0)
	var n := 0
	for q in s.propulsors:
		if q.kind == VesselSim.Kind.AZIMUTH:
			s.set_azimuth(n, 1.0, 0.0)
			n += 1

func hard_starboard(s: VesselSim) -> void:
	s.autopilot = false
	s.set_rudder_deg(35.0)
	var n := 0
	for q in s.propulsors:
		if q.kind == VesselSim.Kind.AZIMUTH:
			s.set_azimuth(n, 1.0, -30.0)
			n += 1

func run(s: VesselSim, seconds: float) -> void:
	for i in int(seconds / DT):
		s.step(DT)

func _init() -> void:
	var specs: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://ships/specs.json"))
	for id: String in specs:
		var s := VesselSim.new(id, specs)
		var L := s.length
		# top speed
		full_ahead(s)
		var t90 := -1.0
		var t := 0.0
		while t < 1800.0:
			s.step(DT)
			t += DT
			if t90 < 0.0 and s.speed_knots() >= 0.9 * s.max_speed / VesselSim.KNOT:
				t90 = t
		var vmax := s.speed_knots()
		# turning circle from full speed
		var start := s.pos
		var h0 := s.heading
		var fwd0 := s.forward()
		var stb0 := s.starboard()
		hard_starboard(s)
		var turned := 0.0
		var last_h := s.heading
		var advance := 0.0
		var tactical := 0.0
		var max_heel := 0.0
		var t_turn := 0.0
		while turned < TAU + 0.2 and t_turn < 3600.0:
			s.step(DT)
			t_turn += DT
			turned += wrapf(s.heading - last_h, -PI, PI)
			last_h = s.heading
			max_heel = maxf(max_heel, absf(s.roll))
			var d := s.pos - start
			if advance == 0.0 and turned >= PI * 0.5:
				advance = d.dot(fwd0)
			if tactical == 0.0 and turned >= PI:
				tactical = d.dot(stb0)
		var turn_kn := s.speed_knots()
		# crash stop from full ahead
		var c := VesselSim.new(id, specs)
		full_ahead(c)
		run(c, 1800.0)
		var cs := c.pos
		c.set_telegraph(-1.0)
		var n := 0
		for q in c.propulsors:
			if q.kind == VesselSim.Kind.AZIMUTH:
				c.set_azimuth(n, 1.0, 180.0)
				n += 1
		var tc := 0.0
		while c.u > 0.0 and tc < 1800.0:
			c.step(DT)
			tc += DT
		var reach := (c.pos - cs).length()
		# bollard pull
		var b := VesselSim.new(id, specs)
		full_ahead(b)
		var bp := 0.0
		for i in int(30.0 / DT):
			b.u = 0.0
			b.v = 0.0
			b.r = 0.0
			b.step(DT)
		for q in b.propulsors:
			if q.kind != VesselSim.Kind.TUNNEL:
				bp += q.thrust.x
		print("%-8s L=%5.1fm  top %5.1f kn (90%% in %4.0fs)  turn: advance %5.0fm (%.1fL) tactical %5.0fm (%.1fL) speed in turn %4.1f kn heel %4.1f deg  crash stop %5.0fm (%.1fL) in %4.0fs  bollard %5.1f t" % [id, L, vmax, t90, advance, advance / L, tactical, tactical / L, turn_kn, rad_to_deg(max_heel), reach, reach / L, tc, bp / 9810.0])
	quit()
