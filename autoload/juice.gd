extends Node
## 打击感统一入口：顿帧 / 慢动作 / 震屏 / 镜头 punch

var trauma := 0.0
var freeze := false          # 菜单 / 结算面板打开时冻结世界（Engine.time_scale = 0）
var _flash_energy := 0.0
var max_shake := 9.0
var _hitstop_until := 0.0
var _slowmo_until := 0.0
var _slowmo_scale := 1.0
var _last_real := 0.0
var _zoom_punch := 0.0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_last_real = _now()

func _now() -> float:
	return Time.get_ticks_msec() / 1000.0

func hitstop(duration: float) -> void:
	_hitstop_until = maxf(_hitstop_until, _now() + duration)

func slowmo(scale: float, duration: float) -> void:
	_slowmo_scale = scale
	_slowmo_until = _now() + duration

func add_hit_energy(_amount: float) -> void:
	pass   # 预留：连击/能量系统

func add_trauma(amount: float) -> void:
	trauma = clampf(trauma + amount, 0.0, 1.0)

func punch_zoom(amount: float) -> void:
	_zoom_punch = maxf(_zoom_punch, amount)

func get_zoom_punch() -> float:
	return _zoom_punch

func _process(_delta: float) -> void:
	var now := _now()
	var real_delta := now - _last_real
	_last_real = now
	var target := 1.0
	if freeze:
		target = 0.0
	elif now < _hitstop_until:
		target = 0.02
	elif now < _slowmo_until:
		target = _slowmo_scale
	Engine.time_scale = target
	trauma = maxf(0.0, trauma - real_delta * 1.6)
	_zoom_punch = maxf(0.0, _zoom_punch - real_delta * 5.0)

func shake_offset() -> Vector2:
	var amt := trauma * trauma * max_shake
	return Vector2(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0)) * amt
