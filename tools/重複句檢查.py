#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""送配音前檢查：這一集有沒有和最近幾集重複的固定句（2026-12-22 皓韋指示：不要太制式）。
用法：python3 tools/重複句檢查.py <今天的稿.annot.txt 或 .txt> [--scripts scripts] [--last 7]
有「✗ 要改寫」時結束碼為 1。
"""
import argparse, difflib, re, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("draft")
ap.add_argument("--scripts", default="scripts")
ap.add_argument("--last", type=int, default=7)
ap.add_argument("--ratio", type=float, default=0.75)
a = ap.parse_args()

AI_SELF = re.compile(r"AI\s*(完成|整理|製作|做的|選題|合成)|(由|是|靠|用)\s*AI\s*(幫忙|來)?(做|整理|選題|製作|完成)")
DATE = re.compile(r"[〇零一二三四五六七八九十]+年|[一二三四五六七八九十]+月[一二三四五六七八九十]+日|星期[一二三四五六日]")

def lines(p):
    out = []
    for n, l in enumerate(Path(p).read_text(encoding="utf-8").splitlines(), 1):
        l = re.sub(r"^[HM]\|", "", l.strip())
        out.append((n, re.sub(r"\s@[a-z]+(=[\d.]+)?", "", l)))
    return out

def sentences(ls):
    for n, l in ls:
        for s in re.split(r"[。？！?!]", l):
            key = re.sub(r"[\s，、：；「」,:;]", "", DATE.sub("", s))
            if len(key) >= 6:
                yield n, s.strip(), key

today = re.match(r"\d{8}", Path(a.draft).name)
today = today.group(0) if today else "99999999"
old = sorted(p for p in Path(a.scripts).glob("*.txt")
             if re.fullmatch(r"\d{8}\w*\.txt", p.name) and p.name[:8] < today)[-a.last:]
if not old:
    sys.exit("找不到舊稿，請確認 --scripts 路徑")
past = {}
for p in old:
    for _, s, k in sentences(lines(p)):
        past.setdefault(k, (s, set()))[1].add(p.stem)

bad = 0
draft = lines(a.draft)
for n, s, k in sentences(draft):
    m = difflib.get_close_matches(k, past, n=1, cutoff=a.ratio)
    if m:
        bad += 1
        print(f"✗ 要改寫　第 {n} 行：{s}\n    　像 {'、'.join(sorted(past[m[0]][1]))}：{past[m[0]][0]}")

hit = [(n, l) for n, l in draft if AI_SELF.search(l)]
recent = [p.stem for p in old if any(AI_SELF.search(l) for _, l in lines(p))]
print(f"\n比對了 {len(old)} 集（{old[0].stem}～{old[-1].stem}），重複或太像的句子 {bad} 句。")
print("提到「AI 製作」的行（人工看一下，談別人用 AI 的不算）：" + ("、".join(f"第 {n} 行" for n, _ in hit) or "無"))
print("最近提過的集數：" + ("、".join(recent) or "無"))
sys.exit(1 if bad else 0)
