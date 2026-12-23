extends Area3D
class_name Bullet3D
## 3D 弹幕子弹（玩家/敌人共用）

const HIT_HEIGHT := 0.9

var velocity := Vector3.ZERO
var life := 1.2
var damage := 8.0
var knockback := 26.0
var hitstop := 0.03
var trauma := 0.06
var pierce := 0
var radius := 0.2
var color := Color(0.8, 0.95, 1.0)
var from_player := true
var posture_dmg := 6.0
var stagger := 0.06

var _t := 0.0
var _already: Array = []
var _dead := false
var _mat: StandardMaterial3D
var _mi: MeshInstance3D

func setup(dir: Vector3, speed: float, cfg: Dictionary) -> void:
	var d := Vector3(dir.x, 0.0, dir.z).normalized()
	velocity = d * speed
	damage = float(cfg.get("damage", 8.0))
	knockback = float(cfg.get("knockback", 26.0))
	hitstop = float(cfg.get("hitstop", 0.03))
	trauma = float(cfg.get("trauma", 0.06))
	pierce = int(cfg.get("pierce", 0))
	life = float(cfg.get("life", 1.2))
	radius = float(cfg.get("radius", 0.2))
	color = cfg.get("color", Color(0.8, 0.95, 1.0))
	from_player = bool(cfg.get("from_player", true))
	posture_dmg = float(cfg.get("posture", 6.0))
	stagger = float(cfg.get("stagger", 0.06))
	collision_layer = 64 if from_player else 32
	collision_mask = 5 if from_player else 17
	monitoring = true
	monitorable = false
	var cs := CollisionShape3D.new()
	var s := SphereShape3D.new()
	s.radius = radius + 0.1
	cs.shape = s
	add_child(cs)
	# 视觉：发光球体
	_mi = MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = radius
	sm.height = radius * 2.0
	sm.radial_segments = 8
	sm.rings = 4
	_mi.mesh = sm
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.albedo_color = color
	_mat.emission_enabled = true
	_mat.emission = color
	_mat.emission_energy_multiplier = 1.6
	_mi.material_override = _mat
	add_child(_mi)
	# 沿飞行方向拉长做拖尾（省掉粒子开销）
	_mi.scale = Vector3(0.7, 0.7, 2.4)
	_mi.rotation.y = atan2(d.x, d.z)
	position.y = ArenaTerrain.height_at(position.x, position.z) + HIT_HEIGHT
	if bool(cfg.get("arrow", false)):
		_mi.visible = false          # 箭矢不用发光球
		_build_arrow(d)
	area_entered.connect(_on_area_entered)

## 箭矢外观：木杆 + 发光箭头 + 两片尾羽（+Z 指向前进方向）
func _build_arrow(dir: Vector3) -> void:
	var holder := Node3D.new()
	holder.name = "Arrow"
	add_child(holder)
	holder.rotation.y = atan2(dir.x, dir.z)
	if "--dbg" in OS.get_cmdline_user_args():
		print("[dbg] 箭矢生成 dir=%s" % str(dir))

	var shaft := MeshInstance3D.new()
	var sm := BoxMesh.new()
	sm.size = Vector3(0.045, 0.045, 0.66)
	shaft.mesh = sm
	var wood := StandardMaterial3D.new()
	wood.albedo_color = Color(0.26, 0.18, 0.12)
	wood.roughness = 0.85
	shaft.material_override = wood
	holder.add_child(shaft)

	var head := MeshInstance3D.new()
	var hm := CylinderMesh.new()
	hm.top_radius = 0.0
	hm.bottom_radius = 0.075
	hm.height = 0.22
	hm.radial_segments = 6
	hm.rings = 1
	head.mesh = hm
	head.rotation.x = PI * 0.5
	head.position.z = 0.40
	var hmat := StandardMaterial3D.new()
	hmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hmat.albedo_color = color
	hmat.emission_enabled = true
	hmat.emission = color
	hmat.emission_energy_multiplier = 2.4
	head.material_override = hmat
	holder.add_child(head)

	for k in 2:
		var fin := MeshInstance3D.new()
		var fm := BoxMesh.new()
		fm.size = Vector3(0.008, 0.12, 0.22)
		fin.mesh = fm
		fin.position.z = -0.31
		fin.rotation.z = PI * 0.25
		fin.rotation.y = PI * 0.25 * float(k) * 2.0
		var fmat := StandardMaterial3D.new()
		fmat.albedo_color = Color(0.72, 0.22, 0.18)
		fin.material_override = fmat
		holder.add_child(fin)

func _ready() -> void:
	add_to_group("bullet")

func _physics_process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	global_position += velocity * delta
	global_position.y = ArenaTerrain.height_at(global_position.x, global_position.z) + HIT_HEIGHT
	# 出界销毁
	if absf(global_position.x) > 15.0 or absf(global_position.z) > 12.0:
		queue_free()
		return
	for a in get_overlapping_areas():
		_try_hit(a)

func _on_area_entered(area: Area3D) -> void:
	_try_hit(area)

func _try_hit(area: Area3D) -> void:
	if _dead or area == null or not is_instance_valid(area):
		return
	if not area.has_method("take_hit"):
		return
	if area in _already:
		return
	if not from_player:
		if area.has_method("try_parry_bullet") and area.try_parry_bullet(self):
			return
		if area.has_method("is_invulnerable") and area.is_invulnerable():
			return
	_already.append(area)
	var info := {
		"damage": damage, "knockback": knockback, "hitstop": hitstop, "trauma": trauma,
		"dir": Vector3(velocity.x, 0, velocity.z).normalized(), "heavy": false,
		"source": self, "bullet": true, "posture": posture_dmg, "stagger": stagger,
	}
	area.take_hit(info)
	if from_player:
		Audio.play("bullet_hit")
		Juice.hitstop(hitstop)
		Juice.add_trauma(trauma)
		Fx.spark(global_position, Vector3.UP, false)
	if pierce <= 0:
		_dead = true
		queue_free()
	else:
		pierce -= 1
