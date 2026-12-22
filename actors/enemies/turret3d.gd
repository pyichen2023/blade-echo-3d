extends EnemyBase3D
class_name Turret3D
## 镜傀儡：不动的炮台，蓄力后打出环形弹幕。必须绕开弹幕贴近拆掉。

enum AiState { IDLE, CHARGE, FIRE }

@export var fire_interval := 2.0
@export var charge_time := 0.75
@export var ring_count := 8
@export var bullet_speed := 5.0
@export var bullet_damage := 9.0

var ai := AiState.IDLE
var _ai_t := 0.0
var _cool := 0.0
var _glow: MeshInstance3D
var _glow_mat: StandardMaterial3D

func _init() -> void:
	max_hp = 70.0
	max_posture = 80.0
	posture_regen = 12.0
	body_radius = 0.55
	body_height = 1.5
	body_color = Color("#7be3d0")
	reward_currency = 12
	bar_width = 1.5
	role = Role.STATIC

func model_file() -> String:
	return "chr_turret.glb"

func _add_extra_visual() -> void:
	_glow = MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.26
	s.height = 0.52
	_glow.mesh = s
	_glow_mat = StandardMaterial3D.new()
	_glow_mat.albedo_color = Color(1, 1, 1)
	_glow_mat.emission_enabled = true
	_glow_mat.emission = Color(0.6, 1.0, 0.92)
	_glow_mat.emission_energy_multiplier = 0.8
	_glow.material_override = _glow_mat
	_glow.position = Vector3(0, 1.25, 0)
	_body.add_child(_glow)

func _bind_model(mats: Dictionary) -> void:
	super._bind_model(mats)
	if mats.has("Core") and mats["Core"] is StandardMaterial3D:
		_glow_mat = mats["Core"]

func want_anim() -> Array:
	if ai == AiState.CHARGE:
		return ["cast", 0.6 / maxf(0.1, charge_time), _ai_t <= 0.05]
	if ai == AiState.FIRE:
		return ["shoot", 1.0, _ai_t <= 0.04]
	return super.want_anim()

func _setup_ai() -> void:
	_cool = fire_interval * randf_range(0.4, 0.9)

func _ai(delta: float) -> void:
	velocity = Vector3.ZERO
	match ai:
		AiState.IDLE:
			_cool -= delta
			if _glow_mat != null:
				_glow_mat.emission_energy_multiplier = 0.6 + 0.25 * sin(Time.get_ticks_msec() * 0.004)
			if _cool <= 0.0:
				ai = AiState.CHARGE
				_ai_t = 0.0
		AiState.CHARGE:
			_ai_t += delta
			if _glow_mat != null:
				_glow_mat.emission = Color(1.0, 0.55, 0.4)
				_glow_mat.emission_energy_multiplier = 0.8 + 1.8 * clampf(_ai_t / charge_time, 0.0, 1.0)
			if _ai_t >= charge_time:
				_fire_ring()
				ai = AiState.FIRE
				_ai_t = 0.0
		AiState.FIRE:
			_ai_t += delta
			if _ai_t >= 0.25:
				ai = AiState.IDLE
				_ai_t = 0.0
				_cool = fire_interval * (0.62 if _is_low_hp() else 1.0)
				if _glow_mat != null:
					_glow_mat.emission = Color(0.6, 1.0, 0.92)

func _fire_ring() -> void:
	Audio.play("shoot", 0.12, -5.0)
	Fx.ring(global_position, 2.2, Color(0.6, 1.0, 0.92), 0.26, 0.1)
	Juice.add_trauma(0.08)
	var base := randf() * TAU
	var count := ring_count + (4 if _is_low_hp() else 0)
	for i in count:
		var ang := base + TAU * float(i) / float(count)
		var dir := Vector3(cos(ang), 0.0, sin(ang))
		var b := Bullet3D.new()
		b.setup(dir, bullet_speed, {
			"damage": bullet_damage * dmg_mult, "knockback": 24.0, "hitstop": 0.015, "trauma": 0.0,
			"life": 4.2, "radius": 0.2, "color": Color(0.55, 1.0, 0.9), "from_player": false,
		})
		get_parent().add_child(b)
		b.global_position = global_position + dir * 0.7

func _post_hurt(_info: Dictionary) -> void:
	# 被打断蓄力：延后下一次开火（给玩家突进拆塔的回报）
	if ai == AiState.CHARGE and _ai_t < charge_time * 0.6:
		ai = AiState.IDLE
		_cool = 0.5
		_ai_t = 0.0
		if _glow_mat != null:
			_glow_mat.emission = Color(0.6, 1.0, 0.92)
			_glow_mat.emission_energy_multiplier = 0.7
