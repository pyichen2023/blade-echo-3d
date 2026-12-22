extends Node3D
class_name Pot3D
## 可破坏陶罐：打碎掉灵韵（小概率回血），给地图一点可交互的细节

var broken := false
var reward := 6
var heal := 0.0
var _body: MeshInstance3D
var _hurt: Hurtbox3D
var _t := 0.0

func _ready() -> void:
	add_to_group("pot")
	_body = MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.22
	cm.bottom_radius = 0.30
	cm.height = 0.62
	cm.radial_segments = 10
	cm.rings = 2
	_body.mesh = cm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.42, 0.26, 0.20)
	m.roughness = 0.85
	m.emission_enabled = true
	m.emission = Color(0.35, 0.12, 0.08)
	m.emission_energy_multiplier = 0.35
	_body.material_override = m
	_body.position.y = 0.31
	add_child(_body)
	# 罐口
	var rim := MeshInstance3D.new()
	var rm := TorusMesh.new()
	rm.inner_radius = 0.16
	rm.outer_radius = 0.24
	rm.rings = 12
	rm.ring_segments = 5
	rim.mesh = rm
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(0.55, 0.34, 0.22)
	rim.material_override = rmat
	rim.position.y = 0.62
	add_child(rim)
	_hurt = Hurtbox3D.new()
	_hurt.layer = 4
	_hurt.radius = 0.38
	_hurt.position.y = 0.4
	add_child(_hurt)
	_hurt.hurt.connect(_on_hit)

func _on_hit(info: Dictionary) -> void:
	if broken:
		return
	take_hit(info)

func take_hit(_info: Dictionary) -> void:
	if broken:
		return
	broken = true
	Audio.play("break", 0.2, -6.0)
	Fx.spark(global_position + Vector3(0, 0.4, 0), Vector3.UP, false)
	Fx.ring(global_position, 1.8, Color(0.9, 0.7, 0.45), 0.24, 0.1)
	Events.pot_broken.emit(global_position, reward, heal)
	_hurt.set_deferred("monitorable", false)
	_body.visible = false
	queue_free()

func _process(delta: float) -> void:
	_t += delta
	_body.rotation.y = sin(_t * 0.6) * 0.03
