#!/usr/bin/env python3
"""把重新生成、通過聆聽校對的句子，換進整集音檔。
用法：python3 splice.py <整集.mp3> <整集報告.json> <修正.mp3> <修正報告.json> <行號清單json> <輸出.mp3>
修正.mp3 的第 k 段對應行號清單的第 k 行。只有「確認錯誤」比原本少的新版本才換進去。
"""
import json, subprocess, sys
import numpy as np

SR = 44100
PAD = 0.04


def load(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).copy()


def score(r):
    return len(r["確認錯誤"]) * 10 + len(r["疑似"])


ep_mp3, ep_rep, fx_mp3, fx_rep, nums, out = sys.argv[1:7]
ep = load(ep_mp3)
fx = load(fx_mp3)
E = {r["行"]: r for r in json.load(open(ep_rep))["結果"]}
F = json.load(open(fx_rep))
assert F["段落對齊"], "修正檔段數和行數不符，無法逐句替換"
nums = json.load(open(nums))
plan = []
for k, r in enumerate(F["結果"]):
    n = nums[k]
    old = E[n]
    if score(r) < score(old):
        plan.append((n, old["開始秒"], old["結束秒"], r["開始秒"], r["結束秒"], score(old), score(r)))
plan.sort(key=lambda x: -x[1])
for n, os_, oe, ns, ne, a, b in plan:
    i1, i2 = max(0, int((os_ - PAD) * SR)), int((oe + PAD) * SR)
    j1, j2 = max(0, int((ns - PAD) * SR)), int((ne + PAD) * SR)
    ep = np.concatenate([ep[:i1], fx[j1:j2], ep[i2:]])
    print(f"換掉第 {n} 行（問題分數 {a} → {b}）")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(SR), "-i", "-",
                "-ac", "1", "-ar", str(SR), "-b:a", "64k", out], input=ep.tobytes(), check=True)
print(f"共換掉 {len(plan)} 行 → {out}")
