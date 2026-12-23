"""Blender 无界面脚本 v3 —— CC0 真实资产路线。

在 MakeHuman(MPFB2) 真实人体 + Mixamo 骨架之上，用 MakeHuman 社区的 CC0 mhclo 资产
（和服 / 束腰短打 / 羊毛裤 / 兜帽 / 头盔 / 手套 / 鞋）替换掉「充气图元拼出来的服装」，
做出贴合真实游戏水准的 4 个角色。布料类（披风 / 围巾 / 裙摆）继续用 mc.cloth（有褶皱的
曲面是合理的）；硬质甲片 / 斗笠 / 武器作为少量刚性配件叠加。

与 tools/make_humans.py 的关系：
  · 复用 make_human（人体+Mixamo 骨架+皮肤重命名 Body）、port_action（动画移植）、
    attach_props（刚体蒙皮）、add_custom_bones、export_character、cleanup_scene，
    以及 props_rusher / props_shield / props_shooter（提供契约武器 Blade/Shield/Bow + 道具骨）。
  · make_human 传 clothes: [] hair: ""；然后在 add_builtin_rig 之后、任何自建材质之前，
    用 HumanService.add_mhclo_asset 加载 CC0 服装（MPFB 插值蒙皮权重），并逐材质上色。
    （顺序关键：MPFB 加载资产会清孤儿数据块，必须先于 mc.mat 建材质。）
  · _strip_extras 删掉人体的手 / 脚（敌人再删头脸）——让靴 / 手套 / 头饰成为唯一可见物，
    杜绝缝隙露皮；Body 材质仍留在躯干皮肤上（受击闪白契约不破）。
  · _normalize_size 把整体缩放到目标身高并让脚底 z=0（修 PARENT 验收的扎地 / 身高不符）。
  · 骨名契约不变：mixamorig:* + Weapon_L / Shield / Bow；材质 Body + Blade/Shield/Bow。

运行：
  blender --background --python tools/make_humans_v2.py            # 全部 4 个角色 + 渲染(正反两面到 /tmp)
  blender --background --python tools/make_humans_v2.py -- player  # 只做一个
"""
import bpy
import bmesh
import os
import sys
import math
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_humans as mh            # noqa: E402  复用人体/动画/导出管线 + props_*
import make_characters as mc        # noqa: E402  复用几何 + 材质 + 渲染工具
import make_player_anim as mpa      # noqa: E402  玩家动作数据
import make_enemy_anim as mea       # noqa: E402  敌人动作数据
from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT_DIR = os.path.join(ROOT, "assets/models")
DOCS_DIR = os.path.join(ROOT, "docs")
TMP_DIR = "/tmp"
BLEND_OUT = os.path.join(ROOT, "tools/blend/humans_v2.blend")
FPS = 30
# 目标总高（含头饰），对应 PARENT 验收要求的身高区间
TARGET_H = {"player": 1.80, "rusher": 1.40, "shield": 1.70, "shooter": 1.50}

# 每个角色的 CC0 装备清单：(相对路径, 染色, 资产类型)。在 build 最前面一次性加载（先于任何 mc.mat）。
CC0 = {
    "player": [
        ("hair/ponytail01/ponytail01.mhclo", (0.10, 0.07, 0.04), "Hair"),
        ("clothes/mindfront_kimono/mindfront_kimono.mhclo", (0.07, 0.11, 0.24), "Clothes"),
        ("clothes/culturalibre_hero_mask_1/culturalibre_hero_mask_1.mhclo", (0.04, 0.08, 0.10), "Clothes"),
        ("clothes/culturalibre_hero-heroine_gloves_1/culturalibre_hero-heroine_gloves_1.mhclo", (0.11, 0.07, 0.04), "Clothes"),
        ("clothes/shoes01/shoes01.mhclo", (0.09, 0.06, 0.03), "Clothes"),
    ],
    "rusher": [
        ("clothes/wdg_mycenaean_tunic/wdg_mycenaean_tunic.mhclo", (0.20, 0.06, 0.07), "Clothes"),
        ("clothes/toigo_wool_pants/toigo_wool_pants.mhclo", (0.10, 0.04, 0.05), "Clothes"),
        ("clothes/culturalibre_hero-heroine_hood_1/culturalibre_hero-heroine_hood_1.mhclo",
         (0.09, 0.03, 0.05), "Clothes"),
        ("clothes/culturalibre_hero-heroine_gloves_1/culturalibre_hero-heroine_gloves_1.mhclo", (0.08, 0.05, 0.04), "Clothes"),
        ("clothes/shoes01/shoes01.mhclo", (0.08, 0.05, 0.03), "Clothes"),
    ],
    "shield": [
        ("clothes/toigo_fisherman_sweater/toigo_fisherman_sweater.mhclo", (0.12, 0.11, 0.15), "Clothes"),
        ("clothes/toigo_wool_pants/toigo_wool_pants.mhclo", (0.08, 0.07, 0.10), "Clothes"),
        ("clothes/javherre_casco_caballero_templario_templar_knight_helmet/"
         "javherre_casco_caballero_templario_templar_knight_helmet.mhclo", (0.42, 0.46, 0.56), "Clothes"),
        ("clothes/culturalibre_hero-heroine_gloves_1/culturalibre_hero-heroine_gloves_1.mhclo", (0.30, 0.34, 0.44), "Clothes"),
        ("clothes/shoes01/shoes01.mhclo", (0.10, 0.10, 0.14), "Clothes"),
    ],
    "shooter": [
        ("clothes/wdg_mycenaean_tunic/wdg_mycenaean_tunic.mhclo", (0.06, 0.15, 0.11), "Clothes"),
        ("clothes/toigo_wool_pants/toigo_wool_pants.mhclo", (0.04, 0.10, 0.07), "Clothes"),
        ("clothes/culturalibre_hero-heroine_hood_2/culturalibre_hero-heroine_hood_2.mhclo",
         (0.04, 0.10, 0.08), "Clothes"),
        ("clothes/culturalibre_hero-heroine_gloves_1/culturalibre_hero-heroine_gloves_1.mhclo", (0.20, 0.14, 0.08), "Clothes"),
        ("clothes/shoes01/shoes01.mhclo", (0.18, 0.12, 0.07), "Clothes"),
    ],
}


def _bone(rig, name):
    b = rig.data.bones.get(name)
    return (Vector(b.head_local), Vector(b.tail_local)) if b else (Vector((0, 0, 0)), Vector((0, 0, 0)))


def _mat(name, color, **kw):
    """包装 mc.mat：给材质打 fake_user，防止被 MPFB 的孤儿清理误删（双保险）。"""
    m = mc.mat(name, color, **kw)
    m.use_fake_user = True
    return m


# --------------------------------------------------------------------------- CC0 资产加载
def _load_asset(bm, rel, tint, atype="Clothes"):
    """在 add_builtin_rig 之后加载一件 mhclo 资产（MPFB 插值蒙皮权重），并对其所有材质乘一层 tint。"""
    try:
        o = HumanService.add_mhclo_asset(mh.A(rel), bm, asset_type=atype, subdiv_levels=0)
    except Exception as exc:
        print("[v2] 跳过资产 %s: %s" % (rel, exc))
        return None
    if tint is not None and o is not None:
        for m in o.data.materials:
            if m is not None:
                m.use_fake_user = True
                mh.tint_material(m, tint)
    return o


def _wear(bm, items):
    """items: [(rel, tint, atype)]；批量加载，返回成功加载的对象列表。"""
    out = []
    for rel, tint, atype in items:
        o = _load_asset(bm, rel, tint, atype)
        if o is not None:
            out.append(o)
    return out


# --------------------------------------------------------------------------- CC0 武器：加载 + 烘焙 + 对齐到道具骨
def _load_rigid_weapon(bm, rig, rel, tint, contract_mat=None):
    """加载一件 CC0 武器 mhclo，把 rest 下的蒙皮形变烘进静态网格（顶点=世界坐标），
    清掉 MPFB 的全身蒙皮与修饰器，对材质染色，并把第一个材质改名为 contract_mat
    （Blade / Bow，命中游戏材质契约）。返回静态网格对象（尚未挂到道具骨）。
    【顺序关键】必须在任何 mc.mat 之前调用——MPFB 加载资产会清孤儿数据块。"""
    o = HumanService.add_mhclo_asset(mh.A(rel), bm, asset_type="Clothes", subdiv_levels=0)
    if o is None:
        print("[v2] 武器加载失败: %s" % rel)
        return None
    ad = rig.animation_data
    saved_action = ad.action if ad else None
    if ad:
        ad.action = None
    rig.data.pose_position = 'REST'
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    mw = o.matrix_world.copy()
    ev = o.evaluated_get(dg)
    new_me = bpy.data.meshes.new_from_object(ev)   # 含 armature 形变，局部坐标
    new_me.transform(mw)                            # → 世界坐标
    old_me = o.data
    o.data = new_me
    bpy.data.meshes.remove(old_me, do_unlink=True)
    o.matrix_world = Matrix.Identity(4)
    rig.data.pose_position = 'POSE'
    if ad:
        ad.action = saved_action
    # 清 MPFB 蒙皮与修饰器：武器要刚体挂到道具骨，不能随身体肌肉变形
    for g in list(o.vertex_groups):
        o.vertex_groups.remove(g)
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    for i, m in enumerate(o.data.materials):
        if m is None:
            continue
        m.use_fake_user = True
        if tint is not None:
            mh.tint_material(m, tint)
        if contract_mat is not None and i == 0:
            m.name = contract_mat
    return o


def _place_weapon(o, rig, bone_name, roll=0.0, center_grip=False):
    """把已烘焙的静态武器网格对齐到目标骨：握把点→骨头，武器主轴（最远两点连线）→骨方向，
    roll 绕骨轴微调朝向。center_grip=True 时握把取包围盒中心（弓：握把在弓身中央），
    否则取离手最近的主轴端点（剑/锤：握把在柄尾）。直接改 o.data 顶点；
    调用方再把 (o, bone_name) 交给 attach_props。"""
    if o is None:
        return
    b = rig.data.bones.get(bone_name)
    if b is None:
        print("[v2] 警告: 找不到骨 %s，武器未对齐" % bone_name)
        return
    bh = rig.matrix_world @ Vector(b.head_local)
    bt = rig.matrix_world @ Vector(b.tail_local)
    target = (bt - bh)
    if target.length < 1e-4:
        return
    target = target.normalized()
    mw = o.matrix_world
    verts = [mw @ v.co for v in o.data.vertices]
    n = len(verts)
    if n < 2:
        return
    # 找最远两点 = 武器主轴（剑=柄尖到剑尖；锤=柄尾到锤头；弓=上下弓梢）
    a_idx, b_idx = 0, 1
    best = (verts[0] - verts[1]).length_squared
    for i in range(n):
        vi = verts[i]
        for j in range(i + 1, n):
            d = (vi - verts[j]).length_squared
            if d > best:
                best = d; a_idx, b_idx = i, j
    a, bb = verts[a_idx], verts[b_idx]
    axis = (bb - a)
    if axis.length < 1e-4:
        return
    axis = axis.normalized()
    if center_grip:
        xs = [v.x for v in verts]; ys = [v.y for v in verts]; zs = [v.z for v in verts]
        grip = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))
    else:
        hl = rig.matrix_world @ Vector(rig.data.bones["mixamorig:LeftHand"].head_local)
        hr = rig.matrix_world @ Vector(rig.data.bones["mixamorig:RightHand"].head_local)
        grip = a if min((a - hl).length, (a - hr).length) < min((bb - hl).length, (bb - hr).length) else bb
    q = axis.rotation_difference(target)
    if abs(roll) > 1e-6:
        q = Quaternion(target, roll) @ q
    T = Matrix.Translation(bh) @ q.to_matrix().to_4x4() @ Matrix.Translation(-grip)
    o.data.transform(T)
    o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1)


# --------------------------------------------------------------------------- 删手脚 / 烘 shape key
def _bake_human_shapekeys(rig):
    """Human 网格带 MPFB macro shape key：bmesh 改 base 顶点不会反映到渲染（求值走 shape key），
    导致删掉的手/脚在渲染时被还原。把 shape key 混合烘进网格本体、删掉所有 shape key。
    必须在真正的 rest 下烘：清 action/NLA 并刷新 depsgraph。"""
    o = bpy.data.objects.get("Human")
    if o is None or o.data.shape_keys is None:
        return
    ad = rig.animation_data
    saved_action = ad.action if ad else None
    saved_mute = []
    if ad:
        for t in ad.nla_tracks:
            saved_mute.append((t, t.mute)); t.mute = True
        ad.action = None
    rig.data.pose_position = 'REST'
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = o.evaluated_get(dg)
    new_me = bpy.data.meshes.new_from_object(ev)
    old_me = o.data
    o.data = new_me
    bpy.data.meshes.remove(old_me, do_unlink=True)
    rig.data.pose_position = 'POSE'
    if ad:
        ad.action = saved_action
        for t, m in saved_mute:
            t.mute = m


def _strip_extras(rig, keep_head):
    """删除手/脚（敌人再删头脸）顶点，让靴/手套/头饰成为唯一可见物。
    主判据是「主导顶点组」（按蒙皮权重归属到 Hand/Foot/Toe/Head 骨）——与姿态/rest 无关。"""
    _bake_human_shapekeys(rig)
    terms = ["Hand", "Foot", "Toe"]
    if not keep_head:
        terms.append("Head")
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            continue
        if o.name == "Human":
            vg_names = [g.name for g in o.vertex_groups]
            del_idx = set()
            for i, v in enumerate(o.data.vertices):
                maxw = 0.0
                for g in v.groups:
                    gn = vg_names[g.group]
                    if gn.startswith("mixamorig:") and any(t in gn for t in terms):
                        if g.weight > maxw:
                            maxw = g.weight
                if maxw > 0.3:
                    del_idx.add(i); continue
                best = max(v.groups, key=lambda g: g.weight, default=None)
                dname = vg_names[best.group] if best else ""
                if dname in ("fingernails", "toenails"):
                    del_idx.add(i); continue
            if del_idx:
                bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.verts[i] for i in del_idx], context='VERTS')
                bm.to_mesh(o.data); o.data.update(); bm.free()
            print("[v2] strip: 删除 %d 顶点（keep_head=%s），剩余 %d" %
                  (len(del_idx), keep_head, len(o.data.vertices)))
        elif (not keep_head) and o.name.startswith("Human."):
            # MPFB 把服装也命名成 Human.xxx（如 Human.mindfront_kimono），
            # 这里只能删真正的五官辅助物，绝不能删服装 / 头发。
            suffix = o.name[len("Human."):].split(".")[0]
            if suffix in ("eyes", "eyebrow001", "eyelashes01", "low-poly", "tongue", "teeth"):
                bpy.data.objects.remove(o, do_unlink=True)


# --------------------------------------------------------------------------- 归一化：身高 + 脚底落地
def _normalize_size(rig, meshes, target_h):
    """把 rig + 所有网格整体均匀缩放到 target_h 高，并整体上移使最低点 z=0。
    在 rest 下测量；只改网格数据 + edit bone 长度，不动动画数据（放在 port_action 之后，
    均匀缩放不影响已烘好的局部旋转）。"""
    ad = rig.animation_data
    saved_action = ad.action if ad else None
    saved_mute = []
    if ad:
        for t in ad.nla_tracks:
            saved_mute.append((t, t.mute)); t.mute = True
        ad.action = None
    rig.data.pose_position = 'REST'
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()

    def _bbox():
        mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
        for o in meshes:
            ev = o.evaluated_get(dg)
            mw = ev.matrix_world
            for c in ev.bound_box:
                p = mw @ Vector(c)
                mn.x = min(mn.x, p.x); mn.y = min(mn.y, p.y); mn.z = min(mn.z, p.z)
                mx.x = max(mx.x, p.x); mx.y = max(mx.y, p.y); mx.z = max(mx.z, p.z)
        return mn, mx

    mn, mx = _bbox()
    cur_h = mx.z - mn.z
    s = target_h / cur_h if cur_h > 0.01 else 1.0
    print("[v2] normalize: cur_h=%.3f target=%.3f scale=%.4f min_z=%.3f" % (cur_h, target_h, s, mn.z))
    if abs(s - 1.0) > 1e-4:
        # 把每个网格顶点按「世界原点」缩放（经各自 matrix_world 反变换），
        # 与骨骼（骨架原点=世界原点）保持一致 —— 否则服装网格自身原点≠0 时会与身体脱节。
        for o in meshes:
            mw = o.matrix_world.copy()
            T = mw @ Matrix.Scale(s, 4) @ mw.inverted()
            o.data.transform(T)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        for eb in rig.data.edit_bones:
            eb.head = eb.head * s
            eb.tail = eb.tail * s
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        mn, mx = _bbox()
    dz = -mn.z if abs(mn.z) > 1e-4 else 0.0
    if dz != 0.0:
        # 只平移顶层对象（骨架 + 未父化的网格）；父化到骨架的子网格随骨架移动，避免双重平移。
        family = [rig] + meshes
        for o in family:
            if o.parent is None or o.parent not in family:
                o.location.z += dz
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        mn, mx = _bbox()
    print("[v2] normalize 结果: min_z=%.4f max_z=%.4f 高=%.3f" % (mn.z, mx.z, mx.z - mn.z))

    rig.data.pose_position = 'POSE'
    if ad:
        ad.action = saved_action
        for t, m in saved_mute:
            t.mute = m


# --------------------------------------------------------------------------- 渲染（正反两面，我看图挑正面）
def _render(path, meshes, rig, cam_loc):
    if rig is not None and "idle" in bpy.data.actions:
        rig.animation_data.action = bpy.data.actions["idle"]
        bpy.context.scene.frame_set(4)
        bpy.context.view_layer.update()
    cam, cd, tgt = mc.setup_render()
    scn = bpy.context.scene
    cd.type = 'PERSP'; cd.lens = 55
    cam.location = cam_loc; tgt.location = (0, 0, 1.0)
    scn.render.resolution_x = 640; scn.render.resolution_y = 800
    scn.render.filepath = path
    bpy.ops.render.render(write_still=True)


def _render_docs(name, meshes, rig):
    _render(os.path.join(TMP_DIR, "v2_%s_mY.png" % name), meshes, rig, (-1.4, -3.6, 1.25))
    _render(os.path.join(TMP_DIR, "v2_%s_pY.png" % name), meshes, rig, (-1.4, 3.6, 1.25))


# ========================================================================= 玩家
def outfit_player(rig):
    """斗笠配件（CC0 服装已在 build 最前面加载）。"""
    p = []
    M_HAT = _mat("pl_Hat", (0.42, 0.32, 0.16), rough=0.9, tex="cloth")
    M_HATBAND = _mat("pl_Hatband", (0.06, 0.08, 0.13), rough=0.6, tex="cloth")
    p.append((mc.lathe([(0.00, 0.0), (0.12, 0.0), (0.31, 0.010), (0.35, 0.030), (0.10, 0.09)], M_HAT,
                       seg=30, loc=(0, -0.005, 1.62), squash=(1.0, 1.0)), "mixamorig:Head"))
    p.append((mc.torus(0.130, 0.022, (0, -0.005, 1.615), M_HATBAND, mseg=26, nseg=6), "mixamorig:Head"))
    return p


def build_player():
    bm, rig = mh.make_human({
        "macro": {"gender": 1.0, "age": 0.42, "muscle": 0.60, "weight": 0.42,
                  "height": 0.62, "proportions": 0.55},
        "race": {"asian": 0.75, "caucasian": 0.25, "african": 0.0},
        "skin": "skins/young_asian_male/young_asian_male.mhmat",
        "hair": "",
        "clothes": [],
    })
    _wear(bm, CC0["player"])          # 必须最先：先于任何 mc.mat
    sword = _load_rigid_weapon(bm, rig, "clothes/joepal_crude_sword/joepal_crude_sword.mhclo",
                               (0.78, 0.84, 0.95), "Blade")   # 真·长剑，材质改名 Blade
    hand_l, _ = mh.bone_pos(rig, "mixamorig:LeftHand")
    hand_r, _ = mh.bone_pos(rig, "mixamorig:RightHand")
    spine2, _ = mh.bone_pos(rig, "mixamorig:Spine2")
    neck, _ = mh.bone_pos(rig, "mixamorig:Neck")

    mh.add_custom_bones(rig, [
        ("Weapon_L", "mixamorig:LeftHand", hand_l, hand_l + Vector((0.0, -0.85, -0.10))),
        ("Weapon_R", "mixamorig:RightHand", hand_r, hand_r + Vector((0.0, -0.85, -0.10))),
    ])

    M_CLOAK = _mat("pl_Cloak", (0.10, 0.20, 0.40), rough=0.82, tex="cloth", two_sided=True)
    M_SCARF = _mat("pl_Scarf", (0.84, 0.18, 0.28), emit=0.10, rough=0.75, tex="cloth", two_sided=True)
    # 注：Blade 材质来自 _load_rigid_weapon 把 crude_sword 的材质改名为 "Blade"
    M_LEATH = _mat("pl_Leather", (0.24, 0.16, 0.11), rough=0.7, tex="leather")

    props = outfit_player(rig)
    top = spine2.z + 0.16
    props.append((mc.cloth(0.44, 0.58, 0.30, M_CLOAK, loc=(0.0, 0.075, top),
                           rot=(math.radians(10), 0, 0), folds=2.2, amp=0.028, seg=(16, 8)),
                  "mixamorig:Spine2"))
    props.append((mc.cloth(0.50, 0.80, 1.05, M_CLOAK, loc=(0.0, 0.135, top - 0.03),
                           rot=(math.radians(7), 0, 0), folds=3.0, amp=0.055, seg=(20, 14), curl=0.05),
                  "mixamorig:Spine2"))
    props.append((mc.torus(0.105, 0.042, (0.0, neck.y + 0.01, neck.z + 0.005), M_SCARF,
                           mseg=22, nseg=8), "mixamorig:Neck"))
    props.append((mc.cloth(0.13, 0.10, 0.55, M_SCARF, loc=(0.09, 0.145, neck.z),
                           rot=(math.radians(-28), math.radians(6), 0.35),
                           folds=1.7, amp=0.04, seg=(8, 10)), "mixamorig:Spine2"))
    props.append((mc.cloth(0.11, 0.08, 0.40, M_SCARF, loc=(-0.08, 0.13, neck.z - 0.03),
                           rot=(math.radians(-22), math.radians(-8), -0.3),
                           folds=1.5, amp=0.035, seg=(8, 8)), "mixamorig:Spine2"))
    _place_weapon(sword, rig, "Weapon_L")
    props.append((sword, "Weapon_L"))
    scab = mc.tube(spine2 + Vector((-0.10, 0.16, 0.10)), spine2 + Vector((-0.18, 0.34, -0.62)),
                   0.045, 0.028, M_LEATH, seg=12)
    props.append((scab, "mixamorig:Spine2"))

    mh.attach_props(rig, props)

    old_M = mh.old_rest_matrices(mpa.BONES, "player")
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
        mh.port_action(rig, old_M, bone_map, name, keys, loop)
    mh.push_to_nla(rig, list(mpa.ANIMATIONS.keys()))
    return bm, rig, "chr_player.glb", "player"


# ========================================================================= 裂兵
def outfit_rusher(rig):
    """独眼红光（放在兜帽面部开口处，相对 Head 骨）。"""
    p = []
    head, _ = mh.bone_pos(rig, "mixamorig:Head")
    M_EYE = _mat("ru_Eye", (1.00, 0.14, 0.12), emit=2.4, rough=0.35)
    # Head 骨在颈根/颅底(z≈1.50)，脸在其上方(王冠z≈1.62)；眼光放面部开口处
    p.append((mc.sph(0.042, (0.0, head.y - 0.085, head.z + 0.045), M_EYE,
                     seg=12, scale=(1.5, 0.65, 0.85)), "mixamorig:Head"))
    return p


def build_rusher():
    bm, rig = mh.make_human({
        "macro": {"gender": 1.0, "age": 0.40, "muscle": 0.72, "weight": 0.34,
                  "height": 0.45, "proportions": 0.5},
        "race": {"asian": 0.5, "caucasian": 0.5, "african": 0.0},
        "skin": "skins/young_caucasian_male/young_caucasian_male.mhmat",
        "hair": "",
        "clothes": [],
    })
    _wear(bm, CC0["rusher"])          # 必须最先
    sword = _load_rigid_weapon(bm, rig, "clothes/joepal_crude_sword/joepal_crude_sword.mhclo",
                               (0.55, 0.58, 0.62), "Blade")   # 真·长剑代替图元弯刀
    all_props = mh.props_rusher(rig)   # 破布斗篷 + 图元弯刀（含 Weapon_L 骨）
    props = []
    for p in all_props:
        if p[1] == "Weapon_L":
            bpy.data.objects.remove(p[0], do_unlink=True)   # 丢掉图元弯刀
        else:
            props.append(p)
    props += outfit_rusher(rig)
    _place_weapon(sword, rig, "Weapon_L")
    props.append((sword, "Weapon_L"))
    mh.attach_props(rig, props)
    old_M = mh.old_rest_matrices(mea.BONES["rusher"], "rusher")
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
    for an, (keys, loop, _shot) in mea.ANIMS["rusher"].items():
        mh.port_action(rig, old_M, base_map, an, keys, loop)
    mh.push_to_nla(rig, list(mea.ANIMS["rusher"].keys()))
    return bm, rig, "chr_rusher.glb", "rusher"


# ========================================================================= 铁盾卫
def outfit_shield(rig):
    """肩甲 + 胫甲 + 护颈配件（CC0 gambeson + 桶盔已在 build 加载）。"""
    p = []
    M_PLATE = _mat("sh_Plate", (0.36, 0.40, 0.50), rough=0.42, metal=0.7, tex="metal")
    M_ARMOR = _mat("sh_Armor", (0.16, 0.20, 0.30), rough=0.5, metal=0.55, tex="metal")
    for side in ("Left", "Right"):
        ah, _ = _bone(rig, "mixamorig:%sArm" % side)
        lh, lt = _bone(rig, "mixamorig:%sLeg" % side)
        p.append((mc.sph(0.118, ah, M_PLATE, seg=14, scale=(1.0, 0.82, 0.96)), "mixamorig:%sArm" % side))
        p.append((mc.tube(lh, lt, 0.122, 0.104, M_PLATE, seg=12), "mixamorig:%sLeg" % side))
    spine2, _ = _bone(rig, "mixamorig:Spine2")
    p.append((mc.torus(0.158, 0.024, (0, 0, spine2.z + 0.30), M_ARMOR, mseg=22, nseg=6), "mixamorig:Spine2"))
    return p


def build_shield():
    bm, rig = mh.make_human({
        "macro": {"gender": 1.0, "age": 0.55, "muscle": 0.85, "weight": 0.62,
                  "height": 0.70, "proportions": 0.6},
        "race": {"asian": 0.35, "caucasian": 0.65, "african": 0.0},
        "skin": "skins/middleage_caucasian_male/middleage_caucasian_male.mhmat",
        "hair": "",
        "clothes": [],
    })
    _wear(bm, CC0["shield"])          # 必须最先
    hammer = _load_rigid_weapon(bm, rig, "clothes/culturalibre_war_hammer/culturalibre_war_hammer.mhclo",
                                (0.55, 0.58, 0.62), None)   # 真·战锤代替图元短锤
    all_props = mh.props_shield(rig)   # 裙甲 + 大盾 + 图元短锤（含 Shield/Weapon_L 骨）
    props = []
    for p in all_props:
        if p[1] == "Weapon_L":
            bpy.data.objects.remove(p[0], do_unlink=True)   # 丢掉图元短锤
        else:
            props.append(p)
    props += outfit_shield(rig)
    _place_weapon(hammer, rig, "Weapon_L")
    props.append((hammer, "Weapon_L"))
    mh.attach_props(rig, props)
    old_M = mh.old_rest_matrices(mea.BONES["shield"], "shield")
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
    for an, (keys, loop, _shot) in mea.ANIMS["shield"].items():
        mh.port_action(rig, old_M, base_map, an, keys, loop)
    mh.push_to_nla(rig, list(mea.ANIMS["shield"].keys()))
    return bm, rig, "chr_shield.glb", "shield"


# ========================================================================= 影弓手
def outfit_shooter(rig):
    """三眼绿光（放在兜帽面部开口处，相对 Head 骨）。"""
    p = []
    head, _ = mh.bone_pos(rig, "mixamorig:Head")
    M_EYE = _mat("st_Eye", (0.50, 1.00, 0.72), emit=2.0, rough=0.35)
    for k in (0, 1, -1):
        p.append((mc.sph(0.024, (k * 0.046, head.y - 0.082, head.z + 0.040 + (0.0 if k == 0 else 0.010)),
                          M_EYE, seg=10, scale=(1.3, 0.7, 0.9)), "mixamorig:Head"))
    return p


def build_shooter():
    bm, rig = mh.make_human({
        "macro": {"gender": 0.0, "age": 0.38, "muscle": 0.55, "weight": 0.38,
                  "height": 0.45, "proportions": 0.55},
        "race": {"asian": 0.5, "caucasian": 0.5, "african": 0.0},
        "skin": "skins/young_asian_female/young_asian_female.mhmat",
        "hair": "",
        "clothes": [],
    })
    _wear(bm, CC0["shooter"])         # 必须最先
    bow = _load_rigid_weapon(bm, rig, "clothes/culturalibre_wooden_bow/culturalibre_wooden_bow.mhclo",
                             (0.45, 0.30, 0.16), "Bow")   # 真·木弓代替图元长弓
    all_props = mh.props_shooter(rig)  # 披风 + 图元长弓 + 箭袋（含 Bow 骨）
    props = []
    for p in all_props:
        if p[1] == "Bow":
            bpy.data.objects.remove(p[0], do_unlink=True)   # 丢掉图元长弓
        else:
            props.append(p)
    props += outfit_shooter(rig)
    _place_weapon(bow, rig, "Bow", center_grip=True)
    props.append((bow, "Bow"))
    mh.attach_props(rig, props)
    old_M = mh.old_rest_matrices(mea.BONES["shooter"], "shooter")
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
    for an, (keys, loop, _shot) in mea.ANIMS["shooter"].items():
        mh.port_action(rig, old_M, base_map, an, keys, loop)
    mh.push_to_nla(rig, list(mea.ANIMS["shooter"].keys()))
    return bm, rig, "chr_shooter.glb", "shooter"


# ========================================================================= 主流程
BUILDERS = {
    "player": build_player,
    "rusher": build_rusher,
    "shield": build_shield,
    "shooter": build_shooter,
}


def _armature_meshes(rig):
    return [o for o in bpy.data.objects if o.type == 'MESH'
            and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]


def main():
    only = None
    for a in sys.argv:
        if a in BUILDERS:
            only = a
    todo = [only] if only else list(BUILDERS.keys())
    for kind in todo:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = FPS
        bm, rig, glb, name = BUILDERS[kind]()
        mh.cleanup_scene(rig)
        _strip_extras(rig, keep_head=(kind in ("player", "shield")))
        meshes = _armature_meshes(rig)
        _normalize_size(rig, meshes, TARGET_H[kind])
        meshes = _armature_meshes(rig)
        mh.export_character(rig, meshes, os.path.join(OUT_DIR, glb), 1024 if kind == "player" else 768)
        _render_docs(name, meshes, rig)
        print("[v2] 完成 %s" % name)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("[v2] 全部完成")


if __name__ == "__main__":
    main()
