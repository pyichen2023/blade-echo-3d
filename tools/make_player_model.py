"""Blender 无界面脚本：生成低模剑客角色 → 导出 GLB 给 Godot 用
运行： blender --background --python tools/make_player_model.py
"""
import bpy, os, math

OUT = os.path.expanduser("~/gamedev/3d-echo/assets/models/player.glb")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, color, emit=0.0, metal=0.0, rough=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit > 0.0:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m

M_BODY = mat("Body", (0.35, 0.82, 0.95), emit=0.35, rough=0.4)
M_DARK = mat("Dark", (0.10, 0.16, 0.28), rough=0.6)
M_CLOAK = mat("Cloak", (0.16, 0.32, 0.55), rough=0.75)
M_SCARF = mat("Scarf", (0.95, 0.30, 0.42), emit=0.25, rough=0.7)
M_BLADE = mat("Blade", (0.90, 0.98, 1.0), emit=1.6, metal=0.8, rough=0.2)
M_SKIN = mat("Skin", (0.92, 0.86, 0.78), rough=0.6)

parts = []

def cyl(r, d, loc, material, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.data.materials.append(material)
    parts.append(o)
    return o

def sph(r, loc, material, seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=8, location=loc)
    o = bpy.context.active_object
    o.data.materials.append(material)
    parts.append(o)
    return o

def cone(r1, r2, d, loc, material, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.data.materials.append(material)
    parts.append(o)
    return o

def box(scale, loc, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = scale
    o.data.materials.append(material)
    parts.append(o)
    return o

# ---- 角色（Blender Z 向上，面向 -Y，导出后对应 Godot +Z 朝前）----
# 腿
box((0.16, 0.18, 0.52), (0.14, 0.0, 0.26), M_DARK)
box((0.16, 0.18, 0.52), (-0.14, 0.0, 0.26), M_DARK)
# 胯 + 躯干
box((0.42, 0.26, 0.22), (0.0, 0.0, 0.60), M_DARK)
cyl(0.24, 0.62, (0.0, 0.0, 1.00), M_BODY, verts=14)
# 肩甲（两个小盒）
box((0.18, 0.24, 0.16), (0.30, 0.0, 1.24), M_DARK)
box((0.18, 0.24, 0.16), (-0.30, 0.0, 1.24), M_DARK)
# 头
sph(0.185, (0.0, -0.01, 1.44), M_SKIN)
# 头巾/发
cone(0.20, 0.10, 0.16, (0.0, 0.02, 1.56), M_CLOAK, verts=12)
# 围巾（脖子上的红环 + 两条飘带）
bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.055, location=(0.0, 0.02, 1.30))
o = bpy.context.active_object; o.data.materials.append(M_SCARF); parts.append(o)
box((0.09, 0.55, 0.10), (0.17, 0.34, 1.26), M_SCARF, rot=(math.radians(18), 0, 0))
box((0.07, 0.42, 0.08), (-0.16, 0.28, 1.22), M_SCARF, rot=(math.radians(28), 0, 0))
# 披风（锥形，从背后垂下）
cone(0.46, 0.20, 1.05, (0.0, 0.22, 0.95), M_CLOAK, rot=(math.radians(-9), 0, 0), verts=14)
# 手臂
cyl(0.085, 0.42, (0.34, -0.12, 1.06), M_BODY, rot=(math.radians(35), 0, 0))
cyl(0.085, 0.42, (-0.34, 0.06, 1.04), M_BODY, rot=(math.radians(-20), 0, 0))
# 刀：刀身 + 护手 + 刀柄（朝前 -Y，右手侧）
box((0.055, 1.05, 0.11), (0.40, -0.62, 0.98), M_BLADE, rot=(math.radians(-14), 0, 0))
box((0.16, 0.05, 0.22), (0.40, -0.16, 0.90), M_DARK, rot=(math.radians(-14), 0, 0))
cyl(0.045, 0.26, (0.40, 0.02, 0.86), M_DARK, rot=(math.radians(76), 0, 0), verts=8)
# 刀鞘（背后）
box((0.07, 0.14, 0.62), (-0.18, 0.30, 1.02), M_DARK, rot=(math.radians(20), math.radians(12), 0))

# ---- 合并为一个对象 ----
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
model = bpy.context.active_object
model.name = "PlayerModel"
model.data.name = "PlayerModelMesh"
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
bpy.ops.object.shade_flat()

# 输出信息 + 导出
print("[blender] 顶点数:", len(model.data.vertices), " 面数:", len(model.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True)
print("[blender] 已导出:", OUT, os.path.getsize(OUT), "bytes")
BLEND = os.path.expanduser("~/gamedev/3d-echo/tools/blend/" + os.path.basename(OUT).replace(".glb", ".blend"))
os.makedirs(os.path.dirname(BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("[blender] 工程文件:", BLEND)
