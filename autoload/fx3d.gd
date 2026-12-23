extends Node
## 3D 特效生成器

var root3d: Node3D

const Slash3D := preload("res://fx/slash3d.gd")
const Ring3D := preload("res://fx/ring3d.gd")
const Spark3D := preload("res://fx/spark3d.gd")
const Damage3D := preload("res://fx/damage_number3d.gd")
const After3D := preload("res://fx/afterimage3d.gd")

func set_root(n: Node3D) -> void:
	root3d = n

func _t3() -> Node3D:
	if root3d != null and is_instance_valid(root3d):
		return root3d
	return get_tree().current_scene as Node3D

func slash(pos: Vector3, dir: Vector3, _arc_deg: float, radius: float, heavy: bool, color: Color = Color(0, 0, 0, 0)) -> void:
	var n := Slash3D.new()
	n.setup(dir, radius, heavy)
	if color.a > 0.0:
		n._color = color
		n._mat.albedo_color = color
	n.position = pos
	_t3().add_child(n)

func streak(pos: Vector3, dir: Vector3, length: float, color: Color) -> void:
	var n := Slash3D.new()
	n.setup(dir, length, true)
	n._color = color
	n.life = 0.16
	n.position = pos
	_t3().add_child(n)

func ring(pos: Vector3, max_radius: float, color: Color, duration: float = 0.3, width: float = 0.12) -> void:
	var n := Ring3D.new()
	n.setup(max_radius, color, duration, width)
	n.position = Vector3(pos.x, 0.12, pos.z)
	_t3().add_child(n)

func spark(pos: Vector3, dir: Vector3, heavy: bool) -> void:
	var n := Spark3D.new()
	n.setup(dir, heavy)
	n.position = pos
	_t3().add_child(n)

func damage_number(pos: Vector3, amount: float, heavy: bool, crit: bool = false) -> void:
	var n := Damage3D.new()
	n.setup(amount, heavy, crit)
	if crit:
		n.position = pos + Vector3(0, 0.75, 0)
	n.position = pos + Vector3(randf_range(-0.25, 0.25), 0.3, randf_range(-0.25, 0.25))
	_t3().add_child(n)

func afterimage(pos: Vector3, color: Color, radius: float = 0.36, height: float = 1.3) -> void:
	var n := After3D.new()
	n.setup(color, radius, height)
	n.position = pos + Vector3(0, height * 0.5, 0)
	_t3().add_child(n)
