extends Label3D
## 3D 伤害数字（始终朝向镜头）

var life := 0.62
var _t := 0.0
var _vy := 1.6

func setup(amount: float, heavy: bool, crit: bool = false) -> void:
	text = ("暴 " if crit else "") + str(int(round(amount)))
	font_size = 82 if crit else (64 if heavy else 46)
	pixel_size = 0.0055
	outline_size = 24 if crit else 20
	if crit:
		modulate = Color(1.0, 0.92, 0.4)
		outline_modulate = Color(0.45, 0.2, 0.0, 0.95)
	elif heavy:
		modulate = Color(1.0, 0.86, 0.35)
		outline_modulate = Color(0, 0, 0, 0.9)
	else:
		modulate = Color(0.95, 0.98, 1.0)
		outline_modulate = Color(0, 0, 0, 0.9)
	billboard = BaseMaterial3D.BILLBOARD_ENABLED
	no_depth_test = true
	if crit:
		life = 0.85

func _process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	var k := clampf(_t / life, 0.0, 1.0)
	position.y += _vy * delta
	_vy -= 1.6 * delta
	scale = Vector3.ONE * (1.4 - 0.4 * minf(k / 0.2, 1.0))
	modulate.a = 1.0 - maxf(0.0, (k - 0.55) / 0.45)
