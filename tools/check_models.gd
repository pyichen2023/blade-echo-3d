extends SceneTree
## 角色模型体检：尺寸 / 材质名 / 是否满足 GDScript 的材质绑定约定
## 运行：godot --path ~/gamedev/3d-echo --headless --script tools/check_models.gd

const MODELS := ["chr_player", "chr_rusher", "chr_shield", "chr_shooter",
	"chr_turret", "chr_boss", "chr_dummy"]
const EXPECT := {
	"chr_player": ["Body", "Blade"],
	"chr_rusher": ["Body", "Blade"],
	"chr_shield": ["Body", "Shield"],
	"chr_shooter": ["Body", "Bow"],
	"chr_turret": ["Body", "Core"],
	"chr_boss": ["Body", "Core"],
	"chr_dummy": ["Body", "Target"],
}

func _collect(node: Node, box: Array, mats: Dictionary, xf: Transform3D) -> void:
	if node is Node3D:
		xf = xf * (node as Node3D).transform
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			var a: AABB = mi.get_aabb()
			for i in 8:
				var p: Vector3 = xf * a.get_endpoint(i)
				if box.is_empty():
					box.append(p)
					box.append(p)
				else:
					box[0] = Vector3(minf(box[0].x, p.x), minf(box[0].y, p.y), minf(box[0].z, p.z))
					box[1] = Vector3(maxf(box[1].x, p.x), maxf(box[1].y, p.y), maxf(box[1].z, p.z))
			for s in mi.mesh.get_surface_count():
				var m := mi.get_active_material(s)
				if m != null and m.resource_name != "":
					mats[m.resource_name] = true
	for c in node.get_children():
		_collect(c, box, mats, xf)

func _initialize() -> void:
	print("=".repeat(78))
	for name in MODELS:
		var path := "res://assets/models/%s.glb" % name
		if not ResourceLoader.exists(path):
			print("[check] %s  缺失!" % name)
			continue
		var inst: Node3D = (load(path) as PackedScene).instantiate()
		var box: Array = []
		var mats := {}
		_collect(inst, box, mats, Transform3D.IDENTITY)
		var size: Vector3 = box[1] - box[0]
		var missing: Array = []
		for need in EXPECT[name]:
			if not mats.has(need):
				missing.append(need)
		print("[check] %-11s 宽=%.2f 高=%.2f 深=%.2f  离地=%.2f  材质=%s  缺少=%s" % [
			name, size.x, size.y, size.z, box[0].y, str(mats.keys()), str(missing)])
		inst.free()
	print("=".repeat(78))
	quit()
