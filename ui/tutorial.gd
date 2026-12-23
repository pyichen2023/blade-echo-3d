extends CanvasLayer
class_name Tutorial
## 教学引导：分步目标 + 完成提示 + Tab 帮助面板

signal finished

const FONT_PATH := "res://assets/fonts/ui.ttf"

var player: Node3D
var steps: Array = []
var index := 0
var active := true

var _font: Font
var _panel: ColorRect
var _title: Label
var _text: Label
var _flash := 0.0
var _hold := 0.0
var _last_pos := Vector3.ZERO
var _moved := 0.0
var _help_layer: CanvasLayer

func _ready() -> void:
	layer = 4
	process_mode = Node.PROCESS_MODE_ALWAYS
	if FileAccess.file_exists(FONT_PATH):
		var f := FontFile.new()
		f.load_dynamic_font(FONT_PATH)
		_font = f
	else:
		_font = ThemeDB.fallback_font

	steps = [
		{"check": "move", "title": "移动", "text": "WASD 移动，鼠标或方向键决定朝向"},
		{"check": "hit", "title": "轻击", "text": "按 J（或鼠标左键）挥刀 —— 连点打出 4 段连招"},
		{"check": "shoot", "title": "弹幕", "text": "按 L 发射弹幕，按住 L 蓄力可扇形齐射"},
		{"check": "heavy", "title": "重击", "text": "按住 K 蓄力：↑上挑 ↓下劈 ←→突刺 原地回旋斩"},
		{"check": "charge_slash", "title": "冲刺蓄力斩", "text": "按住空格蓄力，松开冲出无敌斩"},
		{"check": "dodge", "title": "见切", "text": "敌人出手瞬间点空格冲刺——无敌帧吃掉伤害触发【见切】：返还体力，下一击 ×1.6"},
		{"check": "lock", "title": "锁定", "text": "按 Q 锁定最近敌人（再按切换目标）：朝向与镜头自动对准，可侧移绕圈"},
		{"check": "broken", "title": "削韧", "text": "连续轻击把敌人蓝色韧性条打空 → 失衡"},
		{"check": "execute", "title": "处决", "text": "失衡的敌人头顶出现 E，靠近按 E 处决并回血"},
		{"check": "parry", "title": "弹反", "text": "按 M 弹反：弹幕会被打回去，近战敌人直接失衡"},
		{"check": "chest", "title": "宝箱", "text": "右后方有一个宝箱，靠近按 E：回复 30 生命 + 掉一件遗物"},
		{"check": "clear", "title": "清场", "text": "清光这一层所有敌人"},
		{"check": "shop", "title": "灵韵祭坛", "text": "清场后左侧升起祭坛，靠近按 E 花灵韵买补给 / 体力 / 遗物"},
		{"check": "upgrade", "title": "强化", "text": "走进右侧光门，按 1 / 2 / 3 选一项残响强化"},
	]

	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	_panel = ColorRect.new()
	_panel.position = Vector2(150, 244)
	_panel.size = Vector2(340, 52)
	_panel.color = Color(0.05, 0.07, 0.12, 0.82)
	root.add_child(_panel)
	var bar := ColorRect.new()
	bar.position = Vector2(150, 244)
	bar.size = Vector2(4, 52)
	bar.color = Color(0.55, 0.92, 1.0)
	root.add_child(bar)

	_title = _label(root, Vector2(164, 248), 10, Color(0.6, 0.9, 1.0))
	_text = _label(root, Vector2(164, 264), 12, Color(1, 1, 1, 0.95))
	_refresh()
	_show_help(false)

func _label(parent: Control, pos: Vector2, size: int, color: Color) -> Label:
	var l := Label.new()
	l.position = pos
	l.add_theme_font_override("font", _font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	l.add_theme_constant_override("outline_size", 3)
	parent.add_child(l)
	return l

func _refresh() -> void:
	if index >= steps.size():
		return
	var s: Dictionary = steps[index]
	_title.text = "教学 %d/%d · %s" % [index + 1, steps.size(), s.title]
	_text.text = s.text

func notify(event_name: String) -> void:
	if not active or index >= steps.size() or _hold > 0.0:
		return
	if steps[index].check == event_name:
		_hold = 0.55
		_flash = 1.0
		Audio.play("chime", 0.05, -4.0)
		_text.text = "✓ " + steps[index].text
		_text.add_theme_color_override("font_color", Color(0.6, 1.0, 0.6))
		index += 1
		if index >= steps.size():
			_hold = 1.4
			finished.emit()

func _process(delta: float) -> void:
	# 帮助面板开关
	if Input.is_key_pressed(KEY_TAB) and not _tab_was_down:
		_show_help(_help_layer == null)
	_tab_was_down = Input.is_key_pressed(KEY_TAB)

	if not active:
		return
	# 移动检测
	if player != null and is_instance_valid(player):
		if _last_pos == Vector3.ZERO:
			_last_pos = player.global_position
		_moved += _last_pos.distance_to(player.global_position)
		_last_pos = player.global_position
		if _moved > 130.0:
			notify("move")

	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta * 2.0)
		_panel.color = Color(0.05 + 0.25 * _flash, 0.07 + 0.4 * _flash, 0.12 + 0.2 * _flash, 0.82)
	if _hold > 0.0:
		_hold -= delta
		if _hold <= 0.0:
			if index >= steps.size():
				active = false
				_visible_banner(false)
			else:
				_text.add_theme_color_override("font_color", Color(1, 1, 1, 0.95))
				_refresh()

var _tab_was_down := false

func _visible_banner(v: bool) -> void:
	_panel.visible = v
	_title.visible = v
	_text.visible = v

func _show_help(on: bool) -> void:
	if not on:
		if _help_layer != null:
			_help_layer.queue_free()
			_help_layer = null
		get_tree().paused = false
		return
	_help_layer = CanvasLayer.new()
	_help_layer.layer = 20
	_help_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_help_layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_help_layer.add_child(root)
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.03, 0.06, 0.9)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	var title := _label(root, Vector2(40, 26), 16, Color(1, 0.92, 0.5))
	title.text = "操作与机制（按 Tab 关闭）"
	var lines := [
		"移动  WASD        朝向/瞄准  鼠标 或 方向键（360° 自由瞄准，可与移动方向不同）",
		"轻击  J / 鼠标左键 —— 4 段连招；每段造成【削韧】与【硬直】，可打断敌人蓄势",
		"重击  K（按住蓄力）—— ↑上挑  ↓下劈(冲击波)  ←→突刺 原地不动=回旋斩",
		"弹幕  L / 鼠标右键 —— 轻点单发，按住蓄力：3 连（35%）→ 5 连穿透（75%）",
		"体力  —— 上限 3 格，每次冲刺/冲刺蓄力消耗 1 格，约 1.2 秒回 1 格（HUD 血条下方三段）",
		"冲刺  空格/Shift    —— 按下即闪避（第 0 帧无敌帧）；按住不放=接蓄力斩，松开冲出去（无敌+高伤害）",
		"跳跃  C / F         —— 可变高度跳跃（提前松键=矮跳）；腾空时近战判定会从头顶掠过",
		"弹反  M             —— 0.16s 窗口；弹幕会被反转打回去，近战敌人直接失衡",
		"见切  空格（瞬间）  —— 在攻击命中前 0.15s 内起跳冲刺=【见切】：免伤 + 返体力 + 下一击 ×1.6",
		"处决  E             —— 敌人韧性打空进入【失衡】时靠近按下：高伤害 + 回血",
		"锁定  Q             —— 锁定最近敌人（再按切换目标）：朝向对准目标、镜头自动回正，可侧移绕圈",
		"",
		"机制：",
		"· 敌人头顶蓝条=韧性，打空 → 失衡（金环 + 头顶 E，受伤 1.5 倍）",
		"· 铁盾卫正面只受 15% 伤害：用重击或弹反破防，或绕到背后打",
		"· 裂兵亮红圈是在蓄势，此时一刀 J 就能打断它",
		"· 清光所有波次 → 右侧光门亮起 → 进去三选一强化；左侧祭坛（E）花灵韵买补给",
		"· 右后方宝箱（E）：回血 + 遗物掉落；精英敌人（橙血条）掉双倍灵韵",
		"· 训练场：开场按 T 进入，木桩随便打、不会掉血",
		"   第 5 层是 Boss「镜渊」，击杀即通关",
	]
	var y := 62.0
	for l in lines:
		var lab := _label(root, Vector2(52, y), 11, Color(0.92, 0.96, 1.0))
		lab.text = l
		y += 17.0
	_help_layer.set_meta("root", root)
	_make_help_root(root)
	get_tree().paused = true

func _make_help_root(_root: Control) -> void:
	pass
