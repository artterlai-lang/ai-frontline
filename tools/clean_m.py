#!/usr/bin/env python3
"""第二聲音每句的頭尾清理與挑候選。BlueMagpie 每句都有開頭撞擊聲、有時尾巴多出幻覺音節；
Gemini（2026-12-21 起的預設）沒有撞擊聲，但句尾偶爾自己多加「欸／喔」，同樣靠辨識時間點切掉。這支程式：
1. 用語音辨識的字詞時間點，只留「第一個字前 0.13 秒～最後一個字後一點」，之外全部切掉；
2. 80Hz 高通＋淡入淡出；
3. 同一行有多個候選（不同種子）時，挑辨識最吻合、前後半音色最一致的一個。
用法（要在聽寫員資料夾 ~/asr 內執行，因為要載入辨識模型）：
  cd /home/claude/asr && python3 clean_m.py <plan.json> --src <成品資料夾> --date YYYYMMDD --out <cl資料夾>
候選檔名：Gemini <date>_<行號2位>_g<k>.gemini.mp3，或 BlueMagpie <date>_<行號2位>_s<種子>.mag<種子>.mp3；輸出 <out>/seg<行號>.wav 與 <out>/best.json。
"""
import sys, glob, os, re, json, subprocess, difflib, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, sherpa_onnx, opencc
import listen_check as lc
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
ap = argparse.ArgumentParser(); ap.add_argument("plan"); ap.add_argument("--src", required=True)
ap.add_argument("--date", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
t2s = opencc.OpenCC("t2s")
sv = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=lc.MODEL + "/model.int8.onnx", tokens=lc.MODEL + "/tokens.txt", use_itn=False, num_threads=2)
pf = sherpa_onnx.OfflineRecognizer.from_paraformer(paraformer=lc.PARA + "/model.int8.onnx", tokens=lc.PARA + "/tokens.txt", num_threads=2)
norm = lambda s: re.sub(r"[^一-鿿A-Za-z]", "", t2s.convert(s)).lower()
SR = 44100

def dec(x):
    a16 = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", "44100", "-ac", "1", "-i", "-", "-f", "f32le", "-ar", "16000", "-ac", "1", "-"], input=x.astype("float32").tobytes(), capture_output=True).stdout, dtype=np.float32)
    s = sv.create_stream(); s.accept_waveform(16000, a16); sv.decode_stream(s); R = s.result
    s2 = pf.create_stream(); s2.accept_waveform(16000, a16); pf.decode_stream(s2)
    return R.text, list(R.tokens), list(R.timestamps), s2.result.text

def cut(x, expected):
    txt, toks, ts, ptxt = dec(x)
    e = norm(expected)
    sc = min(difflib.SequenceMatcher(None, e, norm(txt)).ratio(), difflib.SequenceMatcher(None, e, norm(ptxt)).ratio())
    if not toks: return None, 0, txt, ptxt
    last = len(toks) - 1
    for i in range(len(toks) - 1, -1, -1):
        if norm(toks[i]) == e[-1:]: last = i; break
    gaps = np.diff(ts[:last + 1]) if last > 0 else np.array([0.2])
    unit = float(np.clip(np.median(gaps), 0.12, 0.26))
    first = 0
    for i, t in enumerate(toks):
        if norm(t) == e[:1]: first = i; break
    s = max(ts[first] - 0.13, 0); en = min(ts[last] + max(0.42, unit * 2.0), len(x) / SR)
    y = x[int(s * SR):int(en * SR)].copy()
    y = sosfilt(butter(2, 80, "hp", fs=SR, output="sos"), y)
    fi = int(0.012 * SR); fo = int(0.08 * SR); y[:fi] *= np.linspace(0, 1, fi); y[-fo:] *= np.linspace(1, 0, fo)
    return y, sc, txt, ptxt

def load(f): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "1", "-ar", "44100", "-"], capture_output=True).stdout, dtype=np.float32)

def consist(x):  # 前半與後半的音色差距，越小越一致
    h = len(x) // 2
    def prof(y):
        sp = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; f = np.fft.rfftfreq(len(y), 1 / SR)
        ed = np.geomspace(150, 8000, 25); p = np.array([sp[(f >= ed[i]) & (f < ed[i + 1])].sum() for i in range(24)]) + 1e-9
        p = np.log(p); return p - p.mean()
    return float(np.sqrt(((prof(x[:h]) - prof(x[h:])) ** 2).mean()))

best = {}; low = []
for x in json.load(open(a.plan)):
    if x["v"] != "M": continue
    n = x["i"]; cands = sorted(glob.glob(f"{a.src}/{a.date}_{n:02d}_g*.gemini.mp3") + glob.glob(f"{a.src}/{a.date}_{n:02d}_s*.mag*.mp3")); res = []
    for f in cands:
        y, sc, t1, t2 = cut(load(f), x["text"])
        if y is None: continue
        res.append((sc, f, y, consist(y)))
        print(n, os.path.basename(f), "dur", round(len(y) / SR, 2), "sc", round(sc, 2), "不一致度", round(res[-1][3], 2), "|", norm(t1), "|", norm(t2), flush=True)
    if not res: print("!! 行", n, "沒有可用的第二聲音候選"); low.append(n); continue
    mx = max(r[0] for r in res); b = min([r for r in res if r[0] >= mx - 0.01], key=lambda r: r[3])
    best[n] = os.path.basename(b[1]); wavfile.write(f"{a.out}/seg{n:02d}.wav", SR, b[2].astype("float32"))
    if mx < 0.9: low.append(n)
json.dump(best, open(f"{a.out}/best.json", "w"), ensure_ascii=False)
print("選定：", best); print("相似度偏低、要補種子或改寫的行：", low)
