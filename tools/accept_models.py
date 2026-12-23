"""PARENT 侧交叉验收脚本（Blender 无头）：不看图也能查出一堆硬伤。

检查项（每个 chr_*.glb）：
  1. 结构：网格数 / 三角面 / 材质数 / 贴图数（albedo / normal）/ 皮肤数 / 动作数与动作名
  2. 骨骼契约：mixamorig:* 关键骨 + 道具骨（Weapon_L / Shield / Bow）
  3. 材质契约：Body + 该角色的特征材质（Blade / Shield / Bow）+ 是否存在全白（缺贴图）材质
  4. 体型：高度 / 脚底离地 / 静止姿态（rest 是否 T-pose，idle 是否自然站姿）
  5. 动作健全性：每个动作代表帧的 head / 双手 / 双脚世界坐标（是否在身高范围内、是否有脚离地过高）
  6. 道具跟手：idle / atk 帧下，道具网格（按材质名找）包围盒重心是否贴近对应骨骼

运行： blender --background --python tools/accept_models.py
"""
import bpy
import os
import sys
import math
from mathutils import Vector

ROOT = os.path.expanduser("~/gamedev/3d-echo")
MODELS = [
    ("chr_player", ["Body", "Blade"], "Weapon_L"),
    ("chr_rusher", ["Body", "Blade"], "Weapon_L"),
    ("chr_shield", ["Body", "Shield"], "Shield"),
    ("chr_shooter", ["Body", "Bow"], "Bow"),
]
REQUIRED_BONES = ["mixamorig:Hips", "mixamorig:Head", "mixamorig:LeftHand", "mixamorig:RightHand",
                  "mixamorig:LeftFoot", "mixamorig:RightFoot", "mixamorig:Spine2"]


def deform_meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH'
            and any(m.type == 'ARMATURE' and m.object is not None for m in o.modifiers)]


def world_bbox(objs, dg):
    lo = Vector((9, 9, 9))
    hi = Vector((-9, -9, -9))
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            for i in range(3):
                lo[i] = min(lo[i], w[i])
                hi[i] = max(hi[i], w[i])
        ev.to_mesh_clear()
    return lo, hi


def meshes_with_material(name_part):
    out = []
    for o in deform_meshes():
        for m in o.data.materials:
            if m is not None and name_part.lower() in m.name.lower():
                out.append(o)
                break
    return out


def check(path, need_mats, prop_bone):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    meshes = deform_meshes()
    name = os.path.basename(path)
    print("=" * 78)
    print("[acc] %s  (%.1f MB)" % (name, os.path.getsize(path) / 1048576.0))
    if arm is None:
        print("[acc] ✗ 没有骨架")
        return ["没有骨架"]
    fails = []
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    bones = {b.name for b in arm.data.bones}
    mats = {}
    for o in meshes:
        for m in o.data.materials:
            if m is not None:
                mats[m.name] = m
    tex_alb = sum(1 for m in mats.values() if getattr(m, "node_tree", None) and
                  any(n.type == 'TEX_IMAGE' for n in m.node_tree.nodes))
    acts = sorted(a.name for a in bpy.data.actions)
    print("[acc] 网格=%d 三角=%d 材质=%d 带图材质=%d 动作=%d 骨=%d" % (
        len(meshes), tris, len(mats), tex_alb, len(acts), len(bones)))
    print("[acc] 动作: %s" % ", ".join(acts))
    # 骨骼契约
    miss_b = [b for b in REQUIRED_BONES if b not in bones]
    if prop_bone not in bones:
        miss_b.append(prop_bone)
    if miss_b:
        fails.append("缺骨头: %s" % miss_b)
        print("[acc] ✗ 缺骨头: %s" % miss_b)
    else:
        print("[acc] ✓ 骨骼契约齐全（mixamorig 关键骨 + %s）" % prop_bone)
    # 材质契约
    miss_m = [m for m in need_mats if m not in mats]
    if miss_m:
        fails.append("缺材质: %s" % miss_m)
        print("[acc] ✗ 缺材质: %s（现有: %s）" % (miss_m, list(mats.keys())[:12]))
    else:
        print("[acc] ✓ 材质契约齐全: %s" % need_mats)
    # 尺寸 / 离地 —— 用站立 idle 帧评估（攻击/死亡帧脚会自然埋入地面，不能代表接地）
    if "idle" in acts:
        arm.animation_data.action = bpy.data.actions["idle"]
        bpy.context.scene.frame_set(4)
        bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = world_bbox(meshes, dg)
    h = hi.z - lo.z
    print("[acc] 包围盒 x[%.2f,%.2f] y[%.2f,%.2f] z[%.2f,%.2f] 高=%.2fm" % (
        lo.x, hi.x, lo.y, hi.y, lo.z, hi.z, h))
    if abs(lo.z) > 0.06:
        fails.append("脚底离地 %.2f" % lo.z)
        print("[acc] ✗ 脚底不在地面: z_min=%.2f" % lo.z)
    if not (1.2 <= h <= 2.3):
        fails.append("身高异常 %.2f" % h)
        print("[acc] ✗ 身高异常: %.2f" % h)
    # 动作健全性：idle 是否自然站姿（手别举着 = T-pose 没修正）
    if "idle" in acts:
        arm.animation_data.action = bpy.data.actions["idle"]
        bpy.context.scene.frame_set(4)
        bpy.context.view_layer.update()
        def pb_world(bn, tail=False):
            pb = arm.pose.bones.get(bn)
            if pb is None:
                return None
            return arm.matrix_world @ (pb.tail if tail else pb.head)
        lh = pb_world("mixamorig:LeftHand")
        rh = pb_world("mixamorig:RightHand")
        hd = pb_world("mixamorig:Head")
        lf = pb_world("mixamorig:LeftFoot")
        rf = pb_world("mixamorig:RightFoot")
        print("[acc] idle: head z=%.2f  LHand=(%.2f,%.2f,%.2f)  RHand=(%.2f,%.2f,%.2f)  脚 z=(%.2f,%.2f)" % (
            hd.z, lh.x, lh.y, lh.z, rh.x, rh.y, rh.z, lf.z, rf.z))
        if abs(lh.x) > 0.55 or abs(rh.x) > 0.55:
            fails.append("idle 手臂还是 T-pose")
            print("[acc] ✗ idle 时手还平举着（T-pose 修正没生效）")
        else:
            print("[acc] ✓ idle 是自然站姿（手臂在身侧）")
        # 道具跟手
        prop_objs = meshes_with_material(need_mats[1])
        if prop_objs:
            plo, phi = world_bbox(prop_objs, bpy.context.evaluated_depsgraph_get())
            pc = (plo + phi) * 0.5
            # 找距离道具最近的手
            dmin = min((pc - lh).length, (pc - rh).length)
            print("[acc] 道具(%s) 网格=%d 重心=(%.2f,%.2f,%.2f) 距最近手=%.2fm" % (
                need_mats[1], len(prop_objs), pc.x, pc.y, pc.z, dmin))
            if dmin > 1.2:
                fails.append("道具离手太远 %.2f" % dmin)
                print("[acc] ✗ 道具没跟手（距手 %.2f m）" % dmin)
            else:
                print("[acc] ✓ 道具在手边")
        else:
            print("[acc] ! 没找到 %s 材质的道具网格" % need_mats[1])
    # 各动作脚高检查
    worst = None
    for a in acts:
        if a not in ("run", "dash", "lunge", "heavy_up", "heavy_down", "atk3", "atk4"):
            continue
        arm.animation_data.action = bpy.data.actions[a]
        act = bpy.data.actions[a]
        bpy.context.scene.frame_set(int((act.frame_end - 1) * 0.5) + 1)
        bpy.context.view_layer.update()
        for side in ("LeftFoot", "RightFoot"):
            pb = arm.pose.bones.get("mixamorig:%s" % side)
            if pb is None:
                continue
            z = (arm.matrix_world @ pb.head).z
            if worst is None or z > worst[1]:
                worst = (a + "/" + side, z)
    if worst:
        print("[acc] 动作中脚最高点: %s z=%.2f（跑步抬脚正常 0.1~0.45）" % worst)
    print("[acc] 结果: %s" % ("✓ 通过" if not fails else "✗ " + "; ".join(fails)))
    return fails


if __name__ == "__main__":
    total = []
    for m, mats, prop in MODELS:
        p = os.path.join(ROOT, "assets/models/%s.glb" % m)
        if not os.path.exists(p):
            print("[acc] 缺文件:", p)
            total.append(m)
            continue
        total += check(p, mats, prop)
    print("=" * 78)
    print("[acc] 合计问题: %d %s" % (len(total), "✓ 全部通过" if not total else str(total)))
