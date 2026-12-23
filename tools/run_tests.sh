#!/usr/bin/env bash
# 一键跑全套 headless 自动化测试（CI / 提交前检查）
# 用法：tools/run_tests.sh [--verbose]
set -uo pipefail

cd "$(dirname "$0")/.."
GODOT="${GODOT:-godot}"
VERBOSE="${1:-}"
TESTS=(
  --test-heavies      # 四种方向重击伤害
  --test-slash        # 冲刺蓄力斩
  --test-parry        # 弹反
  --test-execute      # 处决（削韧→失衡→处决）
  --test-exec2        # 处决 2.0（百分比伤害 / 击杀回血）
  --test-move         # 跳跃 / 矮跳 / 体力
  --test-ai           # 群体 AI 战术（出手上限 / 包围 / 绕后 / 残血躲避）
  --test-dodge        # 见切（完美闪避）+ 反击
  --test-upgrades     # 残响词条系统
  --test-gear         # 遗物掉落 / 穿脱对称
  --test-shop         # 灵韵与祭坛商店
  --test-pot          # 可破坏陶罐
  --test-lock         # 锁敌系统
  --test-elite        # 镜傀儡 + 精英词条
  --test-boss         # Boss 三阶段与通关
  --test-boss2        # Boss 新招式（AOE 预警圈 / 瞬移连突）
  --test-save         # 存档与永久成长
  --test-difficulty   # 难度模式 / 无尽模式
  --test-room         # 房间流程（清场→强化→下一层）
  --test-balance      # 数值平衡表
)

fail=0
for t in "${TESTS[@]}"; do
  out=$(timeout 90 "$GODOT" --path . --headless -- "$t" 2>&1)
  errs=$(echo "$out" | grep -E "SCRIPT ERROR|ERROR:|Parse Error" | head -3)
  if [ -n "$errs" ]; then
    echo "✗ $t"
    echo "$errs" | sed 's/^/    /'
    fail=$((fail + 1))
  else
    echo "✓ $t"
  fi
  if [ "$VERBOSE" = "--verbose" ]; then
    echo "$out" | grep -E "^\[" | grep -v "^\[enemy\]\|^\[player\]\|^\[arena\]" | sed 's/^/    /'
  fi
done

echo "----"
if [ "$fail" -eq 0 ]; then
  echo "全部 ${#TESTS[@]} 项测试通过 ✅"
else
  echo "有 $fail 项测试报错 ❌"
fi
exit "$fail"
