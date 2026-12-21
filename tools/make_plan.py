#!/usr/bin/env python3
"""把「標註稿」變成：逐字稿、混音計畫 plan.json、送去配音站的逐行工作檔與一鍵寫入指令。
標註稿每行：  H|文字      主持人（皓韋複製聲音）
              M|文字      第二聲音（只給短句：聽眾會問的問題、改寫引述的大意）；2026-12-21 起用 Gemini 語音（Sulafat）
行尾可加標記（可多個，用空白隔開）：@trans 轉場音效  @sting 提示音  @outro 收尾音效  @jingle 這行之前先播片頭音樂  @gap=0.5 前面停頓秒數
用法：python3 make_plan.py <標註稿.txt> <YYYYMMDD> <輸出資料夾> [--m-engine gemini|magpie] [--takes 2] [--seeds 56789,1337,777]
  [--say say.json]  配音前多音字處方（步驟 3-3 字音字形老師事前檢查的結果）：{"行號": [["原字詞","替換字詞","注音"], ...]}，
                    只換進送去配音的工作檔，逐字稿與 plan.json 的 text 保留原字。主持人與 Gemini 都適用。
  第二聲音預設 gemini：每行 --takes 個候選，工作檔 <date>_NN_g<k>.gemini；改回 BlueMagpie 用 --m-engine magpie（--seeds 種子）
輸出：<資料夾>/<date>.txt（逐字稿，一行一段）、plan.json、push_jobs.sh（在 Mac 上執行即建立待配音工作檔）
"""
import sys, re, json, os, argparse
ap = argparse.ArgumentParser(); ap.add_argument("annot"); ap.add_argument("date"); ap.add_argument("out"); ap.add_argument("--seeds", default="56789,1337,777")
ap.add_argument("--m-engine", default="gemini", choices=["gemini", "magpie"]); ap.add_argument("--takes", type=int, default=2)
ap.add_argument("--say", help="配音前多音字處方 JSON")
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
seeds = a.seeds.split(","); plan = []; jobs = []
SAY = json.load(open(a.say, encoding="utf-8")) if a.say else {}
def voiced(i, txt):
    for r in SAY.get(str(i), []):
        assert r[0] in txt, f"第 {i} 行找不到要替換的「{r[0]}」"
        txt = txt.replace(r[0], r[1])
    return txt
for ln in open(a.annot, encoding="utf-8").read().splitlines():
    if not ln.strip() or ln.startswith("#"): continue
    m = re.match(r"^([HM])\|(.*)$", ln.strip()); assert m, f"格式錯誤（要 H| 或 M| 開頭）：{ln[:30]}"
    v, txt = m.groups(); tags = re.findall(r"\s@(\S+)", " " + txt); txt = re.sub(r"\s@\S+", "", txt).strip()
    i = len(plan) + 1; sfx = next((t for t in tags if t in ("trans", "sting", "outro")), None)
    gap = next((float(t[4:]) for t in tags if t.startswith("gap=")), 0.0 if i == 1 else 0.35)
    plan.append({"i": i, "v": v, "text": txt, "gap": gap, "sfx": sfx, "jingle": "jingle" in tags, "chars": len(txt)})
    vt = voiced(i, txt)
    if v == "H": jobs.append((f"{a.date}_{i:02d}.haowei", vt))
    elif a.m_engine == "gemini": jobs += [(f"{a.date}_{i:02d}_g{k}.gemini", vt) for k in range(1, a.takes + 1)]
    else: jobs += [(f"{a.date}_{i:02d}_s{s}.mag{s}", vt) for s in seeds]
json.dump(plan, open(f"{a.out}/plan.json", "w"), ensure_ascii=False, indent=1)
open(f"{a.out}/{a.date}.txt", "w", encoding="utf-8").write("\n".join(x["text"] for x in plan) + "\n")
sh = ['#!/bin/bash', 'if [ -d "$HOME/mnt/工具/ai-podcast" ]; then D="$HOME/mnt/工具/ai-podcast/待配音"; else D="$HOME/工具/ai-podcast/待配音"; fi; mkdir -p "$D"']
for name, txt in jobs: sh.append(f"cat > \"$D/{name}.txt\" <<'EOF_JOB'\n{txt}\nEOF_JOB")
sh.append('touch "$D/.kick"; echo "已寫入 ' + str(len(jobs)) + ' 個工作檔"')
open(f"{a.out}/push_jobs.sh", "w", encoding="utf-8").write("\n".join(sh) + "\n")
print(f"{len(plan)} 行（H {sum(x['v']=='H' for x in plan)}、M {sum(x['v']=='M' for x in plan)}），{len(jobs)} 個配音工作")
