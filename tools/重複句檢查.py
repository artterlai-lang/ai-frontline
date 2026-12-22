#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""送配音前檢查（皓韋 2026-12-22、12-23 指示）：
1. 有沒有和最近幾集重複的固定句。
2. 「依、根據、按照」這類連接詞有沒有一直用同一個，「依」前後有沒有念起來像「一一」的疊音。
3. 對談搭檔（M 行）的出場次數、字數比例、工作種類（標註稿才檢查）。
用法：python3 tools/重複句檢查.py <今天的稿.annot.txt 或 .txt> [--scripts scripts] [--last 7]
有「✗ 要改寫」時結束碼為 1。
"""
import argparse, collections, difflib, random, re, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("draft")
ap.add_argument("--scripts", default="scripts")
ap.add_argument("--last", type=int, default=7)
ap.add_argument("--ratio", type=float, default=0.75)
a = ap.parse_args()

PARTNER = ""                # 對談搭檔的名字；皓韋還沒定，留空＝只報角色不報名字。定案後填這裡，並改 每日流程.md「對談搭檔」一節
REJECTED = ["小美"]          # 皓韋明講不要的名字（2026-12-23），稿子裡出現就要改
WHO = PARTNER or "搭檔"
MUST_SAY = {"20261224": ["還沒有被定義", "留言"]}   # 皓韋指定某一天搭檔自我介紹要講到的話（EP29 向聽眾徵名）
INTRO = re.compile(r"語音模型")   # 自我介紹每集都有，不算重複句，也不算「AI 製作」說明
AI_SELF = re.compile(r"AI\s*(完成|整理|製作|做的|選題|合成)|(由|是|靠|用)\s*AI\s*(幫忙|來)?(做|整理|選題|製作|完成)")
DATE = re.compile(r"[〇零一二三四五六七八九十]+年|[一二三四五六七八九十]+月[一二三四五六七八九十]+日|星期[一二三四五六日]")

def lines(p):
    out = []
    for n, l in enumerate(Path(p).read_text(encoding="utf-8").splitlines(), 1):
        l = re.sub(r"^[HM]\|", "", l.strip())
        out.append((n, re.sub(r"\s@\S+", "", l)))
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
hi_lines = {n for n, l in enumerate(Path(a.draft).read_text(encoding="utf-8").splitlines(), 1) if re.search(r"\s@hi\b", l)}
draft = lines(a.draft)
for n, s, k in sentences(draft):
    m = difflib.get_close_matches(k, past, n=1, cutoff=a.ratio)
    if m and not INTRO.search(s) and n not in hi_lines:
        bad += 1
        print(f"✗ 要改寫　第 {n} 行：{s}\n    　像 {'、'.join(sorted(past[m[0]][1]))}：{past[m[0]][0]}")

# --- 連接詞：「依」家族與疊音 ---
FIXED = r"依(?!賴|然|舊|序|靠|附|法|依|偎|戀|存|歸|稀)"          # 這些是固定詞，不算連接詞
SRC = re.compile(rf"依照|依據|根據|按照|{FIXED}")
YI = "一壹依醫衣伊已以亦易益意義議譯億藝異疑宜移遺怡乙椅"       # 念起來是「一」的常見字（不分聲調）
GAP = r"[\s，、：；「」『』《》]*"
CLASH = re.compile(rf"[{YI}EeIi]{GAP}{FIXED}|依{GAP}[{YI}]|依{GAP}[A-Za-z]|{FIXED}[^。？！]{{0,24}}\bE[A-Z]+\b")
POOL = ["根據 X 的報導", "X 報導", "X 提到", "按照 X 的說法", "X 的整理是", "照 X 的講法",
        "從 X 的報導來看", "我看到 X 這樣寫", "這是 X 某月某日的報導（放句尾）", "依據 X 的資料", "翻開 X 的報告"]

def tip():
    return "　可以試：" + "／".join(random.sample(POOL, 3)) + "（換了要念一次，意思要通）"

same = bad
used, last_seen = collections.Counter(), {}
print()
for n, l in draft:
    for m in CLASH.finditer(l):
        bad += 1
        print(f"✗ 要改寫　第 {n} 行：「{m.group().strip()}」念起來容易變成「一一」或黏在一起\n   " + tip())
    for m in SRC.finditer(l):
        w = m.group()
        used[w] += 1
        limit = 1 if w == "依" else 3
        if used[w] > limit:
            bad += 1
            print(f"✗ 要改寫　第 {n} 行：這集第 {used[w]} 次用「{w}」（上限 {limit}）：…{l[m.start():m.start()+16]}…\n   " + tip())
        elif n - last_seen.get(w, -99) <= 3:
            bad += 1
            print(f"✗ 要改寫　第 {n} 行：「{w}」和第 {last_seen[w]} 行靠太近\n   " + tip())
        last_seen[w] = n
print("交代來源的連接詞次數：" + ("、".join(f"{w} {c}" for w, c in used.most_common()) or "無"))

START = re.compile(r"^(不過|可是|但是|但|所以|而且|另外|接著|其實|然後|因為|如果|還有|最後)")
starts = collections.Counter(m.group(1) for _, l in draft for x in re.split(r"[。？！]", l) if (m := START.match(x.strip())))
many = [f"{w} {c}" for w, c in starts.most_common() if c > 4]
print("句子開頭用太多次的詞（超過四次，挑幾句換掉）：" + ("、".join(many) or "無"))

# --- 對談搭檔（M 行）---
raw = [l.strip() for l in Path(a.draft).read_text(encoding="utf-8").splitlines() if re.match(r"[HM]\|", l.strip())]
if raw:
    clean = lambda l: re.sub(r"\s@\S+", "", l[2:]).strip()
    JOBS = {"ask": "提問", "sum": "總結", "re": "換句話說", "ex": "舉一反三"}
    role, pos, notes = collections.Counter(), [], []
    for i, l in enumerate(raw, 1):
        if l[0] != "M":
            continue
        tags = re.findall(r"\s@(\w+)", l)
        if "hi" in tags:
            role["hi"] += 1
            continue
        pos.append(i)
        if len(clean(l)) > 50:
            notes.append(f"第 {i} 行超過 50 字，拆成兩行")
        k = next((t for t in tags if t in JOBS), None)
        role[k] += 1
        if k is None:
            notes.append(f"第 {i} 行沒有標 @ask／@sum／@re／@ex")
    total = sum(len(clean(l)) for l in raw)
    share = sum(len(clean(l)) for l in raw if l[0] == "M") / max(total, 1)
    head = [l for l in raw[:12]]
    if not any(l[0] == "H" and "語音模型" in l for l in head):
        notes.append("開頭沒有主持人的自我介紹（賴皓韋的語音模型）")
    if not any(l[0] == "M" and re.search(r"\s@hi\b", l) and PARTNER in l for l in head):
        notes.append(f"開頭沒有{WHO}的自我介紹（行尾加 @hi）")
    hi_text = "".join(l for l in raw[:12] if l[0] == "M" and re.search(r"\s@hi\b", l))
    notes += [f"搭檔的自我介紹要講到「{w}」（皓韋指定）" for w in MUST_SAY.get(today, []) if w not in hi_text]
    for i, l in enumerate(raw, 1):
        notes += [f"第 {i} 行用了皓韋不要的名字「{w}」" for w in REJECTED if w in l]
    if not 10 <= len(pos) <= 14:
        notes.append(f"出場 {len(pos)} 次，要 10～14 次（自我介紹不算）")
    if share > 0.15:
        notes.append(f"字數佔 {share:.0%}，超過一成五")
    if sum(1 for k in JOBS if role[k]) < 3:
        notes.append("四種工作用不到三種")
    if pos and role["ask"] * 2 > len(pos):
        notes.append(f"提問 {role['ask']} 次，超過一半")
    if role["sum"] < 2:
        notes.append(f"總結只有 {role['sum']} 次，要二到三次")
    for x, y in zip([0] + pos, pos + [len(raw) + 1]):
        if y - x - 1 > 10:
            notes.append(f"第 {x + 1}～{y - 1} 行連續 {y - x - 1} 行沒有{WHO}")
    print(f"\n{WHO}出場 {len(pos)} 次，字數佔 {share:.1%}；" + "、".join(f"{v} {role[k]}" for k, v in JOBS.items()))
    for x in notes:
        bad += 1
        print("✗ 要改　" + x)

hit = [(n, l) for n, l in draft if AI_SELF.search(l)]
recent = [p.stem for p in old if any(AI_SELF.search(l) for _, l in lines(p))]
print(f"\n比對了 {len(old)} 集（{old[0].stem}～{old[-1].stem}），重複或太像的句子 {same} 句；連同連接詞與對談搭檔，要改的共 {bad} 處。")
print("提到「AI 製作」的行（人工看一下，談別人用 AI 的不算）：" + ("、".join(f"第 {n} 行" for n, _ in hit) or "無"))
print("最近提過的集數：" + ("、".join(recent) or "無"))
sys.exit(1 if bad else 0)
