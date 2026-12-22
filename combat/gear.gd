extends RefCounted
class_name GearItem
## 装备（遗物）：三槽位「刃 / 影 / 髓」，稀有度决定词条数量，层数决定词条强度。
## 装备效果是增量式的：apply(player, -1) 可以精确回退，换装不会产生数值泄漏。

const SLOT_NAMES := {"blade": "刃", "shadow": "影", "marrow": "髓"}
const SLOT_ORDER := ["blade", "shadow", "marrow"]
const SLOT_DESC := {
	"blade": "刃 · 主攻击",
	"shadow": "影 · 主机动",
	"marrow": "髓 · 主生存",
}
const RARITY_NAME := {"common": "凡品", "rare": "珍品", "epic": "绝品"}
const RARITY_COLOR := {
	"common": Color(0.75, 0.85, 0.95),
	"rare": Color(0.55, 0.88, 1.0),
	"epic": Color(1.0, 0.82, 0.4),
}
const RARITY_AFFIXES := {"common": 1, "rare": 2, "epic": 3}
const RARITY_SCALE := {"common": 1.0, "rare": 1.5, "epic": 2.2}
const RARITY_WEIGHT := {"common": 1.0, "rare": 0.5, "epic": 0.16}

const SLOT_POOL := {
	"blade": ["damage", "crit", "posture", "counter", "charge", "execute", "bullet"],
	"shadow": ["speed", "stamina", "iframe", "crit", "parry", "charge"],
	"marrow": ["hp", "armor", "lifesteal", "posture", "execute", "stamina"],
}

const AFFIX_NAME := {
	"damage": "伤害", "crit": "暴击", "lifesteal": "吸血", "hp": "生命",
	"armor": "减伤", "speed": "移速", "stamina": "回气", "iframe": "无敌帧",
	"parry": "弹反窗", "posture": "削韧", "counter": "见切", "charge": "蓄力",
	"execute": "处决", "bullet": "弹幕",
}
## 每 1 单位词条对应的实际效果
const AFFIX_UNIT := {
	"damage": "+8% 伤害", "crit": "+4% 暴击", "lifesteal": "+2% 吸血", "hp": "+8 生命",
	"armor": "+4% 减伤", "speed": "+4% 移速", "stamina": "+8% 回气", "iframe": "+6% 无敌帧",
	"parry": "+0.02s 弹反窗", "posture": "+8% 削韧", "counter": "+6% 见切反击", "charge": "+8% 蓄力速度",
	"execute": "+8% 处决伤害", "bullet": "+1 弹幕伤害",
}
const NAMES := {
	"blade": ["残月", "裂霜", "落星", "断罪", "无相", "赤霄", "听雨"],
	"shadow": ["掠影", "踏雪", "流萤", "惊鸿", "逐风", "夜行", "无声"],
	"marrow": ["沉玉", "磐石", "不灭", "归墟", "长夜", "守拙", "饮霜"],
}

var slot := "blade"
var rarity := "common"
var tier := 1
var item_name := ""
var affixes := {}          # {stat: units}

static func roll(floor_num: int, forced_slot: String = "") -> GearItem:
	var g := GearItem.new()
	g.slot = forced_slot if forced_slot != "" else SLOT_ORDER[randi() % SLOT_ORDER.size()]
	g.tier = maxi(1, floor_num)
	# 稀有度：层数越高越容易出珍/绝
	var r := randf()
	var epic_p := 0.06 + 0.05 * float(floor_num)
	var rare_p := 0.28 + 0.07 * float(floor_num)
	if r < epic_p:
		g.rarity = "epic"
	elif r < epic_p + rare_p:
		g.rarity = "rare"
	else:
		g.rarity = "common"
	var names: Array = NAMES[g.slot]
	g.item_name = names[randi() % names.size()]
	var pool: Array = SLOT_POOL[g.slot].duplicate()
	pool.shuffle()
	var n_aff: int = int(RARITY_AFFIXES[g.rarity])
	var scale: float = float(RARITY_SCALE[g.rarity]) * (1.0 + 0.22 * float(g.tier - 1))
	for i in n_aff:
		if i >= pool.size():
			break
		var stat: String = pool[i]
		var units: int = maxi(1, round(scale * randf_range(0.85, 1.2)))
		g.affixes[stat] = int(g.affixes.get(stat, 0)) + units
	return g

## 战力评分（用于比较同名槽位谁更强）
func power() -> float:
	var p := 0.0
	for k in affixes:
		p += float(affixes[k]) * 10.0
	p += (tier - 1) * 2.0
	match rarity:
		"rare": p += 6.0
		"epic": p += 16.0
	return p

func display_name() -> String:
	return "%s·%s[%s]" % [SLOT_NAMES[slot], item_name, RARITY_NAME[rarity]]

func color() -> Color:
	return RARITY_COLOR.get(rarity, Color.WHITE)

func affix_text() -> String:
	var parts: Array = []
	for k in affixes:
		parts.append("%s×%d" % [AFFIX_NAME.get(k, k), int(affixes[k])])
	return " / ".join(parts)

func summary() -> String:
	return "%s  %s" % [display_name(), affix_text()]

## 把装备效果加到玩家（sign = +1 装备 / -1 卸下）
func apply(player: Node, sign: int = 1) -> void:
	if player == null:
		return
	for stat in affixes:
		var v: float = float(affixes[stat]) * float(sign)
		match stat:
			"damage": player.dmg_mult += 0.08 * v
			"crit": player.crit_chance += 0.04 * v
			"lifesteal": player.lifesteal += 0.02 * v
			"hp":
				player.max_hp += 8.0 * v
				player.hp = clampf(player.hp + 8.0 * v, 1.0, player.max_hp)
			"armor": player.armor = clampf(player.armor + 0.04 * v, 0.0, 0.6)
			"speed": player.move_mult += 0.04 * v
			"stamina": player.stamina_regen_mult += 0.08 * v
			"iframe": player.dash_iframe_mult += 0.06 * v
			"parry": player.parry_bonus += 0.02 * v
			"posture": player.posture_mult += 0.08 * v
			"counter": player.counter_bonus += 0.06 * v
			"charge": player.charge_speed += 0.08 * v
			"execute": player.execute_mult += 0.08 * v
			"bullet": player.bullet_dmg_bonus += 1.0 * v
