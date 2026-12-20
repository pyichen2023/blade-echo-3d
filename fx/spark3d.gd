extends Node3D
## 3D 命中火花：一团炸开的粒子

var life := 0.26
var _t := 0.0
var _p: CPUParticles3D

func setup(_dir: Vector3, heavy: bool) -> void:
	life = 0.3 if heavy else 0.2
	_p = CPUParticles3D.new()
	_p.one_shot = true
	_p.emitting = true
	_p.amount = 22 if heavy else 12
	_p.lifetime = life
	_p.explosiveness = 0.95
	_p.direction = Vector3.UP
	_p.spread = 80.0
	_p.initial_velocity_min = 3.0 * (1.5 if heavy else 1.0)
	_p.initial_velocity_max = 7.0 * (1.5 if heavy else 1.0)
	_p.gravity = Vector3(0, -12.0, 0)
	_p.scale_amount_min = 0.05
	_p.scale_amount_max = 0.12
	var m := SphereMesh.new()
	m.radius = 0.07
	m.height = 0.14
	m.radial_segments = 4
	m.rings = 2
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1.0, 0.85, 0.4) if heavy else Color(0.85, 0.95, 1.0)
	m.material = mat
	_p.mesh = m
	add_child(_p)
	# 中心闪光
	var flash := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 0.18 if heavy else 0.12
	s.height = s.radius * 2.0
	flash.mesh = s
	var fm := StandardMaterial3D.new()
	fm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fm.albedo_color = Color(1, 0.95, 0.8)
	flash.material_override = fm
	add_child(flash)

func _process(delta: float) -> void:
	_t += delta
	if _t >= life:
		queue_free()
