extends Area3D
class_name Hitbox3D
## 3D 攻击判定盒（椭球）：横向圆形判定，纵向拉伸以容许多级台地的高度差

var active := false
var damage := 10.0
var knockback := 30.0
var hitstop := 0.06
var trauma := 0.15
var is_heavy := false
var is_crit := false
var facing := Vector3.FORWARD
var attacker: Node3D
var posture_dmg := 10.0
var stagger := 0.2
var attack_layer := 8
var attack_mask := 4
var _already: Array = []
var _shape: SphereShape3D

func _ready() -> void:
	collision_layer = attack_layer
	collision_mask = attack_mask
	monitoring = true
	monitorable = false
	var cs := CollisionShape3D.new()
	cs.name = "Shape"
	_shape = SphereShape3D.new()
	_shape.radius = 1.0
	cs.shape = _shape
	# 纵向拉到 1.5 倍：站在 L0 也能砍到台阶/祭坛上的目标（高差 1.2m 仍然能命中）
	cs.scale = Vector3(1.0, 1.5, 1.0)
	add_child(cs)
	area_entered.connect(_on_area_entered)

func prepare(cfg: Dictionary, dir: Vector3, from: Node3D) -> void:
	damage = float(cfg.damage)
	knockback = float(cfg.knockback)
	hitstop = float(cfg.hitstop)
	trauma = float(cfg.trauma)
	is_heavy = bool(cfg.get("heavy", false))
	is_crit = bool(cfg.get("crit", false))
	posture_dmg = float(cfg.get("posture", 10.0))
	stagger = float(cfg.get("stagger", 0.2))
	facing = dir
	attacker = from
	# 注意：玩家本体为了朝向会旋转，所以这里用「世界坐标」算偏移，避免被父节点旋转二次叠加
	var flat := Vector3(dir.x, 0.0, dir.z).normalized()
	var world_pos: Vector3 = from.global_position + flat * float(cfg.reach)
	if is_inside_tree():
		# Y 用攻击者脚底高度 + 胸口高度（而不是 0），否则站在 L1/L2 上会全体空刀
		global_position = Vector3(world_pos.x, from.global_position.y + 0.9, world_pos.z)
	else:
		position = flat * float(cfg.reach)
	_shape.radius = float(cfg.radius)
	_already.clear()

func activate() -> void:
	active = true
	await get_tree().physics_frame
	if not active:
		return
	for a in get_overlapping_areas():
		_hit(a)

func deactivate() -> void:
	active = false

func sweep_now() -> void:
	if not active:
		return
	for a in get_overlapping_areas():
		_hit(a)

func _on_area_entered(area: Area3D) -> void:
	if not active:
		return
	_hit(area)

func _hit(area: Area3D) -> void:
	if area == null or not is_instance_valid(area):
		return
	if area in _already or not area.has_method("take_hit"):
		return
	_already.append(area)
	var from_pos: Vector3 = attacker.global_position if is_instance_valid(attacker) else global_position
	var dir: Vector3 = area.global_position - from_pos
	dir.y = 0.0
	if dir.length() < 0.01:
		dir = facing
	dir = dir.normalized()
	area.take_hit({
		"damage": damage, "knockback": knockback, "hitstop": hitstop, "trauma": trauma,
		"dir": dir, "heavy": is_heavy, "crit": is_crit, "source": attacker,
		"posture": posture_dmg, "stagger": stagger,
	})
	Audio.play("hit_heavy" if is_heavy else "hit")
	Juice.hitstop(hitstop)
	Juice.add_trauma(trauma)
	Juice.punch_zoom(0.06 if is_heavy else 0.025)
