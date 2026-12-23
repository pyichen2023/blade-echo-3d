extends Node
## 存档与永久成长（Memory Stele）：最佳纪录、灵韵结晶、永久强化等级
## 数据落在 user://save.json，单文件 JSON，方便手改/备份。

const PATH := "user://save.json"
const TEST_PATH := "user://save_test.json"
const CRYSTAL_RATE := 10.0        # 结算时 10 灵韵 → 1 结晶

const META_DEFS := [
	{"id": "blade", "name": "刃之记忆", "desc": "开局的伤害 +4% / 级", "max": 5, "base_cost": 3},
	{"id": "body", "name": "体之记忆", "desc": "开局的最大生命 +8 / 级", "max": 5, "base_cost": 3},
	{"id": "shadow", "name": "影之记忆", "desc": "开局移速 +3%、回气 +5% / 级", "max": 5, "base_cost": 4},
]

var _path := PATH
var _test_mode := false
var data := {
	"version": 1,
	"best_floor": 0,
	"best_combo": 0,
	"best_dmg": 0.0,
	"total_runs": 0,
	"total_kills": 0,
	"clears": 0,
	"crystals": 0,
	"meta": {"blade": 0, "body": 0, "shadow": 0},
}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	# 自动化测试不读写真实存档（否则 headless 测试会把纪录 / 结晶写进玩家存档）
	for a in OS.get_cmdline_user_args():
		if String(a).begins_with("--test"):
			# 测试模式：读写独立的 save_test.json，且启动时不加载（保证测试可复现）
			_test_mode = true
			_path = TEST_PATH
			return
	load_data()

func load_data() -> void:
	if not FileAccess.file_exists(_path):
		return
	var f := FileAccess.open(_path, FileAccess.READ)
	if f == null:
		return
	var txt := f.get_as_text()
	f.close()
	var parsed = JSON.parse_string(txt)
	if parsed is Dictionary:
		for k in parsed:
			if k == "meta" and parsed[k] is Dictionary:
				for mk in parsed[k]:
					data.meta[mk] = int(parsed[k][mk])
			elif data.has(k):
				data[k] = parsed[k]

func save_data() -> void:
	var f := FileAccess.open(_path, FileAccess.WRITE)
	if f == null:
		return
	f.store_string(JSON.stringify(data, "  "))
	f.close()

## 一局结束（通关或阵亡）：记录纪录并把剩余灵韵折算成结晶
func record_run(floor_num: int, combo: int, max_dmg: float, kills: int, cleared: bool, currency_left: int) -> int:
	var crystals: int = int(floor(float(currency_left) / CRYSTAL_RATE))
	if cleared:
		crystals += 1
	data.best_floor = maxi(int(data.best_floor), floor_num)
	data.best_combo = maxi(int(data.best_combo), combo)
	data.best_dmg = maxf(float(data.best_dmg), max_dmg)
	data.total_runs = int(data.total_runs) + 1
	data.total_kills = int(data.total_kills) + kills
	if cleared:
		data.clears = int(data.clears) + 1
	data.crystals = int(data.crystals) + crystals
	save_data()
	return crystals

func meta_rank(id: String) -> int:
	return int(data.meta.get(id, 0))

func meta_def(id: String) -> Dictionary:
	for d in META_DEFS:
		if d.id == id:
			return d
	return {}

func meta_cost(id: String) -> int:
	var d := meta_def(id)
	if d.is_empty():
		return 9999
	return int(d.base_cost) + 3 * meta_rank(id)

func can_buy_meta(id: String) -> bool:
	var d := meta_def(id)
	if d.is_empty():
		return false
	if meta_rank(id) >= int(d.max):
		return false
	return int(data.crystals) >= meta_cost(id)

func buy_meta(id: String) -> bool:
	if not can_buy_meta(id):
		return false
	data.crystals = int(data.crystals) - meta_cost(id)
	data.meta[id] = meta_rank(id) + 1
	save_data()
	return true

## 把永久强化应用到玩家（开局调用）
func apply_meta(player: Node) -> void:
	if player == null:
		return
	var blade := meta_rank("blade")
	var body := meta_rank("body")
	var shadow := meta_rank("shadow")
	if blade > 0:
		player.dmg_mult += 0.04 * float(blade)
	if body > 0:
		player.max_hp += 8.0 * float(body)
		player.hp = player.max_hp
	if shadow > 0:
		player.move_mult += 0.03 * float(shadow)
		player.stamina_regen_mult += 0.05 * float(shadow)

func wipe() -> void:
	if FileAccess.file_exists(_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_path))
	data = {
		"version": 1, "best_floor": 0, "best_combo": 0, "best_dmg": 0.0,
		"total_runs": 0, "total_kills": 0, "clears": 0, "crystals": 0,
		"meta": {"blade": 0, "body": 0, "shadow": 0},
	}
