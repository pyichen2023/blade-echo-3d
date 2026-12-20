extends Area3D
class_name Blocker3D
## 柱子对子弹的阻挡层

func _ready() -> void:
	collision_layer = 1
	collision_mask = 0
	monitoring = false
	monitorable = true
	var cs := CollisionShape3D.new()
	var c := CylinderShape3D.new()
	c.radius = 0.7
	c.height = 3.0
	cs.shape = c
	add_child(cs)

func take_hit(_info: Dictionary) -> void:
	Fx.spark(global_position + Vector3(0, 0.8, 0), Vector3.UP, false)
	Audio.play("bullet_hit", 0.2, -8.0)
