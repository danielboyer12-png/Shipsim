extends SceneTree
func _init() -> void:
	var w := WorldData.new()
	var ok := w.open("res://world/world_1m.swld", "res://world/coast_15s.swld")
	print("open ", ok, " coast ", w.has_coast)
	var pts := {"Kingston Harbour": Vector2(-76.80, 17.95), "Mid Atlantic": Vector2(-40.0, 30.0), "Mariana Trench": Vector2(142.2, 11.35), "Dover Strait": Vector2(1.4, 51.0), "Mont Blanc": Vector2(6.865, 45.832), "Lake Superior": Vector2(-87.5, 47.6), "Port of Rotterdam approach": Vector2(3.9, 51.98)}
	for k in pts:
		var t := Time.get_ticks_usec()
		var s := w.sample(pts[k].x, pts[k].y)
		print("%-28s ground %8.1f m  surface %6.1f  class %d  depth %7.1f  (%d us)" % [k, s.x, s.y, int(s.z), w.depth_at(pts[k].x, pts[k].y), Time.get_ticks_usec() - t])
	quit()
