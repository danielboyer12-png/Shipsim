class_name TouchControls
extends Control
## On-screen ship controls for phones and tablets (mouse works too, as touch 0).
##
## Layout follows what mobile ship-handling games settle on: steering on the left, power on the
## right, well apart so two thumbs never collide, with a dead zone so a drag that starts on a
## control never moves the camera.
##   - Ship's wheel (bottom left) for ships with rudders, waterjets or outboards. It stays where
##     you leave it, like a real wheel; double-tap it to bring the rudder amidships.
##   - Throttle lever (bottom right): up is ahead, down is astern, with a stop detent.
##   - Bow thruster slider (bottom centre) on ships that have one. It springs back to zero when
##     released, like a thruster joystick.
##   - Azimuth ships get one unit per pod instead of the wheel and throttle: spin the dial to the
##     direction you want the pod to push the ship, then move its lever up for thrust that way or
##     down for thrust the opposite way. LINK makes both pods follow whichever one you touch.

signal camera_pressed
signal ship_pressed
signal time_pressed
signal menu_pressed

const WHEEL_TURNS := 1.5          # lock to lock is 2 x 1.5 turns for 35 degrees of rudder
const DEAD := 0.06                # throttle stop detent

var trial                         # the sea trial node (telegraph, rudder_deg, thruster, pods)
var widgets: Array = []
var owner_of := {}                # touch index -> widget
var link_pods := true
var font: Font
var u := 100.0                    # layout unit in pixels


class Widget:
	var rect := Rect2()
	var tc: TouchControls
	func press(_p: Vector2) -> void: pass
	func drag(_p: Vector2) -> void: pass
	func release() -> void: pass
	func draw() -> void: pass
	func double_tap() -> void: pass


class Wheel extends Widget:
	var centre := Vector2.ZERO
	var radius := 100.0
	var angle := 0.0              # wheel rotation, rad, + = starboard
	var _last := 0.0
	func press(p: Vector2) -> void:
		_last = (p - centre).angle()
	func drag(p: Vector2) -> void:
		var a := (p - centre).angle()
		angle += wrapf(a - _last, -PI, PI)
		_last = a
		var lim := TAU * WHEEL_TURNS
		angle = clampf(angle, -lim, lim)
		tc.trial.rudder_deg = angle / lim * 35.0
		tc.trial.sim.autopilot = false
	func double_tap() -> void:
		angle = 0.0
		tc.trial.rudder_deg = 0.0
	func sync() -> void:
		angle = tc.trial.rudder_deg / 35.0 * TAU * WHEEL_TURNS
	func draw() -> void:
		var c := centre
		var r := radius
		tc.draw_circle(c, r * 1.08, Color(0, 0, 0, 0.25))
		var rim := Color(0.86, 0.87, 0.9)
		var spoke := Color(0.7, 0.72, 0.76)
		tc.draw_arc(c, r * 0.86, 0, TAU, 64, rim, r * 0.14, true)
		tc.draw_arc(c, r * 0.86, 0, TAU, 64, Color(0.3, 0.32, 0.36), 2.0, true)
		for k in 6:
			var a := angle + k * TAU / 6.0 - PI / 2.0
			var d := Vector2(cos(a), sin(a))
			tc.draw_line(c + d * r * 0.2, c + d * r * 0.8, spoke, r * 0.07, true)
			if k == 0:  # king spoke handle, marked so you can see how far the wheel is turned
				tc.draw_line(c + d * r * 0.93, c + d * r * 1.12, Color(0.95, 0.65, 0.15), r * 0.12, true)
			else:
				tc.draw_line(c + d * r * 0.93, c + d * r * 1.08, spoke, r * 0.1, true)
		tc.draw_circle(c, r * 0.22, Color(0.25, 0.27, 0.3))
		tc.draw_circle(c, r * 0.14, rim)
		# rudder angle indicator above the wheel: order (outline) and actual (filled)
		var gc := c + Vector2(0, -r * 1.42)
		var gr := r * 0.95
		var a0 := -PI / 2 - deg_to_rad(45)
		var a1 := -PI / 2 + deg_to_rad(45)
		tc.draw_arc(gc, gr, a0, -PI / 2, 24, Color(0.85, 0.15, 0.15, 0.8), r * 0.1)
		tc.draw_arc(gc, gr, -PI / 2, a1, 24, Color(0.1, 0.75, 0.25, 0.8), r * 0.1)
		var act := rad_to_deg(tc.trial.sim.rudder)
		for pair in [[tc.trial.rudder_deg, Color(1, 1, 1, 0.55), 0.03], [act, Color.WHITE, 0.05]]:
			var ang := -PI / 2 + deg_to_rad(pair[0] * 45.0 / 35.0)
			var d := Vector2(cos(ang), sin(ang))
			tc.draw_line(gc + d * gr * 0.55, gc + d * gr * 1.12, pair[1], r * pair[2], true)
		tc.text(gc + Vector2(0, -gr * 1.18), "RUDDER %s%d°" % ["S " if act > 0.5 else ("P " if act < -0.5 else ""), absi(roundi(act))], r * 0.2)


class Lever extends Widget:
	## Vertical lever, -1 (bottom) .. 1 (top). Used for the throttle and each pod's thrust.
	var value := 0.0
	var actual := 0.0
	var label := "THROTTLE"
	var notches := true
	var on_change: Callable
	func _to_value(p: Vector2) -> float:
		var t := (rect.get_center().y - p.y) / (rect.size.y * 0.5 - rect.size.x * 0.25)
		var v := clampf(t, -1.0, 1.0)
		if absf(v) < DEAD:
			v = 0.0
		return v
	func press(p: Vector2) -> void:
		drag(p)
	func drag(p: Vector2) -> void:
		value = _to_value(p)
		on_change.call(value)
	func double_tap() -> void:
		value = 0.0
		on_change.call(value)
	func draw() -> void:
		var r := rect
		var w := r.size.x
		var mid := r.get_center()
		var travel := r.size.y * 0.5 - w * 0.25
		tc.draw_rect(Rect2(r.position + Vector2(w * 0.08, 0), Vector2(w * 0.84, r.size.y)), Color(0, 0, 0, 0.3))
		# slot, ahead half green, astern half red
		var sw := w * 0.14
		tc.draw_rect(Rect2(mid.x - sw / 2, mid.y - travel, sw, travel), Color(0.1, 0.55, 0.25, 0.8))
		tc.draw_rect(Rect2(mid.x - sw / 2, mid.y, sw, travel), Color(0.6, 0.15, 0.12, 0.8))
		if notches:
			var names := {1.0: "FULL", 0.5: "HALF", 0.25: "SLOW", 0.0: "STOP", -0.25: "SLOW", -0.5: "HALF", -1.0: "FULL"}
			for k in names:
				var y: float = mid.y - k * travel
				tc.draw_line(Vector2(mid.x - w * 0.3, y), Vector2(mid.x + w * 0.3, y), Color(1, 1, 1, 0.5), 2.0)
				tc.text(Vector2(r.position.x - w * 0.05, y + w * 0.06), names[k], w * 0.17, HORIZONTAL_ALIGNMENT_RIGHT)
		else:
			tc.draw_line(Vector2(mid.x - w * 0.3, mid.y), Vector2(mid.x + w * 0.3, mid.y), Color(1, 1, 1, 0.6), 2.0)
		# actual engine level (lags the lever while the engine spools)
		var ay := mid.y - actual * travel
		tc.draw_rect(Rect2(mid.x + w * 0.34, minf(ay, mid.y), w * 0.08, absf(ay - mid.y)), Color(1, 0.85, 0.3, 0.9))
		# handle
		var hy := mid.y - value * travel
		var hr := Rect2(mid.x - w * 0.42, hy - w * 0.17, w * 0.84, w * 0.34)
		tc.draw_rect(hr, Color(0.92, 0.93, 0.95))
		tc.draw_rect(Rect2(hr.position + Vector2(0, hr.size.y * 0.42), Vector2(hr.size.x, hr.size.y * 0.16)),
				Color(0.95, 0.65, 0.15))
		tc.text(Vector2(mid.x, r.position.y - w * 0.12), label, w * 0.19)
		tc.text(Vector2(mid.x, r.end.y + w * 0.3), ("AHEAD %d%%" if value >= 0.0 else "ASTERN %d%%") % absi(roundi(value * 100)), w * 0.17)


class Thruster extends Widget:
	## Horizontal slider for tunnel thrusters; springs back to zero when released.
	var value := 0.0
	func press(p: Vector2) -> void:
		drag(p)
	func drag(p: Vector2) -> void:
		var t := (p.x - rect.get_center().x) / (rect.size.x * 0.5 - rect.size.y * 0.5)
		value = clampf(t, -1.0, 1.0)
		if absf(value) < 0.08:
			value = 0.0
		tc.trial.thruster = value
	func release() -> void:
		value = 0.0
		tc.trial.thruster = 0.0
	func draw() -> void:
		var r := rect
		var h := r.size.y
		var mid := r.get_center()
		var travel := r.size.x * 0.5 - h * 0.5
		tc.draw_rect(r, Color(0, 0, 0, 0.3))
		tc.draw_rect(Rect2(mid.x - travel, mid.y - h * 0.07, 2 * travel, h * 0.14), Color(0.35, 0.37, 0.4))
		tc.text(Vector2(mid.x - travel + h * 0.2, mid.y + h * 0.12), "◀ PORT", h * 0.26, HORIZONTAL_ALIGNMENT_LEFT)
		tc.text(Vector2(mid.x + travel - h * 0.2, mid.y + h * 0.12), "STBD ▶", h * 0.26, HORIZONTAL_ALIGNMENT_RIGHT)
		var hx := mid.x + value * travel
		tc.draw_circle(Vector2(hx, mid.y), h * 0.38, Color(0.92, 0.93, 0.95))
		tc.draw_circle(Vector2(hx, mid.y), h * 0.16, Color(0.95, 0.65, 0.15))
		tc.text(Vector2(mid.x, r.position.y - h * 0.15), "BOW THRUSTER", h * 0.26)


class PodDial extends Widget:
	## Spin to set the direction the pod pushes the ship (0 = ahead, clockwise from above).
	var centre := Vector2.ZERO
	var radius := 80.0
	var index := 0
	var dir_deg := 0.0
	var actual_deg := 0.0
	var power := 0.0
	func press(p: Vector2) -> void:
		drag(p)
	func drag(p: Vector2) -> void:
		var d := p - centre
		if d.length() < radius * 0.15:
			return
		var a := rad_to_deg(atan2(d.x, -d.y))
		a = snappedf(a, 5.0)
		tc.set_pod_dir(index, a)
	func double_tap() -> void:
		tc.set_pod_dir(index, 0.0)
	func draw() -> void:
		var c := centre
		var r := radius
		tc.draw_circle(c, r * 1.05, Color(0, 0, 0, 0.3))
		tc.draw_arc(c, r, 0, TAU, 64, Color(0.86, 0.87, 0.9), r * 0.08, true)
		for k in 36:
			var a := k * TAU / 36.0
			var d := Vector2(sin(a), -cos(a))
			var l := 0.16 if k % 9 == 0 else 0.07
			tc.draw_line(c + d * r * (0.96 - l), c + d * r * 0.96, Color(1, 1, 1, 0.7), 2.0, true)
		# small ship outline, bow up, so the dial reads as a plan view of the hull
		var hull := PackedVector2Array([c + Vector2(0, -r * 0.42), c + Vector2(r * 0.17, -r * 0.18),
				c + Vector2(r * 0.17, r * 0.34), c + Vector2(-r * 0.17, r * 0.34), c + Vector2(-r * 0.17, -r * 0.18)])
		tc.draw_colored_polygon(hull, Color(1, 1, 1, 0.18))
		hull.append(hull[0])
		tc.draw_polyline(hull, Color(1, 1, 1, 0.6), 2.0, true)
		# actual pod direction (pod lags while it slews) and ordered direction with thrust arrow
		var dd := Vector2(sin(deg_to_rad(actual_deg)), -cos(deg_to_rad(actual_deg)))
		tc.draw_line(c + dd * r * 0.5, c + dd * r * 0.9, Color(1, 0.85, 0.3), r * 0.07, true)
		var od := Vector2(sin(deg_to_rad(dir_deg)), -cos(deg_to_rad(dir_deg)))
		var tip := c + od * r * 0.96
		tc.draw_line(c, tip, Color(0.95, 0.65, 0.15), r * 0.06, true)
		tc.draw_circle(tip, r * 0.13, Color(0.95, 0.65, 0.15))
		if absf(power) > 0.02:  # arrow shows which way the ship is being pushed
			var pd := od * signf(power)
			var p0 := c + pd * r * 0.45
			var p1 := c + pd * r * (0.45 + 0.4 * absf(power))
			var n := Vector2(-pd.y, pd.x)
			tc.draw_line(p0, p1, Color(0.3, 1.0, 0.5), r * 0.08, true)
			tc.draw_colored_polygon(PackedVector2Array([p1 + pd * r * 0.16, p1 + n * r * 0.1, p1 - n * r * 0.1]),
					Color(0.3, 1.0, 0.5))
		tc.text(c + Vector2(0, r * 1.32), "%03d°" % int(wrapf(dir_deg, 0.0, 360.0)), r * 0.24)


class HornButton extends Widget:
	func press(_p: Vector2) -> void:
		tc.trial.audio.set_horn(true)
		tc.queue_redraw()
	func release() -> void:
		tc.trial.audio.set_horn(false)
		tc.queue_redraw()
	func draw() -> void:
		var on: bool = tc.trial.audio._horn_on
		var c := rect.get_center()
		var r := rect.size.x * 0.5
		tc.draw_circle(c, r, Color(1.0, 0.62, 0.16, 0.9) if on else Color(0.04, 0.08, 0.12, 0.6))
		tc.draw_arc(c, r, 0, TAU, 40, Color(1, 1, 1, 0.35), 2.0, true)
		tc.text(c + Vector2(0, r * 0.18), "HORN", r * 0.42)


class TapButton extends Widget:
	var label := ""
	var on_tap: Callable
	var lit := func() -> bool: return false
	func press(_p: Vector2) -> void:
		on_tap.call()
	func draw() -> void:
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(1.0, 0.62, 0.16, 0.9) if lit.call() else Color(0.04, 0.08, 0.12, 0.6)
		sb.set_corner_radius_all(int(rect.size.y * 0.5))
		sb.border_color = Color(1, 1, 1, 0.35)
		sb.set_border_width_all(2)
		sb.anti_aliasing = true
		tc.draw_style_box(sb, rect)
		tc.text(rect.get_center() + Vector2(0, rect.size.y * 0.13), label, rect.size.y * 0.34)


var wheel: Wheel
var throttle: Lever
var thruster: Thruster
var dials: Array = []
var pod_levers: Array = []
var _last_tap := {}               # widget -> time of the last press, for double taps


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	font = ThemeDB.fallback_font
	get_viewport().size_changed.connect(build)


## Rebuild the controls for the current ship and screen size.
func build() -> void:
	widgets.clear()
	owner_of.clear()
	dials.clear()
	pod_levers.clear()
	wheel = null
	throttle = null
	thruster = null
	var vs := get_viewport_rect().size
	u = minf(vs.y, vs.x * 0.56) / 5.0
	var sim = trial.sim
	var has_rudder := false
	var has_tunnel := false
	var pods: Array = []
	var n := 0
	for q in sim.propulsors:
		match q.kind:
			VesselSim.Kind.AZIMUTH:
				pods.append([q.y, n])
				n += 1
			VesselSim.Kind.TUNNEL:
				has_tunnel = true
			_:
				has_rudder = true
	pods.sort_custom(func(a, b): return a[0] < b[0])   # port pod on the left of the screen
	trial.pod_dir.resize(n)
	trial.pod_power.resize(n)
	var pad := u * 0.35
	if pods.is_empty() or has_rudder:
		wheel = Wheel.new()
		wheel.radius = u * 0.95
		wheel.centre = Vector2(pad + wheel.radius * 1.15, vs.y - pad - wheel.radius * 1.15)
		wheel.rect = Rect2(wheel.centre - Vector2.ONE * wheel.radius * 1.25, Vector2.ONE * wheel.radius * 2.5)
		_add(wheel)
		wheel.sync()
		throttle = Lever.new()
		throttle.rect = Rect2(vs.x - pad - u * 0.75, vs.y - pad - u * 0.4 - u * 2.6, u * 0.75, u * 2.6)
		throttle.value = trial.telegraph
		throttle.on_change = func(v): trial.telegraph = v
		_add(throttle)
	if not pods.is_empty():
		var single := pods.size() == 1
		for i in pods.size():
			var right := i == pods.size() - 1 and not single
			var d := PodDial.new()
			d.index = pods[i][1]
			d.radius = u * 0.8
			var lv := Lever.new()
			lv.notches = false
			lv.label = ("PORT" if i == 0 and not single else ("STBD" if right else "POD")) + " POD"
			lv.rect = Rect2(0, vs.y - pad - u * 0.4 - u * 2.3, u * 0.62, u * 2.3)
			var dial_y := vs.y - pad - u * 1.3
			if right:   # starboard unit mirrored: lever at the screen edge, dial inside it
				lv.rect.position.x = vs.x - pad - lv.rect.size.x
				d.centre = Vector2(lv.rect.position.x - u * 0.35 - d.radius, dial_y)
			else:
				lv.rect.position.x = pad + u * 0.5
				d.centre = Vector2(lv.rect.end.x + u * 0.35 + d.radius, dial_y)
			d.rect = Rect2(d.centre - Vector2.ONE * d.radius * 1.2, Vector2.ONE * d.radius * 2.4)
			var idx: int = pods[i][1]
			lv.on_change = func(v): set_pod_power(idx, v)
			lv.value = trial.pod_power[idx] if trial.pod_power[idx] != null else 0.0
			d.dir_deg = trial.pod_dir[idx] if trial.pod_dir[idx] != null else 0.0
			_add(d)
			_add(lv)
			dials.append(d)
			pod_levers.append(lv)
		if pods.size() > 1:
			var lb := TapButton.new()
			lb.label = "LINK"
			var ly := vs.y - pad - (u * 1.6 if has_tunnel else u * 0.5)
			lb.rect = Rect2(vs.x * 0.5 - u * 0.55, ly, u * 1.1, u * 0.45)
			lb.on_tap = func(): link_pods = not link_pods
			lb.lit = func() -> bool: return link_pods
			_add(lb)
	for i in n:
		if trial.pod_dir[i] == null:
			trial.pod_dir[i] = 0.0
			trial.pod_power[i] = 0.0
	if has_tunnel:
		thruster = Thruster.new()
		var w := u * 3.0
		thruster.rect = Rect2(vs.x * 0.5 - w / 2, vs.y - pad - u * 0.55, w, u * 0.55)
		_add(thruster)
	# horn: round button under the top buttons, held down to sound
	var horn := HornButton.new()
	horn.rect = Rect2(vs.x - pad - u * 0.75, pad * 0.6 + u * 0.55, u * 0.75, u * 0.75)
	_add(horn)
	# top-right buttons: camera, ship, time
	var bw := u * 0.95
	var bh := u * 0.42
	var x := vs.x - pad - bw
	for spec in [["VIEW", "camera_pressed"], ["SHIP", "ship_pressed"], ["TIME", "time_pressed"], ["MENU", "menu_pressed"]]:
		var b := TapButton.new()
		b.label = spec[0]
		b.rect = Rect2(x, pad * 0.6, bw, bh)
		var sig: String = spec[1]
		b.on_tap = func(): emit_signal(sig)
		_add(b)
		x -= bw + u * 0.12
	queue_redraw()


func _add(w: Widget) -> void:
	w.tc = self
	widgets.append(w)


func set_pod_dir(index: int, deg: float) -> void:
	for d in dials:
		if d.index == index or link_pods:
			d.dir_deg = deg
			trial.pod_dir[d.index] = deg


func set_pod_power(index: int, v: float) -> void:
	for i in dials.size():
		var d = dials[i]
		if d.index == index or link_pods:
			trial.pod_power[d.index] = v
			pod_levers[i].value = v


## Keep the widgets in step with keyboard changes and the live engine state.
func refresh() -> void:
	var sim = trial.sim
	if throttle:
		throttle.value = trial.telegraph
		var lv := 0.0
		for q in sim.propulsors:
			if q.kind != VesselSim.Kind.TUNNEL and q.kind != VesselSim.Kind.AZIMUTH:
				lv = q.level
				break
		throttle.actual = lv
	if wheel and not owner_of.values().has(wheel):
		wheel.sync()
	var n := 0
	var levels := {}
	var angles := {}
	for q in sim.propulsors:
		if q.kind == VesselSim.Kind.AZIMUTH:
			levels[n] = q.level
			angles[n] = rad_to_deg(q.angle)
			n += 1
	for i in dials.size():
		var d = dials[i]
		d.dir_deg = trial.pod_dir[d.index]
		d.power = trial.pod_power[d.index]
		# the sim pod is always driven forward; reverse lever = pod turned 180 degrees
		d.actual_deg = angles.get(d.index, 0.0) + (180.0 if d.power < 0.0 else 0.0)
		pod_levers[i].value = d.power
		pod_levers[i].actual = levels.get(d.index, 0.0) * (signf(d.power) if d.power != 0.0 else 1.0)
	queue_redraw()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	var idx := -1
	var pos := Vector2.ZERO
	var pressed := false
	var is_drag := false
	if event is InputEventScreenTouch:
		idx = event.index
		pos = event.position
		pressed = event.pressed
	elif event is InputEventScreenDrag:
		idx = event.index
		pos = event.position
		is_drag = true
	elif event.device == InputEvent.DEVICE_ID_EMULATION:
		return   # mouse events Godot synthesises from touches; the touch itself is handled above
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		idx = 0
		pos = event.position
		pressed = event.pressed
	elif event is InputEventMouseMotion and owner_of.has(0):
		idx = 0
		pos = event.position
		is_drag = true
	else:
		return
	if is_drag:
		if owner_of.has(idx):
			owner_of[idx].drag(pos)
			get_viewport().set_input_as_handled()
		return
	if pressed:
		for w in widgets:
			if w.rect.has_point(pos):
				owner_of[idx] = w
				var now := Time.get_ticks_msec()
				if now - int(_last_tap.get(w, -10000)) < 300:
					w.double_tap()
				else:
					w.press(pos)
				_last_tap[w] = now
				get_viewport().set_input_as_handled()
				queue_redraw()
				return
	elif owner_of.has(idx):
		owner_of[idx].release()
		owner_of.erase(idx)
		get_viewport().set_input_as_handled()


func _draw() -> void:
	for w in widgets:
		w.draw()


func text(at: Vector2, s: String, size: float, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var fs := int(maxf(size, 10.0))
	var w := font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var x := at.x - w / 2.0
	if align == HORIZONTAL_ALIGNMENT_LEFT:
		x = at.x
	elif align == HORIZONTAL_ALIGNMENT_RIGHT:
		x = at.x - w
	draw_string_outline(font, Vector2(x, at.y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 4, Color(0, 0, 0, 0.8))
	draw_string(font, Vector2(x, at.y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color.WHITE)
