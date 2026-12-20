extends Area3D
class_name Hurtbox3D

signal hurt(info: Dictionary)

var layer := 4          # 4=敌人受击盒(layer3)  16=玩家受击盒(layer5)
var radius := 0.55

func _ready() -> void:
	collision_layer = layer
	collision_mask = 0
	monitoring = false
	monitorable = true
	var cs := CollisionShape3D.new()
	var s := SphereShape3D.new()
	s.radius = radius
	cs.shape = s
	add_child(cs)

func take_hit(info: Dictionary) -> void:
	hurt.emit(info)

func is_invulnerable() -> bool:
	var p := get_parent()
	return p != null and p.has_method("is_invulnerable") and p.is_invulnerable()

func try_parry_bullet(b: Node) -> bool:
	var p := get_parent()
	return p != null and p.has_method("try_parry_bullet") and p.try_parry_bullet(b)
