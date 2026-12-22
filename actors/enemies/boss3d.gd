extends EnemyBase3D
class_name Boss3D
## Boss「镜渊」3D：三阶段

const P2_RATIO := 0.66
const P3_RATIO := 0.33

var phase := 1
var _act := ""
var _act_t := 0.0
var _cool := 1.4
var _step := 0
var _cycle := 0
var _dir := Vector3.FORWARD
var _spin := 0.0
var _hitbox: Hitbox3D
var _clones_done := false
var _sub_t := 0.0
var _dash_dir := Vector3.FORWARD
var _core: MeshInstance3D
var _core_mat: StandardMaterial3D

func _init() -> void:
	max_hp = 1500.0
	max_posture = 220.0
	posture_regen = 9.0
	body_radius = 0.95
	body_height = 2.1
	body_color = Color("#9d7bff")
	broken_time = 1.8
	bar_width = 3.0
	reward_currency = 120
	role = Role.ANCHOR

func model_file() -> String:
	return "chr_boss.glb"

func _add_extra_visual() -> void:
	_core = MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.35
	s.height = 0.7
	_core.mesh = s
	_core_mat = StandardMaterial3D.new()
	_core_mat.albedo_color = Color(1, 1, 1)
	_core_mat.emission_enabled = true
	_core_mat.emission = Color(0.9, 0.85, 1.0)
	_core_mat.emission_energy_multiplier = 1.5
	_core.material_override = _core_mat
	_core.position = Vector3(0, 1.1, 0)
	_body.add_child(_core)

func _bind_model(mats: Dictionary) -> void:
	super._bind_model(mats)
	if mats.has("Core") and mats["Core"] is StandardMaterial3D:
		_core_mat = mats["Core"]

func want_anim() -> Array:
	match _act:
		"":
			return ["idle", 1.0 + 0.18 * float(phase - 1)]     # 阶段越高转得越快
		"dash_windup":
			return ["dash_windup", 1.0, true]
		"dash":
			return ["dash_slash", 1.0, true]
		"teleport":
			return ["teleport", 1.0, true]
		"ring", "fan", "spiral", "clones":
			return ["cast", 1.0 / _speed_mult(), true]
	return super.want_anim()

func _setup_ai() -> void:
	_hitbox = Hitbox3D.new()
	_hitbox.attack_mask = 16
	add_child(_hitbox)
	_hitbox.deactivate()

func _speed_mult() -> float:
	return 1.0 if phase == 1 else (1.18 if phase == 2 else 1.4)

func _update_phase() -> void:
	var r := hp / max_hp
	var p := 1
	if r <= P3_RATIO:
		p = 3
	elif r <= P2_RATIO:
		p = 2
	if p != phase:
		phase = p
		_act = ""
		_cool = 0.8
		_hitbox.deactivate()
		Audio.play("break", 0.05, 3.0)
		Juice.slowmo(0.35, 0.5)
		Juice.add_trauma(0.6)
		Fx.ring(global_position, 6.0, Color(1.0, 0.85, 0.4), 0.5, 0.22)
		Events.boss_phase.emit(phase)
		if _core_mat != null:
			_core_mat.emission = [Color(0.9, 0.85, 1.0), Color(1.0, 0.6, 0.9), Color(1.0, 0.4, 0.5)][phase - 1]

func _ai(delta: float) -> void:
	_spin += delta
	_update_phase()
	var p := get_tree().get_first_node_in_group("player") as Node3D
	var to_p := Vector3.FORWARD
	if p != null:
		to_p = p.global_position - global_position
		to_p.y = 0.0
		if to_p.length() > 0.01:
			_dir = to_p.normalized()
	rotation.y = _spin * 0.6
	if _act == "":
		_cool -= delta
		velocity = _dir * 1.2 * _speed_mult()
		if _cool <= 0.0:
			_pick_action()
		return
	_act_t += delta
	match _act:
		"dash_windup":
			velocity = Vector3.ZERO
			if _act_t >= (0.55 if phase < 3 else 0.36):
				_act = "dash"
				_act_t = 0.0
				_dash_dir = _dir
				_hitbox.prepare({
					"damage": (18.0 + 6.0 * float(phase - 1)) * dmg_mult, "knockback": 70.0, "hitstop": 0.08,
					"trauma": 0.35, "reach": 0.0, "radius": 1.7, "heavy": true,
					"posture": 0.0, "stagger": 0.0,
				}, _dash_dir, self)
				_hitbox.position = Vector3(0, 0.9, 0)
				_hitbox.activate()
				Fx.slash(global_position, _dash_dir, 180.0, 3.0, true)
		"dash":
			velocity = _dash_dir * 20.0 * _speed_mult()
			_hitbox.sweep_now()
			if _act_t >= 0.30:
				_hitbox.deactivate()
				_end_action(0.55)
		"fan":
			velocity = Vector3.ZERO
			_sub_t -= delta
			if _sub_t <= 0.0:
				_sub_t = 0.28
				_step += 1
				_fire_fan(5, 26.0, 6.8)
				if _step >= 2:
					_end_action(0.5)
		"ring":
			velocity = Vector3.ZERO
			_sub_t -= delta
			if _sub_t <= 0.0:
				_sub_t = 0.5
				_step += 1
				_fire_ring(14 if phase == 2 else 18)
				if _step >= 2:
					_end_action(0.45)
		"spiral":
			velocity = Vector3.ZERO
			_sub_t -= delta
			if _sub_t <= 0.0:
				_sub_t = 0.075
				_fire_ring(3)
			if _act_t >= 1.5:
				_end_action(0.5)
		"teleport":
			velocity = Vector3.ZERO
			if _act_t >= 0.16:
				if p != null:
					var ang := randf() * TAU
					global_position = p.global_position + Vector3(cos(ang), 0.0, sin(ang)) * 4.0
					global_position = Vector3(clampf(global_position.x, -9.0, 9.0), 0.0, clampf(global_position.z, -5.5, 5.5))
				Fx.ring(global_position, 3.2, Color(0.8, 0.65, 1.0), 0.35, 0.16)
				Audio.play("tele", 0.05, -2.0)
				_act = "ring"
				_act_t = 0.0
				_step = 0
				_sub_t = 0.0
		"clones":
			if p != null:
				for i in 2:
					var sh := Shooter3D.new()
					sh.max_hp = 34.0
					sh.position = global_position + Vector3(randf_range(-2.0, 2.0), 0.0, randf_range(-2.0, 2.0))
					get_parent().add_child(sh)
					Fx.ring(sh.position, 1.6, Color(0.8, 0.6, 1.0), 0.3, 0.12)
			_end_action(0.7)

func _pick_action() -> void:
	_cycle += 1
	_step = 0
	_sub_t = 0.0
	_act_t = 0.0
	if phase == 1:
		_act = ["dash_windup", "fan", "dash_windup", "ring"][_cycle % 4]
	elif phase == 2:
		if not _clones_done and _cycle % 4 == 3:
			_clones_done = true
			_act = "clones"
		else:
			_act = ["teleport", "spiral", "dash_windup", "ring"][_cycle % 4]
	else:
		_act = ["dash_windup", "spiral", "teleport", "ring", "dash_windup"][_cycle % 5]

func _end_action(cool: float) -> void:
	_act = ""
	_act_t = 0.0
	_cool = cool / _speed_mult()
	_hitbox.deactivate()

func _fire_fan(count: int, spread_deg: float, speed: float) -> void:
	Audio.play("shoot", 0.1, -4.0)
	var spread := deg_to_rad(spread_deg)
	for i in count:
		var k := 0.0 if count == 1 else float(i) / float(count - 1) - 0.5
		var dir := _dir.rotated(Vector3.UP, -k * spread * float(count - 1))
		_spawn_bullet(dir, speed, 11.0 * dmg_mult, Color(0.85, 0.6, 1.0))

func _fire_ring(count: int) -> void:
	Audio.play("shoot", 0.15, -9.0)
	var base := _spin * 1.7
	for i in count:
		var ang := base + TAU * float(i) / float(count)
		_spawn_bullet(Vector3(cos(ang), 0.0, sin(ang)), 4.8 + 0.6 * float(phase), 9.0 * dmg_mult, Color(1.0, 0.72, 0.9))

func _spawn_bullet(dir: Vector3, speed: float, dmg: float, col: Color) -> void:
	var b := Bullet3D.new()
	b.setup(dir, speed, {
		"damage": dmg, "knockback": 24.0, "hitstop": 0.015, "trauma": 0.0,
		"life": 5.0, "radius": 0.22, "color": col, "from_player": false,
	})
	get_parent().add_child(b)
	b.global_position = global_position + dir * 1.2

func on_parried() -> void:
	_hitbox.deactivate()
	_end_action(0.6)
	super.on_parried()

func _die() -> void:
	_hitbox.deactivate()
	Audio.play("execute", 0.0, 2.0)
	Juice.slowmo(0.25, 1.2)
	Juice.add_trauma(0.9)
	Fx.ring(global_position, 8.0, Color(1.0, 0.9, 0.6), 0.6, 0.28)
	Events.victory.emit()
	super._die()
