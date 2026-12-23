extends Node3D
## 《刃影残响 3D》主场景：波次 / 房间 / 三选一 / Boss / 教学（3D 版）

const HALF_X := 12.0
const HALF_Z := 8.0
const DOOR_ZONE := Rect2(10.2, -2.2, 1.8, 4.4)   # XZ 平面上的光门区域
const BOSS_ROOM := 5
const FONT_PATH := "res://assets/fonts/ui.ttf"
const COMBO_TIMEOUT := 2.2
## 层数难度曲线：第 N 层敌人的生命 / 伤害倍率（下标 = 层数 - 1）
const FLOOR_HP_SCALE := [1.0, 1.35, 1.75, 2.2]
const FLOOR_DMG_SCALE := [1.0, 1.12, 1.25, 1.40]
## 每次通关一层：生命上限 +12，回复 25% 最大生命（保证血量曲线跟得上）
const FLOOR_MAXHP_GAIN := 12.0
const FLOOR_HEAL_RATIO := 0.25
## 难度模式：0 = 残响（标准） 1 = 修罗（敌人更硬更疼、回血打折、灵韵更多）
const DIFF_NAMES := ["残响", "修罗"]
const DIFF_HP_MULT := [1.0, 1.35]
const DIFF_DMG_MULT := [1.0, 1.25]
const DIFF_HEAL_MULT := [1.0, 0.7]
const DIFF_CURRENCY_MULT := [1.0, 1.3]
const SPAWN_POINTS := [
	Vector3(9.5, 0, -5.5), Vector3(9.5, 0, 5.5), Vector3(-9.5, 0, -5.5), Vector3(-9.5, 0, 5.5),
	Vector3(0, 0, -6.2), Vector3(0, 0, 6.2), Vector3(-10.0, 0, 0), Vector3(9.0, 0, 0),
]

var arena: Arena3D
var player: Player3D
var camera: Camera3D
var dummies: Array = []
var _font: Font
var _hud: CanvasLayer
var _room_label: Label
var _combo_label: Label
var _toast_label: Label
var _hint_label: Label
var _move_name_label: Label
var _counter_label: Label
var _upgrades_label: Label
var _gear_label: Label
var _gear := {}          # {slot: GearItem}
var _gear_drops := 0
# ---- 锁定 & 镜头 ----
var lock_target: EnemyBase3D = null
var _lock_marker: Label3D
var _cam_fov_punch := 0.0
var _look_ahead := Vector3.ZERO
var _execute_zoom_t := 0.0
var _wave_spawning := false
var difficulty := 0
var _diff_label: Label
var _endless := false
# ---- 叙事 / 剧情演出 ----
var _chapter_layer: CanvasLayer
var _chapter_title: Label
var _chapter_sub: Label
var _chapter_t := 0.0
var _chapter_dur := 0.0
var _subtitle_label: Label
var _subtitle_t := 0.0
var _intro_layer: CanvasLayer
var _intro_label: Label
var _intro_t := 0.0
var _intro_active := false
const INTRO_LINES := [
	"七十二年前，山门被自己的回声吞了。",
	"镜渊无底，进去的人只回来半个影子。",
	"你是第十三把刀——前面十二个，都留在了镜子里。",
]
const CHAPTERS := {
	1: ["第一层 · 残垣回廊", "「回声从脚下开始」"],
	2: ["第二层 · 断碑之庭", "「它们记得每一个死者的名字」"],
	3: ["第三层 · 无光井", "「这里没有影子，只有等你举刀的人」"],
	4: ["第四层 · 万镜阶", "「你已经开始分不清哪面镜子是活的」"],
	5: ["第五层 · 镜渊", "「镜渊在等你——它一直等着」"],
}
const BOSS_LINES := {
	0: "镜渊：又一位寻刀的客人……把刀留下，影子我替你收着。",
	2: "镜渊：你斩的每一道影子，都是你砍过的人。",
	3: "镜渊：来——让我看看你的刀，能不能斩断回声。",
}
# ---- 灵韵 & 祭坛商店 ----
var currency := 0
var _currency_label: Label
var _altar: Altar3D
var _shop_open := false
var _shop_layer: CanvasLayer
var _shop_items: Array = []
var _stamina_bars: Array = []
var _stamina_warn_t := 0.0
var _chest: Chest3D
var _hp_fg: ColorRect
var _hp_delay_fg: ColorRect
var _hp_bg: ColorRect
var _hp_display := 100.0
var _hp_delay := 100.0
var _boss_bar_root: Control
var _boss_bar_fg: ColorRect
var _boss_bar_delay: ColorRect
var _boss_bar_posture: ColorRect
var _boss_bar_label: Label
var _boss_ref: EnemyBase3D
var _boss_delay := 1.0
var _combo_frame: ColorRect
var _hurt_flash: ColorRect
var _hurt_flash_t := 0.0
var _vignette: ColorRect
var _tutorial: Tutorial
var _gate: MeshInstance3D
var _gate_mat: StandardMaterial3D

var _combo := 0
var _combo_t := 0.0
var _best_combo := 0
var _hits := 0
var _max_dmg := 0.0

var room_index := 1
var wave_index := 0
var waves: Array = []
var _alive := 0
var _door_open := false
var _pending_upgrade := false
var _upgrade_cards: Array = []
var _upgrade_layer: CanvasLayer
var _boss_mode := false
var _victory_shown := false
var _game_over_shown := false
var _result_layer: CanvasLayer
var _result_kind := ""      # "victory" / "dead"
var _record_coins := 0
var _sandbox := false
var _timer := 0.0
var _toast_t := 0.0
var _cam_shake := Vector3.ZERO
# 相机（黑神话式越肩跟随 + 鼠标拖动转视角）
var cam_yaw := 0.0
var cam_pitch := -0.34
var cam_dist := 6.4
var _cam_fixed := false
var _cam_pos := Vector3(-9.5, 4.0, 8.0)
var _v_was_down := false
var _cursor_free := false
const CAM_SENS := 0.0038

# 测试
var _demo := false
var _shot := false
var _shot_done := false
var _demo_t := 0.0
var _demo_press_t := 0.0
var _demo_attack_cd := 0.0
var _demo_n := 0
var _demo_heavy_idx := 0
var _demo_aim_action := ""
var _demo_aim_release_t := 0.0
var _demo_heavy_t := 0.0
var _dmg_log: Array = []
var _dir_pressed := {}

func _ready() -> void:
	EnemyBase3D.reset_statics()
	_font = _load_font()
	arena = Arena3D.new()
	add_child(arena)

	camera = Camera3D.new()
	camera.fov = 58.0
	camera.position = Vector3(0, 9.0, 9.5)
	add_child(camera)
	camera.make_current()

	player = Player3D.new()
	player.cam = camera
	player.position = Vector3(-9.5, 0, 0)
	add_child(player)

	_build_gate()
	_build_hud()
	_tutorial = Tutorial.new()
	_tutorial.player = player
	add_child(_tutorial)

	Events.hit_landed.connect(_on_hit_landed)
	Events.player_hp_changed.connect(_on_player_hp_changed)
	Events.player_damaged.connect(_on_player_damaged)
	Events.player_stamina_changed.connect(_on_stamina_changed)
	Events.enemy_broken.connect(_on_enemy_broken)
	Events.parry_success.connect(_on_parry_success)
	Events.perfect_dodge.connect(_on_perfect_dodge)
	Events.execute_landed.connect(_on_execute_landed)
	Events.enemy_died.connect(_on_enemy_died)
	Events.player_charge_slash.connect(func(_p): _tutorial.notify("charge_slash"))
	Events.player_shoot.connect(func(): _tutorial.notify("shoot"))
	Events.pot_broken.connect(_on_pot_broken)
	Events.boss_phase.connect(func(p):
		_toast("镜渊 · 第 %d 阶段" % p, 2.0)
		if BOSS_LINES.has(p):
			_show_subtitle(BOSS_LINES[p], 2.8))
	Events.victory.connect(_on_victory)
	Events.player_died.connect(_on_player_died)
	Save.apply_meta(player)
	_on_player_hp_changed(player.hp, player.max_hp)

	_build_lock_marker()

	var args := OS.get_cmdline_user_args()
	_demo = "--demo" in args
	_shot = "--shot" in args
	if "--test-heavies" in args:
		_setup_sandbox()
		_run_heavy_tests()
		return
	if "--test-slash" in args:
		_setup_sandbox()
		_run_slash_tests()
		return
	if "--test-parry" in args:
		_setup_sandbox()
		_run_parry_tests()
		return
	if "--test-execute" in args:
		_setup_sandbox()
		_run_execute_tests()
		return
	if "--test-boss" in args:
		_start_room(BOSS_ROOM)
		_run_boss_test()
		return
	if "--test-room" in args:
		_start_room(1)
		_run_room_test()
		return
	if "--test-move" in args:
		_setup_sandbox()
		_run_move_test()
		return
	if "--test-ai" in args:
		_setup_sandbox()
		_run_ai_test()
		return
	if "--test-dodge" in args:
		_setup_sandbox()
		_run_dodge_test()
		return
	if "--test-upgrades" in args:
		_setup_sandbox()
		_run_upgrade_test()
		return
	if "--test-balance" in args:
		_run_balance_test()
		return
	if "--test-gear" in args:
		_setup_sandbox()
		_run_gear_test()
		return
	if "--test-shop" in args:
		_start_room(1)
		_run_shop_test()
		return
	if "--test-pot" in args:
		_start_room(1)
		_run_pot_test()
		return
	if "--test-boss2" in args:
		_start_room(BOSS_ROOM)
		_run_boss2_test()
		return
	if "--test-elite" in args:
		_setup_sandbox()
		_run_elite_test()
		return
	if "--test-lock" in args:
		_setup_sandbox()
		_run_lock_test()
		return
	if "--test-exec2" in args:
		_setup_sandbox()
		_run_exec2_test()
		return
	if "--test-save" in args:
		_setup_sandbox()
		_run_save_test()
		return
	if "--training" in args:
		_enter_training()
		return
	if "--test-difficulty" in args:
		_start_room(1)
		_run_difficulty_test()
		return
	if _demo:
		_setup_sandbox()
		player.position = Vector3(-1.2, 0, 0)
		dummies[0].position = Vector3(0.6, 0, 0)
		dummies[0]._spawn_pos = dummies[0].position
		return

	if "--difficulty2" in args:
		difficulty = 1
	_diff_label.text = DIFF_NAMES[clampi(difficulty, 0, 1)]
	_start_room(1)
	if not (_demo or _shot or _is_test_args(args)) and not ("--difficulty2" in args):
		_play_intro()

## 训练场：三只木桩（普通 / 盾卫 / 傀儡），不掉血、不计灵韵，专练连招与弹反
func _enter_training() -> void:
	for e in get_tree().get_nodes_in_group("enemy"):
		e.queue_free()
	for b in get_tree().get_nodes_in_group("bullet"):
		b.queue_free()
	_alive = 0
	_door_open = false
	_boss_mode = false
	_sandbox = true
	waves = []
	arena.build_pillars(0)
	arena._build_pots()
	player.global_position = Vector3(0, 0, 0)
	player.velocity = Vector3.ZERO
	player.hp = player.max_hp
	Events.player_hp_changed.emit(player.hp, player.max_hp)
	var specs := [
		["dummy", Vector3(4.0, 0, 0)],
		["shield", Vector3(2.5, 0, 3.0)],
		["turret", Vector3(-3.5, 0, 2.5)],
	]
	for sp in specs:
		var e := _make_enemy(sp[0])
		e.position = sp[1]
		e.respawn_delay = 2.2
		add_child(e)
	if _tutorial != null:
		_tutorial.active = true
	_show_chapter("训 练 场", "木桩不掉血、敌人会重生 · 出生点在这 · 按 Tab 看键位 · R 重开", 3.2)
	_toast("训练场：随便打，按 R 重开", 2.4)
	Audio.set_music("calm")

func _is_test_args(args: PackedStringArray) -> bool:
	for a in args:
		if String(a).begins_with("--test"):
			return true
	return false

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		# 鼠标滑动直接转视角（无需按键）
		cam_yaw -= event.relative.x * CAM_SENS
		cam_pitch = clampf(cam_pitch - event.relative.y * CAM_SENS * 0.8, -0.85, 0.25)
	elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		_cursor_free = true
	elif event is InputEventMouseButton and event.pressed:
		if _cursor_free:
			_cursor_free = false
			return
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			cam_dist = clampf(cam_dist - 0.5, 3.6, 10.0)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			cam_dist = clampf(cam_dist + 0.5, 3.6, 10.0)

func _build_lock_marker() -> void:
	_lock_marker = Label3D.new()
	_lock_marker.text = "◎"
	_lock_marker.font_size = 96
	_lock_marker.pixel_size = 0.006
	_lock_marker.outline_size = 18
	_lock_marker.modulate = Color(1.0, 0.88, 0.4)
	_lock_marker.outline_modulate = Color(0, 0, 0, 0.85)
	_lock_marker.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_lock_marker.no_depth_test = true
	_lock_marker.visible = false
	add_child(_lock_marker)

## 锁定 / 换目标（Q 键）：锁最近的敌人，再按一次切换下一个，没有目标则解除
func _toggle_lock() -> void:
	var list: Array = []
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is EnemyBase3D and not (e as EnemyBase3D).dead:
			list.append(e)
	if list.is_empty():
		lock_target = null
		return
	# 按距离排序
	list.sort_custom(func(a, b):
		return player.global_position.distance_to(a.global_position) < player.global_position.distance_to(b.global_position))
	if lock_target == null or not is_instance_valid(lock_target) or lock_target.dead:
		lock_target = list[0]
	else:
		var idx := list.find(lock_target)
		lock_target = list[(idx + 1) % list.size()] if idx >= 0 else list[0]
	Audio.play("chime", 0.08, -8.0)
	_toast("锁定：%s" % ("精英·" + lock_target.elite_name if lock_target.elite else "目标"), 1.0)
	if _tutorial != null:
		_tutorial.notify("lock")

func _update_lock() -> void:
	if lock_target != null and (not is_instance_valid(lock_target) or lock_target.dead):
		lock_target = null
	player.lock_target = lock_target
	if _lock_marker == null:
		return
	if lock_target == null:
		_lock_marker.visible = false
		return
	_lock_marker.visible = true
	_lock_marker.position = lock_target.global_position + Vector3(0, lock_target.body_height + 0.75 + 0.1 * sin(_timer * 6.0), 0)

func _load_font() -> Font:
	if FileAccess.file_exists(FONT_PATH):
		var f := FontFile.new()
		f.load_dynamic_font(FONT_PATH)
		return f
	return ThemeDB.fallback_font

func _build_gate() -> void:
	_gate = MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.35, 2.6, 3.6)
	_gate.mesh = bm
	_gate_mat = StandardMaterial3D.new()
	_gate_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_gate_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_gate_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_gate_mat.albedo_color = Color(0.5, 0.95, 1.0, 0.0)
	_gate.material_override = _gate_mat
	_gate.position = Vector3(HALF_X - 0.25, 1.3, 0.0)
	add_child(_gate)

func _build_hud() -> void:
	_hud = CanvasLayer.new()
	_hud.layer = 3
	add_child(_hud)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud.add_child(root)

	_room_label = _mk(root, Vector2(16, 10), 13, Color(0.95, 0.95, 1.0))
	_mk(root, Vector2(16, 28), 11, Color(0.72, 0.95, 1.0)).text = "刃影残响 3D · M1"
	_combo_label = _mk(root, Vector2(16, 74), 15, Color(1.0, 0.86, 0.35))
	_toast_label = _mk(root, Vector2(330, 96), 15, Color(1.0, 0.9, 0.45))
	_hint_label = _mk(root, Vector2(16, 508), 10, Color(1, 1, 1, 0.55))
	_hint_label.text = "WASD移动  滑动鼠标=转视角  滚轮缩放  V=固定镜头  Esc=释放鼠标  左键/J轻击  右键/K重击(↑上挑 ↓下劈 ←→突刺 原地回旋斩)  L弹幕  M弹反  E处决  Q锁定  空格=闪避(瞬间)/按住蓄力斩(耗1格体力)  C/F跳跃  Tab帮助"

	_vignette = ColorRect.new()
	_vignette.color = Color(0.5, 0.02, 0.05, 0.0)
	_vignette.set_anchors_preset(Control.PRESET_FULL_RECT)
	_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_vignette)
	_hurt_flash = ColorRect.new()
	_hurt_flash.color = Color(1.0, 0.15, 0.2, 0.0)
	_hurt_flash.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hurt_flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_hurt_flash)

	_hp_bg = ColorRect.new()
	_hp_bg.position = Vector2(14, 46)
	_hp_bg.size = Vector2(194, 14)
	_hp_bg.color = Color(0, 0, 0, 0.62)
	root.add_child(_hp_bg)
	_hp_delay_fg = ColorRect.new()
	_hp_delay_fg.position = Vector2(16, 48)
	_hp_delay_fg.size = Vector2(190, 10)
	_hp_delay_fg.color = Color(0.85, 0.24, 0.30)
	root.add_child(_hp_delay_fg)
	_hp_fg = ColorRect.new()
	_hp_fg.position = Vector2(16, 48)
	_hp_fg.size = Vector2(190, 10)
	_hp_fg.color = Color("#5fd0ff")
	root.add_child(_hp_fg)
	# 血条上的刻度（每 20% 一格）
	for i in 4:
		var tick := ColorRect.new()
		tick.position = Vector2(16 + 38.0 * float(i + 1), 48)
		tick.size = Vector2(1, 10)
		tick.color = Color(0, 0, 0, 0.45)
		root.add_child(tick)

	for i in 5:
		var bg := ColorRect.new()
		bg.position = Vector2(16 + i * 52, 66)
		bg.size = Vector2(48, 7)
		bg.color = Color(0, 0, 0, 0.6)
		root.add_child(bg)
		var fg := ColorRect.new()
		fg.position = Vector2(17 + i * 52, 67)
		fg.size = Vector2(46, 5)
		fg.color = Color("#9cf0c8")
		root.add_child(fg)
		_stamina_bars.append(fg)

	_move_name_label = _mk(root, Vector2(0, 0), 12, Color(1, 0.88, 0.45))
	_subtitle_label = _mk(root, Vector2(150, 392), 13, Color(0.92, 0.95, 1.0))
	_subtitle_label.size = Vector2(560, 24)
	_subtitle_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_counter_label = _mk(root, Vector2(16, 92), 12, Color(1.0, 0.92, 0.6))
	_upgrades_label = _mk(root, Vector2(16, 440), 10, Color(0.68, 0.78, 0.92))
	_upgrades_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_upgrades_label.size = Vector2(300, 60)
	_diff_label = _mk(root, Vector2(104, 28), 10, Color(0.85, 0.8, 0.95))
	_diff_label.text = "残响"
	_currency_label = _mk(root, Vector2(16, 112), 12, Color(1.0, 0.86, 0.45))
	_currency_label.text = "灵韵 0"
	_gear_label = _mk(root, Vector2(600, 10), 10, Color(0.9, 0.86, 0.72))
	_gear_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_gear_label.size = Vector2(250, 60)
	_gear_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_build_boss_bar(root)

func _build_boss_bar(root: Control) -> void:
	_boss_bar_root = Control.new()
	_boss_bar_root.position = Vector2(232, 30)
	_boss_bar_root.size = Vector2(400, 46)
	_boss_bar_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_boss_bar_root.visible = false
	root.add_child(_boss_bar_root)
	var bg := ColorRect.new()
	bg.position = Vector2(0, 18)
	bg.size = Vector2(400, 14)
	bg.color = Color(0, 0, 0, 0.68)
	_boss_bar_root.add_child(bg)
	_boss_bar_delay = ColorRect.new()
	_boss_bar_delay.position = Vector2(2, 20)
	_boss_bar_delay.size = Vector2(396, 10)
	_boss_bar_delay.color = Color(0.9, 0.3, 0.35)
	_boss_bar_root.add_child(_boss_bar_delay)
	_boss_bar_fg = ColorRect.new()
	_boss_bar_fg.position = Vector2(2, 20)
	_boss_bar_fg.size = Vector2(396, 10)
	_boss_bar_fg.color = Color(0.72, 0.6, 1.0)
	_boss_bar_root.add_child(_boss_bar_fg)
	# 阶段刻度（66% / 33%）
	for k in [0.33, 0.66]:
		var tick := ColorRect.new()
		tick.position = Vector2(2 + 396.0 * k, 18)
		tick.size = Vector2(2, 14)
		tick.color = Color(1.0, 0.9, 0.55, 0.9)
		_boss_bar_root.add_child(tick)
	# 韧性条
	var pbg := ColorRect.new()
	pbg.position = Vector2(0, 34)
	pbg.size = Vector2(400, 5)
	pbg.color = Color(0, 0, 0, 0.55)
	_boss_bar_root.add_child(pbg)
	_boss_bar_posture = ColorRect.new()
	_boss_bar_posture.position = Vector2(1, 35)
	_boss_bar_posture.size = Vector2(0, 3)
	_boss_bar_posture.color = Color("#7de2ff")
	_boss_bar_root.add_child(_boss_bar_posture)
	_boss_bar_label = _mk(_boss_bar_root, Vector2(0, 0), 12, Color(0.95, 0.9, 1.0))
	_boss_bar_label.size = Vector2(400, 18)
	_boss_bar_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_boss_bar_label.text = "镜渊 · 回声之主"

func _combo_rating(n: int) -> Array:
	if n >= 30:
		return ["S", Color(1.0, 0.85, 0.3)]
	if n >= 18:
		return ["A", Color(1.0, 0.65, 0.35)]
	if n >= 10:
		return ["B", Color(0.75, 0.92, 1.0)]
	if n >= 5:
		return ["C", Color(0.7, 0.85, 0.75)]
	return ["", Color.WHITE]

func _mk(parent: Control, pos: Vector2, size: int, color: Color) -> Label:
	var l := Label.new()
	l.position = pos
	l.add_theme_font_override("font", _font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("outline_size", 3)
	parent.add_child(l)
	return l

# ==================== 关卡 ====================

func _start_room(n: int) -> void:
	room_index = n
	Juice.freeze = false
	_close_shop()
	if _altar != null and is_instance_valid(_altar):
		_altar.deactivate()
	_clear_room()
	_wave_spawning = false
	_door_open = false
	_pending_upgrade = false
	wave_index = 0
	_boss_mode = false
	player.global_position = Vector3(-9.5, 0, 0)
	player.velocity = Vector3.ZERO
	if n > 1 and not _is_boss_floor(n):
		# 层间成长：生命上限 +12，回复 25% 最大生命
		player.max_hp += FLOOR_MAXHP_GAIN
		player.hp = minf(player.max_hp, player.hp + player.max_hp * FLOOR_HEAL_RATIO * _heal_mult())
		Events.player_hp_changed.emit(player.hp, player.max_hp)
		_toast("休整：生命上限 +%d，回复 %d%% 生命" % [int(FLOOR_MAXHP_GAIN), int(FLOOR_HEAL_RATIO * 100.0)], 2.4)
	if _is_boss_floor(n):
		_boss_mode = true
		Audio.set_music("boss")
		waves = []
		_toast("第 %d 层 · Boss 镜渊" % n, 3.0)
		if CHAPTERS.has(5) and n == BOSS_ROOM:
			_show_chapter(CHAPTERS[5][0], CHAPTERS[5][1])
		_show_subtitle(BOSS_LINES[0], 3.0)
		Audio.play("tele", 0.0, 0.0)
		arena.build_pillars(99)   # 空场
		arena.clear_pillars()
		arena.clear_pots()
		var b := Boss3D.new()
		b.position = Vector3(6.0, 0, 0)
		b.dmg_mult = _floor_dmg_scale(BOSS_ROOM)
		add_child(b)
		_alive = 1
		_update_room_label()
		return
	arena.build_pillars(n - 1)
	arena._build_pots()
	if n == 1:
		_spawn_training_dummy()
	Audio.set_music("calm")
	_spawn_chest()
	if CHAPTERS.has(n):
		_show_chapter(CHAPTERS[n][0], CHAPTERS[n][1])
	waves = _build_waves(n)
	_toast("第 %d 层" % n)
	_spawn_wave(0)

## 每层一个宝箱（放在 L1 平台右后角；按 E 打开 → 回血 + 一次三选一强化）
## 第 1 层的训练假人（角落，不会追人，用来熟悉连招/重击/削韧）
func _spawn_training_dummy() -> void:
	for d in get_tree().get_nodes_in_group("training_dummy"):
		d.queue_free()
	var dm := Dummy3D.new()
	dm.add_to_group("training_dummy")
	dm.position = Vector3(-7.6, ArenaTerrain.height_at(-7.6, -3.2), -3.2)
	dm.respawn_delay = 2.0
	add_child(dm)
	var lbl := Label3D.new()
	lbl.text = "训练假人"
	lbl.font_size = 48
	lbl.pixel_size = 0.004
	lbl.outline_size = 16
	lbl.modulate = Color(1.0, 0.85, 0.6)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.position = Vector3(0, 2.0, 0)
	dm.add_child(lbl)

func _spawn_altar() -> void:
	if _altar == null or not is_instance_valid(_altar):
		_altar = Altar3D.new()
		add_child(_altar)
	_altar.position = Vector3(-6.2, ArenaTerrain.height_at(-6.2, 3.4), 3.4)
	_altar.activate()

func _spawn_chest() -> void:
	for c in get_tree().get_nodes_in_group("chest"):
		c.queue_free()
	var chest := Chest3D.new()
	var cx := 5.3
	var cz := 3.3
	chest.position = Vector3(cx, ArenaTerrain.height_at(cx, cz), cz)
	add_child(chest)
	_chest = chest

func _try_open_chest() -> void:
	if _chest == null or not is_instance_valid(_chest) or _chest.opened:
		return
	var d: Vector3 = _chest.global_position - player.global_position
	d.y = 0.0
	if d.length() > 2.0:
		return
	if _chest.open():
		player.hp = minf(player.max_hp, player.hp + 30.0 * _heal_mult())
		Events.player_hp_changed.emit(player.hp, player.max_hp)
		_drop_gear(room_index)
		_toast("宝箱：回复 30 HP + 遗物掉落", 2.2)
		if _tutorial != null:
			_tutorial.notify("chest")

## 遗物掉落：自动与当前槽位比较，更强则换上（换下的旧遗物属性精确回退）
func _drop_gear(floor_num: int) -> GearItem:
	var item := GearItem.roll(floor_num)
	_gear_drops += 1
	var cur = _gear.get(item.slot, null)
	var equipped_txt := ""
	if cur == null or item.power() > cur.power():
		if cur != null:
			(cur as GearItem).apply(player, -1)
		item.apply(player, 1)
		_gear[item.slot] = item
		equipped_txt = "已装备 " + item.summary()
	else:
		equipped_txt = "比当前 %s 弱，未更换" % (cur as GearItem).display_name()
	_toast("遗物·%s" % equipped_txt, 3.0)
	_refresh_gear_hud()
	Events.player_hp_changed.emit(player.hp, player.max_hp)
	return item

func _refresh_gear_hud() -> void:
	if _gear_label == null:
		return
	var lines: Array = []
	for slot in GearItem.SLOT_ORDER:
		var it = _gear.get(slot, null)
		if it == null:
			lines.append("%s：—" % GearItem.SLOT_NAMES[slot])
		else:
			var g: GearItem = it
			lines.append("%s：%s %s" % [GearItem.SLOT_NAMES[slot], g.item_name, GearItem.RARITY_NAME[g.rarity]])
	_gear_label.text = "遗物\n" + "\n".join(lines)

func _gear_summary() -> Array:
	var out: Array = []
	for slot in GearItem.SLOT_ORDER:
		var it = _gear.get(slot, null)
		if it != null:
			out.append((it as GearItem).summary())
	return out

func _clear_room() -> void:
	for e in get_tree().get_nodes_in_group("enemy"):
		e.queue_free()
	for b in get_tree().get_nodes_in_group("bullet"):
		b.queue_free()
	_alive = 0

## 每层波次脚本：主题化（第1层教学混编 / 第2层盾阵 / 第3层远程压制 / 第4层精英混编）
const FLOOR_WAVES := {
	1: [["rusher", "rusher"], ["rusher", "shooter"], ["rusher", "rusher", "shooter"]],
	2: [["rusher", "shield", "shooter"], ["shield", "rusher", "rusher"], ["shield", "shooter", "shooter", "rusher"]],
	3: [["shooter", "shooter", "rusher", "rusher"], ["shield", "shield", "shooter", "turret"], ["rusher", "rusher", "shooter", "shooter", "turret"]],
	4: [["shield", "rusher", "rusher", "turret"], ["shield", "shield", "shooter", "shooter", "turret"], ["rusher", "rusher", "shooter", "turret", "shield"]],
}

func _build_waves(n: int) -> Array:
	if FLOOR_WAVES.has(n):
		var res: Array = []
		for w in FLOOR_WAVES[n]:
			res.append(w.duplicate())
		return res
	# 无尽模式（>4 层）：层数越高越肉越多
	var res2: Array = []
	var src: Array = FLOOR_WAVES[4]
	for w in src:
		var wave: Array = []
		for k in w:
			wave.append(k)
		res2.append(wave)
	return res2

func _floor_hp_scale(n: int) -> float:
	var base := 0.0
	if n - 1 < FLOOR_HP_SCALE.size():
		base = float(FLOOR_HP_SCALE[n - 1])
	else:
		base = float(FLOOR_HP_SCALE[FLOOR_HP_SCALE.size() - 1]) * (1.0 + 0.22 * float(n - FLOOR_HP_SCALE.size()))
	return base * float(DIFF_HP_MULT[clampi(difficulty, 0, 1)])

func _floor_dmg_scale(n: int) -> float:
	var base := 0.0
	if n - 1 < FLOOR_DMG_SCALE.size():
		base = float(FLOOR_DMG_SCALE[n - 1])
	else:
		base = float(FLOOR_DMG_SCALE[FLOOR_DMG_SCALE.size() - 1]) * (1.0 + 0.15 * float(n - FLOOR_DMG_SCALE.size()))
	return base * float(DIFF_DMG_MULT[clampi(difficulty, 0, 1)])

## 治疗量按难度打折（修罗 70%）
func _heal_mult() -> float:
	return float(DIFF_HEAL_MULT[clampi(difficulty, 0, 1)])

func _is_boss_floor(n: int) -> bool:
	return n >= BOSS_ROOM and n % BOSS_ROOM == 0

const ENEMY_CN := {
	"rusher": "裂兵", "shield": "铁盾卫", "shooter": "影弓手", "turret": "镜傀儡", "dummy": "木桩",
}

func _spawn_wave(i: int) -> void:
	if _wave_spawning:
		return
	wave_index = i
	if i >= waves.size():
		_on_room_cleared()
		return
	_wave_spawning = true
	var my_room := room_index
	var kinds: Array = waves[i]
	var pts := SPAWN_POINTS.duplicate()
	pts.shuffle()
	# 1) 先亮传送门预警（给玩家 0.7s 找位置）
	var spots: Array = []
	for k in kinds.size():
		var p: Vector3 = pts[k % pts.size()] + Vector3(randf_range(-0.8, 0.8), 0, randf_range(-0.8, 0.8))
		p.y = ArenaTerrain.height_at(p.x, p.z)
		spots.append(p)
		_spawn_portal(p, Color(1.0, 0.35, 0.45) if k < kinds.size() - (1 if i == waves.size() - 1 else 0) else Color(1.0, 0.75, 0.3))
	Audio.play("warn", 0.08, -8.0)
	# 波次横幅
	var names: Array = []
	for k in kinds:
		names.append(ENEMY_CN.get(k, k))
	var counts := {}
	for nm in names:
		counts[nm] = int(counts.get(nm, 0)) + 1
	var parts: Array = []
	for nm in counts:
		parts.append("%s×%d" % [nm, counts[nm]])
	var is_last := i == waves.size() - 1
	_toast("%s第 %d/%d 波 · %s" % ["【最终波】" if is_last else "", i + 1, waves.size(), " ".join(parts)], 1.8)
	await get_tree().create_timer(0.7, true, false, true).timeout
	if not is_inside_tree() or my_room != room_index:
		return      # 换层了，这次刷怪作废
	# 2) 落地生成
	var used := 0
	for k in kinds:
		var e: EnemyBase3D = _make_enemy(k)
		if e == null:
			continue
		var p: Vector3 = spots[used % spots.size()]
		e.position = p
		e.max_hp = round(e.max_hp * _floor_hp_scale(room_index))
		e.hp = e.max_hp
		e.dmg_mult = _floor_dmg_scale(room_index)
		add_child(e)
		Fx.ring(p, 2.2, Color(1.0, 0.5, 0.5), 0.3, 0.12)
		# 精英化：越深越多，第 4 层起必出
		var must_elite := used == 0 and room_index >= 4
		if must_elite or randf() < _elite_chance(room_index):
			e.make_elite("fury" if randf() < 0.5 else "iron")
			Fx.ring(e.global_position, 2.2, Color(1.0, 0.75, 0.3), 0.3, 0.12)
		_alive += 1
		used += 1
	_wave_spawning = false
	Events.wave_changed.emit(i + 1, waves.size())
	_update_room_label()
	if not _boss_mode and i == 0:
		Audio.set_music("battle")

## 传送门预警：地面光环 + 竖直光柱（0.7s 后自然消散）
func _spawn_portal(pos: Vector3, col: Color) -> void:
	Fx.ring(pos, 1.9, col, 0.7, 0.12)
	var pillar := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.55
	cm.bottom_radius = 0.9
	cm.height = 2.6
	cm.radial_segments = 12
	pillar.mesh = cm
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.albedo_color = Color(col.r, col.g, col.b, 0.34)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	pillar.material_override = m
	pillar.position = pos + Vector3(0, 1.3, 0)
	add_child(pillar)
	var tw := create_tween()
	tw.tween_property(m, "albedo_color", Color(col.r, col.g, col.b, 0.0), 0.75)
	tw.parallel().tween_property(pillar, "scale", Vector3(0.4, 1.2, 0.4), 0.75)
	tw.tween_callback(pillar.queue_free)

func _make_enemy(kind: String) -> EnemyBase3D:
	match kind:
		"rusher": return Rusher3D.new()
		"shield": return Shield3D.new()
		"shooter": return Shooter3D.new()
		"turret": return Turret3D.new()
		"dummy": return Dummy3D.new()
	return null

## 精英出现概率（随层数上涨）
func _elite_chance(n: int) -> float:
	return clampf(0.06 + 0.07 * float(n - 1), 0.0, 0.34)

func _update_room_label() -> void:
	if _room_label == null:
		return
	if _door_open:
		_room_label.text = "第 %d 层 · 已清场 → 走向右侧光门强化" % room_index
	else:
		_room_label.text = "第 %d 层 · 第 %d/%d 波 · 剩余敌人 %d" % [room_index, wave_index + 1, waves.size(), _alive]

func _on_pot_broken(_pos: Vector3, reward: int, heal: float) -> void:
	if _sandbox:
		return
	_add_currency(reward * (1 + (room_index - 1) / 2))
	if heal > 0.0:
		player.hp = minf(player.max_hp, player.hp + heal)
		Events.player_hp_changed.emit(player.hp, player.max_hp)
		_toast("陶罐：+%d 生命" % int(heal), 1.0)

func _add_currency(n: int) -> void:
	if n <= 0:
		return
	currency += n
	if _currency_label != null:
		_currency_label.text = "灵韵 %d" % currency
	Events.currency_changed.emit(n, currency)

func _spend_currency(n: int) -> bool:
	if currency < n:
		return false
	currency -= n
	if _currency_label != null:
		_currency_label.text = "灵韵 %d" % currency
	Events.currency_changed.emit(-n, currency)
	return true

func _on_enemy_died(_pos: Vector3, reward: int = 0, enemy: Node = null) -> void:
	if _sandbox:
		return
	# 训练假人不算波次人数，也不给灵韵
	if enemy != null and is_instance_valid(enemy) and enemy.is_in_group("training_dummy"):
		return
	_add_currency(int(round(float(reward) * (1.0 + 0.1 * float(room_index - 1)) * float(DIFF_CURRENCY_MULT[clampi(difficulty, 0, 1)]))))
	_alive = maxi(0, _alive - 1)
	_update_room_label()
	if _boss_mode:
		return
	if _alive <= 0 and not _door_open and not _pending_upgrade:
		await get_tree().create_timer(0.7, true, false, true).timeout
		if _alive > 0 or _door_open:
			return
		if wave_index + 1 < waves.size():
			_toast("下一波即将出现…", 1.2)
			_spawn_wave(wave_index + 1)
		else:
			_on_room_cleared()

func _on_room_cleared() -> void:
	_door_open = true
	Audio.set_music("calm")
	if not _boss_mode:
		_spawn_altar()
	_update_room_label()
	_toast("清场！走向右侧光门选择强化")
	Audio.play("clear", 0.0, -3.0)
	if _tutorial != null:
		_tutorial.notify("clear")

func _toast(text: String, dur: float = 2.0) -> void:
	_toast_label.text = text
	_toast_t = dur

# ---------- 叙事演出 ----------

func _show_chapter(title: String, sub: String, dur: float = 3.0) -> void:
	if _chapter_layer != null:
		_chapter_layer.queue_free()
	_chapter_layer = CanvasLayer.new()
	_chapter_layer.layer = 6
	add_child(_chapter_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_chapter_layer.add_child(root)
	_chapter_title = _mk(root, Vector2(0, 168), 26, Color(0.98, 0.95, 0.86))
	_chapter_title.size = Vector2(864, 36)
	_chapter_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_chapter_title.text = title
	_chapter_sub = _mk(root, Vector2(0, 210), 13, Color(0.72, 0.85, 1.0))
	_chapter_sub.size = Vector2(864, 24)
	_chapter_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_chapter_sub.text = sub
	_chapter_t = 0.0
	_chapter_dur = dur
	Audio.play("chime", 0.02, -8.0)

func _show_subtitle(text: String, dur: float = 2.6) -> void:
	if _subtitle_label == null:
		return
	_subtitle_label.text = text
	_subtitle_t = dur

func _play_intro() -> void:
	_intro_active = true
	_intro_t = 0.0
	_intro_layer = CanvasLayer.new()
	_intro_layer.layer = 40
	add_child(_intro_layer)
	var dim := ColorRect.new()
	dim.color = Color(0.01, 0.01, 0.02, 0.96)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	_intro_layer.add_child(dim)
	_intro_label = _mk(dim, Vector2(0, 210), 16, Color(0.95, 0.93, 0.88))
	_intro_label.size = Vector2(864, 60)
	_intro_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_intro_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_intro_label.text = ""
	var tip := _mk(dim, Vector2(0, 430), 10, Color(0.6, 0.66, 0.75))
	tip.size = Vector2(864, 20)
	tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tip.text = "按 1 残响（标准） / 按 2 修罗（更难） · 空格跳过 · T 训练场"

func _update_intro(delta: float) -> void:
	_intro_t += delta
	var total := float(INTRO_LINES.size()) * 1.8
	var idx := int(_intro_t / 1.8)
	if idx < INTRO_LINES.size():
		_intro_label.text = INTRO_LINES[idx]
		var local := _intro_t - float(idx) * 1.8
		_intro_label.modulate.a = clampf(local / 0.5, 0.0, 1.0) * clampf((1.8 - local) / 0.4, 0.0, 1.0)
	if Input.is_key_pressed(KEY_1):
		difficulty = 0
	elif Input.is_key_pressed(KEY_2):
		difficulty = 1
	if _intro_t >= total or Input.is_key_pressed(KEY_SPACE) or Input.is_key_pressed(KEY_ESCAPE) \
			or Input.is_key_pressed(KEY_1) or Input.is_key_pressed(KEY_2):
		difficulty = clampi(difficulty, 0, 1)
		_diff_label.text = DIFF_NAMES[difficulty]
		_toast("难度：%s" % DIFF_NAMES[difficulty], 1.8)
		_intro_active = false
		if _intro_layer != null:
			_intro_layer.queue_free()
			_intro_layer = null

# ---------- 三选一强化 ----------

const UPGRADES := [
	{"id": "sharp", "name": "锋利之刃", "rarity": "common", "max": 5, "desc": "所有伤害 +20%"},
	{"id": "press", "name": "压制打击", "rarity": "common", "max": 4, "desc": "削韧 +50%，硬直 +0.12s"},
	{"id": "mirror", "name": "镜反", "rarity": "common", "max": 3, "desc": "弹反窗口 +40%，弹反回血 8"},
	{"id": "swift", "name": "影步", "rarity": "common", "max": 3, "desc": "闪避无敌帧 +25%，见切反击 +30%"},
	{"id": "wind", "name": "疾风腿", "rarity": "common", "max": 3, "desc": "移速 +10%，体力回复 +25%"},
	{"id": "barrage", "name": "弹幕扩张", "rarity": "common", "max": 3, "desc": "弹幕 +2 发，伤害 +2"},
	{"id": "vital", "name": "铁骨", "rarity": "common", "max": 5, "desc": "最大生命 +20，并回复 20 HP"},
	{"id": "crit", "name": "断罪之眼", "rarity": "rare", "max": 4, "desc": "暴击率 +12%（暴击 ×2 伤害）"},
	{"id": "blood", "name": "饮血", "rarity": "rare", "max": 4, "desc": "造成伤害的 6% 转为生命"},
	{"id": "combo", "name": "连击之势", "rarity": "rare", "max": 4, "desc": "连击每段 +4% 伤害（封顶 +40%）"},
	{"id": "exec", "name": "处决大师", "rarity": "rare", "max": 3, "desc": "处决伤害 +40%，处决回血 +10"},
	{"id": "armor", "name": "石肤", "rarity": "rare", "max": 3, "desc": "受到伤害 -12%"},
	{"id": "charge", "name": "蓄势", "rarity": "rare", "max": 3, "desc": "重击 / 蓄力斩蓄力速度 +30%"},
	{"id": "shock", "name": "镜返冲击", "rarity": "epic", "max": 3, "desc": "弹反时对 4m 内敌人造成伤害与 25 削韧"},
	{"id": "break", "name": "碎镜", "rarity": "epic", "max": 2, "desc": "失衡时间 +40%，失衡受伤 +15%"},
]

const RARITY_COLOR := {
	"common": Color(0.72, 0.86, 0.95),
	"rare": Color(0.55, 0.85, 1.0),
	"epic": Color(1.0, 0.80, 0.35),
}
const RARITY_NAME := {"common": "普通", "rare": "稀有", "epic": "史诗"}
const RARITY_WEIGHT := {"common": 1.0, "rare": 0.55, "epic": 0.26}

func _upgrade_def(id: String) -> Dictionary:
	for u in UPGRADES:
		if u.id == id:
			return u
	return {}

func _upgrade_stack(id: String) -> int:
	return int(player.upgrade_stacks.get(id, 0))

## 按稀有度权重抽 3 张（已满层的词条不再出现）
func _roll_upgrade_cards(n: int = 3) -> Array:
	var pool: Array = []
	for u in UPGRADES:
		if _upgrade_stack(u.id) >= int(u.max):
			continue
		var w: float = float(RARITY_WEIGHT[u.rarity])
		pool.append({"id": u.id, "w": w})
	var picked: Array = []
	while picked.size() < n and not pool.is_empty():
		var total := 0.0
		for p in pool:
			total += float(p.w)
		var r := randf() * total
		var idx := 0
		for i in pool.size():
			r -= float(pool[i].w)
			if r <= 0.0:
				idx = i
				break
		var id: String = pool[idx].id
		pool.remove_at(idx)
		var def := _upgrade_def(id)
		picked.append({
			"id": id, "name": def.name, "desc": def.desc, "rarity": def.rarity,
			"max": def.max, "stack": _upgrade_stack(id),
		})
	return picked

func _show_upgrades() -> void:
	_pending_upgrade = true
	Juice.freeze = true
	_upgrade_cards = _roll_upgrade_cards(3)
	_upgrade_layer = CanvasLayer.new()
	_upgrade_layer.layer = 10
	add_child(_upgrade_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_upgrade_layer.add_child(root)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.62)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	var title := _mk(root, Vector2(280, 108), 18, Color(1, 0.92, 0.5))
	title.text = "选择一项残响强化（按 1 / 2 / 3）"
	var owned := _owned_upgrade_text()
	if owned != "":
		var ol := _mk(root, Vector2(40, 396), 11, Color(0.7, 0.78, 0.9))
		ol.text = "已获得：" + owned
		ol.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		ol.size = Vector2(800, 60)
	for i in _upgrade_cards.size():
		var c: Dictionary = _upgrade_cards[i]
		var col: Color = RARITY_COLOR.get(c.rarity, Color(0.7, 0.8, 0.9))
		var x := 62.0 + float(i) * 260.0
		var bg := ColorRect.new()
		bg.position = Vector2(x, 168)
		bg.size = Vector2(236, 168)
		bg.color = Color(0.09, 0.1, 0.16, 0.95)
		root.add_child(bg)
		var border := ColorRect.new()
		border.position = Vector2(x, 168)
		border.size = Vector2(236, 4)
		border.color = col
		root.add_child(border)
		var side := ColorRect.new()
		side.position = Vector2(x, 168)
		side.size = Vector2(3, 168)
		side.color = Color(col.r, col.g, col.b, 0.7)
		root.add_child(side)
		_mk(root, Vector2(x + 14, 178), 10, col).text = "[%s]  %d / %d 层" % [RARITY_NAME.get(c.rarity, "?"), int(c.stack) + 1, int(c.max)]
		_mk(root, Vector2(x + 14, 198), 14, Color(1, 0.93, 0.62)).text = "[%d] %s" % [i + 1, c.name]
		var d := _mk(root, Vector2(x + 14, 228), 11, Color(0.85, 0.9, 1.0))
		d.text = c.desc
		d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		d.custom_minimum_size = Vector2(208, 0)
		d.size = Vector2(208, 96)
		if int(c.stack) > 0:
			_mk(root, Vector2(x + 14, 316), 10, Color(0.6, 1.0, 0.75)).text = "已持有 %d 层" % int(c.stack)

func _refresh_upgrade_hud() -> void:
	if _upgrades_label == null:
		return
	var owned := _owned_upgrade_text()
	_upgrades_label.text = ("残响：" + owned) if owned != "" else ""

func _owned_upgrade_text() -> String:
	var parts: Array = []
	for u in UPGRADES:
		var n := _upgrade_stack(u.id)
		if n > 0:
			parts.append("%s ×%d" % [u.name, n])
	return "  ".join(parts)

func _apply_upgrade(id: String) -> void:
	player.upgrade_stacks[id] = _upgrade_stack(id) + 1
	match id:
		"sharp": player.dmg_mult += 0.20
		"press":
			player.posture_mult += 0.5
			player.stagger_bonus += 0.12
		"mirror":
			player.parry_bonus += Player3D.PARRY_WINDOW * 0.4
			player.heal_on_parry += 8.0
		"swift":
			player.dash_iframe_mult += 0.25
			player.counter_bonus += 0.3
		"wind":
			player.move_mult += 0.10
			player.stamina_regen_mult += 0.25
		"barrage":
			player.bullet_bonus += 2
			player.bullet_dmg_bonus += 2.0
		"vital":
			player.max_hp += 20.0
			player.hp = minf(player.max_hp, player.hp + 20.0)
			Events.player_hp_changed.emit(player.hp, player.max_hp)
		"crit": player.crit_chance += 0.12
		"blood": player.lifesteal += 0.06
		"combo": player.combo_dmg += 0.04
		"exec":
			player.execute_mult += 0.40
			player.execute_heal += 10.0
		"armor": player.armor += 0.12
		"charge": player.charge_speed += 0.30
		"shock": player.parry_shock += 20.0
		"break":
			EnemyBase3D.break_dur_mult = minf(1.8, EnemyBase3D.break_dur_mult + 0.4)
			EnemyBase3D.broken_dmg_mult = minf(1.8, EnemyBase3D.broken_dmg_mult + 0.15)

func _choose_upgrade(idx: int) -> void:
	if idx < 0 or idx >= _upgrade_cards.size():
		return
	var c: Dictionary = _upgrade_cards[idx]
	_apply_upgrade(c.id)
	Events.upgrade_chosen.emit(c.id)
	if _tutorial != null:
		_tutorial.notify("upgrade")
	_toast("获得强化：%s ×%d" % [c.name, _upgrade_stack(c.id)], 2.0)
	_refresh_upgrade_hud()
	if _upgrade_layer != null:
		_upgrade_layer.queue_free()
		_upgrade_layer = null
	_pending_upgrade = false
	Juice.freeze = false
	_start_room(room_index + 1)

# ---------- 灵韵祭坛商店 ----------

## 商店商品（价格随层数上涨）
func _shop_goods() -> Array:
	var k := 1.0 + 0.12 * float(room_index - 1)
	return [
		{"id": "heal", "name": "疗伤泉", "desc": "回复 45 点生命", "price": int(round(35.0 * k))},
		{"id": "vital", "name": "生命上限", "desc": "最大生命 +25 并回满", "price": int(round(70.0 * k))},
		{"id": "stamina", "name": "体力精炼", "desc": "体力上限 +1 格（最多 5 格）", "price": int(round(90.0 * k))},
		{"id": "relic", "name": "遗物铸炼", "desc": "随机锻造一件遗物（更强才换）", "price": int(round(110.0 * k))},
	]

func _show_shop() -> void:
	if _shop_open:
		return
	_shop_open = true
	Juice.freeze = true
	if _tutorial != null:
		_tutorial.notify("shop")
	_shop_items = _shop_goods()
	_shop_layer = CanvasLayer.new()
	_shop_layer.layer = 11
	add_child(_shop_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_shop_layer.add_child(root)
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.02, 0.04, 0.72)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	_mk(root, Vector2(40, 60), 18, Color(1.0, 0.9, 0.5)).text = "灵韵祭坛"
	var cl := _mk(root, Vector2(40, 88), 12, Color(0.75, 0.85, 1.0))
	cl.name = "CurrencyLabel"
	var y := 130.0
	for i in _shop_items.size():
		var it: Dictionary = _shop_items[i]
		var bg := ColorRect.new()
		bg.position = Vector2(40, y)
		bg.size = Vector2(560, 52)
		bg.color = Color(0.08, 0.09, 0.14, 0.95)
		root.add_child(bg)
		_mk(root, Vector2(56, y + 8), 14, Color(1, 0.92, 0.6)).text = "[%d] %s" % [i + 1, it.name]
		_mk(root, Vector2(56, y + 28), 11, Color(0.82, 0.88, 1.0)).text = it.desc
		_mk(root, Vector2(470, y + 16), 13, Color(1.0, 0.86, 0.45)).text = "%d 灵韵" % int(it.price)
		y += 60.0
	_refresh_shop_labels(root)

func _refresh_shop_labels(root: Control) -> void:
	if root == null or not is_instance_valid(root):
		return
	var lbl := root.get_node_or_null("CurrencyLabel")
	if lbl == null:
		lbl = _mk(root, Vector2(40, 88), 12, Color(0.75, 0.85, 1.0))
		lbl.name = "CurrencyLabel"
	lbl.text = "当前灵韵：%d      按 1-4 购买，E / Esc 关闭" % currency

func _buy(idx: int) -> void:
	if not _shop_open or idx < 0 or idx >= _shop_items.size():
		return
	var it: Dictionary = _shop_items[idx]
	if not _spend_currency(int(it.price)):
		_toast("灵韵不足（需要 %d）" % int(it.price), 1.2)
		Audio.play("dash", 0.05, -8.0)
		return
	Audio.play("chime", 0.05, -3.0)
	match String(it.id):
		"heal":
			player.hp = minf(player.max_hp, player.hp + 45.0 * _heal_mult())
			Events.player_hp_changed.emit(player.hp, player.max_hp)
			_toast("疗伤泉：+45 生命", 1.4)
		"vital":
			player.max_hp += 25.0
			player.hp = player.max_hp
			Events.player_hp_changed.emit(player.hp, player.max_hp)
			_toast("生命上限 +25", 1.4)
		"stamina":
			if player.stamina_max >= 5.0:
				_toast("体力已达上限", 1.2)
				_add_currency(int(it.price))
				return
			player.stamina_max += 1.0
			player.stamina = player.stamina_max
			Events.player_stamina_changed.emit(player.stamina, player.stamina_max)
			_toast("体力上限 +1 格", 1.4)
		"relic":
			_drop_gear(room_index)
	Audio.play("buy", 0.05, -2.0)
	# 刷新价格显示
	if _shop_layer != null:
		_shop_layer.queue_free()
		_shop_layer = null
	_shop_open = false
	_show_shop()

func _close_shop() -> void:
	if not _shop_open and _shop_layer == null:
		return
	_shop_open = false
	Juice.freeze = false
	if _shop_layer != null:
		_shop_layer.queue_free()
		_shop_layer = null

# ==================== 帧更新 ====================

func _chest_input() -> void:
	if Input.is_action_just_pressed("execute"):
		if _shop_open:
			_close_shop()
			return
		if _altar != null and is_instance_valid(_altar) and _altar.in_range(player.global_position):
			_show_shop()
			return
		_try_open_chest()

func _process(delta: float) -> void:
	if _intro_active:
		_update_intro(delta)
		if _intro_active and Input.is_key_pressed(KEY_T):
			_intro_active = false
			if _intro_layer != null:
				_intro_layer.queue_free()
				_intro_layer = null
			_enter_training()
		return
	if _chapter_layer != null:
		_chapter_t += delta
		var a := clampf(_chapter_t / 0.45, 0.0, 1.0) * clampf((_chapter_dur - _chapter_t) / 0.6, 0.0, 1.0)
		_chapter_title.modulate.a = a
		_chapter_sub.modulate.a = a
		if _chapter_t >= _chapter_dur:
			_chapter_layer.queue_free()
			_chapter_layer = null
	if _subtitle_t > 0.0:
		_subtitle_t -= delta
		if _subtitle_label != null:
			_subtitle_label.modulate.a = clampf(_subtitle_t / 0.4, 0.0, 1.0)
			if _subtitle_t <= 0.0:
				_subtitle_label.text = ""
	_chest_input()
	_timer += delta
	_update_camera(delta)
	if _toast_t > 0.0:
		_toast_t -= delta
		if _toast_t <= 0.0:
			_toast_label.text = ""
	if _combo > 0:
		_combo_t -= delta
		if _combo_t <= 0.0:
			_combo = 0
			Events.combo_changed.emit(0)
			_combo_label.text = ""
	_hurt_flash_t = maxf(0.0, _hurt_flash_t - delta)
	_hurt_flash.color.a = 0.32 * clampf(_hurt_flash_t / 0.35, 0.0, 1.0)
	_update_hp_bars(delta)
	_update_boss_bar(delta)
	# 残血时屏幕边缘脉动（低血警告）
	if _vignette != null:
		var hp_ratio: float = clampf(player.hp / maxf(1.0, player.max_hp), 0.0, 1.0)
		var danger: float = clampf((0.32 - hp_ratio) / 0.32, 0.0, 1.0)
		var pulse := 0.5 + 0.5 * sin(_timer * (4.0 + 4.0 * danger))
		_vignette.color = Color(0.6, 0.03, 0.06, danger * (0.10 + 0.14 * pulse))
	_update_mouse_mode()
	if Input.is_action_just_pressed("ultimate"):
		_toggle_lock()
	_update_lock()
	# V 切换镜头模式
	if Input.is_key_pressed(KEY_V) and not _v_was_down:
		_cam_fixed = not _cam_fixed
		_toast("镜头：固定俯视（不晕）" if _cam_fixed else "镜头：越肩跟随（右键拖动转视角）", 2.0)
	_v_was_down = Input.is_key_pressed(KEY_V)
	# 光门
	_gate_mat.albedo_color = Color(0.5, 0.95, 1.0, (0.35 + 0.2 * sin(_timer * 5.0)) if _door_open else 0.0)
	if _door_open and _tutorial != null and _tutorial.active and _tutorial.steps.size() > _tutorial.index and _tutorial.steps[_tutorial.index].check == "upgrade":
		pass
	if _door_open and not _pending_upgrade:
		var px: float = player.global_position.x
		var pz: float = player.global_position.z
		if DOOR_ZONE.has_point(Vector2(px, pz)):
			_show_upgrades()
	if _pending_upgrade:
		if Input.is_key_pressed(KEY_1):
			_choose_upgrade(0)
		elif Input.is_key_pressed(KEY_2):
			_choose_upgrade(1)
		elif Input.is_key_pressed(KEY_3):
			_choose_upgrade(2)
	if _shop_open:
		if Input.is_key_pressed(KEY_1):
			_buy(0)
		elif Input.is_key_pressed(KEY_2):
			_buy(1)
		elif Input.is_key_pressed(KEY_3):
			_buy(2)
		elif Input.is_key_pressed(KEY_4):
			_buy(3)
	# 蓄力招式名（屏幕中下）
	if _move_name_label != null:
		var txt := player.charge_label()
		_move_name_label.text = txt
		_move_name_label.position = Vector2(430, 430)
	if _counter_label != null:
		_counter_label.text = "见切 · 下一击 ×%.1f" % (Player3D.COUNTER_MULT + player.counter_bonus) if player.counter_active() else ""
	if _shot and not _shot_done and _timer > 4.0:
		_shot_done = true
		var img := get_viewport().get_texture().get_image()
		img.save_png(ProjectSettings.globalize_path("res://").path_join("shot.png"))
		print("[shot] 3D 截图已保存")
		get_tree().quit()
	if _result_layer != null:
		_result_input()
	if (_victory_shown or _game_over_shown or _sandbox) and Input.is_key_pressed(KEY_R):
		get_tree().paused = false
		Juice.freeze = false
		get_tree().reload_current_scene()
	if _victory_shown and _result_key_down == false and _result_layer != null and Input.is_key_pressed(KEY_N):
		_continue_endless()
	if _demo:
		_demo_step(delta)

func _update_mouse_mode() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var free := get_tree().paused or _pending_upgrade or _shop_open or _victory_shown or _cursor_free
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if free else Input.MOUSE_MODE_CAPTURED

func _update_camera(delta: float) -> void:
	player.cam_yaw = cam_yaw
	# 震屏大幅减弱（防晕）
	var sh := Juice.shake_offset()
	_cam_shake = Vector3(sh.x * 0.008, sh.y * 0.008, 0.0)
	if _cam_fixed:
		# 固定俯视镜头（完全不转，最不晕）
		var want := Vector3(player.global_position.x * 0.35, 11.5, player.global_position.z * 0.35 + 8.2)
		_cam_pos = _cam_pos.lerp(want, clampf(delta * 3.0, 0.0, 1.0))
		camera.position = _cam_pos + _cam_shake
		camera.look_at(Vector3(player.global_position.x, player.global_position.y + 0.7, player.global_position.z), Vector3.UP)
		camera.fov = 50.0
		return
	# 锁定：镜头自动绕到「玩家背后 → 目标」的方向
	if lock_target != null and is_instance_valid(lock_target) and not lock_target.dead:
		var to_t: Vector3 = lock_target.global_position - player.global_position
		to_t.y = 0.0
		if to_t.length() > 0.3:
			var want_yaw := atan2(-to_t.x, -to_t.z)
			cam_yaw = lerp_angle(cam_yaw, want_yaw, clampf(delta * 2.6, 0.0, 1.0))
	# 越肩跟随：镜头绕角色旋转（鼠标滑动转视角），带速度前瞻与打击 FOV punch
	var flat_v := Vector3(player.velocity.x, 0.0, player.velocity.z)
	_look_ahead = _look_ahead.lerp(flat_v * 0.09, clampf(delta * 3.0, 0.0, 1.0))
	var target: Vector3 = player.global_position + Vector3(0, 1.25, 0) + _look_ahead
	var cp := cos(cam_pitch)
	# 处决时镜头推近
	var dist_now: float = cam_dist
	if _execute_zoom_t > 0.0:
		_execute_zoom_t = maxf(0.0, _execute_zoom_t - delta)
		dist_now = maxf(2.6, cam_dist - 1.6 * clampf(_execute_zoom_t / 0.55, 0.0, 1.0))
	var off := Vector3(sin(cam_yaw) * cp, -sin(cam_pitch), cos(cam_yaw) * cp) * dist_now
	var want := target + off
	_cam_pos = _cam_pos.lerp(want, clampf(delta * 9.0, 0.0, 1.0))
	camera.position = _cam_pos + _cam_shake
	camera.look_at(target + _cam_shake * 0.5, Vector3.UP)
	# 打击时瞬间收一下 FOV（punch），再慢慢弹回
	_cam_fov_punch = maxf(0.0, _cam_fov_punch - delta * 3.2)
	var punch := Juice.get_zoom_punch()
	_cam_fov_punch = maxf(_cam_fov_punch, punch * 6.0)
	camera.fov = 62.0 - _cam_fov_punch

# ==================== 事件 ====================

func _on_hit_landed(pos: Vector3, amount: float, heavy: bool, dir: Vector3, crit: bool = false) -> void:
	_hits += 1
	_max_dmg = maxf(_max_dmg, amount)
	_dmg_log.append(round(amount))
	player.on_damage_dealt(amount)
	if crit:
		Audio.play("crit", 0.06, -2.0)
		Juice.punch_zoom(0.035)
	_combo += 1
	_combo_t = COMBO_TIMEOUT
	_best_combo = maxi(_best_combo, _combo)
	Fx.damage_number(pos, amount, heavy, crit)
	Fx.spark(pos, dir, heavy or crit)
	if _combo >= 2:
		var rt := _combo_rating(_combo)
		if rt[0] != "":
			_combo_label.text = "连击 x%d  [%s]" % [_combo, rt[0]]
			_combo_label.add_theme_color_override("font_color", rt[1])
		else:
			_combo_label.text = "连击 x%d" % _combo
			_combo_label.add_theme_color_override("font_color", Color(1.0, 0.86, 0.35))
	if _tutorial != null:
		_tutorial.notify("heavy" if heavy else "hit")
	Events.combo_changed.emit(_combo)

## 血条缓动：主条快速跟随，延迟条慢慢追（给"刚才掉了多少"留个读数）
func _update_hp_bars(delta: float) -> void:
	var target: float = clampf(player.hp / maxf(1.0, player.max_hp), 0.0, 1.0)
	_hp_display = lerpf(_hp_display, target, clampf(delta * 16.0, 0.0, 1.0))
	if _hp_delay < _hp_display:
		_hp_delay = _hp_display
	_hp_delay = maxf(_hp_display, _hp_delay - delta * 0.45)
	if _hp_fg != null:
		_hp_fg.size.x = maxf(1.0, 190.0 * _hp_display)
		_hp_fg.color = Color("#5fd0ff").lerp(Color("#ff6b6b"), clampf(1.0 - target * 1.8, 0.0, 1.0))
	if _hp_delay_fg != null:
		_hp_delay_fg.size.x = maxf(1.0, 190.0 * _hp_delay)

func _update_boss_bar(delta: float) -> void:
	if _boss_bar_root == null:
		return
	if _boss_ref == null or not is_instance_valid(_boss_ref) or _boss_ref.dead:
		_boss_ref = null
		for e in get_tree().get_nodes_in_group("enemy"):
			if e is Boss3D and not (e as Boss3D).dead:
				_boss_ref = e
				_boss_delay = 1.0
				break
	if _boss_ref == null:
		_boss_bar_root.visible = false
		return
	_boss_bar_root.visible = true
	var ratio: float = clampf(_boss_ref.hp / maxf(1.0, _boss_ref.max_hp), 0.0, 1.0)
	_boss_delay = maxf(ratio, _boss_delay - delta * 0.35)
	_boss_bar_fg.size.x = maxf(1.0, 396.0 * ratio)
	_boss_bar_delay.size.x = maxf(1.0, 396.0 * _boss_delay)
	var ph: int = (_boss_ref as Boss3D).phase if (_boss_ref is Boss3D) else 1
	_boss_bar_fg.color = [Color(0.72, 0.6, 1.0), Color(1.0, 0.62, 0.88), Color(1.0, 0.45, 0.45)][clampi(ph - 1, 0, 2)]
	_boss_bar_label.text = "镜渊 · 回声之主 · 第 %d 阶段" % ph
	var pr: float = clampf(_boss_ref.posture / maxf(1.0, _boss_ref.max_posture), 0.0, 1.0)
	_boss_bar_posture.size.x = 398.0 * pr

func _on_stamina_changed(v: float, m: float) -> void:
	for i in _stamina_bars.size():
		var bar: ColorRect = _stamina_bars[i]
		bar.visible = float(i) < m - 0.01
		var fill := clampf(v - float(i), 0.0, 1.0)
		bar.size.x = maxf(2.0, 46.0 * fill)
		bar.color = Color("#9cf0c8") if fill > 0.02 else Color("#2c4a44")

func _on_player_hp_changed(hp: float, max_hp: float) -> void:
	var r: float = clampf(hp / maxf(1.0, max_hp), 0.0, 1.0)
	if _hp_fg != null and _hp_display > r + 0.5:
		# 大额突变（换层 / 复活）直接对齐
		_hp_display = r
		_hp_delay = r

func _on_player_damaged(_a: float) -> void:
	_hurt_flash_t = 0.35

func _on_enemy_broken(_e: Node) -> void:
	_toast("失衡！靠近按 E 处决", 1.4)
	if _tutorial != null:
		_tutorial.notify("broken")

func _on_parry_success() -> void:
	_toast("弹反！", 1.0)
	if _tutorial != null:
		_tutorial.notify("parry")

func _on_perfect_dodge() -> void:
	_toast("见切！下一击 ×%.1f" % Player3D.COUNTER_MULT, 1.2)
	if _tutorial != null:
		_tutorial.notify("dodge")

func _on_execute_landed(_p: Vector3) -> void:
	_execute_zoom_t = 0.55
	if player.execute_kills() > 0:
		_toast("处决！连杀 ×%d" % player.execute_kills(), 1.4)
	else:
		_toast("处决！", 1.2)
	if _tutorial != null:
		_tutorial.notify("execute")

func _on_victory() -> void:
	if _victory_shown:
		return
	_victory_shown = true
	_door_open = false
	_record_coins = Save.record_run(room_index, _best_combo, _max_dmg, _hits, true, currency)
	Audio.play("victory", 0.0, -2.0)
	Audio.set_music("calm")
	_show_result(true)

func _on_player_died() -> void:
	if _game_over_shown or _victory_shown:
		return
	_game_over_shown = true
	_record_coins = Save.record_run(room_index, _best_combo, _max_dmg, _hits, false, currency)
	Audio.set_music("calm")
	_show_result(false)

## 结算界面（通关 / 阵亡共用）：纪录 + 结晶 + 记忆之碑永久强化
func _show_result(victory: bool) -> void:
	_result_kind = "victory" if victory else "dead"
	Juice.freeze = true
	_refresh_result()

func _refresh_result() -> void:
	if _result_layer != null:
		_result_layer.queue_free()
		_result_layer = null
	var victory := _result_kind == "victory"
	_result_layer = CanvasLayer.new()
	_result_layer.layer = 30
	add_child(_result_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_result_layer.add_child(root)
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.02, 0.05, 0.86) if victory else Color(0.08, 0.01, 0.02, 0.88)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	if victory:
		_mk(root, Vector2(360, 40), 30, Color(1, 0.93, 0.55)).text = "通 关 ！"
		_mk(root, Vector2(300, 88), 14, Color(0.85, 0.95, 1.0)).text = "镜渊已被斩落 · 3D 版通关"
		var epi := _mk(root, Vector2(0, 112), 12, Color(0.78, 0.86, 0.95))
		epi.size = Vector2(864, 40)
		epi.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		epi.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		epi.text = "「刀断了，回声还在。\n——但这一次，走出来的影子，是完整的。」"
	else:
		_mk(root, Vector2(330, 40), 30, Color(1, 0.55, 0.55)).text = "刀 断 了"
		_mk(root, Vector2(280, 88), 14, Color(0.92, 0.86, 0.86)).text = "第 %d 层陨落 · 影子被镜渊收下" % room_index
	_mk(root, Vector2(200, 158), 13, Color(0.9, 0.94, 1.0)).text = "层数 %d   最高连击 %d   总命中 %d   单次最高伤害 %.0f   处决 %d   难度 %s" % [room_index, _best_combo, _hits, _max_dmg, player.execute_kills(), DIFF_NAMES[clampi(difficulty, 0, 1)]]
	var gs := _gear_summary()
	if gs.size() > 0:
		var gl := _mk(root, Vector2(200, 180), 11, Color(0.86, 0.9, 0.78))
		gl.text = "遗物：" + "   |   ".join(gs)
		gl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		gl.size = Vector2(470, 40)
	# 纪录 + 结晶
	_mk(root, Vector2(250, 222), 12, Color(1.0, 0.86, 0.5)).text = "灵韵 %d → 结晶 +%d（现有 %d）" % [currency, _record_coins, int(Save.data.crystals)]
	_mk(root, Vector2(250, 240), 11, Color(0.7, 0.78, 0.9)).text = "最高纪录：第 %d 层 · 最高连击 %d · 副本 %d 次 / 通关 %d 次" % [
		int(Save.data.best_floor), int(Save.data.best_combo), int(Save.data.total_runs), int(Save.data.clears)]
	# 记忆之碑：按 1/2/3 买永久强化
	_mk(root, Vector2(250, 262), 13, Color(0.8, 0.92, 1.0)).text = "记忆之碑（按 1 / 2 / 3 用结晶购买永久强化）"
	var y := 286.0
	for i in Save.META_DEFS.size():
		var d: Dictionary = Save.META_DEFS[i]
		var rank := Save.meta_rank(d.id)
		var cost := Save.meta_cost(d.id)
		var bg := ColorRect.new()
		bg.position = Vector2(200, y)
		bg.size = Vector2(460, 34)
		bg.color = Color(0.07, 0.08, 0.13, 0.92)
		root.add_child(bg)
		_mk(root, Vector2(212, y + 4), 12, Color(1, 0.92, 0.62)).text = "[%d] %s  Lv.%d/%d" % [i + 1, d.name, rank, int(d.max)]
		_mk(root, Vector2(212, y + 19), 10, Color(0.8, 0.86, 0.96)).text = d.desc
		if rank >= int(d.max):
			_mk(root, Vector2(560, y + 8), 12, Color(0.6, 1.0, 0.7)).text = "已满级"
		else:
			_mk(root, Vector2(560, y + 8), 12, Color(1.0, 0.86, 0.45)).text = "%d 结晶" % cost
		y += 38.0
	var tip := "按 R 重新开始" if not victory else "按 R 重新开始      按 N 继续深入（无尽模式）"
	_mk(root, Vector2(300, 440), 13, Color(1, 0.9, 0.6)).text = tip

## 通关后继续深入：进入无尽模式（第 6 层起，每 5 层再战镜渊）
func _continue_endless() -> void:
	_endless = true
	_victory_shown = false
	_game_over_shown = false
	Juice.freeze = false
	if _result_layer != null:
		_result_layer.queue_free()
		_result_layer = null
	Audio.play("select", 0.05, -2.0)
	_toast("无尽模式：继续深入", 2.0)
	_start_room(room_index + 1)

var _result_key_down := false

func _result_input() -> void:
	if _result_layer == null:
		return
	# 按键边沿检测，避免长按连买
	var down := Input.is_key_pressed(KEY_1) or Input.is_key_pressed(KEY_2) or Input.is_key_pressed(KEY_3)
	if down and _result_key_down:
		return
	_result_key_down = down
	for i in Save.META_DEFS.size():
		if Input.is_key_pressed(KEY_1 + i):
			var id: String = Save.META_DEFS[i].id
			if Save.buy_meta(id):
				Audio.play("buy", 0.05, -3.0)
				_toast("永久强化：%s Lv.%d" % [Save.meta_def(id).name, Save.meta_rank(id)], 1.4)
			else:
				Audio.play("warn", 0.05, -8.0)
			_refresh_result()
			return

# ==================== 沙盒 / 测试 ====================

func _setup_sandbox() -> void:
	_sandbox = true
	for p in [Vector3(2.0, 0, -2.0), Vector3(3.0, 0, 2.0)]:
		var d := Dummy3D.new()
		d.position = p
		add_child(d)
		dummies.append(d)

func _reset_dummy(d, pos: Vector3, hp_val: float = 500.0) -> void:
	d.hp = hp_val
	d.max_hp = hp_val
	d.posture = 0.0
	d.broken_t = 0.0
	d.stagger_t = 0.0
	d.knock = Vector3.ZERO
	d.position = pos
	d.hurtbox.set_deferred("monitorable", true)

func _run_heavy_tests() -> void:
	player.position = Vector3(-2.0, 0, 0)
	await get_tree().process_frame
	var d = dummies[0]
	var cases := [
		{"name": "回旋斩(无方向)", "aim": "", "off": Vector3.ZERO},
		{"name": "上挑(↑)", "aim": "aim_up", "off": Vector3(0, 0, -1.0)},
		{"name": "下劈(↓)", "aim": "aim_down", "off": Vector3(0, 0, 1.0)},
		{"name": "突刺(→)", "aim": "aim_right", "off": Vector3(2.2, 0, 0)},
	]
	for c in cases:
		player.position = Vector3(-2.0, 0, 0)
		player.velocity = Vector3.ZERO
		var off: Vector3 = c.off
		if off == Vector3.ZERO:
			off = Vector3(0.7, 0, 0)     # 回旋斩：木头放在旁边，别和玩家重叠
		_reset_dummy(d, player.position + off)
		player.facing = Vector3.RIGHT
		player._dash_cd = 0.0
		if c.aim != "":
			Input.action_press(c.aim)
		Input.action_press("heavy")
		await get_tree().create_timer(0.5, true, false, true).timeout
		var before: float = d.hp
		Input.action_release("heavy")
		await get_tree().create_timer(0.35, true, false, true).timeout
		print("[heavy-test] %-16s 伤害=%.0f" % [c.name, before - d.hp])
		if c.aim != "":
			Input.action_release(c.aim)
		await get_tree().create_timer(0.5, true, false, true).timeout
	print("[heavy-test] 完成")
	get_tree().quit()

func _run_ai_test() -> void:
	for d in dummies:
		d.queue_free()
	dummies.clear()
	player.global_position = Vector3(0, 0, 0)
	player.facing = Vector3(0, 0, 1)
	player.hp = 9999.0
	player.max_hp = 9999.0
	var r1 := Rusher3D.new(); r1.position = Vector3(-4.5, 0, 0); add_child(r1)
	var r2 := Rusher3D.new(); r2.position = Vector3(4.5, 0, 0); add_child(r2)
	var sh := Shield3D.new(); sh.position = Vector3(0, 0, 5.0); add_child(sh)
	var so := Shooter3D.new(); so.position = Vector3(-5.0, 0, -3.0); add_child(so)
	await get_tree().physics_frame

	var max_tokens := 0
	var max_gap := 0.0            # 三者之间最大角度空隙（越小越像围成圈）
	var gap_samples := 0
	var rush_back_dot := 9.0      # rusher 相对"玩家背后"的朝向点积（-1 = 正背后）
	var shooter_min_dist := 99.0
	var shooter_move_aim := 0.0
	var t := 0.0
	while t < 5.0:
		await get_tree().physics_frame
		t += 1.0 / 60.0
		max_tokens = maxi(max_tokens, EnemyBase3D._attack_tokens)
		var angs: Array = []
		for e in [r1, r2, sh]:
			if e.dead:
				continue
			var v: Vector3 = e.global_position - player.global_position
			angs.append(atan2(v.x, v.z))
		angs.sort()
		if angs.size() >= 2 and t > 1.5:
			var gap := 0.0
			for i in angs.size():
				var nxt: float = angs[(i + 1) % angs.size()] + (TAU if i == angs.size() - 1 else 0.0)
				gap = maxf(gap, nxt - angs[i])
			max_gap += gap
			gap_samples += 1
		var back: Vector3 = -player.facing.normalized()
		for rr in [r1, r2]:
			if rr.dead:
				continue
			var dv: Vector3 = rr.global_position - player.global_position
			dv.y = 0.0
			if dv.length() > 0.4:
				rush_back_dot = minf(rush_back_dot, dv.normalized().dot(back))
		shooter_min_dist = minf(shooter_min_dist, (so.global_position - player.global_position).length())
		if so._tele > 0.0:
			shooter_move_aim = maxf(shooter_move_aim, Vector3(so.velocity.x, 0, so.velocity.z).length())
	print("[ai-test] 同时出手数峰值=%d（上限 %d）" % [max_tokens, EnemyBase3D.MAX_ATTACKERS])
	print("[ai-test] 包围：三人最大角度空隙(1.5s 后平均)=%.0f°（180°=挤在同一侧，120°=均匀包围）" % rad_to_deg(max_gap / maxf(1.0, float(gap_samples))))
	print("[ai-test] 绕后：rusher 与玩家背后方向的最小点积=%.2f（-1=正背后，1=正前方）" % rush_back_dot)
	print("[ai-test] 射手：最近距离=%.2f m，蓄势中最大移动速度=%.2f（应为 0）" % [shooter_min_dist, shooter_move_aim])

	# ---- 残血躲避 ----
	r1.hp = r1.max_hp * 0.2
	r1.ai = Rusher3D.AiState.CHASE
	r1._release_token()
	r1.global_position = player.global_position + Vector3(2.5, 0, 0)
	await get_tree().physics_frame
	var d0: float = (r1.global_position - player.global_position).length()
	var attacked := false
	var t2 := 0.0
	while t2 < 2.5:
		await get_tree().physics_frame
		t2 += 1.0 / 60.0
		if r1.ai == Rusher3D.AiState.WINDUP or r1.ai == Rusher3D.AiState.LUNGE:
			attacked = true
	var d1: float = (r1.global_position - player.global_position).length()
	print("[ai-test] 残血(20%% HP)：距离 %.2f → %.2f m，期间是否出手=%s（应躲开、不出手）" % [d0, d1, str(attacked)])
	get_tree().quit()

func _run_move_test() -> void:
	player.position = Vector3(-2.0, 0, 0)
	await get_tree().create_timer(0.15, true, false, true).timeout
	# ---- 跳跃 ----
	Input.action_press("jump")
	await get_tree().create_timer(0.05, true, false, true).timeout
	var y1: float = player.global_position.y
	await get_tree().create_timer(0.17, true, false, true).timeout
	var apex: float = player.global_position.y
	var air: bool = player._airborne
	Input.action_release("jump")
	await get_tree().create_timer(1.0, true, false, true).timeout
	var ground: float = player.global_position.y
	print("[move-test] 跳跃: 0.05s高度=%.2f 腾空中=%s 最高=%.2fm 落地后=%.2fm" % [y1, str(air), apex, ground])
	# ---- 矮跳（提前松键）----
	Input.action_press("jump")
	await get_tree().create_timer(0.06, true, false, true).timeout
	Input.action_release("jump")
	await get_tree().create_timer(0.18, true, false, true).timeout
	var short_apex: float = player.global_position.y
	await get_tree().create_timer(1.0, true, false, true).timeout
	print("[move-test] 矮跳最高=%.2fm（应明显低于高跳）" % short_apex)
	# ---- 体力：连点 4 次冲刺，最多成功 3 次 ----
	player.stamina = player.stamina_max
	player._stamina_delay = 0.0
	var ok_count := 0
	for i in 4:
		Input.action_press("dash")
		await get_tree().create_timer(0.06, true, false, true).timeout
		if player.state == player.State.DASH_CHARGE or player.state == player.State.DASH \
				or player.state == player.State.DASH_SLASH:
			ok_count += 1
		Input.action_release("dash")
		await get_tree().create_timer(0.34, true, false, true).timeout
	print("[move-test] 冲刺：尝试 4 次 成功 %d 次（应 3），剩余体力 %.2f" % [ok_count, player.stamina])
	await get_tree().create_timer(2.6, true, false, true).timeout
	print("[move-test] 回满后体力=%.2f（上限 %.1f）" % [player.stamina, player.stamina_max])
	get_tree().quit()

## 数值平衡表：每层的敌人总血量 vs 玩家 DPS / 生存时间（用来判断曲线是否陡峭）
## Boss 新招式验证：AOE 预警圈结算 + 瞬移连突
## 新敌人「镜傀儡」+ 精英词条
## 锁定系统验证：锁敌 / 换目标 / 朝向 / 目标死亡自动解除
## 处决 2.0：按目标最大生命百分比计算 + 击杀额外回血 + 连杀计数
## 存档 / 永久成长验证
## 难度模式 / 无尽模式验证
func _run_difficulty_test() -> void:
	await get_tree().create_timer(0.2, true, false, true).timeout
	difficulty = 0
	var hp0 := _floor_hp_scale(3)
	var dmg0 := _floor_dmg_scale(3)
	var heal0 := _heal_mult()
	var cur0 := DIFF_CURRENCY_MULT[0]
	difficulty = 1
	print("[diff-test] 第3层: 残响 HP×%.2f 伤害×%.2f 治疗×%.2f → 修罗 HP×%.2f 伤害×%.2f 治疗×%.2f 灵韵×%.2f" % [
		hp0, dmg0, heal0, _floor_hp_scale(3), _floor_dmg_scale(3), _heal_mult(), DIFF_CURRENCY_MULT[1]])
	print("[diff-test] 无尽缩放: 第6层 HP×%.2f 第8层 HP×%.2f（应持续上涨）" % [_floor_hp_scale(6), _floor_hp_scale(8)])
	print("[diff-test] Boss 层判定: 5=%s 10=%s 7=%s（应 true/true/false）" % [
		str(_is_boss_floor(5)), str(_is_boss_floor(10)), str(_is_boss_floor(7))])
	# 通关后继续无尽
	difficulty = 0
	_endless = true
	_start_room(BOSS_ROOM)
	await get_tree().create_timer(0.4, true, false, true).timeout
	_victory_shown = true
	_continue_endless()
	await get_tree().create_timer(0.2, true, false, true).timeout
	print("[diff-test] 通关后继续: 当前层=%d（应 6） boss_mode=%s 无尽=%s" % [room_index, str(_boss_mode), str(_endless)])
	get_tree().quit()

func _run_save_test() -> void:
	await get_tree().process_frame
	var backup: Dictionary = Save.data.duplicate(true)
	Save.wipe()
	# 1) 记录一局
	var c1: int = Save.record_run(3, 21, 88.0, 40, false, 120)
	print("[save-test] 阵亡结算: 结晶 +%d（120 灵韵 / 10） 最高层=%d 最高连击=%d" % [c1, int(Save.data.best_floor), int(Save.data.best_combo)])
	# 2) 落盘 & 重新读取
	Save.save_data()
	Save.data["crystals"] = 0
	Save.load_data()
	print("[save-test] 重读存档: 结晶=%d（应 %d） 副本数=%d" % [int(Save.data.crystals), c1, int(Save.data.total_runs)])
	# 3) 用结晶买永久强化
	Save.data.crystals = 20
	var before_cost: int = Save.meta_cost("blade")
	var ok1: bool = Save.buy_meta("blade")
	var ok2: bool = Save.buy_meta("body")
	print("[save-test] 购买永久强化: blade=%s(花费 %d) body=%s 剩余结晶=%d blade Lv.%d" % [str(ok1), before_cost, str(ok2), int(Save.data.crystals), Save.meta_rank("blade")])
	# 4) 应用到新开局玩家
	var p2 := Player3D.new()
	add_child(p2)
	await get_tree().process_frame
	var base_dmg: float = p2.dmg_mult
	var base_hp: float = p2.max_hp
	Save.apply_meta(p2)
	print("[save-test] 永久强化生效: 伤害 %.2f→%.2f（+4%%/级） 生命 %.0f→%.0f（+8/级）" % [base_dmg, p2.dmg_mult, base_hp, p2.max_hp])
	p2.queue_free()
	# 5) 灵韵不足时拒绝
	Save.data.crystals = 0
	print("[save-test] 结晶为 0 时购买=%s（应 false）" % str(Save.buy_meta("shadow")))
	# 还原现场（测试模式走 save_test.json，不碰玩家存档）
	Save.data = backup
	Save.wipe()
	get_tree().quit()

func _run_exec2_test() -> void:
	await get_tree().process_frame
	var d = dummies[0]
	# 1) 小怪处决（max_hp 150）
	_reset_dummy(d, Vector3(1.0, 0, 0), 150.0)
	d.max_posture = 10.0
	player.position = Vector3(0.0, 0, 0)
	player.hp = 40.0
	player.max_hp = 100.0
	player.facing = Vector3.RIGHT
	player.state = Player3D.State.FREE
	d._enter_broken()
	await get_tree().create_timer(0.1, true, false, true).timeout
	var hp_before: float = d.hp
	player._execute_cd = 0.0
	var ok: bool = player._try_execute()
	await get_tree().create_timer(0.2, true, false, true).timeout
	print("[exec2-test] 目标 HP=150 处决成功=%s 伤害=%.0f（60+150×0.12=78 ×1.5 失衡 = 117） 玩家HP 40→%.0f" % [str(ok), hp_before - d.hp, player.hp])
	# 2) Boss 级目标处决（max_hp 1500）
	_reset_dummy(d, Vector3(1.0, 0, 0), 1500.0)
	d.max_posture = 10.0
	player.position = Vector3(0.0, 0, 0)
	player.facing = Vector3.RIGHT
	player.state = Player3D.State.FREE
	player.hp = 40.0
	d._enter_broken()
	await get_tree().create_timer(0.1, true, false, true).timeout
	var hp2: float = d.hp
	player._execute_cd = 0.0
	player._try_execute()
	await get_tree().create_timer(0.2, true, false, true).timeout
	print("[exec2-test] 目标 HP=1500 处决伤害=%.0f（60+1500×0.12=240 ×1.5 = 360）" % [hp2 - d.hp])
	# 3) 击杀回血：把目标 HP 压到 1 再处决
	d.hp = 1.0
	d.broken_t = 0.0
	d._enter_broken()
	player.hp = 40.0
	player.state = Player3D.State.FREE
	player._execute_cd = 0.0
	player.position = Vector3(0.0, 0, 0)
	await get_tree().create_timer(0.1, true, false, true).timeout
	var kills_before: int = player.execute_kills()
	player._try_execute()
	await get_tree().create_timer(0.2, true, false, true).timeout
	print("[exec2-test] 处决击杀: 连杀 %d→%d 玩家HP 40→%.0f（+%.0f 回血 + 18 击杀奖励）" % [kills_before, player.execute_kills(), player.hp, player.execute_heal])
	get_tree().quit()

func _run_lock_test() -> void:
	await get_tree().process_frame
	for d in dummies:
		d.queue_free()
	dummies.clear()
	player.global_position = Vector3(0, 0, 0)
	player.facing = Vector3(0, 0, 1)
	cam_yaw = 0.0
	var a := Dummy3D.new()
	a.position = Vector3(2.5, 0, 0)
	add_child(a)
	var b := Dummy3D.new()
	b.position = Vector3(-3.0, 0, 2.0)
	add_child(b)
	await get_tree().physics_frame
	await get_tree().physics_frame
	# 1) 第一次按 Q → 锁最近的
	_toggle_lock()
	var first: EnemyBase3D = lock_target
	print("[lock-test] 按 Q 锁定=%s 位置=%s（应锁最近的 (2.5,0,0)）" % [str(first != null), str(first.global_position if first else Vector3.ZERO)])
	# 2) 再按一次 → 切换到另一个
	_toggle_lock()
	var second: EnemyBase3D = lock_target
	print("[lock-test] 再按 Q 切换=%s（应与上一个不同：%s）" % [str(second != first), str(second != first)])
	# 3) 锁定时玩家朝向应指向目标（即使按着侧向移动键）
	Input.action_press("move_left")
	await get_tree().create_timer(0.5, true, false, true).timeout
	var to_t: Vector3 = second.global_position - player.global_position
	to_t.y = 0.0
	var dot: float = player.facing.normalized().dot(to_t.normalized()) if to_t.length() > 0.1 else 0.0
	Input.action_release("move_left")
	print("[lock-test] 锁定时朝向点积=%.2f（1.0=完全对准目标） 镜头 yaw=%.2f" % [dot, cam_yaw])
	# 4) 镜头应向目标方向回正
	var want_yaw := atan2(-to_t.x, -to_t.z)
	print("[lock-test] 镜头回正误差=%.2f rad（应趋近 0）" % absf(angle_difference(cam_yaw, want_yaw)))
	# 5) 目标死亡 → 自动解除
	second._on_hurt({"damage": 9999.0, "knockback": 0.0, "hitstop": 0.0, "trauma": 0.0,
		"dir": Vector3.RIGHT, "heavy": false, "source": null, "posture": 0.0, "stagger": 0.0})
	await get_tree().physics_frame
	_update_lock()
	print("[lock-test] 目标死亡后 lock_target=%s（应为 null） 标记可见=%s" % [str(lock_target), str(_lock_marker.visible)])
	get_tree().quit()

func _run_elite_test() -> void:
	await get_tree().process_frame
	for d in dummies:
		d.queue_free()
	dummies.clear()
	player.global_position = Vector3(0, 0, 0)
	player.hp = 400.0
	player.max_hp = 400.0
	var t := Turret3D.new()
	t.position = Vector3(4.0, 0, 0)
	t.fire_interval = 1.0
	add_child(t)
	var fury := Rusher3D.new()
	fury.position = Vector3(-4.0, 0, 2.0)
	add_child(fury)
	fury.make_elite("fury")
	var iron := Shield3D.new()
	iron.position = Vector3(-3.0, 0, -3.0)
	add_child(iron)
	iron.make_elite("iron")
	await get_tree().physics_frame
	print("[elite-test] 镜傀儡 HP=%.0f 韧性=%.0f 灵韵=%d" % [t.max_hp, t.max_posture, t.reward_currency])
	print("[elite-test] 狂暴裂兵: HP=%.0f 伤害×%.2f 移速×%.2f 灵韵=%d 精英=%s" % [fury.max_hp, fury.dmg_mult, fury.speed_mult, fury.reward_currency, fury.elite_name])
	print("[elite-test] 铁壁盾卫: HP=%.0f 韧性=%.0f 灵韵=%d 精英=%s" % [iron.max_hp, iron.max_posture, iron.reward_currency, iron.elite_name])
	# 让镜傀儡开火 3 秒，数子弹
	var bullets_seen := 0
	var tt := 0.0
	while tt < 3.2:
		await get_tree().physics_frame
		tt += 1.0 / 60.0
		bullets_seen = maxi(bullets_seen, get_tree().get_nodes_in_group("bullet").size())
	print("[elite-test] 镜傀儡开火: 峰值子弹数=%d（8 向环） 玩家掉血=%.0f" % [bullets_seen, 400.0 - player.hp])
	get_tree().quit()

func _run_boss2_test() -> void:
	await get_tree().create_timer(0.4, true, false, true).timeout
	var boss: Boss3D = null
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is Boss3D:
			boss = e
	if boss == null:
		print("[boss2-test] ✗ 没找到 Boss")
		get_tree().quit()
		return
	player.global_position = Vector3(0, 0, 0)
	player.hp = 200.0
	player.max_hp = 200.0
	boss._cool = 999.0                   # 冻住 Boss AI，只测招式本身
	# 1) slam AOE：站在圈里被炸
	boss.global_position = Vector3(6.0, 0, 0)
	boss.hp = boss.max_hp * 0.5          # 让真实血量落在阶段 2
	await get_tree().physics_frame
	await get_tree().physics_frame
	boss._cool = 999.0                   # 阶段切换会把 _cool 重置成 0.8，重新冻住
	boss._spawn_slam_aoes(player)
	await get_tree().create_timer(0.1, true, false, true).timeout
	var aoe_n := 0
	for n in get_tree().current_scene.get_children():
		if n is Aoe3D:
			aoe_n += 1
	var hp0: float = player.hp
	await get_tree().create_timer(1.4, true, false, true).timeout
	print("[boss2-test] 阶段%d 天降镜刃：生成预警圈=%d（应 3） 站桩玩家掉血=%.0f" % [boss.phase, aoe_n, hp0 - player.hp])
	# 2) 站在圈外不掉血
	player.hp = 200.0
	player._iframe_t = 0.0
	boss.hp = boss.max_hp * 0.2          # 阶段 3
	await get_tree().physics_frame
	await get_tree().physics_frame
	boss._cool = 999.0
	boss._spawn_slam_aoes(player)
	player.global_position = Vector3(-10.0, 0, -6.0)
	await get_tree().create_timer(1.5, true, false, true).timeout
	print("[boss2-test] 跑出圈外：掉血=%.0f（应 0）" % [200.0 - player.hp])
	# 3) blink_combo：瞬移 + 连突次数
	player.global_position = Vector3(0, 0, 0)
	player.hp = 9999.0
	player.max_hp = 9999.0
	boss.hp = boss.max_hp * 0.5
	await get_tree().physics_frame
	await get_tree().physics_frame
	boss._cool = 999.0
	boss._act = "blink_combo"
	boss._act_t = 0.0
	boss._step = 0
	boss._sub_t = 0.0
	boss._cool = 0.0
	var dashes := 0
	var last_act := ""
	var t := 0.0
	while t < 3.0:
		await get_tree().physics_frame
		t += 1.0 / 60.0
		if boss._act == "dash" and last_act != "dash":
			dashes += 1
		last_act = boss._act
	print("[boss2-test] 阶段2 瞬移连突段数=%d（应 3=2+1） 当前动作=%s" % [dashes, boss._act])
	get_tree().quit()

func _run_pot_test() -> void:
	await get_tree().create_timer(0.4, true, false, true).timeout
	var pots := get_tree().get_nodes_in_group("pot")
	print("[pot-test] 生成陶罐=%d 个" % pots.size())
	if pots.is_empty():
		get_tree().quit()
		return
	var pot = pots[0]
	var c0: int = currency
	player.global_position = pot.global_position + Vector3(-1.0, 0, 0)
	player.facing = Vector3.RIGHT
	player.velocity = Vector3.ZERO
	await get_tree().create_timer(0.25, true, false, true).timeout
	Input.action_press("attack")
	await get_tree().create_timer(0.06, true, false, true).timeout
	Input.action_release("attack")
	await get_tree().create_timer(0.4, true, false, true).timeout
	print("[pot-test] 攻击陶罐: 已破坏=%s 灵韵 %d→%d" % [str(not is_instance_valid(pot)), c0, currency])
	get_tree().quit()

func _run_shop_test() -> void:
	await get_tree().create_timer(1.1, true, false, true).timeout   # 等传送门预警结束
	# 1) 击杀掉灵韵
	var c0: int = currency
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is EnemyBase3D and not e.dead:
			e._on_hurt({"damage": 9999.0, "knockback": 0.0, "hitstop": 0.0, "trauma": 0.0,
				"dir": Vector3.RIGHT, "heavy": false, "source": null, "posture": 0.0, "stagger": 0.0})
	await get_tree().create_timer(0.4, true, false, true).timeout
	print("[shop-test] 清掉第一波后灵韵=%d（应 > 0）" % currency)
	# 2) 清场 → 祭坛升起
	var guard := 0
	while not _door_open and guard < 40:
		guard += 1
		for e in get_tree().get_nodes_in_group("enemy"):
			if e is EnemyBase3D and not e.dead:
				e._on_hurt({"damage": 9999.0, "knockback": 0.0, "hitstop": 0.0, "trauma": 0.0,
					"dir": Vector3.RIGHT, "heavy": false, "source": null, "posture": 0.0, "stagger": 0.0})
		await get_tree().create_timer(0.25, true, false, true).timeout
	print("[shop-test] 清场=%s 祭坛激活=%s" % [str(_door_open), str(_altar != null and _altar.active)])
	# 3) 站到祭坛边上按 E 开店
	_add_currency(300)
	player.global_position = _altar.global_position + Vector3(0.8, 0, 0)
	await get_tree().create_timer(0.2, true, false, true).timeout
	_show_shop()
	print("[shop-test] 商店打开=%s 商品数=%d" % [str(_shop_open), _shop_items.size()])
	# 4) 买疗伤（HP 先扣到 40）
	player.hp = 40.0
	var cur_before: int = currency
	_buy(0)
	print("[shop-test] 买疗伤: HP 40→%.0f 灵韵 %d→%d（价 %d）" % [player.hp, cur_before, currency, int(_shop_items[0].price)])
	# 5) 买体力
	var st_before: float = player.stamina_max
	_buy(2)
	print("[shop-test] 买体力: 上限 %.0f→%.0f" % [st_before, player.stamina_max])
	# 6) 灵韵不足时拒绝
	currency = 0
	player.hp = 40.0
	_buy(0)
	print("[shop-test] 灵韵不足: HP 仍=%.0f（应 40） shop_open=%s" % [player.hp, str(_shop_open)])
	_close_shop()
	get_tree().quit()

func _run_gear_test() -> void:
	await get_tree().process_frame
	# 1) 各层掉落分布
	var counts := {"common": 0, "rare": 0, "epic": 0}
	var slots := {}
	for i in 200:
		var g := GearItem.roll(3)
		counts[g.rarity] += 1
		slots[g.slot] = int(slots.get(g.slot, 0)) + 1
	print("[gear-test] 第3层 200 次掉落稀有度分布: 凡 %d / 珍 %d / 绝 %d" % [counts.common, counts.rare, counts.epic])
	print("[gear-test] 槽位分布: %s" % str(slots))
	# 2) 装备 / 卸下 数值对称（无泄漏）
	var snap := _stat_snapshot()
	var it := GearItem.roll(4, "blade")
	it.affixes = {"damage": 3, "crit": 2, "hp": 2, "armor": 1}
	it.apply(player, 1)
	var mid := _stat_snapshot()
	it.apply(player, -1)
	var back := _stat_snapshot()
	var leak := false
	for k in snap:
		if absf(float(snap[k]) - float(back[k])) > 0.0001:
			leak = true
			print("[gear-test] ✗ 泄漏字段 %s: %s → %s" % [k, str(snap[k]), str(back[k])])
	print("[gear-test] 装备/卸下对称=%s  装备后: %s" % [str(not leak), str(mid)])
	# 3) 宝箱实跑：掉 3 件，验证只换更强、属性单调
	player.hp = 1.0
	var before := _stat_snapshot()
	for i in 3:
		_drop_gear(2 + i)
	var after := _stat_snapshot()
	print("[gear-test] 连掉 3 件后: 伤害×%.2f 暴击%.1f%% 生命%.0f 遗物=%s" % [player.dmg_mult, player.crit_chance * 100.0, player.max_hp, str(_gear_summary())])
	print("[gear-test] 掉落前 dmg=%.2f → 后 %.2f（应不减）" % [float(before.dmg_mult), float(after.dmg_mult)])
	get_tree().quit()

func _stat_snapshot() -> Dictionary:
	return {
		"dmg_mult": player.dmg_mult, "crit_chance": player.crit_chance, "lifesteal": player.lifesteal,
		"max_hp": player.max_hp, "armor": player.armor, "move_mult": player.move_mult,
		"stamina_regen_mult": player.stamina_regen_mult, "dash_iframe_mult": player.dash_iframe_mult,
		"parry_bonus": player.parry_bonus, "posture_mult": player.posture_mult,
		"counter_bonus": player.counter_bonus, "charge_speed": player.charge_speed,
		"execute_mult": player.execute_mult, "bullet_dmg_bonus": player.bullet_dmg_bonus,
	}

func _run_balance_test() -> void:
	await get_tree().process_frame
	# 玩家基础输出：4 段轻击循环
	var cycle_t := 0.0
	var cycle_dmg := 0.0
	for a in Player3D.ATTACKS:
		cycle_t += float(a.windup) + float(a.active) + float(a.recovery)
		cycle_dmg += float(a.damage)
	var light_dps: float = cycle_dmg / cycle_t
	print("[bal] 轻击循环 %.0f 伤害 / %.2fs = %.1f DPS（无强化）" % [cycle_dmg, cycle_t, light_dps])
	# 敌人基准 DPS（一次完整出手周期）
	var enemy_dps := {
		"rusher": 12.0 / (0.5 + 0.2 + 0.55),
		"shield": 15.0 / (0.6 + 0.22 + 0.32),
		"shooter": 8.0 * 0.6 / 1.9,      # 三连扇形，平均算 60% 命中
		"turret": 9.0 * 0.45 * 8.0 / 2.0,  # 8 向环形，平均算 45% 命中
	}
	var enemy_hp := {"rusher": 55.0, "shield": 110.0, "shooter": 48.0, "turret": 70.0}
	print("[bal] 层 | 波数 | 敌人数 | 总血量 | 平均DPS(×2出手上限) | 玩家DPS(含成长) | 清场TTK | 玩家EHP | 能扛秒数")
	for n in [1, 2, 3, 4, 5]:
		if n == BOSS_ROOM:
			var boss_dps := 14.0 * _floor_dmg_scale(n)
			var p_dps_b: float = light_dps * (1.0 + 0.20 * 4.0) * 1.25
			var php_b: float = 100.0 + FLOOR_MAXHP_GAIN * 4.0
			print("[bal] %d层(Boss) | 1 | 1 | %.0f | %.1f | %.1f | %.1fs | %.0f | %.1fs" % [
				n, 1500.0, boss_dps, p_dps_b, 1500.0 / p_dps_b, php_b * 1.48, php_b * 1.48 / boss_dps])
			continue
		var waves_list: Array = _build_waves(n)
		var total_hp := 0.0
		var total_dps := 0.0
		var count := 0
		var hs := _floor_hp_scale(n)
		var ds := _floor_dmg_scale(n)
		for wave in waves_list:
			for k in wave:
				total_hp += float(enemy_hp[k]) * hs
				total_dps += float(enemy_dps[k]) * ds
				count += 1
		# 同时出手上限 2 人：总输出按 2/人数 折算
		var active_dps: float = total_dps * minf(1.0, 2.0 / maxf(1.0, float(count)))
		var p_dps: float = light_dps * (1.0 + 0.20 * float(n - 1)) * 1.25   # 粗估强化 + 技巧 25%
		var player_hp: float = 100.0 + FLOOR_MAXHP_GAIN * float(n - 1)
		var player_ehp: float = player_hp * (1.0 + 0.12 * float(n - 1))
		print("[bal] %d层 | %d | %d | %.0f | %.1f | %.1f | %.1fs | %.0f | %.1fs" % [
			n, waves_list.size(), count, total_hp, active_dps, p_dps, total_hp / p_dps, player_ehp, player_ehp / active_dps])
	get_tree().quit()

func _run_upgrade_test() -> void:
	await get_tree().process_frame
	# 1) 每个词条都能加满，且加满后不再被抽到
	var total_stacks := 0
	for u in UPGRADES:
		var caps: int = int(u.max)
		for i in caps:
			_apply_upgrade(u.id)
		total_stacks += caps
		if _upgrade_stack(u.id) != caps:
			print("[upg-test] ✗ %s 层数异常=%d/%d" % [u.name, _upgrade_stack(u.id), caps])
	print("[upg-test] 词条数=%d 总层数=%d（全部加满）" % [UPGRADES.size(), total_stacks])
	var full_roll: Array = _roll_upgrade_cards(3)
	print("[upg-test] 全满层后抽卡数=%d（应为 0）" % full_roll.size())
	# 2) 数值确实生效
	print("[upg-test] 加满后: dmg×%.2f 暴击%.0f%% 吸血%.0f%% 移速×%.2f 减伤%.0f%% 蓄力×%.2f 弹反冲击%.0f 失衡时长×%.1f 生命%.0f" % [
		player.dmg_mult, player.crit_chance * 100.0, player.lifesteal * 100.0, player.move_mult,
		player.armor * 100.0, player.charge_speed, player.parry_shock, EnemyBase3D.break_dur_mult, player.max_hp])
	# 3) 减伤 / 吸血 / 连击增伤 实战验证
	player.hp = 50.0
	player._on_hurt({"damage": 20.0, "knockback": 0.0, "dir": Vector3.RIGHT, "source": null})
	print("[upg-test] 减伤后 HP=%.1f（应对 20×(1-%.2f) 掉血）" % [player.hp, player.armor])
	player._iframe_t = 0.0
	player.hp = 50.0
	player.on_damage_dealt(100.0)
	print("[upg-test] 吸血后 HP=%.1f（+100×%.2f）" % [player.hp, player.lifesteal])
	print("[upg-test] 连击增伤系数（combo=10）= %.2f（封顶 1.40）" % (1.0 + minf(player.combo_dmg * 10.0, 0.4)))
	# 4) 新局：层数 / 静态修正需要手动重置（返回菜单时由 _start_room 之外处理）
	get_tree().quit()

func _run_dodge_test() -> void:
	await get_tree().process_frame
	var d = dummies[0]
	player.position = Vector3(-2.0, 0, 0)
	player.velocity = Vector3.ZERO
	player.stamina = player.stamina_max
	player._dash_cd = 0.0
	await get_tree().create_timer(0.2, true, false, true).timeout
	# 1) 冲刺起手瞬间受击 → 见切
	Input.action_press("dash")
	await get_tree().create_timer(0.04, true, false, true).timeout
	var hp_before: float = player.hp
	var st_before: float = player.stamina
	player._on_hurt({"damage": 30.0, "knockback": 40.0, "dir": Vector3.RIGHT, "source": null})
	var dodges: int = player.perfect_dodges()
	var counter: bool = player.counter_active()
	var hp_kept: bool = is_equal_approx(player.hp, hp_before)
	print("[dodge-test] 见切触发=%s 掉血=%.0f→%.0f 反击buff=%s 体力 %.2f→%.2f" % [str(dodges == 1), hp_before, player.hp, str(counter), st_before, player.stamina])
	Input.action_release("dash")
	# 见切后的下一击应该 ×1.6
	_reset_dummy(d, Vector3(0.4, 0, 0))
	player.position = Vector3(-2.0, 0, 0)
	player.facing = Vector3.RIGHT
	await get_tree().create_timer(0.5, true, false, true).timeout
	var dmg_before: float = d.hp
	Input.action_press("attack")
	await get_tree().create_timer(0.06, true, false, true).timeout
	Input.action_release("attack")
	await get_tree().create_timer(0.5, true, false, true).timeout
	var boost_dmg: float = dmg_before - d.hp
	# 对照组：无 buff 同样一击
	_reset_dummy(d, Vector3(0.4, 0, 0))
	player.position = Vector3(-2.0, 0, 0)
	player.facing = Vector3.RIGHT
	await get_tree().create_timer(0.5, true, false, true).timeout
	var base_before: float = d.hp
	Input.action_press("attack")
	await get_tree().create_timer(0.06, true, false, true).timeout
	Input.action_release("attack")
	await get_tree().create_timer(0.5, true, false, true).timeout
	var base_dmg: float = base_before - d.hp
	print("[dodge-test] 见切反击伤害=%.0f / 普通一击=%.0f（应约 ×%.1f）  buff已消耗=%s" % [boost_dmg, base_dmg, Player3D.COUNTER_MULT, str(not player.counter_active())])
	# 2) 冲刺末段受击不再算见切（会正常掉血）
	_reset_dummy(d, Vector3(3.0, 0, 0))
	player.position = Vector3(-4.0, 0, 0)
	player._dash_cd = 0.0
	player.stamina = player.stamina_max
	player.hp = 100.0
	await get_tree().create_timer(0.3, true, false, true).timeout
	Input.action_press("dash")
	await get_tree().create_timer(0.26, true, false, true).timeout
	var n2: int = player.perfect_dodges()
	var hp2: float = player.hp
	player._on_hurt({"damage": 20.0, "knockback": 20.0, "dir": Vector3.RIGHT, "source": null})
	print("[dodge-test] 冲刺结束后受击: 新见切数=%d（应不变） HP %.0f→%.0f（应掉血）" % [player.perfect_dodges() - n2, hp2, player.hp])
	Input.action_release("dash")
	get_tree().quit()

func _run_slash_tests() -> void:
	var d = dummies[0]
	await get_tree().process_frame
	_reset_dummy(d, Vector3(1.6, 0, 0))
	player.position = Vector3(-2.0, 0, 0)
	player.velocity = Vector3.ZERO
	player.facing = Vector3.RIGHT
	player._dash_cd = 0.0
	await get_tree().create_timer(0.2, true, false, true).timeout
	var before: float = d.hp
	Input.action_press("dash")
	await get_tree().create_timer(0.65, true, false, true).timeout
	Input.action_release("dash")
	await get_tree().create_timer(0.6, true, false, true).timeout
	print("[slash-test] 冲刺蓄力斩 伤害=%.0f 位移=%.1f" % [before - d.hp, player.global_position.x + 2.0])
	get_tree().quit()

func _run_parry_tests() -> void:
	await get_tree().process_frame
	for e in get_tree().get_nodes_in_group("enemy"):
		e.queue_free()
	var sh := Shooter3D.new()
	sh.position = Vector3(4.0, 0, 0)
	sh.fire_interval = 0.9
	add_child(sh)
	player.position = Vector3(0, 0, 0)
	player.hp = 100.0
	await get_tree().create_timer(0.1, true, false, true).timeout
	var sh_before: float = sh.hp
	var hp_before: float = player.hp
	var waited := 0.0
	var pressed := false
	while waited < 6.0:
		waited += 0.02
		await get_tree().create_timer(0.02, true, false, true).timeout
		var near := false
		for b in get_tree().get_nodes_in_group("bullet"):
			if b.from_player == false and Vector2(b.global_position.x - player.global_position.x, b.global_position.z - player.global_position.z).length() < 1.1:
				near = true
		if near:
			Input.action_press("parry")
			await get_tree().create_timer(0.04, true, false, true).timeout
			Input.action_release("parry")
			pressed = true
			break
	print("[parry-test] 按下弹反=%s" % str(pressed))
	await get_tree().create_timer(1.6, true, false, true).timeout
	print("[parry-test] 弹反后: 玩家掉血=%.0f 射手掉血=%.0f" % [hp_before - player.hp, sh_before - sh.hp])
	get_tree().quit()

func _run_execute_tests() -> void:
	await get_tree().process_frame
	var d = dummies[0]
	_reset_dummy(d, Vector3(1.0, 0, 0))
	d.max_posture = 60.0
	player.position = Vector3(-0.8, 0, 0)
	player.facing = Vector3.RIGHT
	player.velocity = Vector3.ZERO
	await get_tree().create_timer(0.2, true, false, true).timeout
	var t := 0.0
	while not d.is_executable() and t < 8.0:
		t += 0.18
		player.position = d.position - Vector3(0.85, 0, 0)
		player.facing = Vector3.RIGHT
		Input.action_press("attack")
		await get_tree().create_timer(0.05, true, false, true).timeout
		Input.action_release("attack")
		await get_tree().create_timer(0.13, true, false, true).timeout
	print("[exec-test] 打空韧性用时=%.1fs 失衡=%s" % [t, str(d.is_executable())])
	# 等玩家收招回到 FREE 再按 E
	var w := 0.0
	while player.state != Player3D.State.FREE and w < 1.0:
		w += 0.02
		await get_tree().create_timer(0.02, true, false, true).timeout
	var hp_before: float = d.hp
	player.position = d.position - Vector3(1.0, 0, 0)
	player.facing = Vector3.RIGHT
	Input.action_press("execute")
	await get_tree().create_timer(0.05, true, false, true).timeout
	Input.action_release("execute")
	await get_tree().create_timer(0.6, true, false, true).timeout
	print("[exec-test] 处决伤害=%.0f 玩家HP=%.0f" % [hp_before - d.hp, player.hp])
	get_tree().quit()

func _run_boss_test() -> void:
	await get_tree().create_timer(0.4, true, false, true).timeout
	var boss: Boss3D = null
	for e in get_tree().get_nodes_in_group("enemy"):
		if e is Boss3D:
			boss = e
	print("[boss-test] Boss 出现=%s HP=%.0f" % [str(boss != null), boss.hp if boss else 0.0])
	var phases: Array = [boss.phase] if boss else []
	var guard := 0
	while boss != null and is_instance_valid(boss) and not boss.dead and guard < 60:
		guard += 1
		boss._on_hurt({"damage": 110.0, "knockback": 0.0, "hitstop": 0.0, "trauma": 0.0,
			"dir": Vector3.RIGHT, "heavy": false, "source": null, "posture": 5.0, "stagger": 0.0})
		await get_tree().create_timer(0.1, true, false, true).timeout
		if is_instance_valid(boss) and not boss.dead and not phases.has(boss.phase):
			phases.append(boss.phase)
	await get_tree().create_timer(0.8, true, false, true).timeout
	print("[boss-test] 阶段=%s 击杀=%s 胜利=%s" % [str(phases), str(boss == null or boss.dead), str(_victory_shown)])
	get_tree().quit()

func _run_room_test() -> void:
	await get_tree().create_timer(0.3, true, false, true).timeout
	var guard := 0
	while not _door_open and guard < 40:
		guard += 1
		for e in get_tree().get_nodes_in_group("enemy"):
			if e is EnemyBase3D and not e.dead:
				e._on_hurt({"damage": 9999.0, "knockback": 0.0, "hitstop": 0.0, "trauma": 0.0,
					"dir": Vector3.RIGHT, "heavy": false, "source": null, "posture": 0.0, "stagger": 0.0})
		await get_tree().create_timer(0.25, true, false, true).timeout
	print("[room-test] 第1层清场: door_open=%s" % str(_door_open))
	player.global_position = Vector3(11.0, 0, 0)
	await get_tree().create_timer(0.2, true, false, true).timeout
	print("[room-test] 进光门: 强化面板=%s 卡片=%d" % [str(_pending_upgrade), _upgrade_cards.size()])
	_choose_upgrade(0)
	await get_tree().create_timer(0.3, true, false, true).timeout
	await get_tree().create_timer(0.9, true, false, true).timeout
	print("[room-test] 选完: 层数=%d 敌人=%d（等 0.7s 传送门预警后落地）" % [room_index, get_tree().get_nodes_in_group("enemy").size()])
	get_tree().quit()

func _demo_step(delta: float) -> void:
	_demo_t += delta
	if _demo_aim_release_t > 0.0:
		_demo_aim_release_t -= delta
		if _demo_aim_release_t <= 0.0 and _demo_aim_action != "":
			Input.action_release(_demo_aim_action)
			_demo_aim_action = ""
	if _demo_press_t > 0.0:
		_demo_press_t -= delta
		if _demo_press_t <= 0.0:
			Input.action_release("attack")
	var target = dummies[0]
	var to_t: Vector3 = target.position - player.position
	to_t.y = 0.0
	var d := to_t.length()
	_press_dir(to_t.normalized(), d > 0.95)
	if d <= 0.95:
		_release_dir()
		if _demo_heavy_t > 0.0:
			_demo_heavy_t -= delta
			if _demo_heavy_t <= 0.0:
				Input.action_release("heavy")
				if _demo_aim_action != "":
					_demo_aim_release_t = 0.15
		else:
			_demo_attack_cd -= delta
			if _demo_attack_cd <= 0.0 and _demo_press_t <= 0.0 and _demo_aim_release_t <= 0.0:
				_demo_attack_cd = 0.22
				_demo_n += 1
				if _demo_n % 5 == 0:
					var kinds := ["", "aim_up", "aim_down", "aim_right"]
					_demo_aim_action = kinds[_demo_heavy_idx % 4]
					_demo_heavy_idx += 1
					if _demo_aim_action != "":
						Input.action_press(_demo_aim_action)
					Input.action_press("heavy")
					_demo_heavy_t = 0.5
				else:
					Input.action_press("attack")
					_demo_press_t = 0.08
	if _demo_t >= 16.0:
		print("[demo] 16 秒结束: 命中=%d 最高连击=%d 最高伤害=%.1f FPS=%.0f" % [_hits, _best_combo, _max_dmg, Engine.get_frames_per_second()])
		print("[demo] 伤害序列: ", _dmg_log)
		get_tree().quit()

func _press_dir(dir: Vector3, moving: bool) -> void:
	if not moving:
		_release_dir()
		return
	_set_action("move_left", dir.x < -0.3)
	_set_action("move_right", dir.x > 0.3)
	_set_action("move_up", dir.z < -0.3)
	_set_action("move_down", dir.z > 0.3)

func _set_action(action: String, on: bool) -> void:
	if on and not _dir_pressed.get(action, false):
		Input.action_press(action)
		_dir_pressed[action] = true
	elif not on and _dir_pressed.get(action, false):
		Input.action_release(action)
		_dir_pressed[action] = false

func _release_dir() -> void:
	for a in ["move_left", "move_right", "move_up", "move_down"]:
		_set_action(a, false)
