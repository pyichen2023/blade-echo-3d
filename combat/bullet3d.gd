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
	position.y = HIT_HEIGHT
	area_entered.connect(_on_area_entered)

func _ready() -> void:
	add_to_group("bullet")

func _physics_process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	global_position += velocity * delta
	global_position.y = HIT_HEIGHT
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
