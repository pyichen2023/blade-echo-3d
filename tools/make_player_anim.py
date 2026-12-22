"""Blender 无界面脚本：玩家骨架 + 8 个核心动作 → chr_player.glb（带骨骼动画）

运行：  blender --background --python tools/make_player_anim.py
探测：  blender --background --python tools/make_player_anim.py -- --probe   （打印各骨头局部轴效果）

产出：
  assets/models/chr_player.glb     带 Armature + 8 个 Action（idle/run/dash/atk1/atk4/parry/hit/death）
  docs/anim_player.png             关键姿势九宫格（验收用）
  tools/blend/player_rig.blend     工程文件

约定：
  · 骨架 17 根骨：Root / Hips / Spine / Chest / Neck / Head /
    UpperArm_L|R / LowerArm_L|R / Hand_L|R / Weapon_L / UpperLeg_L|R / LowerLeg_L|R / Foot_L|R
    （+X 是角色左侧，所以刀在 _L 手上）
  · 刚性蒙皮：每个部件整块绑一根骨（权重组在导出前已写好，不走自动权重）
  · 每个动作一个 Action，名字即 Godot 里 AnimationPlayer 的动画名
  · 动作时长对齐 player3d.gd 的常量（ATTACKS / DASH_TIME / PARRY_TIME …），动画只做表现
"""
import bpy
import os
import sys
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_characters as mc        # noqa: E402  复用玩家建模代码（带 __main__ 守卫）

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT = os.path.join(ROOT, "assets/models/chr_player.glb")
DOCS = os.path.join(ROOT, "docs")
BLEND = os.path.join(ROOT, "tools/blend/player_rig.blend")
FPS = 30

# --------------------------------------------------------------------------- 骨架定义
# name: (head, tail, parent, connected)
BONES = [
    ("Root",        (0.00, 0.00, 0.00), (0.00, 0.00, 0.12), None,        False),
    ("Hips",        (0.00, 0.00, 0.98), (0.00, 0.00, 1.14), "Root",      False),
    ("Spine",       (0.00, 0.00, 1.14), (0.00, 0.00, 1.34), "Hips",      True),
    ("Chest",       (0.00, 0.00, 1.34), (0.00, 0.00, 1.52), "Spine",     True),
    ("Neck",        (0.00, 0.00, 1.52), (0.00, 0.00, 1.62), "Chest",     True),
    ("Head",        (0.00, 0.00, 1.62), (0.00, 0.00, 1.88), "Neck",      True),
    ("UpperArm_L",  (0.33, 0.00, 1.48), (0.42, -0.06, 1.14), "Chest",    False),
    ("LowerArm_L",  (0.42, -0.06, 1.14), (0.40, -0.22, 0.84), "UpperArm_L", True),
    ("Hand_L",      (0.40, -0.22, 0.84), (0.40, -0.34, 0.78), "LowerArm_L", True),
    ("Weapon_L",    (0.40, -0.30, 0.82), (0.40, -0.95, 0.73), "Hand_L",  False),
    ("UpperArm_R",  (-0.33, 0.00, 1.48), (-0.42, -0.06, 1.14), "Chest",   False),
    ("LowerArm_R",  (-0.42, -0.06, 1.14), (-0.40, -0.22, 0.84), "UpperArm_R", True),
    ("Hand_R",      (-0.40, -0.22, 0.84), (-0.40, -0.34, 0.78), "LowerArm_R", True),
    ("Weapon_R",    (-0.40, -0.30, 0.82), (-0.40, -0.95, 0.73), "Hand_R", False),
    ("UpperLeg_L",  (0.14, 0.00, 0.94), (0.14, 0.00, 0.54), "Hips",      False),
    ("LowerLeg_L",  (0.14, 0.00, 0.54), (0.15, 0.00, 0.10), "UpperLeg_L", True),
    ("Foot_L",      (0.15, 0.00, 0.10), (0.15, -0.22, 0.02), "LowerLeg_L", True),
    ("UpperLeg_R",  (-0.14, 0.00, 0.94), (-0.14, 0.00, 0.54), "Hips",    False),
    ("LowerLeg_R",  (-0.14, 0.00, 0.54), (-0.15, 0.00, 0.10), "UpperLeg_R", True),
    ("Foot_R",      (-0.15, 0.00, 0.10), (-0.15, -0.22, 0.02), "LowerLeg_R", True),
]


def build_mesh_with_groups():
    """建玩家网格；先把每个部件整块绑到对应骨的顶点组，再合并"""
    parts, objname = mc.build_player()
    for obj, bone in parts:
        vg = obj.vertex_groups.new(name=bone)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    mesh = mc.join([o for o, _ in parts], objname)
    return mesh


def build_armature(mesh):
    arm_data = bpy.data.armatures.new("Rig")
    arm = bpy.data.objects.new("Rig", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones
    for name, head, tail, parent, conn in BONES:
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
            b.use_connect = conn
    bpy.ops.object.mode_set(mode='OBJECT')
    # 蒙皮：Armature 修改器 + 父级
    mesh.parent = arm
    mod = mesh.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


# --------------------------------------------------------------------------- 探测模式
def probe(arm):
    """打印每根骨在局部 X/Y/Z 轴 +20° 时，骨尾在世界空间的位移方向"""
    import mathutils
    scene = bpy.context.scene
    print("=" * 74)
    for axis, label in ((0, "X"), (1, "Y"), (2, "Z")):
        print("--- 局部 %s 轴 +20° ---" % label)
        for pb in arm.pose.bones:
            for q in arm.pose.bones:
                q.rotation_euler = (0.0, 0.0, 0.0)
            e = [0.0, 0.0, 0.0]
            e[axis] = math.radians(20.0)
            pb.rotation_euler = e
            bpy.context.view_layer.update()
            d = pb.tail - pb.bone.tail_local
            if d.length > 0.01:
                print("  %-12s 尾位移 (%+.3f, %+.3f, %+.3f)  [Godot: x=%+.3f y=%+.3f z=%+.3f]" % (
                    pb.name, d.x, d.y, d.z, d.x, d.z, -d.y))
        for q in arm.pose.bones:
            q.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
    print("=" * 74)
    print("说明：Godot 里 X=Blender X，Y=Blender Z（上），Z=-Blender Y（前）")


# --------------------------------------------------------------------------- 动作关键帧
def set_pose(arm, pose):
    """pose: {bone: (rx,ry,rz [度])} 或 {bone: ((rx,ry,rz),(lx,ly,lz))}"""
    for pb in arm.pose.bones:
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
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


def make_action(arm, name, keys, loop=False):
    """keys: [(time_sec, pose_dict)]；逐帧打关键帧到所有受影响骨头"""
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    for t, pose in keys:
        frame = int(round(t * FPS)) + 1
        scene.frame_set(frame)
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



# 中立站姿（所有动作的基准，未列出的骨头用这里的值）
NEUTRAL = {
    "Hips": ((0, 0, 0), (0.0, 0.0, 0.0)),
    "Spine": (1, 0, 0), "Chest": (2, 0, 1), "Neck": (-1, 0, 0), "Head": (-2, 0, -1),
    "UpperArm_L": (-2, 0, 2), "LowerArm_L": (-8, 0, 0), "Weapon_L": (-2, 0, 0),
    "UpperArm_R": (2, 0, -2), "LowerArm_R": (-10, 0, 0),
    "UpperLeg_L": (0, 0, 1), "LowerLeg_L": (0, 0, 0), "Foot_L": (0, 0, 0),
    "UpperLeg_R": (0, 0, -1), "LowerLeg_R": (0, 0, 0), "Foot_R": (0, 0, 0),
}


def mk(**over):
    """基于 NEUTRAL 的姿势字典；值可写 (rx,ry,rz) 或 ((rx,ry,rz),(lx,ly,lz))"""
    d = dict(NEUTRAL)
    d.update(over)
    return d

# 坐标直觉（probe 实测，Blender 坐标；角色面朝 -Y，+X 是角色左侧）：
#   直立骨头（Hips/Spine/Chest/Neck/Head）：
#     rx>0 = 前倾俯身   ry>0 = 向左扭（朝 +X）   rz>0 = 向右侧倾（倒向 -X）
#     Hips 的 location 分量：(x=左右, y=上下, z=前后；z>0 向前)
#   四肢（自然下垂）：
#     上臂/大腿 rx>0 = 向后摆，rx<0 = 向前摆；
#     前臂 rx<0 = 屈肘（手往前提）；小腿 rx>0 = 屈膝（正常向后弯）
#     Weapon rx>0 = 刀尖下压，rx<0 = 刀尖上抬
ANIMATIONS = {
    # ---------- 待机（2.0s 循环）：呼吸 + 重心微沉 + 披风微摆 ----------
    "idle": ([(
        0.00, {"Hips": ((0, 0, 0), (0.0, 0.0, 0.0)), "Spine": (1, 0, 0), "Chest": (2, 0, 1),
               "Neck": (-1, 0, 0), "Head": (-2, 0, -1), "UpperArm_L": (-2, 0, 2),
               "LowerArm_L": (-6, 0, 0), "Weapon_L": (-2, 0, 0), "UpperArm_R": (2, 0, -2),
               "LowerArm_R": (-8, 0, 0), "UpperLeg_L": (0, 0, 1), "UpperLeg_R": (0, 0, -1)}),
        (0.50, {"Hips": ((0, 0, 0), (0.0, -0.015, 0.0)), "Spine": (3, 0, 0), "Chest": (4, 0, 0),
               "Neck": (0, 0, 0), "Head": (0, 0, 0), "UpperArm_L": (-4, 0, 3),
               "LowerArm_L": (-9, 0, 0), "Weapon_L": (-4, 0, 0), "UpperArm_R": (4, 0, -3),
               "LowerArm_R": (-11, 0, 0), "UpperLeg_L": (-1, 0, 1), "UpperLeg_R": (-1, 0, -1)}),
        (1.00, {"Hips": ((0, 0, 0), (0.0, 0.008, 0.0)), "Spine": (1, 0, -1), "Chest": (1, 0, -1),
               "Neck": (-2, 0, 0), "Head": (-3, 0, 1), "UpperArm_L": (-1, 0, 1),
               "LowerArm_L": (-5, 0, 0), "Weapon_L": (-1, 0, 0), "UpperArm_R": (1, 0, -1),
               "LowerArm_R": (-7, 0, 0), "UpperLeg_L": (0, 0, 1), "UpperLeg_R": (0, 0, -1)}),
        (1.50, {"Hips": ((0, 0, 0), (0.0, -0.015, 0.0)), "Spine": (3, 0, 0), "Chest": (4, 0, 0),
               "Neck": (0, 0, 0), "Head": (0, 0, 0), "UpperArm_L": (-4, 0, 3),
               "LowerArm_L": (-9, 0, 0), "Weapon_L": (-4, 0, 0), "UpperArm_R": (4, 0, -3),
               "LowerArm_R": (-11, 0, 0), "UpperLeg_L": (-1, 0, 1), "UpperLeg_R": (-1, 0, -1)}),
        (2.00, {"Hips": ((0, 0, 0), (0.0, 0.0, 0.0)), "Spine": (1, 0, 0), "Chest": (2, 0, 1),
               "Neck": (-1, 0, 0), "Head": (-2, 0, -1), "UpperArm_L": (-2, 0, 2),
               "LowerArm_L": (-6, 0, 0), "Weapon_L": (-2, 0, 0), "UpperArm_R": (2, 0, -2),
               "LowerArm_R": (-8, 0, 0), "UpperLeg_L": (0, 0, 1), "UpperLeg_R": (0, 0, -1)}),
    ], True),

    # ---------- 奔跑（0.48s 循环，两步）----------
    "run": ([(
        0.00, {"Hips": ((4, 0, 0), (0.0, 0.0, 0.0)), "Spine": (10, -6, 0), "Chest": (4, -4, 0),
               "Head": (-12, 4, 0), "UpperLeg_L": (-34, 0, 2), "LowerLeg_L": (14, 0, 0),
               "Foot_L": (-8, 0, 0), "UpperLeg_R": (26, 0, -2), "LowerLeg_R": (52, 0, 0),
               "Foot_R": (14, 0, 0), "UpperArm_L": (34, 0, 4), "LowerArm_L": (-26, 0, 0),
               "Weapon_L": (16, 0, 0), "UpperArm_R": (-40, 0, -6), "LowerArm_R": (-46, 0, 0)}),
        (0.12, {"Hips": ((5, 0, 0), (0.0, 0.035, 0.0)), "Spine": (11, 0, 0), "Chest": (5, 0, 0),
                "Head": (-13, 0, 0), "UpperLeg_L": (-8, 0, 2), "LowerLeg_L": (34, 0, 0),
                "Foot_L": (0, 0, 0), "UpperLeg_R": (4, 0, -2), "LowerLeg_R": (76, 0, 0),
                "Foot_R": (18, 0, 0), "UpperArm_L": (4, 0, 4), "LowerArm_L": (-34, 0, 0),
                "Weapon_L": (4, 0, 0), "UpperArm_R": (-6, 0, -6), "LowerArm_R": (-52, 0, 0)}),
        (0.24, {"Hips": ((4, 0, 0), (0.0, 0.0, 0.0)), "Spine": (10, 6, 0), "Chest": (4, 4, 0),
                "Head": (-12, -4, 0), "UpperLeg_R": (-34, 0, -2), "LowerLeg_R": (14, 0, 0),
                "Foot_R": (-8, 0, 0), "UpperLeg_L": (26, 0, 2), "LowerLeg_L": (52, 0, 0),
                "Foot_L": (14, 0, 0), "UpperArm_R": (34, 0, -4), "LowerArm_R": (-26, 0, 0),
                "UpperArm_L": (-40, 0, 6), "LowerArm_L": (-46, 0, 0), "Weapon_L": (-10, 0, 0)}),
        (0.36, {"Hips": ((5, 0, 0), (0.0, 0.035, 0.0)), "Spine": (11, 0, 0), "Chest": (5, 0, 0),
                "Head": (-13, 0, 0), "UpperLeg_R": (-8, 0, -2), "LowerLeg_R": (34, 0, 0),
                "Foot_R": (0, 0, 0), "UpperLeg_L": (4, 0, 2), "LowerLeg_L": (76, 0, 0),
                "Foot_L": (18, 0, 0), "UpperArm_R": (4, 0, -4), "LowerArm_R": (-34, 0, 0),
                "UpperArm_L": (-6, 0, 6), "LowerArm_L": (-52, 0, 0), "Weapon_L": (0, 0, 0)}),
        (0.48, {"Hips": ((4, 0, 0), (0.0, 0.0, 0.0)), "Spine": (10, -6, 0), "Chest": (4, -4, 0),
                "Head": (-12, 4, 0), "UpperLeg_L": (-34, 0, 2), "LowerLeg_L": (14, 0, 0),
                "Foot_L": (-8, 0, 0), "UpperLeg_R": (26, 0, -2), "LowerLeg_R": (52, 0, 0),
                "Foot_R": (14, 0, 0), "UpperArm_L": (34, 0, 4), "LowerArm_L": (-26, 0, 0),
                "Weapon_L": (16, 0, 0), "UpperArm_R": (-40, 0, -6), "LowerArm_R": (-46, 0, 0)}),
    ], True),

    # ---------- 冲刺（0.16s）：压低重心前倾，后腿蹬直 ----------
    "dash": ([(
        0.00, {"Hips": ((18, 0, 0), (0.0, -0.14, 0.02)), "Spine": (20, 0, 0), "Chest": (10, 0, 0),
               "Head": (-26, 0, 0), "UpperLeg_L": (-46, 0, 3), "LowerLeg_L": (36, 0, 0),
               "Foot_L": (-12, 0, 0), "UpperLeg_R": (34, 0, -3), "LowerLeg_R": (18, 0, 0),
               "Foot_R": (22, 0, 0), "UpperArm_L": (52, 0, 6), "LowerArm_L": (-20, 0, 0),
               "Weapon_L": (30, 0, 0), "UpperArm_R": (46, 0, -8), "LowerArm_R": (-16, 0, 0)}),
        (0.08, {"Hips": ((22, 0, 0), (0.0, -0.18, 0.04)), "Spine": (24, 0, 0), "Chest": (12, 0, 0),
                "Head": (-30, 0, 0), "UpperLeg_L": (-54, 0, 3), "LowerLeg_L": (28, 0, 0),
                "Foot_L": (-14, 0, 0), "UpperLeg_R": (44, 0, -3), "LowerLeg_R": (10, 0, 0),
                "Foot_R": (26, 0, 0), "UpperArm_L": (62, 0, 8), "LowerArm_L": (-14, 0, 0),
                "Weapon_L": (36, 0, 0), "UpperArm_R": (56, 0, -10), "LowerArm_R": (-12, 0, 0)}),
        (0.16, {"Hips": ((8, 0, 0), (0.0, -0.05, 0.0)), "Spine": (9, 0, 0), "Chest": (4, 0, 0),
                "Head": (-11, 0, 0), "UpperLeg_L": (-16, 0, 2), "LowerLeg_L": (18, 0, 0),
                "UpperLeg_R": (12, 0, -2), "LowerLeg_R": (16, 0, 0), "UpperArm_L": (18, 0, 4),
                "LowerArm_L": (-16, 0, 0), "Weapon_L": (10, 0, 0), "UpperArm_R": (16, 0, -4),
                "LowerArm_R": (-14, 0, 0)}),
    ], False),

    # ---------- 轻击 1（0.27s：0.05 蓄势 / 0.07 斩击 / 0.15 收势）----------
    "atk1": ([(
        0.00, {"Hips": ((2, 6, 0), (0.0, -0.02, 0.0)), "Spine": (6, 22, 0), "Chest": (2, 14, 0),
               "Head": (-8, -14, 0), "UpperArm_L": (-58, 0, 26), "LowerArm_L": (-52, 0, 0),
               "Weapon_L": (-34, 0, 0), "UpperArm_R": (-16, 0, -14), "LowerArm_R": (-30, 0, 0),
               "UpperLeg_L": (-14, 0, 4), "LowerLeg_L": (12, 0, 0), "UpperLeg_R": (10, 0, -4)}),
        (0.05, {"Hips": ((2, 9, 0), (0.0, -0.03, 0.0)), "Spine": (7, 32, 0), "Chest": (2, 20, 0),
               "Head": (-9, -20, 0), "UpperArm_L": (-82, 0, 34), "LowerArm_L": (-58, 0, 0),
               "Weapon_L": (-52, 0, 0), "UpperArm_R": (-22, 0, -18), "LowerArm_R": (-34, 0, 0),
               "UpperLeg_L": (-18, 0, 4), "LowerLeg_L": (14, 0, 0), "UpperLeg_R": (12, 0, -4)}),
        (0.12, {"Hips": ((4, -8, 0), (0.0, -0.04, 0.03)), "Spine": (14, -24, 0), "Chest": (6, -18, 0),
                "Head": (-10, 14, 0), "UpperArm_L": (10, 0, -18), "LowerArm_L": (-22, 0, 0),
                "Weapon_L": (34, 0, 0), "UpperArm_R": (12, 0, -8), "LowerArm_R": (-26, 0, 0),
                "UpperLeg_L": (-22, 0, 4), "LowerLeg_L": (18, 0, 0), "UpperLeg_R": (16, 0, -4)}),
        (0.27, {"Hips": ((1, -2, 0), (0.0, -0.01, 0.0)), "Spine": (3, -6, 0), "Chest": (2, -4, 0),
                "Head": (-4, 4, 0), "UpperArm_L": (-2, 0, 2), "LowerArm_L": (-8, 0, 0),
                "Weapon_L": (2, 0, 0), "UpperArm_R": (2, 0, -2), "LowerArm_R": (-10, 0, 0),
                "UpperLeg_L": (-6, 0, 2), "LowerLeg_L": (6, 0, 0), "UpperLeg_R": (4, 0, -2)}),
    ], False),

    # ---------- 轻击 4（0.53s）：进步举刀过顶 → 下劈砸地 → 长收势 ----------
    "atk4": ([(
        0.00, {"Hips": ((2, 0, 0), (0.0, 0.0, 0.0)), "Spine": (4, 0, 0), "Chest": (2, 0, 0),
               "Head": (-4, 0, 0), "UpperArm_L": (-20, 0, 4), "LowerArm_L": (-30, 0, 0),
               "Weapon_L": (-10, 0, 0), "UpperArm_R": (6, 0, -4), "LowerArm_R": (-20, 0, 0)}),
        (0.11, {"Hips": ((-6, 0, 0), (0.0, 0.035, -0.02)), "Spine": (-14, 0, 0), "Chest": (-8, 0, 0),
                "Head": (10, 0, 0), "UpperArm_L": (-142, 0, 10), "LowerArm_L": (-34, 0, 0),
                "Weapon_L": (-42, 0, 0), "UpperArm_R": (-150, 0, -10), "LowerArm_R": (-34, 0, 0),
                "UpperLeg_L": (6, 0, 2), "LowerLeg_L": (10, 0, 0), "UpperLeg_R": (-4, 0, -2),
                "LowerLeg_R": (14, 0, 0)}),
        (0.21, {"Hips": ((14, 0, 0), (0.0, -0.11, 0.04)), "Spine": (28, 0, 0), "Chest": (14, 0, 0),
                "Head": (-16, 0, 0), "UpperArm_L": (18, 0, 8), "LowerArm_L": (-16, 0, 0),
                "Weapon_L": (22, 0, 0), "UpperArm_R": (14, 0, -8), "LowerArm_R": (-18, 0, 0),
                "UpperLeg_L": (-24, 0, 4), "LowerLeg_L": (40, 0, 0), "Foot_L": (-8, 0, 0),
                "UpperLeg_R": (-18, 0, -4), "LowerLeg_R": (34, 0, 0), "Foot_R": (-6, 0, 0)}),
        (0.36, {"Hips": ((10, 0, 0), (0.0, -0.07, 0.02)), "Spine": (20, 0, 0), "Chest": (10, 0, 0),
                "Head": (-12, 0, 0), "UpperArm_L": (12, 0, 8), "LowerArm_L": (-16, 0, 0),
                "Weapon_L": (14, 0, 0), "UpperArm_R": (10, 0, -8), "LowerArm_R": (-18, 0, 0),
                "UpperLeg_L": (-18, 0, 4), "LowerLeg_L": (30, 0, 0), "UpperLeg_R": (-14, 0, -4),
                "LowerLeg_R": (26, 0, 0)}),
        (0.53, {"Hips": ((2, 0, 0), (0.0, -0.01, 0.0)), "Spine": (4, 0, 0), "Chest": (2, 0, 0),
                "Head": (-4, 0, 0), "UpperArm_L": (-2, 0, 3), "LowerArm_L": (-10, 0, 0),
                "Weapon_L": (-2, 0, 0), "UpperArm_R": (2, 0, -3), "LowerArm_R": (-12, 0, 0),
                "UpperLeg_L": (-6, 0, 2), "LowerLeg_L": (8, 0, 0), "UpperLeg_R": (4, 0, -2)}),
    ], False),

    # ---------- 弹反（0.24s，判定窗口 0.16s）：刀竖身前，身体侧转 ----------
    "parry": ([(
        0.00, {"Hips": ((2, 10, 0), (0.0, -0.02, 0.0)), "Spine": (4, 26, 0), "Chest": (2, 16, 0),
               "Head": (-6, -18, 0), "UpperArm_L": (-92, 0, 30), "LowerArm_L": (-82, 0, 0),
               "Weapon_L": (-78, 0, 0), "UpperArm_R": (-26, 0, -16), "LowerArm_R": (-64, 0, 0),
               "UpperLeg_L": (-12, 0, 5), "LowerLeg_L": (14, 0, 0), "UpperLeg_R": (8, 0, -5),
               "LowerLeg_R": (10, 0, 0)}),
        (0.16, {"Hips": ((2, 11, 0), (0.0, -0.02, 0.0)), "Spine": (4, 28, 0), "Chest": (2, 17, 0),
                "Head": (-6, -19, 0), "UpperArm_L": (-94, 0, 31), "LowerArm_L": (-84, 0, 0),
                "Weapon_L": (-80, 0, 0), "UpperArm_R": (-27, 0, -16), "LowerArm_R": (-66, 0, 0),
                "UpperLeg_L": (-12, 0, 5), "LowerLeg_L": (14, 0, 0), "UpperLeg_R": (8, 0, -5),
                "LowerLeg_R": (10, 0, 0)}),
        (0.24, {"Hips": ((1, 3, 0), (0.0, -0.01, 0.0)), "Spine": (2, 8, 0), "Chest": (1, 5, 0),
                "Head": (-3, -5, 0), "UpperArm_L": (-30, 0, 10), "LowerArm_L": (-40, 0, 0),
                "Weapon_L": (-24, 0, 0), "UpperArm_R": (-8, 0, -6), "LowerArm_R": (-28, 0, 0),
                "UpperLeg_L": (-6, 0, 3), "UpperLeg_R": (4, 0, -3)}),
    ], False),

    # ---------- 受伤（0.30s）：后仰 + 后滑 + 护头 ----------
    "hit": ([(
        0.00, {"Hips": ((-6, 0, 0), (0.0, -0.02, -0.04)), "Spine": (-16, 0, 4), "Chest": (-10, 0, 3),
               "Head": (16, 0, -4), "UpperArm_L": (-34, 0, 18), "LowerArm_L": (-52, 0, 0),
               "Weapon_L": (-16, 0, 0), "UpperArm_R": (-14, 0, -20), "LowerArm_R": (-64, 0, 0),
               "UpperLeg_L": (10, 0, 3), "LowerLeg_L": (16, 0, 0), "UpperLeg_R": (-14, 0, -3),
               "LowerLeg_R": (24, 0, 0)}),
        (0.09, {"Hips": ((-9, 0, 0), (0.0, -0.05, -0.12)), "Spine": (-24, 0, 6), "Chest": (-14, 0, 4),
                "Head": (22, 0, -6), "UpperArm_L": (-40, 0, 22), "LowerArm_L": (-58, 0, 0),
                "Weapon_L": (-20, 0, 0), "UpperArm_R": (-18, 0, -24), "LowerArm_R": (-70, 0, 0),
                "UpperLeg_L": (16, 0, 3), "LowerLeg_L": (22, 0, 0), "UpperLeg_R": (-20, 0, -3),
                "LowerLeg_R": (30, 0, 0)}),
        (0.30, {"Hips": ((1, 0, 0), (0.0, -0.01, -0.02)), "Spine": (3, 0, 0), "Chest": (2, 0, 0),
                "Head": (-3, 0, 0), "UpperArm_L": (-4, 0, 3), "LowerArm_L": (-10, 0, 0),
                "Weapon_L": (-2, 0, 0), "UpperArm_R": (2, 0, -3), "LowerArm_R": (-12, 0, 0),
                "UpperLeg_L": (-4, 0, 2), "LowerLeg_L": (6, 0, 0), "UpperLeg_R": (2, 0, -2)}),
    ], False),

    # ---------- 死亡（1.20s）：跪 → 前扑 → 趴地 ----------
    "death": ([(
        0.00, {"Hips": ((0, 0, 0), (0.0, 0.0, 0.0)), "Spine": (2, 0, 0), "Chest": (1, 0, 0),
               "Head": (-2, 0, 0), "UpperArm_L": (-2, 0, 2), "LowerArm_L": (-8, 0, 0),
               "Weapon_L": (-2, 0, 0), "UpperArm_R": (2, 0, -2), "LowerArm_R": (-10, 0, 0)}),
        (0.26, {"Hips": ((14, 0, 6), (0.0, -0.34, 0.0)), "Spine": (18, 0, 4), "Chest": (8, 0, 0),
                "Head": (-16, 0, 0), "UpperArm_L": (10, 0, 10), "LowerArm_L": (-24, 0, 0),
                "Weapon_L": (18, 0, 0), "UpperArm_R": (8, 0, -12), "LowerArm_R": (-28, 0, 0),
                "UpperLeg_L": (-38, 0, 6), "LowerLeg_L": (86, 0, 0), "Foot_L": (16, 0, 0),
                "UpperLeg_R": (-28, 0, -6), "LowerLeg_R": (80, 0, 0), "Foot_R": (14, 0, 0)}),
        (0.56, {"Hips": ((52, 0, 4), (0.0, -0.52, 0.06)), "Spine": (26, 0, 0), "Chest": (12, 0, 0),
                "Head": (-10, 0, 0), "UpperArm_L": (-58, 0, 14), "LowerArm_L": (-32, 0, 0),
                "Weapon_L": (-10, 0, 0), "UpperArm_R": (-64, 0, -14), "LowerArm_R": (-36, 0, 0),
                "UpperLeg_L": (-24, 0, 6), "LowerLeg_L": (62, 0, 0),
                "UpperLeg_R": (-16, 0, -6), "LowerLeg_R": (56, 0, 0)}),
        (0.88, {"Hips": ((88, 0, 2), (0.0, -0.74, 0.10)), "Spine": (10, 0, 0), "Chest": (4, 0, 0),
                "Head": (-14, 0, 0), "UpperArm_L": (-86, 0, 24), "LowerArm_L": (-22, 0, 0),
                "Weapon_L": (-6, 0, 0), "UpperArm_R": (-92, 0, -22), "LowerArm_R": (-24, 0, 0),
                "UpperLeg_L": (-8, 0, 5), "LowerLeg_L": (18, 0, 0),
                "UpperLeg_R": (-6, 0, -5), "LowerLeg_R": (14, 0, 0)}),
        (1.20, {"Hips": ((90, 0, 2), (0.0, -0.76, 0.10)), "Spine": (8, 0, 0), "Chest": (3, 0, 0),
                "Head": (-16, 0, 0), "UpperArm_L": (-90, 0, 26), "LowerArm_L": (-18, 0, 0),
                "Weapon_L": (-4, 0, 0), "UpperArm_R": (-94, 0, -24), "LowerArm_R": (-20, 0, 0),
                "UpperLeg_L": (-6, 0, 5), "LowerLeg_L": (14, 0, 0),
                "UpperLeg_R": (-4, 0, -5), "LowerLeg_R": (10, 0, 0)}),
    ], False),

    # ---------- 轻击 2（0.27s）：反向横扫（右 → 左）----------
    "atk2": ([
        (0.00, mk(Hips=((2, -6, 0), (0.0, -0.02, 0.0)), Spine=(5, -20, 0), Chest=(2, -14, 0),
                   Head=(-7, 12, 0), UpperArm_L=(-30, 0, -22), LowerArm_L=(-44, 0, 0),
                   Weapon_L=(10, 0, 0), UpperArm_R=(-8, 0, -18), LowerArm_R=(-26, 0, 0),
                   UpperLeg_L=(-10, 0, 4), UpperLeg_R=(8, 0, -4))),
        (0.05, mk(Hips=((2, -9, 0), (0.0, -0.03, 0.0)), Spine=(6, -30, 0), Chest=(2, -19, 0),
                   Head=(-8, 18, 0), UpperArm_L=(-46, 0, -30), LowerArm_L=(-50, 0, 0),
                   Weapon_L=(24, 0, 0), UpperArm_R=(-12, 0, -22), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-14, 0, 4), UpperLeg_R=(10, 0, -4))),
        (0.12, mk(Hips=((4, 8, 0), (0.0, -0.04, 0.03)), Spine=(12, 26, 0), Chest=(5, 18, 0),
                   Head=(-9, -14, 0), UpperArm_L=(6, 0, 30), LowerArm_L=(-26, 0, 0),
                   Weapon_L=(-20, 0, 0), UpperArm_R=(8, 0, -6), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-20, 0, 4), LowerLeg_L=(16, 0, 0), UpperLeg_R=(14, 0, -4))),
        (0.27, mk(Hips=((1, 2, 0), (0.0, -0.01, 0.0)), Spine=(3, 6, 0), Chest=(2, 4, 0),
                   Head=(-4, -4, 0), UpperArm_L=(-2, 0, 6), LowerArm_L=(-10, 0, 0),
                   Weapon_L=(0, 0, 0), UpperArm_R=(2, 0, -3), LowerArm_R=(-12, 0, 0),
                   UpperLeg_L=(-6, 0, 2), LowerLeg_L=(6, 0, 0), UpperLeg_R=(4, 0, -2))),
    ], False),

    # ---------- 轻击 3（0.34s）：进步回旋斩 ----------
    "atk3": ([
        (0.00, mk(Hips=((3, -12, 0), (0.0, -0.03, 0.0)), Spine=(8, -34, 0), Chest=(4, -20, 0),
                   Head=(-9, 22, 0), UpperArm_L=(-70, 0, -30), LowerArm_L=(-46, 0, 0),
                   Weapon_L=(-10, 0, 0), UpperArm_R=(-14, 0, -20), LowerArm_R=(-28, 0, 0),
                   UpperLeg_L=(-16, 0, 4), UpperLeg_R=(12, 0, -4))),
        (0.07, mk(Hips=((3, -16, 0), (0.0, -0.04, 0.0)), Spine=(9, -44, 0), Chest=(4, -24, 0),
                   Head=(-10, 26, 0), UpperArm_L=(-96, 0, -36), LowerArm_L=(-52, 0, 0),
                   Weapon_L=(-30, 0, 0), UpperArm_R=(-18, 0, -24), LowerArm_R=(-32, 0, 0),
                   UpperLeg_L=(-20, 0, 4), UpperLeg_R=(16, 0, -4))),
        (0.15, mk(Hips=((6, 22, 0), (0.0, -0.06, 0.06)), Spine=(14, 40, 0), Chest=(7, 26, 0),
                   Head=(-10, -20, 0), UpperArm_L=(0, 0, 34), LowerArm_L=(-20, 0, 0),
                   Weapon_L=(26, 0, 0), UpperArm_R=(14, 0, -10), LowerArm_R=(-22, 0, 0),
                   UpperLeg_L=(-26, 0, 5), LowerLeg_L=(20, 0, 0), UpperLeg_R=(18, 0, -5))),
        (0.34, mk(Hips=((1, 4, 0), (0.0, -0.01, 0.0)), Spine=(3, 8, 0), Chest=(2, 5, 0),
                   Head=(-4, -5, 0), UpperArm_L=(-2, 0, 8), LowerArm_L=(-12, 0, 0),
                   UpperLeg_L=(-8, 0, 2), LowerLeg_L=(8, 0, 0), UpperLeg_R=(6, 0, -2))),
    ], False),

    # ---------- 蓄力待机（0.45s，播完停在最后帧）----------
    "heavy_charge": ([
        (0.00, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.0)), Spine=(4, 4, 0), Chest=(2, 3, 0),
                   Head=(-5, -3, 0), UpperArm_L=(-14, 0, 10), LowerArm_L=(-26, 0, 0),
                   Weapon_L=(-8, 0, 0), UpperArm_R=(4, 0, -6), LowerArm_R=(-16, 0, 0),
                   UpperLeg_L=(-6, 0, 3), UpperLeg_R=(4, 0, -3))),
        (0.22, mk(Hips=((6, 0, 0), (0.0, -0.06, 0.0)), Spine=(9, 12, 0), Chest=(5, 8, 0),
                   Head=(-8, -8, 0), UpperArm_L=(-38, 0, 18), LowerArm_L=(-38, 0, 0),
                   Weapon_L=(-18, 0, 0), UpperArm_R=(10, 0, -10), LowerArm_R=(-26, 0, 0),
                   UpperLeg_L=(-14, 0, 4), LowerLeg_L=(14, 0, 0), UpperLeg_R=(10, 0, -4),
                   LowerLeg_R=(10, 0, 0))),
        (0.34, mk(Hips=((7, 0, 0), (0.0, -0.09, 0.0)), Spine=(10, 17, 0), Chest=(6, 11, 0),
                   Head=(-9, -11, 0), UpperArm_L=(-48, 0, 21), LowerArm_L=(-44, 0, 0),
                   Weapon_L=(-24, 0, 0), UpperArm_R=(12, 0, -12), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-18, 0, 4), LowerLeg_L=(18, 0, 0), UpperLeg_R=(12, 0, -4),
                   LowerLeg_R=(12, 0, 0))),
        (0.45, mk(Hips=((8, 0, 0), (0.0, -0.10, 0.0)), Spine=(12, 21, 0), Chest=(7, 13, 0),
                   Head=(-10, -13, 0), UpperArm_L=(-56, 0, 24), LowerArm_L=(-48, 0, 0),
                   Weapon_L=(-30, 0, 0), UpperArm_R=(13, 0, -13), LowerArm_R=(-32, 0, 0),
                   UpperLeg_L=(-20, 0, 4), LowerLeg_L=(20, 0, 0), UpperLeg_R=(14, 0, -4),
                   LowerLeg_R=(14, 0, 0))),
    ], False),

    # ---------- 蓄力 → 上挑（0.30s）----------
    "heavy_up": ([
        (0.00, mk(Hips=((12, 0, 0), (0.0, -0.15, 0.0)), Spine=(18, 14, 0), Chest=(10, 8, 0),
                   Head=(-14, -8, 0), UpperArm_L=(18, 0, 12), LowerArm_L=(-30, 0, 0),
                   Weapon_L=(24, 0, 0), UpperArm_R=(14, 0, -8), LowerArm_R=(-22, 0, 0),
                   UpperLeg_L=(-30, 0, 4), LowerLeg_L=(34, 0, 0), UpperLeg_R=(18, 0, -4),
                   LowerLeg_R=(20, 0, 0))),
        (0.10, mk(Hips=((-2, 0, 0), (0.0, 0.07, 0.02)), Spine=(-10, 6, 0), Chest=(-6, 4, 0),
                   Head=(10, -4, 0), UpperArm_L=(-112, 0, 16), LowerArm_L=(-30, 0, 0),
                   Weapon_L=(-66, 0, 0), UpperArm_R=(-40, 0, -12), LowerArm_R=(-26, 0, 0),
                   UpperLeg_L=(-8, 0, 3), LowerLeg_L=(8, 0, 0), UpperLeg_R=(-4, 0, -3))),
        (0.18, mk(Hips=((-5, 0, 0), (0.0, 0.04, 0.0)), Spine=(-16, 2, 0), Chest=(-8, 2, 0),
                   Head=(12, -2, 0), UpperArm_L=(-132, 0, 14), LowerArm_L=(-26, 0, 0),
                   Weapon_L=(-74, 0, 0), UpperArm_R=(-52, 0, -10), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-4, 0, 3), UpperLeg_R=(-2, 0, -3))),
        (0.30, mk(Hips=((1, 0, 0), (0.0, -0.01, 0.0)), Spine=(2, 0, 0), Chest=(2, 0, 0),
                   Head=(-3, 0, 0), UpperArm_L=(-10, 0, 4), LowerArm_L=(-10, 0, 0),
                   Weapon_L=(-6, 0, 0), UpperArm_R=(2, 0, -3), LowerArm_R=(-12, 0, 0),
                   UpperLeg_L=(-4, 0, 2), UpperLeg_R=(2, 0, -2))),
    ], False),

    # ---------- 蓄力 → 下劈（0.32s）----------
    "heavy_down": ([
        (0.00, mk(Hips=((-6, 0, 0), (0.0, 0.02, -0.02)), Spine=(-12, 0, 0), Chest=(-7, 0, 0),
                   Head=(9, 0, 0), UpperArm_L=(-140, 0, 8), LowerArm_L=(-32, 0, 0),
                   Weapon_L=(-42, 0, 0), UpperArm_R=(-146, 0, -8), LowerArm_R=(-32, 0, 0),
                   UpperLeg_L=(4, 0, 2), UpperLeg_R=(-4, 0, -2))),
        (0.10, mk(Hips=((16, 0, 0), (0.0, -0.16, 0.04)), Spine=(30, 0, 0), Chest=(15, 0, 0),
                   Head=(-18, 0, 0), UpperArm_L=(24, 0, 8), LowerArm_L=(-14, 0, 0),
                   Weapon_L=(26, 0, 0), UpperArm_R=(18, 0, -8), LowerArm_R=(-16, 0, 0),
                   UpperLeg_L=(-30, 0, 4), LowerLeg_L=(46, 0, 0), UpperLeg_R=(-24, 0, -4),
                   LowerLeg_R=(42, 0, 0))),
        (0.22, mk(Hips=((13, 0, 0), (0.0, -0.13, 0.03)), Spine=(25, 0, 0), Chest=(13, 0, 0),
                   Head=(-15, 0, 0), UpperArm_L=(20, 0, 8), LowerArm_L=(-14, 0, 0),
                   Weapon_L=(22, 0, 0), UpperArm_R=(15, 0, -8), LowerArm_R=(-16, 0, 0),
                   UpperLeg_L=(-26, 0, 4), LowerLeg_L=(40, 0, 0), UpperLeg_R=(-20, 0, -4),
                   LowerLeg_R=(36, 0, 0))),
        (0.32, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.0)), Spine=(5, 0, 0), Chest=(2, 0, 0),
                   Head=(-4, 0, 0), UpperArm_L=(-2, 0, 3), LowerArm_L=(-10, 0, 0),
                   UpperArm_R=(2, 0, -3), LowerArm_R=(-12, 0, 0), UpperLeg_L=(-6, 0, 2),
                   LowerLeg_L=(8, 0, 0), UpperLeg_R=(4, 0, -2))),
    ], False),

    # ---------- 蓄力 → 突刺（0.30s）----------
    "heavy_thrust": ([
        (0.00, mk(Hips=((2, 8, 0), (0.0, -0.06, -0.08)), Spine=(4, 18, 0), Chest=(2, 12, 0),
                   Head=(-6, -12, 0), UpperArm_L=(26, 0, 16), LowerArm_L=(-76, 0, 0),
                   Weapon_L=(10, 0, 0), UpperArm_R=(-16, 0, -14), LowerArm_R=(-34, 0, 0),
                   UpperLeg_L=(-18, 0, 4), LowerLeg_L=(18, 0, 0), UpperLeg_R=(14, 0, -4))),
        (0.09, mk(Hips=((8, -8, 0), (0.0, -0.12, 0.30)), Spine=(20, -12, 0), Chest=(9, -8, 0),
                   Head=(-14, 8, 0), UpperArm_L=(-16, 0, -6), LowerArm_L=(-8, 0, 0),
                   Weapon_L=(-6, 0, 0), UpperArm_R=(20, 0, -12), LowerArm_R=(-20, 0, 0),
                   UpperLeg_L=(-46, 0, 5), LowerLeg_L=(26, 0, 0), Foot_L=(-10, 0, 0),
                   UpperLeg_R=(36, 0, -5), LowerLeg_R=(14, 0, 0), Foot_R=(20, 0, 0))),
        (0.20, mk(Hips=((7, -6, 0), (0.0, -0.11, 0.26)), Spine=(18, -10, 0), Chest=(8, -7, 0),
                   Head=(-13, 7, 0), UpperArm_L=(-12, 0, -6), LowerArm_L=(-10, 0, 0),
                   Weapon_L=(-4, 0, 0), UpperArm_R=(18, 0, -12), LowerArm_R=(-20, 0, 0),
                   UpperLeg_L=(-42, 0, 5), LowerLeg_L=(24, 0, 0), UpperLeg_R=(32, 0, -5),
                   LowerLeg_R=(14, 0, 0))),
        (0.30, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.04)), Spine=(5, 0, 0), Chest=(2, 0, 0),
                   Head=(-4, 0, 0), UpperArm_L=(-2, 0, 3), LowerArm_L=(-10, 0, 0),
                   UpperArm_R=(2, 0, -3), LowerArm_R=(-12, 0, 0), UpperLeg_L=(-8, 0, 2),
                   UpperLeg_R=(6, 0, -2))),
    ], False),

    # ---------- 蓄力 → 原地回旋斩（0.36s，Hips ry 转满 360°）----------
    "heavy_spin": ([
        (0.00, mk(Hips=((4, -20, 0), (0.0, -0.06, 0.0)), Spine=(8, -26, 0), Chest=(4, -16, 0),
                   Head=(-8, 18, 0), UpperArm_L=(-70, 0, 40), LowerArm_L=(-24, 0, 0),
                   Weapon_L=(-20, 0, 0), UpperArm_R=(-30, 0, -34), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-12, 0, 4), UpperLeg_R=(10, 0, -4))),
        (0.10, mk(Hips=((4, 130, 0), (0.0, -0.05, 0.0)), Spine=(8, 20, 0), Chest=(4, 14, 0),
                   Head=(-8, -10, 0), UpperArm_L=(-80, 0, 50), LowerArm_L=(-16, 0, 0),
                   Weapon_L=(-8, 0, 0), UpperArm_R=(-24, 0, -44), LowerArm_R=(-18, 0, 0),
                   UpperLeg_L=(-10, 0, 4), UpperLeg_R=(-6, 0, -4))),
        (0.20, mk(Hips=((4, 280, 0), (0.0, -0.05, 0.0)), Spine=(8, 16, 0), Chest=(4, 12, 0),
                   Head=(-8, -8, 0), UpperArm_L=(-80, 0, 50), LowerArm_L=(-16, 0, 0),
                   Weapon_L=(-8, 0, 0), UpperArm_R=(-24, 0, -44), LowerArm_R=(-18, 0, 0),
                   UpperLeg_L=(6, 0, 4), UpperLeg_R=(-8, 0, -4))),
        (0.30, mk(Hips=((3, 360, 0), (0.0, -0.07, 0.0)), Spine=(6, 6, 0), Chest=(3, 4, 0),
                   Head=(-6, -4, 0), UpperArm_L=(-40, 0, 26), LowerArm_L=(-20, 0, 0),
                   Weapon_L=(-4, 0, 0), UpperArm_R=(-8, 0, -16), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-8, 0, 4), UpperLeg_R=(6, 0, -4))),
        (0.36, mk(Hips=((1, 360, 0), (0.0, -0.02, 0.0)), Spine=(3, 0, 0), Chest=(2, 0, 0),
                   Head=(-4, 0, 0), UpperArm_L=(-6, 0, 8), LowerArm_L=(-12, 0, 0),
                   UpperArm_R=(2, 0, -4), LowerArm_R=(-14, 0, 0))),
    ], False),

    # ---------- 冲刺蓄力（0.60s 循环）：深弓步蹲伏，刀藏腰侧 ----------
    "dash_charge": ([
        (0.00, mk(Hips=((16, 4, 0), (0.0, -0.17, 0.02)), Spine=(22, 8, 0), Chest=(11, 6, 0),
                   Head=(-28, -6, 0), UpperArm_L=(46, 0, 10), LowerArm_L=(-52, 0, 0),
                   Weapon_L=(20, 0, 0), UpperArm_R=(40, 0, -12), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-52, 0, 4), LowerLeg_L=(34, 0, 0), Foot_L=(-10, 0, 0),
                   UpperLeg_R=(36, 0, -4), LowerLeg_R=(16, 0, 0), Foot_R=(20, 0, 0))),
        (0.30, mk(Hips=((18, 4, 0), (0.0, -0.21, 0.03)), Spine=(25, 9, 0), Chest=(12, 7, 0),
                   Head=(-31, -7, 0), UpperArm_L=(50, 0, 11), LowerArm_L=(-56, 0, 0),
                   Weapon_L=(24, 0, 0), UpperArm_R=(44, 0, -13), LowerArm_R=(-32, 0, 0),
                   UpperLeg_L=(-56, 0, 4), LowerLeg_L=(32, 0, 0), Foot_L=(-11, 0, 0),
                   UpperLeg_R=(40, 0, -4), LowerLeg_R=(14, 0, 0), Foot_R=(22, 0, 0))),
        (0.60, mk(Hips=((16, 4, 0), (0.0, -0.17, 0.02)), Spine=(22, 8, 0), Chest=(11, 6, 0),
                   Head=(-28, -6, 0), UpperArm_L=(46, 0, 10), LowerArm_L=(-52, 0, 0),
                   Weapon_L=(20, 0, 0), UpperArm_R=(40, 0, -12), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-52, 0, 4), LowerLeg_L=(34, 0, 0), Foot_L=(-10, 0, 0),
                   UpperLeg_R=(36, 0, -4), LowerLeg_R=(16, 0, 0), Foot_R=(20, 0, 0))),
    ], True),

    # ---------- 冲刺蓄力斩（0.28s）：突进 + 大斜斩 ----------
    "dash_slash": ([
        (0.00, mk(Hips=((16, 14, 0), (0.0, -0.14, 0.04)), Spine=(20, 22, 0), Chest=(10, 14, 0),
                   Head=(-22, -14, 0), UpperArm_L=(-30, 0, 22), LowerArm_L=(-44, 0, 0),
                   Weapon_L=(-50, 0, 0), UpperArm_R=(10, 0, -14), LowerArm_R=(-26, 0, 0),
                   UpperLeg_L=(-44, 0, 4), LowerLeg_L=(28, 0, 0), UpperLeg_R=(30, 0, -4))),
        (0.09, mk(Hips=((14, -12, 0), (0.0, -0.12, 0.12)), Spine=(26, -26, 0), Chest=(12, -18, 0),
                   Head=(-18, 14, 0), UpperArm_L=(16, 0, -16), LowerArm_L=(-12, 0, 0),
                   Weapon_L=(40, 0, 0), UpperArm_R=(16, 0, -10), LowerArm_R=(-22, 0, 0),
                   UpperLeg_L=(-40, 0, 4), LowerLeg_L=(22, 0, 0), UpperLeg_R=(38, 0, -4),
                   LowerLeg_R=(12, 0, 0))),
        (0.18, mk(Hips=((10, -6, 0), (0.0, -0.09, 0.08)), Spine=(18, -14, 0), Chest=(9, -10, 0),
                   Head=(-12, 8, 0), UpperArm_L=(10, 0, -10), LowerArm_L=(-16, 0, 0),
                   Weapon_L=(28, 0, 0), UpperArm_R=(10, 0, -8), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-28, 0, 4), LowerLeg_L=(20, 0, 0), UpperLeg_R=(24, 0, -4))),
        (0.28, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.0)), Spine=(5, -3, 0), Chest=(2, -2, 0),
                   Head=(-4, 2, 0), UpperArm_L=(-2, 0, 4), LowerArm_L=(-12, 0, 0),
                   UpperArm_R=(2, 0, -3), LowerArm_R=(-14, 0, 0), UpperLeg_L=(-8, 0, 2),
                   UpperLeg_R=(6, 0, -2))),
    ], False),

    # ---------- 弹幕蓄力（0.40s，播完停在最后帧）----------
    "shoot_charge": ([
        (0.00, mk(Hips=((1, 0, 0), (0.0, 0.0, 0.0)), Spine=(3, -4, 0), Chest=(2, -3, 0),
                   Head=(-4, 3, 0), UpperArm_R=(-30, 0, -14), LowerArm_R=(-20, 0, 0),
                   UpperArm_L=(6, 0, 6), LowerArm_L=(-14, 0, 0), Weapon_L=(-10, 0, 0))),
        (0.20, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.0)), Spine=(5, -12, 0), Chest=(3, -8, 0),
                   Head=(-5, 8, 0), UpperArm_R=(-62, 0, -18), LowerArm_R=(-22, 0, 0),
                   UpperArm_L=(10, 0, 8), LowerArm_L=(-18, 0, 0), Weapon_L=(-20, 0, 0),
                   UpperLeg_L=(-6, 0, 3), UpperLeg_R=(4, 0, -3))),
        (0.40, mk(Hips=((3, 0, 0), (0.0, -0.04, 0.0)), Spine=(6, -18, 0), Chest=(4, -12, 0),
                   Head=(-6, 12, 0), UpperArm_R=(-78, 0, -14), LowerArm_R=(-12, 0, 0),
                   UpperArm_L=(12, 0, 10), LowerArm_L=(-20, 0, 0), Weapon_L=(-26, 0, 0),
                   UpperLeg_L=(-10, 0, 3), LowerLeg_L=(8, 0, 0), UpperLeg_R=(6, 0, -3))),
    ], False),

    # ---------- 弹幕发射（0.18s）：推掌 + 后坐力 ----------
    "shoot": ([
        (0.00, mk(Hips=((3, 0, 0), (0.0, -0.03, 0.0)), Spine=(6, -18, 0), Chest=(4, -12, 0),
                   Head=(-6, 12, 0), UpperArm_R=(-84, 0, -10), LowerArm_R=(-8, 0, 0),
                   UpperArm_L=(12, 0, 10), LowerArm_L=(-20, 0, 0), Weapon_L=(-24, 0, 0))),
        (0.06, mk(Hips=((-2, 0, 0), (0.0, -0.01, -0.05)), Spine=(-8, -4, 0), Chest=(-4, -3, 0),
                   Head=(8, 3, 0), UpperArm_R=(-60, 0, -22), LowerArm_R=(-30, 0, 0),
                   UpperArm_L=(16, 0, 12), LowerArm_L=(-24, 0, 0), Weapon_L=(-8, 0, 0))),
        (0.18, mk()),
    ], False),

    # ---------- 处决（0.90s）：跨步贴近 → 收刀入鞘蓄势 → 交叉拔刀斩 → 甩血收刀 ----------
    "execute": ([
        (0.00, mk(Hips=((4, 6, 0), (0.0, -0.03, 0.12)), Spine=(8, 12, 0), Chest=(4, 8, 0),
                   Head=(-10, -8, 0), UpperArm_L=(-16, 0, 10), LowerArm_L=(-24, 0, 0),
                   Weapon_L=(-18, 0, 0), UpperArm_R=(-10, 0, -12), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-24, 0, 4), LowerLeg_L=(18, 0, 0), UpperLeg_R=(18, 0, -4))),
        (0.30, mk(Hips=((4, -8, 0), (0.0, -0.08, 0.10)), Spine=(6, -16, 0), Chest=(3, -10, 0),
                   Head=(-8, 10, 0), UpperArm_L=(18, 0, -26), LowerArm_L=(-64, 0, 0),
                   Weapon_L=(10, 0, 0), UpperArm_R=(-24, 0, -18), LowerArm_R=(-52, 0, 0),
                   UpperLeg_L=(-20, 0, 4), LowerLeg_L=(20, 0, 0), UpperLeg_R=(14, 0, -4))),
        (0.45, mk(Hips=((8, 22, 0), (0.0, -0.12, 0.18)), Spine=(14, 30, 0), Chest=(7, 20, 0),
                   Head=(-12, -18, 0), UpperArm_L=(-70, 0, 44), LowerArm_L=(-18, 0, 0),
                   Weapon_L=(-34, 0, 0), UpperArm_R=(16, 0, -16), LowerArm_R=(-26, 0, 0),
                   UpperLeg_L=(-34, 0, 5), LowerLeg_L=(24, 0, 0), UpperLeg_R=(26, 0, -5),
                   LowerLeg_R=(10, 0, 0))),
        (0.62, mk(Hips=((6, 14, 0), (0.0, -0.09, 0.14)), Spine=(11, 20, 0), Chest=(6, 14, 0),
                   Head=(-10, -12, 0), UpperArm_L=(-50, 0, 34), LowerArm_L=(-22, 0, 0),
                   Weapon_L=(-20, 0, 0), UpperArm_R=(12, 0, -14), LowerArm_R=(-28, 0, 0),
                   UpperLeg_L=(-26, 0, 5), LowerLeg_L=(20, 0, 0), UpperLeg_R=(20, 0, -5))),
        (0.90, mk(Hips=((2, -4, 0), (0.0, -0.02, 0.0)), Spine=(4, -6, 0), Chest=(2, -4, 0),
                   Head=(-5, 4, 0), UpperArm_L=(12, 0, 10), LowerArm_L=(-14, 0, 0),
                   Weapon_L=(26, 0, 0), UpperArm_R=(2, 0, -3), LowerArm_R=(-14, 0, 0),
                   UpperLeg_L=(-8, 0, 2), UpperLeg_R=(6, 0, -2))),
    ], False),

    # ---------- 硬直（0.45s）：膝微弯、身体左右晃、刀垂下 ----------
    "stagger": ([
        (0.00, mk(Hips=((6, 0, 0), (0.0, -0.09, 0.0)), Spine=(16, 0, 6), Chest=(8, 0, 4),
                   Head=(14, 0, -6), UpperArm_L=(10, 0, 6), LowerArm_L=(-14, 0, 0),
                   Weapon_L=(18, 0, 0), UpperArm_R=(8, 0, -6), LowerArm_R=(-16, 0, 0),
                   UpperLeg_L=(-14, 0, 4), LowerLeg_L=(22, 0, 0), UpperLeg_R=(-10, 0, -4),
                   LowerLeg_R=(18, 0, 0))),
        (0.22, mk(Hips=((5, 0, 0), (0.0, -0.11, 0.0)), Spine=(13, 0, -7), Chest=(6, 0, -5),
                   Head=(12, 0, 6), UpperArm_L=(6, 0, 8), LowerArm_L=(-18, 0, 0),
                   Weapon_L=(22, 0, 0), UpperArm_R=(12, 0, -4), LowerArm_R=(-12, 0, 0),
                   UpperLeg_L=(-12, 0, 4), LowerLeg_L=(26, 0, 0), UpperLeg_R=(-12, 0, -4),
                   LowerLeg_R=(20, 0, 0))),
        (0.45, mk(Hips=((2, 0, 0), (0.0, -0.02, 0.0)), Spine=(4, 0, 0), Chest=(2, 0, 0),
                   Head=(-4, 0, 0), UpperArm_L=(-2, 0, 4), LowerArm_L=(-12, 0, 0),
                   UpperArm_R=(2, 0, -3), LowerArm_R=(-14, 0, 0), UpperLeg_L=(-6, 0, 2),
                   UpperLeg_R=(4, 0, -2))),
    ], False),

    # ---------- 胜利（2.0s 循环）：站直 → 甩刀 → 收刀 → 披风落定 ----------
    "victory": ([
        (0.00, mk(Spine=(-4, 0, 0), Chest=(-2, 0, 0), Head=(4, 0, 0),
                   UpperArm_L=(-10, 0, 6), LowerArm_L=(-14, 0, 0), Weapon_L=(-20, 0, 0),
                   UpperArm_R=(4, 0, -4), LowerArm_R=(-12, 0, 0))),
        (0.30, mk(Spine=(-2, 6, 0), Chest=(-1, 4, 0), Head=(2, -4, 0),
                   UpperArm_L=(-40, 0, 26), LowerArm_L=(-60, 0, 0), Weapon_L=(40, 0, 0),
                   UpperArm_R=(8, 0, -8), LowerArm_R=(-18, 0, 0))),
        (0.60, mk(Spine=(2, 2, 0), Chest=(1, 2, 0), Head=(-1, -2, 0),
                   UpperArm_L=(6, 0, 10), LowerArm_L=(-20, 0, 0), Weapon_L=(14, 0, 0),
                   UpperArm_R=(4, 0, -6), LowerArm_R=(-16, 0, 0))),
        (1.00, mk(Spine=(-2, 0, 0), Chest=(-1, 0, 0), Head=(2, 0, 0),
                   UpperArm_L=(14, 0, -8), LowerArm_L=(-40, 0, 0), Weapon_L=(0, 0, 0),
                   UpperArm_R=(6, 0, -6), LowerArm_R=(-20, 0, 0))),
        (1.50, mk(Spine=(-3, 0, 0), Chest=(-2, 0, 0), Head=(3, 0, 0),
                   UpperArm_L=(4, 0, 4), LowerArm_L=(-14, 0, 0), Weapon_L=(-6, 0, 0),
                   UpperArm_R=(4, 0, -4), LowerArm_R=(-14, 0, 0))),
        (2.00, mk(Spine=(-4, 0, 0), Chest=(-2, 0, 0), Head=(4, 0, 0),
                   UpperArm_L=(-10, 0, 6), LowerArm_L=(-14, 0, 0), Weapon_L=(-20, 0, 0),
                   UpperArm_R=(4, 0, -4), LowerArm_R=(-12, 0, 0))),
    ], True),

    # ---------- 起跳（0.36s）：蹲 → 蹬地 → 收腿滞空 → 伸腿准备落地 ----------
    "jump": ([
        (0.00, mk(Hips=((10, 0, 0), (0.0, -0.13, 0.0)), Spine=(12, 0, 0), Chest=(6, 0, 0),
                   Head=(-14, 0, 0), UpperArm_L=(26, 0, 8), LowerArm_L=(-24, 0, 0),
                   Weapon_L=(14, 0, 0), UpperArm_R=(24, 0, -8), LowerArm_R=(-22, 0, 0),
                   UpperLeg_L=(-32, 0, 4), LowerLeg_L=(46, 0, 0), UpperLeg_R=(-28, 0, -4),
                   LowerLeg_R=(42, 0, 0))),
        (0.08, mk(Hips=((-4, 0, 0), (0.0, 0.05, 0.0)), Spine=(-6, 0, 0), Chest=(-3, 0, 0),
                   Head=(6, 0, 0), UpperArm_L=(-70, 0, 14), LowerArm_L=(-22, 0, 0),
                   Weapon_L=(-30, 0, 0), UpperArm_R=(-64, 0, -14), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-6, 0, 3), LowerLeg_L=(8, 0, 0), UpperLeg_R=(-4, 0, -3),
                   LowerLeg_R=(6, 0, 0))),
        (0.22, mk(Hips=((6, 0, 0), (0.0, 0.02, 0.0)), Spine=(6, 0, 0), Chest=(3, 0, 0),
                   Head=(-6, 0, 0), UpperArm_L=(-40, 0, 18), LowerArm_L=(-34, 0, 0),
                   Weapon_L=(-24, 0, 0), UpperArm_R=(-36, 0, -18), LowerArm_R=(-30, 0, 0),
                   UpperLeg_L=(-42, 0, 4), LowerLeg_L=(58, 0, 0), UpperLeg_R=(-18, 0, -4),
                   LowerLeg_R=(44, 0, 0))),
        (0.36, mk(Hips=((2, 0, 0), (0.0, 0.0, 0.0)), Spine=(4, 0, 0), Chest=(2, 0, 0),
                   Head=(-4, 0, 0), UpperArm_L=(-30, 0, 22), LowerArm_L=(-20, 0, 0),
                   Weapon_L=(-14, 0, 0), UpperArm_R=(-28, 0, -22), LowerArm_R=(-18, 0, 0),
                   UpperLeg_L=(-14, 0, 3), LowerLeg_L=(20, 0, 0), UpperLeg_R=(-10, 0, -3),
                   LowerLeg_R=(16, 0, 0))),
    ], False),

    # ---------- 落地缓冲（0.20s）----------
    "jump_land": ([
        (0.00, mk(Hips=((12, 0, 0), (0.0, -0.17, 0.0)), Spine=(18, 0, 0), Chest=(9, 0, 0),
                   Head=(-16, 0, 0), UpperArm_L=(18, 0, 14), LowerArm_L=(-26, 0, 0),
                   Weapon_L=(12, 0, 0), UpperArm_R=(16, 0, -14), LowerArm_R=(-24, 0, 0),
                   UpperLeg_L=(-38, 0, 4), LowerLeg_L=(54, 0, 0), UpperLeg_R=(-32, 0, -4),
                   LowerLeg_R=(48, 0, 0))),
        (0.10, mk(Hips=((6, 0, 0), (0.0, -0.08, 0.0)), Spine=(9, 0, 0), Chest=(5, 0, 0),
                   Head=(-8, 0, 0), UpperArm_L=(8, 0, 8), LowerArm_L=(-18, 0, 0),
                   Weapon_L=(4, 0, 0), UpperArm_R=(8, 0, -8), LowerArm_R=(-18, 0, 0),
                   UpperLeg_L=(-18, 0, 3), LowerLeg_L=(26, 0, 0), UpperLeg_R=(-14, 0, -3),
                   LowerLeg_R=(22, 0, 0))),
        (0.20, mk()),
    ], False),
}

# 验收用代表帧（动作名 → 时间秒）
SHOT_FRAMES = {"idle": 1.0, "run": 0.12, "dash": 0.08, "atk1": 0.11, "atk2": 0.11, "atk3": 0.15,
               "atk4": 0.21, "heavy_charge": 0.42, "heavy_up": 0.18, "heavy_down": 0.16,
               "heavy_thrust": 0.16, "heavy_spin": 0.14, "dash_charge": 0.30, "dash_slash": 0.12,
               "shoot_charge": 0.36, "shoot": 0.07, "parry": 0.10, "execute": 0.46,
               "hit": 0.09, "stagger": 0.20, "death": 0.86, "victory": 0.32,
               "jump": 0.24, "jump_land": 0.04}

def build_actions(arm):
    for name, (keys, loop) in ANIMATIONS.items():
        make_action(arm, name, keys, loop)
    # 把动作压进 NLA（glTF 导出 ACTIONS 模式靠它识别全部动作）
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = None
    for name in ANIMATIONS:
        act = bpy.data.actions[name]
        track = arm.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 1, act)
        track.mute = True
    print("[anim] 动作:", ", ".join(ANIMATIONS.keys()))


def render_poses(arm):
    """把每个动作的代表帧渲一张，供 PIL 拼成 docs/anim_player.png"""
    cam, cam_data, tgt = mc.setup_render()
    scn = bpy.context.scene
    cam_data.type = 'PERSP'
    cam_data.lens = 45
    cam.location = (2.4, -3.3, 1.55)
    tgt.location = (0.0, -0.15, 0.95)
    scn.cycles.samples = 20
    scn.render.resolution_x, scn.render.resolution_y = 340, 420
    for name, t in SHOT_FRAMES.items():
        arm.animation_data.action = bpy.data.actions[name]
        scn.frame_set(int(round(t * FPS)) + 1)
        scn.render.filepath = "/tmp/anim_%s.png" % name
        bpy.ops.render.render(write_still=True)
        print("[anim] 姿势图:", name, "@%.2fs" % t)


# --------------------------------------------------------------------------- 主流程
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    mesh = build_mesh_with_groups()
    arm = build_armature(mesh)

    if "--probe" in sys.argv:
        probe(arm)
        return

    build_actions(arm)
    if "--no-poses" not in sys.argv:
        render_poses(arm)
        arm.animation_data.action = None

    # 导出（骨架 + 网格 + 全部动作）
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=OUT, export_format='GLB', use_selection=True, export_apply=False,
        export_yup=True, export_animations=True, export_animation_mode='ACTIONS',
        export_bake_animation=False, export_optimize_animation_size=False,
        export_force_sampling=True, export_frame_range=False)
    tris = sum(len(pl.vertices) - 2 for pl in mesh.data.polygons)
    print("[anim] %s 三角=%d 动作=%d 骨=%d %.0f KB" % (
        os.path.basename(OUT), tris, len(ANIMATIONS), len(arm.pose.bones),
        os.path.getsize(OUT) / 1024.0))

    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("[anim] 工程文件:", BLEND)
    print("[anim] 完成")


if __name__ == "__main__":
    main()
