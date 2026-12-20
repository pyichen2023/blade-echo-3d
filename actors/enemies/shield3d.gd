extends EnemyBase3D
class_name Shield3D
## 铁盾卫：正面只受 15% 伤害，重击/弹反破防

@export var move_speed := 1.7
@export var attack_range := 1.6
@export var windup_time := 0.6
@export var recover_time := 0.8
@export var hit_damage := 15.0
@export var guard_break_time := 2.2

var guard_broken_t := 0.0
var _face := Vector3.FORWARD
var _swing := 0.0
var _t := 0.0
var _swing_done := false
var hitbox: Hitbox3D
var _shield: MeshInstance3D
var _shield_mat: StandardMaterial3D

func _init() -> void:
	max_hp = 110.0
	max_posture = 90.0
	posture_regen = 10.0
	body_radius = 0.55
	body_height = 1.25
	body_color = Color("#8fa8c8")

func _add_extra_visual() -> void:
	_shield = MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = Vector3(1.0, 1.1, 0.14)
	_shield.mesh = b
	_shield_mat = StandardMaterial3D.new()
	_shield_mat.albedo_color = Color("#dbe9ff")
	_shield_mat.emission_enabled = true
	_shield_mat.emission = Color(0.6, 0.75, 1.0)
	_shield_mat.emission_energy_multiplier = 0.6
	_shield.material_override = _shield_mat
	_shield.position = Vector3(0, 0.85, 0.62)
	_body.add_child(_shield)

func _setup_ai() -> void:
	hitbox = Hitbox3D.new()
	hitbox.attack_mask = 16
	add_child(hitbox)
	hitbox.deactivate()

func _guard_mult(info: Dictionary) -> float:
	if guard_broken_t > 0.0:
		return 1.0
	var from: Vector3 = info.dir
	var frontal := (-from).dot(_face) > 0.25
	if not frontal:
		return 1.0
	return 0.15 if not bool(info.get("heavy", false)) else 0.6

func _post_hurt(info: Dictionary) -> void:
	if guard_broken_t > 0.0:
		return
	var from: Vector3 = info.dir
	if (-from).dot(_face) > 0.25 and bool(info.get("heavy", false)):
		_break_guard()

func _break_guard() -> void:
	guard_broken_t = guard_break_time
	stagger_t = maxf(stagger_t, 0.5)
	Fx.ring(global_position, body_radius + 2.6, Color(0.8, 0.95, 1.0), 0.34, 0.14)
	Juice.hitstop(0.08)
	Juice.add_trauma(0.25)
	Audio.play("break", 0.1, -4.0)

func on_parried() -> void:
	_break_guard()
	super.on_parried()

func _physics_process(delta: float) -> void:
	guard_broken_t = maxf(0.0, guard_broken_t - delta)
	if _shield_mat != null:
		_shield_mat.albedo_color = Color("#dbe9ff") if guard_broken_t <= 0.0 else Color("#5b6a7c")
		_shield.visible = guard_broken_t <= 0.0
	super._physics_process(delta)

func _ai(delta: float) -> void:
	var p := get_tree().get_first_node_in_group("player") as Node3D
	if p == null:
		return
	var to_p: Vector3 = p.global_position - global_position
	to_p.y = 0.0
	if to_p.length() > 0.01:
		_face = to_p.normalized()
		rotation.y = atan2(_face.x, _face.z)
	if _swing > 0.0:
		_t -= delta
		_swing = _t
		velocity = Vector3.ZERO
		if not _swing_done and _t <= windup_time + 0.12:
			_swing_done = true
			hitbox.prepare({
				"damage": hit_damage, "knockback": 60.0, "hitstop": 0.07, "trauma": 0.3,
				"reach": 1.3, "radius": 1.2, "heavy": true, "posture": 0.0, "stagger": 0.0,
			}, _face, self)
			hitbox.activate()
			Fx.slash(global_position, _face, 140.0, 2.2, true)
		if _t <= 0.0:
			_swing = 0.0
			hitbox.deactivate()
			stagger_t = recover_time * 0.4
		return
	velocity = _face * move_speed
	if to_p.length() < attack_range:
		_swing = windup_time + 0.22
		_t = _swing
		_swing_done = false

func _die() -> void:
	hitbox.deactivate()
	super._die()
