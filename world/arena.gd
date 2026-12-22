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
var _torch_lights: Array = []
var _t := 0.0
var _pots: Array = []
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
	_build_dust()
	_build_moon()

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
			_torch_lights.append(l)
		torch_i += 1

func _build_env() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	# 程序化夜空：顶部深紫 → 地平线猩红，和火把/符文呼应
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.035, 0.028, 0.075)
	sm.sky_horizon_color = Color(0.30, 0.10, 0.11)
	sm.ground_bottom_color = Color(0.02, 0.012, 0.018)
	sm.ground_horizon_color = Color(0.22, 0.09, 0.10)
	sm.sun_angle_max = 12.0
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.42, 0.27, 0.30)
	env.ambient_light_energy = 0.55
	env.fog_enabled = true
	env.fog_light_color = Color(0.17, 0.065, 0.075)
	env.fog_density = 0.010
	env.glow_enabled = false
	we.environment = env
	add_child(we)
	var dl := DirectionalLight3D.new()
	dl.light_color = Color(0.62, 0.66, 0.92)      # 冷月光，与猩红火光拉反差
	dl.light_energy = 0.85
	dl.rotation_degrees = Vector3(-52, -28, 0)
	dl.shadow_enabled = false
	add_child(dl)


## 空气浮尘（CPUParticles3D，核显友好）
func _build_dust() -> void:
	var p := CPUParticles3D.new()
	p.amount = 90
	p.lifetime = 9.0
	p.preprocess = 9.0
	p.randomness = 0.6
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(HALF_X, 2.2, HALF_Z)
	p.direction = Vector3(0, 1, 0)
	p.spread = 35.0
	p.gravity = Vector3(0, 0.05, 0)
	p.initial_velocity_min = 0.05
	p.initial_velocity_max = 0.22
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.4
	p.mesh = _dust_mesh()
	p.material_override = _dust_material()
	p.position = Vector3(0, 2.4, 0)
	add_child(p)

func _dust_mesh() -> Mesh:
	var q := QuadMesh.new()
	q.size = Vector2(0.075, 0.075)
	return q

func _dust_material() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_color = Color(1.0, 0.72, 0.55, 0.35)
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m

## 天上的月轮 + 远景星点
func _build_moon() -> void:
	var moon := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 3.2
	sm.height = 6.4
	sm.radial_segments = 20
	sm.rings = 10
	moon.mesh = sm
	var mm := StandardMaterial3D.new()
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.albedo_color = Color(0.86, 0.88, 1.0)
	mm.emission_enabled = true
	mm.emission = Color(0.72, 0.78, 1.0)
	mm.emission_energy_multiplier = 1.2
	moon.material_override = mm
	moon.position = Vector3(-26.0, 30.0, -46.0)
	add_child(moon)

	# 星点
	var stars := CPUParticles3D.new()
	stars.amount = 70
	stars.lifetime = 30.0
	stars.preprocess = 30.0
	stars.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	stars.emission_box_extents = Vector3(48.0, 14.0, 6.0)
	stars.gravity = Vector3.ZERO
	stars.initial_velocity_min = 0.0
	stars.initial_velocity_max = 0.0
	stars.mesh = _dust_mesh()
	var stm := _dust_material()
	stm.albedo_color = Color(0.85, 0.88, 1.0, 0.75)
	stars.material_override = stm
	stars.position = Vector3(0, 34.0, -52.0)
	add_child(stars)

func _build_pots() -> void:
	clear_pots()
	var spots := [
		Vector3(-3.2, 0, -6.6), Vector3(3.4, 0, -6.6), Vector3(-8.2, 0, 1.2),
		Vector3(8.4, 0, -1.4), Vector3(-1.8, 0, 6.7), Vector3(2.6, 0, 6.6),
	]
	for p in spots:
		var pot := Pot3D.new()
		pot.position = Vector3(p.x, ArenaTerrain.height_at(p.x, p.z), p.z)
		pot.reward = 6
		pot.heal = 8.0 if randf() < 0.3 else 0.0
		add_child(pot)
		_pots.append(pot)

func clear_pots() -> void:
	for p in _pots:
		if is_instance_valid(p):
			p.queue_free()
	_pots.clear()

func _process(delta: float) -> void:
	_t += delta
	for i in _runes.size():
		var r: MeshInstance3D = _runes[i]
		r.rotation.y = _t * (0.15 + 0.08 * float(i))
		# 符文呼吸：亮-暗脉动，越外圈越慢
		var mat := r.material_override as StandardMaterial3D
		if mat != null:
			var pulse := 0.22 + 0.14 * sin(_t * (1.1 + 0.4 * float(i)))
			mat.albedo_color = Color(1.0, 0.22, 0.16, pulse)
	# 火把闪烁
	for i in _torch_lights.size():
		var l: OmniLight3D = _torch_lights[i]
		var n := sin(_t * 7.3 + float(i) * 2.1) * 0.5 + sin(_t * 2.7 + float(i)) * 0.5
		l.light_energy = 2.6 + n * 0.7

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
