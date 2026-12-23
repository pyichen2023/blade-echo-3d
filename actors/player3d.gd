extends CharacterBody3D
class_name Player3D
## 3D 玩家：WASD 移动 / 360° 瞄准 / 4段轻击 / 4种方向重击 / 冲刺蓄力斩 / 弹幕 / 弹反 / 处决

const SPEED := 5.6
const ACCEL := 62.0
const FRICTION := 72.0
const DASH_SPEED := 20.0
const DASH_TIME := 0.16
const DASH_IFRAME := 0.20
const DASH_COOLDOWN := 0.22
const BUFFER_TIME := 0.15
const HEAVY_MAX_CHARGE := 0.45
const RADIUS := 0.36
const HEIGHT := 1.3
const HIT_HEIGHT := 0.9
const ARENA_MIN := Vector2(-11.4, -7.4)
const ARENA_MAX := Vector2(11.4, 7.4)
const AIM_MOUSE_TIMEOUT := 2.0
const DASH_CHARGE_MIN := 0.15
const DASH_CHARGE_MAX := 0.60
const SHOOT_CHARGE_MAX := 0.40
const SHOOT_COOLDOWN := 0.16
const BULLET_SPEED := 15.0
const PARRY_TIME := 0.24
const PARRY_WINDOW := 0.16
const PARRY_COOLDOWN := 0.32
const EXECUTE_RANGE := 2.6
const EXECUTE_DAMAGE := 60.0
const EXECUTE_HP_PCT := 0.12        # 处决额外按目标最大生命 12% 计算伤害（Boss 也疼）
const EXECUTE_KILL_HEAL := 18.0     # 处决击杀额外回血
const KNOCK := 0.5
const STAMINA_START := 3.0        # 初始体力格数（祭坛可提升）
const STAMINA_REGEN := 0.85       # 每秒恢复格数（约 1.2s 一格，和 2D 版一致）
const STAMINA_DELAY := 0.45       # 消耗后延迟多久开始恢复
const JUMP_SPEED := 7.4           # 起跳初速 → 滞空约 0.70s，最高约 1.3m
const GRAVITY := 21.0
const JUMP_CUT := 0.45            # 提前松键把上升速度砍掉，做可变跳跃高度
const PERFECT_DODGE_WINDOW := 0.15   # 冲刺开始后这段时间内被判定命中 = 见切（完美闪避）
const PERFECT_DODGE_STAMINA := 0.75  # 见切返还体力（格）
const COUNTER_MULT := 1.6           # 见切后下一击增伤
const COUNTER_TIME := 2.5           # 见切反击窗口（秒）

const ATTACKS := [
	{"damage": 9.0, "windup": 0.05, "active": 0.07, "recovery": 0.15, "knockback": 30.0, "hitstop": 0.055, "trauma": 0.14, "reach": 1.5, "radius": 1.35, "lunge": 2.2, "posture": 12.0, "stagger": 0.22},
	{"damage": 10.0, "windup": 0.05, "active": 0.07, "recovery": 0.15, "knockback": 34.0, "hitstop": 0.06, "trauma": 0.16, "reach": 1.5, "radius": 1.35, "lunge": 2.2, "posture": 12.0, "stagger": 0.24},
	{"damage": 12.0, "windup": 0.07, "active": 0.08, "recovery": 0.19, "knockback": 46.0, "hitstop": 0.07, "trauma": 0.22, "reach": 1.65, "radius": 1.5, "lunge": 2.8, "posture": 16.0, "stagger": 0.30},
	{"damage": 22.0, "windup": 0.11, "active": 0.10, "recovery": 0.32, "knockback": 95.0, "hitstop": 0.115, "trauma": 0.38, "reach": 1.9, "radius": 1.8, "lunge": 5.0, "posture": 30.0, "stagger": 0.5},
]

enum State { FREE, DASH, ATTACK, HEAVY_CHARGE, DASH_CHARGE, DASH_SLASH, PARRY }
enum HeavyKind { NONE, LAUNCH, SLAM, THRUST, SPIN }

var state := State.FREE
var facing := Vector3.RIGHT
var hp := 100.0
var max_hp := 100.0
var cam: Camera3D
var cam_yaw := 0.0          # 由主场景每帧写入
const TURN_SPEED := 16.0
const SOFT_AIM_RANGE := 4.2
const SOFT_AIM_DEG := 75.0

var _state_t := 0.0
var _combo_idx := 0
var _buffered := ""
var _buffer_t := 0.0
var _dash_dir := Vector3.RIGHT
var _dash_cd := 0.0
var _iframe_t := 0.0
var _charged := 0.0
var _cfg := {}
var _is_heavy := false
var _heavy_kind := HeavyKind.NONE
var _active_window := false
var _has_lunged := false
var _afterimage_t := 0.0
var _mouse_aim := 0.0
var _shoot_hold := 0.0
var _shoot_holding := false
var _shoot_cd := 0.0
var _dash_hold := 0.0
var _slash_p := 0.0
var _slash_cfg := {}
var _slash_dir := Vector3.RIGHT
var _parry_t := 0.0
var _parry_cd := 0.0
var _execute_cd := 0.0
var stamina_max := STAMINA_START
var stamina := STAMINA_START
var _stamina_delay := 0.0
var _stamina_shown := -1.0
var _y_vel := 0.0
var _airborne := false
var _land_t := 0.0
var _victory := false

# 强化词条
var dmg_mult := 1.0
var posture_mult := 1.0
var stagger_bonus := 0.0
var parry_bonus := 0.0
var dash_iframe_mult := 1.0
var bullet_bonus := 0
var bullet_dmg_bonus := 0.0
var execute_mult := 1.0
var execute_heal := 15.0
var heal_on_parry := 0.0
# ---- 残响成长词条 ----
var crit_chance := 0.0        # 暴击率
var crit_mult := 2.0          # 暴击倍率
var lifesteal := 0.0          # 吸血（造成伤害的比例回血）
var combo_dmg := 0.0          # 连击增伤（每连击 +x%，封顶 +40%）
var move_mult := 1.0          # 移速倍率
var stamina_regen_mult := 1.0 # 体力回复倍率
var counter_bonus := 0.0      # 见切反击额外倍率
var armor := 0.0              # 减伤率（0~0.6）
var charge_speed := 1.0       # 蓄力速度倍率
var parry_shock := 0.0        # 弹反冲击波（削韧值，0=无）
var upgrade_stacks := {}      # {id: 层数}
var combo := 0                # 当前连击（用于连击之势）
var _execute_kills := 0
var _execute_bonus_heal := 0.0
var _last_execute_dmg := 0.0
var _combo_decay := 0.0
# ---- 见切 / 反击 ----
var _counter_t := 0.0
var _perfect_dodge_cd := 0.0
var _perfect_dodges := 0

var lock_target: EnemyBase3D = null   # 主场景写入的锁定目标
var hitbox: Hitbox3D
var hurtbox: Hurtbox3D
var _body: MeshInstance3D
var _body_mat: StandardMaterial3D
var _sword: MeshInstance3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _model: Node3D
var _model_body_mat: StandardMaterial3D
var _anim: AnimationPlayer
var _anim_name := ""
const MODEL_PATH := "res://assets/models/chr_player.glb"

func _ready() -> void:
	add_to_group("player")
	collision_layer = 2
	collision_mask = 1
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = RADIUS
	cap.height = HEIGHT
	cs.shape = cap
	cs.position.y = HEIGHT * 0.5
	add_child(cs)

	# 身体
	_body = MeshInstance3D.new()
	var bm := CapsuleMesh.new()
	bm.radius = RADIUS
	bm.height = HEIGHT
	_body.mesh = bm
	_body.position.y = HEIGHT * 0.5
	_body_mat = StandardMaterial3D.new()
	_body_mat.albedo_color = Color("#79e6ff")
	_body_mat.emission_enabled = true
	_body_mat.emission = Color("#3aa8d8")
	_body_mat.emission_energy_multiplier = 0.6
	_body.material_override = _body_mat
	add_child(_body)
	# 头（顶灯）
	var head := MeshInstance3D.new()
	var hm := SphereMesh.new()
	hm.radius = 0.2
	hm.height = 0.4
	head.mesh = hm
	head.position.y = HEIGHT - 0.05
	var hmat := StandardMaterial3D.new()
	hmat.albedo_color = Color(0.92, 0.99, 1.0)
	hmat.emission_enabled = true
	hmat.emission = Color(0.7, 0.95, 1.0)
	hmat.emission_energy_multiplier = 0.8
	head.material_override = hmat
	_body.add_child(head)
	# 刀
	_sword = MeshInstance3D.new()
	var sb := BoxMesh.new()
	sb.size = Vector3(0.09, 0.09, 1.5)
	_sword.mesh = sb
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(0.95, 0.99, 1.0)
	smat.emission_enabled = true
	smat.emission = Color(0.6, 0.9, 1.0)
	smat.emission_energy_multiplier = 0.9
	_sword.material_override = smat
	_sword.position = Vector3(0.0, HIT_HEIGHT, 0.85)
	add_child(_sword)
	# 脚下蓄力环
	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.78
	tm.outer_radius = 1.0
	tm.rings = 24
	tm.ring_segments = 6
	_ring.mesh = tm
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring_mat.albedo_color = Color(1.0, 0.85, 0.4, 0.0)
	_ring.material_override = _ring_mat
	_ring.position.y = 0.06
	_ring.scale = Vector3(0.9, 1.0, 0.9)
	add_child(_ring)

	_setup_model()

	hitbox = Hitbox3D.new()
	hitbox.name = "Hitbox"
	add_child(hitbox)

	hurtbox = Hurtbox3D.new()
	hurtbox.layer = 16
	hurtbox.radius = RADIUS + 0.1
	hurtbox.position.y = HIT_HEIGHT
	add_child(hurtbox)
	hurtbox.hurt.connect(_on_hurt)

## 加载 Blender 建模的 GLB（有就用模型，没有就退回程序化胶囊）
func _setup_model() -> void:
	if not ResourceLoader.exists(MODEL_PATH):
		return
	var ps := load(MODEL_PATH) as PackedScene
	if ps == null:
		return
	_model = ps.instantiate()
	add_child(_model)
	_body.visible = false
	_sword.visible = false
	_collect_mats(_model)
	_anim = _find_anim_player(_model)
	if _anim != null:
		for n in ["idle", "run"]:
			if _anim.has_animation(n):
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
		print("[player] 动画: ", _anim.get_animation_list())
		_play("idle", 1.0, true)

func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var r := _find_anim_player(c)
		if r != null:
			return r
	return null

## 播放角色动作（同名默认不重启；force=true 强制从头播）
func _play(anim: String, speed: float = 1.0, force: bool = false) -> void:
	if _anim == null or not _anim.has_animation(anim):
		return
	_anim.speed_scale = speed
	if _anim_name == anim and not force:
		return
	_anim_name = anim
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] anim -> ", anim)
	_anim.play(anim, 0.05 if not force else 0.0)

## 当前状态对应的动作名（动画只做表现，判定仍在 _physics_process 里）
func _heavy_anim() -> String:
	match _heavy_kind:
		HeavyKind.LAUNCH:
			return "heavy_up"
		HeavyKind.SLAM:
			return "heavy_down"
		HeavyKind.THRUST:
			return "heavy_thrust"
		HeavyKind.SPIN:
			return "heavy_spin"
	return "atk4"

func _want_anim() -> Array:
	if _victory:
		return ["victory", 1.0]
	match state:
		State.DASH:
			return ["dash", 1.0]
		State.ATTACK:
			if _is_heavy:
				return [_heavy_anim(), 1.0]
			return ["atk%d" % (_combo_idx + 1), 1.0]
		State.DASH_SLASH:
			return ["dash_slash", 1.0]
		State.PARRY:
			return ["parry", 1.0]
		State.HEAVY_CHARGE:
			return ["heavy_charge", 1.0 + 0.5 * _charged]
		State.DASH_CHARGE:
			return ["dash_charge", 1.0 + 0.8 * clampf(_dash_hold / DASH_CHARGE_MAX, 0.0, 1.0)]
	if _airborne:
		return ["jump", 1.0]
	if _land_t > 0.0:
		return ["jump_land", 1.0]
	if _shoot_holding:
		return ["shoot_charge", 1.0 + 0.6 * clampf(_shoot_hold / SHOOT_CHARGE_MAX, 0.0, 1.0)]
	if Vector3(velocity.x, 0.0, velocity.z).length() > 0.6:
		return ["run", 1.0]
	return ["idle", 1.0]

func _collect_mats(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			for i in mi.mesh.get_surface_count():
				var m := mi.get_active_material(i)
				if m is StandardMaterial3D and m.resource_name == "Body":
					_model_body_mat = m
	for c in node.get_children():
		_collect_mats(c)

func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		_mouse_aim = AIM_MOUSE_TIMEOUT

func _physics_process(delta: float) -> void:
	_tick(delta)
	_read_input()
	match state:
		State.FREE:
			_update_free(delta)
		State.DASH:
			_update_dash(delta)
		State.ATTACK:
			_update_attack(delta)
		State.HEAVY_CHARGE:
			_update_heavy_charge(delta)
		State.DASH_CHARGE:
			_update_dash_charge(delta)
		State.DASH_SLASH:
			_update_dash_slash(delta)
		State.PARRY:
			_update_parry(delta)
	# 跳跃：竖直方向单独积分（x/z 仍被 clamp 在场地内）
	if _airborne:
		_y_vel -= GRAVITY * delta
		if _y_vel > 2.0 and not Input.is_action_pressed("jump"):
			_y_vel *= JUMP_CUT            # 松开跳跃键 = 矮跳
	velocity.y = _y_vel
	move_and_slide()
	global_position = Vector3(
		clampf(global_position.x, ARENA_MIN.x, ARENA_MAX.x), global_position.y,
		clampf(global_position.z, ARENA_MIN.y, ARENA_MAX.y))
	# 三级台地：脚底跟随高度场（空中就等落回地面高度）
	var gy := ArenaTerrain.height_at(global_position.x, global_position.z)
	if _airborne:
		if global_position.y <= gy:
			_land_t = 0.16
			Audio.play("dash", 0.10, -6.0)
			global_position.y = gy
			_y_vel = 0.0
			_airborne = false
	else:
		global_position.y = lerpf(global_position.y, gy, clampf(delta * 18.0, 0.0, 1.0))
		if absf(global_position.y - gy) < 0.012:
			global_position.y = gy
	_update_visuals(delta)

## ---------- 输入 ----------

func _read_input() -> void:
	if Input.is_action_just_pressed("attack"):
		_buffer("attack")
	if Input.is_action_just_pressed("dash"):
		_buffer("dash")
	if Input.is_action_just_pressed("heavy"):
		_buffer("heavy")
	if Input.is_action_just_pressed("shoot"):
		_shoot_holding = true
		_shoot_hold = 0.0
	if Input.is_action_just_pressed("parry"):
		_buffer("parry")
	if Input.is_action_just_pressed("execute"):
		_buffer("execute")
	if Input.is_action_just_pressed("jump"):
		_buffer("jump")

func _buffer(action: String) -> void:
	_buffered = action
	_buffer_t = BUFFER_TIME

func _consume(action: String) -> bool:
	if _buffered == action and _buffer_t > 0.0:
		_buffered = ""
		_buffer_t = 0.0
		return true
	return false

func _cam_fwd() -> Vector3:
	return Vector3(-sin(cam_yaw), 0.0, -cos(cam_yaw))

func _cam_right() -> Vector3:
	return Vector3(cos(cam_yaw), 0.0, -sin(cam_yaw))

## WASD 相对镜头方向移动（黑神话式）
func _move_dir() -> Vector3:
	var d := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if d.length() < 0.1:
		return Vector3.ZERO
	var v := _cam_right() * d.x - _cam_fwd() * d.y
	return v.normalized()

func _heavy_dir_held() -> bool:
	return Input.get_vector("aim_left", "aim_right", "aim_up", "aim_down").length() > 0.2

## 瞄准优先级：方向键（相机相对八向，用于选重击方向）> 移动方向 > 保持
func _aim_dir(move_dir: Vector3) -> Vector3:
	var aim_pad := Input.get_vector("aim_left", "aim_right", "aim_up", "aim_down")
	if aim_pad.length() > 0.2:
		return (_cam_right() * aim_pad.x - _cam_fwd() * aim_pad.y).normalized()
	# 锁定目标优先：朝向永远指着被锁的敌人（可以侧移绕圈）
	if lock_target != null and is_instance_valid(lock_target) and not lock_target.dead:
		var to_l: Vector3 = lock_target.global_position - global_position
		to_l.y = 0.0
		if to_l.length() > 0.05:
			return to_l.normalized()
	if move_dir != Vector3.ZERO:
		return move_dir
	return facing

## 软锁定：朝前方锥形范围内最近的敌人（攻击时自动转向，不用瞄）
func _soft_target(range_max: float = SOFT_AIM_RANGE) -> EnemyBase3D:
	# 锁定目标：范围放宽到 1.8 倍，且无视方向锥
	if lock_target != null and is_instance_valid(lock_target) and not lock_target.dead:
		var dl: float = Vector2(lock_target.global_position.x - global_position.x,
			lock_target.global_position.z - global_position.z).length()
		if dl <= range_max * 1.8:
			return lock_target
	if _heavy_dir_held():
		return null
	var best: EnemyBase3D = null
	var best_score := 1e9
	var cos_limit := cos(deg_to_rad(SOFT_AIM_DEG))
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is EnemyBase3D and not e.dead:
			var to: Vector3 = e.global_position - global_position
			to.y = 0.0
			var dist := to.length()
			if dist > range_max or dist < 0.01:
				continue
			var dot := facing.dot(to / dist)
			if dot < cos_limit:
				continue
			var score := dist * (1.6 - dot)
			if score < best_score:
				best_score = score
				best = e
	return best

func _snap_to_target(range_max: float = SOFT_AIM_RANGE) -> void:
	var t := _soft_target(range_max)
	if t != null:
		var to: Vector3 = t.global_position - global_position
		to.y = 0.0
		if to.length() > 0.01:
			facing = to.normalized()

func is_mouse_aiming() -> bool:
	return _mouse_aim > 0.0

func is_pad_aiming() -> bool:
	return Input.get_vector("aim_left", "aim_right", "aim_up", "aim_down").length() > 0.2

func _tick(delta: float) -> void:
	_mouse_aim = maxf(0.0, _mouse_aim - delta)
	_buffer_t = maxf(0.0, _buffer_t - delta)
	_dash_cd = maxf(0.0, _dash_cd - delta)
	_iframe_t = maxf(0.0, _iframe_t - delta)
	_shoot_cd = maxf(0.0, _shoot_cd - delta)
	_parry_cd = maxf(0.0, _parry_cd - delta)
	_execute_cd = maxf(0.0, _execute_cd - delta)
	_counter_t = maxf(0.0, _counter_t - delta)
	_perfect_dodge_cd = maxf(0.0, _perfect_dodge_cd - delta)
	_land_t = maxf(0.0, _land_t - delta)
	_stamina_delay = maxf(0.0, _stamina_delay - delta)
	if _stamina_delay <= 0.0 and stamina < stamina_max:
		stamina = minf(stamina_max, stamina + STAMINA_REGEN * stamina_regen_mult * delta)
	if absf(stamina - _stamina_shown) > 0.02:
		_stamina_shown = stamina
		Events.player_stamina_changed.emit(stamina, stamina_max)
	if _shoot_holding:
		_shoot_hold += delta
		if not Input.is_action_pressed("shoot"):
			_shoot_holding = false
			if _shoot_cd <= 0.0:
				_fire_bullets(clampf(_shoot_hold / SHOOT_CHARGE_MAX, 0.0, 1.0))

## ---------- 自由 ----------

func _update_free(delta: float) -> void:
	var dir := _move_dir()
	facing = _aim_dir(dir)
	if combo > 0:
		_combo_decay = maxf(0.0, _combo_decay - delta)
		if _combo_decay <= 0.0:
			combo = 0
	if dir != Vector3.ZERO:
		velocity = velocity.move_toward(dir * SPEED * move_mult, ACCEL * delta)
	else:
		velocity = velocity.move_toward(Vector3.ZERO, FRICTION * delta)
	if _consume("jump") and not _airborne:
		_do_jump()
	if _consume("dash") and _dash_cd <= 0.0:
		if _try_dodge():
			return
		_toast_no_stamina()
	if _consume("parry") and _parry_cd <= 0.0:
		_start_parry()
		return
	if _consume("execute") and _execute_cd <= 0.0 and _try_execute():
		return
	if _consume("attack"):
		_start_attack(0)
		return
	if _consume("heavy"):
		_start_heavy_charge()
		return

## ---------- 冲刺 ----------

## 闪避：按下即出（第 0 帧就有无敌帧，所以能吃到见切）；按住不放 → 冲刺结束后接蓄力斩
func _try_dodge() -> bool:
	if _dash_cd > 0.0:
		return false
	if not _has_stamina(1.0):
		return false
	_spend_stamina(1.0)
	_start_dash(_move_dir())
	return true

func _start_dash(input_dir: Vector3) -> void:
	_dash_dir = input_dir if input_dir != Vector3.ZERO else _aim_dir(Vector3.ZERO)
	facing = _dash_dir
	state = State.DASH
	_state_t = 0.0
	_iframe_t = DASH_IFRAME * dash_iframe_mult
	_dash_cd = DASH_COOLDOWN
	hitbox.deactivate()
	_afterimage_t = 0.0
	Audio.play("dash")
	Fx.afterimage(global_position, Color(0.5, 0.9, 1.0))

func _update_dash(delta: float) -> void:
	_state_t += delta
	_afterimage_t -= delta
	var k := clampf(_state_t / DASH_TIME, 0.0, 1.0)
	velocity = _dash_dir * DASH_SPEED * (1.0 - 0.55 * k)
	if _afterimage_t <= 0.0:
		_afterimage_t = 0.035
		Fx.afterimage(global_position, Color(0.5, 0.9, 1.0))
	if _state_t >= DASH_TIME:
		if Input.is_action_pressed("dash"):
			_start_dash_charge()      # 按住不放 → 接蓄力斩
			velocity = Vector3.ZERO
		else:
			state = State.FREE
			velocity *= 0.4

## ---------- 冲刺蓄力斩 ----------

## ---------- 体力 / 跳跃 ----------

func _has_stamina(n: float) -> bool:
	return stamina >= n

func _spend_stamina(n: float) -> void:
	stamina = maxf(0.0, stamina - n)
	_stamina_delay = STAMINA_DELAY

func _toast_no_stamina() -> void:
	Audio.play("dash", 0.09, -9.0)
	Juice.add_trauma(0.06)

func _do_jump() -> void:
	_airborne = true
	_y_vel = JUMP_SPEED
	_land_t = 0.0
	Audio.play("dash", 0.06, 5.0)
	Fx.ring(Vector3(global_position.x, 0.08, global_position.z), 1.1, Color(0.6, 0.9, 1.0), 0.18, 0.06)

func _start_dash_charge() -> void:
	state = State.DASH_CHARGE
	_state_t = 0.0
	_dash_hold = 0.0
	hitbox.deactivate()

func _update_dash_charge(delta: float) -> void:
	_state_t += delta
	_dash_hold += delta * charge_speed
	facing = _aim_dir(_move_dir())
	velocity = velocity.move_toward(Vector3.ZERO, FRICTION * delta)
	var pressing := Input.is_action_pressed("dash")
	if not pressing and _dash_hold < DASH_CHARGE_MIN:
		# 蓄力不足就松手：只当普通后摇，不额外扣体力
		state = State.FREE
		return
	if not pressing:
		_start_dash_slash(clampf((_dash_hold - DASH_CHARGE_MIN) / (DASH_CHARGE_MAX - DASH_CHARGE_MIN), 0.0, 1.0))
		return
	if _dash_hold > DASH_CHARGE_MAX + 0.9:
		_start_dash_slash(1.0)

func _start_dash_slash(p: float) -> void:
	Audio.play("dash", 0.05, 4.0)
	_slash_p = p
	_slash_cfg = {
		"damage": lerpf(20.0, 46.0, p), "knockback": lerpf(80.0, 150.0, p),
		"hitstop": lerpf(0.10, 0.16, p), "trauma": lerpf(0.32, 0.55, p),
		"reach": 1.0, "radius": lerpf(1.6, 2.4, p),
		"lunge": lerpf(22.0, 31.0, p), "heavy": true,
		"posture": lerpf(45.0, 62.0, p), "stagger": lerpf(0.5, 0.7, p),
	}
	_slash_dir = _aim_dir(_move_dir()) if _move_dir() != Vector3.ZERO else _aim_dir(Vector3.ZERO)
	facing = _slash_dir
	state = State.DASH_SLASH
	_state_t = 0.0
	_iframe_t = maxf(_iframe_t, lerpf(0.20, 0.34, p))
	_dash_cd = 0.35
	hitbox.prepare(_apply_mods(_slash_cfg), facing, self)
	hitbox.active = true
	Fx.slash(global_position, facing, 200.0, 2.6 + 1.0 * p, true)
	Fx.ring(global_position, 2.0 + 1.6 * p, Color(0.75, 0.95, 1.0), 0.26, 0.1)
	Fx.streak(global_position + facing * 1.2, facing, 3.0 + 1.6 * p, Color(0.85, 0.97, 1.0))
	Juice.punch_zoom(0.05)
	Events.player_charge_slash.emit(p)

func _update_dash_slash(delta: float) -> void:
	_state_t += delta
	var dur := lerpf(0.14, 0.26, _slash_p)
	var k := clampf(_state_t / dur, 0.0, 1.0)
	velocity = _slash_dir * float(_slash_cfg.lunge) * (1.0 - 0.35 * k)
	hitbox.sweep_now()
	_afterimage_t -= delta
	if _afterimage_t <= 0.0:
		_afterimage_t = 0.03
		Fx.afterimage(global_position, Color(0.8, 0.97, 1.0))
	if _state_t >= dur:
		hitbox.deactivate()
		state = State.FREE
		velocity *= 0.35

## ---------- 轻击连段 ----------

func _start_attack(idx: int) -> void:
	_snap_to_target()
	_combo_idx = idx
	_cfg = ATTACKS[idx]
	_is_heavy = false
	_heavy_kind = HeavyKind.NONE
	state = State.ATTACK
	_state_t = 0.0
	_active_window = false
	_has_lunged = false
	hitbox.prepare(_apply_mods(_cfg), facing, self)

func _apply_mods(cfg: Dictionary) -> Dictionary:
	var c := cfg.duplicate()
	if c.has("damage"):
		c["damage"] = float(c["damage"]) * dmg_mult
		if combo_dmg > 0.0 and combo > 0:
			c["damage"] = float(c["damage"]) * (1.0 + minf(combo_dmg * float(combo), 0.4))
		if _counter_t > 0.0:
			# 见切反击：下一击增伤，并消耗掉这个 buff
			c["damage"] = float(c["damage"]) * (COUNTER_MULT + counter_bonus)
			counter_spent()
		if crit_chance > 0.0 and randf() < crit_chance:
			c["damage"] = float(c["damage"]) * crit_mult
			c["crit"] = true
	if c.has("posture"):
		c["posture"] = float(c["posture"]) * posture_mult
	else:
		c["posture"] = 10.0 * posture_mult
	if c.has("stagger"):
		c["stagger"] = float(c["stagger"]) + stagger_bonus
	return c

func _update_attack(delta: float) -> void:
	_state_t += delta
	var windup: float = float(_cfg.windup)
	var active: float = float(_cfg.active)
	var recovery: float = float(_cfg.recovery)
	var lunge_at: float = windup if bool(_cfg.get("thrust", false)) else windup * 0.5
	if not _has_lunged and _state_t >= lunge_at:
		_has_lunged = true
		velocity = facing * float(_cfg.lunge)
	else:
		velocity = velocity.move_toward(Vector3.ZERO, FRICTION * delta)
	if _state_t >= windup and _state_t < windup + active:
		if not _active_window:
			_active_window = true
			hitbox.activate()
			_spawn_attack_fx()
	elif _active_window:
		_active_window = false
		hitbox.deactivate()
	if _state_t >= windup + active and _consume("parry") and _parry_cd <= 0.0:
		hitbox.deactivate()
		_start_parry()
		return
	if _state_t >= windup + active and _consume("dash") and _dash_cd <= 0.0 and _has_stamina(1.0):
		hitbox.deactivate()
		_try_dodge()
		return
	if _state_t >= windup + active + recovery:
		hitbox.deactivate()
		if not _is_heavy:
			if _consume("attack"):
				_start_attack((_combo_idx + 1) % ATTACKS.size())
				return
			if _consume("heavy"):
				_start_heavy_charge()
				return
		state = State.FREE

func _spawn_attack_fx() -> void:
	var reach: float = float(_cfg.reach)
	var rad: float = float(_cfg.radius)
	match _heavy_kind:
		HeavyKind.LAUNCH:
			Fx.slash(global_position, facing, 180.0, reach + 1.4, true)
		HeavyKind.SLAM:
			var impact: Vector3 = global_position + facing * (reach + 0.5)
			Fx.slash(impact, facing, 180.0, rad + 1.4, true)
			Fx.ring(impact, rad + 2.4, Color(1.0, 0.75, 0.3), 0.3, 0.16)
			Fx.spark(impact + Vector3(0, 0.3, 0), facing, true)
		HeavyKind.THRUST:
			Fx.streak(global_position + facing * (reach - 0.5), facing, reach + 2.0, Color(1.0, 0.9, 0.55))
			Fx.slash(global_position, facing, 26.0, reach + 1.2, true)
		HeavyKind.SPIN:
			Fx.slash(global_position, facing, 360.0, rad + 0.6, true)
			Fx.ring(global_position, rad + 1.2, Color(0.85, 0.95, 1.0), 0.26, 0.1)
		_:
			# 4 段连招刀光渐变：青 → 亮青 → 紫 → 金
			var cols := [Color(0.72, 0.94, 1.0), Color(0.85, 0.98, 1.0), Color(0.82, 0.74, 1.0), Color(1.0, 0.9, 0.55)]
			Fx.slash(global_position, facing, 100.0, reach + 1.0, _combo_idx == 3, cols[clampi(_combo_idx, 0, 3)])

## ---------- 蓄力重击 ----------

func _start_heavy_charge() -> void:
	state = State.HEAVY_CHARGE
	_state_t = 0.0
	_charged = 0.0
	hitbox.deactivate()

func _update_heavy_charge(delta: float) -> void:
	_state_t += delta
	_charged = clampf(_state_t / (HEAVY_MAX_CHARGE / charge_speed), 0.0, 1.0)
	facing = _aim_dir(_move_dir())
	velocity = velocity.move_toward(Vector3.ZERO, FRICTION * delta)
	if _consume("dash") and _dash_cd <= 0.0:
		_try_dodge()
		return
	if not Input.is_action_pressed("heavy") or _state_t > HEAVY_MAX_CHARGE / charge_speed + 0.7:
		_start_heavy_release()

func _resolve_heavy_kind() -> int:
	var aim_pad := Input.get_vector("aim_left", "aim_right", "aim_up", "aim_down")
	var vec := Vector3.ZERO
	if aim_pad.length() > 0.2:
		vec = Vector3(aim_pad.x, 0.0, aim_pad.y).normalized()
	elif _mouse_aim > 0.0 and cam != null:
		var mp := get_viewport().get_mouse_position()
		var o := cam.project_ray_origin(mp)
		var n := cam.project_ray_normal(mp)
		if absf(n.y) > 0.001:
			var t := (HIT_HEIGHT - o.y) / n.y
			if t > 0.0:
				var hit := o + n * t
				var to := Vector3(hit.x - global_position.x, 0.0, hit.z - global_position.z)
				if to.length() > 0.25:
					vec = to.normalized()
	if vec == Vector3.ZERO:
		var md := _move_dir()
		if md != Vector3.ZERO:
			vec = md
	if vec == Vector3.ZERO:
		return HeavyKind.SPIN
	if absf(vec.z) >= absf(vec.x) * 0.75:
		return HeavyKind.LAUNCH if vec.z < 0.0 else HeavyKind.SLAM
	return HeavyKind.THRUST

func heavy_kind_name(kind: int) -> String:
	match kind:
		HeavyKind.LAUNCH: return "上挑"
		HeavyKind.SLAM: return "下劈"
		HeavyKind.THRUST: return "突刺"
		HeavyKind.SPIN: return "回旋斩"
	return "重击"

func _heavy_cfg(kind: int, p: float) -> Dictionary:
	match kind:
		HeavyKind.LAUNCH:
			return {
				"damage": lerpf(19.0, 33.0, p), "windup": 0.08, "active": 0.11,
				"recovery": lerpf(0.28, 0.36, p), "knockback": lerpf(95.0, 165.0, p),
				"hitstop": lerpf(0.10, 0.14, p), "trauma": lerpf(0.30, 0.46, p),
				"reach": lerpf(1.6, 2.0, p), "radius": lerpf(1.7, 2.2, p),
				"lunge": lerpf(1.8, 2.8, p), "heavy": true,
				"posture": lerpf(38.0, 48.0, p), "stagger": lerpf(0.45, 0.6, p),
			}
		HeavyKind.SLAM:
			return {
				"damage": lerpf(23.0, 40.0, p), "windup": 0.12, "active": 0.10,
				"recovery": lerpf(0.34, 0.44, p), "knockback": lerpf(85.0, 140.0, p),
				"hitstop": lerpf(0.11, 0.15, p), "trauma": lerpf(0.38, 0.62, p),
				"reach": lerpf(1.9, 2.2, p), "radius": lerpf(2.2, 2.8, p),
				"lunge": lerpf(4.0, 6.0, p), "heavy": true, "slam": true,
				"posture": lerpf(42.0, 54.0, p), "stagger": lerpf(0.5, 0.65, p),
			}
		HeavyKind.THRUST:
			return {
				"damage": lerpf(25.0, 44.0, p), "windup": 0.09, "active": 0.10,
				"recovery": lerpf(0.26, 0.36, p), "knockback": lerpf(90.0, 150.0, p),
				"hitstop": lerpf(0.09, 0.13, p), "trauma": lerpf(0.26, 0.40, p),
				"reach": lerpf(1.8, 2.4, p), "radius": lerpf(1.15, 1.5, p),
				"lunge": lerpf(11.0, 17.0, p), "heavy": true, "thrust": true,
				"posture": lerpf(36.0, 46.0, p), "stagger": lerpf(0.45, 0.6, p),
			}
		_:
			return {
				"damage": lerpf(17.0, 31.0, p), "windup": 0.09, "active": 0.12,
				"recovery": lerpf(0.30, 0.38, p), "knockback": lerpf(80.0, 130.0, p),
				"hitstop": lerpf(0.09, 0.12, p), "trauma": lerpf(0.28, 0.42, p),
				"reach": 0.0, "radius": lerpf(2.1, 2.7, p),
				"lunge": 0.0, "heavy": true, "spin": true,
				"posture": lerpf(32.0, 42.0, p), "stagger": lerpf(0.4, 0.55, p),
			}

func _start_heavy_release() -> void:
	var p := _charged
	_snap_to_target(5.0)
	_heavy_kind = _resolve_heavy_kind()
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] release kind=%s p=%.2f facing=%s state=%d" % [heavy_kind_name(_heavy_kind), p, str(facing), state])
	_cfg = _heavy_cfg(_heavy_kind, p)
	_is_heavy = true
	state = State.ATTACK
	_state_t = 0.0
	_active_window = false
	_has_lunged = false
	hitbox.prepare(_apply_mods(_cfg), facing, self)

## ---------- 弹幕 ----------

func _fire_bullets(p: float) -> void:
	_snap_to_target(6.0)
	Audio.play("shoot", 0.15)
	_shoot_cd = SHOOT_COOLDOWN
	var count := 1
	var spread := 0.0
	if p >= 0.35:
		count = 3
		spread = deg_to_rad(18.0)
	if p >= 0.75:
		count = 5
		spread = deg_to_rad(30.0)
	count += bullet_bonus
	for i in count:
		var k := 0.0 if count == 1 else float(i) / float(count - 1) - 0.5
		var dir := facing.rotated(Vector3.UP, -k * spread)
		var b := Bullet3D.new()
		b.setup(dir, BULLET_SPEED, {
			"damage": (lerpf(8.0, 12.0, p) + bullet_dmg_bonus) * dmg_mult, "knockback": 26.0,
			"hitstop": 0.03, "trauma": 0.09, "life": 1.2, "radius": 0.2,
			"color": Color(0.72, 0.95, 1.0), "from_player": true,
			"pierce": 1 if p >= 0.75 else 0, "posture": 6.0 * posture_mult, "stagger": 0.06,
		})
		get_parent().add_child(b)
		b.global_position = global_position + dir * 0.6
	Juice.punch_zoom(0.015 + 0.02 * p)
	Fx.spark(global_position + facing * 0.6 + Vector3(0, HIT_HEIGHT, 0), facing, p >= 0.75)
	Events.player_shoot.emit()

## ---------- 弹反 ----------

func _start_parry() -> void:
	state = State.PARRY
	_state_t = 0.0
	_parry_cd = PARRY_COOLDOWN
	_parry_t = PARRY_WINDOW + parry_bonus
	hitbox.deactivate()

func _update_parry(delta: float) -> void:
	_state_t += delta
	_parry_t = maxf(0.0, _parry_t - delta)
	facing = _aim_dir(_move_dir())
	velocity = velocity.move_toward(Vector3.ZERO, FRICTION * delta)
	if _state_t >= PARRY_TIME + parry_bonus:
		state = State.FREE

func is_parrying() -> bool:
	return state == State.PARRY and _parry_t > 0.0

# ---------- 见切（完美闪避） ----------

func _perfect_dodge() -> void:
	_perfect_dodge_cd = 0.6
	_perfect_dodges += 1
	_counter_t = COUNTER_TIME
	stamina = minf(stamina_max, stamina + PERFECT_DODGE_STAMINA)
	_parry_t = 0.0
	Audio.play("chime", 0.04, -1.0)
	Juice.slowmo(0.30, 0.32)
	Juice.add_trauma(0.30)
	Juice.punch_zoom(0.055)
	Fx.afterimage(global_position, Color(1.0, 1.0, 1.0))
	Fx.ring(global_position, 3.4, Color(0.78, 0.96, 1.0), 0.30, 0.14)
	Events.perfect_dodge.emit()

func counter_spent() -> void:
	_counter_t = 0.0

## 主场景每次命中回调：算连击 / 吸血
func on_damage_dealt(amount: float) -> void:
	combo += 1
	_combo_decay = 2.2
	if lifesteal > 0.0 and hp < max_hp and amount > 0.0:
		hp = minf(max_hp, hp + amount * lifesteal)
		Events.player_hp_changed.emit(hp, max_hp)

func counter_active() -> bool:
	return _counter_t > 0.0

func perfect_dodges() -> int:
	return _perfect_dodges

func try_parry_bullet(b: Node) -> bool:
	if not is_parrying() or b == null:
		return false
	b.from_player = true
	b.velocity = -b.velocity * 1.7
	b.damage = b.damage * 2.2 * dmg_mult
	b.color = Color(1.0, 0.95, 0.6)
	b.collision_layer = 64
	b.collision_mask = 5
	b.pierce = maxi(b.pierce, 1)
	b._already.clear()
	if b._mat != null:
		b._mat.albedo_color = b.color
		b._mat.emission = b.color
	_parry_success()
	return true

func _parry_success() -> void:
	_parry_t = 0.0
	Audio.play("parry", 0.06)
	Juice.slowmo(0.35, 0.35)
	Juice.hitstop(0.09)
	Juice.add_trauma(0.35)
	Juice.punch_zoom(0.07)
	Fx.ring(global_position, 3.4, Color(0.85, 0.97, 1.0), 0.3, 0.12)
	Fx.spark(global_position + facing * 0.9 + Vector3(0, HIT_HEIGHT, 0), facing, true)
	if heal_on_parry > 0.0 and hp < max_hp:
		hp = minf(max_hp, hp + heal_on_parry)
		Events.player_hp_changed.emit(hp, max_hp)
	if parry_shock > 0.0:
		_parry_shockwave()
	if not Events.victory.is_connected(_on_victory):
		Events.victory.connect(_on_victory)
	if not Events.wave_changed.is_connected(_on_wave):
		Events.wave_changed.connect(_on_wave)
	Events.parry_success.emit()

## 镜返冲击：弹反成功时震开周围敌人（伤害 + 削韧）
func _parry_shockwave() -> void:
	Fx.ring(global_position, 4.4, Color(0.85, 0.97, 1.0), 0.34, 0.16)
	Juice.add_trauma(0.2)
	for e in get_tree().get_nodes_in_group("enemy"):
		if not (e is EnemyBase3D) or e.dead:
			continue
		var to: Vector3 = e.global_position - global_position
		to.y = 0.0
		if to.length() > 4.2:
			continue
		var d: Vector3 = to.normalized() if to.length() > 0.01 else facing
		e._on_hurt({"damage": 8.0 * dmg_mult, "knockback": 70.0, "hitstop": 0.0, "trauma": 0.0,
			"dir": d, "heavy": false, "source": self, "posture": parry_shock, "stagger": 0.3})

## ---------- 处决 ----------

func _try_execute() -> bool:
	var best: EnemyBase3D = null
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] try_execute state=%d cd=%.2f pos=%s" % [state, _execute_cd, str(global_position)])
	var best_d := EXECUTE_RANGE
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is EnemyBase3D and e.is_executable():
			var dd: float = Vector2(global_position.x - e.global_position.x, global_position.z - e.global_position.z).length()
			if dd <= best_d:
				best_d = dd
				best = e
	if best == null:
		return false
	var to_t: Vector3 = best.global_position - global_position
	to_t.y = 0.0
	if to_t.length() > 0.01:
		facing = to_t.normalized()
	_execute_cd = 0.4
	state = State.ATTACK
	_state_t = 0.0
	_active_window = false
	_has_lunged = false
	_heavy_kind = HeavyKind.NONE
	_cfg = {"damage": 0.0, "windup": 0.14, "active": 0.0, "recovery": 0.42, "knockback": 0.0,
		"hitstop": 0.0, "trauma": 0.0, "reach": 0.6, "radius": 1.0, "lunge": 0.0, "heavy": true}
	hitbox.deactivate()
	Audio.play("execute", 0.05)
	Juice.hitstop(0.2)
	Juice.slowmo(0.3, 0.45)
	Juice.add_trauma(0.6)
	Juice.punch_zoom(0.09)
	Fx.ring(best.global_position, 4.6, Color(1.0, 0.92, 0.55), 0.42, 0.18)
	Fx.slash(global_position, facing, 200.0, 2.6, true)
	# 处决伤害 = 固定值 + 目标最大生命百分比，再乘处决倍率
	var raw: float = (EXECUTE_DAMAGE + best.max_hp * EXECUTE_HP_PCT) * execute_mult
	_last_execute_dmg = raw
	var hp_before: float = best.hp
	best.take_execute(self, raw)
	var killed: bool = (not is_instance_valid(best)) or best.dead or best.hp <= 0.0
	# 处决演出：观众席上多来几下血溅与冲击
	Fx.spark(best.global_position + Vector3(0, 1.0, 0), facing, true)
	Fx.spark(best.global_position + Vector3(0, 0.7, 0), -facing, false)
	Fx.ring(global_position, 3.0, Color(1.0, 0.95, 0.75), 0.3, 0.14)
	Fx.afterimage(global_position, Color(1.0, 0.95, 0.8))
	hp = minf(max_hp, hp + execute_heal)
	if killed:
		_execute_kills += 1
		_execute_bonus_heal = EXECUTE_KILL_HEAL + 4.0 * float(_execute_kills - 1)
		hp = minf(max_hp, hp + _execute_bonus_heal)
		Juice.slowmo(0.24, 0.5)
		Juice.hitstop(0.12)
		Juice.add_trauma(0.45)
		Fx.ring(best.global_position, 6.2, Color(1.0, 0.85, 0.45), 0.5, 0.22)
		Audio.play("clear", 0.06, -6.0)
	Events.player_hp_changed.emit(hp, max_hp)
	Events.execute_landed.emit(best.global_position)
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] execute dmg=%.1f killed=%s hp_before=%.1f" % [raw, str(killed), hp_before])
	return true

func execute_kills() -> int:
	return _execute_kills

func last_execute_damage() -> float:
	return _last_execute_dmg

## ---------- 受击 ----------

func is_invulnerable() -> bool:
	return _iframe_t > 0.0

func _on_hurt(info: Dictionary) -> void:
	if _iframe_t > 0.0:
		# 见切：冲刺起手瞬间的无敌帧吃掉这次伤害
		if state == State.DASH and _state_t <= PERFECT_DODGE_WINDOW and _perfect_dodge_cd <= 0.0:
			_perfect_dodge()
		return
	if is_parrying():
		var src = info.get("source")
		if src != null and is_instance_valid(src) and src.has_method("on_parried"):
			src.on_parried()
		_parry_success()
		return
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] player hurt dmg=%.1f source=%s" % [float(info.damage), str(info.get("source"))])
	hp = maxf(0.0, hp - float(info.damage) * (1.0 - clampf(armor, 0.0, 0.6)))
	Audio.play("hurt", 0.08)
	_iframe_t = 0.85
	Juice.hitstop(0.07)
	Juice.add_trauma(0.4)
	Juice.punch_zoom(0.05)
	var d: Vector3 = info.dir
	velocity = d * float(info.knockback) * KNOCK
	Events.player_hp_changed.emit(hp, max_hp)
	Events.player_damaged.emit(float(info.damage))
	Fx.spark(global_position + Vector3(0, HIT_HEIGHT, 0), -d, true)
	if hp <= 0.0:
		_die()

func _on_victory() -> void:
	_victory = true
	_play("victory", 1.0, true)

func _on_wave(_w: int, _t: int) -> void:
	_victory = false

func _die() -> void:
	Events.player_died.emit()
	hp = max_hp
	_counter_t = 0.0
	global_position = Vector3.ZERO
	velocity = Vector3.ZERO
	_iframe_t = 1.6
	Events.player_hp_changed.emit(hp, max_hp)
	Fx.ring(global_position, 6.0, Color(1.0, 0.4, 0.4), 0.45, 0.2)
	Juice.add_trauma(0.8)

func charge_label() -> String:
	if state == State.HEAVY_CHARGE:
		return heavy_kind_name(_resolve_heavy_kind())
	if state == State.DASH_CHARGE:
		if _dash_hold >= DASH_CHARGE_MIN:
			return "冲刺蓄力斩 %d%%" % int(clampf((_dash_hold - DASH_CHARGE_MIN) / (DASH_CHARGE_MAX - DASH_CHARGE_MIN), 0.0, 1.0) * 100.0)
		return ""
	if _shoot_holding and _shoot_hold >= 0.35:
		return "弹幕 %d连" % (5 if _shoot_hold >= SHOOT_CHARGE_MAX * 0.75 else 3)
	return ""

## ---------- 视觉 ----------

func _update_visuals(delta: float = 0.016) -> void:
	# 骨骼动画：按状态切动作（进入攻击/冲刺/弹反的那几帧强制从头播）
	if _anim != null:
		var a := _want_anim()
		var force := _state_t <= 0.03 and (state == State.ATTACK or state == State.DASH
			or state == State.PARRY or state == State.DASH_SLASH)
		_play(a[0], a[1], force)
	# 朝向平滑旋转（减少镜头/角色跳动造成的眩晕）
	if facing.length() > 0.01:
		var want := atan2(facing.x, facing.z)
		rotation.y = lerp_angle(rotation.y, want, clampf(delta * TURN_SPEED, 0.0, 1.0))
	# 状态着色
	var c := Color("#79e6ff")
	if _iframe_t > 0.0:
		c = Color("#e2fbff")
	elif state == State.DASH_CHARGE:
		c = Color("#a8ecff")
	elif state == State.PARRY:
		c = Color("#d6f6ff")
	elif state == State.ATTACK:
		c = Color("#bff3ff")
	_body_mat.albedo_color = c
	_body_mat.emission = Color(c.r * 0.5, c.g * 0.6, c.b * 0.7)
	if _model_body_mat != null:
		if _model_body_mat.albedo_texture != null:
			# 真实人体（皮肤贴图）：只做轻微染色 + 发光，不要把皮肤刷成青色
			_model_body_mat.albedo_color = Color(1, 1, 1).lerp(c, 0.18)
			_model_body_mat.emission = Color(c.r * 0.30, c.g * 0.34, c.b * 0.40)
			_model_body_mat.emission_energy_multiplier = 0.12 if state == State.FREE else 0.5
		else:
			_model_body_mat.albedo_color = c
			_model_body_mat.emission = Color(c.r * 0.5, c.g * 0.6, c.b * 0.7)
			_model_body_mat.emission_energy_multiplier = 0.35 if state == State.FREE else 0.9
	# 刀：攻击时伸长（用了 GLB 模型时隐藏程序化刀）
	_sword.visible = state == State.ATTACK and _model == null
	var len_scale := 1.0
	if state == State.ATTACK:
		len_scale = 1.25
	_sword.scale = Vector3(1.0, 1.0, len_scale)
	# 脚下蓄力环
	var ring_a := 0.0
	var ring_col := Color(1.0, 0.85, 0.4)
	var ring_s := 0.9
	if state == State.HEAVY_CHARGE:
		ring_a = 0.35 + 0.4 * _charged
		ring_s = 0.9 + 2.2 * _charged
		match _resolve_heavy_kind():
			HeavyKind.LAUNCH: ring_col = Color("#8fe0ff")
			HeavyKind.SLAM: ring_col = Color("#ff9a4d")
			HeavyKind.THRUST: ring_col = Color("#fff2a8")
			HeavyKind.SPIN: ring_col = Color("#c9a3ff")
	elif state == State.DASH_CHARGE:
		var p := clampf((_dash_hold - DASH_CHARGE_MIN) / (DASH_CHARGE_MAX - DASH_CHARGE_MIN), 0.0, 1.0)
		ring_a = 0.25 + 0.45 * p
		ring_s = 0.9 + 1.6 * p
		ring_col = Color("#9be8ff")
	elif state == State.PARRY:
		ring_a = 0.5
		ring_s = 1.5
		ring_col = Color("#d6f6ff")
	_ring_mat.albedo_color = Color(ring_col.r, ring_col.g, ring_col.b, ring_a)
	_ring.scale = Vector3(ring_s, 1.0, ring_s)
	_ring.visible = ring_a > 0.01
