#!/usr/bin/env python3
"""程序化生成 PBR 贴图（albedo + normal），给 Blender 角色脚本用。

纯 PIL 实现，不依赖 Blender / 外部素材：
  blender 里的材质用「颜色 × 纹理」的方式上色，所以贴图本身带材料色，
  只叠加明暗噪声与凹凸法线 —— 这样纯色「塑料积木」就有布纹 / 皮纹 / 金属拉丝了。

运行： python3 tools/gen_textures.py
输出： assets/textures/<kind>_albedo.png / <kind>_normal.png（256×256，可平铺）
"""
import os
import math
import random
from PIL import Image

ROOT = os.path.expanduser("~/gamedev/3d-echo")
OUT = os.path.join(ROOT, "assets/textures")
os.makedirs(OUT, exist_ok=True)
SIZE = 256


# ---------------------------------------------------------------- 噪声
def _value_noise(size, cells, seed=0):
    """可平铺的 value noise（双线性插值）"""
    rnd = random.Random(seed)
    g = [[rnd.random() for _ in range(cells)] for _ in range(cells)]
    out = [[0.0] * size for _ in range(size)]
    scale = cells / size
    for y in range(size):
        fy = y * scale
        y0 = int(fy) % cells
        y1 = (y0 + 1) % cells
        ty = fy - int(fy)
        ty = ty * ty * (3 - 2 * ty)
        row0, row1 = g[y0], g[y1]
        for x in range(size):
            fx = x * scale
            x0 = int(fx) % cells
            x1 = (x0 + 1) % cells
            tx = fx - int(fx)
            tx = tx * tx * (3 - 2 * tx)
            a = row0[x0] * (1 - tx) + row0[x1] * tx
            b = row1[x0] * (1 - tx) + row1[x1] * tx
            out[y][x] = a * (1 - ty) + b * ty
    return out


def _fbm(size, base_cells, octaves, seed=0):
    acc = [[0.0] * size for _ in range(size)]
    amp = 1.0
    total = 0.0
    cells = base_cells
    for o in range(octaves):
        n = _value_noise(size, cells, seed + o * 17)
        for y in range(size):
            for x in range(size):
                acc[y][x] += n[y][x] * amp
        total += amp
        amp *= 0.5
        cells *= 2
    for y in range(size):
        for x in range(size):
            acc[y][x] /= total
    return acc


# ---------------------------------------------------------------- 图案
def pattern(kind, size=SIZE, seed=7):
    if kind == "cloth":
        # 经纬编织 + 大褶皱
        h = _fbm(size, 4, 4, seed)
        out = [[0.0] * size for _ in range(size)]
        for y in range(size):
            for x in range(size):
                weave = 0.5 + 0.5 * math.sin(x * math.pi * 0.5) * math.sin(y * math.pi * 0.5)
                folds = 0.5 + 0.5 * math.sin((x + y * 0.4) * 2 * math.pi / size * 3)
                out[y][x] = 0.42 * weave + 0.36 * h[y][x] + 0.22 * folds
        return out
    if kind == "leather":
        h = _fbm(size, 6, 5, seed)
        fine = _fbm(size, 40, 2, seed + 3)
        out = [[0.0] * size for _ in range(size)]
        for y in range(size):
            for x in range(size):
                pore = 1.0 if fine[y][x] < 0.36 else 0.0
                out[y][x] = 0.72 * h[y][x] + 0.28 * fine[y][x] - 0.22 * pore
        return out
    if kind == "metal":
        h = _fbm(size, 3, 3, seed)
        out = [[0.0] * size for _ in range(size)]
        rnd = random.Random(seed)
        streak = [rnd.random() for _ in range(size)]
        for y in range(size):
            for x in range(size):
                brushed = 0.55 + 0.45 * streak[y]
                scratch = 0.25 if ((x * 7 + y * 3) % 97) < 2 else 0.0
                out[y][x] = 0.55 * brushed + 0.35 * h[y][x] + scratch
        return out
    if kind == "stone":
        h = _fbm(size, 5, 5, seed)
        out = [[0.0] * size for _ in range(size)]
        for y in range(size):
            for x in range(size):
                v = h[y][x]
                crack = 1.0 if abs(v - 0.5) < 0.022 else 0.0
                out[y][x] = v - 0.45 * crack
        return out
    if kind == "wood":
        h = _fbm(size, 4, 4, seed)
        out = [[0.0] * size for _ in range(size)]
        for y in range(size):
            for x in range(size):
                ring = 0.5 + 0.5 * math.sin((y * 0.16 + h[y][x] * 5.0) * math.pi)
                out[y][x] = 0.6 * ring + 0.4 * h[y][x]
        return out
    if kind == "skin":
        return _fbm(size, 8, 3, seed)
    return _fbm(size, 6, 4, seed)


def normal_from_height(h, strength=2.2, size=SIZE):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            l = h[y][(x - 1) % size]
            r = h[y][(x + 1) % size]
            u = h[(y - 1) % size][x]
            d = h[(y + 1) % size][x]
            dx = (r - l) * strength
            dy = (d - u) * strength
            length = math.sqrt(dx * dx + dy * dy + 1.0)
            nx, ny, nz = -dx / length, -dy / length, 1.0 / length
            px[x, y] = (
                int(max(0, min(255, (nx * 0.5 + 0.5) * 255))),
                int(max(0, min(255, (ny * 0.5 + 0.5) * 255))),
                int(max(0, min(255, (nz * 0.5 + 0.5) * 255))),
            )
    return img


# ---------------------------------------------------------------- 输出
KINDS = {
    "cloth":  (2.0, 1.5),
    "leather": (2.6, 1.9),
    "metal":  (1.2, 1.1),
    "stone":  (3.0, 2.1),
    "wood":   (2.0, 1.6),
    "skin":   (0.8, 0.5),
}

# 材质名 → 图案（blender 脚本按这个名字取贴图）
NAMES = {
    "cloth": "cloth", "leather": "leather", "metal": "metal",
    "stone": "stone", "wood": "wood", "skin": "skin",
}

if __name__ == "__main__":
    for kind, (n_str, _unused) in KINDS.items():
        h = pattern(kind)
        # 高度图本身存一份灰度 albedo（blender 里用颜色因子乘它）
        alb = Image.new("RGB", (SIZE, SIZE))
        px = alb.load()
        for y in range(SIZE):
            for x in range(SIZE):
                v = int(max(0, min(255, (0.55 + 0.45 * (h[y][x] - 0.5) * 2.0) * 255)))
                px[x, y] = (v, v, v)
        alb.save(os.path.join(OUT, "%s_albedo.png" % kind))
        normal_from_height(h, n_str).save(os.path.join(OUT, "%s_normal.png" % kind))
        print("[tex] %-8s albedo + normal" % kind)
    print("[tex] 输出目录:", OUT)
