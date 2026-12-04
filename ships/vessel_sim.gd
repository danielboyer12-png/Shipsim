class_name VesselSim
extends RefCounted
## Modern powered-vessel dynamics for the ship simulator.
##
## Horizontal motion is a 3-DOF manoeuvring model (surge, sway, yaw): hull derivatives from
## Clarke (1983) plus low-speed cross-flow drag, calibrated resistance, and one force model per
## propulsor type (propeller + rudder, azimuth thruster, waterjet, outboard, tunnel thruster).
## Vertical motion (heave, pitch, roll) follows the recovered Gerstner sea (Waves) through
## damped second-order responses, so small craft ride every wave and big ships filter them.
##
## World frame: pos = (east, north) metres on the local tangent plane; heading in radians,
## 0 = north, clockwise positive. Body frame: x forward, y starboard. Godot: x = east, z = -north.

const RHO := 1025.0
const RHO_AIR := 1.225
const G := 9.81
const KNOT := 0.514444
const NU := 1.19e-6

enum Kind { PROPELLER, AZIMUTH, WATERJET, OUTBOARD, TUNNEL }

class Propulsor:
	var kind := Kind.PROPELLER
	var x := 0.0
	var y := 0.0
	var power_w := 0.0
	var spool_s := 2.0
	var bollard_n := 0.0       # thrust at zero speed, full power
	var efficiency := 0.6      # open-water propulsive efficiency at speed
	var reverse_eff := 0.6
	var controllable := false  # CPP: pitch reverses quickly, engine keeps turning
	var max_angle := 0.0       # steering limit (rad); azimuth = unlimited
	var steer_rate := 0.0      # rad/s
	var disk_area := 1.0       # m2, for slipstream over the rudder
	var rudder_area := 0.0
	var order := 0.0           # -1..1 commanded thrust lever
	var angle_order := 0.0     # rad, commanded thrust direction relative to forward
	var level := 0.0           # -1..1 actual lever after engine response
	var angle := 0.0           # rad, actual
	var dwell := 0.0           # s remaining before a fixed-pitch diesel can restart in reverse
	var thrust := Vector2.ZERO # last body-frame thrust (N), for HUD / wash effects

var id := ""
var spec: Dictionary = {}
var display_name := ""
var length := 10.0
var beam := 3.0
var draft := 1.0
var nav_draft := 1.0
var depth := 2.0
var cb := 0.5
var mass := 1000.0
var gm := 1.0
var kg := 1.0
var planing := false
var bank_in_turn := false
var max_speed := 5.0
var wind_front := 1.0
var wind_side := 1.0
var propulsors: Array[Propulsor] = []

# rudder shared by all rudder-carrying propellers
var rudder_order := 0.0   # rad
var rudder := 0.0         # rad
var rudder_max := deg_to_rad(35.0)
var rudder_rate := deg_to_rad(4.0)

# derived coefficients
var m_x := 0.0
var m_y := 0.0
var i_z := 0.0
var yv := 0.0
var yr := 0.0
var nv := 0.0
var nr := 0.0
var wetted := 0.0
var res_friction_k := 0.0
var res_wave_k := 0.0
var cross_flow_cd := 0.8
var lateral_k := 1.0

# state
var pos := Vector2.ZERO
var heading := 0.0
var u := 0.0
var v := 0.0
var r := 0.0
var heave := 0.0
var heave_rate := 0.0
var pitch := 0.0
var pitch_rate := 0.0
var roll := 0.0
var roll_rate := 0.0
var time := 0.0

# heading autopilot (drives the rudder, jets, outboards or azimuth pods)
var autopilot := false
var autopilot_heading := 0.0

# environment
var wind := Vector2.ZERO      # world (east, north), m/s, direction the air moves toward
var current := Vector2.ZERO   # world (east, north), m/s
var sea_state := 0.0          # Waves sea parameter
var wave_offset := Vector2.ZERO  # accumulated floating-origin shifts, keeps the sea continuous
var depth_fn: Callable        # func(east: float, north: float) -> water depth m (<= 0 on land)

# outputs
var water_depth := 1000.0
var keel_clearance := 1000.0
var squat := 0.0
var aground := false
var grounding_impact_kn := 0.0
var events: Array[String] = []

var _w_heave := 1.0
var _w_pitch := 1.0
var _w_roll := 1.0


func _init(ship_id: String, specs: Dictionary) -> void:
	id = ship_id
	spec = specs[ship_id]
	display_name = spec.name
	length = float(spec.length_m)
	beam = float(spec.beam_m)
	draft = float(spec.draft_m)
	nav_draft = float(spec.get("nav_draft_m", draft))
	depth = float(spec.depth_m)
	cb = float(spec.block_coefficient)
	mass = float(spec.displacement_t) * 1000.0
	gm = float(spec.gm_m)
	kg = float(spec.kg_m)
	planing = String(spec.get("hull_form", "")) == "planing"
	bank_in_turn = bool(spec.get("bank_in_turn", false))
	max_speed = float(spec.max_speed_kn) * KNOT
	wind_front = float(spec.wind_front_m2)
	wind_side = float(spec.wind_side_m2)
	rudder_max = deg_to_rad(float(spec.get("rudder_max_deg", 35.0)))
	rudder_rate = deg_to_rad(float(spec.get("rudder_rate_dps", 4.0)))
	_build_propulsors()
	_derive_hull()
	_calibrate_resistance()


func _build_propulsors() -> void:
	var mains := 0
	for p: Dictionary in spec.propulsors:
		if p.type != "tunnel":
			mains += 1
	var bollard_total := float(spec.get("bollard_pull_t", 0.0)) * 1000.0 * G
	for p: Dictionary in spec.propulsors:
		var q := Propulsor.new()
		q.x = float(p.get("x_m", 0.0))
		q.y = float(p.get("y_m", 0.0))
		q.power_w = float(p.power_kw) * 1000.0
		q.spool_s = float(p.get("spool_s", 2.0))
		q.steer_rate = deg_to_rad(float(p.get("steer_rate_dps", 0.0)))
		q.max_angle = deg_to_rad(float(p.get("max_angle_deg", 0.0)))
		match String(p.type):
			"propeller":
				q.kind = Kind.PROPELLER
				q.controllable = String(p.get("pitch", "fixed")) == "controllable"
				q.efficiency = 0.62
				q.reverse_eff = 0.6 if q.controllable else 0.65
				q.bollard_n = 0.105 * q.power_w   # about 10.7 kgf per kW, open propeller
				q.rudder_area = float(p.get("rudder_m2", 0.0))
				var dia := clampf(draft * (0.7 if mains == 1 else 0.62), 0.5, 7.5)
				q.disk_area = PI * dia * dia * 0.25
			"azimuth":
				q.kind = Kind.AZIMUTH
				q.efficiency = 0.55
				q.reverse_eff = 1.0
				q.bollard_n = (0.15 if p.get("ducted", false) else 0.11) * q.power_w
				q.max_angle = TAU
				q.disk_area = PI * 2.6 * 2.6 * 0.25
			"waterjet":
				q.kind = Kind.WATERJET
				q.efficiency = 0.62
				q.reverse_eff = 0.45
				q.bollard_n = 0.085 * q.power_w
				q.disk_area = 0.35
			"outboard":
				q.kind = Kind.OUTBOARD
				q.efficiency = 0.55
				q.reverse_eff = 0.4
				q.bollard_n = 0.09 * q.power_w
				q.disk_area = 0.12
			"tunnel":
				q.kind = Kind.TUNNEL
				q.bollard_n = 0.11 * q.power_w
		if bollard_total > 0.0 and q.kind != Kind.TUNNEL:
			q.bollard_n = bollard_total / mains
		propulsors.append(q)


func _derive_hull() -> void:
	# Clarke (1983) linear derivatives, non-dimensional.
	var k := PI * pow(draft / length, 2.0)
	var bt := beam / draft
	var bl := beam / length
	var tl := draft / length
	var yv_dot := -k * maxf(1.0 + 0.16 * cb * bt - 5.1 * bl * bl, 0.1)
	# deep-keeled short hulls push the Clarke fit negative; added inertia can never be negative
	var nr_dot := -k * maxf(1.0 / 12.0 + 0.017 * cb * bt - 0.33 * bl, 0.01)
	var yv_n := -k * (1.0 + 0.40 * cb * bt)
	var yr_n := -k * (-0.5 + 2.2 * bl - 0.08 * bt)
	var nv_n := -k * (0.5 + 2.4 * tl)
	var nr_n := -k * (0.25 + 0.039 * bt - 0.56 * bl)
	lateral_k = 3.0 if planing else 1.0   # chines and spray rails stop planing craft skidding
	var yaw_k := 0.3 if planing else 1.0   # planing hulls pivot on their chines
	var half := 0.5 * RHO
	m_x = mass * 1.05
	m_y = mass - yv_dot * half * pow(length, 3.0)
	i_z = mass * pow(0.25 * length, 2.0) - nr_dot * half * pow(length, 5.0)
	yv = yv_n * half * length * length * lateral_k
	yr = yr_n * half * pow(length, 3.0) * lateral_k
	nv = nv_n * half * pow(length, 3.0) * yaw_k
	nr = nr_n * half * pow(length, 4.0) * yaw_k
	wetted = length * (1.7 * draft + cb * beam)
	cross_flow_cd = 0.9 if planing else 0.75
	_w_heave = TAU / (2.2 * sqrt(maxf(draft, 0.3)) + 0.4)
	_w_pitch = TAU / (2.0 * sqrt(maxf(draft, 0.3)) + 0.03 * sqrt(length))
	_w_roll = TAU / clampf(0.8 * beam / sqrt(maxf(gm, 0.1)), 2.0, 30.0)


func _friction(speed: float) -> float:
	var a := absf(speed)
	if a < 1.0e-3:
		return 0.0
	var re := maxf(a * length / NU, 1.0e5)
	var cf := 0.075 / pow(log(re) / log(10.0) - 2.0, 2.0)
	return 0.5 * RHO * wetted * a * a * cf * 1.25


func _wave_shape(speed: float) -> float:
	var a := absf(speed)
	if planing:
		# hump near volumetric Froude 1.5, then a flatter planing plateau
		var vol := mass / RHO
		var fnv := a / sqrt(G * pow(vol, 1.0 / 3.0))
		return mass * G * (0.07 * exp(-pow((fnv - 1.5) / 0.9, 2.0)) + 0.05 * smoothstep(0.4, 2.5, fnv))
	var fn := a / sqrt(G * length)
	return mass * G * (0.002 * fn * fn + 9.0 * pow(fn, 6.0))


func _calibrate_resistance() -> void:
	# Scale wave-making so full power exactly holds the published top speed.
	var available := 0.0
	for q in propulsors:
		if q.kind != Kind.TUNNEL:
			available += _thrust_at(q, max_speed, 1.0)
	var rf := _friction(max_speed)
	var shape := maxf(_wave_shape(max_speed), 1.0)
	res_friction_k = 1.0
	res_wave_k = maxf(available - rf, 0.15 * available) / shape
	if available - rf < 0.15 * available:
		res_friction_k = 0.85 * available / maxf(rf, 1.0)


func resistance(speed: float) -> float:
	var shallow := 1.0
	if water_depth < 4.0 * draft:
		shallow += 0.6 * pow(clampf(draft / maxf(water_depth, draft * 1.05), 0.0, 1.0), 2.0)
	return (_friction(speed) * res_friction_k + _wave_shape(speed) * res_wave_k) * shallow * signf(speed)


func _thrust_at(q: Propulsor, inflow: float, level: float) -> float:
	# Thrust magnitude for a lever position: n^2 scaling from bollard, power-limited at speed.
	if absf(level) < 1.0e-4:
		return 0.0
	var eff := q.efficiency if level > 0.0 else q.efficiency * q.reverse_eff
	var bollard := q.bollard_n * (1.0 if level > 0.0 else q.reverse_eff)
	var ua := maxf(absf(inflow), 0.05)
	var power_limited := eff * q.power_w / ua
	var t := minf(bollard, power_limited)
	return t * level * level


func set_telegraph(x: float) -> void:
	for q in propulsors:
		if q.kind in [Kind.PROPELLER, Kind.WATERJET, Kind.OUTBOARD]:
			q.order = clampf(x, -1.0, 1.0)


func set_rudder_deg(deg: float) -> void:
	rudder_order = clampf(deg_to_rad(deg), -rudder_max, rudder_max)
	var frac := clampf(rudder_order / rudder_max, -1.0, 1.0)
	for q in propulsors:
		if q.kind in [Kind.WATERJET, Kind.OUTBOARD]:
			q.angle_order = frac * q.max_angle
		elif q.kind == Kind.AZIMUTH and absf(wrapf(q.angle_order, -PI, PI)) < deg_to_rad(60.0):
			q.angle_order = -frac * deg_to_rad(35.0)   # pods ahead: steer like a rudder


func _run_autopilot() -> void:
	var err := wrapf(autopilot_heading - heading, -PI, PI)
	var lag := 0.6 * length / maxf(absf(u), 1.0)
	var cmd := 1.6 * err - 1.6 * lag * r
	set_rudder_deg(rad_to_deg(clampf(cmd, -rudder_max, rudder_max)))


func set_bow_thruster(x: float) -> void:
	for q in propulsors:
		if q.kind == Kind.TUNNEL:
			q.order = clampf(x, -1.0, 1.0)


func set_azimuth(index: int, power: float, angle_deg: float) -> void:
	var n := 0
	for q in propulsors:
		if q.kind == Kind.AZIMUTH:
			if n == index:
				q.order = clampf(power, 0.0, 1.0)
				q.angle_order = deg_to_rad(angle_deg)
			n += 1


func speed_knots() -> float:
	return Vector2(u, v).length() / KNOT


func forward() -> Vector2:
	return Vector2(sin(heading), cos(heading))


func starboard() -> Vector2:
	return Vector2(cos(heading), -sin(heading))


func world_velocity() -> Vector2:
	return forward() * u + starboard() * v + current


func _respond(q: Propulsor, dt: float) -> void:
	# Engine and pitch response. A fixed-pitch slow-speed diesel must stop, wait and restart.
	var target := q.order
	if q.kind == Kind.PROPELLER and not q.controllable:
		if signf(target) != signf(q.level) and absf(q.level) > 0.02:
			target = 0.0
			q.dwell = 8.0
		elif absf(q.level) <= 0.02 and q.dwell > 0.0 and absf(target) > 0.02:
			q.dwell -= dt
			q.level = 0.0
			return
	var rate := 1.0 / maxf(q.spool_s, 0.05)
	q.level = move_toward(q.level, target, rate * dt)
	if q.steer_rate > 0.0:
		if q.kind == Kind.AZIMUTH:
			q.angle += clampf(wrapf(q.angle_order - q.angle, -PI, PI), -q.steer_rate * dt, q.steer_rate * dt)
			q.angle = wrapf(q.angle, -PI, PI)
		else:
			q.angle = move_toward(q.angle, q.angle_order, q.steer_rate * dt)


func step(dt: float) -> void:
	events.clear()
	time += dt
	if autopilot:
		_run_autopilot()
	rudder = move_toward(rudder, rudder_order, rudder_rate * dt)
	_sample_depth()

	var x := 0.0
	var y := 0.0
	var n := 0.0
	var speed := sqrt(u * u + v * v)

	# --- hull: calm-water resistance, linear manoeuvring derivatives, cross-flow drag
	x -= resistance(u)
	var shallow_k := 1.0 + 2.5 * pow(clampf(draft / maxf(water_depth, draft * 1.02), 0.0, 1.0), 2.0)
	var uu := maxf(absf(u), 0.3)
	y += (yv * uu * v + yr * uu * r) * shallow_k
	n += (nv * uu * v + nr * uu * r) * shallow_k
	# cross-flow drag along the hull in 8 strips (dominant at low speed and when drifting)
	var strips := 8
	var dx := length / strips
	for i in strips:
		var xs := -0.5 * length + (i + 0.5) * dx
		var vl := v + xs * r
		var f := -0.5 * RHO * draft * dx * cross_flow_cd * shallow_k * vl * absf(vl)
		y += f
		n += f * xs
	x += m_y * v * r   # centripetal coupling
	y -= m_x * u * r

	# --- wind (Isherwood-style smooth coefficients)
	var rel_air := wind - (forward() * u + starboard() * v + current)
	var air := Vector2(rel_air.dot(forward()), rel_air.dot(starboard()))
	var aws := air.length()
	if aws > 0.05:
		var ang := atan2(air.y, air.x)   # 0 = wind pushing from astern toward the bow
		var q_air := 0.5 * RHO_AIR * aws * aws
		x += q_air * wind_front * 0.75 * cos(ang)
		y += q_air * wind_side * 0.9 * sin(ang)
		n += q_air * wind_side * length * 0.08 * sin(2.0 * ang)

	# --- added resistance in waves
	if sea_state > 0.0:
		var hs := Waves.hs(sea_state)
		var raw := 0.6 * RHO * G * beam * beam / length * hs * hs
		x -= raw * clampf(u / 1.5, -1.0, 1.0) * (2.0 if planing else 1.0)

	# --- propulsors
	for q in propulsors:
		_respond(q, dt)
		match q.kind:
			Kind.PROPELLER:
				var wake := 0.25 if absf(q.y) < 0.1 else 0.12
				var ua := u * (1.0 - wake)
				var t := _thrust_at(q, ua, q.level) * (1.0 if q.level >= 0.0 else -1.0) * 0.82
				q.thrust = Vector2(t, 0.0)
				x += t
				n -= t * q.y   # twin-screw split: starboard screw ahead turns the bow to port
				# propeller walk (right-handed): stern to starboard ahead, to port astern
				var walk := 0.02 if t > 0.0 else 0.07
				if absf(q.y) < 0.1:
					y += absf(t) * walk * (1.0 if t > 0.0 else -1.0)
					n += absf(t) * walk * (1.0 if t > 0.0 else -1.0) * q.x
				if q.rudder_area > 0.0:
					var wash := 0.6 * 2.0 * maxf(t, 0.0) / (RHO * q.disk_area)
					var vr2 := ua * ua + wash
					var beta_r := atan2(v + q.x * r, maxf(absf(ua), 0.3)) * 0.5
					var a_eff := rudder + beta_r   # stern swinging to port straightens the flow over a starboard rudder
					var lift := 0.5 * RHO * q.rudder_area * vr2 * 2.76 * sin(clampf(a_eff, -0.6, 0.6)) * cos(clampf(a_eff, -0.6, 0.6))
					if ua < 0.0 and t <= 0.0:
						lift *= 0.3   # rudder nearly useless going astern without wash
					x -= 0.3 * absf(lift * sin(rudder))
					y -= 1.3 * lift
					n -= lift * q.x * 1.25
			Kind.AZIMUTH, Kind.OUTBOARD, Kind.WATERJET:
				# thrust direction in the body frame: azimuth angle is where the thrust pushes the
				# ship (0 ahead, +90 to starboard); outboards and jets steer like a rudder, so a
				# starboard steer pushes the stern to port.
				var th := q.angle if q.kind == Kind.AZIMUTH else -q.angle
				var dir := Vector2(cos(th), sin(th))
				var inflow := u * dir.x + v * dir.y
				var t := _thrust_at(q, inflow, q.level)
				var sgn := 1.0 if q.level >= 0.0 else -1.0
				var f := dir * t * sgn
				q.thrust = f
				x += f.x
				y += f.y
				n += q.x * f.y - q.y * f.x
			Kind.TUNNEL:
				var eff := clampf(1.0 - absf(u) / (5.0 * KNOT), 0.0, 1.0)
				var t := _thrust_at(q, 0.0, q.level) * eff * (1.0 if q.level >= 0.0 else -1.0)
				q.thrust = Vector2(0.0, t)
				y += t
				n += q.x * t

	# --- grounding
	_grounding_forces(dt)
	if aground:
		var hold := mass * G * 0.35
		x -= clampf(u * mass * 4.0, -hold, hold)
		y -= clampf(v * mass * 4.0, -hold, hold)
		n -= r * i_z * 3.0

	# --- integrate horizontal motion
	u += x / m_x * dt
	v += y / m_y * dt
	r += n / i_z * dt
	heading = wrapf(heading + r * dt, 0.0, TAU)
	pos += world_velocity() * dt

	_seakeeping(dt)


func _sample_depth() -> void:
	if not depth_fn.is_valid():
		water_depth = 1000.0
		keel_clearance = water_depth - nav_draft
		return
	var f := forward()
	var s := starboard()
	var worst := INF
	var mid := INF
	for p: Vector2 in [Vector2(0.45, 0.0), Vector2(0.0, 0.0), Vector2(-0.45, 0.0), Vector2(0.0, 0.45), Vector2(0.0, -0.45)]:
		var w := pos + f * (p.x * length) + s * (p.y * beam)
		var d: float = depth_fn.call(w.x, w.y)
		worst = minf(worst, d)
		if p == Vector2.ZERO:
			mid = d
	water_depth = mid
	var vk := absf(u) / KNOT
	squat = cb * vk * vk / 100.0 * (2.0 if water_depth < 1.5 * draft else 1.0)
	if planing:
		squat = 0.0
	keel_clearance = worst - nav_draft - squat - maxf(-heave, 0.0)


func _grounding_forces(_dt: float) -> void:
	var was := aground
	aground = keel_clearance < 0.0
	if aground and not was:
		grounding_impact_kn = speed_knots()
		events.append("grounded:%.1f" % grounding_impact_kn)
	elif was and not aground:
		events.append("refloated")


func _seakeeping(dt: float) -> void:
	var target_h := 0.0
	var target_p := 0.0
	var target_r := 0.0
	if sea_state > 0.0:
		var f := forward()
		var s := starboard()
		var half := 0.4 * length
		var hb := 0.45 * beam
		var gp := func(world: Vector2) -> float:
			var a := world + wave_offset
			return Waves.height(Vector2(a.x, -a.y), time, sea_state)
		var bow: float = gp.call(pos + f * half)
		var stern: float = gp.call(pos - f * half)
		var mid: float = gp.call(pos)
		var stb: float = gp.call(pos + s * hb)
		var prt: float = gp.call(pos - s * hb)
		target_h = (bow + stern + mid * 2.0 + stb + prt) / 6.0
		target_p = atan2(bow - stern, 2.0 * half)
		target_r = atan2(prt - stb, 2.0 * hb)   # + = heeled to starboard
	# steady heel in a turn: displacement ships lean out, planing craft bank in
	var lat_acc := u * r
	var heel_turn := -atan(lat_acc * maxf(kg - 0.5 * draft, 0.2) / (G * maxf(gm, 0.1)))
	if bank_in_turn:
		heel_turn = clampf(lat_acc / G * 0.7, -0.4, 0.4)
	target_r += clampf(heel_turn, -0.45, 0.45)
	# dynamic trim of planing craft: bow up over the hump, flatter once on the plane
	if planing:
		var vol := mass / RHO
		var fnv := absf(u) / sqrt(G * pow(vol, 1.0 / 3.0))
		target_p += deg_to_rad(6.0) * exp(-pow((fnv - 1.4) / 0.8, 2.0)) + deg_to_rad(2.5) * smoothstep(1.5, 3.0, fnv)
	var zh := 0.45
	var zp := 0.45
	var zr := 0.07 + (0.25 if planing else 0.0)
	heave_rate += (_w_heave * _w_heave * (target_h - heave) - 2.0 * zh * _w_heave * heave_rate) * dt
	heave += heave_rate * dt
	pitch_rate += (_w_pitch * _w_pitch * (target_p - pitch) - 2.0 * zp * _w_pitch * pitch_rate) * dt
	pitch += pitch_rate * dt
	roll_rate += (_w_roll * _w_roll * (target_r - roll) - 2.0 * zr * _w_roll * roll_rate) * dt
	roll = clampf(roll + roll_rate * dt, -0.6, 0.6)


## Time compression: the scene keeps running at 1x (waves, motion), while the voyage advances.
func fast_forward(extra_seconds: float) -> void:
	pos += world_velocity() * extra_seconds


## Godot transform of the hull origin (waterline, midships) relative to a floating origin.
func transform_from(origin: Vector2) -> Transform3D:
	var p := pos - origin
	var basis := Basis(Vector3.UP, -heading)
	basis = basis * Basis(Vector3.RIGHT, pitch) * Basis(Vector3.FORWARD, roll)
	return Transform3D(basis, Vector3(p.x, heave, -p.y))
