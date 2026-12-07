#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每集不同的 Podcast 封面（3000x3000 JPG）。全部是原創圖形與文字，不使用任何影片截圖或人物照片。
右上或左上固定壓「總務碎碎念」Logo（若儲存庫有 logo.png 就用它，否則用文字標誌）。

用法：
  python3 tools/make_cover.py --number 13 --date 2026.12.08 \
     --kicker "Claude 應用" --line1 "Claude 新功能" --line2 "三步驟上手" --line3 "" \
     --credit "出處：Anthropic 官方發布說明" --out covers/20261208.jpg
外觀由集數決定（配色與圖樣輪替），所以每天都不一樣；也可用 --palette / --pattern 指定。
"""
import argparse, math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

S = 3000
FONT_BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

# (背景, 圖樣線色, 主標白, 強調色, 小字色, Logo 底色)
PALETTES = [
    ("#0E1B2C", "#27507F", "#FFFFFF", "#FFB347", "#CFE0F5", "#9CC1EC"),  # 深藍＋琥珀（原版）
    ("#14281F", "#2F6B4F", "#FFFFFF", "#F2D16B", "#D5EBDD", "#8FD1AE"),  # 深綠＋金
    ("#2A1636", "#6A3A86", "#FFFFFF", "#FF8FB1", "#EBD8F5", "#C79BE0"),  # 深紫＋粉
    ("#2B1A14", "#8A4A2C", "#FFFFFF", "#FFC27A", "#F3DFCF", "#E3A77C"),  # 深棕＋橘
    ("#10242B", "#2C7A8C", "#FFFFFF", "#7DE3D0", "#D3EEF3", "#8CCFDC"),  # 深青＋薄荷
    ("#2B1620", "#9A3550", "#FFFFFF", "#FFD36E", "#F6D9E0", "#E58FA6"),  # 酒紅＋黃
    ("#1B1F2B", "#4A5578", "#FFFFFF", "#8EC5FF", "#DDE3F2", "#A9B6DB"),  # 灰藍＋天藍
    ("#F2EDE2", "#CBBF9F", "#17202B", "#D9482B", "#4A4F57", "#17202B"),  # 淺米色（深字）
]
PATTERNS = ["circles", "dots", "stripes", "waves", "rays", "squares"]


def font(path, size):
    return ImageFont.truetype(path, size, index=_tc_index(path))


def _tc_index(path):
    # 找到「TC」字體的索引
    for i in range(8):
        try:
            f = ImageFont.truetype(path, 20, index=i)
        except Exception:
            break
        if "TC" in " ".join(f.getname()):
            return i
    return 0


def draw_pattern(d, kind, color, rnd):
    if kind == "circles":
        cx, cy = rnd.choice([(2200, 700), (2300, 500), (2000, 900)])
        for r in range(150, 4200, 190):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=7)
    elif kind == "dots":
        step = 150
        for y in range(60, S, step):
            for x in range(60 + (y // step % 2) * step // 2, S, step):
                rr = 7 + 16 * max(0.0, (x - 600) / S) * max(0.0, 1 - y / S * 0.6)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=color)
    elif kind == "stripes":
        for k in range(-S, S * 2, 170):
            d.line([(k, S), (k + S, 0)], fill=color, width=14)
    elif kind == "waves":
        for k in range(0, 24):
            y0 = 200 + k * 130
            pts = [(x, y0 + 70 * math.sin(x / 260 + k * 0.6)) for x in range(0, S + 40, 20)]
            d.line(pts, fill=color, width=8)
    elif kind == "rays":
        cx, cy = rnd.choice([(2300, 600), (2400, 2400), (600, 2400)])
        for a in range(0, 360, 6):
            x2 = cx + 5000 * math.cos(math.radians(a))
            y2 = cy + 5000 * math.sin(math.radians(a))
            d.line([(cx, cy), (x2, y2)], fill=color, width=6)
    elif kind == "squares":
        for k in range(1, 12):
            m = k * 120
            x0, y0, x1, y1 = 700 + m, -300 + m, 3900 - m, 3600 - m
            if x1 - x0 > 20 and y1 - y0 > 20:
                d.rectangle([x0, y0, x1, y1], outline=color, width=8)


def fit(text, path, max_w, start, min_size=140):
    size = start
    while size > min_size:
        f = font(path, size)
        if f.getlength(text) <= max_w:
            return f
        size -= 10
    return font(path, min_size)


def logo(img, d, pal, corner):
    pad = 130
    p = Path(__file__).resolve().parent.parent / "logo.png"
    if p.exists():
        lg = Image.open(p).convert("RGBA")
        h = 260
        lg = lg.resize((int(lg.width * h / lg.height), h))
        x = pad if corner == "left" else S - pad - lg.width
        img.paste(lg, (x, pad), lg)
        return
    f = font(FONT_BLACK, 150)
    t = "總務碎碎念"
    w = int(f.getlength(t))
    x = pad if corner == "left" else S - pad - w
    d.text((x, pad), t, font=f, fill=pal[5])
    d.rectangle([x, pad + 190, x + w, pad + 202], fill=pal[3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--number", type=int, required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--kicker", default="AI 應用")
    ap.add_argument("--line1", required=True)
    ap.add_argument("--line2", default="")
    ap.add_argument("--line3", default="")
    ap.add_argument("--credit", default="")
    ap.add_argument("--palette", type=int)
    ap.add_argument("--pattern")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rnd = random.Random(a.number * 7919)
    pal = PALETTES[(a.palette if a.palette is not None else a.number * 3 + 1) % len(PALETTES)]
    kind = a.pattern or PATTERNS[(a.number * 5 + 2) % len(PATTERNS)]
    corner = "left" if a.number % 2 else "right"  # 左右輪替，Logo 位置仍固定在上方邊角

    img = Image.new("RGB", (S, S), pal[0])
    d = ImageDraw.Draw(img)
    draw_pattern(d, kind, pal[1], rnd)
    logo(img, d, pal, corner)

    left = 170
    maxw = S - 2 * left
    # 主標（最多三行，第二行用強調色）；整塊靠底對齊，避免和底部文字重疊
    lines = [(t, c, sz) for t, c, sz in [(a.line1, pal[2], 420), (a.line2, pal[3], 420), (a.line3, pal[2], 330)] if t]
    fonts = [fit(t, FONT_BLACK, maxw, sz) for t, c, sz in lines]
    total = sum(int(f.size * 1.18) for f in fonts)
    y = S - 520 - total
    # 類別標籤
    kf = font(FONT_BOLD, 96)
    kw = int(kf.getlength(a.kicker))
    ky = y - 240
    d.rounded_rectangle([left, ky, left + kw + 110, ky + 170], radius=85, fill=pal[3])
    d.text((left + 55, ky + 20), a.kicker, font=kf, fill=pal[0] if pal[0] != "#F2EDE2" else "#FFFFFF")
    for (t, c, sz), f in zip(lines, fonts):
        d.text((left, y), t, font=f, fill=c)
        y += int(f.size * 1.18)

    # 底部：集數日期、出處
    ff = font(FONT_BOLD, 100)
    d.text((left, S - 400), f"EP{a.number}  ｜  {a.date}", font=ff, fill=pal[4])
    if a.credit:
        cf = fit(a.credit, FONT_REG, maxw, 76, 50)
        d.text((left, S - 260), a.credit, font=cf, fill=pal[4])
    d.text((left, S - 150), "總務碎碎念｜AI 前線　封面為原創設計，非影片截圖", font=font(FONT_REG, 54), fill=pal[4])

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    q = 88
    while True:
        img.save(out, "JPEG", quality=q, optimize=True)
        if out.stat().st_size < 500_000 or q <= 50:
            break
        q -= 6
    print(f"{out}  {out.stat().st_size // 1024} KB  palette/pattern={pal[0]}/{kind}")


if __name__ == "__main__":
    main()
