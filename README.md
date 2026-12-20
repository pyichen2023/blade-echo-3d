# 刃影残响 3D · Blade Echo 3D

> 俯视角第三人称动作 Roguelite 原型（Godot 4.8 / GL Compatibility），核显可跑 60 FPS。
> 用最短的反馈延迟，让每一次挥刀都有"砍到了"的实感。

![游戏截图](docs/screenshot.png)

## 特性

- **完整战斗系统**：轻击 4 段连招、4 种方向重击（上挑 / 下劈 / 突刺 / 回旋斩）、冲刺蓄力斩、蓄力弹幕、弹反（反射子弹）、处决
- **打击感（Juice）**：顿帧、白闪、击退、震屏、刀光、慢动作、程序化合成音效、伤害数字
- **敌人 AI**：裂兵（近战突进）、铁盾卫（持盾）、影弓手（远程弹幕）、训练假人
- **关卡流程**：4 层波次房（每层不同柱子布局）+ 第 5 层 Boss「镜渊」三阶段 + 通关结算
- **Roguelite 强化**：清场后三选一（伤害 / 削韧 / 弹反 / 冲刺无敌 / 弹幕 / 处决）
- **新手教学**：10 步引导 + `Tab` 帮助面板
- **镜头**：黑神话式越肩跟随（鼠标滑动转视角 / 滚轮缩放 / V 切固定俯视防晕）
- **3D 美术与模型**：Blender 建模脚本（`tools/make_player_model.py`）+ `player.glb`、程序化场景、网格着色器地面、粒子与光影

## 运行

需要 [Godot 4.8](https://godotengine.org/)（开启 `GL Compatibility` 渲染，核显友好）：

```bash
godot --path .            # 直接游玩
godot --path . -e         # 打开编辑器
```

## 操作

| 按键 | 动作 |
|---|---|
| `W A S D` | 移动（相机相对方向） |
| 鼠标滑动 | 转动视角（右键拖动），滚轮缩放，`V` 切换固定俯视 |
| `J` / 鼠标左键 | 轻击（4 段连招） |
| `K` / 鼠标右键 | 重击（按住蓄力：↑上挑 ↓下劈 ←→突刺，原地回旋斩） |
| `L` | 弹幕（按住蓄力扇形齐射） |
| `M` | 弹反（0.16s 窗口，可反弹子弹） |
| `E` | 处决（敌人失衡时靠近按） |
| `空格` / `Shift` | 冲刺（轻点无敌帧 / 按住蓄力斩） |
| `Tab` | 帮助面板 |
| `Esc` | 释放/捕获鼠标 |

## 自动化测试

```bash
godot --path . --headless -- --test-heavies
godot --path . --headless -- --test-slash
godot --path . --headless -- --test-parry
godot --path . --headless -- --test-execute
godot --path . --headless -- --test-boss
godot --path . --headless -- --test-room
godot --path . --headless -- --demo    # 自动战斗 16 秒
```

## 项目结构

```
3d-echo/
├── main.gd / main.tscn   # 主场景：波次 / 房间 / 三选一 / Boss / 教学 / HUD
├── actors/               # 玩家 Player3D 与敌人 AI（裂兵 / 铁盾卫 / 影弓手 / Boss）
├── combat/               # Hitbox / Hurtbox / 子弹
├── autoload/             # 输入映射、事件总线、打击感、特效、程序化音频
├── fx/                   # 刀光、冲击环、火花、残影、伤害数字、地面着色器
├── world/                # 竞技场场景与障碍
├── ui/                   # 教学与帮助面板
├── assets/               # 字体、模型（player.glb / player.blend）
├── tools/                # Blender 建模脚本
└── docs/                 # 截图与设计文档（GDD）
```

详细设计见 [docs/GDD.md](docs/GDD.md)。

## 许可

本项目采用 [MIT License](LICENSE) 开源。
