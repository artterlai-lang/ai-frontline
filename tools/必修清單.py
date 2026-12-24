#!/usr/bin/env python3
"""從聆聽校對的報告挑出「一定要重配」的地方，不讓審查員直接當成誤判。2026-12-24

用法：python3 必修清單.py <listen_check 的報告.json> <日期.注音.txt> --out 必修.json
規則：兩位聽寫員在同一處，都聽成「同一個」聲母或韻母不同的音，就列為必修。
      只差聲調的不列：皓韋 12-24 聽 EP29，只差聲調的 7 處（韋位罰聰資資格）其實都念對。
      只差 ㄓㄗ、ㄔㄘ、ㄕㄙ、ㄣㄥ 的也不列（台灣口音常見，兩個大陸模型本來就容易聽錯）。
限制：必修不等於真的念錯，用途是強制重配再聽一次。聽寫員會照意思寫字，念錯也可能寫對：
      EP29 的「機關」念成ㄍㄟ，兩位都寫「机关」，這支抓不到。
兩位聽成不同的音、或只有一位聽錯，仍照原本流程交給老師判讀。有必修就 exit 1。
"""
import argparse, json, os, re, sys
from pypinyin import Style, lazy_pinyin
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listen_check import TOK, compare, t2s

LOOSE = str.maketrans("ㄓㄔㄕㄥ", "ㄗㄘㄙㄣ", "ˊˇˋ˙")  # 口音不分、不看聲調
LISTENERS = ("SenseVoice", "Paraformer")


def zhuyin(text):
    """聽寫的字 → 注音，一個國字一個音節。"""
    return tuple(p[1:] + "˙" if p[0] == "˙" else p for p in lazy_pinyin(re.sub(r"[^一-鿿]", "", text), style=Style.BOPOMOFO))


def expected(path):
    """讀 全文注音.py 的輸出：{行: [(字, 可以接受的注音集合)]}，位置和 listen_check 的 TOK 一致。"""
    out = {}
    with open(path, encoding="utf-8") as f:
        for l in f:
            n, body = l.rstrip("\n").replace("〇", "零").split(" ", 1); row = []
            for m in re.finditer(r"([一-鿿])\(([^)]*)\)|[A-Za-z]+|[一-鿿]", body):
                row.append((m[1], set(m[2].lstrip("？").split("/"))) if m[1] else (m[0], set()))
            out[int(n)] = row
    return out


def must_fix(result, row):
    line = result["稿"]
    if len(TOK.findall(t2s.convert(line.replace("〇", "零")))) != len(row): return [{"稿": line, "原因": "注音檔和稿子的字數對不起來，請重跑 全文注音.py"}]
    found = [{tuple(i["位置"]): i for i in compare(line, result["聽到"][k]) if i["類型"] == "中文讀音"} for k in LISTENERS]
    out = []
    for pos in sorted(set(found[0]) & set(found[1])):
        a, b = (zhuyin(f[pos]["聽到"]) for f in found)
        want = row[pos[0]:pos[1]]
        if a != b or not a: continue
        if len(a) == len(want) and all(not w or h.translate(LOOSE) in {x.translate(LOOSE) for x in w} for h, (_, w) in zip(a, want)): continue
        out.append({"字": "".join(c for c, _ in want), "應念": " ".join("/".join(sorted(w)) for _, w in want), "兩位都聽成": found[0][pos]["聽到"], "聽到的音": " ".join(a)})
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("report"); ap.add_argument("zhuyin"); ap.add_argument("--out", required=True); a = ap.parse_args()
    rows = expected(a.zhuyin)
    with open(a.report, encoding="utf-8") as f: report = json.load(f)
    if not report["段落對齊"]: sys.exit("報告沒有逐行對齊，先修好 check_voices.py 的分段再跑")
    out = [{"行": r["行"], "稿": r["稿"], "必修": m} for r in report["結果"] if (m := must_fix(r, rows[r["行"]]))]
    with open(a.out, "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    for r in out: print(f"✗ 第{r['行']}行 " + "；".join(m.get("原因") or f"「{m['字']}」應念 {m['應念']}，兩位都聽成「{m['兩位都聽成']}」{m['聽到的音']}" for m in r["必修"]))
    print(f"必修 {len(out)} 行"); sys.exit(1 if out else 0)


if __name__ == "__main__": main()
