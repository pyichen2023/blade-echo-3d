extends EnemyBase3D
class_name Shooter3D
## 影弓手：保持距离，蓄势后扇形弹幕

@export var fire_interval := 1.9
@export var fan_count := 3
@export var fan_spread := 34.0
@export var bullet_speed := 6.0
@export var bullet_damage := 8.0
@export var want_range := 5.4
@export var move_speed := 2.0

var _fire_t := 0.0
var _tele := 0.0
var _aim := Vector3.FORWARD

func _init() -> void:
	max_hp = 48.0
	max_posture = 60.0
	posture_regen = 16.0
	body_radius = 0.4
	body_height = 1.0
	body_color = Color("#c86bff")

func _add_extra_visual() -> void:
	pass

func _setup_ai() -> void:
	_fire_t = fire_interval * randf_range(0.5, 1.0)

func _ai(delta: float) -> void:
	var p := get_tree().get_first_node_in_group("player") as Node3D
	if p != null:
		var to_p: Vector3 = p.global_position - global_position
		to_p.y = 0.0
		var dist := to_p.length()
		if dist > 0.01:
			_aim = to_p.normalized()
			rotation.y = atan2(_aim.x, _aim.z)
		var drift := Vector3.ZERO
		if dist < want_range * 0.65:
			drift = -_aim
		elif dist > want_range * 1.25:
			drift = _aim
		velocity = drift * move_speed
	if _tele > 0.0:
		_tele -= delta
		if _mat != null:
			_mat.emission = Color(1.0, 0.4, 0.4)
			_mat.emission_energy_multiplier = 1.4
		if _tele <= 0.0:
			_fire_fan()
			if _mat != null:
				_mat.emission = body_color * 0.4
				_mat.emission_energy_multiplier = 0.5
	else:
		_fire_t -= delta
		if _fire_t <= 0.0:
			_tele = 0.45
			_fire_t = fire_interval * randf_range(0.85, 1.2)

func _fire_fan() -> void:
	Audio.play("shoot", 0.12, -6.0)
	var spread := deg_to_rad(fan_spread)
	for i in fan_count:
		var k := 0.0 if fan_count == 1 else float(i) / float(fan_count - 1) - 0.5
		var dir := _aim.rotated(Vector3.UP, -k * spread * float(fan_count - 1))
		var b := Bullet3D.new()
		b.setup(dir, bullet_speed, {
			"damage": bullet_damage, "knockback": 26.0, "hitstop": 0.02, "trauma": 0.05,
			"life": 3.2, "radius": 0.22, "color": Color(1.0, 0.45, 0.75), "from_player": false,
		})
		b.global_position = global_position + dir * 0.5
		get_parent().add_child(b)

func _post_hurt(_info: Dictionary) -> void:
	if _tele > 0.0:
		_tele = 0.0
		_fire_t = fire_interval * 0.6
