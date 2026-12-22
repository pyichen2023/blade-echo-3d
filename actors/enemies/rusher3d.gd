extends EnemyBase3D
class_name Rusher3D
## 裂兵：追人 → 蓄势 0.5s → 直线突刺 → 收招

enum AiState { CHASE, WINDUP, LUNGE, RECOVER }

@export var move_speed := 3.3
@export var windup_time := 0.5
@export var lunge_speed := 15.0
@export var lunge_time := 0.20
@export var recover_time := 0.55
@export var attack_range := 2.7
@export var hit_damage := 12.0

var ai := AiState.CHASE
var _ai_t := 0.0
var _dir := Vector3.FORWARD
var hitbox: Hitbox3D
var _blade: MeshInstance3D
var _tele_ring: MeshInstance3D

func _init() -> void:
	max_hp = 55.0
	max_posture = 70.0
	posture_regen = 18.0
	body_radius = 0.42
	body_height = 1.0
	body_color = Color("#ff6b6b")
	reward_currency = 8
	role = Role.FLANKER          # 高威胁：绕到玩家背后出手

func model_file() -> String:
	return "chr_rusher.glb"

func _add_extra_visual() -> void:
	_blade = MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = Vector3(0.1, 0.1, 1.3)
	_blade.mesh = b
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(1.0, 0.85, 0.85)
	m.emission_enabled = true
	m.emission = Color(1.0, 0.5, 0.5)
	m.emission_energy_multiplier = 0.7
	_blade.material_override = m
	_blade.position = Vector3(0.35, 0.7, 0.75)
	_body.add_child(_blade)

func want_anim() -> Array:
	match ai:
		AiState.CHASE:
			if Vector3(velocity.x, 0.0, velocity.z).length() > 0.4:
				return ["run", 1.0]
			return super.want_anim()
		AiState.WINDUP:
			return ["windup", 0.5 / maxf(0.1, windup_time), _ai_t <= 0.05]
		AiState.LUNGE:
			return ["lunge", 0.20 / maxf(0.05, lunge_time), _ai_t <= 0.04]
		AiState.RECOVER:
			return ["recover", 0.55 / maxf(0.1, recover_time), _ai_t <= 0.04]
	return super.want_anim()

func _setup_ai() -> void:
	hitbox = Hitbox3D.new()
	hitbox.attack_mask = 16
	add_child(hitbox)
	hitbox.deactivate()

func _ai(delta: float) -> void:
	var p := get_tree().get_first_node_in_group("player") as Node3D
	if p == null:
		return
	var to_p: Vector3 = p.global_position - global_position
	to_p.y = 0.0
	if to_p.length() > 0.01:
		_dir = to_p.normalized()
	if _dir.length() > 0.01:
		rotation.y = atan2(_dir.x, _dir.z)
	var dist := to_p.length()
	match ai:
		AiState.CHASE:
			# 编队移动：绕后单位先绕到玩家背后，再找机会出手
			velocity = _squad_move(p, to_p, dist) * move_speed * speed_mult
			if _wants_attack(p, to_p, dist, attack_range) and _flank_ok(p, to_p) and _take_token():
				ai = AiState.WINDUP
				_ai_t = 0.0
			elif _token and not _wants_attack(p, to_p, dist, attack_range):
				_release_token()
		AiState.WINDUP:
			velocity = Vector3.ZERO
			_ai_t += delta
			if _ai_t >= windup_time:
				ai = AiState.LUNGE
				_ai_t = 0.0
				hitbox.prepare({
					"damage": hit_damage * dmg_mult, "knockback": 42.0, "hitstop": 0.06, "trauma": 0.28,
					"reach": 0.0, "radius": 0.85, "heavy": false, "posture": 0.0, "stagger": 0.0,
				}, _dir, self)
				hitbox.position = Vector3(0, 0.5, 0)
				hitbox.activate()
		AiState.LUNGE:
			velocity = _dir * lunge_speed * speed_mult
			_ai_t += delta
			hitbox.sweep_now()
			if _ai_t >= lunge_time:
				hitbox.deactivate()
				ai = AiState.RECOVER
				_ai_t = 0.0
		AiState.RECOVER:
			velocity = Vector3.ZERO
			_ai_t += delta
			if _ai_t >= recover_time:
				_release_token()
				ai = AiState.CHASE
				_ai_t = 0.0
	# 蓄势预警
	var wind := ai == AiState.WINDUP
	if _blade != null:
		_blade.visible = true
		_blade.position = Vector3(0.35, 0.7, 0.75 if not wind else 0.45)
	if _mat != null and wind:
		_mat.emission = Color(1.0, 0.35, 0.3)
		_mat.emission_energy_multiplier = 1.2
	elif _mat != null:
		_mat.emission = _emission_from
		_mat.emission_energy_multiplier = _emission_energy_from

func _post_hurt(_info: Dictionary) -> void:
	if ai == AiState.WINDUP or ai == AiState.LUNGE:
		hitbox.deactivate()
		_release_token()
		ai = AiState.RECOVER
		_ai_t = 0.0

func on_parried() -> void:
	hitbox.deactivate()
	_release_token()
	ai = AiState.RECOVER
	_ai_t = 0.0
	super.on_parried()

func _die() -> void:
	hitbox.deactivate()
	_release_token()
	super._die()
