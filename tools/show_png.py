#!/usr/bin/env python3
"""在纯终端里预览 PNG（ANSI 真彩色 + 半块字符），没有图形界面时用

用法：
  python3 tools/show_png.py docs/map-view-top.png            # 默认 100x46
  python3 tools/show_png.py docs/map-arena-preview.png 120   # 指定宽度
  python3 tools/show_png.py docs/*.png  --stretch            # 拉伸填满（不规则比例）
终端需支持真彩色（VS Code 终端、Windows Terminal、iTerm2、大多数 Linux 终端都支持）
"""
import sys
import os
from PIL import Image

UP = "▀"        # 上半块：前景色=上像素，背景色=下像素


def show(path, width=100, stretch=False):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    width = max(20, min(width, 200))
    # 终端字符高宽比约 1:2，所以按 2 倍像素行压缩
    rows = max(4, int(round(width * h / w * (1.0 if stretch else 0.5))))
    im = im.resize((width, rows * 2))
    px = im.load()
    out = [f"\033[1m{os.path.basename(path)}  ({w}x{h})\033[0m"]
    for y in range(rows):
        line = []
        for x in range(width):
            r1, g1, b1 = px[x, y * 2]
            r2, g2, b2 = px[x, y * 2 + 1]
            line.append("\033[38;2;%d;%d;%dm\033[48;2;%d;%d;%dm%s" % (r1, g1, b1, r2, g2, b2, UP))
        out.append("".join(line) + "\033[0m")
    print("\n".join(out))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    stretch = "--stretch" in sys.argv
    width = 100
    files = []
    for a in args:
        if a.isdigit():
            width = int(a)
        else:
            files.append(a)
    if not files:
        print(__doc__)
        sys.exit(1)
    for f in files:
        show(f, width, stretch)
