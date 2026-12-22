"""Blender 无界面脚本：多视角渲染地图预览（用于人工检查地形）

运行： blender --background --python tools/render_map_views.py
读取 tools/blend/arena_map.blend，输出 4 张图到 docs/：
  map-view-top.png     正上方正交俯视（查布局 / 对称 / 柱位）
  map-view-gate.png    东墙光门特写（查门拱是否对齐 DOOR_ZONE）
  map-view-pillar.png  石柱特写（查与碰撞体 r=0.7 h=3.0 / 发光环 y=2.4 是否贴合）
  map-view-corner.png  角楼 + 火盆 + 雉堞（查剪影与遮挡）
"""
import bpy
import os
import math

ROOT = os.path.expanduser("~/gamedev/3d-echo")
BLEND = os.path.join(ROOT, "tools/blend/arena_map.blend")
DOCS = os.path.join(ROOT, "docs")

bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene

# 第 1 层四柱布局（与 arena.gd templates[0] 一致）
pillar = bpy.data.objects["PillarModel"]
for sx in (-1, 1):
    for sy in (-1, 1):
        c = pillar.copy()
        c.data = pillar.data
        c.location = (sx * 5.5, sy * 3.2, 0.0)
        bpy.context.collection.objects.link(c)

scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = 32
scn.cycles.use_denoising = True
scn.render.image_settings.file_format = 'PNG'
scn.render.film_transparent = False
if scn.world is None:
    scn.world = bpy.data.worlds.new("W")
scn.world.use_nodes = True
scn.world.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.03, 0.06, 1.0)

cam_data = bpy.data.cameras.new("ViewCam")
cam = bpy.data.objects.new("ViewCam", cam_data)
bpy.context.collection.objects.link(cam)
scn.camera = cam

tgt = bpy.data.objects.new("ViewTarget", None)
bpy.context.collection.objects.link(tgt)
tc = cam.constraints.new('TRACK_TO')
tc.target = tgt
tc.track_axis = 'TRACK_NEGATIVE_Z'
tc.up_axis = 'UP_Y'

VIEWS = [
    # name,            cam_pos,             target,           lens, ortho, res
    ("map-view-top",    (0.0, 0.0, 30.0),   (0.0, 0.0, 0.0),  35, 31.0, (1024, 640)),
    ("map-view-gate",   (5.5, 1.6, 2.4),    (12.3, 0.0, 1.3), 32, 0.0, (960, 540)),
    ("map-view-pillar", (3.2, -4.2, 2.1),   (0.0, 0.0, 1.55), 35, 0.0, (720, 900)),
    ("map-view-corner", (-7.0, -1.0, 3.6),  (-12.6, -8.6, 2.6), 28, 0.0, (960, 540)),
]

for name, cpos, ctar, lens, ortho, res in VIEWS:
    cam.location = cpos
    tgt.location = ctar
    cam_data.type = 'ORTHO' if ortho > 0.0 else 'PERSP'
    if ortho > 0.0:
        cam_data.ortho_scale = ortho
    else:
        cam_data.lens = lens
    scn.render.resolution_x, scn.render.resolution_y = res
    scn.render.filepath = os.path.join(DOCS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[views] %s -> %s" % (name, scn.render.filepath))
print("[views] 完成")
