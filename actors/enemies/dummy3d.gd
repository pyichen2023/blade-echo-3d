extends EnemyBase3D
class_name Dummy3D
## 训练假人 3D（会重生）

func _init() -> void:
	max_hp = 120.0
	max_posture = 150.0
	posture_regen = 20.0
	respawn_delay = 1.6
	body_radius = 0.42
	body_height = 1.0
	body_color = Color("#ff5c7a")
	bar_width = 1.1
	role = Role.STATIC

func model_file() -> String:
	return "chr_dummy.glb"
