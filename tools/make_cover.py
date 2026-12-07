#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每集不同的 Podcast 封面（3000x3000 JPG）。全部是原創圖形與文字，不使用任何影片截圖或人物照片。
「總務碎碎念」Logo 固定壓在上方左或右邊角（儲存庫根目錄若有 logo.png 就用它，否則用文字標誌）。

風格由集數自動決定，四個維度各自用互質的步長輪替，所以連續很多集都不會重複：
  24 種配色 × 12 種背景圖樣 × 6 種版面 × 5 種字體與標籤處理（組合循環一百二十集才重複）

用法：
  python3 tools/make_cover.py --number 13 --date 2026.12.08 \
     --kicker "Claude 應用" --line1 "Claude 新功能" --line2 "三步驟上手" --line3 "" \
     --credit "出處：Anthropic 官方發布說明" --out covers/20261208.jpg
可用 --palette(0-23) --pattern(0-11) --layout(0-5) --treat(0-4) 手動指定；--list 列出前三十集的風格。
"""
import argparse, math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

S = 3000
F = "/usr/share/fonts/opentype/noto/"
SANS_BLACK, SANS_BOLD, SANS_REG = F + "NotoSansCJK-Black.ttc", F + "NotoSansCJK-Bold.ttc", F + "NotoSansCJK-Regular.ttc"
SERIF_BLACK, SERIF_BOLD = F + "NotoSerifCJK-Black.ttc", F + "NotoSerifCJK-Bold.ttc"

# 背景, 圖樣線色, 主標字色, 強調色, 小字色, Logo 色
PALETTES = [
    ("#0E1B2C", "#27507F", "#FFFFFF", "#FFB347", "#CFE0F5", "#9CC1EC"),  # 0 深藍＋琥珀
    ("#14281F", "#2F6B4F", "#FFFFFF", "#F2D16B", "#D5EBDD", "#8FD1AE"),  # 1 深綠＋金
    ("#2A1636", "#6A3A86", "#FFFFFF", "#FF8FB1", "#EBD8F5", "#C79BE0"),  # 2 深紫＋粉
    ("#2B1A14", "#8A4A2C", "#FFFFFF", "#FFC27A", "#F3DFCF", "#E3A77C"),  # 3 深棕＋橘
    ("#10242B", "#2C7A8C", "#FFFFFF", "#7DE3D0", "#D3EEF3", "#8CCFDC"),  # 4 深青＋薄荷
    ("#2B1620", "#9A3550", "#FFFFFF", "#FFD36E", "#F6D9E0", "#E58FA6"),  # 5 酒紅＋黃
    ("#1B1F2B", "#4A5578", "#FFFFFF", "#8EC5FF", "#DDE3F2", "#A9B6DB"),  # 6 灰藍＋天藍
    ("#0A0A0A", "#3A3A3A", "#FFFFFF", "#FFE600", "#D9D9D9", "#FFE600"),  # 7 黑＋亮黃
    ("#0B2A6F", "#2F5FD0", "#FFFFFF", "#FFD23F", "#D6E2FF", "#9DBBFF"),  # 8 鈷藍＋黃
    ("#1F0F3F", "#5A3FB0", "#FFFFFF", "#5CF2C8", "#E0D9FA", "#B7A5F5"),  # 9 靛紫＋薄荷
    ("#3A0F0F", "#A03A2C", "#FFFFFF", "#FFB86B", "#F5D9D2", "#F0A08F"),  # 10 暗紅＋橘
    ("#0F3B2E", "#1F8A63", "#FFFFFF", "#FFEB85", "#D3F2E4", "#7FE0B5"),  # 11 祖母綠＋淡黃
    ("#2E2A1F", "#6B6A3A", "#FFFFFF", "#E8E27A", "#E9E7CF", "#C9C77A"),  # 12 橄欖＋黃
    ("#19212E", "#3E5A7A", "#FFFFFF", "#FF7A59", "#D9E3F0", "#FF9C82"),  # 13 鋼藍＋珊瑚
    ("#330F2E", "#8A2F7F", "#FFFFFF", "#FFC857", "#F3D6EE", "#E88BD9"),  # 14 梅紫＋黃
    ("#F2EDE2", "#CBBF9F", "#17202B", "#D9482B", "#4A4F57", "#17202B"),  # 15 米色（淺）
    ("#E8F1F8", "#B9D3E8", "#10263D", "#1F6FD1", "#3B5368", "#10263D"),  # 16 冰藍（淺）
    ("#FBE9EC", "#F0BAC4", "#3A1020", "#C2185B", "#6B4A52", "#3A1020"),  # 17 淡粉（淺）
    ("#E9F5EC", "#B6DFC2", "#0F3322", "#14804A", "#3F6A52", "#0F3322"),  # 18 薄荷（淺）
    ("#FFF4CC", "#F2D675", "#2E2200", "#B35C00", "#6B5A2A", "#2E2200"),  # 19 奶油黃（淺）
    ("#EDEAF7", "#C7BEE8", "#1F1640", "#5B3FD1", "#5A5278", "#1F1640"),  # 20 薰衣草（淺）
    ("#FFE7D6", "#F5BC98", "#3A1A08", "#D2490F", "#6E4A38", "#3A1A08"),  # 21 蜜桃（淺）
    ("#D9392B", "#F0705F", "#FFFFFF", "#FFE9A8", "#FFE0DC", "#FFFFFF"),  # 22 大紅
    ("#F5C400", "#FFDE5C", "#121212", "#1F3FBF", "#3A3000", "#121212"),  # 23 亮黃
]
PATTERNS = ["circles", "dots", "stripes", "waves", "rays", "squares", "grid", "bars", "blobs", "arcs", "chevrons", "triangles"]
LAYOUTS = ["左下", "置中", "靠上", "右下", "色帶", "巨型集數"]
TREATS = ["黑體＋膠囊標籤", "明體＋強調首行", "黑體＋括號標籤＋強調末行", "明體＋底線標籤", "粗體＋外框標籤"]


def style_for(n):
    return dict(palette=(n * 7) % 24, pattern=(n * 5) % 12, layout=n % 6, treat=(n * 3 + 1) % 5)


def _idx(path):
    for i in range(8):
        try:
            f = ImageFont.truetype(path, 20, index=i)
        except Exception:
            break
        if "TC" in " ".join(f.getname()):
            return i
    return 0


def font(path, size):
    return ImageFont.truetype(path, size, index=_idx(path))


def lum(hexc):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def draw_pattern(img, d, kind, color, rnd):
    if kind == "circles":
        cx, cy = rnd.choice([(2200, 700), (2300, 500), (2000, 900), (700, 2300)])
        for r in range(150, 4400, 190):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=7)
    elif kind == "dots":
        step = 150
        for y in range(60, S, step):
            for x in range(60 + (y // step % 2) * step // 2, S, step):
                rr = 8 + 16 * max(0.0, (x - 400) / S)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=color)
    elif kind == "stripes":
        for k in range(-S, S * 2, 170):
            d.line([(k, S), (k + S, 0)], fill=color, width=14)
    elif kind == "waves":
        for k in range(0, 26):
            y0 = 150 + k * 125
            pts = [(x, y0 + 70 * math.sin(x / 260 + k * 0.6)) for x in range(0, S + 40, 20)]
            d.line(pts, fill=color, width=8)
    elif kind == "rays":
        cx, cy = rnd.choice([(2300, 600), (2400, 2400), (600, 2400), (500, 600)])
        for a in range(0, 360, 6):
            d.line([(cx, cy), (cx + 5000 * math.cos(math.radians(a)), cy + 5000 * math.sin(math.radians(a)))], fill=color, width=6)
    elif kind == "squares":
        for k in range(1, 12):
            m = k * 120
            x0, y0, x1, y1 = 700 + m, -300 + m, 3900 - m, 3600 - m
            if x1 - x0 > 20 and y1 - y0 > 20:
                d.rectangle([x0, y0, x1, y1], outline=color, width=8)
    elif kind == "grid":
        for k in range(0, S, 150):
            d.line([(k, 0), (k, S)], fill=color, width=4)
            d.line([(0, k), (S, k)], fill=color, width=4)
        for k in range(0, S, 600):
            d.line([(k, 0), (k, S)], fill=color, width=10)
            d.line([(0, k), (S, k)], fill=color, width=10)
    elif kind == "bars":  # 像音訊等化器
        w = 90
        for i, x in enumerate(range(80, S, w + 40)):
            h = 250 + int(900 * abs(math.sin(i * 0.55 + rnd.random() * 0.6)))
            d.rectangle([x, 900 - h // 2, x + w, 900 + h // 2], fill=color)
    elif kind == "blobs":
        ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        c = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        for _ in range(7):
            r = rnd.randint(300, 800)
            x, y = rnd.randint(0, S), rnd.randint(0, 1700)
            od.ellipse([x - r, y - r, x + r, y + r], fill=c + (110,))
        img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"))
    elif kind == "arcs":
        for corner in [(0, 0), (S, S)]:
            for r in range(250, 3600, 260):
                d.arc([corner[0] - r, corner[1] - r, corner[0] + r, corner[1] + r], 0, 360, fill=color, width=10)
    elif kind == "chevrons":
        for k in range(-4, 16):
            y = k * 210
            d.line([(0, y + 350), (S // 2, y), (S, y + 350)], fill=color, width=14)
    elif kind == "triangles":
        s = 300
        for r in range(0, S // s + 1):
            for c in range(0, S // s + 2):
                x, y = c * s - (r % 2) * s // 2, r * s
                if (r + c) % 3 == 0:
                    d.polygon([(x, y + s), (x + s // 2, y), (x + s, y + s)], outline=color, width=8)


def fit(text, path, max_w, start, min_size=140):
    size = start
    while size > min_size:
        f = font(path, size)
        if f.getlength(text) <= max_w:
            return f
        size -= 10
    return font(path, min_size)


def put_logo(img, d, pal, corner):
    pad = 130
    p = Path(__file__).resolve().parent.parent / "logo.png"
    if p.exists():
        lg = Image.open(p).convert("RGBA")
        h = 260
        lg = lg.resize((int(lg.width * h / lg.height), h))
        x = pad if corner == "left" else S - pad - lg.width
        img.paste(lg, (x, pad), lg)
        return
    f = font(SANS_BLACK, 150)
    t = "總務碎碎念"
    w = int(f.getlength(t))
    x = pad if corner == "left" else S - pad - w
    d.text((x, pad), t, font=f, fill=pal[5])
    d.rectangle([x, pad + 190, x + w, pad + 202], fill=pal[3])


def ax(f, text, left, right, mode):
    w = f.getlength(text)
    return left if mode == "l" else (right - w if mode == "r" else (S - w) / 2)


def make(a):
    st = style_for(a.number)
    for k in ("palette", "pattern", "layout", "treat"):
        if getattr(a, k) is not None:
            st[k] = getattr(a, k)
    pal = PALETTES[st["palette"] % 24]
    kind = PATTERNS[st["pattern"] % 12]
    layout, treat = st["layout"] % 6, st["treat"] % 5
    rnd = random.Random(a.number * 7919)
    bg, line, main, acc, small, logoc = pal
    head_path = SERIF_BLACK if treat in (1, 3) else (SANS_BOLD if treat == 4 else SANS_BLACK)
    acc_line = {0: 1, 1: 0, 2: 2, 3: 1, 4: 0}[treat]  # 哪一行用強調色

    img = Image.new("RGB", (S, S), bg)
    d = ImageDraw.Draw(img)
    draw_pattern(img, d, kind, line, rnd)
    d = ImageDraw.Draw(img)
    put_logo(img, d, pal, "left" if a.number % 2 else "right")

    left, right = 170, S - 170
    maxw = right - left
    mode = {0: "l", 1: "c", 2: "l", 3: "r", 4: "l", 5: "l"}[layout]
    texts = [t for t in (a.line1, a.line2, a.line3) if t]
    nl = len(texts)
    fonts = [fit(t, head_path, maxw, sz) for t, sz in zip(texts, [420, 420, 330])]
    gap = 1.18
    total = sum(int(f.size * gap) for f in fonts)
    if layout == 2:
        y = 700
    elif layout == 1:
        y = (S - total) // 2 + 100
    elif layout == 4:
        y = S - 700 - total
    else:
        y = S - 540 - total
    ytop = y
    if layout == 4:  # 色帶高度依文字總高決定
        d.rectangle([0, ytop - 150, S, ytop + total + 130], fill=acc)
    if layout == 5:  # 巨型集數字（很淡的背景字，放在上半部，不蓋到主標）
        gf = font(SANS_BLACK, 900)
        txt = f"{a.number}"
        mix = lambda c1, c2, t: "#%02X%02X%02X" % tuple(int(int(c1[i:i+2], 16) * (1 - t) + int(c2[i:i+2], 16) * t) for i in (1, 3, 5))
        d.text(((S - gf.getlength(txt)) / 2, 260), txt, font=gf, fill=mix(bg, line, 0.55))

    dark_acc = lum(acc) > 0.5
    on_acc = "#111111" if dark_acc else "#FFFFFF"

    # 類別標籤
    kf = font(SERIF_BOLD if treat == 3 else SANS_BOLD, 96)
    kt = f"【{a.kicker}】" if treat == 2 else a.kicker
    kw = int(kf.getlength(kt))
    ky = ytop - (150 + 250) if layout == 4 else ytop - 250
    pill = treat in (0, 1, 4)
    boxw = kw + 110 if pill else kw
    kx = ax(kf, "x" * 1, left, right, mode)  # 佔位
    kx = left if mode == "l" else (right - boxw if mode == "r" else (S - boxw) / 2)
    if treat in (0, 1):
        d.rounded_rectangle([kx, ky, kx + boxw, ky + 170], radius=85, fill=acc)
        d.text((kx + 55, ky + 20), kt, font=kf, fill=on_acc)
    elif treat == 4:
        d.rounded_rectangle([kx, ky, kx + boxw, ky + 170], radius=85, outline=acc, width=10)
        d.text((kx + 55, ky + 20), kt, font=kf, fill=acc)
    elif treat == 2:
        d.text((kx, ky + 20), kt, font=kf, fill=acc)
    else:
        d.text((kx, ky + 20), kt, font=kf, fill=acc)
        d.rectangle([kx, ky + 150, kx + kw, ky + 162], fill=acc)

    # 主標
    for i, (t, f) in enumerate(zip(texts, fonts)):
        if layout == 4:
            col = bg if lum(acc) > 0.35 else "#FFFFFF"
        else:
            col = acc if (i == acc_line or nl == 1) else main
        d.text((ax(f, t, left, right, mode), y), t, font=f, fill=col)
        y += int(f.size * gap)

    # 底部
    ff = font(SANS_BOLD, 100)
    et = f"EP{a.number}  ｜  {a.date}"
    d.text((ax(ff, et, left, right, mode), S - 400), et, font=ff, fill=small)
    if a.credit:
        cf = fit(a.credit, SANS_REG, maxw, 76, 50)
        d.text((ax(cf, a.credit, left, right, mode), S - 260), a.credit, font=cf, fill=small)
    nf = font(SANS_REG, 54)
    nt = "總務碎碎念｜AI 前線　封面為原創設計，非影片截圖"
    d.text((ax(nf, nt, left, right, mode), S - 150), nt, font=nf, fill=small)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    q = 88
    while True:
        img.save(out, "JPEG", quality=q, optimize=True)
        if out.stat().st_size < 500_000 or q <= 50:
            break
        q -= 6
    print(f"{out}  {out.stat().st_size // 1024} KB  配色{st['palette']} 圖樣{kind} 版面{LAYOUTS[layout]} 字體{TREATS[treat]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--number", type=int)
    ap.add_argument("--date", default="")
    ap.add_argument("--kicker", default="AI 應用")
    ap.add_argument("--line1", default="")
    ap.add_argument("--line2", default="")
    ap.add_argument("--line3", default="")
    ap.add_argument("--credit", default="")
    ap.add_argument("--palette", type=int)
    ap.add_argument("--pattern", type=int)
    ap.add_argument("--layout", type=int)
    ap.add_argument("--treat", type=int)
    ap.add_argument("--out")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for n in range(1, 31):
            s = style_for(n)
            print(n, "配色", s["palette"], PATTERNS[s["pattern"]], LAYOUTS[s["layout"]], TREATS[s["treat"]])
        return
    assert a.number and a.line1 and a.out, "需要 --number --line1 --out"
    make(a)


if __name__ == "__main__":
    main()
