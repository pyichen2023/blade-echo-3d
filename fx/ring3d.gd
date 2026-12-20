extends Node3D
## 3D 冲击环（失衡/下劈/传送）

var life := 0.3
var _t := 0.0
var _max_r := 3.0
var _color := Color(1, 0.85, 0.4)
var _mat: StandardMaterial3D
var _mi: MeshInstance3D

func setup(max_radius: float, color: Color, duration: float = 0.3, thickness: float = 0.12) -> void:
	_max_r = max_radius
	_color = color
	life = duration
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.albedo_color = color
	_mi = MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 1.0 - thickness
	tor.outer_radius = 1.0
	tor.rings = 24
	tor.ring_segments = 8
	_mi.mesh = tor
	_mi.material_override = _mat
	add_child(_mi)

func _process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
		return
	var k := clampf(_t / life, 0.0, 1.0)
	var r := _max_r * (0.2 + 0.8 * k)
	scale = Vector3(r, 1.0, r)
	_mat.albedo_color = Color(_color.r, _color.g, _color.b, 1.0 - k)
