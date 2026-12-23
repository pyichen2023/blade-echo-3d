"""Blender 无界面脚本：用 MakeHuman(MPFB2) 生成真实人体角色 → chr_*.glb（带 Mixamo 骨架 + 游戏动作）

与旧的「几何拼接」版本的区别：
  · 人体网格来自 MakeHuman 的解剖学基础网格（约 1.9 万顶点），有真实的脸、手指、肌肉走向
  · 皮肤 / 眼睛 / 眉毛 / 睫毛 / 牙齿 / 头发 / 衣服都是 MakeHuman 资产（带贴图）
  · 骨架用 MPFB 内置的 Mixamo 骨架，权重由 MPFB 根据人体测量学插值（衣服也会插值权重）
  · 外挂道具（披风 / 围巾 / 刀 / 盾 / 弓 / 箭袋）用 make_characters.py 的布料与旋转体工具做，
    按整块刚性权重绑到对应骨头

动画移植：
  动作数据仍然是 make_player_anim.ANIMATIONS / make_enemy_anim.ANIMS（老骨架的局部欧拉角）。
  为了能直接套到 Mixamo 骨架上，这里做「世界空间共轭换算」：
      R_local_new = An⁻¹ · (Ao · R_old · Ao⁻¹) · C · An
      Ao = 旧骨 rest 矩阵，An = 新骨 rest 矩阵，C = T-pose → 自然站姿的修正旋转
  即两套骨架的骨头局部轴不同也没关系，最终得到的是同样的世界空间旋转。

运行：
  blender --background --python tools/make_humans.py            # 全部 4 个角色 + 渲染
  blender --background --python tools/make_humans.py -- player  # 只做一个
"""
import bpy
import os
import sys
import math
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_characters as mc            # noqa: E402  复用布料 / 旋转体 / 贴图 / 渲染工具
import make_player_anim as mpa          # noqa: E402  玩家动作数据
import make_enemy_anim as mea           # noqa: E402  敌人动作数据

from bl_ext.user_default.mpfb.services.humanservice import HumanService    # noqa: E402
from bl_ext.user_default.mpfb.services.locationservice import LocationService  # noqa: E402
from bl_ext.user_default.mpfb.services.targetservice import TargetService      # noqa: E402

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS_DIR = os.path.join(ROOT, "docs")
BLEND_OUT = os.path.join(ROOT, "tools/blend/humans.blend")
DATA = LocationService.get_user_data()
FPS = 30


def A(rel):
    return os.path.join(DATA, rel)


# --------------------------------------------------------------------------- 骨架工具
def old_rest_matrices(bone_defs, tag):
    """用旧 BONES 定义建一个临时骨架，只为了拿到每根骨头的 rest 矩阵（3x3）"""
    ad = bpy.data.armatures.new("OldRig_" + tag)
    arm = bpy.data.objects.new("OldRig_" + tag, ad)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for name, head, tail, parent, conn in bone_defs:
        b = ad.edit_bones.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = ad.edit_bones[parent]
            b.use_connect = conn
    bpy.ops.object.mode_set(mode='OBJECT')
    mats = {b.name: b.matrix_local.to_3x3() for b in ad.bones}
    bpy.data.objects.remove(arm, do_unlink=True)
    return mats


def rot_y(deg):
    return Matrix.Rotation(math.radians(deg), 3, 'Y')


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 3, 'X')


def rot_z(deg):
    return Matrix.Rotation(math.radians(deg), 3, 'Z')


# Mixamo 是 T-pose（手臂平举），旧骨架是手臂自然下垂 → 每根骨需要的基础修正（世界空间）
ID = Matrix.Identity(3)
ARM_DOWN = {
    "mixamorig:LeftArm": rot_y(72.0),
    "mixamorig:RightArm": rot_y(-72.0),
    # 手臂放下后手肘略微内扣，更像持刀站姿
    "mixamorig:LeftForeArm": rot_z(-8.0),
    "mixamorig:RightForeArm": rot_z(8.0),
}


def add_custom_bones(rig, specs):
    """在 Mixamo 骨架上挂几根道具骨：[(name, parent, head, tail)]"""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for name, parent, head, tail in specs:
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent and parent in eb:
            b.parent = eb[parent]
            b.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')


def port_action(rig, old_M, bone_map, name, keys, loop):
    """把旧骨架的 pose 字典翻译到新骨架，生成同名 Action"""
    new_M = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    scn = bpy.context.scene
    for t, pose in keys:
        frame = int(round(t * FPS)) + 1
        scn.frame_set(frame)
        for pb in rig.pose.bones:
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        # 先给需要修正的骨头打上基础旋转（T-pose → 手臂下垂）
        for nb, C in ARM_DOWN.items():
            if nb in rig.pose.bones:
                pb = rig.pose.bones[nb]
                An = new_M[nb]
                Cw = C
                if nb in ("mixamorig:LeftForeArm", "mixamorig:RightForeArm"):
                    # 前臂的修正在手臂修正之后叠加（父子链）
                    arm_name = "mixamorig:LeftArm" if "Left" in nb else "mixamorig:RightArm"
                    Cw = ARM_DOWN[arm_name] @ C @ ARM_DOWN[arm_name].inverted()
                pb.rotation_euler = (An.inverted() @ Cw @ An).to_euler('XYZ')
        for obone, val in pose.items():
            nb = bone_map.get(obone)
            if nb is None or nb not in rig.pose.bones:
                continue
            if isinstance(val[0], (tuple, list)):
                rot, loc = val
            else:
                rot, loc = val, (0.0, 0.0, 0.0)
            Ao = old_M.get(obone)
            An = new_M[nb]
            pb = rig.pose.bones[nb]
            if Ao is None:
                pb.rotation_euler = tuple(math.radians(a) for a in rot)
                pb.location = loc
                continue
            R = Euler([math.radians(a) for a in rot], 'XYZ').to_matrix()
            Rw = Ao @ R @ Ao.inverted()          # 旧骨头的世界空间旋转
            # 叠加在该骨头已有的基础修正上（手臂 / 前臂）
            base = Matrix.Identity(3)
            if nb in ARM_DOWN:
                base = An.inverted() @ ARM_DOWN[nb] @ An
            elif nb in ("mixamorig:LeftForeArm", "mixamorig:RightForeArm"):
                arm_name = "mixamorig:LeftArm" if "Left" in nb else "mixamorig:RightArm"
                Cw = ARM_DOWN[arm_name] @ ARM_DOWN[nb] @ ARM_DOWN[arm_name].inverted()
                base = An.inverted() @ Cw @ An
            local = (An.inverted() @ Rw @ An) @ base
            pb.rotation_euler = local.to_euler('XYZ')
            if any(loc):
                pbl = An.inverted() @ (Ao @ Vector(loc))
                pb.location = pbl
        for pb in rig.pose.bones:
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


def push_to_nla(rig, names):
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = None
    for n in names:
        tr = rig.animation_data.nla_tracks.new()
        tr.name = n
        tr.strips.new(n, 1, bpy.data.actions[n])
        tr.mute = True


# --------------------------------------------------------------------------- 人体生成
def make_human(cfg):
    """cfg: macro / skin / hair / clothes[(rel, tint)] / eyes..."""
    macro = TargetService.get_default_macro_info_dict()
    macro.update(cfg["macro"])
    macro["race"] = cfg["race"]
    bm = HumanService.create_human(mask_helpers=True, detailed_helpers=False,
                                   extra_vertex_groups=True, feet_on_ground=True,
                                   scale=0.1, macro_detail_dict=macro)
    HumanService.set_character_skin(A(cfg["skin"]), bm)
    rig = HumanService.add_builtin_rig(bm, "mixamo", import_weights=True)
    # 基础五官
    for rel, atype in [
        ("eyes/low-poly/low-poly.mhclo", "Eyes"),
        ("eyebrows/eyebrow001/eyebrow001.mhclo", "Eyebrows"),
        ("eyelashes/eyelashes01/eyelashes01.mhclo", "Eyelashes"),
    ]:
        try:
            HumanService.add_mhclo_asset(A(rel), bm, asset_type=atype, subdiv_levels=0)
        except Exception as exc:      # 某个基础件缺失不应该让整个模型失败
            print("[human] 跳过", atype, exc)
    if cfg.get("hair"):
        HumanService.add_mhclo_asset(A(cfg["hair"]), bm, asset_type="Hair", subdiv_levels=0)
    clothes_objs = []
    for rel, tint in cfg.get("clothes", []):
        o = HumanService.add_mhclo_asset(A(rel), bm, asset_type="Clothes", subdiv_levels=0)
        clothes_objs.append((o, tint))
    # 给衣服上色（乘一层颜色因子）
    for o, tint in clothes_objs:
        if tint is not None:
            tint_material(o.data.materials[0], tint)
    # 皮肤材质的名字统一成 Body（游戏里靠这个名字做受击闪白）
    for m in bm.data.materials:
        if m is not None and m.name.endswith("body"):
            m.name = "Body"
    return bm, rig


def tint_material(mat, color, strength=1.0):
    """在基础色上乘一层颜色（保留原有贴图细节）"""
    if mat is None or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        return
    link = bsdf.inputs["Base Color"].links
    src = link[0].from_socket if link else None
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = strength
    mix.inputs[7].default_value = (*color, 1.0)
    if src is not None:
        nt.links.new(src, mix.inputs[6])
    else:
        mix.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])


# --------------------------------------------------------------------------- 道具（刚体蒙皮）
def attach_props(rig, props):
    """props: [(obj, bone)] —— 整块绑一根骨头
    注意：必须先把对象变换烘进网格（否则蒙皮时会把 mesh 局部坐标当成骨架空间坐标，道具会飞出去）"""
    for obj, bone in props:
        # 用 matrix_basis（location/rotation_euler 赋值后立刻有效），matrix_world 要等 depsgraph 更新
        mw = obj.matrix_basis.copy()
        obj.data.transform(mw)
        obj.matrix_basis = Matrix.Identity(4)
        vg = obj.vertex_groups.new(name=bone)
        vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
        if not any(m.type == 'ARMATURE' and m.object == rig for m in obj.modifiers):
            m = obj.modifiers.new("Armature", 'ARMATURE')
            m.object = rig
    return props


# --------------------------------------------------------------------------- 各角色
def bone_pos(rig, name):
    b = rig.data.bones.get(name)
    return (Vector(b.head_local), Vector(b.tail_local)) if b else (Vector((0, 0, 0)), Vector((0, 0, 0)))


def build_player():
    bm, rig = make_human({
        "macro": {"gender": 1.0, "age": 0.42, "muscle": 0.60, "weight": 0.42,
                  "height": 0.62, "proportions": 0.55},
        "race": {"asian": 0.75, "caucasian": 0.25, "african": 0.0},
        "skin": "skins/young_asian_male/young_asian_male.mhmat",
        "hair": "hair/ponytail01/ponytail01.mhclo",
        "clothes": [("clothes/male_casualsuit01/male_casualsuit01.mhclo", (0.34, 0.40, 0.62)),
                    ("clothes/shoes01/shoes01.mhclo", (0.24, 0.18, 0.14))],
    })
    hand_l, _ = bone_pos(rig, "mixamorig:LeftHand")
    hand_r, _ = bone_pos(rig, "mixamorig:RightHand")
    spine2, _ = bone_pos(rig, "mixamorig:Spine2")
    neck, _ = bone_pos(rig, "mixamorig:Neck")

    # ---- 自定义骨：刀（挂左手）
    add_custom_bones(rig, [
        ("Weapon_L", "mixamorig:LeftHand", hand_l, hand_l + Vector((0.0, -0.85, -0.10))),
        ("Weapon_R", "mixamorig:RightHand", hand_r, hand_r + Vector((0.0, -0.85, -0.10))),
    ])
    # ---- 道具（用 mc 的布料 / 旋转体工具，按 T-pose 位置摆放）
    M_CLOAK = mc.mat("Cloak", (0.12, 0.24, 0.44), rough=0.82, tex="cloth", two_sided=True)
    M_SCARF = mc.mat("Scarf", (0.84, 0.18, 0.28), emit=0.10, rough=0.75, tex="cloth", two_sided=True)
    M_BLADE = mc.mat("Blade", (0.86, 0.95, 1.00), emit=1.1, metal=0.9, rough=0.16, tex="metal")
    M_ARMOR = mc.mat("Armor", (0.075, 0.10, 0.18), rough=0.5, metal=0.4, tex="metal")
    M_LEATH = mc.mat("Leather", (0.24, 0.16, 0.11), rough=0.7, tex="leather")

    top = spine2.z + 0.16
    props = []
    # 肩披 + 长披风（带褶皱，挂在胸骨上）
    props.append((mc.cloth(0.44, 0.58, 0.30, M_CLOAK, loc=(0.0, 0.075, top),
                           rot=(math.radians(10), 0, 0), folds=2.2, amp=0.028, seg=(16, 8)),
                  "mixamorig:Spine2"))
    props.append((mc.cloth(0.50, 0.80, 1.05, M_CLOAK, loc=(0.0, 0.135, top - 0.03),
                           rot=(math.radians(7), 0, 0), folds=3.0, amp=0.055, seg=(20, 14), curl=0.05),
                  "mixamorig:Spine2"))
    # 围巾（颈环 + 两条飘带）
    props.append((mc.torus(0.105, 0.042, (0.0, neck.y + 0.01, neck.z + 0.005), M_SCARF,
                           mseg=22, nseg=8), "mixamorig:Neck"))
    props.append((mc.cloth(0.13, 0.10, 0.55, M_SCARF, loc=(0.09, 0.145, neck.z),
                           rot=(math.radians(-28), math.radians(6), 0.35),
                           folds=1.7, amp=0.04, seg=(8, 10)), "mixamorig:Spine2"))
    props.append((mc.cloth(0.11, 0.08, 0.40, M_SCARF, loc=(-0.08, 0.13, neck.z - 0.03),
                           rot=(math.radians(-22), math.radians(-8), -0.3),
                           folds=1.5, amp=0.035, seg=(8, 8)), "mixamorig:Spine2"))
    # 长刀（在左手 T-pose 位置，刀尖向前 -Y）
    blade = mc.lathe([(0.050, 0.0), (0.058, 0.16), (0.052, 0.52), (0.038, 0.84), (0.006, 1.02)],
                     M_BLADE, seg=10, squash=(0.20, 1.0))
    blade.location = hand_l + Vector((0.0, -0.02, -0.02))
    blade.rotation_euler = (math.radians(90), 0, 0)     # 局部 +Z → 世界 -Y
    props.append((blade, "Weapon_L"))
    guard = mc.box((0.20, 0.055, 0.055), hand_l + Vector((0.0, -0.02, -0.02)), M_ARMOR,
                   bevel=0.012, segs=2, shade_smooth=True)
    props.append((guard, "Weapon_L"))
    grip = mc.tube(hand_l + Vector((0.0, 0.17, 0.01)), hand_l + Vector((0.0, -0.02, -0.01)),
                   0.030, 0.030, M_LEATH, seg=10)
    props.append((grip, "Weapon_L"))
    for k in range(3):
        props.append((mc.torus(0.032, 0.009, hand_l + Vector((0.0, 0.13 - 0.05 * k, 0.008 - 0.004 * k)),
                               M_ARMOR, rot=(math.radians(90), 0, 0), mseg=14, nseg=5), "Weapon_L"))
    props.append((mc.sph(0.036, hand_l + Vector((0.0, 0.19, 0.012)), M_ARMOR, seg=12), "Weapon_L"))
    # 背后刀鞘
    scab = mc.tube(spine2 + Vector((-0.10, 0.16, 0.10)), spine2 + Vector((-0.18, 0.34, -0.62)),
                   0.045, 0.028, M_LEATH, seg=12)
    props.append((scab, "mixamorig:Spine2"))
    attach_props(rig, props)

    old_M = old_rest_matrices(mpa.BONES, "player")
    bone_map = {
        "Hips": "mixamorig:Hips", "Spine": "mixamorig:Spine", "Chest": "mixamorig:Spine2",
        "Neck": "mixamorig:Neck", "Head": "mixamorig:Head",
        "UpperArm_L": "mixamorig:LeftArm", "LowerArm_L": "mixamorig:LeftForeArm",
        "Hand_L": "mixamorig:LeftHand", "Weapon_L": "Weapon_L",
        "UpperArm_R": "mixamorig:RightArm", "LowerArm_R": "mixamorig:RightForeArm",
        "Hand_R": "mixamorig:RightHand", "Weapon_R": "Weapon_R",
        "UpperLeg_L": "mixamorig:LeftUpLeg", "LowerLeg_L": "mixamorig:LeftLeg",
        "Foot_L": "mixamorig:LeftFoot",
        "UpperLeg_R": "mixamorig:RightUpLeg", "LowerLeg_R": "mixamorig:RightLeg",
        "Foot_R": "mixamorig:RightFoot",
    }
    for name, (keys, loop) in mpa.ANIMATIONS.items():
        port_action(rig, old_M, bone_map, name, keys, loop)
    push_to_nla(rig, list(mpa.ANIMATIONS.keys()))
    return bm, rig, "chr_player.glb", "player"


def build_enemy(kind, cfg, prop_fn, old_bones, anims, map_over):
    bm, rig = make_human(cfg)
    props = prop_fn(rig)
    attach_props(rig, props)
    old_M = old_rest_matrices(old_bones, kind)
    base_map = {
        "Hips": "mixamorig:Hips", "Torso": "mixamorig:Spine2", "Head": "mixamorig:Head",
        "Arm_L": "mixamorig:LeftArm", "Arm_R": "mixamorig:RightArm",
        "LowerArm_L": "mixamorig:LeftForeArm", "LowerArm_R": "mixamorig:RightForeArm",
        "Hand_L": "mixamorig:LeftHand", "Hand_R": "mixamorig:RightHand",
        "UpperLeg_L": "mixamorig:LeftUpLeg", "LowerLeg_L": "mixamorig:LeftLeg",
        "Foot_L": "mixamorig:LeftFoot",
        "UpperLeg_R": "mixamorig:RightUpLeg", "LowerLeg_R": "mixamorig:RightLeg",
        "Foot_R": "mixamorig:RightFoot",
    }
    base_map.update(map_over)
    for an, (keys, loop, _shot) in anims.items():
        port_action(rig, old_M, base_map, an, keys, loop)
    push_to_nla(rig, list(anims.keys()))
    return bm, rig, "chr_%s.glb" % kind, kind


def props_rusher(rig):
    M_CLOAK = mc.mat("Cloak", (0.13, 0.045, 0.07), rough=0.88, tex="cloth", two_sided=True)
    M_BLADE = mc.mat("Blade", (0.90, 0.72, 0.74), emit=0.75, metal=0.5, rough=0.28, tex="metal")
    M_CLOAK2 = mc.mat("Rags", (0.09, 0.03, 0.05), rough=0.9, tex="cloth", two_sided=True)
    hand_l, _ = bone_pos(rig, "mixamorig:LeftHand")
    hand_r, _ = bone_pos(rig, "mixamorig:RightHand")
    spine2, _ = bone_pos(rig, "mixamorig:Spine2")
    neck, _ = bone_pos(rig, "mixamorig:Neck")
    add_custom_bones(rig, [
        ("Weapon_L", "mixamorig:LeftHand", hand_l, hand_l + Vector((0.0, -0.75, -0.05))),
    ])
    top = spine2.z + 0.14
    props = [
        # 破布斗篷（两片错位，下摆飘）
        (mc.cloth(0.44, 0.74, 0.92, M_CLOAK, loc=(0.0, 0.11, top), rot=(math.radians(-6), 0, 0),
                  folds=2.6, amp=0.05, seg=(18, 12)), "mixamorig:Spine2"),
        (mc.cloth(0.30, 0.46, 0.66, M_CLOAK2, loc=(0.12, 0.07, top - 0.02),
                  rot=(math.radians(-4), 0, 0.6), folds=1.6, amp=0.045, seg=(10, 10)), "mixamorig:Spine2"),
        # 肩部布条
        (mc.cloth(0.36, 0.30, 0.18, M_CLOAK2, loc=(0.0, 0.03, top + 0.04),
                  rot=(math.radians(16), 0, 0), folds=1.4, amp=0.02, seg=(12, 6)), "mixamorig:Spine2"),
        # 弯刀
        (mc.lathe([(0.045, 0.0), (0.052, 0.20), (0.044, 0.40), (0.006, 0.50)], M_BLADE, seg=8,
                  squash=(0.22, 1.0), loc=hand_l + Vector((0.0, -0.02, -0.02)),
                  rot=(math.radians(90), 0, 0)), "Weapon_L"),
        (mc.tube(hand_l + Vector((0.0, 0.16, 0.01)), hand_l + Vector((0.0, -0.02, -0.01)),
                 0.028, 0.028, M_CLOAK, seg=8), "Weapon_L"),
        (mc.box((0.14, 0.05, 0.14), hand_l + Vector((0.0, -0.02, -0.02)), M_CLOAK,
                bevel=0.014, segs=2, shade_smooth=True), "Weapon_L"),
    ]
    return props


def props_shield(rig):
    M_ARMOR = mc.mat("Armor", (0.13, 0.17, 0.25), rough=0.55, metal=0.45, tex="metal")
    M_SHIELD = mc.mat("Shield", (0.80, 0.86, 0.96), emit=0.30, metal=0.7, rough=0.3, tex="metal")
    M_BLADE = mc.mat("Blade", (0.68, 0.72, 0.82), emit=0.30, metal=0.8, rough=0.3, tex="metal")
    M_CLOTH = mc.mat("Cloak", (0.16, 0.20, 0.30), rough=0.85, tex="cloth", two_sided=True)
    hand_l, _ = bone_pos(rig, "mixamorig:LeftHand")
    spine2, _ = bone_pos(rig, "mixamorig:Spine2")
    hips, _ = bone_pos(rig, "mixamorig:Hips")
    add_custom_bones(rig, [
        ("Shield", "mixamorig:Spine2", Vector((0.0, -0.30, 0.42)), Vector((0.0, -0.30, 1.55))),
        ("Weapon_L", "mixamorig:LeftHand", hand_l, hand_l + Vector((0.0, -0.60, -0.05))),
    ])
    props = []
    # 裙甲布料（挂在胯部）
    props.append((mc.cloth(0.46, 0.62, 0.42, M_CLOTH, loc=(0.0, 0.02, hips.z + 0.04),
                           rot=(math.radians(2), 0, 0), folds=2.4, amp=0.03, seg=(16, 8)),
                  "mixamorig:Hips"))
    # 胸甲片
    props.append((mc.lathe([(0.20, 0.0), (0.245, 0.10), (0.25, 0.24), (0.20, 0.34)], M_ARMOR,
                           seg=18, loc=(0.0, 0.01, spine2.z - 0.10), squash=(1.02, 0.80)),
                  "mixamorig:Spine2"))
    # 大盾（三片弧面 + 边框 + 盾凸 + 铆钉）
    for i, ang in enumerate((-26, 0, 26)):
        x = [-0.33, 0.0, 0.33][i]
        y = -0.42 - [0.05, 0.10, 0.05][i]
        props.append((mc.box((0.38, 0.075, 1.14), (x, y, 1.02), M_SHIELD,
                             rot=(0, 0, math.radians(ang)), bevel=0.018, segs=2, shade_smooth=True),
                      "Shield"))
    props.append((mc.box((0.98, 0.05, 0.08), (0.0, -0.48, 1.56), M_ARMOR, bevel=0.014, segs=2,
                         shade_smooth=True), "Shield"))
    props.append((mc.box((0.98, 0.05, 0.08), (0.0, -0.48, 0.48), M_ARMOR, bevel=0.014, segs=2,
                         shade_smooth=True), "Shield"))
    props.append((mc.lathe([(0.16, 0.0), (0.13, 0.035), (0.075, 0.06)], M_ARMOR, seg=16,
                           loc=(0.0, -0.52, 1.04), rot=(math.radians(90), 0, 0)), "Shield"))
    for k in range(4):
        for zz in (1.42, 0.62):
            props.append((mc.sph(0.022, (-0.42 + 0.28 * k, -0.435, zz), M_ARMOR, seg=8), "Shield"))
    # 短锤
    props.append((mc.tube(hand_l + Vector((0.0, 0.14, 0.0)), hand_l + Vector((0.0, -0.10, -0.02)),
                          0.042, 0.036, M_ARMOR, seg=10), "Weapon_L"))
    props.append((mc.lathe([(0.075, 0.0), (0.09, 0.06), (0.075, 0.18), (0.05, 0.22)], M_BLADE,
                           seg=10, loc=hand_l + Vector((0.0, -0.10, -0.02)),
                           rot=(math.radians(90), 0, 0)), "Weapon_L"))
    return props


def props_shooter(rig):
    M_CLOAK = mc.mat("Cloak", (0.065, 0.14, 0.105), rough=0.88, tex="cloth", two_sided=True)
    M_LEATH = mc.mat("Leather", (0.22, 0.15, 0.10), rough=0.7, tex="leather")
    M_BOW = mc.mat("Bow", (0.40, 0.28, 0.14), rough=0.6, tex="wood")
    M_EYE = mc.mat("Eye", (0.50, 1.00, 0.72), emit=1.8, rough=0.35)
    hand_r, _ = bone_pos(rig, "mixamorig:RightHand")
    spine2, _ = bone_pos(rig, "mixamorig:Spine2")
    add_custom_bones(rig, [
        ("Bow", "mixamorig:RightHand", hand_r + Vector((0.0, -0.05, 0.0)),
         hand_r + Vector((0.0, -0.05, 0.45))),
    ])
    props = []
    # 短披风
    props.append((mc.cloth(0.34, 0.54, 0.88, M_CLOAK, loc=(0.0, 0.115, spine2.z + 0.12),
                           rot=(math.radians(-6), 0, 0), folds=2.2, amp=0.045, seg=(14, 10)),
                  "mixamorig:Spine2"))
    # 长弓（分段渐细弧 + 弓弦 + 握把）
    c = hand_r + Vector((0.0, -0.05, 0.0))
    arc = [c + Vector((0.02, 0.02, 0.46)), c + Vector((-0.02, 0.05, 0.25)), c + Vector((0.0, 0.055, 0.0)),
           c + Vector((-0.02, 0.05, -0.25)), c + Vector((0.02, 0.02, -0.46))]
    radii = [0.014, 0.024, 0.030, 0.024, 0.014]
    for i in range(len(arc) - 1):
        props.append((mc.tube(arc[i], arc[i + 1], radii[i], radii[i + 1], M_BOW, seg=8, bulge=0.0), "Bow"))
    props.append((mc.tube(arc[0], arc[-1], 0.005, 0.005, M_BOW, seg=6, bulge=0.0), "Bow"))
    props.append((mc.torus(0.026, 0.010, c, M_LEATH, rot=(math.radians(90), 0, 0), mseg=12, nseg=5), "Bow"))
    # 箭袋 + 三支箭（挂背上；箭尖与肩齐，不高过头顶）
    q0 = spine2 + Vector((0.10, 0.13, 0.06))
    q1 = spine2 + Vector((0.20, 0.20, -0.34))
    props.append((mc.tube(q0, q1, 0.058, 0.046, M_LEATH, seg=12), "mixamorig:Spine2"))
    for k in range(3):
        off = Vector((0.03 * k - 0.03, 0.03, 0.02 * k))
        props.append((mc.tube(q0 + off, q0 + off + Vector((0.02, 0.03, 0.12)), 0.010, 0.008, M_BOW,
                              seg=6, bulge=0.0), "mixamorig:Spine2"))
        props.append((mc.cone(0.015, 0.002, 0.05, q0 + off + Vector((0.02, 0.03, 0.14)), M_EYE, verts=6),
                      "mixamorig:Spine2"))
    return props


SPECS = {
    "player": ("chr_player.glb", None, None, None),
    "rusher": ("chr_rusher.glb", {
        "macro": {"gender": 1.0, "age": 0.40, "muscle": 0.72, "weight": 0.34,
                  "height": 0.45, "proportions": 0.5},
        "race": {"asian": 0.5, "caucasian": 0.5, "african": 0.0},
        "skin": "skins/young_caucasian_male/young_caucasian_male.mhmat",
        "hair": "",
        "clothes": [("clothes/male_worksuit01/male_worksuit01.mhclo", (0.32, 0.10, 0.10)),
                    ("clothes/shoes01/shoes01.mhclo", (0.18, 0.12, 0.12))],
    }, props_rusher, "rusher"),
    "shield": ("chr_shield.glb", {
        "macro": {"gender": 1.0, "age": 0.55, "muscle": 0.85, "weight": 0.62,
                  "height": 0.70, "proportions": 0.6},
        "race": {"asian": 0.35, "caucasian": 0.65, "african": 0.0},
        "skin": "skins/middleage_caucasian_male/middleage_caucasian_male.mhmat",
        "hair": "",
        "clothes": [("clothes/male_casualsuit03/male_casualsuit03.mhclo", (0.34, 0.38, 0.50)),
                    ("clothes/shoes03/shoes03.mhclo", (0.20, 0.20, 0.26))],
    }, props_shield, "shield"),
    "shooter": ("chr_shooter.glb", {
        "macro": {"gender": 0.0, "age": 0.38, "muscle": 0.55, "weight": 0.38,
                  "height": 0.45, "proportions": 0.55},
        "race": {"asian": 0.5, "caucasian": 0.5, "african": 0.0},
        "skin": "skins/young_asian_female/young_asian_female.mhmat",
        "hair": "hair/ponytail01/ponytail01.mhclo",
        "clothes": [("clothes/male_worksuit01/male_worksuit01.mhclo", (0.14, 0.26, 0.18)),
                    ("clothes/shoes02/shoes02.mhclo", (0.22, 0.16, 0.12))],
    }, props_shooter, "shooter"),
}


def shrink_images(big_cap=1024):
    """把 MakeHuman 的 4K 贴图缩到游戏尺寸（否则单个 GLB 就有 30MB）"""
    for img in bpy.data.images:
        if img.size[0] == 0:
            continue
        name = img.name.lower()
        big = ("diffuse" in name) and any(k in name for k in ("young", "middleage", "old", "male", "female"))
        cap = big_cap if big else 512
        mx = max(img.size[0], img.size[1])
        if mx > cap:
            k = float(cap) / float(mx)
            img.scale(max(2, int(img.size[0] * k)), max(2, int(img.size[1] * k)))
            try:
                img.pack()
            except Exception:
                pass


def strip_hidden_geometry(meshes):
    """删掉被衣服完全遮住的「genitals」面（省几千面，也避免走光）"""
    for o in meshes:
        me = o.data
        idx = None
        for i, m in enumerate(me.materials):
            if m is not None and "genital" in m.name.lower():
                idx = i
                break
        if idx is None:
            continue
        bm = bmesh_new_from(me)
        faces = [f for f in bm.faces if f.material_index == idx]
        if faces:
            bmesh_delete(bm, faces)
            bm.to_mesh(me)
        free_bmesh(bm)


def bmesh_new_from(me):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    return bm


def bmesh_delete(bm, faces):
    import bmesh
    bmesh.ops.delete(bm, geom=faces, context='FACES')


def free_bmesh(bm):
    bm.free()


def cleanup_scene(rig):
    """删掉 MPFB 留下的辅助物体（Icosphere 之类的傀儡球），并把姿势复位到 rest"""
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and (o.name.startswith("Icosphere") or "helper" in o.name.lower()):
            bpy.data.objects.remove(o, do_unlink=True)
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    if rig.animation_data is not None:
        rig.animation_data.action = None
    bpy.context.view_layer.update()


def export_character(rig, meshes, out_path, big_cap=1024):
    strip_hidden_geometry(meshes)
    shrink_images(big_cap)
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=out_path, export_format='GLB', use_selection=True, export_apply=False,
        export_yup=True, export_animations=True, export_animation_mode='ACTIONS',
        export_force_sampling=True, export_frame_range=False, export_nla_strips=True,
    )
    tris = 0
    for o in meshes:
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("[human] %-20s 网格=%d 三角=%6d 动作=%d  %.0f KB" % (
        os.path.basename(out_path), len(meshes), tris, len(bpy.data.actions),
        os.path.getsize(out_path) / 1024.0))


def render_docs(name, meshes, rig=None):
    # 用 idle 姿势渲染（rest 是 T-pose，不好看）
    if rig is not None and "idle" in bpy.data.actions:
        rig.animation_data.action = bpy.data.actions["idle"]
        bpy.context.scene.frame_set(4)
        bpy.context.view_layer.update()
    cam, cam_data, tgt = mc.setup_render()
    scn = bpy.context.scene
    cam_data.type = 'PERSP'
    cam_data.lens = 60
    cam.location = (1.35, -4.15, 1.15)
    tgt.location = (0.0, 0.0, 0.95)
    scn.render.resolution_x, scn.render.resolution_y = 640, 800
    scn.render.filepath = os.path.join(DOCS_DIR, "chr_%s.png" % name)
    bpy.ops.render.render(write_still=True)
    print("[human] 渲染 docs/chr_%s.png" % name)


def main():
    only = None
    for a in sys.argv:
        if a in SPECS:
            only = a
    todo = [only] if only else list(SPECS.keys())
    for kind in todo:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = FPS
        if kind == "player":
            bm, rig, glb, name = build_player()
        else:
            glb_name, cfg, prop_fn, anim_kind = SPECS[kind]
            bm, rig, glb, name = build_enemy(anim_kind, cfg, prop_fn, mea.BONES[anim_kind],
                                             mea.ANIMS[anim_kind], {})
        cleanup_scene(rig)
        if os.environ.get("HUMAN_DBG"):
            for o in bpy.data.objects:
                if o.type == 'MESH':
                    print("[human][dbg] mesh:", o.name, "verts=", len(o.data.vertices),
                          "parent=", o.parent.name if o.parent else None,
                          "mods=", [(m.type, m.object.name if m.type=='ARMATURE' and m.object else '') for m in o.modifiers])
        # 只导出绑在这副骨架上的网格
        meshes = [o for o in bpy.data.objects if o.type == 'MESH'
                  and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
        export_character(rig, meshes, os.path.join(OUT_DIR, glb), 1024 if kind == "player" else 768)
        render_docs(name, meshes, rig)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("[human] 完成")


if __name__ == "__main__":
    main()
