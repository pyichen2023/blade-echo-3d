extends MeshInstance3D
## 冲刺残影

var life := 0.24
var _t := 0.0
var _mat: StandardMaterial3D
var _color := Color(0.5, 0.9, 1.0)

func setup(color: Color, radius: float = 0.36, height: float = 1.3) -> void:
	_color = color
	var cap := CapsuleMesh.new()
	cap.radius = radius
	cap.height = height
	mesh = cap
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.albedo_color = Color(color.r, color.g, color.b, 0.4)
	material_override = _mat

func _process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	var a := (1.0 - clampf(_t / life, 0.0, 1.0)) * 0.4
	_mat.albedo_color = Color(_color.r, _color.g, _color.b, a)
