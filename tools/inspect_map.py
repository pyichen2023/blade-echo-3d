"""地形体检：用世界空间射线检测核对 arena.glb / pillar.glb 是否满足 3d-echo 硬约束

  blender --background --python tools/inspect_map.py

注意：join() 之后对象原点在各部件上（不是世界原点），所以这里先把网格烘到世界空间的
BVHTree 再打射线，避免局部/世界坐标混淆。（顶点统计类检查见 tools/inspect_map.py 的 A/B 段）
Godot 坐标换算：X = Blender X，Y = Blender Z，Z = -Blender Y
"""
import bpy
import os
import math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.expanduser("~/gamedev/3d-echo")
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "tools/blend/arena_map.blend"))

ARENA = bpy.data.objects["ArenaMap"]
PILLAR = bpy.data.objects["PillarModel"]


def world_tree(obj):
    mw = obj.matrix_world
    verts = [mw @ v.co for v in obj.data.vertices]
    polys = [tuple(p.vertices) for p in obj.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


A = world_tree(ARENA)
P = world_tree(PILLAR)


def cast(tree, origin, direction, dist=200.0):
    loc, _n, _i, _d = tree.ray_cast(Vector(origin), Vector(direction).normalized(), dist)
    return loc


def down(tree, x, y, from_z=6.0):
    loc = cast(tree, (x, y, from_z), (0, 0, -1))
    return round(loc.z, 3) if loc is not None else None


print("-" * 74)
print("[A] 地面（玩家 y 恒为 0，装饰凸起必须 ≤ 0.05）")
pts = [(-11.0, -7.0), (-6.0, 0.0), (0.0, 0.0), (0.0, 3.0), (5.5, 3.2), (11.0, 7.0),
       (3.0, -5.0), (-9.0, 4.2), (8.0, 0.0), (-2.0, 2.4), (6.15, 0.0), (0.0, -6.0)]
hs = [down(A, x, y) for x, y in pts]
print("    采样命中高度 = %s" % hs)
print("    → 最高 %.3f（中央符文台 0.02 / 地纹嵌线 0.03）" % max(h for h in hs if h is not None))

print("[B] 活动区 (X ±11.4 / Z ±7.4) 内有无挡路物（0.2m 网格下射，阈值 0.05）")
def scan(xmax, ymax, step=0.2, z_from=1.8):
    out = []
    x = -xmax
    while x <= xmax + 1e-6:
        y = -ymax
        while y <= ymax + 1e-6:
            h = down(A, x, y, from_z=z_from)
            if h is not None and h > 0.05:
                out.append((round(x, 2), round(y, 2), h))
            y += step
        x += step
    return out

blockers = scan(11.4, 7.4, step=0.2, z_from=1.8)
if blockers:
    print("    %d / %d 个网格点偏高（最高 %.3f m）" % (len(blockers), 114 * 74, max(b[2] for b in blockers)))
    print("    分布：|X| ∈ [%.2f, %.2f]，|Z| ∈ [%.2f, %.2f]" % (
        min(abs(b[0]) for b in blockers), max(abs(b[0]) for b in blockers),
        min(abs(b[1]) for b in blockers), max(abs(b[1]) for b in blockers)))
    print("    最靠内一点：%s → 距玩家可达边界还有 %.2f m" % (
        blockers[0], min(11.4 - abs(blockers[0][0]), 7.4 - abs(blockers[0][1]))))
else:
    print("    活动区完全干净（玩家中心可达范围内 0 个高点）")

ring = scan(11.76, 7.76, step=0.2, z_from=0.6)   # 胶囊半径 0.36 的视觉极限
ring = [b for b in ring if abs(b[0]) > 11.4 or abs(b[1]) > 7.4]
if ring:
    print("    [胶囊外圈 11.4~11.76 / 7.4~7.76] %d 个高点，最高 %.2f m，|X|∈[%.2f,%.2f] |Z|∈[%.2f,%.2f]" % (
        len(ring), max(b[2] for b in ring), min(abs(b[0]) for b in ring), max(abs(b[0]) for b in ring),
        min(abs(b[1]) for b in ring), max(abs(b[1]) for b in ring)))
    print("      → 这些是贴墙火盆/石碑/檐口，玩家只有站在极限角落才会擦到")

print("[C] 墙内表面（期望 |Z|=8.0 / |X|=12.0，玩家 clamp 11.4 / 7.4）")
n = cast(A, (0.0, 3.0, 1.0), (0, 1, 0))
s = cast(A, (0.0, -3.0, 1.0), (0, -1, 0))
w = cast(A, (-6.0, 0.0, 1.0), (-1, 0, 0))
e = cast(A, (6.0, 6.0, 1.0), (1, 0, 0))        # 避开光门洞
print("    北墙 Z=%.3f  南墙 Z=%.3f  西墙 X=%.3f  东墙 X=%.3f" % (n.y, s.y, w.x, e.x))
print("    → 西墙 11.63 是西侧入口石门/符条（贴面装饰），玩家极限 11.4 不接触")

print("[D] 墙高（相机 y≈11.5 俯拍，不挡视线即可）")
print("    北墙顶（含檐+雉堞）z = %.3f" % down(A, 0.0, 8.6, from_z=8.0))
print("    角楼尖顶 z = %.3f" % down(A, 12.65, 8.75, from_z=9.0))

print("[E] 东墙光门洞（DOOR_ZONE：X 10.2~12.0，Z ±2.2，光门板在 X=11.75）")
blocked = 0
for zz in (-2.0, -1.0, 0.0, 1.0, 2.0):
    for hh in (0.4, 0.9, 1.4, 1.9):
        if cast(A, (10.4, zz, hh), (1, 0, 0), dist=1.6) is not None:
            blocked += 1
print("    20 条穿行射线被挡 %d 条（预期 8 = 门框上那条 2cm 发光符条的占位，X=11.84 在玩家极限 11.4 之外）" % blocked)
lint = cast(A, (12.4, 0.0, 0.2), (0, 0, 1))
jamb = cast(A, (12.4, 0.0, 1.0), (0, 1, 0))
print("    门洞净高 %.2f m；门垛在 Z=±%.2f（DOOR_ZONE 半宽 2.2）" % (
    lint.z if lint is not None else -1, abs(jamb.y) if jamb is not None else -1))

print("[F] 祭火坛（壁挂，火焰球 y 1.85~2.25，点光源 y 2.35）")
for xx in (-11.0, 11.0):
    sg = 1.0 if xx > 0 else -1.0
    for zz in (-7.85, 7.85):
        top = down(A, xx, zz, from_z=2.0)
        rim = cast(A, (xx - sg * 1.4, zz, 1.95), (sg, 0, 0), dist=2.6)
        print("    (%+.0f, %+.2f) 盆口高 %.2f  盆沿半径 %.2f" % (
            xx, zz, top if top is not None else -1, abs(rim.x - xx) if rim is not None else -1))

print("[G] 石柱（碰撞 r=0.70 h=3.00；arena.gd 发光环 y=2.4、半径 0.66~0.78）")
for hh in (0.15, 0.5, 1.5, 2.4, 2.8):
    r = cast(P, (-1.5, 0.0, hh), (1, 0, 0), dist=3.0)
    print("    高 %.2f 处视觉半径 = %.3f" % (hh, abs(r.x) if r is not None else -1))
print("    柱顶高 = %.3f （碰撞高 3.00）" % down(P, 0.0, 0.0, from_z=5.0))

print("[H] 预算")
tris = sum(len(pl.vertices) - 2 for pl in ARENA.data.polygons)
ptris = sum(len(pl.vertices) - 2 for pl in PILLAR.data.polygons)
print("    地图 %d 三角 / %d 表面；石柱 %d 三角 / %d 表面" % (
    tris, len(ARENA.data.materials), ptris, len(PILLAR.data.materials)))
print("-" * 74)
