extends RefCounted
class_name ArenaTerrain
## 竞技场高度场（三级玛雅台地 + 四面台阶 + 中央祭坛台）
##
## 与 tools/make_arena_map.py 里的 height_at() 必须保持一致（同一套常量/公式），
## 玩家、敌人、箭矢、石柱、宝箱都靠它算脚底高度。
##
## 布局（Godot 坐标，X 右 / Z 前，中心在原点）：
##   L0 地面  y = 0.0   外圈，敌人从这里刷出来
##   L1 平台  y = 0.6   |x| ≤ 6.8 且 |z| ≤ 4.2；四周坡道带 x 6.8→8.7 / z 4.2→5.7
##   L2 祭坛  y = 1.2   |x| ≤ 2.6 且 |z| ≤ 2.0；四周坡道带 x 2.6→3.9 / z 2.0→3.1
##   坡道按 0.1m 量化成台阶（视觉与手感都是踏步）
## 说明：所有柱子位置（±6.4/±4.2/±5.5/±3.2…）都落在 L1 平面内，不会踩在坡道上。

const LEVEL1_Y := 0.6
const LEVEL2_Y := 1.2
const L1_HX := 6.8
const L1_HZ := 4.2
const L1_RAMP_X := 1.9
const L1_RAMP_Z := 1.5
const L2_HX := 2.6
const L2_HZ := 2.0
const L2_RAMP_X := 1.3
const L2_RAMP_Z := 1.1
const STEP := 0.1

## 连续（未量化）高度
static func smooth_height(x: float, z: float) -> float:
	var ax := absf(x)
	var az := absf(z)
	var in_l1 := ax <= L1_HX and az <= L1_HZ
	var y := LEVEL1_Y
	if not in_l1:
		var tx := clampf((L1_HX + L1_RAMP_X - ax) / L1_RAMP_X, 0.0, 1.0)
		var tz := clampf((L1_HZ + L1_RAMP_Z - az) / L1_RAMP_Z, 0.0, 1.0)
		y = LEVEL1_Y * minf(tx, tz)
	if ax <= L2_HX and az <= L2_HZ:
		y = LEVEL2_Y
	elif in_l1:
		var sx := clampf((L2_HX + L2_RAMP_X - ax) / L2_RAMP_X, 0.0, 1.0)
		var sz := clampf((L2_HZ + L2_RAMP_Z - az) / L2_RAMP_Z, 0.0, 1.0)
		y = LEVEL1_Y + (LEVEL2_Y - LEVEL1_Y) * minf(sx, sz)
	return y

## 台阶化后的高度（脚底高度）
static func height_at(x: float, z: float) -> float:
	return snappedf(smooth_height(x, z), STEP)

## 是否站在 L1 以上（用于判断高处）
static func level_of(x: float, z: float) -> int:
	var h := height_at(x, z)
	if h >= LEVEL2_Y - 0.05:
		return 2
	if h >= LEVEL1_Y - 0.05:
		return 1
	return 0
