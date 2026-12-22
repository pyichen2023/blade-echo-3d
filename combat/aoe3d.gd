extends Node3D
class_name Aoe3D
## 地面 AOE 预警圈：先给出清晰的范围与倒计时，到时爆炸结算伤害。
## 玩家看到红圈就冲刺（可以见切）或走出圈——这是 Boss 战的核心读招反馈。

var radius := 2.4
var windup := 0.9
var damage := 22.0
var knockback := 70.0
var knock_up := 0.0
var color := Color(1.0, 0.32, 0.26)
var hit_player_only := true

var _t := 0.0
var _exploded := false
var _disc: MeshInstance3D
var _disc_mat: StandardMaterial3D
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D

func setup(p_radius: float, p_windup: float, p_damage: float, p_color: Color = Color(1.0, 0.32, 0.26)) -> void:
	radius = p_radius
	windup = p_windup
	damage = p_damage
	color = p_color

func _ready() -> void:
	# 危险区底盘（贴地）
	_disc = MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(radius * 2.0, radius * 2.0)
	_disc.mesh = pm
	_disc_mat = StandardMaterial3D.new()
	_disc_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_disc_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_disc_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_disc_mat.albedo_color = Color(color.r, color.g, color.b, 0.12)
	_disc_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_disc.material_override = _disc_mat
	_disc.position.y = 0.06
	add_child(_disc)
	# 外圈收缩
	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = radius - 0.12
	tm.outer_radius = radius
	tm.rings = 36
	tm.ring_segments = 5
	_ring.mesh = tm
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring_mat.albedo_color = Color(color.r, color.g, color.b, 0.85)
	_ring.material_override = _ring_mat
	_ring.position.y = 0.08
	add_child(_ring)

func _process(delta: float) -> void:
	if _exploded:
		return
	_t += delta
	var k := clampf(_t / maxf(0.05, windup), 0.0, 1.0)
	# 内圈填充随倒计时变亮 + 外圈收缩，给玩家"要炸了"的读数
	_disc_mat.albedo_color = Color(color.r, color.g, color.b, 0.10 + 0.34 * k * k)
	var s := lerpf(1.18, 1.0, k)
	_ring.scale = Vector3(s, 1.0, s)
	_ring_mat.albedo_color = Color(color.r, color.g, color.b, 0.55 + 0.45 * k)
	if _t >= windup:
		_explode()

func _explode() -> void:
	_exploded = true
	var pos := global_position
	Fx.ring(pos, radius * 1.25, color, 0.3, 0.2)
	Fx.spark(pos + Vector3(0, 0.5, 0), Vector3.UP, true)
	Juice.add_trauma(0.18)
	Audio.play("break", 0.15, -8.0)
	var targets: Array = []
	if hit_player_only:
		for p in get_tree().get_nodes_in_group("player"):
			targets.append(p)
	else:
		for e in get_tree().get_nodes_in_group("enemy"):
			targets.append(e)
	for t in targets:
		if not is_instance_valid(t):
			continue
		var d: Vector3 = t.global_position - pos
		if "--dbg" in OS.get_cmdline_user_args():
			print("[dbg] aoe explode at %s r=%.1f target=%s dist=%.1f dmg=%.1f" % [str(pos), radius, str(t.global_position), d.length(), damage])
		d.y = 0.0
		if d.length() > radius + 0.35:
			continue
		if t.has_method("is_invulnerable") and t.is_invulnerable():
			continue
		var dir: Vector3 = d.normalized() if d.length() > 0.05 else Vector3.FORWARD
		if t.has_method("take_aoe"):
			t.take_aoe(damage, dir, knockback)
		elif t.has_method("_on_hurt"):
			t._on_hurt({"damage": damage, "knockback": knockback, "hitstop": 0.05, "trauma": 0.3,
				"dir": dir, "heavy": true, "source": self, "posture": 0.0, "stagger": 0.0})
	queue_free()
