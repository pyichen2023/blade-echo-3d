"""Blender 无界面脚本：生成 7 个角色模型 → GLB（阶段 B：先不带骨架）

运行：  blender --background --python tools/make_characters.py

输出：
  assets/models/chr_player.glb   1.80m  玩家 · 无名的剑客（青披风 + 红围巾 + 发光刀）
  assets/models/chr_rusher.glb   1.35m  裂兵（破布斗篷 + 弯刀 + 单眼红光）
  assets/models/chr_shield.glb   1.65m  铁盾卫（桶盔 + 大盾弧 + 短锤）
  assets/models/chr_shooter.glb  1.45m  影弓手（兜帽 + 长弓 + 箭袋）
  assets/models/chr_turret.glb   2.00m  弹幕塔（方尖碑 + 悬浮核心 + 三层环）
  assets/models/chr_boss.glb     2.60m  Boss 镜渊（菱形本体 + 三环 + 核心眼 + 镜片）
  assets/models/chr_dummy.glb    1.25m  训练假人（木桩 + 靶环 + 草绳）
  docs/chr_<name>.png            每个角色的渲染图（640×800）
  docs/chr_lineup.png            全员合影（1440×810）
  tools/blend/characters.blend   工程文件

规范（与 tools/make_player_model.py 一致）：
  · Blender Z 向上、脚底 z=0、角色面向 -Y（导出后即 Godot +Z 朝前）
  · 1 单位 = 1 米；GDScript 按材质名绑定：Body（受击闪白/蓄力发光）、Core（Boss 阶段变色）、
    Shield（破防变色）、Blade、Cloak、Scarf、Skin、Armor …
  · 视觉高度略高于碰撞胶囊（胶囊高度是判定，不是外形），玩家 1.80m 作为标尺
"""
import bpy
import os
import math
from mathutils import Vector

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS_DIR = os.path.join(ROOT, "docs")
BLEND_OUT = os.path.join(ROOT, "tools/blend/characters.blend")
for d in (OUT_DIR, DOCS_DIR, os.path.join(ROOT, "tools/blend")):
    os.makedirs(d, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


# --------------------------------------------------------------------------- 材质
def mat(name, color, emit=0.0, metal=0.0, rough=0.6):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0.0:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = (*color, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    return m


# --------------------------------------------------------------------------- 几何工具
def _post(o, material, bevel=0.0, angle=40.0):
    if material is not None:
        o.data.materials.append(material)
    if bevel > 0.0:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        m = o.modifiers.new("Bevel", 'BEVEL')
        m.width = bevel
        m.segments = 1
        m.limit_method = 'ANGLE'
        m.angle_limit = math.radians(angle)
        bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(False)
    return o


def _orient(o, a, b):
    """把对象从 a 指向 b（局部 +Z 对齐方向）"""
    d = Vector(b) - Vector(a)
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.select_set(False)
    return o


def box(size, loc, material=None, rot=(0, 0, 0), bevel=0.0, angle=40.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material, bevel, angle)


def box_between(a, b, w, t, material=None, bevel=0.0):
    """a→b 之间的一块扁平长方体（w=宽，t=厚）"""
    a, b = Vector(a), Vector(b)
    mid = (a + b) * 0.5
    o = box((w, t, (b - a).length), mid, None, bevel=0.0)
    _orient(o, a, b)
    return _post(o, material, bevel)


def cyl(r, d, loc, material=None, verts=10, rot=(0, 0, 0), bevel=0.0, angle=40.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel, angle)


def cone(r1, r2, d, loc, material=None, verts=10, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=d,
                                    location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel)


def sph(r, loc, material=None, seg=12, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=max(6, seg // 2), location=loc)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material)


def torus(major, minor, loc, material=None, rot=(0, 0, 0), mseg=20, nseg=6):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=mseg,
                                     minor_segments=nseg, location=loc, rotation=rot)
    return _post(bpy.context.object, material)


def limb(p, a, b, r1, r2, material=None, sides=8):
    """a→b 的锥形肢段"""
    a, b = Vector(a), Vector(b)
    d = (b - a).length
    o = cone(r1, r2, d, (a + b) * 0.5, None, verts=sides)
    _orient(o, a, b)
    return _post(o, material)


# =========================================================================== 玩家
def build_player():
    """玩家模型。返回 [(obj, bone_name)] —— 骨骼名用于后续刚性蒙皮（每个部件整块绑一根骨）"""
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.35, 0.82, 0.95), emit=0.35, rough=0.4)
    M_ARMOR = mat("Armor", (0.10, 0.14, 0.26), rough=0.6)
    M_CLOAK = mat("Cloak", (0.16, 0.32, 0.55), rough=0.75)
    M_SCARF = mat("Scarf", (0.95, 0.30, 0.42), emit=0.25, rough=0.7)
    M_BLADE = mat("Blade", (0.90, 0.98, 1.00), emit=1.6, metal=0.8, rough=0.2)
    M_SKIN = mat("Skin", (0.92, 0.86, 0.78), rough=0.6)

    for s, sfx in ((1, "L"), (-1, "R")):                 # +X 为角色左侧
        A(box((0.17, 0.30, 0.10), (s * 0.15, -0.02, 0.05), M_ARMOR), "Foot_" + sfx)
        A(limb(p, (s * 0.15, 0.0, 0.10), (s * 0.14, 0.0, 0.54), 0.105, 0.13, M_ARMOR), "LowerLeg_" + sfx)
        A(limb(p, (s * 0.14, 0.0, 0.54), (s * 0.13, 0.0, 0.94), 0.135, 0.155, M_ARMOR), "UpperLeg_" + sfx)
        A(sph(0.115, (s * 0.14, -0.06, 0.55), M_ARMOR, seg=8), "LowerLeg_" + sfx)
    A(box((0.42, 0.26, 0.22), (0.0, 0.0, 1.03), M_ARMOR), "Hips")            # 胯
    A(box((0.47, 0.30, 0.09), (0.0, 0.0, 1.14), M_BODY), "Hips")             # 腰带
    A(cone(0.235, 0.30, 0.46, (0.0, 0.0, 1.36), M_BODY, verts=12), "Spine")  # 躯干
    A(box((0.30, 0.10, 0.20), (0.0, -0.20, 1.36), M_ARMOR, bevel=0.02), "Chest")  # 胸甲
    for s, sfx in ((1, "L"), (-1, "R")):
        A(sph(0.155, (s * 0.33, 0.0, 1.52), M_ARMOR, seg=10), "Chest")        # 肩甲
        A(limb(p, (s * 0.33, 0.0, 1.48), (s * 0.42, -0.06, 1.14), 0.10, 0.09, M_BODY), "UpperArm_" + sfx)
        A(limb(p, (s * 0.42, -0.06, 1.14), (s * 0.40, -0.22, 0.84), 0.09, 0.08, M_ARMOR), "LowerArm_" + sfx)
        A(sph(0.085, (s * 0.40, -0.24, 0.80), M_SKIN, seg=8), "Hand_" + sfx)
    A(cyl(0.09, 0.14, (0.0, 0.0, 1.60), M_SKIN, verts=8), "Neck")
    A(sph(0.155, (0.0, -0.01, 1.66), M_SKIN, seg=14), "Head")
    A(cone(0.175, 0.09, 0.22, (0.0, 0.02, 1.76), M_CLOAK, verts=12), "Head")  # 头巾
    A(torus(0.165, 0.058, (0.0, 0.01, 1.52), M_SCARF, mseg=16, nseg=6), "Chest")  # 围巾
    A(box_between((0.16, 0.20, 1.50), (0.26, 0.62, 1.28), 0.10, 0.05, M_SCARF), "Chest")
    A(box_between((-0.15, 0.18, 1.46), (-0.22, 0.52, 1.20), 0.09, 0.05, M_SCARF), "Chest")
    # 披风（三片，挂胸口 → 会跟着躯干摆动）
    A(cone(0.44, 0.16, 1.02, (0.0, 0.24, 1.06), M_CLOAK, verts=12, rot=(math.radians(-8), 0, 0)), "Chest")
    A(box_between((-0.30, 0.18, 1.48), (-0.42, 0.34, 0.62), 0.30, 0.05, M_CLOAK), "Chest")
    A(box_between((0.30, 0.18, 1.48), (0.42, 0.34, 0.62), 0.30, 0.05, M_CLOAK), "Chest")
    # 刀（左手 +X 侧持）+ 护手 + 刀柄 → Weapon_L；刀鞘 → Spine
    A(box_between((0.40, -0.30, 0.82), (0.40, -1.34, 0.66), 0.12, 0.05, M_BLADE), "Weapon_L")
    A(box((0.22, 0.06, 0.26), (0.40, -0.30, 0.82), M_ARMOR, rot=(math.radians(-8), 0, 0)), "Weapon_L")
    A(limb(p, (0.40, -0.10, 0.86), (0.40, -0.30, 0.82), 0.045, 0.045, M_ARMOR), "Weapon_L")
    A(box_between((-0.14, 0.30, 1.20), (-0.26, 0.44, 0.48), 0.10, 0.06, M_ARMOR), "Spine")
    return p, "ChrPlayer"

def build_rusher():
    """裂兵（+X 是角色左侧 → 弯刀在 _L 手）。返回 [(obj, bone)]"""
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.34, 0.09, 0.12), emit=0.55, rough=0.55)
    M_CLOAK = mat("Cloak", (0.15, 0.055, 0.08), rough=0.85)
    M_BLADE = mat("Blade", (0.95, 0.78, 0.80), emit=1.1, rough=0.3)
    M_EYE = mat("Eye", (1.00, 0.16, 0.14), emit=3.0, rough=0.4)

    for s, sfx in ((1, "L"), (-1, "R")):
        A(box((0.15, 0.26, 0.09), (s * 0.13, -0.03, 0.045), M_CLOAK), "Foot_" + sfx)
        A(limb(p, (s * 0.13, 0.0, 0.09), (s * 0.15, 0.03, 0.34), 0.085, 0.10, M_CLOAK), "LowerLeg_" + sfx)
        A(limb(p, (s * 0.15, 0.03, 0.34), (s * 0.14, 0.06, 0.66), 0.105, 0.12, M_BODY), "UpperLeg_" + sfx)
    A(cone(0.20, 0.29, 0.52, (0.0, 0.05, 0.94), M_BODY, verts=12,
           rot=(math.radians(14), 0, 0)), "Torso")
    A(cone(0.42, 0.15, 0.92, (0.0, 0.24, 0.86), M_CLOAK, verts=12,
           rot=(math.radians(-10), 0, 0)), "Torso")
    A(sph(0.145, (0.0, -0.10, 1.20), M_CLOAK, seg=12), "Head")
    A(sph(0.042, (0.0, -0.225, 1.21), M_EYE, seg=8), "Head")
    A(cone(0.13, 0.03, 0.16, (0.0, 0.02, 1.30), M_CLOAK, verts=10), "Head")
    A(limb(p, (0.24, 0.0, 1.06), (0.42, -0.14, 0.82), 0.075, 0.065, M_BODY), "Arm_L")
    A(limb(p, (-0.24, 0.0, 1.06), (-0.36, -0.10, 0.74), 0.075, 0.06, M_BODY), "Arm_R")
    A(sph(0.07, (0.44, -0.16, 0.79), M_CLOAK, seg=8), "Hand_L")
    a = (0.46, -0.18, 0.78)
    b = (0.50, -0.62, 0.86)
    c = (0.46, -1.02, 0.66)
    A(box_between(a, b, 0.13, 0.05, M_BLADE), "Weapon_L")
    A(box_between(b, c, 0.11, 0.045, M_BLADE), "Weapon_L")
    A(box((0.16, 0.05, 0.16), (0.45, -0.16, 0.78), M_CLOAK), "Weapon_L")
    return p, "ChrRusher"


# =========================================================================== 铁盾卫
def build_shield():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.30, 0.36, 0.46), emit=0.30, rough=0.55)
    M_ARMOR = mat("Armor", (0.15, 0.19, 0.27), rough=0.6)
    M_SHIELD = mat("Shield", (0.85, 0.90, 1.00), emit=0.55, metal=0.6, rough=0.35)
    M_BLADE = mat("Blade", (0.70, 0.74, 0.84), emit=0.5, metal=0.7, rough=0.35)

    for s, sfx in ((1, "L"), (-1, "R")):
        A(box((0.20, 0.32, 0.12), (s * 0.18, -0.02, 0.06), M_ARMOR), "Foot_" + sfx)
        A(limb(p, (s * 0.18, 0.0, 0.12), (s * 0.17, 0.0, 0.52), 0.12, 0.145, M_ARMOR), "LowerLeg_" + sfx)
        A(limb(p, (s * 0.17, 0.0, 0.52), (s * 0.16, 0.0, 0.96), 0.15, 0.17, M_ARMOR), "UpperLeg_" + sfx)
        A(sph(0.13, (s * 0.18, -0.07, 0.54), M_BODY, seg=8), "LowerLeg_" + sfx)
    A(box((0.52, 0.32, 0.26), (0.0, 0.0, 1.06), M_ARMOR), "Hips")
    A(cone(0.30, 0.38, 0.52, (0.0, 0.0, 1.42), M_BODY, verts=14), "Torso")
    for s, sfx in ((1, "L"), (-1, "R")):
        A(sph(0.20, (s * 0.40, 0.0, 1.60), M_ARMOR, seg=10, scale=(1.0, 0.85, 0.8)), "Torso")
        A(limb(p, (s * 0.40, 0.0, 1.56), (s * 0.46, -0.06, 1.16), 0.115, 0.10, M_BODY), "Arm_" + sfx)
        A(limb(p, (s * 0.46, -0.06, 1.16), (s * 0.44, -0.24, 0.90), 0.10, 0.09, M_ARMOR), "LowerArm_" + sfx)
    A(cyl(0.20, 0.28, (0.0, 0.0, 1.76), M_ARMOR, verts=12), "Head")
    A(box((0.34, 0.06, 0.055), (0.0, -0.185, 1.76), M_ARMOR), "Head")
    A(box((0.30, 0.05, 0.05), (0.0, -0.19, 1.82), M_BODY), "Head")
    A(cone(0.20, 0.12, 0.12, (0.0, 0.0, 1.94), M_ARMOR, verts=12), "Head")
    for i, ang in enumerate((-28, 0, 28)):                       # 大盾 → 独立 Shield 骨
        x = [-0.34, 0.0, 0.34][i]
        y = -0.62 - [0.06, 0.10, 0.06][i]
        A(box((0.40, 0.09, 1.12), (x, y, 0.92), M_SHIELD,
              rot=(0, 0, math.radians(ang)), bevel=0.02), "Shield")
    A(box((0.16, 0.14, 0.44), (0.0, -0.70, 0.92), M_ARMOR), "Shield")
    A(limb(p, (0.46, -0.26, 0.90), (0.52, -0.60, 0.72), 0.05, 0.045, M_BLADE), "Weapon_L")
    A(box((0.16, 0.16, 0.22), (0.53, -0.66, 0.70), M_BLADE, bevel=0.02), "Weapon_L")
    return p, "ChrShield"


# =========================================================================== 影弓手
def build_shooter():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.13, 0.30, 0.22), emit=0.42, rough=0.55)
    M_CLOAK = mat("Cloak", (0.075, 0.16, 0.12), rough=0.85)
    M_BOW = mat("Bow", (0.50, 0.38, 0.22), rough=0.6)
    M_EYE = mat("Eye", (0.55, 1.0, 0.75), emit=2.4, rough=0.4)

    for s, sfx in ((1, "L"), (-1, "R")):
        A(box((0.13, 0.24, 0.08), (s * 0.12, -0.02, 0.04), M_CLOAK), "Foot_" + sfx)
        A(limb(p, (s * 0.12, 0.0, 0.08), (s * 0.12, 0.02, 0.50), 0.075, 0.085, M_CLOAK), "LowerLeg_" + sfx)
        A(limb(p, (s * 0.12, 0.02, 0.50), (s * 0.11, 0.0, 0.90), 0.085, 0.095, M_BODY), "UpperLeg_" + sfx)
    A(cone(0.17, 0.24, 0.50, (0.0, 0.0, 1.00), M_BODY, verts=12), "Torso")
    A(cone(0.36, 0.14, 0.86, (0.0, 0.20, 0.92), M_CLOAK, verts=12,
           rot=(math.radians(-8), 0, 0)), "Torso")
    A(sph(0.135, (0.0, -0.02, 1.28), M_CLOAK, seg=12), "Head")
    A(cone(0.155, 0.05, 0.20, (0.0, 0.01, 1.40), M_CLOAK, verts=10), "Head")
    A(sph(0.032, (0.0, -0.145, 1.29), M_EYE, seg=8), "Head")
    A(sph(0.030, (0.055, -0.135, 1.29), M_EYE, seg=8), "Head")
    A(sph(0.030, (-0.055, -0.135, 1.29), M_EYE, seg=8), "Head")
    # 持弓手 = 角色右手（-X 侧）；拉弦手 = 左手（+X 侧）
    A(limb(p, (-0.22, 0.0, 1.14), (-0.34, -0.20, 1.04), 0.065, 0.055, M_BODY), "Arm_R")
    A(limb(p, (-0.34, -0.20, 1.04), (-0.30, -0.44, 1.06), 0.055, 0.05, M_CLOAK), "LowerArm_R")
    A(limb(p, (0.22, 0.0, 1.14), (0.30, -0.16, 0.96), 0.065, 0.055, M_BODY), "Arm_L")
    A(limb(p, (0.30, -0.16, 0.96), (0.16, -0.30, 1.04), 0.055, 0.05, M_CLOAK), "LowerArm_L")
    arc = [(-0.30, -0.46, 1.46), (-0.36, -0.52, 1.22), (-0.30, -0.46, 1.06),
           (-0.36, -0.52, 0.88), (-0.30, -0.46, 0.66)]
    for i in range(len(arc) - 1):
        A(box_between(arc[i], arc[i + 1], 0.045, 0.045, M_BOW), "Bow")
    A(box_between((-0.30, -0.46, 1.46), (-0.30, -0.46, 0.66), 0.012, 0.012, M_BOW), "Bow")
    A(box_between((0.10, 0.26, 1.10), (0.30, 0.20, 0.72), 0.13, 0.09, M_CLOAK), "Torso")
    for k in range(3):
        A(cyl(0.012, 0.22, (0.12 + k * 0.05, 0.275, 1.22 + k * 0.02), M_EYE, verts=5), "Torso")
    return p, "ChrShooter"


# =========================================================================== 弹幕塔
def build_turret():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.16, 0.27, 0.31), emit=0.20, rough=0.8)
    M_ARMOR = mat("Armor", (0.09, 0.11, 0.14), rough=0.85)
    M_CORE = mat("Core", (0.80, 0.96, 1.00), emit=2.6, rough=0.3)
    M_RING = mat("Ring", (0.35, 0.80, 0.98), emit=1.3, rough=0.4)

    A(cyl(0.62, 0.16, (0.0, 0.0, 0.08), M_ARMOR, verts=8, rot=(0, 0, math.radians(22.5)),
          bevel=0.02, angle=65), "Body")
    A(cyl(0.48, 0.12, (0.0, 0.0, 0.22), M_BODY, verts=8, rot=(0, 0, math.radians(22.5)),
          bevel=0.02, angle=65), "Body")
    A(cone(0.40, 0.16, 1.30, (0.0, 0.0, 0.93), M_BODY, verts=4), "Body")
    A(cone(0.16, 0.02, 0.22, (0.0, 0.0, 1.62), M_ARMOR, verts=4), "Body")
    for k in range(4):
        a = k * math.pi / 2
        A(box((0.09, 0.05, 0.52), (math.cos(a) * 0.30, math.sin(a) * 0.30, 0.92),
              M_RING, rot=(0, 0, a + math.pi / 2)), "Body")
    A(sph(0.20, (0.0, 0.0, 1.86), M_CORE, seg=14), "Core")
    A(torus(0.20, 0.03, (0.0, 0.0, 1.86), M_RING, rot=(math.radians(90), 0, 0), mseg=16), "Core")
    for i, (r, z, tilt) in enumerate([(0.46, 1.62, 18), (0.52, 1.86, -14), (0.44, 2.08, 24)]):
        A(torus(r, 0.035, (0.0, 0.0, z), M_RING,
                rot=(math.radians(tilt), math.radians(tilt * 0.6), 0), mseg=20, nseg=5), "Ring%d" % (i + 1))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        A(cone(0.08, 0.01, 0.26, (math.cos(a) * 0.72, math.sin(a) * 0.72, 1.70), M_ARMOR, verts=4), "Body")
    return p, "ChrTurret"


# =========================================================================== Boss 镜渊
def build_boss():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.34, 0.27, 0.56), emit=0.55, rough=0.45, metal=0.2)
    M_CORE = mat("Core", (1.00, 0.98, 1.00), emit=3.0, rough=0.25)
    M_RING = mat("Ring", (0.72, 0.58, 1.00), emit=1.5, rough=0.35)
    M_SHARD = mat("Shard", (0.72, 0.84, 1.00), emit=0.8, metal=0.6, rough=0.15)

    A(cone(0.20, 0.70, 0.80, (0.0, 0.0, 0.62), M_BODY, verts=8), "Body")
    A(cone(0.62, 0.02, 0.90, (0.0, 0.0, 1.47), M_BODY, verts=6), "Body")
    A(cone(0.02, 0.62, 0.90, (0.0, 0.0, 0.57), M_BODY, verts=6), "Body")
    A(sph(0.22, (0.0, 0.0, 1.06), M_CORE, seg=16), "Core")
    A(torus(0.24, 0.04, (0.0, 0.0, 1.06), M_RING, rot=(math.radians(90), 0, 0), mseg=18), "Core")
    for i, (r, z, tilt) in enumerate([(0.86, 1.06, 16), (1.04, 1.06, -12), (1.22, 1.06, 26)]):
        A(torus(r, 0.05, (0.0, 0.0, z), M_RING,
                rot=(math.radians(tilt), math.radians(tilt * 0.5), math.radians(i * 22)),
                mseg=24, nseg=5), "Ring%d" % (i + 1))
    for k in range(10):
        a = k * math.pi / 5
        rr = 1.30 + 0.12 * math.sin(k * 1.7)
        A(box((0.30, 0.04, 0.52), (math.cos(a) * rr, math.sin(a) * rr, 1.06 + 0.30 * math.sin(k * 2.1)),
              M_SHARD, rot=(math.radians(20 * math.sin(k)), math.radians(18), a + math.pi / 2)), "Shards")
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        A(cone(0.16, 0.01, 0.52, (math.cos(a) * 0.92, math.sin(a) * 0.92, 2.10), M_RING, verts=4), "Body")
    A(cone(0.30, 0.02, 0.60, (0.0, 0.0, 2.30), M_BODY, verts=6), "Body")
    return p, "ChrBoss"


# =========================================================================== 训练假人
def build_dummy():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.42, 0.30, 0.18), rough=0.85)
    M_ROPE = mat("Rope", (0.55, 0.45, 0.25), rough=0.9)
    M_TARGET = mat("Target", (0.78, 0.13, 0.13), rough=0.7)
    M_ARMOR = mat("Armor", (0.13, 0.11, 0.09), rough=0.9)

    A(cyl(0.30, 0.10, (0.0, 0.0, 0.05), M_ARMOR, verts=10), "Post")
    A(cyl(0.11, 1.00, (0.0, 0.0, 0.55), M_BODY, verts=10), "Post")
    A(box((0.78, 0.10, 0.10), (0.0, 0.0, 0.92), M_BODY), "Post")
    A(box((0.11, 0.11, 0.56), (0.0, 0.0, 0.72), M_BODY), "Post")
    A(sph(0.14, (0.0, 0.0, 1.14), M_BODY, seg=10), "Head")
    for z in (0.42, 0.66):
        A(torus(0.125, 0.028, (0.0, 0.0, z), M_ROPE, mseg=14, nseg=5), "Post")
    for r, mm in ((0.22, M_TARGET), (0.15, M_ARMOR), (0.085, M_TARGET)):
        A(cyl(r, 0.03, (0.0, -0.145, 0.86), mm, verts=14, rot=(math.radians(90), 0, 0)), "Target")
    A(cyl(0.11, 0.03, (0.0, -0.16, 1.14), M_ARMOR, verts=12, rot=(math.radians(90), 0, 0)), "Head")
    return p, "ChrDummy"


# =========================================================================== 合并 / 导出 / 渲染
def join(parts, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    o.data.name = name + "Mesh"
    bpy.ops.object.shade_flat()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o


def export_glb(obj, path):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_apply=True, export_yup=True)
    tris = sum(len(pl.vertices) - 2 for pl in obj.data.polygons)
    zs = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
    print("[chr] %-20s 三角=%5d 表面=%d 高=%.2fm  %.0f KB" % (
        os.path.basename(path), tris, len(obj.data.materials), max(zs) - min(zs),
        os.path.getsize(path) / 1024.0))


def setup_render():
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'
    scn.cycles.device = 'CPU'
    scn.cycles.samples = 32
    scn.cycles.use_denoising = True
    scn.render.image_settings.file_format = 'PNG'
    if scn.world is None:
        scn.world = bpy.data.worlds.new("W")
    scn.world.use_nodes = True
    bg = scn.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.020, 0.018, 0.026, 1.0)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 60
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scn.camera = cam
    tgt = bpy.data.objects.new("Tgt", None)
    bpy.context.collection.objects.link(tgt)
    tc = cam.constraints.new('TRACK_TO')
    tc.target = tgt
    tc.track_axis = 'TRACK_NEGATIVE_Z'
    tc.up_axis = 'UP_Y'
    lights = []
    for name, energy, color, rot in (("Key", 3.2, (0.88, 0.93, 1.0), (58, 0, -38)),
                                     ("Fill", 1.4, (1.0, 0.72, 0.55), (66, 0, 120)),
                                     ("Rim", 2.4, (0.65, 0.75, 1.0), (72, 0, 200))):
        d = bpy.data.lights.new(name, 'SUN')
        d.energy = energy
        d.color = color
        o = bpy.data.objects.new(name, d)
        bpy.context.collection.objects.link(o)
        o.rotation_euler = tuple(math.radians(a) for a in rot)
        lights.append(o)
    return cam, cam_data, tgt


if __name__ == "__main__":
    CHARS = [
        ("player", "chr_player.glb", build_player),
        ("rusher", "chr_rusher.glb", build_rusher),
        ("shield", "chr_shield.glb", build_shield),
        ("shooter", "chr_shooter.glb", build_shooter),
        ("turret", "chr_turret.glb", build_turret),
        ("boss", "chr_boss.glb", build_boss),
        ("dummy", "chr_dummy.glb", build_dummy),
    ]

    objs = {}
    for name, fn, builder in CHARS:
        parts, objname = builder()
        parts = [q[0] if isinstance(q, tuple) else q for q in parts]
        o = join(parts, objname)
        export_glb(o, os.path.join(OUT_DIR, fn))
        objs[name] = o

    # ---- 渲染：逐角色单人图 + 全员合影 ----
    cam, cam_data, tgt = setup_render()
    scn = bpy.context.scene

    for name, o in objs.items():
        for k, other in objs.items():
            other.hide_render = (k != name)
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        xsr = [v.x for v in vs]; ysr = [v.y for v in vs]; zsr = [v.z for v in vs]
        top = max(zsr)
        span_w = max(max(xsr) - min(xsr), max(ysr) - min(ysr)) * 0.5
        # 竖构图 640x800：垂直半视角 atan(18/60)、水平半视角 atan(18*0.8/60)
        need_h = (top - min(zsr)) * 0.5 * 1.18 / math.tan(math.atan(18.0 / 60.0))
        need_w = span_w * 1.18 / math.tan(math.atan(18.0 * 0.8 / 60.0))
        d = max(need_h, need_w) + span_w * 0.4
        cam_data.type = 'PERSP'
        cam_data.lens = 60
        cam.location = (d * 0.30, -d * 0.94, top * 0.60)
        tgt.location = (0.0, 0.0, top * 0.50)
        scn.render.resolution_x, scn.render.resolution_y = 640, 800
        scn.render.filepath = os.path.join(DOCS_DIR, "chr_%s.png" % name)
        bpy.ops.render.render(write_still=True)
        print("[chr] 渲染 docs/chr_%s.png" % name)

    # 合影：按 玩家 / 裂兵 / 铁盾卫 / 影弓手 / 弹幕塔 / 镜像Boss / 假人 排成一排
    order = ["dummy", "rusher", "shooter", "player", "shield", "turret", "boss"]
    x = -3.9
    for name in order:
        o = objs[name]
        o.hide_render = False
        o.location = (x, 0.0, 0.0)
        o.rotation_euler = (0.0, 0.0, math.radians(-18))
        x += 1.30
    cam_data.lens = 42
    cam.location = (0.2, -7.2, 1.95)
    tgt.location = (0.5, 0.0, 1.05)
    scn.render.resolution_x, scn.render.resolution_y = 1440, 810
    scn.render.filepath = os.path.join(DOCS_DIR, "chr_lineup.png")
    bpy.ops.render.render(write_still=True)
    print("[chr] 渲染 docs/chr_lineup.png")

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("[chr] 工程文件:", BLEND_OUT)
    print("[chr] 完成")
