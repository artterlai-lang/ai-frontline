#!/usr/bin/env python3
"""聆聽校對：用語音辨識「聽」成品音檔，逐行和逐字稿比對讀音（拼音＋聲調）。

用法：python3 listen_check.py <音檔> <逐字稿.txt> <輸出報告.json> [--lines 1,5,9]
音檔依段落停頓切成「一行一段」，段數須等於稿子行數；不相等時整段比對並標註。
"""
import json, re, subprocess, sys, os, difflib, tempfile
import numpy as np
import sherpa_onnx
from pypinyin import lazy_pinyin, Style
import opencc

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17")
SR = 16000
cc = opencc.OpenCC("s2t")
t2s = opencc.OpenCC("t2s")
PARA = os.path.join(HERE, "sherpa-onnx-paraformer-zh-2024-03-09")
# 語音辨識的「用字習慣」造成的假警報：讀音不同但兩種寫法都常見，辨識器偏好另一種寫法
EQUIV = {("dao3", "dao4")}


def load_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def silences(path, d=0.6, noise="-40dB"):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=n={noise}:d={d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return list(zip(st, en))


def segments(path, total):
    sil = silences(path)
    segs, cur = [], 0.0
    for s, e in sil:
        if s - cur > 0.15:
            segs.append((cur, s))
        cur = e
    if total - cur > 0.15:
        segs.append((cur, total))
    return segs


TOK = re.compile(r"[A-Za-z]+|[一-鿿]")


def tokens(text, conv=False):
    """回傳 [(顯示字, 比對鍵)]：中文用拼音含聲調；英文用小寫。"""
    # 稿子轉成簡體再比（辨識器輸出簡體；簡轉繁會把「只」變「隻」這類一對多字弄錯）
    text = t2s.convert(text.replace("〇", "零"))
    # 辨識器常把英文縮寫拆成單一字母（a i），先合併
    text = re.sub(r"(?<![A-Za-z])((?:[A-Za-z] ){1,5}[A-Za-z])(?![A-Za-z])", lambda m: m.group(1).replace(" ", ""), text)
    out = []
    for m in TOK.finditer(text):
        t = m.group()
        out.append([t, None])
    zh = [i for i, (t, _) in enumerate(out) if not t.isascii()]
    # 以整句上下文決定多音字讀音
    py = lazy_pinyin("".join(out[i][0] for i in zh), style=Style.TONE3, neutral_tone_with_five=True)
    if len(py) == len(zh):
        for i, p in zip(zh, py):
            out[i][1] = p
    else:
        for i in zh:
            out[i][1] = lazy_pinyin(out[i][0], style=Style.TONE3, neutral_tone_with_five=True)[0]
    for o in out:
        if o[1] is None:
            o[1] = o[0].lower()
    return [tuple(o) for o in out]


def same(x, y):
    if x == y:
        return True
    if x[:-1] == y[:-1] and x[-1:].isdigit() and y[-1:].isdigit():
        if "5" in (x[-1], y[-1]):      # 輕聲與本調不計
            return True
        if (x, y) in EQUIV or (y, x) in EQUIV:
            return True
    return False


class K:
    def __init__(s, k): s.k = k
    def __eq__(s, o): return same(s.k, o.k)
    def __hash__(s): return hash(s.k[:-1] if s.k[-1:].isdigit() else s.k)


def compare(script_line, heard):
    # 辨識器的大陸慣用詞：稿子寫「登入」，聽寫常寫成「登录」，不算念錯
    if "登入" in script_line and "登錄" not in script_line:
        heard = heard.replace("登录", "登入").replace("登錄", "登入")
    a, b = tokens(script_line), tokens(heard, conv=True)
    ka = [K(k) for _, k in a]
    kb = [K(k) for _, k in b]
    issues = []
    sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        sa = "".join(t for t, _ in a[i1:i2])
        sb = "".join(t for t, _ in b[j1:j2])
        if sa == sb:   # 聽寫是同一個字，只是拼音套件依前後文查到不同讀音：不是念錯（也不能證明多音字念對，見 多音字校對.py）
            continue
        eng = all(t.isascii() for t, _ in a[i1:i2] + b[j1:j2]) or (sa and all(t.isascii() for t, _ in a[i1:i2]))
        issues.append({"位置": [i1, max(i2, i1 + 1)], "稿": sa, "聽到": sb,
                       "稿讀音": " ".join(x.k for x in ka[i1:i2]), "聽到讀音": " ".join(x.k for x in kb[j1:j2]),
                       "類型": "英文名詞" if eng else "中文讀音"})
    return issues


def main():
    audio, script, report = sys.argv[1:4]
    only = None
    if "--lines" in sys.argv:
        only = {int(x) for x in sys.argv[sys.argv.index("--lines") + 1].split(",")}
    lines = [l.strip() for l in open(script, encoding="utf-8") if l.strip()]
    wav = load_audio(audio)
    total = len(wav) / SR
    segs = segments(audio, total)
    recs = {
        "SenseVoice": sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=os.path.join(MODEL, "model.int8.onnx"), tokens=os.path.join(MODEL, "tokens.txt"),
            num_threads=os.cpu_count() or 2, language="zh", use_itn=False),
        "Paraformer": sherpa_onnx.OfflineRecognizer.from_paraformer(
            paraformer=os.path.join(PARA, "model.int8.onnx"), tokens=os.path.join(PARA, "tokens.txt"),
            num_threads=os.cpu_count() or 2),
    }
    aligned = len(segs) == len(lines)
    results = []
    if not aligned:
        print(f"⚠ 段數 {len(segs)} 與稿子行數 {len(lines)} 不同，改用整段比對", file=sys.stderr)
        segs = [(0.0, total)]
        lines_cmp = [" ".join(lines)]
    else:
        lines_cmp = lines
    for n, ((s, e), line) in enumerate(zip(segs, lines_cmp), 1):
        if only and aligned and n not in only:
            continue
        chunk = wav[int(s * SR):int(e * SR)]
        heard, issues = {}, {}
        for name, rec in recs.items():
            txt = []
            step = 25 * SR
            for k in range(0, len(chunk), step):
                st = rec.create_stream()
                st.accept_waveform(SR, chunk[k:k + step])
                rec.decode_stream(st)
                txt.append(st.result.text)
            heard[name] = "".join(txt)
            issues[name] = [i for i in compare(line, heard[name]) if i["類型"] == "中文讀音"]
        # 兩個聽寫員在稿子同一位置都聽錯 → 確認錯誤；只有一個聽錯 → 疑似
        def cover(lst):
            c = set()
            for i in lst:
                c.update(range(*i["位置"]))
            return c
        both = cover(issues["SenseVoice"]) & cover(issues["Paraformer"])
        confirmed = [i for i in issues["SenseVoice"] if set(range(*i["位置"])) & both]
        suspect = [i for nm in issues for i in issues[nm] if not (set(range(*i["位置"])) & both)]
        results.append({"行": n, "開始秒": round(s, 2), "結束秒": round(e, 2), "稿": line, "聽到": heard,
                        "確認錯誤": confirmed, "疑似": suspect})
        flag = "❌" if confirmed else ("⚠" if suspect else "✅")
        print(f"{flag} {n:3d} {line[:30]}", file=sys.stderr)
    json.dump({"段落對齊": aligned, "行數": len(lines), "結果": results}, open(report, "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if r["確認錯誤"]]
    sus = [r for r in results if not r["確認錯誤"] and r["疑似"]]
    print(f"共 {len(results)} 行；兩位聽寫員都聽錯 {len(bad)} 行；只有一位聽錯 {len(sus)} 行")


if __name__ == "__main__":
    main()
