"""Blender 无界面脚本：玛雅神殿 · 猩红恐怖 风格竞技场 + 石柱 → GLB

运行：  blender --background --python tools/make_arena_map.py

输出：
  assets/models/arena.glb       场地（地砖/裂缝/血池/祭坛/神庙墙/浮雕/羽蛇头/角楼金字塔/远景金字塔）
  assets/models/pillar.glb      石柱（带玛雅浮雕 + 猩红符文环）
  tools/blend/arena_map.blend   工程文件（res:// 外，带 .gdignore）
  docs/map-arena-preview.png    渲染预览（Cycles CPU）

美术方向：玛雅文明 + 猩红恐怖
  · 墙 = talud-tablero（斜基座 + 浮雕板）：斜基座 / 竖向石板带凹框浮雕 / 阶梯回纹檐口
  · 入口东门 = 叠涩拱（corbel arch）+ 两侧羽蛇（Kukulkan）头
  · 四角 = 阶梯金字塔小神庙；北面远处 = 主神殿阶梯金字塔（雾中剪影）
  · 祭火坛（incensario）、黑曜石刃、血池、从中央祭坛放射的血槽
  · 配色：玄武岩灰 + 石灰岩灰白 + 猩红自发光 + 黑曜石黑；玩家仍为冷青色（冷暖对立）

硬约束（不可改，来自 3d-echo 现有代码）：
  场地内半尺寸 12 / 8；玩家活动 ±11.4 / ±7.4（胶囊半径 0.36 → 视觉极限 ±11.76 / ±7.76）
  墙内表面贴 ±12 / ±8；地面装饰凸起 ≤ 0.05；光门在东墙 |Z|<2.2，净高 2.2
  火把在 (±11, ±7.85)，火焰球 y=1.1，点光源 y=1.4
坐标系：Blender Z 向上；export_yup=True → Godot X=Blender X, Y=Blender Z, Z=-Blender Y
"""
import bpy
import os
import math
import random
from mathutils import Vector

# --------------------------------------------------------------------------- 常量
HX, HY = 12.0, 8.0
WALL_T = 0.8
WALL_H = 2.5          # tablero 顶（不含檐口/回纹）
FLOOR_HX, FLOOR_HY = 14.0, 10.0
FLOOR_T = 0.5
GATE_HALF = 2.2
TALUD_H = 1.05
TALUD_IN = 0.18       # 斜基座向场内的最大凸出（玩家视觉极限 11.76，墙面 12.0）
MY = 1.0              # Maya 单位缩放（几何都按 1.0 写）

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS_DIR = os.path.join(ROOT, "docs")
ARENA_GLB = os.path.join(OUT_DIR, "arena.glb")
PILLAR_GLB = os.path.join(OUT_DIR, "pillar.glb")
BLEND_OUT = os.path.join(ROOT, "tools/blend/arena_map.blend")
PREVIEW_PNG = os.path.join(DOCS_DIR, "map-arena-preview.png")

for d in (OUT_DIR, DOCS_DIR, os.path.join(ROOT, "tools/blend")):
    os.makedirs(d, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(11)


# --------------------------------------------------------------------------- 材质
def mat(name, color, emit=0.0, metal=0.0, rough=0.85):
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


M_SOIL = mat("StoneSoil", (0.030, 0.026, 0.030), rough=0.95)      # 砖缝底色（玄武岩）
M_TILE_A = mat("TileA", (0.098, 0.088, 0.086), rough=0.88)        # 地砖：偏暖灰
M_TILE_B = mat("TileB", (0.068, 0.062, 0.066), rough=0.92)        # 地砖：偏冷暗
M_STONE = mat("Stone", (0.135, 0.115, 0.112), rough=0.86)         # 墙 / 神庙
M_TRIM = mat("StoneTrim", (0.235, 0.205, 0.185), rough=0.72)      # 石灰岩浅色：檐口/浮雕框
M_DARK = mat("StoneDark", (0.052, 0.044, 0.048), rough=0.93)      # 凹槽 / 阴影
M_BLOOD = mat("Blood", (0.185, 0.016, 0.020), rough=0.22, metal=0.15)   # 干血 / 血池（高光湿感）
M_GLOW = mat("GlowRed", (1.00, 0.14, 0.10), emit=3.2, rough=0.4)  # 猩红符文（自发光）
M_GLOW_DIM = mat("GlyphRed", (0.70, 0.08, 0.07), emit=1.5, rough=0.5)   # 墙面浮雕微光
M_EMBER = mat("Ember", (1.00, 0.42, 0.12), emit=3.4, rough=0.5)   # 祭火
M_OBSID = mat("Obsidian", (0.022, 0.020, 0.028), rough=0.14, metal=0.5)  # 黑曜石


# --------------------------------------------------------------------------- 几何工具
def _post(o, material, bevel=0.0, seg=2, angle=40.0):
    if material is not None:
        o.data.materials.append(material)
    if bevel > 0.0:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        m = o.modifiers.new("Bevel", 'BEVEL')
        m.width = bevel
        m.segments = seg
        m.limit_method = 'ANGLE'
        m.angle_limit = math.radians(angle)
        bpy.ops.object.modifier_apply(modifier=m.name)
        o.select_set(False)
    return o


def box(size, loc, material=None, rot=(0, 0, 0), bevel=0.0, seg=1, angle=40.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material, bevel, seg, angle)


def cyl(r, d, loc, material=None, verts=12, rot=(0, 0, 0), bevel=0.0, angle=40.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d,
                                        location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel, 2, angle)


def cone(r1, r2, d, loc, material=None, verts=12, rot=(0, 0, 0), bevel=0.0, angle=40.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=d,
                                    location=loc, rotation=rot)
    return _post(bpy.context.object, material, bevel, 2, angle)


def sph(r, loc, material=None, seg=12, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=max(6, seg // 2),
                                         location=loc)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _post(o, material)


def torus(major, minor, loc, material=None, rot=(0, 0, 0), mseg=32, nseg=6):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=mseg, minor_segments=nseg,
                                     location=loc, rotation=rot)
    return _post(bpy.context.object, material)


def extrude(profile, axis, a0, a1, material=None, name="Extrude"):
    """把 (u,v) 二维轮廓沿 axis 拉伸成棱柱。axis='x' → (u,v)=(y,z)；axis='y' → (u,v)=(x,z)"""
    n = len(profile)
    verts = []
    for a in (a0, a1):
        for (u, v) in profile:
            verts.append((a, u, v) if axis == 'x' else (u, a, v))
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if material is not None:
        me.materials.append(material)
    return o


def flat_poly(pts, z, material=None, name="Poly"):
    """水平多边形面片（血池 / 符文片）"""
    verts = [(x, y, z) for (x, y) in pts]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [list(range(len(pts)))])
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if material is not None:
        me.materials.append(material)
    return o


# =========================================================================== 地面
# ---------------------------------------------------------------- 高度场（与 world/terrain.gd 一致）
LEVEL1_Y = 0.6
LEVEL2_Y = 1.2
L1_HX, L1_HZ = 6.8, 4.2
L1_RAMP_X, L1_RAMP_Z = 1.9, 1.5
L2_HX, L2_HZ = 2.6, 2.0
L2_RAMP_X, L2_RAMP_Z = 1.3, 1.1
STEP = 0.1


def smooth_height(x, z):
    """连续高度：L0 地面 0 / L1 平台 0.6 / L2 祭坛台 1.2，四周坡道带"""
    ax, az = abs(x), abs(z)
    in_l1 = ax <= L1_HX and az <= L1_HZ
    y = LEVEL1_Y
    if not in_l1:
        tx = min(max((L1_HX + L1_RAMP_X - ax) / L1_RAMP_X, 0.0), 1.0)
        tz = min(max((L1_HZ + L1_RAMP_Z - az) / L1_RAMP_Z, 0.0), 1.0)
        y = LEVEL1_Y * min(tx, tz)
    if ax <= L2_HX and az <= L2_HZ:
        y = LEVEL2_Y
    elif in_l1:
        sx = min(max((L2_HX + L2_RAMP_X - ax) / L2_RAMP_X, 0.0), 1.0)
        sz = min(max((L2_HZ + L2_RAMP_Z - az) / L2_RAMP_Z, 0.0), 1.0)
        y = LEVEL1_Y + (LEVEL2_Y - LEVEL1_Y) * min(sx, sz)
    return y


def height_at(bx, by):
    """台阶化高度；注意 Blender 的 y = -Godot z，函数对 |z| 对称所以直接传 by"""
    v = smooth_height(bx, by)
    return round(v / STEP) * STEP


def build_floor(p):
    # ---- 基底（砖缝露出的深色玄武岩）----
    p.append(box((FLOOR_HX * 2, FLOOR_HY * 2, FLOOR_T), (0, 0, -FLOOR_T / 2), M_SOIL,
                 bevel=0.06, seg=2))

    # ---- 地砖：抖动网格，按高度场抬到三级台地（台阶自动出现在坡道带）----
    xs = [-HX]
    while xs[-1] < HX - 0.62:
        xs.append(min(HX, xs[-1] + random.uniform(0.95, 1.25)))
    ys = [-HY]
    while ys[-1] < HY - 0.62:
        ys.append(min(HY, ys[-1] + random.uniform(0.95, 1.25)))
    gap = 0.038
    n_tiles = 0
    TILE_T = 0.34                     # 加厚：把台阶立面的缝隙挡住
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx = (xs[i] + xs[i + 1]) * 0.5
            cy = (ys[j] + ys[j + 1]) * 0.5
            w = xs[i + 1] - xs[i] - gap
            h = ys[j + 1] - ys[j] - gap
            base = height_at(cx, cy)
            r = random.random()
            mat_t = M_TILE_A if random.random() < 0.55 else M_TILE_B
            dz = random.choice([0.0, 0.006, 0.012, 0.018])
            if r < 0.04:                                   # 缺砖
                continue
            if r < 0.04 + 0.12:                            # 裂砖
                ang = math.radians(random.uniform(-28, 28))
                cut = random.uniform(0.35, 0.62)
                w1, w2 = w * cut - 0.03, w * (1.0 - cut) - 0.03
                ca, sa = math.cos(ang), math.sin(ang)
                p.append(box((w1, h, TILE_T),
                             (cx - (w * cut) * 0.5 * ca, cy - (w * cut) * 0.5 * sa,
                              base + dz - TILE_T * 0.5), mat_t, rot=(0, 0, ang)))
                p.append(box((w2, h, TILE_T),
                             (cx + (w * (1 - cut)) * 0.5 * ca, cy + (w * (1 - cut)) * 0.5 * sa,
                              base + dz - TILE_T * 0.5), mat_t, rot=(0, 0, ang)))
                n_tiles += 2
                continue
            if r < 0.04 + 0.12 + 0.05:                     # 翘砖
                p.append(box((w, h, TILE_T), (cx, cy, base + dz - TILE_T * 0.5), mat_t,
                             rot=(math.radians(random.uniform(-1.0, 1.0)),
                                  math.radians(random.uniform(-1.0, 1.0)),
                                  math.radians(random.uniform(-1.2, 1.2)))))
                n_tiles += 1
                continue
            p.append(box((w, h, TILE_T), (cx, cy, base + dz - TILE_T * 0.5), mat_t,
                         rot=(0, 0, math.radians(random.uniform(-0.7, 0.7)))))
            n_tiles += 1

    # ---- 长裂缝（贴各自所在地砖表面）----
    def crack(x, y, heading, steps, w0, w1):
        for k in range(steps):
            t = k / max(1, steps - 1)
            wd = w0 + (w1 - w0) * t
            ln = random.uniform(0.6, 1.3)
            heading += math.radians(random.uniform(-32, 32))
            nx = x + math.cos(heading) * ln
            ny = y + math.sin(heading) * ln
            if abs(nx) > HX - 0.3 or abs(ny) > HY - 0.3:
                break
            mx, my = (x + nx) * 0.5, (y + ny) * 0.5
            p.append(box((ln, wd, 0.008), (mx, my, height_at(mx, my) + 0.026), M_SOIL,
                         rot=(0, 0, heading)))
            if random.random() < 0.35:
                h2 = heading + math.radians(random.choice([-1, 1]) * random.uniform(35, 70))
                crack(nx, ny, h2, max(2, steps // 3), wd * 0.7, 0.012)
            x, y = nx, ny

    for _ in range(9):
        crack(random.uniform(-10.5, 10.5), random.uniform(-6.5, 6.5),
              random.uniform(0, 6.28), random.randint(7, 16), 0.075, 0.014)

    # ---- 坑洞 ----
    for _ in range(16):
        cx, cy = random.uniform(-11, 11), random.uniform(-7, 7)
        rr = random.uniform(0.07, 0.17)
        pts = [(cx + math.cos(a) * rr * random.uniform(0.7, 1.25),
                cy + math.sin(a) * rr * random.uniform(0.7, 1.25))
               for a in [i * math.pi / 4 for i in range(8)]]
        p.append(flat_poly(pts, height_at(cx, cy) + 0.027, M_SOIL))

    # ================================================================ 中央祭坛（L2 台顶）
    # 黑曜石祭台 + 猩红符刻环 + 四角火盆座 + 台阶挡边
    TOP = LEVEL2_Y
    p.append(cyl(1.85, 0.06, (0, 0, TOP + 0.03), M_TRIM, verts=20, bevel=0.015, angle=60))
    p.append(cyl(1.20, 0.07, (0, 0, TOP + 0.095), M_STONE, verts=20, bevel=0.015, angle=60))
    p.append(cyl(0.62, 0.05, (0, 0, TOP + 0.155), M_OBSID, verts=24))        # 黑曜石盘
    for k in range(12):                                                      # 猩红符刻（两圈）
        a = k * math.pi / 6
        p.append(box((0.26, 0.10, 0.05), (math.cos(a) * 1.52, math.sin(a) * 1.52, TOP + 0.075),
                     M_GLOW, rot=(0, 0, a + math.pi / 2)))
    for k in range(4):                                                       # 祭台四角立柱
        a = k * math.pi / 2 + math.pi / 4
        cx, cy = math.cos(a) * 2.28, math.sin(a) * 2.28
        p.append(box((0.34, 0.34, 0.62), (cx, cy, TOP + 0.31), M_STONE, bevel=0.03))
        p.append(box((0.26, 0.26, 0.10), (cx, cy, TOP + 0.66), M_TRIM, bevel=0.02))
        p.append(cone(0.24, 0.05, 0.30, (cx, cy, TOP + 0.86), M_DARK, verts=8))
        p.append(cyl(0.17, 0.05, (cx, cy, TOP + 0.72), M_EMBER, verts=10))
    # 祭坛台四周的挡边石条（让 L2 边缘看得出层次）
    for sy in (-1, 1):
        p.append(box((2 * L2_HX + 0.3, 0.16, 0.14), (0, sy * (L2_HZ + 0.12), TOP + 0.07),
                     M_STONE, bevel=0.03))
    for sx in (-1, 1):
        p.append(box((0.16, 2 * L2_HZ + 0.3, 0.14), (sx * (L2_HX + 0.12), 0, TOP + 0.07),
                     M_STONE, bevel=0.03))

    # ================================================================ L1 平台装饰（四角石碑 + 台阶灯）
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (L1_HX - 0.7), sy * (L1_HZ - 0.7)
            p.append(box((0.26, 0.80, 1.30), (cx, cy, LEVEL1_Y + 0.65), M_STONE, bevel=0.03))
            p.append(box((0.13, 0.60, 0.42), (cx * 0.985, cy, LEVEL1_Y + 0.92), M_GLOW_DIM))
            p.append(box((0.13, 0.60, 0.22), (cx * 0.985, cy, LEVEL1_Y + 0.40), M_DARK))
    # L1 台边的挡边石条
    for sy in (-1, 1):
        p.append(box((2 * L1_HX + 0.4, 0.18, 0.12), (0, sy * (L1_HZ + 0.10), LEVEL1_Y + 0.06),
                     M_TRIM, bevel=0.03))
    for sx in (-1, 1):
        p.append(box((0.18, 2 * L1_HZ + 0.4, 0.12), (sx * (L1_HX + 0.10), 0, LEVEL1_Y + 0.06),
                     M_TRIM, bevel=0.03))

    # ---- 血池（放在各自的高度上）----
    pools = [(-8.6, 4.4, 0.78), (8.8, -4.0, 0.66), (-6.6, -5.8, 0.55),
             (7.2, 5.9, 0.70), (-10.2, -1.4, 0.50), (10.3, 2.2, 0.55), (2.6, -6.6, 0.45),
             (-4.0, 3.0, 0.38), (4.2, -2.4, 0.36)]
    for cx, cy, rr in pools:
        pts = []
        n = 14
        hh = height_at(cx, cy)
        for i in range(n):
            a = i * 2 * math.pi / n
            q = rr * (0.72 + 0.42 * math.sin(a * 3 + cx) + random.uniform(-0.10, 0.10))
            pts.append((cx + math.cos(a) * q * 1.25, cy + math.sin(a) * q))
        p.append(flat_poly(pts, hh + 0.033, M_BLOOD))

    # ---- 血槽：从祭坛台阶下沿向四面流下（只铺在 L0/L1 平面上）----
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        for r in range(4, 10):
            rr = float(r) * 1.15
            cx, cy = math.cos(a) * rr, math.sin(a) * rr
            p.append(box((1.15, 0.30 + 0.02 * r, 0.006),
                         (cx, cy, height_at(cx, cy) + 0.030), M_BLOOD,
                         rot=(0, 0, a)))

    print("[map] 地砖 %d 块（三级台地 max=%.1f）" % (n_tiles, LEVEL2_Y))


# =========================================================================== 墙体
def maya_wall(p, inner, outward, along, half_len, opening=0.0):
    """talud-tablero 玛雅墙。inner=内表面坐标，outward=±1（朝外方向），along='x'|'y'
    opening>0 时在中间让出开口（门洞）：斜基座需分段，水平石板带交给 corbel_gate()"""
    L = 2.0 * half_len + 1.8
    perp = lambda d: inner + d * outward        # 沿垂直墙面方向的坐标

    def runs():
        if opening <= 0.0:
            return [(-half_len - 0.9, half_len + 0.9)]
        return [(-half_len - 0.9, -opening), (opening, half_len + 0.9)]

    # ---- 斜基座 talud：内侧从 inner-0.18 斜到 inner（z=TALUD_H）----
    prof = [(perp(-TALUD_IN), 0.0), (perp(0.62), 0.0),
            (perp(0.62), TALUD_H), (perp(0.0), TALUD_H)]
    for a, b in runs():
        p.append(extrude(prof, along, a, b, M_STONE))

    def wbox(size, off, z, material, bevel=0.0, seg=1, along_off=0.0):
        """size=(沿墙长, 垂直墙厚, 高)；off=垂直墙的偏移（按 inner 起算）；along_off=沿墙中心偏移"""
        if along == 'x':
            loc = (along_off, perp(off), z)
            sz = (size[0], size[1], size[2])
        else:
            loc = (perp(off), along_off, z)
            sz = (size[1], size[0], size[2])
        p.append(box(sz, loc, material, bevel=bevel, seg=seg))

    # ---- 竖向石板带 tablero（有门洞时由 corbel_gate 的侧壁提供，避免重叠面）----
    if opening <= 0.0:
        wbox((L, WALL_T, WALL_H - TALUD_H), 0.4, TALUD_H + (WALL_H - TALUD_H) * 0.5, M_STONE,
             bevel=0.035)
    # 檐口（两级外挑，都在 z≥2.5，不影响门洞净高 2.2）
    wbox((L + 0.20, 1.02, 0.20), 0.40, WALL_H + 0.10, M_TRIM, bevel=0.03)
    wbox((L + 0.44, 1.16, 0.16), 0.40, WALL_H + 0.28, M_TRIM, bevel=0.03)

    # ---- 阶梯回纹带（xicalcoliuhqui，沿墙重复）----
    step_len = 0.62
    n_step = int(L / step_len)
    for i in range(n_step):
        x0 = -L * 0.5 + step_len * (i + 0.5)
        if opening > 0.0 and abs(x0) < opening + 0.30:
            continue
        hgt = 0.30 if i % 2 == 0 else 0.18
        wbox((step_len * 0.52, 0.34, hgt), -0.05, WALL_H + 0.36 + hgt * 0.5, M_DARK)
        if i % 2 == 0:
            wbox((step_len * 0.30, 0.20, 0.14), -0.05, WALL_H + 0.36 + hgt + 0.07, M_TRIM)

    # ---- 浮雕板（外框 + 图标板）----
    n_pan = 8 if along == 'x' else 5
    span = 2.0 * half_len - 1.4
    for i in range(n_pan):
        ax = -half_len + 0.7 + (span / max(1, n_pan - 1)) * i
        if opening > 0.0 and abs(ax) < opening + 1.0:
            continue
        # 外框（四边），向内凸 0.07
        wbox((1.66, 0.14, 0.10), -0.07, TALUD_H + 1.02, M_TRIM, along_off=ax)
        wbox((1.66, 0.14, 0.10), -0.07, TALUD_H + 0.28, M_TRIM, along_off=ax)
        wbox((0.12, 0.14, 0.62), -0.07, TALUD_H + 0.65, M_TRIM, along_off=ax - 0.77)
        wbox((0.12, 0.14, 0.62), -0.07, TALUD_H + 0.65, M_TRIM, along_off=ax + 0.77)
        # 板心：猩红符文微光 or 石面
        wbox((1.30, 0.06, 0.44), -0.03, TALUD_H + 0.65,
             M_GLOW_DIM if i % 2 == 0 else M_DARK)
        # 板心上的三小块浮雕
        for k in (-1, 0, 1):
            wbox((0.16, 0.04, 0.16), -0.06, TALUD_H + 0.65, M_TRIM, along_off=ax + k * 0.34)

    # ---- 滴血：墙面几道竖向血痕 ----
    for i in range(4 if along == 'x' else 3):
        ax = random.uniform(-half_len + 1.2, half_len - 1.2)
        if opening > 0.0 and abs(ax) < opening + 1.0:
            continue
        hgt = random.uniform(0.5, 1.1)
        wbox((random.uniform(0.08, 0.16), 0.05, hgt), -0.025,
             TALUD_H + 0.75 - hgt * 0.5, M_BLOOD, along_off=ax)


# =========================================================================== 门 / 羽蛇头
def corbel_gate(p, inner, outward, along, half_open, door=False):
    """叠涩拱门洞：门楣往上逐级收窄（Maya corbel arch）"""
    def wbox(size, off, z, material, bevel=0.0):
        if along == 'x':
            loc, sz = (0.0, inner + off * outward, z), (size[0], size[1], size[2])
        else:
            loc, sz = (inner + off * outward, 0.0, z), (size[1], size[0], size[2])
        p.append(box(sz, loc, material, bevel=bevel))

    # 侧壁（门洞两侧墙垛）
    seg = HY - half_open
    for sy in (-1, 1):
        if along == 'y':
            p.append(box((WALL_T, seg, WALL_H), (inner + 0.4 * outward,
                                                 sy * (half_open + seg * 0.5), WALL_H * 0.5),
                         M_STONE, bevel=0.04))
    # 叠涩：三级逐级收窄
    for k, (open_h, z0, z1) in enumerate([(1.80, 2.20, 2.45), (1.25, 2.45, 2.70), (0.70, 2.70, 2.92)]):
        w = 2.0 * open_h + 2.4
        p.append(box((WALL_T, w, z1 - z0), (inner + 0.4 * outward, 0.0, (z0 + z1) * 0.5),
                     M_TRIM if k % 2 else M_STONE, bevel=0.03))
    # 门框立柱 + 猩红符条（凸出量 ≤0.12，不越玩家胶囊极限 11.76）
    for sy in (-1, 1):
        p.append(box((0.34, 0.46, 2.30), (inner - 0.04 * outward, sy * (half_open + 0.16), 1.15),
                     M_TRIM, bevel=0.03))
        p.append(box((0.10, 0.10, 2.10), (inner - 0.12 * outward, sy * (half_open - 0.12), 1.10),
                     M_GLOW))
    p.append(box((0.34, 2 * half_open + 0.9, 0.34), (inner - 0.04 * outward, 0.0, 2.33), M_TRIM,
                 bevel=0.03))


def serpent_head(p, cx, cy, cz, yaw, s=1.0):
    """羽蛇（Kukulkan）头：朝 yaw 方向（0=+X）"""
    ca, sa = math.cos(yaw), math.sin(yaw)

    def place(fx, fy, fz):
        """局部坐标（前=+x，左=+y，上=+z）→ 世界"""
        return (cx + (fx * ca - fy * sa) * s, cy + (fx * sa + fy * ca) * s, cz + fz * s)

    def lbox(size, fx, fy, fz, material, roll=0.0, pitch=0.0, bevel=0.02):
        p.append(box((size[0] * s, size[1] * s, size[2] * s), place(fx, fy, fz), material,
                     rot=(0, pitch, yaw + roll), bevel=bevel * s))

    # 吻部（上颌）+ 鼻梁
    lbox((0.62, 0.40, 0.26), 0.30, 0.0, 0.02, M_STONE)
    lbox((0.26, 0.30, 0.12), 0.62, 0.0, -0.04, M_TRIM)
    # 下颌（张开）
    lbox((0.54, 0.34, 0.14), 0.26, 0.0, -0.24, M_DARK, pitch=math.radians(-13))
    # 牙（上下各两对）
    for sy in (-1, 1):
        for fx in (0.46, 0.30):
            p.append(cone(0.045 * s, 0.005, 0.16 * s, place(fx, sy * 0.13, -0.14), M_TRIM, verts=6))
        p.append(cone(0.04 * s, 0.005, 0.13 * s, place(0.34, sy * 0.12, -0.10), M_TRIM, verts=6,
                      rot=(math.radians(180), 0, 0)))
        # 眼窝 + 黑曜石眼
        lbox((0.20, 0.10, 0.14), 0.16, sy * 0.19, 0.16, M_DARK)
        p.append(sph(0.055 * s, place(0.16, sy * 0.22, 0.16), M_GLOW, seg=8))
    # 眉骨
    lbox((0.30, 0.44, 0.09), 0.16, 0.0, 0.26, M_TRIM)
    # 羽冠（扇形薄片，向后）
    for k in range(7):
        a = math.radians(-72 + 24 * k)
        fx = -0.34 - math.cos(a) * 0.05
        fz = 0.10 + math.sin(a) * 0.34
        p.append(box((0.10 * s, 0.07 * s, 0.44 * s), place(fx, (k - 3) * 0.075, fz), M_STONE,
                     rot=(0, a * 0.6, yaw), bevel=0.0))
    # 颈后鳞纹
    for k in range(3):
        lbox((0.14, 0.46 - k * 0.06, 0.10), -0.20 - k * 0.16, 0.0, 0.04, M_TRIM)


# =========================================================================== 角楼金字塔 / 远景神殿
def stepped_pyramid(p, cx, cy, base, tiers, tier_h, material_a, material_b, stairs_dir=1.0):
    """阶梯金字塔：base=底边半宽，tiers=层数，tier_h=每层高"""
    w = base
    z = 0.0
    for i in range(tiers):
        p.append(box((w * 2, w * 2, tier_h), (cx, cy, z + tier_h * 0.5),
                     material_a if i % 2 == 0 else material_b, bevel=0.05))
        # 层檐（薄外挑）
        p.append(box((w * 2 + 0.12, w * 2 + 0.12, 0.06), (cx, cy, z + tier_h - 0.03), M_TRIM))
        z += tier_h
        w *= 0.80
    # 顶部小神庙
    t = w * 0.95
    p.append(box((t * 2, t * 2, tier_h * 0.9), (cx, cy, z + tier_h * 0.45), M_STONE, bevel=0.04))
    p.append(box((t * 2 + 0.16, t * 2 + 0.16, 0.10), (cx, cy, z + tier_h * 0.92), M_TRIM))
    # 屋顶冠（roof comb，三级收窄）
    zc = z + tier_h * 0.97
    cw = t * 1.5
    for k in range(3):
        p.append(box((cw, t * 1.2, tier_h * 0.30), (cx, cy, zc + tier_h * 0.15), M_TRIM))
        zc += tier_h * 0.30
        cw *= 0.62
    # 神庙门口的猩红微光
    p.append(box((t * 1.1, 0.12, tier_h * 0.62),
                 (cx, cy - stairs_dir * (t + 0.02), z + tier_h * 0.42), M_GLOW_DIM))
    # 正面台阶（朝 stairs_dir 方向）
    for k in range(tiers * 3):
        fr = k / float(tiers * 3)
        p.append(box((0.34, 0.30, tier_h * tiers * (1.0 - fr) * 0.28),
                     (cx + (t * 0.62) * (fr * 2 - 1.0) * 0.0,
                      cy - stairs_dir * (base * 0.98 - k * 0.30),
                      tier_h * tiers * (1.0 - fr) * 0.14), M_TRIM))
    return z + tier_h * 0.9


def build_pyramids(p):
    # ---- 四角小神庙（贴角外侧，不进球场）----
    for sx in (-1, 1):
        for sy in (-1, 1):
            stepped_pyramid(p, sx * 12.95, sy * 9.05, 1.15, 5, 0.85, M_STONE, M_DARK,
                            stairs_dir=-sy)

    # ---- 北面远景：主神殿阶梯金字塔（雾中剪影）----
    stepped_pyramid(p, 0.0, 27.0, 9.5, 7, 2.1, M_STONE, M_DARK, stairs_dir=1.0)
    # 两侧小金字塔
    stepped_pyramid(p, -19.0, 23.0, 4.6, 5, 1.5, M_STONE, M_DARK, stairs_dir=1.0)
    stepped_pyramid(p, 19.0, 23.0, 4.6, 5, 1.5, M_STONE, M_DARK, stairs_dir=1.0)
    # 西侧（玩家背后）一座远的，增加纵深
    stepped_pyramid(p, -27.0, -4.0, 6.5, 6, 1.8, M_STONE, M_DARK, stairs_dir=0.0)


# =========================================================================== 道具
def build_props(p):
    # ---- 祭火坛（incensario）：壁挂石龛，对齐 TORCH_POS (±11, ±7.85) ----
    # 盆口 1.75m：玩家胶囊顶 1.30 → 站在墙根完全不重叠
    # arena.gd 里火焰球在 pos+(0,1.1,0)=1.75、点光源在 pos+(0,1.4,0)=2.05
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 11.0, sy * 7.85
            BT = 1.35      # 盆底 1.69m > 玩家模型高 1.75 的肩部 → 站墙根不穿模
            # 悬挑石托（贴墙面向场内挑出）+ 云托
            p.append(box((0.54, 0.50, 0.20), (cx, cy - sy * 0.15, BT - 0.10), M_DARK, bevel=0.03))
            p.append(box((0.28, 0.34, 0.34), (cx, cy - sy * 0.20, BT - 0.38), M_TRIM, bevel=0.02))
            # 火盆：柱身 + 盆体 + 盆沿
            p.append(cone(0.17, 0.26, 0.34, (cx, cy, BT + 0.21), M_STONE, verts=10))
            p.append(cone(0.21, 0.40, 0.30, (cx, cy, BT + 0.52), M_TRIM, verts=12))
            p.append(torus(0.405, 0.045, (cx, cy, BT + 0.66), M_TRIM, mseg=16, nseg=5))
            p.append(cyl(0.34, 0.05, (cx, cy, BT + 0.61), M_EMBER, verts=14))
            # 盆身四张蛇口吐舌（简化：三角形楔块）
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                p.append(box((0.16, 0.16, 0.12),
                             (cx + math.cos(a) * 0.34, cy + math.sin(a) * 0.34, BT + 0.48),
                             M_DARK, rot=(0, 0, a), bevel=0.02))
            # 盆沿四枚黑曜石刃
            for k in range(4):
                a = k * math.pi / 2
                p.append(cone(0.05, 0.005, 0.22,
                              (cx + math.cos(a) * 0.40, cy + math.sin(a) * 0.40, BT + 0.78),
                              M_OBSID, verts=5))

    # ---- 黑曜石碎片 + 骨堆（贴墙根、矮小，不影响走位）----
    for _ in range(26):
        if random.random() < 0.5:
            cx = random.choice((-1, 1)) * random.uniform(11.62, 11.86)
            cy = random.uniform(-7.0, 7.0)
        else:
            cx = random.uniform(-11.6, 11.6)
            cy = random.choice((-1, 1)) * random.uniform(7.62, 7.86)
        s = random.uniform(0.06, 0.13)
        p.append(box((s * 1.6, s * 0.5, s), (cx, cy, s * 0.35),
                     M_OBSID if random.random() < 0.6 else M_TILE_B,
                     rot=(math.radians(random.uniform(-25, 25)), 0,
                          random.uniform(0, 3.14)), bevel=0.0))

    # ---- 贴墙石碑（浮雕板，向内凸 0.14，玩家极限 11.76 不接触）----
    for sy in (-1, 1):
        for sx in (-1, 1):
            p.append(box((0.20, 1.05, 1.75), (sx * 11.88, sy * 5.3, 0.95), M_STONE, bevel=0.03))
            p.append(box((0.10, 0.78, 0.55), (sx * 11.80, sy * 5.3, 1.25), M_GLOW_DIM))
            p.append(box((0.10, 0.78, 0.30), (sx * 11.80, sy * 5.3, 0.55), M_DARK))


def build_pillar(p):
    """玛雅风格石柱（碰撞仍为 r=0.70 / h=3.00；arena.gd 发光环在 y=2.4）"""
    # 底座两级（八角）
    p.append(cyl(0.80, 0.28, (0, 0, 0.14), M_STONE, verts=8, rot=(0, 0, math.radians(22.5)),
                 bevel=0.035, angle=65))
    p.append(cone(0.74, 0.68, 0.18, (0, 0, 0.37), M_TRIM, verts=8, rot=(0, 0, math.radians(22.5))))
    # 柱身（略带收分：r 0.72→0.66，对齐碰撞 0.70 与发光环内径 0.66）
    p.append(cone(0.72, 0.66, 1.95, (0, 0, 1.43), M_STONE, verts=12))
    # 柱身浮雕带（三道叠涩 + 猩红符刻）
    for zz in (0.75, 1.30, 1.85):
        p.append(torus(0.695, 0.035, (0, 0, zz), M_GLOW, mseg=20, nseg=5))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        p.append(box((0.16, 0.10, 0.40), (math.cos(a) * 0.665, math.sin(a) * 0.665, 1.55),
                     M_GLOW_DIM, rot=(0, 0, a + math.pi / 2)))
    # 柱头（外挑）+ 顶板 + 尖顶
    p.append(cone(0.66, 0.82, 0.26, (0, 0, 2.53), M_TRIM, verts=8, rot=(0, 0, math.radians(22.5))))
    p.append(cyl(0.82, 0.12, (0, 0, 2.72), M_STONE, verts=8, rot=(0, 0, math.radians(22.5)),
                 bevel=0.03, angle=65))
    p.append(cone(0.42, 0.02, 0.30, (0, 0, 2.93), M_TRIM, verts=8))
    # 柱顶黑曜石刃（四片）
    for k in range(4):
        a = k * math.pi / 2
        p.append(cone(0.07, 0.005, 0.34, (math.cos(a) * 0.5, math.sin(a) * 0.5, 2.96), M_OBSID,
                      verts=5))



# =========================================================================== 宝箱
CHEST_HINGE = (0.0, 0.24, 0.34)      # 盖子铰链（箱体后上沿）


def build_chest():
    """玛雅石木宝箱：返回 (箱体对象, 盖子对象)。
    盖子用相对铰链的局部坐标建模，对象原点放在铰链上 → Godot 里 rot.x 即可掀盖。"""
    M_WOOD = mat("ChestWood", (0.17, 0.10, 0.07), rough=0.85)
    M_GOLD = mat("ChestGold", (0.86, 0.62, 0.20), emit=0.25, metal=0.8, rough=0.35)
    M_GEM = mat("ChestGem", (1.00, 0.16, 0.12), emit=3.2, rough=0.3)

    base_parts = []
    # 箱体
    base_parts.append(box((0.72, 0.48, 0.34), (0.0, 0.0, 0.17), M_WOOD, bevel=0.025))
    # 底托 + 两条竖向金箍
    base_parts.append(box((0.80, 0.56, 0.06), (0.0, 0.0, 0.03), M_GOLD, bevel=0.02))
    for sx in (-1, 1):
        base_parts.append(box((0.07, 0.52, 0.36), (sx * 0.25, 0.0, 0.18), M_GOLD, bevel=0.015))
    # 正面符刻板 + 侧面小宝石
    base_parts.append(box((0.34, 0.04, 0.16), (0.0, -0.25, 0.19), M_GLOW_DIM))
    for sx in (-1, 1):
        base_parts.append(box((0.06, 0.06, 0.10), (sx * 0.37, -0.10, 0.17), M_GEM))
    # 四角铆钉
    for sx in (-1, 1):
        for sy in (-1, 1):
            base_parts.append(box((0.08, 0.08, 0.08), (sx * 0.32, sy * 0.20, 0.32), M_GOLD))
    base = join(base_parts, "ChestBase")

    # 盖子（坐标 = 世界坐标 - 铰链）
    hx, hy, hz = CHEST_HINGE
    lid_parts = []
    lid_parts.append(box((0.72, 0.48, 0.14), (0.0, 0.0, 0.43), M_WOOD, bevel=0.03))
    for sx in (-1, 1):
        lid_parts.append(box((0.07, 0.52, 0.16), (sx * 0.25, 0.0, 0.43), M_GOLD, bevel=0.015))
    lid_parts.append(box((0.80, 0.56, 0.05), (0.0, 0.0, 0.36), M_GOLD, bevel=0.02))   # 盖沿
    lid_parts.append(box((0.26, 0.10, 0.07), (0.0, 0.0, 0.52), M_GOLD, bevel=0.02))   # 顶脊
    lid_parts.append(sph(0.07, (0.0, -0.20, 0.46), M_GEM, seg=10))                    # 盖前宝石
    for o in lid_parts:
        o.location.x -= hx
        o.location.y -= hy
        o.location.z -= hz
    lid = join(lid_parts, "ChestLid")
    lid.location = CHEST_HINGE
    return base, lid


# =========================================================================== 合并 / 导出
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
    # 统一法线朝外
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return o


def export_glb(obj, path):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB',
                              use_selection=True, export_apply=True, export_yup=True)
    tris = sum(len(pl.vertices) - 2 for pl in obj.data.polygons)
    print("[map] %-16s 顶点=%d 面=%d 三角=%d  %.0f KB" % (
        os.path.basename(path), len(obj.data.vertices), len(obj.data.polygons),
        tris, os.path.getsize(path) / 1024.0))


# =========================================================================== 主流程
arena_parts = []
build_floor(arena_parts)

# 四面 talud-tablero 墙
maya_wall(arena_parts, HY, +1, 'x', HX)          # 北
maya_wall(arena_parts, -HY, -1, 'x', HX)         # 南
maya_wall(arena_parts, -HX, -1, 'y', HY, opening=GATE_HALF)   # 西（封闭入口）
maya_wall(arena_parts, HX, +1, 'y', HY, opening=GATE_HALF)    # 东（光门）
# 东墙：叠涩拱门洞（补齐门洞两侧墙垛 + 三级收窄门楣）
corbel_gate(arena_parts, HX, +1, 'y', GATE_HALF)
# 西墙：封闭石门（凹在墙内，不越玩家胶囊极限 11.76）+ 门环
corbel_gate(arena_parts, -HX, -1, 'y', GATE_HALF, door=True)
arena_parts.append(box((0.42, 3.5, 2.30), (-12.08, 0.0, 1.15), M_DARK, bevel=0.05))
arena_parts.append(box((0.10, 0.12, 2.15), (-11.86, 0.0, 1.12), M_GLOW))
arena_parts.append(torus(0.20, 0.045, (-11.83, 0.62, 1.20), M_TRIM,
                         rot=(0, math.radians(90), 0), mseg=14, nseg=5))

build_pyramids(arena_parts)
build_props(arena_parts)

# 羽蛇头：东门两侧（朝场内）、西门外侧（朝场内）
for sy in (-1, 1):
    serpent_head(arena_parts, 11.35, sy * 2.85, 2.25, math.radians(180), s=1.0)
    serpent_head(arena_parts, -11.35, sy * 2.85, 2.25, math.radians(0), s=1.0)
# 北墙顶两枚（面向场内，作为屋顶装饰）
for sx in (-1, 1):
    serpent_head(arena_parts, sx * 6.0, 6.6, 2.95, math.radians(90), s=0.75)

arena_obj = join(arena_parts, "ArenaMap")

pillar_parts = []
build_pillar(pillar_parts)
pillar_obj = join(pillar_parts, "PillarModel")

export_glb(arena_obj, ARENA_GLB)
export_glb(pillar_obj, PILLAR_GLB)

# ---- 宝箱（两个独立对象：ChestBase / ChestLid，盖子原点在铰链）----
chest_base, chest_lid = build_chest()
CHEST_GLB = os.path.join(OUT_DIR, "chest.glb")
bpy.ops.object.select_all(action='DESELECT')
chest_base.select_set(True)
chest_lid.select_set(True)
bpy.context.view_layer.objects.active = chest_base
bpy.ops.export_scene.gltf(filepath=CHEST_GLB, export_format='GLB', use_selection=True,
                          export_apply=False, export_yup=True)
print("[map] %-16s 三角=%d  %.0f KB" % (os.path.basename(CHEST_GLB),
      sum(len(pl.vertices) - 2 for o in (chest_base, chest_lid) for pl in o.data.polygons),
      os.path.getsize(CHEST_GLB) / 1024.0))
for o in (chest_base, chest_lid):
    o.hide_render = True

# ---- 预览渲染 ----
copies = []
for sx in (-1, 1):
    for sy in (-1, 1):
        c = pillar_obj.copy()
        c.data = pillar_obj.data
        c.location = (sx * 5.5, sy * 3.2, 0)
        bpy.context.collection.objects.link(c)
        copies.append(c)

cam_data = bpy.data.cameras.new("PreviewCam")
cam_data.lens = 28
cam = bpy.data.objects.new("PreviewCam", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (-13.5, 17.0, 13.0)
target = bpy.data.objects.new("PreviewTarget", None)
bpy.context.collection.objects.link(target)
target.location = (0.0, 1.0, 1.5)
tc = cam.constraints.new('TRACK_TO')
tc.target = target
tc.track_axis = 'TRACK_NEGATIVE_Z'
tc.up_axis = 'UP_Y'
bpy.context.scene.camera = cam

moon = bpy.data.lights.new("Moon", 'SUN')
moon.energy = 1.5
moon.color = (0.55, 0.62, 0.9)
mo = bpy.data.objects.new("Moon", moon)
bpy.context.collection.objects.link(mo)
mo.rotation_euler = (math.radians(58), 0, math.radians(-30))

for loc, energy, color in (((-11, -7.85, 1.2), 260, (1.0, 0.40, 0.18)),
                           ((11, -7.85, 1.2), 260, (1.0, 0.40, 0.18)),
                           ((-11, 7.85, 1.2), 260, (1.0, 0.40, 0.18)),
                           ((11, 7.85, 1.2), 260, (1.0, 0.40, 0.18)),
                           ((0, 0, 1.0), 150, (1.0, 0.18, 0.14)),
                           ((0, 27, 12.0), 900, (1.0, 0.25, 0.15))):
    ld = bpy.data.lights.new("Pt", 'POINT')
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = 0.6
    lo = bpy.data.objects.new("Pt", ld)
    bpy.context.collection.objects.link(lo)
    lo.location = loc

scn = bpy.context.scene
scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = 48
scn.cycles.use_denoising = True
scn.render.resolution_x = 1152
scn.render.resolution_y = 648
scn.render.image_settings.file_format = 'PNG'
scn.render.filepath = PREVIEW_PNG
scn.world = bpy.data.worlds.new("PreviewWorld")
scn.world.use_nodes = True
bg = scn.world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.012, 0.010, 0.018, 1.0)
bg.inputs[1].default_value = 1.0

try:
    bpy.ops.render.render(write_still=True)
    print("[map] 预览图:", PREVIEW_PNG)
except Exception as e:
    print("[map] 预览渲染失败（可忽略）:", e)

for c in copies:
    bpy.data.objects.remove(c, do_unlink=True)

bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
print("[map] 工程文件:", BLEND_OUT)
print("[map] 完成")
