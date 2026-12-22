extends Node
## 运行时注册键位（避免手写 project.godot 的 input 序列化）

const KEYS := {
	"move_left": [KEY_A],
	"move_right": [KEY_D],
	"move_up": [KEY_W],
	"move_down": [KEY_S],
	"aim_left": [KEY_LEFT],
	"aim_right": [KEY_RIGHT],
	"aim_up": [KEY_UP],
	"aim_down": [KEY_DOWN],
	"attack": [KEY_J],
	"heavy": [KEY_K],
	"dash": [KEY_SPACE, KEY_SHIFT],
	"shoot": [KEY_L],
	"parry": [KEY_M],
	"execute": [KEY_E],
	"ultimate": [KEY_Q],
	"jump": [KEY_C, KEY_F],
}

const AXES := [
	["move_left", JOY_AXIS_LEFT_X, -1.0],
	["move_right", JOY_AXIS_LEFT_X, 1.0],
	["move_up", JOY_AXIS_LEFT_Y, -1.0],
	["move_down", JOY_AXIS_LEFT_Y, 1.0],
	# 手柄右摇杆也当瞄准
	["aim_left", JOY_AXIS_RIGHT_X, -1.0],
	["aim_right", JOY_AXIS_RIGHT_X, 1.0],
	["aim_up", JOY_AXIS_RIGHT_Y, -1.0],
	["aim_down", JOY_AXIS_RIGHT_Y, 1.0],
]

const BUTTONS := {
	"attack": JOY_BUTTON_X,
	"heavy": JOY_BUTTON_Y,
	"dash": JOY_BUTTON_A,
	"shoot": JOY_BUTTON_B,
	"parry": JOY_BUTTON_LEFT_STICK,
	"execute": JOY_BUTTON_RIGHT_SHOULDER,
	"ultimate": JOY_BUTTON_LEFT_SHOULDER,
}

func _ready() -> void:
	for action in KEYS:
		if InputMap.has_action(action):
			InputMap.erase_action(action)
		InputMap.add_action(action, 0.2)
		for key in KEYS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			InputMap.action_add_event(action, ev)
	for a in AXES:
		var ev := InputEventJoypadMotion.new()
		ev.axis = a[1]
		ev.axis_value = a[2]
		InputMap.action_add_event(a[0], ev)
	var mb := InputEventMouseButton.new()
	mb.button_index = MOUSE_BUTTON_LEFT
	InputMap.action_add_event("attack", mb)
	var mb2 := InputEventMouseButton.new()
	mb2.button_index = MOUSE_BUTTON_RIGHT
	InputMap.action_add_event("heavy", mb2)
	for action in BUTTONS:
		var ev := InputEventJoypadButton.new()
		ev.button_index = BUTTONS[action]
		InputMap.action_add_event(action, ev)
