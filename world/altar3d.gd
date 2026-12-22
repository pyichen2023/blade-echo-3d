extends Node3D
class_name Altar3D
## 灵韵祭坛：每层清场后在场地左侧升起，靠近按 E 打开商店（花灵韵买补给 / 强化 / 遗物）

var active := false
var _t := 0.0
var _prompt: Label3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _shard: MeshInstance3D
var _light: OmniLight3D
var _base: MeshInstance3D
var _spawn_t := 0.0

func _ready() -> void:
	add_to_group("altar")
	# 底座
	_base = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.75
	cm.bottom_radius = 0.95
	cm.height = 0.34
	cm.radial_segments = 12
	_base.mesh = cm
	var bm := StandardMaterial3D.new()
	bm.albedo_color = Color(0.16, 0.15, 0.24)
	bm.roughness = 0.65
	bm.metallic = 0.3
	_base.material_override = bm
	_base.position.y = 0.17
	add_child(_base)
	# 悬浮碎片
	_shard = MeshInstance3D.new()
	var pm := PrismMesh.new()
	pm.size = Vector3(0.42, 0.9, 0.42)
	_shard.mesh = pm
	var sm := StandardMaterial3D.new()
	sm.albedo_color = Color(1.0, 0.86, 0.5)
	sm.emission_enabled = true
	sm.emission = Color(1.0, 0.72, 0.28)
	sm.emission_energy_multiplier = 1.4
	_shard.material_override = sm
	_shard.position.y = 1.15
	add_child(_shard)
	# 光环
	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.92
	tm.outer_radius = 1.08
	tm.rings = 28
	tm.ring_segments = 6
	_ring.mesh = tm
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring_mat.albedo_color = Color(1.0, 0.78, 0.35, 0.0)
	_ring.material_override = _ring_mat
	_ring.position.y = 0.36
	add_child(_ring)
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.72, 0.35)
	_light.light_energy = 0.0
	_light.omni_range = 6.0
	_light.position.y = 1.2
	add_child(_light)
	_prompt = Label3D.new()
	_prompt.text = "E 祭坛 · 灵韵商店"
	_prompt.font_size = 56
	_prompt.pixel_size = 0.005
	_prompt.outline_size = 18
	_prompt.modulate = Color(1.0, 0.9, 0.55)
	_prompt.outline_modulate = Color(0, 0, 0, 0.9)
	_prompt.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_prompt.no_depth_test = true
	_prompt.position = Vector3(0, 1.85, 0)
	_prompt.visible = false
	add_child(_prompt)
	visible = false

func activate() -> void:
	active = true
	visible = true
	_spawn_t = 0.0
	_ring_mat.albedo_color = Color(1.0, 0.78, 0.35, 0.5)
	Fx.ring(global_position + Vector3(0, 0.2, 0), 3.4, Color(1.0, 0.82, 0.4), 0.4, 0.16)
	Audio.play("chime", 0.05, -4.0)

func deactivate() -> void:
	active = false
	visible = false
	_light.light_energy = 0.0
	_prompt.visible = false

func _process(delta: float) -> void:
	if not active:
		return
	_t += delta
	_spawn_t = minf(1.0, _spawn_t + delta * 2.2)
	_shard.rotation.y = _t * 1.4
	_shard.position.y = 1.15 + sin(_t * 2.2) * 0.09
	_shard.scale = Vector3.ONE * (0.6 + 0.4 * _spawn_t)
	_light.light_energy = (1.6 + 0.5 * sin(_t * 3.0)) * _spawn_t
	_ring_mat.albedo_color = Color(1.0, 0.78, 0.35, 0.35 + 0.25 * sin(_t * 4.0))
	_ring.rotation.y = _t * 0.7
	_prompt.visible = true

func in_range(pos: Vector3) -> bool:
	var d: Vector3 = pos - global_position
	d.y = 0.0
	return active and d.length() <= 2.6
