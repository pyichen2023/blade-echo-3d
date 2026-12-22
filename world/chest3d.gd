extends Node3D
class_name Chest3D
## 玛雅宝箱：靠近按 E 打开 → 掀盖 + 猩红爆光 + 掉一份强化（主场景给奖励）

const MODEL := "res://assets/models/chest.glb"

var opened := false
var _lid: Node3D
var _lid_rot := 0.0
var _glow: OmniLight3D
var _prompt: Label3D
var _t := 0.0

func _ready() -> void:
	add_to_group("chest")
	if ResourceLoader.exists(MODEL):
		var ps := load(MODEL) as PackedScene
		if ps != null:
			var m: Node3D = ps.instantiate()
			add_child(m)
			_lid = _find_node_named(m, "ChestLid")
	_glow = OmniLight3D.new()
	_glow.light_color = Color(1.0, 0.32, 0.16)
	_glow.light_energy = 1.1
	_glow.omni_range = 4.5
	_glow.position = Vector3(0, 0.55, 0)
	add_child(_glow)
	_prompt = Label3D.new()
	_prompt.text = "E 开箱"
	_prompt.font_size = 64
	_prompt.pixel_size = 0.0055
	_prompt.outline_size = 20
	_prompt.modulate = Color(1.0, 0.9, 0.45)
	_prompt.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_prompt.no_depth_test = true
	_prompt.position = Vector3(0, 1.0, 0)
	add_child(_prompt)

func _find_node_named(node: Node, nm: String) -> Node3D:
	if String(node.name).begins_with(nm) and node is Node3D:
		return node as Node3D
	for c in node.get_children():
		var r := _find_node_named(c, nm)
		if r != null:
			return r
	return null

func _physics_process(delta: float) -> void:
	_t += delta
	_glow.light_energy = (1.0 + 0.35 * sin(_t * 2.6)) if not opened else maxf(0.0, 2.6 - _lid_rot * 1.2)
	if _prompt != null:
		_prompt.visible = not opened
	if opened and _lid_rot < 1.85:
		_lid_rot = minf(1.85, _lid_rot + delta * 4.2)
		if _lid != null:
			_lid.rotation.x = -_lid_rot

func open() -> bool:
	if opened:
		return false
	opened = true
	Fx.ring(global_position + Vector3(0, 0.3, 0), 3.2, Color(1.0, 0.85, 0.45), 0.32, 0.14)
	Audio.play("execute", 0.25, -4.0)
	Juice.add_trauma(0.25)
	return true
