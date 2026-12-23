extends CharacterBody3D
class_name EnemyBase3D
## 3D 敌人基类：血量/韧性/硬直/失衡/处决 + 3D 血条

const KNOCK := 0.5
## ---------- 群体战术常量 ----------
const MAX_ATTACKERS := 2          # 同时最多 2 个敌人出手（联合进攻 / 包围）
const LOW_HP_RATIO := 0.32        # 血量低于 32% → 变胆怯：拉开距离、贴脸才还手
const SQUAD_RING := 2.4           # 近战待机环半径（围住玩家的距离，要小于攻击距离）
const SQUAD_RING_LOW := 5.2       # 残血时的躲避半径

## 残响词条「碎镜」的全局修正（由主场景 / 玩家写入）
static var break_dur_mult := 1.0
static var broken_dmg_mult := 1.5

## 重开一局时重置静态状态（静态变量不会随场景 reload 清空）
static func reset_statics() -> void:
	break_dur_mult = 1.0
	broken_dmg_mult = 1.5
	_attack_tokens = 0
	_slot_phase = 0.0
	_slot_assign = {}
	_logged_anim = {}
	_logged_models = {}

## 角色分工
enum Role { MELEE, FLANKER, RANGED, ANCHOR, STATIC }

@export var max_hp := 100.0
@export var max_posture := 100.0
@export var posture_regen := 14.0
@export var respawn_delay := 0.0
@export var body_radius := 0.5
@export var body_height := 1.1
@export var body_color := Color("#ff5c7a")
@export var broken_time := 2.4
@export var bar_width := 1.2
@export var role := Role.MELEE   # 近战 / 绕后 / 远程 / 高血锚点 / 不动

var hp := 100.0
var reward_currency := 8     # 击杀掉落的灵韵
var speed_mult := 1.0        # 精英词条「狂暴」的移速倍率
var elite := false
var elite_name := ""
var dmg_mult := 1.0          # 敌人造成伤害的层数缩放（主场景写入）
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
## 编队状态
static var _attack_tokens := 0
static var _slot_phase := 0.0
static var _slot_assign := {}        # {instance_id: 角度}
var _slot_angle := 0.0
var _slot_t := 0.0
var _token := false
var _strafe_sign := 1.0
var _anim: AnimationPlayer
var _anim_name := ""
var _hit_anim_t := 0.0
static var _logged_anim := {}
var _flank_wait := 0.0
var _slot_dist := 99.0
var _slot_wait := 0.0
var _model: Node3D
var _flash_from := Color.WHITE        # 白闪的基色（用 GLB 模型时取模型 Body 材质原色）
var _flash_gain := 1.0                # 带贴图的材质：albedo 乘算 >1 才能闪白
var _flash_mats: Array = []           # 模型上所有参与白闪的材质
var _emission_from := Color.BLACK     # 蓄力发光的基色/强度
var _emission_energy_from := 0.5
static var _logged_models := {}

func _ready() -> void:
	add_to_group("enemy")
	_strafe_sign = 1.0 if get_instance_id() % 2 == 0 else -1.0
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
	_flash_from = body_color
	_emission_from = body_color * 0.4
	_emission_energy_from = 0.5
	_setup_model()

## 子类覆盖：返回要加载的 Blender 角色模型文件名（空字符串 = 用程序化胶囊）
func model_file() -> String:
	return ""

## 加载 Blender 建模的角色（有模型就隐藏程序化胶囊及其装饰）
func _setup_model() -> void:
	var f := model_file()
	if f == "":
		return
	var path := "res://assets/models/" + f
	if not ResourceLoader.exists(path):
		return
	var ps := load(path) as PackedScene
	if ps == null:
		return
	_model = ps.instantiate()
	add_child(_model)
	_body.visible = false
	var mats := {}
	_collect_model_mats(_model, mats)
	_bind_model(mats)
	if not _logged_models.has(f):
		_logged_models[f] = true
		print("[enemy] 使用 Blender 模型: ", f)
	_anim = _find_anim_player(_model)
	if _anim != null:
		for n in ["idle", "run", "walk"]:
			if _anim.has_animation(n):
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
		_play_anim("idle", 1.0, true)
		if not _logged_anim.has(f):
			_logged_anim[f] = true
			print("[enemy] 模型动作: ", f, " -> ", _anim.get_animation_list())
	if _mat != null:
		_flash_from = _mat.albedo_color
		_flash_gain = 2.2 if _mat.albedo_texture != null else 1.0
		_emission_from = _mat.emission
		_emission_energy_from = _mat.emission_energy_multiplier

func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var r := _find_anim_player(c)
		if r != null:
			return r
	return null

## 播放敌人动作（同名默认不重启；force=true 从头播）
func _play_anim(anim: String, speed: float = 1.0, force: bool = false) -> void:
	if _anim == null or not _anim.has_animation(anim):
		return
	_anim.speed_scale = speed
	if _anim_name == anim and not force:
		return
	_anim_name = anim
	_anim.play(anim, 0.04 if not force else 0.0)

## 当前该播的动作（子类覆盖；默认：受击 / 失衡 / 待机）
func want_anim() -> Array:
	if _hit_anim_t > 0.0:
		return ["hit", 1.0, _hit_anim_t >= 0.22]
	if broken_t > 0.0:
		return ["break", 1.0, broken_t >= broken_time - 0.05]
	return ["idle", 1.0]

func _collect_model_mats(node: Node, out: Dictionary) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			for i in mi.mesh.get_surface_count():
				var m := mi.get_active_material(i)
				if m != null and m.resource_name != "":
					out[m.resource_name] = m
	for c in node.get_children():
		_collect_model_mats(c, out)

## 子类覆盖：按材质名接管模型材质（Body 由基类接管）
func _bind_model(mats: Dictionary) -> void:
	if mats.has("Body") and mats["Body"] is StandardMaterial3D:
		_mat = mats["Body"]
	# 顺便记下所有要参与白闪的材质（皮肤 / 衣服 / 头发 …）
	_flash_mats.clear()
	for k in mats:
		if k in ["Shield", "Core", "Ring", "Blade", "Eye"]:
			continue          # 这些材质有各自的发光 / 变色逻辑
		var mm = mats[k]
		if mm is StandardMaterial3D:
			_flash_mats.append({
				"mat": mm, "from": mm.albedo_color,
				"gain": 2.2 if mm.albedo_texture != null else 1.0,
			})

## 子类覆盖：额外装饰（武器等）
func _add_extra_visual() -> void:
	pass

## 精英化词条：狂暴（伤害 / 移速 / 掉落） 或 铁壁（血量 / 韧性 / 体型）
func make_elite(kind: String) -> void:
	elite = true
	elite_name = kind
	match kind:
		"fury":
			dmg_mult *= 1.30
			speed_mult = 1.20
			reward_currency = int(round(float(reward_currency) * 2.0))
			body_color = Color(1.0, 0.55, 0.25)
		_:
			elite_name = "iron"
			max_hp = round(max_hp * 1.7)
			hp = max_hp
			max_posture = round(max_posture * 1.5)
			reward_currency = int(round(float(reward_currency) * 2.0))
			body_color = Color(0.95, 0.82, 0.42)
	scale = Vector3.ONE * 1.12
	if _bar_fg != null:
		var m := _bar_fg.material_override as StandardMaterial3D
		if m != null:
			m.albedo_color = Color(1.0, 0.55, 0.2)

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

## ---------- 群体战术 ----------

func _exit_tree() -> void:
	_release_token()

## 血量低于阈值 → 胆怯（会躲开）
func _is_low_hp() -> bool:
	return max_hp > 0.0 and hp <= max_hp * LOW_HP_RATIO

## 攻击令牌：最多 MAX_ATTACKERS 个敌人同时出手
func _take_token() -> bool:
	if _token:
		return true
	if _attack_tokens >= MAX_ATTACKERS:
		return false
	_attack_tokens += 1
	_token = true
	return true

func _release_token() -> void:
	if _token:
		_token = false
		_attack_tokens = maxi(0, _attack_tokens - 1)

## 由实例 id 最小的近战敌人做「主任」，每 0.22s 重新分配包围角度
func _update_squad(delta: float) -> void:
	if role == Role.RANGED or role == Role.STATIC:
		return
	_slot_t -= delta
	if _slot_t > 0.0:
		return
	_slot_t = 0.22
	var list: Array = []
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is EnemyBase3D and not e.dead and e.role != Role.RANGED and e.role != Role.STATIC:
			list.append(e)
	if list.is_empty():
		return
	list.sort_custom(func(a, b): return a.get_instance_id() < b.get_instance_id())
	var leader: EnemyBase3D = list[0]
	if leader != self:
		return
	# 绕后单位 → 玩家背后 ±55° 扇形内平分；其余 → 正面 ±75° 扇形内平分
	var flankers: Array = []
	var others: Array = []
	for e2 in list:
		if e2.role == Role.FLANKER:
			flankers.append(e2)
		else:
			others.append(e2)
	for i in flankers.size():
		var k := 0.0 if flankers.size() == 1 else (float(i) / float(flankers.size() - 1) - 0.5)
		flankers[i]._slot_angle = PI + k * deg_to_rad(110.0)
	for i in others.size():
		var k2 := 0.0 if others.size() == 1 else (float(i) / float(others.size() - 1) - 0.5)
		others[i]._slot_angle = k2 * deg_to_rad(150.0)

## 我的目标角度（相对玩家朝向：0=正面 90=右侧 180=背后）
func _my_slot_angle() -> float:
	return _slot_angle

func _squad_ring() -> float:
	if _is_low_hp():
		return SQUAD_RING_LOW
	if role == Role.FLANKER:
		return SQUAD_RING + 0.2      # 裂兵攻击距离 2.7
	if role == Role.ANCHOR:
		return SQUAD_RING - 0.9      # 铁盾卫攻击距离 1.6
	return SQUAD_RING

## 玩家朝向（水平面单位向量）
func _player_facing(p: Node3D) -> Vector3:
	var raw = p.get("facing") if p != null else null
	if raw != null and raw is Vector3 and (raw as Vector3).length() > 0.01:
		return Vector3(raw.x, 0.0, raw.z).normalized()
	return Vector3.FORWARD

## 包围移动：走向分配给自己的槽位；到位后沿切线绕圈；贴近则略退；互相避让
func _squad_move(p: Node3D, to_p: Vector3, dist: float) -> Vector3:
	var pf := _player_facing(p)
	var ring := _squad_ring()
	var radial: Vector3 = pf.rotated(Vector3.UP, _my_slot_angle()).normalized()
	var target: Vector3 = p.global_position + radial * ring
	var to_target: Vector3 = target - global_position
	to_target.y = 0.0
	_slot_dist = to_target.length()
	var dir := Vector3.ZERO
	if to_target.length() > 0.35:
		dir = to_target.normalized()
	else:
		# 已到位：沿切线绕圈（残血时绕得更急）
		dir = Vector3(-radial.z, 0.0, radial.x) * _strafe_sign * (0.85 if _is_low_hp() else 0.40)
	# 绕后单位：玩家正面对着我 → 沿切线绕到侧后，而不是硬冲
	if role == Role.FLANKER and dist < ring + 1.8 and dist > 0.4:
		if (-to_p.normalized()).dot(pf) > 0.35:
			var side := Vector3(-to_p.z, 0.0, to_p.x).normalized() * _strafe_sign
			dir = (side * 0.9 + dir * 0.35).normalized()
	# 贴脸（<1.3m）略退，但仍保持自己的槽位方向
	if dist < 1.3:
		dir = (dir * 0.35 + (-to_p).normalized() * 0.9).normalized()
	# 残血：玩家靠近就果断拉开
	if _is_low_hp() and dist < ring - 1.0:
		dir = (-to_p).normalized()
	# 同伴之间互相避让（否则 3 个人会挤成一坨）
	for e in get_tree().get_nodes_in_group("enemy"):
		if e == self or not (e is EnemyBase3D) or (e as EnemyBase3D).dead:
			continue
		var dv: Vector3 = global_position - (e as EnemyBase3D).global_position
		dv.y = 0.0
		var dl := dv.length()
		if dl > 0.01 and dl < 1.5:
			dir += dv / dl * (1.0 - dl / 1.5) * 1.4
	return dir.normalized() if dir.length() > 1.0 else dir

## 绕后单位：只从玩家侧后方出手（没绕到就继续绕；1.1s 兜底避免永远不出手）
func _flank_ok(p: Node3D, to_p: Vector3) -> bool:
	if role != Role.FLANKER:
		return true
	var pf: Vector3 = Vector3.FORWARD
	var raw = p.get("facing")
	if raw != null and raw is Vector3 and (raw as Vector3).length() > 0.01:
		pf = Vector3(raw.x, 0.0, raw.z).normalized()
	var behind_dot: float = (-to_p.normalized()).dot(pf)      # 1 = 正背后
	if behind_dot > 0.30:
		_flank_wait = 0.0
		return true
	_flank_wait += get_physics_process_delta_time()
	return _flank_wait > 1.1

## 该不该出手：
##   1) 残血 → 只有被贴身才还手（否则躲开）
##   2) 先走到分配给我的包围槽位再出手（否则所有人都会在来路上挤成一团）
##      —— 3 秒还没到位就放弃绕位（保底，避免卡墙角永远不出手）
func _wants_attack(p: Node3D, to_p: Vector3, dist: float, attack_range: float) -> bool:
	if _is_low_hp():
		return dist < attack_range * 0.35
	# 先走到自己的包围位（角度误差 < 41°，且距离接近环半径）再出手
	var want: Vector3 = _player_facing(p).rotated(Vector3.UP, _my_slot_angle())
	var cur: Vector3 = -to_p.normalized()
	var ok_angle: bool = want.dot(cur) > 0.75
	var ok_dist: bool = absf(dist - _squad_ring()) < 0.95
	if not (ok_angle and ok_dist):
		_slot_wait += get_physics_process_delta_time()
		if _slot_wait < 2.5:
			return false
	else:
		_slot_wait = 0.0
	return dist < attack_range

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

	# 注意顺序：必须先在 _ai 里算出想要的速度，再 move_and_slide（否则 AI 设的 velocity 无效）
	velocity = Vector3(knock.x, 0.0, knock.z)
	knock = knock.lerp(Vector3.ZERO, clampf(1.0 - exp(-9.0 * delta), 0.0, 1.0))
	_update_squad(delta)
	if stagger_t <= 0.0 and broken_t <= 0.0:
		_ai(delta)
	move_and_slide()
	var ex := clampf(global_position.x, -11.0, 11.0)
	var ez := clampf(global_position.z, -7.0, 7.0)
	global_position = Vector3(ex, lerpf(global_position.y, ArenaTerrain.height_at(ex, ez), clampf(delta * 14.0, 0.0, 1.0)), ez)

func _update_visual(delta: float) -> void:
	_hit_anim_t = maxf(0.0, _hit_anim_t - delta)
	if _anim != null:
		var a: Array = want_anim()
		_play_anim(a[0], float(a[1]), a.size() > 2 and bool(a[2]))
	# 白闪
	var target := 1.0 if flash_t > 0.0 else 0.0
	_flash_mix = lerpf(_flash_mix, target, clampf(delta * 30.0, 0.0, 1.0))
	if _mat != null:
		_mat.albedo_color = _flash_from.lerp(Color(_flash_gain, _flash_gain, _flash_gain), _flash_mix)
	# 人形角色不止一个材质（皮肤 / 衣服 / 头发），一起闪才像"受击"
	for fm in _flash_mats:
		var m2: StandardMaterial3D = fm.mat
		if m2 == _mat:
			continue
		var g2: float = float(fm.gain)
		m2.albedo_color = (fm.from as Color).lerp(Color(g2, g2, g2), _flash_mix)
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
		dmg *= broken_dmg_mult
	hp = maxf(0.0, hp - dmg)
	flash_t = 0.075
	_hit_anim_t = 0.25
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

	Events.hit_landed.emit(global_position + Vector3(0, body_height, 0), dmg, bool(info.heavy), dir, bool(info.get("crit", false)))
	_post_hurt(info)
	if hp <= 0.0:
		_die()

func _enter_broken() -> void:
	if dead or broken_t > 0.0:
		return
	Audio.play("break", 0.1)
	broken_t = broken_time * break_dur_mult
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
	_release_token()
	hp = 0.0
	_respawn_t = respawn_delay
	hurtbox.set_deferred("monitorable", false)
	Events.enemy_died.emit(global_position, reward_currency, self)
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
