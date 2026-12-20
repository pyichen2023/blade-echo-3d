extends Node3D
class_name Arena3D
## 3D 竞技场：地面（网格 shader）/ 墙 / 柱子 / 火把 / 中央符文环 / 雾

const HALF_X := 12.0
const HALF_Z := 8.0
const FLOOR_Y := 0.0

var _runes: Array = []
var _t := 0.0
var pillar_positions: Array = []

func _ready() -> void:
	_build_floor()
	_build_walls()
	_build_rune()
	_build_torches()
	_build_env()

func _build_floor() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(HALF_X * 2.0 + 4.0, HALF_Z * 2.0 + 4.0)
	mi.mesh = pm
	var mat := ShaderMaterial.new()
	mat.shader = load("res://fx/floor3d.gdshader")
	mi.material_override = mat
	add_child(mi)
	# 场地边界亮线
	var edge := MeshInstance3D.new()
	var eb := BoxMesh.new()
	eb.size = Vector3(HALF_X * 2.0, 0.03, 0.08)
	edge.mesh = eb
	var emat := StandardMaterial3D.new()
	emat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	emat.albedo_color = Color(0.35, 0.85, 1.0, 0.75)
	emat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	emat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	edge.material_override = emat
	for z in [-HALF_Z, HALF_Z]:
		var e := edge.duplicate() as MeshInstance3D
		e.position = Vector3(0, 0.02, z)
		add_child(e)
	var edge2 := MeshInstance3D.new()
	var eb2 := BoxMesh.new()
	eb2.size = Vector3(0.08, 0.03, HALF_Z * 2.0)
	edge2.mesh = eb2
	edge2.material_override = emat
	for x in [-HALF_X, HALF_X]:
		var e := edge2.duplicate() as MeshInstance3D
		e.position = Vector3(x, 0.02, 0)
		add_child(e)

func _build_walls() -> void:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.1, 0.09, 0.18)
	mat.roughness = 0.9
	for cfg in [
		[Vector3(0, 1.4, -HALF_Z - 0.4), Vector3(HALF_X * 2.0 + 1.6, 2.8, 0.8)],
		[Vector3(0, 1.4, HALF_Z + 0.4), Vector3(HALF_X * 2.0 + 1.6, 2.8, 0.8)],
		[Vector3(-HALF_X - 0.4, 1.4, 0), Vector3(0.8, 2.8, HALF_Z * 2.0 + 1.6)],
		[Vector3(HALF_X + 0.4, 1.4, 0), Vector3(0.8, 2.8, HALF_Z * 2.0 + 1.6)],
	]:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = cfg[1]
		mi.mesh = bm
		mi.material_override = mat
		mi.position = cfg[0]
		add_child(mi)

func _build_rune() -> void:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = Color(0.35, 0.75, 1.0, 0.35)
	for i in 3:
		var mi := MeshInstance3D.new()
		var t := TorusMesh.new()
		var r := 2.4 + float(i) * 1.1
		t.inner_radius = r - 0.035
		t.outer_radius = r
		t.rings = 48
		t.ring_segments = 4
		mi.mesh = t
		mi.material_override = mat.duplicate()
		mi.position.y = 0.03
		add_child(mi)
		_runes.append(mi)

func _build_torches() -> void:
	var torch_i := 0
	for pos in [Vector3(-HALF_X + 1.0, 0, -HALF_Z + 1.0), Vector3(HALF_X - 1.0, 0, -HALF_Z + 1.0),
			Vector3(-HALF_X + 1.0, 0, HALF_Z - 1.0), Vector3(HALF_X - 1.0, 0, HALF_Z - 1.0)]:
		var mi := MeshInstance3D.new()
		var s := SphereMesh.new()
		s.radius = 0.16
		s.height = 0.4
		mi.mesh = s
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(1.0, 0.75, 0.35)
		mi.material_override = m
		mi.position = pos + Vector3(0, 1.1, 0)
		add_child(mi)
		if torch_i % 2 == 0:
			var l := OmniLight3D.new()
			l.light_color = Color(1.0, 0.68, 0.35)
			l.light_energy = 2.4
			l.omni_range = 11.0
			l.position = pos + Vector3(0, 1.4, 0)
			add_child(l)
		torch_i += 1

func _build_env() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.03, 0.025, 0.055)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.35, 0.42, 0.6)
	env.ambient_light_energy = 0.55
	env.fog_enabled = true
	env.fog_light_color = Color(0.12, 0.13, 0.25)
	env.fog_density = 0.012
	we.environment = env
	add_child(we)
	var dl := DirectionalLight3D.new()
	dl.light_color = Color(0.72, 0.8, 1.0)
	dl.light_energy = 1.0
	dl.rotation_degrees = Vector3(-52, -28, 0)
	dl.shadow_enabled = false
	add_child(dl)


func _process(delta: float) -> void:
	_t += delta
	for i in _runes.size():
		var r: MeshInstance3D = _runes[i]
		r.rotation.y = _t * (0.15 + 0.08 * float(i))

## 每层柱子布局
func clear_pillars() -> void:
	for p in pillar_positions:
		if is_instance_valid(p):
			p.queue_free()
	pillar_positions.clear()

func build_pillars(layout_index: int) -> void:
	clear_pillars()
	var templates := [
		[Vector3(-5.5, 0, -3.2), Vector3(5.5, 0, -3.2), Vector3(-5.5, 0, 3.2), Vector3(5.5, 0, 3.2)],
		[Vector3(0, 0, -3.6), Vector3(0, 0, 3.6)],
		[Vector3(0, 0, 0), Vector3(-6.4, 0, -3.6), Vector3(6.4, 0, 3.6)],
		[Vector3(-4.2, 0, -2.6), Vector3(4.2, 0, 2.6), Vector3(4.2, 0, -2.6), Vector3(-4.2, 0, 2.6)],
	]
	var lay: Array = templates[layout_index % templates.size()]
	for pos in lay:
		var body := StaticBody3D.new()
		body.collision_layer = 1
		body.collision_mask = 0
		body.position = pos
		var cs := CollisionShape3D.new()
		var cyl := CylinderShape3D.new()
		cyl.radius = 0.7
		cyl.height = 3.0
		cs.shape = cyl
		cs.position.y = 1.5
		body.add_child(cs)
		var mi := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.62
		cm.bottom_radius = 0.72
		cm.height = 3.0
		mi.mesh = cm
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.17, 0.16, 0.3)
		m.roughness = 0.7
		mi.material_override = m
		mi.position.y = 1.5
		body.add_child(mi)
		# 顶部发光环
		var ring := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = 0.66
		tm.outer_radius = 0.78
		ring.mesh = tm
		var rmat := StandardMaterial3D.new()
		rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		rmat.albedo_color = Color(0.45, 0.85, 1.0)
		rmat.emission_enabled = true
		rmat.emission = Color(0.4, 0.8, 1.0)
		rmat.emission_energy_multiplier = 1.2
		ring.material_override = rmat
		ring.position.y = 2.4
		body.add_child(ring)
		# 子弹阻挡
		var blocker := Blocker3D.new()
		body.add_child(blocker)
		add_child(body)
		pillar_positions.append(body)
