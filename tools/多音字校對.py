#!/usr/bin/env python3
"""配音前的多音字校對（只用標準函式庫，Mac 與雲端都能跑）。2026-12-22

用法：python3 多音字校對.py <稿子.txt 或 標註稿.annot.txt> [--say '甲=乙,…'] [--json 報告.json] [--quiet]
  標註稿的 H|／M| 與 @標記會自動去掉。行號＝第幾個非空白行（和 plan.json 的行號相同）。
輸出：
  ✗ 要判斷：讀音表沒收這個用法，或同一詞有兩種讀法 → 看意思決定；沒收的就補進 多音字讀音表.txt
  △ 要用耳朵聽：讀音確定，但是少見的那個讀音，語音模型容易念成常見的 → 送字音老師預檢、成品逐一聽
  △ 兩岸讀音：模型容易念成大陸讀音
  △ 已知易念錯：不是多音字，但過去實際念錯過（易念錯詞.txt），還沒進唸錯字替換表
有 ✗ 就 exit 1，處理完才送配音。
限制：這支看的是文字，不是聲音。語音辨識會照意思寫字，念錯多音字時常照樣寫對，所以聽寫沒報錯不代表念對。
"""
import argparse, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))


def load(path=None):
    words, default = {}, {}
    for ln in open(path or os.path.join(HERE, "多音字讀音表.txt"), encoding="utf-8"):
        p = ln.split()
        if not p or p[0].startswith("#"): continue
        ch, rd, ws = p[0], p[1], p[2:]
        for w in ws:
            if w == "*": default[ch] = rd
            elif w == "疊字地": continue
            else:
                old = words.setdefault(ch, {}).get(w)
                if old and old != rd: sys.exit(f"讀音表矛盾：{ch}「{w}」同時寫了 {old} 和 {rd}")
                if ch not in w: sys.exit(f"讀音表錯誤：「{w}」裡沒有「{ch}」")
                words[ch][w] = rd
        words.setdefault(ch, {})
    return words, default


def reading(line, i, T):
    """回傳 (讀音或 None, 依據)。長詞優先，同長取較早開始的。"""
    words, default = T; ch = line[i]
    if ch not in words: return None, None
    best = None
    for w, rd in words[ch].items():
        for k in (m.start() for m in re.finditer(ch, w)):
            s = i - k
            if s >= 0 and line.startswith(w, s) and (best is None or (-len(w), s) < best[0]): best = ((-len(w), s), rd, w)
    if best: return best[1], best[2]
    if ch == "地" and i >= 2 and line[i - 1] == line[i - 2]: return "ㄉㄜ˙", "疊字地"
    return (default[ch], "*") if ch in default else (None, "未收錄")


def script_lines(path):
    out = []
    for ln in open(path, encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        ln = re.sub(r"^[HM]\|", "", ln); out.append(re.sub(r"\s@\S+", "", " " + ln).strip())
    return out


def table(path):
    if not os.path.exists(path): return {}
    return dict(l.rstrip("\n").split("=", 1) for l in open(path, encoding="utf-8") if "=" in l and not l.startswith("#"))


def scan(lines, T, say=None, tw=(), known=()):
    rows = []
    for n, l in enumerate(lines, 1):
        cov = {m.start() + k for w in (say or {}) for m in re.finditer(re.escape(w), l) for k in range(len(w))}
        for i, ch in enumerate(l):
            if ch not in T[0]: continue
            rd, why = reading(l, i, T)
            kind = "判斷" if rd in (None, "？") else ("耳聽" if ch in T[1] and rd != T[1][ch] else "確定")
            if i in cov and kind != "判斷": kind = "已代唸"
            rows.append({"行": n, "字": ch, "讀音": rd or "未收錄", "依據": why, "前後": l[max(0, i - 5):i + 6], "類": kind})
        for w, a, b in tw:
            for m in re.finditer(re.escape(w), l):
                i = m.start()
                rows.append({"行": n, "字": w, "讀音": a, "大陸": b, "前後": l[max(0, i - 5):i + 6], "類": "已代唸" if i in cov else "兩岸"})
        for w, rd in known:
            for m in re.finditer(re.escape(w), l):
                i = m.start()
                rows.append({"行": n, "字": w, "讀音": rd, "前後": l[max(0, i - 5):i + 6], "類": "已代唸" if i in cov else "易錯"})
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("script"); ap.add_argument("--say", default=""); ap.add_argument("--json"); ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(); T = load()
    fix = table(os.path.join(HERE, "唸錯字替換表.txt")); fix.update(x.split("=", 1) for x in a.say.replace("，", ",").split(",") if "=" in x)
    tw = [tuple(l.split()[:3]) for l in open(os.path.join(HERE, "台灣讀音差異表.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")]
    ep = os.path.join(HERE, "易念錯詞.txt")
    known = [tuple(l.split()[:2]) for l in open(ep, encoding="utf-8") if l.strip() and not l.startswith("#")] if os.path.exists(ep) else []
    rows = scan(script_lines(a.script), T, fix, tw, known)
    if a.json: json.dump(rows, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    G = {k: [r for r in rows if r["類"] == k] for k in ("判斷", "易錯", "耳聽", "兩岸", "已代唸", "確定")}
    if not a.quiet:
        for r in G["判斷"]: print(f"✗ 要判斷 第{r['行']}行「{r['字']}」…{r['前後']}…（{r['依據']}）")
        for name, k in (("已知易念錯", "易錯"), ("要用耳朵聽", "耳聽"), ("兩岸讀音", "兩岸")):
            by = {}
            for r in G[k]: by.setdefault((r["依據"] if k == "耳聽" else r["字"], r["字"], r["讀音"], r.get("大陸", "")), []).append(r["行"])
            for (w, ch, rd, cn), ls in by.items(): print(f"△ {name} 「{w}」的「{ch}」念 {rd}{'，不是 ' + cn if cn else ''}：第 {'、'.join(map(str, sorted(set(ls))))} 行")
    print("小結：" + "、".join(f"{n} {len(G[k])}" for n, k in (("要判斷", "判斷"), ("已知易念錯", "易錯"), ("要用耳朵聽", "耳聽"), ("兩岸讀音", "兩岸"), ("已代唸", "已代唸"), ("一般讀音", "確定"))))
    sys.exit(1 if G["判斷"] else 0)


if __name__ == "__main__": main()
