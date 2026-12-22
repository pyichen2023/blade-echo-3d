"""Blender 无界面脚本：敌人 + Boss 骨架与动作 → chr_*.glb（阶段 C-3）

运行：  blender --background --python tools/make_enemy_anim.py
        blender --background --python tools/make_enemy_anim.py -- --only rusher

产出（覆盖 assets/models/ 下同名文件）：
  chr_rusher.glb   7 动作: idle run windup lunge recover hit dead
  chr_shield.glb   7 动作: idle walk bash_windup bash hit guard_break dead
  chr_shooter.glb  6 动作: idle run aim shoot hit dead
  chr_turret.glb   4 动作: idle charge fire break          （3D 版暂无对应脚本，先备好资产）
  chr_boss.glb     8 动作: idle dash_windup dash_slash cast teleport hit dead
                           （cast 同时用于 ring/fan/spiral 三种施法）
  chr_dummy.glb    3 动作: idle hit break
  docs/anim_enemies.png   全部动作的代表帧拼图（验收用）
  tools/blend/enemy_rig.blend

约定与玩家骨架一致：Blender Z 向上、面朝 -Y、+X 是角色左侧、1 单位 = 1 米；
每部件整块绑一根骨（刚性蒙皮）；动作名 = Godot 里 AnimationPlayer 的动画名。
坐标直觉（玩家骨架 probe 实测）：直立骨 rx>0 前倾 / ry>0 向左扭 / rz>0 向右倾；
四肢 rx<0 前摆、小腿 rx>0 屈膝、Weapon rx>0 刀尖下压；ring 骨的 ry 让它原地自转。
"""
import bpy
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_characters as mc        # noqa: E402

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS = os.path.join(ROOT, "docs")
BLEND = os.path.join(ROOT, "tools/blend/enemy_rig.blend")
FPS = 30

# =========================================================================== 骨架
# (name, head, tail, parent, connected)
BONES = {
    "rusher": [
        ("Root", (0, 0, 0), (0, 0, 0.10), None, False),
        ("Hips", (0, 0.03, 0.62), (0, 0.03, 0.74), "Root", False),
        ("Torso", (0, 0.04, 0.74), (0, 0.03, 1.08), "Hips", True),
        ("Head", (0, -0.05, 1.10), (0, -0.08, 1.34), "Torso", False),
        ("Arm_L", (0.24, 0.0, 1.06), (0.42, -0.14, 0.82), "Torso", False),
        ("Hand_L", (0.42, -0.14, 0.82), (0.46, -0.18, 0.78), "Arm_L", True),
        ("Weapon_L", (0.46, -0.18, 0.78), (0.48, -1.00, 0.70), "Hand_L", False),
        ("Arm_R", (-0.24, 0.0, 1.06), (-0.36, -0.10, 0.74), "Torso", False),
        ("UpperLeg_L", (0.14, 0.05, 0.66), (0.15, 0.03, 0.34), "Hips", False),
        ("LowerLeg_L", (0.15, 0.03, 0.34), (0.13, 0.0, 0.09), "UpperLeg_L", True),
        ("Foot_L", (0.13, 0.0, 0.09), (0.13, -0.20, 0.02), "LowerLeg_L", True),
        ("UpperLeg_R", (-0.14, 0.05, 0.66), (-0.15, 0.03, 0.34), "Hips", False),
        ("LowerLeg_R", (-0.15, 0.03, 0.34), (-0.13, 0.0, 0.09), "UpperLeg_R", True),
        ("Foot_R", (-0.13, 0.0, 0.09), (-0.13, -0.20, 0.02), "LowerLeg_R", True),
    ],
    "shield": [
        ("Root", (0, 0, 0), (0, 0, 0.10), None, False),
        ("Hips", (0, 0, 0.98), (0, 0, 1.14), "Root", False),
        ("Torso", (0, 0, 1.14), (0, 0, 1.62), "Hips", True),
        ("Head", (0, 0, 1.62), (0, 0, 2.02), "Torso", True),
        ("Arm_L", (0.40, 0.0, 1.56), (0.46, -0.06, 1.16), "Torso", False),
        ("LowerArm_L", (0.46, -0.06, 1.16), (0.44, -0.24, 0.90), "Arm_L", True),
        ("Hand_L", (0.44, -0.24, 0.90), (0.46, -0.30, 0.86), "LowerArm_L", True),
        ("Weapon_L", (0.46, -0.30, 0.86), (0.53, -0.66, 0.70), "Hand_L", False),
        ("Arm_R", (-0.40, 0.0, 1.56), (-0.46, -0.06, 1.16), "Torso", False),
        ("LowerArm_R", (-0.46, -0.06, 1.16), (-0.44, -0.24, 0.90), "Arm_R", True),
        ("Shield", (0, -0.62, 0.42), (0, -0.62, 1.42), "Torso", False),
        ("UpperLeg_L", (0.17, 0.0, 0.98), (0.17, 0.0, 0.52), "Hips", False),
        ("LowerLeg_L", (0.17, 0.0, 0.52), (0.18, 0.0, 0.12), "UpperLeg_L", True),
        ("Foot_L", (0.18, 0.0, 0.12), (0.18, -0.22, 0.03), "LowerLeg_L", True),
        ("UpperLeg_R", (-0.17, 0.0, 0.98), (-0.17, 0.0, 0.52), "Hips", False),
        ("LowerLeg_R", (-0.17, 0.0, 0.52), (-0.18, 0.0, 0.12), "UpperLeg_R", True),
        ("Foot_R", (-0.18, 0.0, 0.12), (-0.18, -0.22, 0.03), "LowerLeg_R", True),
    ],
    "shooter": [
        ("Root", (0, 0, 0), (0, 0, 0.10), None, False),
        ("Hips", (0, 0, 0.84), (0, 0, 0.96), "Root", False),
        ("Torso", (0, 0, 0.96), (0, 0, 1.22), "Hips", True),
        ("Head", (0, 0, 1.22), (0, 0, 1.50), "Torso", True),
        ("Arm_R", (-0.22, 0.0, 1.14), (-0.34, -0.20, 1.04), "Torso", False),
        ("LowerArm_R", (-0.34, -0.20, 1.04), (-0.30, -0.44, 1.06), "Arm_R", True),
        ("Hand_R", (-0.30, -0.44, 1.06), (-0.32, -0.52, 1.06), "LowerArm_R", True),
        ("Bow", (-0.32, -0.50, 1.06), (-0.32, -0.50, 1.42), "Hand_R", False),
        ("Arm_L", (0.22, 0.0, 1.14), (0.30, -0.16, 0.96), "Torso", False),
        ("LowerArm_L", (0.30, -0.16, 0.96), (0.16, -0.30, 1.04), "Arm_L", True),
        ("UpperLeg_L", (0.12, 0.0, 0.86), (0.12, 0.02, 0.50), "Hips", False),
        ("LowerLeg_L", (0.12, 0.02, 0.50), (0.12, 0.0, 0.08), "UpperLeg_L", True),
        ("Foot_L", (0.12, 0.0, 0.08), (0.12, -0.20, 0.02), "LowerLeg_L", True),
        ("UpperLeg_R", (-0.12, 0.0, 0.86), (-0.12, 0.02, 0.50), "Hips", False),
        ("LowerLeg_R", (-0.12, 0.02, 0.50), (-0.12, 0.0, 0.08), "UpperLeg_R", True),
        ("Foot_R", (-0.12, 0.0, 0.08), (-0.12, -0.20, 0.02), "LowerLeg_R", True),
    ],
    "turret": [
        ("Root", (0, 0, 0), (0, 0, 0.10), None, False),
        ("Body", (0, 0, 0.22), (0, 0, 1.60), "Root", False),
        ("Core", (0, 0, 1.86), (0, 0, 2.06), "Root", False),
        ("Ring1", (0, 0, 1.62), (0, 0, 1.82), "Root", False),
        ("Ring2", (0, 0, 1.86), (0, 0, 2.06), "Root", False),
        ("Ring3", (0, 0, 2.08), (0, 0, 2.28), "Root", False),
    ],
    "boss": [
        ("Root", (0, 0, 0), (0, 0, 0.16), None, False),
        ("Body", (0, 0, 0.22), (0, 0, 1.05), "Root", False),
        ("Core", (0, 0, 1.06), (0, 0, 1.30), "Body", False),
        ("Ring1", (0, 0, 1.06), (0, 0, 1.30), "Root", False),
        ("Ring2", (0, 0, 1.06), (0, 0, 1.30), "Root", False),
        ("Ring3", (0, 0, 1.06), (0, 0, 1.30), "Root", False),
        ("Shards", (0, 0, 1.06), (0, 0, 1.30), "Root", False),
    ],
    "dummy": [
        ("Root", (0, 0, 0), (0, 0, 0.10), None, False),
        ("Post", (0, 0, 0.10), (0, 0, 1.05), "Root", False),
        ("Head", (0, 0, 1.05), (0, 0, 1.30), "Post", True),
        ("Target", (0, -0.15, 0.86), (0, -0.15, 1.06), "Post", False),
    ],
}


def mk(neutral, **over):
    d = dict(neutral)
    d.update(over)
    return d


# =========================================================================== 动作表
RUSH_N = {
    "Hips": ((6, 0, 0), (0.0, -0.02, 0.0)), "Torso": (16, 0, 0), "Head": (-10, 0, 0),
    "Arm_L": (8, 0, 10), "Hand_L": (0, 0, 0), "Weapon_L": (12, 0, 0), "Arm_R": (6, 0, -10),
    "UpperLeg_L": (-8, 0, 4), "LowerLeg_L": (14, 0, 0), "Foot_L": (0, 0, 0),
    "UpperLeg_R": (4, 0, -4), "LowerLeg_R": (8, 0, 0), "Foot_R": (0, 0, 0),
}
SHIELD_N = {
    "Hips": ((2, 0, 0), (0.0, 0.0, 0.0)), "Torso": (4, 0, 0), "Head": (-2, 0, 0),
    "Arm_L": (4, 0, 8), "LowerArm_L": (-14, 0, 0), "Hand_L": (0, 0, 0), "Weapon_L": (6, 0, 0),
    "Arm_R": (4, 0, -8), "LowerArm_R": (-14, 0, 0), "Shield": (0, 0, 0),
    "UpperLeg_L": (-4, 0, 3), "LowerLeg_L": (8, 0, 0), "Foot_L": (0, 0, 0),
    "UpperLeg_R": (2, 0, -3), "LowerLeg_R": (6, 0, 0), "Foot_R": (0, 0, 0),
}
SHOOT_N = {
    "Hips": ((2, 0, 0), (0.0, 0.0, 0.0)), "Torso": (4, 0, 0), "Head": (-3, 0, 0),
    "Arm_R": (-18, 0, -6), "LowerArm_R": (-30, 0, 0), "Hand_R": (0, 0, 0), "Bow": (-10, 0, 0),
    "Arm_L": (4, 0, 6), "LowerArm_L": (-18, 0, 0),
    "UpperLeg_L": (-4, 0, 3), "LowerLeg_L": (8, 0, 0), "Foot_L": (0, 0, 0),
    "UpperLeg_R": (2, 0, -3), "LowerLeg_R": (6, 0, 0), "Foot_R": (0, 0, 0),
}
TURRET_N = {"Body": (0, 0, 0), "Core": (0, 0, 0), "Ring1": (0, 0, 0), "Ring2": (0, 0, 0),
            "Ring3": (0, 0, 0)}
BOSS_N = {"Body": ((0, 0, 0), (0.0, 0.0, 0.0)), "Core": ((0, 0, 0), (0.0, 0.0, 0.0)),
          "Ring1": (0, 0, 0), "Ring2": (0, 0, 0), "Ring3": (0, 0, 0), "Shards": (0, 0, 0)}
DUMMY_N = {"Post": (0, 0, 0), "Head": (0, 0, 0), "Target": (0, 0, 0)}

ANIMS = {
    # ================= 裂兵 =================
    "rusher": {
        "idle": ([
            (0.00, mk(RUSH_N)),
            (0.80, mk(RUSH_N, Hips=((8, 0, 0), (0.0, -0.05, 0.0)), Torso=(20, 0, 0),
                        Head=(-6, 0, 0), Arm_L=(2, 0, 12), Weapon_L=(16, 0, 0),
                        Arm_R=(2, 0, -12), LowerLeg_L=(18, 0, 0), LowerLeg_R=(12, 0, 0))),
            (1.60, mk(RUSH_N)),
        ], True, 0.80),
        "run": ([
            (0.00, mk(RUSH_N, Torso=(22, -6, 0), Head=(-14, 4, 0), Arm_L=(26, 0, 8),
                        Weapon_L=(18, 0, 0), Arm_R=(-18, 0, -8),
                        UpperLeg_L=(-30, 0, 4), LowerLeg_L=(16, 0, 0),
                        UpperLeg_R=(24, 0, -4), LowerLeg_R=(46, 0, 0))),
            (0.125, mk(RUSH_N, Hips=((7, 0, 0), (0.0, 0.03, 0.0)), Torso=(23, 0, 0),
                       Head=(-15, 0, 0), Arm_L=(6, 0, 8), Weapon_L=(10, 0, 0), Arm_R=(-4, 0, -8),
                       UpperLeg_L=(-8, 0, 4), LowerLeg_L=(34, 0, 0),
                       UpperLeg_R=(6, 0, -4), LowerLeg_R=(66, 0, 0))),
            (0.25, mk(RUSH_N, Torso=(22, 6, 0), Head=(-14, -4, 0), Arm_L=(-18, 0, 8),
                      Weapon_L=(10, 0, 0), Arm_R=(26, 0, -8),
                      UpperLeg_R=(-30, 0, -4), LowerLeg_R=(16, 0, 0),
                      UpperLeg_L=(24, 0, 4), LowerLeg_L=(46, 0, 0))),
            (0.375, mk(RUSH_N, Hips=((7, 0, 0), (0.0, 0.03, 0.0)), Torso=(23, 0, 0),
                       Head=(-15, 0, 0), Arm_L=(-4, 0, 8), Weapon_L=(6, 0, 0), Arm_R=(6, 0, -8),
                       UpperLeg_R=(-8, 0, -4), LowerLeg_R=(34, 0, 0),
                       UpperLeg_L=(6, 0, 4), LowerLeg_L=(66, 0, 0))),
            (0.50, mk(RUSH_N, Torso=(22, -6, 0), Head=(-14, 4, 0), Arm_L=(26, 0, 8),
                      Weapon_L=(18, 0, 0), Arm_R=(-18, 0, -8),
                      UpperLeg_L=(-30, 0, 4), LowerLeg_L=(16, 0, 0),
                      UpperLeg_R=(24, 0, -4), LowerLeg_R=(46, 0, 0))),
        ], True, 0.12),
        "windup": ([
            (0.00, mk(RUSH_N)),
            (0.25, mk(RUSH_N, Hips=((2, 0, 0), (0.0, -0.10, -0.06)), Torso=(10, -16, 0),
                        Head=(-6, 10, 0), Arm_L=(34, 0, 16), Weapon_L=(28, 0, 0),
                        Arm_R=(16, 0, -6), UpperLeg_L=(-18, 0, 4), LowerLeg_L=(30, 0, 0),
                        UpperLeg_R=(10, 0, -4), LowerLeg_R=(16, 0, 0))),
            (0.50, mk(RUSH_N, Hips=((0, 0, 0), (0.0, -0.14, -0.10)), Torso=(6, -24, 0),
                       Head=(-4, 14, 0), Arm_L=(44, 0, 18), Weapon_L=(34, 0, 0),
                       Arm_R=(20, 0, -4), UpperLeg_L=(-24, 0, 4), LowerLeg_L=(38, 0, 0),
                       UpperLeg_R=(14, 0, -4), LowerLeg_R=(18, 0, 0))),
        ], False, 0.50),
        "lunge": ([
            (0.00, mk(RUSH_N, Hips=((18, 0, 0), (0.0, -0.10, 0.16)), Torso=(26, 20, 0),
                        Head=(-16, -12, 0), Arm_L=(-52, 0, -6), Weapon_L=(-26, 0, 0),
                        Arm_R=(30, 0, -10), UpperLeg_L=(-38, 0, 4), LowerLeg_L=(18, 0, 0),
                        UpperLeg_R=(34, 0, -4), LowerLeg_R=(10, 0, 0))),
            (0.10, mk(RUSH_N, Hips=((22, 0, 0), (0.0, -0.08, 0.34)), Torso=(30, 26, 0),
                       Head=(-18, -16, 0), Arm_L=(-64, 0, -4), Weapon_L=(-30, 0, 0),
                       Arm_R=(36, 0, -8), UpperLeg_L=(-46, 0, 4), LowerLeg_L=(14, 0, 0),
                       UpperLeg_R=(42, 0, -4), LowerLeg_R=(8, 0, 0))),
            (0.20, mk(RUSH_N, Hips=((18, 0, 0), (0.0, -0.09, 0.30)), Torso=(26, 22, 0),
                       Head=(-15, -12, 0), Arm_L=(-56, 0, -4), Weapon_L=(-22, 0, 0),
                       Arm_R=(32, 0, -8), UpperLeg_L=(-42, 0, 4), LowerLeg_L=(16, 0, 0),
                       UpperLeg_R=(38, 0, -4), LowerLeg_R=(10, 0, 0))),
        ], False, 0.12),
        "recover": ([
            (0.00, mk(RUSH_N, Hips=((18, 0, 0), (0.0, -0.09, 0.30)), Torso=(26, 22, 0),
                        Head=(-15, -12, 0), Arm_L=(-56, 0, -4), Weapon_L=(-22, 0, 0),
                        Arm_R=(32, 0, -8), UpperLeg_L=(-42, 0, 4), LowerLeg_L=(16, 0, 0),
                        UpperLeg_R=(38, 0, -4), LowerLeg_R=(10, 0, 0))),
            (0.30, mk(RUSH_N, Hips=((10, 0, 0), (0.0, -0.05, 0.10)), Torso=(20, 8, 0),
                       Head=(-12, -4, 0), Arm_L=(10, 0, 8), Weapon_L=(6, 0, 0),
                       Arm_R=(14, 0, -8), UpperLeg_L=(-20, 0, 4), LowerLeg_L=(20, 0, 0),
                       UpperLeg_R=(16, 0, -4), LowerLeg_R=(14, 0, 0))),
            (0.55, mk(RUSH_N)),
        ], False, 0.30),
        "hit": ([
            (0.00, mk(RUSH_N)),
            (0.09, mk(RUSH_N, Hips=((0, 0, 0), (0.0, -0.05, -0.10)), Torso=(-16, 0, 6),
                        Head=(14, 0, -4), Arm_L=(-14, 0, 20), Weapon_L=(-8, 0, 0),
                        Arm_R=(-10, 0, -18), UpperLeg_L=(10, 0, 4), LowerLeg_L=(18, 0, 0),
                        UpperLeg_R=(-12, 0, -4), LowerLeg_R=(24, 0, 0))),
            (0.25, mk(RUSH_N)),
        ], False, 0.09),
        "dead": ([
            (0.00, mk(RUSH_N)),
            (0.25, mk(RUSH_N, Hips=((14, 0, 4), (0.0, -0.30, 0.0)), Torso=(20, 0, 4),
                        Head=(-12, 0, 0), Arm_L=(14, 0, 12), Weapon_L=(20, 0, 0),
                        Arm_R=(10, 0, -14), UpperLeg_L=(-34, 0, 6), LowerLeg_L=(84, 0, 0),
                        UpperLeg_R=(-26, 0, -6), LowerLeg_R=(76, 0, 0))),
            (0.45, mk(RUSH_N, Hips=((78, 0, 2), (0.0, -0.52, 0.08)), Torso=(24, 0, 0),
                        Head=(-8, 0, 0), Arm_L=(-60, 0, 16), Weapon_L=(-10, 0, 0),
                        Arm_R=(-66, 0, -16), UpperLeg_L=(-18, 0, 6), LowerLeg_L=(54, 0, 0),
                        UpperLeg_R=(-12, 0, -6), LowerLeg_R=(48, 0, 0))),
            (0.70, mk(RUSH_N, Hips=((88, 0, 2), (0.0, -0.60, 0.10)), Torso=(8, 0, 0),
                        Head=(-14, 0, 0), Arm_L=(-88, 0, 26), Weapon_L=(-4, 0, 0),
                        Arm_R=(-92, 0, -24), UpperLeg_L=(-6, 0, 5), LowerLeg_L=(14, 0, 0),
                        UpperLeg_R=(-4, 0, -5), LowerLeg_R=(10, 0, 0))),
        ], False, 0.50),
    },

    # ================= 铁盾卫 =================
    "shield": {
        "idle": ([
            (0.00, mk(SHIELD_N)),
            (1.00, mk(SHIELD_N, Hips=((3, 0, 0), (0.0, -0.02, 0.0)), Torso=(7, 0, 0),
                          Arm_L=(2, 0, 9), Arm_R=(2, 0, -9), Shield=(-3, 0, 0),
                          LowerLeg_L=(11, 0, 0), LowerLeg_R=(9, 0, 0))),
            (2.00, mk(SHIELD_N)),
        ], True, 1.00),
        "walk": ([
            (0.00, mk(SHIELD_N, Torso=(6, 0, 0), Shield=(-2, 0, 0),
                        UpperLeg_L=(-18, 0, 3), LowerLeg_L=(8, 0, 0),
                        UpperLeg_R=(16, 0, -3), LowerLeg_R=(26, 0, 0))),
            (0.175, mk(SHIELD_N, Hips=((3, 0, 0), (0.0, 0.03, 0.0)), Torso=(7, 0, 0),
                          Shield=(-3, 0, 0), UpperLeg_L=(-4, 0, 3), LowerLeg_L=(16, 0, 0),
                          UpperLeg_R=(2, 0, -3), LowerLeg_R=(10, 0, 0))),
            (0.35, mk(SHIELD_N, Torso=(6, 0, 0), Shield=(-2, 0, 0),
                       UpperLeg_R=(-18, 0, -3), LowerLeg_R=(8, 0, 0),
                       UpperLeg_L=(16, 0, 3), LowerLeg_L=(26, 0, 0))),
            (0.525, mk(SHIELD_N, Hips=((3, 0, 0), (0.0, 0.03, 0.0)), Torso=(7, 0, 0),
                          Shield=(-3, 0, 0), UpperLeg_R=(-4, 0, -3), LowerLeg_R=(16, 0, 0),
                          UpperLeg_L=(2, 0, 3), LowerLeg_L=(10, 0, 0))),
            (0.70, mk(SHIELD_N, Torso=(6, 0, 0), Shield=(-2, 0, 0),
                       UpperLeg_L=(-18, 0, 3), LowerLeg_L=(8, 0, 0),
                       UpperLeg_R=(16, 0, -3), LowerLeg_R=(26, 0, 0))),
        ], True, 0.18),
        "bash_windup": ([
            (0.00, mk(SHIELD_N)),
            (0.30, mk(SHIELD_N, Hips=((0, 0, 0), (0.0, -0.05, -0.04)), Torso=(0, -14, 0),
                          Head=(-4, 8, 0), Arm_L=(-40, 0, -4), LowerArm_L=(-30, 0, 0),
                          Weapon_L=(-40, 0, 0), Shield=(-10, 0, 0),
                          UpperLeg_L=(-12, 0, 3), LowerLeg_L=(22, 0, 0),
                          UpperLeg_R=(8, 0, -3))),
            (0.60, mk(SHIELD_N, Hips=((-2, 0, 0), (0.0, -0.08, -0.06)), Torso=(-4, -20, 0),
                          Head=(-2, 10, 0), Arm_L=(-56, 0, -6), LowerArm_L=(-36, 0, 0),
                          Weapon_L=(-58, 0, 0), Shield=(-16, 0, 0),
                          UpperLeg_L=(-16, 0, 3), LowerLeg_L=(28, 0, 0),
                          UpperLeg_R=(12, 0, -3))),
        ], False, 0.60),
        "bash": ([
            (0.00, mk(SHIELD_N, Hips=((-2, 0, 0), (0.0, -0.08, -0.06)), Torso=(-4, -20, 0),
                          Head=(-2, 10, 0), Arm_L=(-56, 0, -6), LowerArm_L=(-36, 0, 0),
                          Weapon_L=(-58, 0, 0), Shield=(-16, 0, 0),
                          UpperLeg_L=(-16, 0, 3), LowerLeg_L=(28, 0, 0),
                          UpperLeg_R=(12, 0, -3))),
            (0.10, mk(SHIELD_N, Hips=((6, 0, 0), (0.0, -0.06, 0.14)), Torso=(16, 16, 0),
                          Head=(-10, -10, 0), Arm_L=(20, 0, 10), LowerArm_L=(-10, 0, 0),
                          Weapon_L=(44, 0, 0), Shield=(14, 0, 0),
                          UpperLeg_L=(-26, 0, 3), LowerLeg_L=(22, 0, 0),
                          UpperLeg_R=(18, 0, -3))),
            (0.25, mk(SHIELD_N, Hips=((3, 0, 0), (0.0, -0.03, 0.04)), Torso=(8, 6, 0),
                          Head=(-5, -4, 0), Arm_L=(8, 0, 8), Weapon_L=(16, 0, 0),
                          Shield=(6, 0, 0), UpperLeg_L=(-12, 0, 3), LowerLeg_L=(14, 0, 0),
                          UpperLeg_R=(8, 0, -3))),
        ], False, 0.10),
        "hit": ([
            (0.00, mk(SHIELD_N)),
            (0.08, mk(SHIELD_N, Hips=((0, 0, 0), (0.0, -0.04, -0.08)), Torso=(-12, 0, 4),
                          Head=(8, 0, -3), Arm_L=(-14, 0, 14), Arm_R=(-8, 0, -14),
                          Shield=(-8, 0, 0), UpperLeg_L=(10, 0, 3), LowerLeg_L=(18, 0, 0),
                          UpperLeg_R=(-10, 0, -3), LowerLeg_R=(22, 0, 0))),
            (0.20, mk(SHIELD_N)),
        ], False, 0.08),
        "guard_break": ([
            (0.00, mk(SHIELD_N, Hips=((-4, 0, 0), (0.0, -0.10, -0.08)), Torso=(-20, 0, 10),
                          Head=(12, 0, -6), Arm_L=(-30, 0, 26), LowerArm_L=(-50, 0, 0),
                          Weapon_L=(30, 0, 0), Shield=(-34, 0, 24),
                          UpperLeg_L=(-18, 0, 4), LowerLeg_L=(30, 0, 0),
                          UpperLeg_R=(14, 0, -4), LowerLeg_R=(18, 0, 0))),
            (0.40, mk(SHIELD_N, Hips=((-2, 0, 0), (0.0, -0.07, -0.05)), Torso=(-14, 0, 7),
                          Head=(8, 0, -4), Arm_L=(-18, 0, 18), LowerArm_L=(-40, 0, 0),
                          Weapon_L=(18, 0, 0), Shield=(-26, 0, 18),
                          UpperLeg_L=(-12, 0, 4), LowerLeg_L=(22, 0, 0),
                          UpperLeg_R=(10, 0, -4), LowerLeg_R=(14, 0, 0))),
            (0.80, mk(SHIELD_N)),
        ], False, 0.05),
        "dead": ([
            (0.00, mk(SHIELD_N)),
            (0.30, mk(SHIELD_N, Hips=((14, 0, 4), (0.0, -0.34, 0.0)), Torso=(18, 0, 4),
                          Head=(-10, 0, 0), Arm_L=(10, 0, 14), Weapon_L=(20, 0, 0),
                          Shield=(-10, 0, 8), UpperLeg_L=(-36, 0, 6), LowerLeg_L=(84, 0, 0),
                          UpperLeg_R=(-28, 0, -6), LowerLeg_R=(78, 0, 0))),
            (0.60, mk(SHIELD_N, Hips=((76, 0, 2), (0.0, -0.56, 0.08)), Torso=(22, 0, 0),
                          Head=(-6, 0, 0), Arm_L=(-56, 0, 18), Weapon_L=(-8, 0, 0),
                          Shield=(-40, 0, 12), UpperLeg_L=(-18, 0, 6), LowerLeg_L=(52, 0, 0),
                          UpperLeg_R=(-12, 0, -6), LowerLeg_R=(46, 0, 0))),
            (1.00, mk(SHIELD_N, Hips=((88, 0, 2), (0.0, -0.62, 0.10)), Torso=(8, 0, 0),
                          Head=(-12, 0, 0), Arm_L=(-86, 0, 26), Shield=(-56, 0, 14),
                          Arm_R=(-88, 0, -22), UpperLeg_L=(-6, 0, 5), LowerLeg_L=(14, 0, 0),
                          UpperLeg_R=(-4, 0, -5), LowerLeg_R=(10, 0, 0))),
        ], False, 0.60),
    },

    # ================= 影弓手 =================
    "shooter": {
        "idle": ([
            (0.00, mk(SHOOT_N)),
            (0.90, mk(SHOOT_N, Hips=((3, 0, 0), (0.0, -0.015, 0.0)), Torso=(6, 0, 1),
                          Head=(-4, 0, -1), Arm_R=(-22, 0, -7), Bow=(-12, 0, 0),
                          Arm_L=(2, 0, 7), LowerLeg_L=(10, 0, 0), LowerLeg_R=(8, 0, 0))),
            (1.80, mk(SHOOT_N)),
        ], True, 0.90),
        "run": ([
            (0.00, mk(SHOOT_N, Torso=(10, -5, 0), Head=(-12, 3, 0), Arm_R=(-30, 0, -8),
                        Bow=(-18, 0, 0), Arm_L=(18, 0, 6),
                        UpperLeg_L=(-26, 0, 3), LowerLeg_L=(14, 0, 0),
                        UpperLeg_R=(22, 0, -3), LowerLeg_R=(42, 0, 0))),
            (0.25, mk(SHOOT_N, Hips=((3, 0, 0), (0.0, 0.025, 0.0)), Torso=(11, 5, 0),
                       Head=(-12, -3, 0), Arm_R=(6, 0, -8), Bow=(-10, 0, 0), Arm_L=(-16, 0, 6),
                       UpperLeg_R=(-26, 0, -3), LowerLeg_R=(14, 0, 0),
                       UpperLeg_L=(22, 0, 3), LowerLeg_L=(42, 0, 0))),
            (0.50, mk(SHOOT_N, Torso=(10, -5, 0), Head=(-12, 3, 0), Arm_R=(-30, 0, -8),
                       Bow=(-18, 0, 0), Arm_L=(18, 0, 6),
                       UpperLeg_L=(-26, 0, 3), LowerLeg_L=(14, 0, 0),
                       UpperLeg_R=(22, 0, -3), LowerLeg_R=(42, 0, 0))),
        ], True, 0.10),
        "aim": ([
            (0.00, mk(SHOOT_N)),
            (0.22, mk(SHOOT_N, Hips=((2, 0, 0), (0.0, -0.03, 0.0)), Torso=(2, -14, 0),
                          Head=(-2, 12, 0), Arm_R=(-70, 0, -10), LowerArm_R=(-18, 0, 0),
                          Bow=(-30, 0, 0), Arm_L=(16, 0, -20), LowerArm_L=(-40, 0, 0),
                          UpperLeg_L=(-8, 0, 3), LowerLeg_L=(12, 0, 0))),
            (0.45, mk(SHOOT_N, Hips=((1, 0, 0), (0.0, -0.04, 0.0)), Torso=(0, -22, 0),
                          Head=(0, 18, 0), Arm_R=(-86, 0, -8), LowerArm_R=(-12, 0, 0),
                          Bow=(-42, 0, 0), Arm_L=(26, 0, -34), LowerArm_L=(-64, 0, 0),
                          UpperLeg_L=(-10, 0, 3), LowerLeg_L=(14, 0, 0))),
        ], False, 0.42),
        "shoot": ([
            (0.00, mk(SHOOT_N, Hips=((1, 0, 0), (0.0, -0.04, 0.0)), Torso=(0, -22, 0),
                          Head=(0, 18, 0), Arm_R=(-86, 0, -8), LowerArm_R=(-12, 0, 0),
                          Bow=(-42, 0, 0), Arm_L=(26, 0, -34), LowerArm_L=(-64, 0, 0))),
            (0.05, mk(SHOOT_N, Hips=((-1, 0, 0), (0.0, -0.01, -0.05)), Torso=(-4, 6, 0),
                          Head=(4, -4, 0), Arm_R=(-70, 0, -14), Bow=(-14, 0, 0),
                          Arm_L=(6, 0, 18), LowerArm_L=(-20, 0, 0))),
            (0.15, mk(SHOOT_N)),
        ], False, 0.05),
        "hit": ([
            (0.00, mk(SHOOT_N)),
            (0.08, mk(SHOOT_N, Hips=((0, 0, 0), (0.0, -0.04, -0.09)), Torso=(-16, 0, 5),
                          Head=(12, 0, -4), Arm_R=(-30, 0, -18), Bow=(-20, 0, 0),
                          Arm_L=(-12, 0, 20), UpperLeg_L=(10, 0, 3), LowerLeg_L=(16, 0, 0),
                          UpperLeg_R=(-10, 0, -3), LowerLeg_R=(22, 0, 0))),
            (0.25, mk(SHOOT_N)),
        ], False, 0.08),
        "dead": ([
            (0.00, mk(SHOOT_N)),
            (0.25, mk(SHOOT_N, Hips=((14, 0, 4), (0.0, -0.30, 0.0)), Torso=(18, 0, 4),
                          Head=(-10, 0, 0), Arm_R=(-10, 0, -14), Bow=(-20, 0, 0),
                          Arm_L=(10, 0, 14), UpperLeg_L=(-32, 0, 6), LowerLeg_L=(80, 0, 0),
                          UpperLeg_R=(-24, 0, -6), LowerLeg_R=(74, 0, 0))),
            (0.45, mk(SHOOT_N, Hips=((76, 0, 2), (0.0, -0.50, 0.06)), Torso=(22, 0, 0),
                          Head=(-6, 0, 0), Arm_R=(-58, 0, -16), Bow=(-30, 0, 0),
                          Arm_L=(-64, 0, 16), UpperLeg_L=(-16, 0, 6), LowerLeg_L=(50, 0, 0),
                          UpperLeg_R=(-10, 0, -6), LowerLeg_R=(44, 0, 0))),
            (0.70, mk(SHOOT_N, Hips=((88, 0, 2), (0.0, -0.58, 0.10)), Torso=(8, 0, 0),
                          Head=(-12, 0, 0), Arm_R=(-88, 0, -24), Bow=(-40, 0, 0),
                          Arm_L=(-90, 0, 24), UpperLeg_L=(-6, 0, 5), LowerLeg_L=(14, 0, 0),
                          UpperLeg_R=(-4, 0, -5), LowerLeg_R=(10, 0, 0))),
        ], False, 0.50),
    },

    # ================= 弹幕塔 =================
    "turret": {
        "idle": ([
            (0.00, mk(TURRET_N)),
            (0.60, mk(TURRET_N, Body=(0, 0, 1.5), Core=((0, 0, 0), (0.0, 0.04, 0.0)),
                       Ring1=(0, 30, 0), Ring2=(0, -20, 0), Ring3=(0, 40, 0))),
            (1.20, mk(TURRET_N, Body=(0, 0, -1.5), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                        Ring1=(0, 60, 0), Ring2=(0, -40, 0), Ring3=(0, 80, 0))),
            (1.80, mk(TURRET_N, Body=(0, 0, 1.5), Core=((0, 0, 0), (0.0, 0.04, 0.0)),
                        Ring1=(0, 90, 0), Ring2=(0, -60, 0), Ring3=(0, 120, 0))),
            (2.40, mk(TURRET_N, Body=(0, 0, 0), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                        Ring1=(0, 120, 0), Ring2=(0, -80, 0), Ring3=(0, 160, 0))),
        ], True, 0.60),
        "charge": ([
            (0.00, mk(TURRET_N)),
            (0.30, mk(TURRET_N, Body=(5, 0, 0), Core=((0, 0, 0), (0.0, -0.04, 0.0)),
                       Ring1=(0, 90, 0), Ring2=(0, -70, 0), Ring3=(0, 110, 0))),
            (0.60, mk(TURRET_N, Body=(8, 0, 0), Core=((0, 0, 0), (0.0, -0.08, 0.0)),
                       Ring1=(0, 190, 0), Ring2=(0, -150, 0), Ring3=(0, 230, 0))),
        ], False, 0.60),
        "fire": ([
            (0.00, mk(TURRET_N, Body=(8, 0, 0), Core=((0, 0, 0), (0.0, -0.08, 0.0)),
                       Ring1=(0, 190, 0), Ring2=(0, -150, 0), Ring3=(0, 230, 0))),
            (0.08, mk(TURRET_N, Body=(-5, 0, 0), Core=((0, 0, 0), (0.0, 0.12, 0.0)),
                       Ring1=(0, 240, 0), Ring2=(0, -190, 0), Ring3=(0, 300, 0))),
            (0.30, mk(TURRET_N, Body=(0, 0, 0), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                       Ring1=(0, 280, 0), Ring2=(0, -220, 0), Ring3=(0, 340, 0))),
        ], False, 0.08),
        "break": ([
            (0.00, mk(TURRET_N)),
            (0.25, mk(TURRET_N, Body=(22, 0, 10), Core=((0, 0, 0), (0.0, -0.28, 0.0)),
                        Ring1=(34, 20, 0), Ring2=(-22, -30, 0), Ring3=(44, 40, 0))),
            (0.80, mk(TURRET_N, Body=(26, 0, 12), Core=((0, 0, 0), (0.0, -0.34, 0.0)),
                        Ring1=(40, 10, 0), Ring2=(-28, -14, 0), Ring3=(52, 20, 0))),
        ], False, 0.30),
    },

    # ================= Boss 镜渊 =================
    "boss": {
        "idle": ([
            (0.00, mk(BOSS_N)),
            (0.65, mk(BOSS_N, Body=((-3, 0, 0), (0.0, 0.07, 0.0)), Core=((0, 0, 0), (0.0, 0.03, 0.0)),
                        Ring1=(0, 22, 0), Ring2=(0, -16, 0), Ring3=(0, 24, 0), Shards=(0, -12, 0))),
            (1.30, mk(BOSS_N, Body=((2, 0, 0), (0.0, 0.0, 0.0)), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                        Ring1=(0, 45, 0), Ring2=(0, -34, 0), Ring3=(0, 50, 0), Shards=(0, -24, 0))),
            (1.95, mk(BOSS_N, Body=((-3, 0, 0), (0.0, 0.07, 0.0)), Core=((0, 0, 0), (0.0, 0.03, 0.0)),
                        Ring1=(0, 68, 0), Ring2=(0, -50, 0), Ring3=(0, 74, 0), Shards=(0, -36, 0))),
            (2.60, mk(BOSS_N, Body=((0, 0, 0), (0.0, 0.0, 0.0)), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                        Ring1=(0, 90, 0), Ring2=(0, -68, 0), Ring3=(0, 100, 0), Shards=(0, -48, 0))),
        ], True, 0.65),
        "dash_windup": ([
            (0.00, mk(BOSS_N)),
            (0.28, mk(BOSS_N, Body=((-10, 0, 0), (0.0, 0.10, -0.06)), Core=((0, 0, 0), (0.0, 0.05, 0.0)),
                          Ring1=(0, 30, 0), Ring2=(0, -24, 0), Ring3=(0, 34, 0), Shards=(0, -18, 0))),
            (0.55, mk(BOSS_N, Body=((-16, 0, 0), (0.0, 0.14, -0.10)), Core=((0, 0, 0), (0.0, 0.07, 0.0)),
                          Ring1=(0, 50, 0), Ring2=(0, -40, 0), Ring3=(0, 56, 0), Shards=(0, -30, 0))),
        ], False, 0.55),
        "dash_slash": ([
            (0.00, mk(BOSS_N, Body=((-16, 0, 0), (0.0, 0.14, -0.10)),
                          Ring1=(0, 50, 0), Ring2=(0, -40, 0), Ring3=(0, 56, 0), Shards=(0, -30, 0))),
            (0.12, mk(BOSS_N, Body=((28, 0, 0), (0.0, -0.08, 0.34)), Core=((0, 0, 0), (0.0, 0.06, 0.0)),
                          Ring1=(0, 210, 0), Ring2=(0, -170, 0), Ring3=(0, 250, 0), Shards=(0, -120, 0))),
            (0.24, mk(BOSS_N, Body=((18, 0, 0), (0.0, -0.05, 0.22)),
                          Ring1=(0, 280, 0), Ring2=(0, -230, 0), Ring3=(0, 330, 0), Shards=(0, -170, 0))),
            (0.36, mk(BOSS_N, Body=((0, 0, 0), (0.0, 0.0, 0.0)),
                          Ring1=(0, 320, 0), Ring2=(0, -260, 0), Ring3=(0, 380, 0), Shards=(0, -200, 0))),
        ], False, 0.12),
        "cast": ([
            (0.00, mk(BOSS_N)),
            (0.40, mk(BOSS_N, Body=((-8, 0, 0), (0.0, 0.16, 0.0)), Core=((0, 0, 0), (0.0, 0.10, 0.0)),
                          Ring1=(0, 140, 0), Ring2=(0, -110, 0), Ring3=(0, 180, 0), Shards=(0, -90, 0))),
            (0.90, mk(BOSS_N, Body=((-4, 0, 0), (0.0, 0.12, 0.0)), Core=((0, 0, 0), (0.0, 0.06, 0.0)),
                          Ring1=(0, 300, 0), Ring2=(0, -240, 0), Ring3=(0, 380, 0), Shards=(0, -180, 0))),
            (1.50, mk(BOSS_N, Body=((0, 0, 0), (0.0, 0.0, 0.0)), Core=((0, 0, 0), (0.0, 0.0, 0.0)),
                          Ring1=(0, 400, 0), Ring2=(0, -320, 0), Ring3=(0, 500, 0), Shards=(0, -240, 0))),
        ], False, 0.40),
        "teleport": ([
            (0.00, mk(BOSS_N)),
            (0.06, mk(BOSS_N, Body=((0, 180, 0), (0.0, 0.05, 0.0)),
                          Ring1=(0, 180, 0), Ring2=(0, -180, 0), Ring3=(0, 180, 0), Shards=(0, -180, 0))),
            (0.16, mk(BOSS_N, Body=((0, 360, 0), (0.0, 0.0, 0.0)),
                          Ring1=(0, 360, 0), Ring2=(0, -360, 0), Ring3=(0, 360, 0), Shards=(0, -360, 0))),
        ], False, 0.06),
        "hit": ([
            (0.00, mk(BOSS_N)),
            (0.08, mk(BOSS_N, Body=((-12, 0, 8), (0.0, 0.04, -0.05)), Core=((0, 0, 0), (0.0, 0.05, 0.0)),
                          Ring1=(6, 20, 0), Ring2=(-6, -16, 0), Ring3=(8, 22, 0), Shards=(0, -14, 0))),
            (0.18, mk(BOSS_N, Body=((6, 0, -4), (0.0, 0.0, 0.0)),
                          Ring1=(0, 34, 0), Ring2=(0, -26, 0), Ring3=(0, 38, 0), Shards=(0, -22, 0))),
            (0.30, mk(BOSS_N)),
        ], False, 0.08),
        "dead": ([
            (0.00, mk(BOSS_N)),
            (0.40, mk(BOSS_N, Body=((30, 0, 6), (0.0, -0.30, 0.0)), Core=((0, 0, 0), (0.0, -0.10, 0.0)),
                          Ring1=(30, 60, 0), Ring2=(40, -50, 0), Ring3=(-30, 70, 0), Shards=(0, -200, 0))),
            (0.90, mk(BOSS_N, Body=((70, 0, 10), (0.0, -0.85, 0.0)), Core=((0, 0, 0), (0.0, -0.20, 0.0)),
                          Ring1=(60, 120, 0), Ring2=(70, -100, 0), Ring3=(-60, 140, 0), Shards=(0, -320, 0))),
            (1.40, mk(BOSS_N, Body=((84, 0, 12), (0.0, -1.05, 0.0)), Core=((0, 0, 0), (0.0, -0.26, 0.0)),
                          Ring1=(80, 170, 0), Ring2=(84, -150, 0), Ring3=(-80, 200, 0), Shards=(0, -420, 0))),
            (2.00, mk(BOSS_N, Body=((86, 0, 12), (0.0, -1.08, 0.0)), Core=((0, 0, 0), (0.0, -0.28, 0.0)),
                          Ring1=(84, 200, 0), Ring2=(86, -180, 0), Ring3=(-84, 240, 0), Shards=(0, -480, 0))),
        ], False, 0.90),
    },

    # ================= 训练假人 =================
    "dummy": {
        "idle": ([
            (0.00, mk(DUMMY_N)),
            (0.30, mk(DUMMY_N, Post=(1.5, 0, 0), Head=(-1.0, 0, 0))),
            (0.60, mk(DUMMY_N, Post=(0, 0, 0), Head=(0, 0, 0))),
            (0.90, mk(DUMMY_N, Post=(-1.5, 0, 0), Head=(1.0, 0, 0))),
            (1.20, mk(DUMMY_N)),
        ], True, 0.30),
        "hit": ([
            (0.00, mk(DUMMY_N)),
            (0.06, mk(DUMMY_N, Post=(-9, 0, 3), Head=(-14, 0, 4), Target=(0, 0, 0))),
            (0.13, mk(DUMMY_N, Post=(7, 0, -2), Head=(10, 0, -3))),
            (0.19, mk(DUMMY_N, Post=(-4, 0, 1), Head=(-6, 0, 2))),
            (0.25, mk(DUMMY_N)),
        ], False, 0.06),
        "break": ([
            (0.00, mk(DUMMY_N)),
            (0.20, mk(DUMMY_N, Post=(22, 0, 8), Head=(24, 0, 6))),
            (0.42, mk(DUMMY_N, Post=(15, 0, 6), Head=(16, 0, 4))),
            (0.60, mk(DUMMY_N, Post=(18, 0, 7), Head=(18, 0, 5))),
        ], False, 0.22),
    },
}

SPECS = [
    ("rusher", mc.build_rusher, "chr_rusher.glb"),
    ("shield", mc.build_shield, "chr_shield.glb"),
    ("shooter", mc.build_shooter, "chr_shooter.glb"),
    ("turret", mc.build_turret, "chr_turret.glb"),
    ("boss", mc.build_boss, "chr_boss.glb"),
    ("dummy", mc.build_dummy, "chr_dummy.glb"),
]


# =========================================================================== 骨架 / 动作 / 导出
def build_armature(mesh, bone_defs):
    ad = bpy.data.armatures.new("Rig")
    arm = bpy.data.objects.new("Rig", ad)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = ad.edit_bones
    for name, head, tail, parent, conn in bone_defs:
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
            b.use_connect = conn
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.parent = arm
    mod = mesh.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def set_pose(arm, pose):
    for pb in arm.pose.bones:
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for bone, val in pose.items():
        pb = arm.pose.bones.get(bone)
        if pb is None:
            continue
        if isinstance(val[0], (tuple, list)):
            rot, loc = val
            pb.location = loc
        else:
            rot = val
        pb.rotation_euler = tuple(math.radians(a) for a in rot)


def make_action(arm, name, keys, loop):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    scn = bpy.context.scene
    for t, pose in keys:
        frame = int(round(t * FPS)) + 1
        scn.frame_set(frame)
        set_pose(arm, pose)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)
            pb.keyframe_insert(data_path="location", frame=frame)
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = 'AUTO_CLAMPED'
            kp.handle_right_type = 'AUTO_CLAMPED'
    act.frame_start = 1
    act.frame_end = int(round(keys[-1][0] * FPS)) + 1
    act.use_cyclic = loop
    return act


def build_one(name, builder, glb_name, only=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    parts, objname = builder()
    for obj, bone in parts:
        vg = obj.vertex_groups.new(name=bone)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    mesh = mc.join([o for o, _ in parts], objname)
    arm = build_armature(mesh, BONES[name])

    anims = ANIMS[name]
    for an, (keys, loop, _shot) in anims.items():
        make_action(arm, an, keys, loop)
    arm.animation_data.action = None
    for an in anims:
        tr = arm.animation_data.nla_tracks.new()
        tr.name = an
        tr.strips.new(an, 1, bpy.data.actions[an])
        tr.mute = True

    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out = os.path.join(OUT_DIR, glb_name)
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True,
                              export_apply=False, export_yup=True, export_animations=True,
                              export_animation_mode='ACTIONS', export_force_sampling=True,
                              export_frame_range=False)
    tris = sum(len(pl.vertices) - 2 for pl in mesh.data.polygons)
    print("[enemy] %-14s 三角=%4d 骨=%2d 动作=%d %5.0f KB" % (
        glb_name, tris, len(arm.pose.bones), len(anims), os.path.getsize(out) / 1024.0))

    # 代表帧渲染（供拼图）
    cam, cam_data, tgt = mc.setup_render()
    scn = bpy.context.scene
    scn.cycles.samples = 16
    scn.render.resolution_x, scn.render.resolution_y = 300, 360
    zs = [(mesh.matrix_world @ v.co).z for v in mesh.data.vertices]
    top = max(zs)
    xs = [(mesh.matrix_world @ v.co).x for v in mesh.data.vertices]
    span = max(abs(min(xs)), abs(max(xs))) * 2.0 + 0.4
    cam_data.type = 'PERSP'
    cam_data.lens = 45
    dist = max(top * 1.9, span * 1.7) + 1.2
    cam.location = (dist * 0.42, -dist * 0.9, top * 0.75)
    tgt.location = (0.0, 0.0, top * 0.55)
    for an, (_keys, _loop, shot) in anims.items():
        arm.animation_data.action = bpy.data.actions[an]
        scn.frame_set(int(round(shot * FPS)) + 1)
        scn.render.filepath = "/tmp/enemy_%s_%s.png" % (name, an)
        bpy.ops.render.render(write_still=True)
    arm.animation_data.action = None
    print("[enemy] %s 代表帧 %d 张" % (name, len(anims)))


def main():
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    for name, builder, glb in SPECS:
        if only and name != only:
            continue
        build_one(name, builder, glb)
    print("[enemy] 完成")


if __name__ == "__main__":
    main()
