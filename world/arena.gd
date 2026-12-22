extends Node3D
class_name Arena3D
## 3D 竞技场：Blender 建模的地图（arena.glb / pillar.glb）+ 中央符文环 / 火把 / 雾
## 地图模型缺失时自动退回程序化地面与墙（保证任何时候都能跑）

const HALF_X := 12.0
const HALF_Z := 8.0
const FLOOR_Y := 0.0
const MAP_MODEL := "res://assets/models/arena.glb"
const PILLAR_MODEL := "res://assets/models/pillar.glb"
## 火盆位置（与 tools/make_arena_map.py 里的火盆一一对应，贴墙根、在玩家活动区 ±7.4 之外）
const TORCH_POS := [
	Vector3(-11.0, 0.95, -7.85), Vector3(11.0, 0.95, -7.85),
	Vector3(-11.0, 0.95, 7.85), Vector3(11.0, 0.95, 7.85),
]

var _runes: Array = []
var _t := 0.0
var pillar_positions: Array = []
var using_map_model := false
var using_pillar_model := false

func _ready() -> void:
	if not _build_map_model():
		_build_floor()
		_build_walls()
	_build_rune()
	_build_torches()
	_build_env()

## 加载 Blender 建模的地图（地板/墙/门拱/角楼/火盆/瓦砾，纯视觉）
func _build_map_model() -> bool:
	if not ResourceLoader.exists(MAP_MODEL):
		return false
	var ps := load(MAP_MODEL) as PackedScene
	if ps == null:
		return false
	var vis := ps.instantiate()
	vis.name = "MapModel"
	add_child(vis)
	using_map_model = true
	print("[arena] 使用 Blender 地图模型: ", MAP_MODEL)
	return true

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
	mat.albedo_color = Color(1.0, 0.22, 0.16, 0.30)      # 猩红符文环（中央祭坛）
	for i in 3:
		var mi := MeshInstance3D.new()
		var t := TorusMesh.new()
		var r := 0.95 + float(i) * 0.38       # 中央祭坛顶（L2）上的三圈符文
		t.inner_radius = r - 0.035
		t.outer_radius = r
		t.rings = 48
		t.ring_segments = 4
		mi.mesh = t
		mi.material_override = mat.duplicate()
		mi.position.y = ArenaTerrain.LEVEL2_Y + 0.085   # 祭坛台顶（黑曜石盘下方那一级）
		add_child(mi)
		_runes.append(mi)

func _build_torches() -> void:
	var torch_i := 0
	for pos in TORCH_POS:
		var mi := MeshInstance3D.new()
		var s := SphereMesh.new()
		s.radius = 0.16
		s.height = 0.4
		mi.mesh = s
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(1.0, 0.45, 0.18)
		mi.material_override = m
		mi.position = pos + Vector3(0, 1.1, 0)
		add_child(mi)
		if torch_i % 2 == 0:
			var l := OmniLight3D.new()
			l.light_color = Color(1.0, 0.36, 0.18)
			l.light_energy = 2.8
			l.omni_range = 12.0
			l.position = pos + Vector3(0, 1.4, 0)
			add_child(l)
		torch_i += 1

func _build_env() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.020, 0.012, 0.016)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.42, 0.27, 0.28)
	env.ambient_light_energy = 0.50
	env.fog_enabled = true
	env.fog_light_color = Color(0.16, 0.06, 0.07)
	env.fog_density = 0.012
	we.environment = env
	add_child(we)
	var dl := DirectionalLight3D.new()
	dl.light_color = Color(0.62, 0.66, 0.92)      # 冷月光，与猩红火光拉反差
	dl.light_energy = 0.85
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
	var pillar_scene: PackedScene = null
	if ResourceLoader.exists(PILLAR_MODEL):
		pillar_scene = load(PILLAR_MODEL) as PackedScene
	for pos in lay:
		var body := StaticBody3D.new()
		body.collision_layer = 1
		body.collision_mask = 0
		body.position = Vector3(pos.x, ArenaTerrain.height_at(pos.x, pos.z), pos.z)
		var cs := CollisionShape3D.new()
		var cyl := CylinderShape3D.new()
		cyl.radius = 0.7
		cyl.height = 3.0
		cs.shape = cyl
		cs.position.y = 1.5
		body.add_child(cs)
		if pillar_scene != null:
			# Blender 建模石柱（视觉），碰撞体仍由上面的 CylinderShape3D 提供
			var vis := pillar_scene.instantiate()
			vis.name = "PillarModel"
			body.add_child(vis)
			using_pillar_model = true
		else:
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
			rmat.albedo_color = Color(1.0, 0.35, 0.28)
			rmat.emission_enabled = true
			rmat.emission = Color(1.0, 0.25, 0.18)
			rmat.emission_energy_multiplier = 1.6
			ring.material_override = rmat
			ring.position.y = 2.4
			body.add_child(ring)
		# 子弹阻挡
		var blocker := Blocker3D.new()
		body.add_child(blocker)
		add_child(body)
		pillar_positions.append(body)
