#!/usr/bin/env python3
"""把整篇稿子逐字標上台灣注音，配音前給審查員從頭到尾看一遍。只用標準函式庫。2026-12-24

用法：python3 全文注音.py <稿子.txt 或 標註稿.annot.txt> --dict 簡編本詞條.json --out <日期>.注音.txt
      python3 全文注音.py --check-table --dict 簡編本詞條.json    # 檢查兩份讀音表有沒有和簡編本不一樣
讀音來源（先後順序）：易念錯詞.txt（皓韋的決定）→ 多音字讀音表.txt → 簡編本最長的詞 → 簡編本單字（只有一種讀音時）。
簡編本詞條.json 是教育部《國語辭典簡編本》的詞與注音，放在 Mac ~/工具/ai-podcast/，不放進這個公開儲存庫。
符號：處(ㄔㄨˋ)＝確定；處(？ㄔㄨˇ/ㄔㄨˋ)＝查不出來或兩個來源不同，一定要看意思決定。
限制：這是「應該念什麼」的答案，不是聲音。配音引擎只收國字、不收注音，標對了不代表會念對，還是要聽成品。
"""
import argparse, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("poly", os.path.join(HERE, "多音字校對.py"))
poly = importlib.util.module_from_spec(spec); spec.loader.exec_module(poly)
# 皓韋決定的念法和簡編本不同，以他的決定為準
OWNER = {"括": "ㄎㄨㄛˋ", "聘": "ㄆㄧㄣˋ", "液": "ㄧˋ"}

# 字典收了好幾種讀音，但單獨出現時幾乎都念這個的常用字；出現在詞裡時仍以詞的注音為準
COMMON = dict(zip("個要有那提只請上放家不法比從哪被百把思些正查於屬委單員句六見衝作",
                  "ㄍㄜˋ ㄧㄠˋ ㄧㄡˇ ㄋㄚˋ ㄊㄧˊ ㄓˇ ㄑㄧㄥˇ ㄕㄤˋ ㄈㄤˋ ㄐㄧㄚ ㄅㄨˋ ㄈㄚˇ ㄅㄧˇ ㄘㄨㄥˊ ㄋㄚˇ ㄅㄟˋ ㄅㄞˇ ㄅㄚˇ ㄙ ㄒㄧㄝ ㄓㄥˋ "
                  "ㄔㄚˊ ㄩˊ ㄕㄨˇ ㄨㄟˇ ㄉㄢ ㄩㄢˊ ㄐㄩˋ ㄌㄧㄡˋ ㄐㄧㄢˋ ㄔㄨㄥ ㄗㄨㄛˋ".split()))
COMMON["台"] = "ㄊㄞˊ"
COMMON["和"] = "ㄏㄜˊ"  # 連接詞念 ㄏㄢˋ 也對


def norm(b):
    """輕聲統一寫在後面：˙ㄉㄜ → ㄉㄜ˙。"""
    return b[1:] + "˙" if b.startswith("˙") else b


def is_han(c): return "一" <= c <= "鿿"


def load_dict(path):
    words = {}
    with open(path, encoding="utf-8") as f:
        for w, b, *_ in json.load(f):
            w = re.sub(r"[，。、；：！？\s]", "", w)
            r = tuple(norm(x) for x in (re.sub("[^ㄅ-ㄩˊˇˋ˙]", "", p) for p in (b or "").split()) if x)
            # 簡編本用正體「臺」，稿子寫「台」；沒對上會查到單字「台」的ㄧˊ（12-30 發現「台灣」被標錯）
            if len(w) == len(r):
                for k in {w, w.replace("臺", "台")}: words.setdefault(k, set()).add(r)
    return words


def file_rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return [l.split() for l in f if l.strip() and not l.startswith("#")]


def owner_words():
    """易念錯詞.txt：整詞的注音依聲調符號拆成單字；一聲沒有符號、拆不開的跳過。"""
    out = {}
    for w, rd, *_ in file_rows("易念錯詞.txt"):
        parts = re.findall(r"[ㄅ-ㄩ]+[ˊˇˋ˙]?", rd)
        if len(parts) == len(w): out[w] = parts
    return out


def dict_reading(line, i, words, longest):
    for n in range(min(longest, len(line)), 1, -1):
        for s in range(max(0, i - n + 1), min(i, len(line) - n) + 1):
            if line[s:s + n] in words: return {r[i - s] for r in words[line[s:s + n]]}
    return {r[0] for r in words.get(line[i], ())}


def annotate(line, table, words, own):
    """回傳 [(字, 注音, 要不要看)]，不是國字的注音是空字串。"""
    fixed, longest = {}, max(map(len, words))
    for w, parts in own.items():
        for m in re.finditer(re.escape(w), line): fixed.update({m.start() + k: r for k, r in enumerate(parts)})
    out = []
    for i, c in enumerate(line):
        if not is_han(c): out.append((c, "", False)); continue
        if i in fixed or c in OWNER: out.append((c, fixed.get(i) or OWNER[c], False)); continue
        if c == "得" and (i == 0 or not is_han(line[i - 1])): out.append((c, "ㄉㄜˊ", False)); continue  # 句首的「得」＝可以
        t, why = poly.reading(line, i, table); d = dict_reading(line, i, words, longest)
        if t and t != "？" and (why != "*" or not d or t in d): out.append((c, t, False))
        elif not t and len(d) == 1: out.append((c, next(iter(d)), False))
        elif not t and COMMON.get(c) in d: out.append((c, COMMON[c], False))
        else: out.append((c, "/".join(sorted(d | ({t} if t and t != "？" else set()))) or "查無", True))
    return out


def check_table(table, words):
    """列出讀音表裡和簡編本不同的詞。"""
    bad = []
    for ch, ws in table[0].items():
        for w, rd in ws.items():
            got = {r[w.index(ch)] for r in words.get(w, ())}
            if ch not in OWNER and rd != "？" and got and rd not in got: bad.append((w, ch, rd, got))
    for c, rd, *_ in file_rows("台灣讀音差異表.txt"):
        got = {r[0] for r in words.get(c, ())}
        if len(c) == 1 and c not in OWNER and got and rd not in got: bad.append((c, c, rd, got))
    return bad


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("script", nargs="?"); ap.add_argument("--dict", required=True)
    ap.add_argument("--out"); ap.add_argument("--check-table", action="store_true"); a = ap.parse_args()
    table, words = poly.load(), load_dict(a.dict)
    if a.check_table:
        bad = check_table(table, words)
        for w, ch, rd, got in bad: print(f"✗ 「{w}」的「{ch}」表裡寫 {rd}，簡編本是 {'、'.join(sorted(got))}")
        print(f"共 {len(bad)} 處不同"); sys.exit(1 if bad else 0)
    if not (a.script and a.out): ap.error("要給稿子和 --out")
    lines = [annotate(l, table, words, owner_words()) for l in poly.script_lines(a.script)]
    with open(a.out, "w", encoding="utf-8") as f:
        for n, l in enumerate(lines, 1):
            f.write(f"{n:02d} " + "".join(f"{c}({'？' if q else ''}{rd})" if rd else c for c, rd, q in l) + "\n")
    chars = [x for l in lines for x in l if x[1]]
    print(f"{len(lines)} 行、{len(chars)} 個國字都標了注音，其中 {sum(x[2] for x in chars)} 個要看意思決定（？）")


if __name__ == "__main__": main()
