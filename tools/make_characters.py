"""Blender 无界面脚本：生成 7 个角色模型 → GLB（v2：旋转体曲面 + 布料 + 程序化 PBR 贴图）

运行：
  python3 tools/gen_textures.py                      # 先生成贴图（albedo + normal）
  blender --background --python tools/make_characters.py

产出：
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
  · v2 做法：部件用旋转体（lathe / tube）与带褶皱的布料片，而不是方块拼接；
    每个材质挂「细节贴图 × 颜色因子」+ 法线贴图；有机部件 smooth shading，硬表面保留折边
"""
import bpy
import bmesh
import os
import math
from mathutils import Vector

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS_DIR = os.path.join(ROOT, "docs")
TEX_DIR = os.path.join(ROOT, "assets/textures")
BLEND_OUT = os.path.join(ROOT, "tools/blend/characters.blend")
for d in (OUT_DIR, DOCS_DIR, TEX_DIR, os.path.join(ROOT, "tools/blend")):
    os.makedirs(d, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


# --------------------------------------------------------------------------- 材质
def _img(kind, suffix):
    """按文件名查 bpy.data.images（脚本会多次 read_factory_settings，不能缓存 datablock 引用）"""
    path = os.path.join(TEX_DIR, "%s_%s.png" % (kind, suffix))
    if not os.path.exists(path):
        return None
    name = os.path.basename(path)
    im = bpy.data.images.get(name)
    if im is None:
        im = bpy.data.images.load(path)
        if suffix == "normal":
            im.colorspace_settings.name = 'Non-Color'
    return im


def mat(name, color, emit=0.0, metal=0.0, rough=0.6, tex=None, two_sided=False):
    """材质：颜色因子 × 细节贴图（tex=cloth/leather/metal/stone/wood/skin）+ 法线贴图"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = not two_sided
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0.0:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = (*color, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    if tex is not None:
        alb = _img(tex, "albedo")
        if alb is not None:
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = alb
            # 贴图 × 颜色因子（glTF 导出成 baseColorTexture + baseColorFactor）
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 1.0
            mix.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)
            mix.inputs[7].default_value = (*color, 1.0)
            nt.links.new(node.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        nrm = _img(tex, "normal")
        if nrm is not None:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = nrm
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.85
            nt.links.new(tn.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])
    return m


# --------------------------------------------------------------------------- 几何工具
def uvs_ready(o, scale=1.7):
    """世界尺寸立方投影 UV（按面法线选主轴，1 UV ≈ 0.6m），给贴图用"""
    me = o.data
    if len(me.uv_layers) == 0:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    for poly in me.polygons:
        n = poly.normal
        ax = 0 if abs(n.x) >= abs(n.y) and abs(n.x) >= abs(n.z) else (1 if abs(n.y) >= abs(n.z) else 2)
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            uv[li].uv = (u * scale, v * scale)
    return o


def smooth(o, on=True):
    for poly in o.data.polygons:
        poly.use_smooth = on
    return o


def _post(o, material, bevel=0.0, angle=40.0, segs=1, shade_smooth=False):
    if material is not None:
        o.data.materials.append(material)
    if bevel > 0.0:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        m = o.modifiers.new("Bevel", 'BEVEL')
        m.width = bevel
        m.segments = segs
        m.limit_method = 'ANGLE'
        m.angle_limit = math.radians(angle)
        bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(False)
    if shade_smooth:
        smooth(o, True)
    uvs_ready(o)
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


def box(size, loc, material=None, rot=(0, 0, 0), bevel=0.0, angle=40.0, segs=1, shade_smooth=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material, bevel, angle, segs, shade_smooth)


def box_between(a, b, w, t, material=None, bevel=0.0, angle=40.0, segs=1, shade_smooth=False):
    """a→b 之间的一块扁平长方体（w=宽，t=厚）"""
    a, b = Vector(a), Vector(b)
    mid = (a + b) * 0.5
    o = box((w, t, (b - a).length), mid, None, bevel=0.0)
    _orient(o, a, b)
    return _post(o, material, bevel, angle, segs, shade_smooth)


def cyl(r, d, loc, material=None, verts=16, rot=(0, 0, 0), bevel=0.0, angle=40.0, segs=2,
        shade_smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel, angle, segs, shade_smooth)


def cone(r1, r2, d, loc, material=None, verts=16, rot=(0, 0, 0), bevel=0.0, shade_smooth=True):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=d,
                                    location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel, 40.0, 1, shade_smooth)


def sph(r, loc, material=None, seg=16, scale=(1, 1, 1), shade_smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=max(8, seg // 2), location=loc)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material, 0.0, 40.0, 1, shade_smooth)


def torus(major, minor, loc, material=None, rot=(0, 0, 0), mseg=24, nseg=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=mseg,
                                     minor_segments=nseg, location=loc, rotation=rot)
    return _post(bpy.context.object, material, 0.0, 40.0, 1, True)


def _bmesh_obj(bm, material, loc=(0, 0, 0), rot=(0, 0, 0), shade_smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("part")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("part", me)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    if material is not None:
        o.data.materials.append(material)
    if shade_smooth:
        smooth(o, True)
    uvs_ready(o)
    return o


def lathe(profile, material=None, seg=16, loc=(0, 0, 0), rot=(0, 0, 0), squash=(1.0, 1.0),
          shade_smooth=True):
    """旋转体：profile = [(半径, z), …] 自下而上；squash 把截面压成椭圆（做躯干/头盔）"""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        ring = []
        for i in range(seg):
            a = math.tau * i / seg
            ring.append(bm.verts.new((math.cos(a) * r * squash[0], math.sin(a) * r * squash[1], z)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    # 封口
    if profile[0][0] > 1e-4:
        c = bm.verts.new((0.0, 0.0, profile[0][1]))
        for i in range(seg):
            bm.faces.new((c, rings[0][(i + 1) % seg], rings[0][i]))
    if profile[-1][0] > 1e-4:
        c = bm.verts.new((0.0, 0.0, profile[-1][1]))
        for i in range(seg):
            bm.faces.new((c, rings[-1][i], rings[-1][(i + 1) % seg]))
    return _bmesh_obj(bm, material, loc, rot, shade_smooth)


def tube(a, b, ra, rb, material=None, seg=12, squash=(1.0, 1.0), bulge=0.06, shade_smooth=True):
    """a→b 的锥形肢段（中段略鼓，像肌肉/护甲）"""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    rm = 0.5 * (ra + rb) * (1.0 + bulge)
    prof = [(ra * 0.86, 0.0), (ra, L * 0.16), (rm, L * 0.5), (rb, L * 0.84), (rb * 0.86, L)]
    o = lathe(prof, material, seg=seg, squash=squash, shade_smooth=shade_smooth)
    o.location = a
    _orient(o, a, b)
    return o


def cloth(w_top, w_bot, h, material=None, loc=(0, 0, 0), rot=(0, 0, 0), folds=2.5, amp=0.045,
          seg=(14, 10), curl=0.0):
    """一片带褶皱的布（面朝 -Y，自 z=0 垂到 z=-h，下摆更宽）"""
    nx, nz = seg
    bm = bmesh.new()
    grid = []
    for j in range(nz + 1):
        t = j / float(nz)
        z = -h * t
        half = (w_top * (1.0 - t) + w_bot * t) * 0.5
        row = []
        for i in range(nx + 1):
            u = i / float(nx)
            x = -half + half * 2.0 * u
            y = amp * math.sin(u * math.pi * 2.0 * folds + t * 1.6) * (0.30 + 0.70 * t)
            y += curl * t * t
            z0 = z - 0.02 * math.cos(u * math.pi * folds) * t
            row.append(bm.verts.new((x, y, z0)))
        grid.append(row)
    for j in range(nz):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    return _bmesh_obj(bm, material, loc, rot, True)


def limb(p, a, b, r1, r2, material=None, sides=12):
    """兼容旧接口：a→b 的锥形肢段"""
    return tube(a, b, r1, r2, material, seg=sides)


# =========================================================================== 玩家
def build_player():
    """玩家模型。返回 [(obj, bone_name)] —— 骨骼名用于后续刚性蒙皮（每个部件整块绑一根骨）"""
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.28, 0.62, 0.80), emit=0.16, rough=0.48, tex="cloth")
    M_ARMOR = mat("Armor", (0.075, 0.10, 0.18), rough=0.5, metal=0.4, tex="metal")
    M_CLOAK = mat("Cloak", (0.12, 0.24, 0.44), rough=0.82, tex="cloth", two_sided=True)
    M_SCARF = mat("Scarf", (0.84, 0.18, 0.28), emit=0.10, rough=0.75, tex="cloth", two_sided=True)
    M_BLADE = mat("Blade", (0.86, 0.95, 1.00), emit=1.1, metal=0.9, rough=0.16, tex="metal")
    M_SKIN = mat("Skin", (0.86, 0.76, 0.68), rough=0.55, tex="skin")
    M_LEATH = mat("Leather", (0.24, 0.16, 0.11), rough=0.7, tex="leather")

    # ---------------- 腿 / 靴
    for s, sfx in ((1, "L"), (-1, "R")):
        x = s * 0.15
        # 靴（脚尖向前 -Y）
        A(tube((x, 0.05, 0.052), (x, -0.20, 0.045), 0.082, 0.055, M_LEATH, seg=12,
               squash=(1.0, 0.66)), "Foot_" + sfx)
        A(torus(0.085, 0.022, (x, 0.005, 0.115), M_LEATH, mseg=16, nseg=6), "Foot_" + sfx)   # 靴口
        # 小腿护甲
        A(tube((s * 0.148, 0.0, 0.11), (s * 0.14, 0.0, 0.54), 0.082, 0.107, M_ARMOR, seg=12,
               squash=(1.0, 0.94)), "LowerLeg_" + sfx)
        A(sph(0.098, (s * 0.14, -0.045, 0.555), M_ARMOR, seg=14, scale=(1.0, 0.85, 0.9)), "LowerLeg_" + sfx)
        # 大腿（裤）
        A(tube((s * 0.14, 0.0, 0.56), (s * 0.14, 0.0, 0.97), 0.112, 0.142, M_BODY, seg=12), "UpperLeg_" + sfx)
        A(torus(0.115, 0.018, (s * 0.14, 0.0, 0.86), M_LEATH, mseg=16, nseg=6), "UpperLeg_" + sfx)  # 绑腿带

    # ---------------- 胯 / 腰带 / 腰包
    A(lathe([(0.15, 0.0), (0.20, 0.09), (0.19, 0.18)], M_BODY, seg=18,
            loc=(0.0, 0.0, 0.90), squash=(1.0, 0.78)), "Hips")
    A(torus(0.19, 0.030, (0.0, 0.0, 1.065), M_LEATH, mseg=20, nseg=8), "Hips")
    A(box((0.09, 0.05, 0.07), (0.0, -0.155, 1.06), M_ARMOR, bevel=0.012, segs=2, shade_smooth=True), "Hips")
    A(lathe([(0.035, 0.0), (0.055, 0.03), (0.05, 0.10), (0.03, 0.12)], M_LEATH, seg=12,
            loc=(-0.17, 0.06, 0.98)), "Hips")

    # ---------------- 躯干（腹部 + 胸廓，压扁成椭圆截面）
    A(lathe([(0.165, 0.0), (0.185, 0.08), (0.180, 0.16)], M_BODY, seg=18,
            loc=(0.0, 0.0, 1.08), squash=(1.0, 0.74)), "Spine")
    A(lathe([(0.180, 0.0), (0.222, 0.09), (0.236, 0.17), (0.188, 0.25)], M_BODY, seg=18,
            loc=(0.0, 0.0, 1.24), squash=(1.0, 0.74)), "Chest")
    # 胸甲（外层薄壳，只覆盖前面大半圈）
    A(lathe([(0.196, 0.0), (0.238, 0.075), (0.242, 0.155), (0.198, 0.225)], M_ARMOR, seg=18,
            loc=(0.0, -0.004, 1.255), squash=(1.02, 0.72)), "Chest")
    A(torus(0.055, 0.014, (0.0, -0.175, 1.42), M_ARMOR, rot=(math.radians(90), 0, 0), mseg=18), "Chest")
    A(sph(0.028, (0.0, -0.182, 1.42), M_BLADE, seg=12), "Chest")      # 胸口镜纹

    # ---------------- 手臂 / 肩甲 / 手
    for s, sfx in ((1, "L"), (-1, "R")):
        # 肩甲：半球壳 + 边沿
        A(lathe([(0.165, 0.0), (0.16, 0.045), (0.125, 0.10), (0.06, 0.135)], M_ARMOR, seg=16,
                loc=(s * 0.315, 0.0, 1.44), squash=(1.0, 0.92)), "Chest")
        A(torus(0.168, 0.016, (s * 0.315, 0.0, 1.44), M_ARMOR, mseg=20, nseg=6), "Chest")
        # 上臂（布）→ 肘 → 前臂（甲）
        A(tube((s * 0.30, 0.0, 1.42), (s * 0.405, -0.05, 1.15), 0.088, 0.076, M_BODY, seg=12), "UpperArm_" + sfx)
        A(sph(0.082, (s * 0.41, -0.055, 1.145), M_ARMOR, seg=12), "LowerArm_" + sfx)
        A(tube((s * 0.41, -0.06, 1.13), (s * 0.40, -0.20, 0.87), 0.078, 0.062, M_ARMOR, seg=12),
          "LowerArm_" + sfx)
        A(torus(0.062, 0.016, (s * 0.40, -0.205, 0.865), M_LEATH, mseg=14, nseg=6), "LowerArm_" + sfx)
        # 手 + 拇指
        A(sph(0.072, (s * 0.40, -0.235, 0.80), M_LEATH, seg=14, scale=(0.92, 1.0, 1.05)), "Hand_" + sfx)
        A(tube((s * 0.36, -0.245, 0.795), (s * 0.335, -0.285, 0.775), 0.024, 0.018, M_LEATH, seg=8),
          "Hand_" + sfx)

    # ---------------- 脖子 / 头 / 头发 / 头巾
    A(tube((0.0, 0.0, 1.43), (0.0, 0.0, 1.58), 0.072, 0.062, M_SKIN, seg=12), "Neck")
    A(lathe([(0.082, 0.0), (0.128, 0.045), (0.152, 0.12), (0.140, 0.185), (0.086, 0.235)], M_SKIN,
            seg=18, loc=(0.0, 0.0, 1.575), squash=(0.92, 0.95)), "Head")
    A(sph(0.062, (0.0, -0.075, 1.625), M_SKIN, seg=12, scale=(1.0, 0.8, 0.7)), "Head")     # 下颌
    A(cone(0.026, 0.008, 0.05, (0.0, -0.148, 1.69), M_SKIN, verts=10, rot=(math.radians(-90), 0, 0)), "Head")
    for s in (1, -1):                                                                        # 眼睛
        A(sph(0.019, (s * 0.058, -0.132, 1.725), M_ARMOR, seg=10, scale=(1.15, 0.6, 0.8)), "Head")
    # 头巾（抹额 + 结 + 飘带）
    A(torus(0.148, 0.026, (0.0, 0.004, 1.765), M_CLOAK, mseg=20, nseg=8), "Head")
    A(sph(0.038, (0.0, 0.145, 1.755), M_CLOAK, seg=12), "Head")
    A(cloth(0.07, 0.05, 0.30, M_CLOAK, loc=(0.03, 0.165, 1.73), rot=(math.radians(-16), 0, 0.3),
            folds=1.0, amp=0.018, seg=(6, 8)), "Head")
    # 头发（后脑 + 前额碎发 + 马尾）
    A(sph(0.135, (0.0, 0.035, 1.735), M_ARMOR, seg=16, scale=(1.0, 0.95, 0.95)), "Head")
    A(tube((0.0, 0.135, 1.72), (0.015, 0.30, 1.42), 0.058, 0.026, M_ARMOR, seg=12, bulge=0.16), "Head")
    A(tube((0.055, 0.115, 1.70), (0.085, 0.24, 1.50), 0.03, 0.016, M_ARMOR, seg=10), "Head")
    A(tube((-0.055, 0.115, 1.70), (-0.085, 0.235, 1.52), 0.03, 0.016, M_ARMOR, seg=10), "Head")
    for s in (1, -1):
        A(tube((s * 0.10, -0.08, 1.79), (s * 0.135, -0.115, 1.66), 0.03, 0.014, M_ARMOR, seg=10), "Head")

    # ---------------- 围巾（颈环 + 两条飘带，带褶皱）
    A(torus(0.145, 0.052, (0.0, 0.005, 1.525), M_SCARF, mseg=20, nseg=8), "Chest")
    A(cloth(0.15, 0.11, 0.62, M_SCARF, loc=(0.10, 0.16, 1.50), rot=(math.radians(-30), math.radians(6), 0.35),
            folds=1.7, amp=0.045, seg=(8, 10)), "Chest")
    A(cloth(0.13, 0.09, 0.46, M_SCARF, loc=(-0.09, 0.14, 1.47), rot=(math.radians(-24), math.radians(-8), -0.3),
            folds=1.5, amp=0.04, seg=(8, 8)), "Chest")

    # ---------------- 披风（两层：肩披 + 长披风，带褶皱）
    A(cloth(0.56, 0.70, 0.34, M_CLOAK, loc=(0.0, 0.055, 1.50), rot=(math.radians(10), 0, 0),
            folds=2.2, amp=0.032, seg=(16, 8)), "Chest")
    A(cloth(0.62, 0.96, 1.16, M_CLOAK, loc=(0.0, 0.155, 1.46), rot=(math.radians(7), 0, 0),
            folds=3.0, amp=0.058, seg=(20, 14), curl=0.05), "Chest")

    # ---------------- 刀（左手侧 +X）+ 刀鞘
    A(lathe([(0.050, 0.0), (0.058, 0.16), (0.052, 0.52), (0.038, 0.84), (0.006, 1.02)], M_BLADE,
            seg=10, loc=(0.0, 0.0, 0.0), squash=(0.20, 1.0)), "Weapon_L")
    blade = p[-1][0]
    blade.location = (0.40, -0.32, 0.82)
    _orient(blade, (0.40, -0.32, 0.82), (0.40, -1.34, 0.70))
    A(box((0.20, 0.055, 0.055), (0.40, -0.305, 0.828), M_ARMOR, bevel=0.012, segs=2,
          shade_smooth=True), "Weapon_L")
    A(tube((0.40, -0.12, 0.862), (0.40, -0.31, 0.826), 0.030, 0.030, M_LEATH, seg=10), "Weapon_L")
    for k in range(3):
        A(torus(0.032, 0.009, (0.40, -0.155 - 0.05 * k, 0.856 - 0.008 * k), M_ARMOR,
                rot=(math.radians(90), 0, 0), mseg=14, nseg=5), "Weapon_L")
    A(sph(0.036, (0.40, -0.105, 0.866), M_ARMOR, seg=12), "Weapon_L")
    # 刀鞘
    A(tube((-0.15, 0.20, 1.22), (-0.26, 0.42, 0.50), 0.048, 0.030, M_LEATH, seg=12), "Spine")
    A(torus(0.05, 0.012, (-0.152, 0.205, 1.20), M_ARMOR, rot=(math.radians(70), math.radians(20), 0),
            mseg=14, nseg=5), "Spine")
    return p, "ChrPlayer"


def build_rusher():
    """裂兵（+X 是角色左侧 → 弯刀在 _L 手）。返回 [(obj, bone)]"""
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.30, 0.075, 0.10), emit=0.35, rough=0.55, tex="cloth")
    M_CLOAK = mat("Cloak", (0.13, 0.045, 0.07), rough=0.88, tex="cloth", two_sided=True)
    M_BLADE = mat("Blade", (0.90, 0.72, 0.74), emit=0.75, metal=0.5, rough=0.28, tex="metal")
    M_EYE = mat("Eye", (1.00, 0.14, 0.12), emit=2.2, rough=0.35)

    for s, sfx in ((1, "L"), (-1, "R")):
        A(tube((s * 0.13, 0.03, 0.05), (s * 0.13, -0.17, 0.042), 0.072, 0.05, M_CLOAK, seg=10,
               squash=(1.0, 0.64)), "Foot_" + sfx)
        A(tube((s * 0.13, 0.0, 0.09), (s * 0.15, 0.03, 0.35), 0.072, 0.086, M_CLOAK, seg=10), "LowerLeg_" + sfx)
        A(tube((s * 0.15, 0.03, 0.35), (s * 0.14, 0.06, 0.68), 0.095, 0.115, M_BODY, seg=10), "UpperLeg_" + sfx)
    # 佝偻躯干
    A(lathe([(0.17, 0.0), (0.215, 0.10), (0.225, 0.22), (0.185, 0.34), (0.12, 0.42)], M_BODY, seg=16,
            loc=(0.0, 0.05, 0.70), rot=(math.radians(12), 0, 0), squash=(1.0, 0.8)), "Torso")
    # 破布斗篷（下摆撕裂感：两片错位布 + 尖角）
    A(cloth(0.46, 0.72, 0.90, M_CLOAK, loc=(0.0, 0.17, 1.06), rot=(math.radians(-8), 0, 0),
            folds=2.6, amp=0.05, seg=(16, 12)), "Torso")
    A(cloth(0.30, 0.40, 0.62, M_CLOAK, loc=(0.14, 0.10, 1.02), rot=(math.radians(-6), 0, 0.6),
            folds=1.6, amp=0.045, seg=(10, 10)), "Torso")
    # 兜帽 + 单眼 + 尖顶
    A(lathe([(0.135, 0.0), (0.145, 0.06), (0.12, 0.14), (0.06, 0.20), (0.012, 0.24)], M_CLOAK, seg=16,
            loc=(0.0, -0.04, 1.10), squash=(0.95, 1.02)), "Head")
    A(sph(0.040, (0.0, -0.175, 1.19), M_EYE, seg=12, scale=(1.4, 0.7, 0.8)), "Head")
    A(torus(0.132, 0.018, (0.0, -0.04, 1.115), M_CLOAK, mseg=18, nseg=6), "Head")
    # 手臂 + 手
    A(tube((0.23, 0.02, 1.04), (0.40, -0.13, 0.82), 0.068, 0.056, M_BODY, seg=10), "Arm_L")
    A(tube((-0.23, 0.02, 1.04), (-0.35, -0.09, 0.75), 0.068, 0.054, M_BODY, seg=10), "Arm_R")
    A(sph(0.062, (0.42, -0.155, 0.795), M_CLOAK, seg=12), "Hand_L")
    A(sph(0.058, (-0.36, -0.11, 0.72), M_CLOAK, seg=12), "Hand_R")
    # 弯刀（两段弧形旋转体）
    A(lathe([(0.045, 0.0), (0.052, 0.20), (0.044, 0.40), (0.006, 0.50)], M_BLADE, seg=8,
            squash=(0.22, 1.0)), "Weapon_L")
    seg_a = p[-1][0]
    seg_a.location = (0.46, -0.20, 0.79)
    _orient(seg_a, (0.46, -0.20, 0.79), (0.50, -0.62, 0.86))
    A(lathe([(0.042, 0.0), (0.040, 0.18), (0.030, 0.34), (0.005, 0.44)], M_BLADE, seg=8,
            squash=(0.22, 1.0)), "Weapon_L")
    seg_b = p[-1][0]
    seg_b.location = (0.50, -0.62, 0.86)
    _orient(seg_b, (0.50, -0.62, 0.86), (0.46, -1.02, 0.66))
    A(tube((0.44, -0.09, 0.78), (0.47, -0.21, 0.79), 0.028, 0.028, M_CLOAK, seg=8), "Weapon_L")
    A(box((0.14, 0.05, 0.14), (0.45, -0.19, 0.785), M_CLOAK, bevel=0.014, segs=2, shade_smooth=True), "Weapon_L")
    return p, "ChrRusher"


# =========================================================================== 铁盾卫
def build_shield():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.28, 0.34, 0.44), emit=0.18, rough=0.55, tex="metal")
    M_ARMOR = mat("Armor", (0.13, 0.17, 0.25), rough=0.55, metal=0.45, tex="metal")
    M_CLOTH = mat("Cloak", (0.16, 0.20, 0.30), rough=0.85, tex="cloth", two_sided=True)
    M_SHIELD = mat("Shield", (0.80, 0.86, 0.96), emit=0.30, metal=0.7, rough=0.3, tex="metal")
    M_BLADE = mat("Blade", (0.68, 0.72, 0.82), emit=0.30, metal=0.8, rough=0.3, tex="metal")

    for s, sfx in ((1, "L"), (-1, "R")):
        A(tube((s * 0.18, 0.04, 0.06), (s * 0.18, -0.22, 0.05), 0.098, 0.07, M_ARMOR, seg=12,
               squash=(1.0, 0.68)), "Foot_" + sfx)
        A(tube((s * 0.175, 0.0, 0.12), (s * 0.17, 0.0, 0.54), 0.105, 0.135, M_ARMOR, seg=12), "LowerLeg_" + sfx)
        A(sph(0.115, (s * 0.175, -0.05, 0.545), M_BODY, seg=14, scale=(1.0, 0.85, 0.9)), "LowerLeg_" + sfx)
        A(tube((s * 0.17, 0.0, 0.54), (s * 0.165, 0.0, 1.00), 0.132, 0.16, M_ARMOR, seg=12), "UpperLeg_" + sfx)
        A(torus(0.165, 0.022, (s * 0.165, 0.0, 0.80), M_CLOTH, mseg=16, nseg=6), "UpperLeg_" + sfx)
    # 胯 + 裙甲（布料）+ 腹甲
    A(lathe([(0.20, 0.0), (0.27, 0.10), (0.25, 0.20)], M_ARMOR, seg=18,
            loc=(0.0, 0.0, 0.94), squash=(1.0, 0.82)), "Hips")
    A(cloth(0.50, 0.62, 0.40, M_CLOTH, loc=(0.0, 0.02, 0.98), rot=(math.radians(2), 0, 0),
            folds=2.4, amp=0.03, seg=(16, 8)), "Hips")
    A(lathe([(0.25, 0.0), (0.30, 0.14), (0.31, 0.30), (0.24, 0.42), (0.16, 0.48)], M_BODY, seg=20,
            loc=(0.0, 0.0, 1.06), squash=(1.0, 0.80)), "Torso")
    A(lathe([(0.255, 0.0), (0.305, 0.12), (0.31, 0.26), (0.25, 0.36)], M_ARMOR, seg=20,
            loc=(0.0, -0.01, 1.14), squash=(1.02, 0.78)), "Torso")
    A(torus(0.30, 0.024, (0.0, 0.0, 1.50), M_ARMOR, mseg=22, nseg=6), "Torso")     # 颈甲环
    for s, sfx in ((1, "L"), (-1, "R")):
        A(lathe([(0.20, 0.0), (0.195, 0.05), (0.155, 0.115), (0.07, 0.16)], M_ARMOR, seg=16,
                loc=(s * 0.40, 0.0, 1.48), squash=(1.0, 0.92)), "Torso")
        A(torus(0.205, 0.02, (s * 0.40, 0.0, 1.48), M_ARMOR, mseg=20, nseg=6), "Torso")
        A(tube((s * 0.40, 0.0, 1.52), (s * 0.46, -0.06, 1.17), 0.115, 0.10, M_BODY, seg=12), "Arm_" + sfx)
        A(sph(0.105, (s * 0.46, -0.06, 1.16), M_ARMOR, seg=12), "Arm_" + sfx)
        A(tube((s * 0.46, -0.06, 1.15), (s * 0.44, -0.24, 0.91), 0.098, 0.085, M_ARMOR, seg=12), "LowerArm_" + sfx)
        A(sph(0.088, (s * 0.44, -0.27, 0.88), M_ARMOR, seg=12), "LowerArm_" + sfx)
    # 桶盔 + 面缝 + 顶脊
    A(lathe([(0.19, 0.0), (0.205, 0.08), (0.20, 0.24), (0.185, 0.33), (0.15, 0.40)], M_ARMOR, seg=20,
            loc=(0.0, -0.005, 1.62), squash=(0.96, 1.0)), "Head")
    A(box((0.30, 0.05, 0.052), (0.0, -0.175, 1.83), M_ARMOR, bevel=0.012, segs=2, shade_smooth=True), "Head")
    A(box((0.26, 0.045, 0.11), (0.0, -0.180, 1.76), M_BODY, bevel=0.01, segs=2, shade_smooth=True), "Head")
    A(torus(0.155, 0.02, (0.0, -0.005, 2.02), M_ARMOR, mseg=20, nseg=6), "Head")
    A(box((0.035, 0.34, 0.07), (0.0, 0.0, 2.03), M_ARMOR, bevel=0.01, segs=2, shade_smooth=True), "Head")
    for k in range(5):
        A(sph(0.016, (0.0, -0.19, 1.665 + 0.03 * k), M_ARMOR, seg=8), "Head")     # 通风孔
    # 大盾：三片带弧度的板 + 边框 + 中心盾凸
    for i, ang in enumerate((-26, 0, 26)):
        x = [-0.33, 0.0, 0.33][i]
        y = -0.60 - [0.05, 0.10, 0.05][i]
        A(box((0.38, 0.075, 1.10), (x, y, 0.90), M_SHIELD, rot=(0, 0, math.radians(ang)),
              bevel=0.018, segs=2, shade_smooth=True), "Shield")
    A(box((0.98, 0.05, 0.08), (0.0, -0.66, 1.44), M_ARMOR, bevel=0.014, segs=2, shade_smooth=True), "Shield")
    A(box((0.98, 0.05, 0.08), (0.0, -0.66, 0.36), M_ARMOR, bevel=0.014, segs=2, shade_smooth=True), "Shield")
    A(lathe([(0.16, 0.0), (0.13, 0.035), (0.075, 0.06)], M_ARMOR, seg=16, loc=(0.0, -0.70, 0.92),
            rot=(math.radians(90), 0, 0)), "Shield")
    for k in range(4):
        A(sph(0.022, (-0.42 + 0.28 * k, -0.615, 1.30), M_ARMOR, seg=8), "Shield")
        A(sph(0.022, (-0.42 + 0.28 * k, -0.615, 0.50), M_ARMOR, seg=8), "Shield")
    # 短锤
    A(tube((0.46, -0.26, 0.90), (0.52, -0.60, 0.72), 0.042, 0.036, M_ARMOR, seg=10), "Weapon_L")
    A(lathe([(0.075, 0.0), (0.09, 0.06), (0.075, 0.18), (0.05, 0.22)], M_BLADE, seg=10,
            loc=(0.52, -0.62, 0.62), rot=(math.radians(0), math.radians(0), 0)), "Weapon_L")
    return p, "ChrShield"


# =========================================================================== 影弓手
def build_shooter():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.10, 0.26, 0.19), emit=0.26, rough=0.55, tex="cloth")
    M_CLOAK = mat("Cloak", (0.065, 0.14, 0.105), rough=0.88, tex="cloth", two_sided=True)
    M_LEATH = mat("Leather", (0.22, 0.15, 0.10), rough=0.7, tex="leather")
    M_BOW = mat("Bow", (0.40, 0.28, 0.14), rough=0.6, tex="wood")
    M_EYE = mat("Eye", (0.50, 1.00, 0.72), emit=1.8, rough=0.35)

    for s, sfx in ((1, "L"), (-1, "R")):
        A(tube((s * 0.12, 0.03, 0.045), (s * 0.12, -0.18, 0.04), 0.068, 0.048, M_LEATH, seg=10,
               squash=(1.0, 0.62)), "Foot_" + sfx)
        A(tube((s * 0.12, 0.0, 0.08), (s * 0.12, 0.02, 0.50), 0.068, 0.082, M_CLOAK, seg=10), "LowerLeg_" + sfx)
        A(tube((s * 0.12, 0.02, 0.50), (s * 0.11, 0.0, 0.92), 0.088, 0.10, M_BODY, seg=10), "UpperLeg_" + sfx)
        A(torus(0.088, 0.016, (s * 0.115, 0.0, 0.70), M_LEATH, mseg=14, nseg=6), "UpperLeg_" + sfx)
    A(lathe([(0.13, 0.0), (0.175, 0.08), (0.17, 0.16)], M_BODY, seg=16, loc=(0.0, 0.0, 0.86),
            squash=(1.0, 0.78)), "Hips")
    A(lathe([(0.145, 0.0), (0.18, 0.09), (0.19, 0.22), (0.155, 0.30)], M_BODY, seg=16,
            loc=(0.0, 0.0, 0.98), squash=(1.0, 0.76)), "Torso")
    A(lathe([(0.15, 0.0), (0.19, 0.09), (0.195, 0.20), (0.16, 0.28)], M_LEATH, seg=16,
            loc=(0.0, -0.004, 1.00), squash=(1.02, 0.74)), "Torso")
    # 兜帽 + 尖顶 + 三眼
    A(lathe([(0.128, 0.0), (0.142, 0.06), (0.126, 0.15), (0.07, 0.22), (0.012, 0.27)], M_CLOAK, seg=16,
            loc=(0.0, -0.01, 1.20), squash=(0.96, 1.0)), "Head")
    for k, dz in ((0, 0.0), (1, 0.055), (-1, 0.055)):
        A(sph(0.024, (k * 0.05 if k else 0.0, -0.135, 1.31 + (0.0 if k == 0 else 0.01)), M_EYE,
              seg=10, scale=(1.3, 0.7, 0.9)), "Head")
    A(torus(0.132, 0.016, (0.0, -0.01, 1.215), M_CLOAK, mseg=18, nseg=6), "Head")
    # 披风（背后长条）
    A(cloth(0.34, 0.52, 0.86, M_CLOAK, loc=(0.0, 0.135, 1.16), rot=(math.radians(-6), 0, 0),
            folds=2.2, amp=0.045, seg=(14, 10)), "Torso")
    # 手臂
    A(tube((-0.20, 0.0, 1.12), (-0.32, -0.19, 1.04), 0.058, 0.048, M_BODY, seg=10), "Arm_R")
    A(tube((-0.32, -0.19, 1.04), (-0.30, -0.43, 1.06), 0.048, 0.040, M_LEATH, seg=10), "LowerArm_R")
    A(tube((0.20, 0.0, 1.12), (0.29, -0.15, 0.96), 0.058, 0.048, M_BODY, seg=10), "Arm_L")
    A(tube((0.29, -0.15, 0.96), (0.16, -0.29, 1.04), 0.048, 0.040, M_LEATH, seg=10), "LowerArm_L")
    A(sph(0.05, (-0.31, -0.47, 1.06), M_LEATH, seg=12), "LowerArm_R")
    A(sph(0.05, (0.13, -0.31, 1.045), M_LEATH, seg=12), "LowerArm_L")
    # 长弓（分段弧形，渐细）
    arc = [(-0.30, -0.47, 1.50), (-0.345, -0.505, 1.29), (-0.34, -0.50, 1.06),
           (-0.345, -0.505, 0.84), (-0.30, -0.47, 0.64)]
    radii = [0.016, 0.026, 0.032, 0.026, 0.016]
    for i in range(len(arc) - 1):
        A(tube(arc[i], arc[i + 1], radii[i], radii[i + 1], M_BOW, seg=8, bulge=0.0), "Bow")
    A(tube((-0.30, -0.47, 1.50), (-0.30, -0.47, 0.64), 0.006, 0.006, M_BOW, seg=6, bulge=0.0), "Bow")
    A(torus(0.028, 0.010, (-0.34, -0.50, 1.06), M_LEATH, rot=(math.radians(90), 0, 0), mseg=12, nseg=5), "Bow")
    # 箭袋 + 箭
    A(tube((0.10, 0.24, 1.14), (0.28, 0.18, 0.72), 0.062, 0.05, M_LEATH, seg=12), "Torso")
    A(torus(0.064, 0.012, (0.105, 0.238, 1.13), M_LEATH, rot=(math.radians(-20), 0, 0), mseg=14, nseg=5), "Torso")
    for k in range(3):
        A(tube((0.09 + 0.05 * k, 0.25, 1.16 + 0.02 * k), (0.10 + 0.05 * k, 0.245, 1.36 + 0.02 * k),
               0.010, 0.008, M_BOW, seg=6, bulge=0.0), "Torso")
        A(cone(0.016, 0.002, 0.05, (0.10 + 0.05 * k, 0.245, 1.385 + 0.02 * k), M_EYE, verts=6), "Torso")
    return p, "ChrShooter"


# =========================================================================== 弹幕塔
def build_turret():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.14, 0.25, 0.29), emit=0.14, rough=0.8, tex="stone")
    M_ARMOR = mat("Armor", (0.08, 0.10, 0.13), rough=0.85, metal=0.3, tex="stone")
    M_CORE = mat("Core", (0.78, 0.96, 1.00), emit=2.2, rough=0.25)
    M_RING = mat("Ring", (0.32, 0.78, 0.96), emit=1.1, rough=0.35, metal=0.5, tex="metal")

    A(lathe([(0.72, 0.0), (0.70, 0.06), (0.62, 0.14), (0.50, 0.18)], M_ARMOR, seg=8,
            loc=(0.0, 0.0, 0.0), rot=(0, 0, math.radians(22.5))), "Body")
    A(lathe([(0.50, 0.0), (0.48, 0.06), (0.40, 0.12)], M_BODY, seg=8,
            loc=(0.0, 0.0, 0.18), rot=(0, 0, math.radians(22.5))), "Body")
    A(lathe([(0.42, 0.0), (0.36, 0.34), (0.28, 0.72), (0.20, 1.02), (0.17, 1.24)], M_BODY, seg=8,
            loc=(0.0, 0.0, 0.28), rot=(0, 0, math.radians(22.5))), "Body")
    A(lathe([(0.19, 0.0), (0.12, 0.16), (0.04, 0.30)], M_ARMOR, seg=8,
            loc=(0.0, 0.0, 1.52), rot=(0, 0, math.radians(22.5))), "Body")
    # 侧棱灯（四面竖条）
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        A(box((0.07, 0.05, 0.62), (math.cos(a) * 0.33, math.sin(a) * 0.33, 0.88), M_RING,
              rot=(0, 0, a + math.pi / 2), bevel=0.012, segs=2, shade_smooth=True), "Body")
    # 核心 + 环
    A(sph(0.19, (0.0, 0.0, 1.86), M_CORE, seg=20), "Core")
    A(torus(0.20, 0.028, (0.0, 0.0, 1.86), M_RING, rot=(math.radians(90), 0, 0), mseg=24, nseg=8), "Core")
    for i, (r, z, tilt) in enumerate([(0.46, 1.60, 18), (0.53, 1.86, -14), (0.45, 2.10, 24)]):
        A(torus(r, 0.032, (0.0, 0.0, z), M_RING,
                rot=(math.radians(tilt), math.radians(tilt * 0.6), 0), mseg=28, nseg=8), "Ring%d" % (i + 1))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        A(cone(0.075, 0.008, 0.28, (math.cos(a) * 0.70, math.sin(a) * 0.70, 1.72), M_ARMOR,
               verts=6), "Body")
    return p, "ChrTurret"


# =========================================================================== Boss 镜渊
def build_boss():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.30, 0.24, 0.50), emit=0.30, rough=0.45, metal=0.35, tex="metal")
    M_CORE = mat("Core", (1.00, 0.97, 1.00), emit=2.4, rough=0.2)
    M_RING = mat("Ring", (0.68, 0.55, 0.98), emit=1.1, rough=0.3, metal=0.5, tex="metal")
    M_SHARD = mat("Shard", (0.70, 0.82, 1.00), emit=0.55, metal=0.7, rough=0.12, tex="metal", two_sided=True)

    # 上下对称的双锥体（菱形本体）
    A(lathe([(0.001, 0.0), (0.34, 0.30), (0.58, 0.62), (0.60, 0.96)], M_BODY, seg=8,
            loc=(0.0, 0.0, 0.16), rot=(0, 0, math.radians(22.5))), "Body")
    A(lathe([(0.60, 0.0), (0.55, 0.26), (0.34, 0.62), (0.001, 0.94)], M_BODY, seg=8,
            loc=(0.0, 0.0, 1.02), rot=(0, 0, math.radians(22.5))), "Body")
    for k in range(6):                                     # 棱线
        a = k * math.pi / 3
        A(tube((math.cos(a) * 0.52, math.sin(a) * 0.52, 0.44), (math.cos(a) * 0.58, math.sin(a) * 0.58, 1.06),
               0.035, 0.035, M_RING, seg=8), "Body")
        A(tube((math.cos(a) * 0.58, math.sin(a) * 0.58, 1.02), (math.cos(a) * 0.30, math.sin(a) * 0.30, 1.62),
               0.030, 0.020, M_RING, seg=8), "Body")
    # 核心眼
    A(sph(0.23, (0.0, 0.0, 1.06), M_CORE, seg=24), "Core")
    A(torus(0.25, 0.038, (0.0, 0.0, 1.06), M_RING, rot=(math.radians(90), 0, 0), mseg=28, nseg=8), "Core")
    for i, (r, z, tilt) in enumerate([(0.86, 1.06, 16), (1.05, 1.06, -12), (1.24, 1.06, 26)]):
        A(torus(r, 0.045, (0.0, 0.0, z), M_RING,
                rot=(math.radians(tilt), math.radians(tilt * 0.5), math.radians(i * 22)),
                mseg=32, nseg=8), "Ring%d" % (i + 1))
    # 悬浮镜片（旋转体薄片，朝外发散）
    for k in range(10):
        a = k * math.pi / 5
        rr = 1.30 + 0.12 * math.sin(k * 1.7)
        shard = lathe([(0.02, 0.0), (0.17, 0.14), (0.20, 0.30), (0.13, 0.44), (0.01, 0.52)], M_SHARD,
                      seg=6, squash=(0.16, 1.0))
        shard.location = (math.cos(a) * rr, math.sin(a) * rr, 1.06 + 0.30 * math.sin(k * 2.1))
        shard.rotation_euler = (math.radians(20 * math.sin(k)), math.radians(18), a + math.pi / 2)
        A(shard, "Shards")
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        A(cone(0.13, 0.008, 0.54, (math.cos(a) * 0.92, math.sin(a) * 0.92, 2.10), M_RING, verts=6), "Body")
    A(lathe([(0.26, 0.0), (0.14, 0.34), (0.005, 0.62)], M_BODY, seg=8, loc=(0.0, 0.0, 2.16),
            rot=(0, 0, math.radians(22.5))), "Body")
    return p, "ChrBoss"


# =========================================================================== 训练假人
def build_dummy():
    p = []

    def A(o, bone):
        p.append((o, bone))
        return o

    M_BODY = mat("Body", (0.42, 0.30, 0.18), rough=0.85, tex="wood")
    M_ROPE = mat("Rope", (0.55, 0.45, 0.25), rough=0.9, tex="cloth")
    M_TARGET = mat("Target", (0.74, 0.12, 0.12), rough=0.7, tex="cloth")
    M_ARMOR = mat("Armor", (0.13, 0.11, 0.09), rough=0.9, metal=0.3, tex="metal")

    A(lathe([(0.34, 0.0), (0.32, 0.05), (0.26, 0.10), (0.16, 0.14)], M_ARMOR, seg=10), "Post")
    A(lathe([(0.115, 0.0), (0.10, 0.12), (0.105, 0.52), (0.115, 0.86)], M_BODY, seg=12,
            loc=(0.0, 0.0, 0.12)), "Post")
    A(tube((-0.40, 0.0, 0.93), (0.40, 0.0, 0.93), 0.062, 0.062, M_BODY, seg=10), "Post")
    A(tube((-0.40, 0.0, 0.93), (-0.40, 0.0, 0.98), 0.07, 0.05, M_ROPE, seg=8), "Post")
    A(tube((0.40, 0.0, 0.93), (0.40, 0.0, 0.98), 0.07, 0.05, M_ROPE, seg=8), "Post")
    A(tube((0.0, 0.0, 0.86), (0.0, 0.0, 1.06), 0.10, 0.095, M_BODY, seg=10), "Post")
    A(sph(0.135, (0.0, 0.0, 1.15), M_BODY, seg=14), "Head")
    for z in (0.42, 0.68, 0.80):
        A(torus(0.108, 0.026, (0.0, 0.0, z), M_ROPE, mseg=18, nseg=6), "Post")
    for r, mm in ((0.20, M_TARGET), (0.135, M_ARMOR), (0.07, M_TARGET)):
        A(cyl(r, 0.028, (0.0, -0.115, 0.93), mm, verts=20, rot=(math.radians(90), 0, 0)), "Target")
    A(cyl(0.10, 0.028, (0.0, -0.125, 1.15), M_ARMOR, verts=16, rot=(math.radians(90), 0, 0)), "Head")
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
    scn.cycles.samples = 24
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
    for name, energy, color, rot in (("Key", 3.2, (0.88, 0.93, 1.0), (58, 0, -38)),
                                     ("Fill", 1.4, (1.0, 0.72, 0.55), (66, 0, 120)),
                                     ("Rim", 2.4, (0.65, 0.75, 1.0), (72, 0, 200))):
        d = bpy.data.lights.new(name, 'SUN')
        d.energy = energy
        d.color = color
        o = bpy.data.objects.new(name, d)
        bpy.context.collection.objects.link(o)
        o.rotation_euler = tuple(math.radians(a) for a in rot)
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
        # 关键：给这一角色的材质改名加前缀，否则下一个角色 mat("Body", …)
        # 会命中已存在的同名材质，导致所有角色共用玩家的配色（旧版就是这个 bug）
        for m in list(bpy.data.materials):
            if not m.name.startswith(name + "__"):
                m.name = name + "__" + m.name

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
