class_name Waves
extends RefCounted














const G:= 9.81
const STEEP:= 0.6




const SET:= [
	[255.0, 96.0, 0.46, 0.0],
	[232.0, 57.0, 0.3, 1.7],
	[283.0, 34.0, 0.19, 4.1],
	[208.0, 19.0, 0.1, 2.3],
	[262.0, 9.7, 0.05, 5.5],
	[248.0, 165.0, 0.3, 3.0],
]
const EXP:= [0.35, 0.0, -0.3, -0.5, -0.6, 0.9]
const NW:= 6

static var _ready:= false
static var dirs: Array[Vector2] = []
static var ks:= PackedFloat32Array()
static var omegas:= PackedFloat32Array()
static var amps:= PackedFloat32Array()
static var phases:= PackedFloat32Array()
static var decay:= PackedFloat32Array()
static var _amp_sea:= -1.0
static var _amp_now:= PackedFloat32Array()



static func amps_for(sea: float) -> PackedFloat32Array:
	_ensure()
	if absf(sea - _amp_sea) < 1.0e-05:
		return _amp_now
	_amp_sea = sea
	_amp_now.resize(NW)
	for i in NW:
		var g:= sea * pow(maxf(sea, 0.3), EXP[i])
		if i == 5:
			g *= smoothstep(0.8, 2.2, sea)
		_amp_now[i] = amps[i] * g
	return _amp_now


static func hs(sea: float) -> float:
	var a:= amps_for(sea)
	var v:= 0.0
	for i in NW:
		v += a[i] * a[i] * 0.5
	return 4.0 * sqrt(v)


static func sea_for_hs(h: float) -> float:
	var lo:= 0.0
	var hi:= 8.0
	for k in 30:
		var m:= 0.5 * (lo + hi)
		if hs(m) < h:
			lo = m
		else:
			hi = m
	return 0.5 * (lo + hi)


static func peak_period(sea: float) -> float:
	var a:= amps_for(sea)
	var best:= 0
	for i in NW:
		if a[i] > a[best]:
			best = i
	return TAU / omegas[best]


static var o_h:= 0.0
static var o_grad:= Vector2.ZERO
static var o_grad_d:= Vector2.ZERO
static var o_vz:= 0.0
static var o_vel:= Vector2.ZERO

static func _ensure() -> void:
	if _ready:
		return
	for w in SET:
		var a:= deg_to_rad(w[0])
		dirs.append(Vector2(sin(a), -cos(a)))
		var k:= TAU / float(w[1])
		ks.append(k)
		omegas.append(sqrt(G * k))
		amps.append(w[2])
		phases.append(w[3])
		decay.append(exp(-k * 1.6))
	_ready = true


static func height(p: Vector2, t: float, sea: float) -> float:
	_ensure()
	var q:= _undisplace(p, t, sea)
	var am:= amps_for(sea)
	var h:= 0.0
	for i in NW:
		h += am[i] * sin(ks[i] * dirs[i].dot(q) - omegas[i] * t + phases[i])
	return h

static func _undisplace(p: Vector2, t: float, sea: float) -> Vector2:
	var d:= Vector2.ZERO
	var am:= amps_for(sea)
	for i in NW:
		var th:= ks[i] * dirs[i].dot(p) - omegas[i] * t + phases[i]
		d += dirs[i] * (STEEP * am[i] * cos(th))
	return p - d


static func sample(p: Vector2, t: float, sea: float) -> void:
	_ensure()
	var q:= _undisplace(p, t, sea)
	var h:= 0.0
	var g:= Vector2.ZERO
	var gd:= Vector2.ZERO
	var vz:= 0.0
	var vel:= Vector2.ZERO
	var am:= amps_for(sea)
	for i in NW:
		var a:= am[i]
		var th:= ks[i] * dirs[i].dot(q) - omegas[i] * t + phases[i]
		var s:= sin(th)
		var c:= cos(th)
		h += a * s
		var sl:= dirs[i] * (a * ks[i] * c)
		g += sl
		gd += sl * decay[i]
		vz -= a * omegas[i] * c
		vel += dirs[i] * (a * omegas[i] * s * decay[i])
	o_h = h
	o_grad = g
	o_grad_d = gd
	o_vz = vz
	o_vel = vel



static func sample_hull_load(p: Vector2, t: float, sea: float) -> Vector4:
	_ensure()
	var q:= _undisplace(p, t, sea)
	var am:= amps_for(sea)
	var h:= 0.0
	var vz:= 0.0
	var gradient:= Vector2.ZERO
	for i in NW:
		var a:= am[i]
		var th:= ks[i] * dirs[i].dot(q) - omegas[i] * t + phases[i]
		var c:= cos(th)
		h += a * sin(th)
		vz -= a * omegas[i] * c
		gradient += (dirs[i] * (a * ks[i] * c)) * decay[i]
	return Vector4(h, vz, gradient.x, gradient.y)


static func shader_a(sea:= 1.0) -> Array:
	var am:= amps_for(sea)
	var out:= []
	for i in NW:
		out.append(Vector4(dirs[i].x, dirs[i].y, ks[i], am[i]))
	return out

static func shader_b() -> Array:
	_ensure()
	var out:= []
	for i in dirs.size():
		out.append(Vector4(omegas[i], phases[i], 0.0, 0.0))
	return out
