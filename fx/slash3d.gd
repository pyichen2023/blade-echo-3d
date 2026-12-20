extends Node3D
## 3D 刀光：地面/空中一片快速扩张并淡出的发光面片

var life := 0.14
var _t := 0.0
var _mat: StandardMaterial3D
var _mi: MeshInstance3D
var _color := Color(0.75, 0.95, 1.0)
var _width := 1.6
var _radius := 2.0
var _heavy := false

func setup(dir: Vector3, radius: float, heavy: bool) -> void:
	_radius = radius
	_heavy = heavy
	life = 0.18 if heavy else 0.13
	_color = Color(1.0, 0.86, 0.45) if heavy else Color(0.75, 0.95, 1.0)
	_width = radius * (0.85 if heavy else 0.55)
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mat.albedo_color = _color
	_mi = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(radius * 2.0, _width)
	_mi.mesh = q
	_mi.material_override = _mat
	add_child(_mi)
	# 躺平在地面 / 稍微倾斜，朝向前方
	var flat := dir.normalized()
	rotation.y = atan2(flat.x, flat.z)
	_mi.rotation_degrees = Vector3(-72.0, 0.0, 0.0)
	_mi.position = flat * (radius * 0.75) + Vector3(0, 0.55, 0)

func _process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	var k := clampf(_t / life, 0.0, 1.0)
	scale = Vector3.ONE * (0.75 + 0.55 * k)
	_mat.albedo_color = Color(_color.r, _color.g, _color.b, 1.0 - k)
