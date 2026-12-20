extends CharacterBody3D
class_name EnemyBase3D
## 3D 敌人基类：血量/韧性/硬直/失衡/处决 + 3D 血条

const KNOCK := 0.5

@export var max_hp := 100.0
@export var max_posture := 100.0
@export var posture_regen := 14.0
@export var respawn_delay := 0.0
@export var body_radius := 0.5
@export var body_height := 1.1
@export var body_color := Color("#ff5c7a")
@export var broken_time := 2.4
@export var bar_width := 1.2

var hp := 100.0
var posture := 0.0
var stagger_t := 0.0
var broken_t := 0.0
var flash_t := 0.0
var dead := false
var knock := Vector3.ZERO
var invulnerable := false

var hurtbox: Hurtbox3D
var _respawn_t := 0.0
var _spawn_pos := Vector3.ZERO
var _body: MeshInstance3D
var _mat: StandardMaterial3D
var _bar_bg: MeshInstance3D
var _bar_fg: MeshInstance3D
var _bar_posture: MeshInstance3D
var _prompt: Label3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _flash_mix := 0.0

func _ready() -> void:
	add_to_group("enemy")
	collision_layer = 1
	collision_mask = 1
	_spawn_pos = position
	hp = max_hp

	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = body_radius
	cap.height = body_height
	cs.shape = cap
	cs.position.y = body_height * 0.5
	add_child(cs)

	_build_visual()

	hurtbox = Hurtbox3D.new()
	hurtbox.layer = 4
	hurtbox.radius = body_radius + 0.15
	hurtbox.position.y = body_height * 0.6
	add_child(hurtbox)
	hurtbox.hurt.connect(_on_hurt)

	_build_bars()
	_build_ring()
	_setup_ai()

func _build_visual() -> void:
	_body = MeshInstance3D.new()
	var m := CapsuleMesh.new()
	m.radius = body_radius
	m.height = body_height
	_body.mesh = m
	_body.position.y = body_height * 0.5
	_mat = StandardMaterial3D.new()
	_mat.albedo_color = body_color
	_mat.emission_enabled = true
	_mat.emission = body_color * 0.4
	_mat.emission_energy_multiplier = 0.5
	_body.material_override = _mat
	add_child(_body)
	_add_extra_visual()

## 子类覆盖：额外装饰（武器等）
func _add_extra_visual() -> void:
	pass

func _build_bars() -> void:
	var y := body_height + 0.52
	_bar_bg = _quad(Vector3(bar_width, 0.1, 1.0), Color(0, 0, 0, 0.65), y)
	_bar_fg = _quad(Vector3(bar_width, 0.085, 1.0), Color("#ffd35c"), y + 0.001)
	_bar_posture = _quad(Vector3(bar_width, 0.055, 1.0), Color("#7de2ff"), y - 0.13)
	_bar_posture.visible = false

func _quad(size: Vector3, col: Color, y: float) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(size.x, size.y)
	mi.mesh = q
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.no_depth_test = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mi.material_override = m
	mi.position.y = y
	mi.visible = false
	add_child(mi)
	return mi

func _build_ring() -> void:
	_ring = MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = body_radius + 0.35
	t.outer_radius = body_radius + 0.5
	t.rings = 20
	t.ring_segments = 6
	_ring.mesh = t
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring_mat.albedo_color = Color(1.0, 0.85, 0.35, 0.0)
	_ring.material_override = _ring_mat
	_ring.position.y = 0.1
	_ring.visible = false
	add_child(_ring)

	_prompt = Label3D.new()
	_prompt.text = "E"
	_prompt.font_size = 72
	_prompt.pixel_size = 0.006
	_prompt.outline_size = 22
	_prompt.modulate = Color(1.0, 0.92, 0.45)
	_prompt.outline_modulate = Color(0, 0, 0, 0.9)
	_prompt.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_prompt.no_depth_test = true
	_prompt.position = Vector3(0, body_height + 0.95, 0)
	_prompt.visible = false
	add_child(_prompt)

func _setup_ai() -> void:
	pass

func _ai(_delta: float) -> void:
	pass

func _guard_mult(_info: Dictionary) -> float:
	return 1.0

func _posture_mult(_info: Dictionary) -> float:
	return 1.0

func _post_hurt(_info: Dictionary) -> void:
	pass

func on_parried() -> void:
	_enter_broken()
	Juice.add_trauma(0.3)

func _physics_process(delta: float) -> void:
	flash_t = maxf(0.0, flash_t - delta)
	_update_visual(delta)
	if dead:
		_respawn_t -= delta
		if respawn_delay > 0.0 and _respawn_t <= 0.0:
			_respawn()
		elif respawn_delay <= 0.0:
			queue_free()
		return

	stagger_t = maxf(0.0, stagger_t - delta)
	if broken_t > 0.0:
		broken_t -= delta
		if broken_t <= 0.0:
			posture = 0.0
			broken_t = 0.0
	else:
		posture = maxf(0.0, posture - posture_regen * delta)

	velocity = Vector3(knock.x, 0.0, knock.z)
	knock = knock.lerp(Vector3.ZERO, clampf(1.0 - exp(-9.0 * delta), 0.0, 1.0))
	move_and_slide()
	global_position = Vector3(
		clampf(global_position.x, -11.0, 11.0), 0.0,
		clampf(global_position.z, -7.0, 7.0))

	if stagger_t <= 0.0 and broken_t <= 0.0:
		_ai(delta)

func _update_visual(delta: float) -> void:
	# 白闪
	var target := 1.0 if flash_t > 0.0 else 0.0
	_flash_mix = lerpf(_flash_mix, target, clampf(delta * 30.0, 0.0, 1.0))
	if _mat != null:
		_mat.albedo_color = body_color.lerp(Color(1, 1, 1), _flash_mix)
	# 血条 / 韧性条
	var show_bar := not dead and (hp < max_hp or posture > 0.0 or broken_t > 0.0)
	_bar_bg.visible = show_bar
	_bar_fg.visible = show_bar
	if show_bar:
		var ratio := clampf(hp / max_hp, 0.0, 1.0)
		_bar_fg.scale = Vector3(maxf(ratio, 0.02), 1.0, 1.0)
		_bar_posture.visible = posture > 0.0 and broken_t <= 0.0
		_bar_posture.scale = Vector3(clampf(posture / max_posture, 0.0, 1.0), 1.0, 1.0)
	else:
		_bar_posture.visible = false
	# 失衡提示
	var broken := broken_t > 0.0 and not dead
	_ring.visible = broken
	if broken:
		var pulse := 0.6 + 0.4 * sin(broken_t * 14.0)
		_ring_mat.albedo_color = Color(1.0, 0.85, 0.35, 0.55 * pulse)
	_prompt.visible = broken

func _on_hurt(info: Dictionary) -> void:
	if dead or invulnerable:
		return
	var gmult := _guard_mult(info)
	var dmg: float = float(info.damage) * gmult
	if broken_t > 0.0:
		dmg *= 1.5
	hp = maxf(0.0, hp - dmg)
	flash_t = 0.075
	var dir: Vector3 = info.dir
	var kscale := KNOCK * lerpf(1.0, 0.25, clampf(1.0 - gmult, 0.0, 1.0))
	knock = dir * float(info.knockback) * kscale

	if broken_t <= 0.0:
		var pd: float = float(info.get("posture", 0.0)) * gmult * _posture_mult(info)
		posture += pd
		if posture >= max_posture:
			_enter_broken()
	var st: float = float(info.get("stagger", 0.0))
	if st > 0.0 and broken_t <= 0.0:
		stagger_t = maxf(stagger_t, st * lerpf(1.0, 0.25, clampf(1.0 - gmult, 0.0, 1.0)))

	Events.hit_landed.emit(global_position + Vector3(0, body_height, 0), dmg, bool(info.heavy), dir)
	_post_hurt(info)
	if hp <= 0.0:
		_die()

func _enter_broken() -> void:
	if dead or broken_t > 0.0:
		return
	Audio.play("break", 0.1)
	broken_t = broken_time
	posture = max_posture
	stagger_t = 0.0
	Fx.ring(global_position, body_radius + 2.4, Color(1.0, 0.85, 0.35), 0.35, 0.14)
	Juice.hitstop(0.05)
	Events.enemy_broken.emit(self)

func is_executable() -> bool:
	return not dead and broken_t > 0.0

func take_execute(_by: Node, base_damage: float) -> void:
	if dead:
		return
	var dmg := base_damage * (1.5 if broken_t > 0.0 else 1.0)
	hp = maxf(0.0, hp - dmg)
	broken_t = 0.0
	posture = 0.0
	stagger_t = 0.7
	flash_t = 0.12
	knock = Vector3.ZERO
	Events.hit_landed.emit(global_position + Vector3(0, body_height, 0), dmg, true, Vector3.RIGHT)
	Fx.spark(global_position + Vector3(0, body_height * 0.6, 0), Vector3.UP, true)
	Fx.ring(global_position, body_radius + 3.0, Color(1.0, 0.95, 0.7), 0.32, 0.18)
	if hp <= 0.0:
		_die()

func _die() -> void:
	if dead:
		return
	dead = true
	hp = 0.0
	_respawn_t = respawn_delay
	hurtbox.set_deferred("monitorable", false)
	Events.enemy_died.emit(global_position)
	Fx.spark(global_position + Vector3(0, body_height * 0.5, 0), Vector3.UP, true)
	Fx.spark(global_position + Vector3(0, body_height * 0.5, 0), Vector3.RIGHT, false)
	visible = false
	if respawn_delay <= 0.0:
		set_physics_process(false)
		queue_free()

func _respawn() -> void:
	dead = false
	hp = max_hp
	posture = 0.0
	broken_t = 0.0
	stagger_t = 0.0
	knock = Vector3.ZERO
	position = _spawn_pos
	velocity = Vector3.ZERO
	visible = true
	hurtbox.set_deferred("monitorable", true)
