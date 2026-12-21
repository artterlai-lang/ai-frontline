#!/usr/bin/env python3
"""把一集的各段人聲混成成品：兩個聲音同一音量，加片頭音樂、轉場音效與背景墊樂。
2026-12-21 音質升級：主持人套用和總務碎碎念短影音／長影音同一條後期鏈（post_chain_light，12-18 皓韋盲聽選定），
人聲不再加房間殘響（舊版的早期反射會造成梳狀濾波，聽起來空洞），成品改 128 kbps。

用法：python3 mix_episode.py plan.json --src <成品資料夾(mp3)> --cl <第二聲音乾淨wav資料夾> --date YYYYMMDD --out 成品.mp3 [--redo redo.json]
plan.json 每項：{"i":行號,"v":"H"或"M","gap":前面停頓秒,"sfx":null|"trans"|"sting"|"outro","jingle":true|false,...}
  - H（主持人，皓韋複製聲音）：讀 <src>/<date>_<行號2位>.haowei.mp3；redo.json 的 {"行號":"檔名(不含.mp3)"} 可換成修正版；plan 項若有 "name" 則直接用它
  - M（第二聲音）：讀 <cl>/seg<行號2位>.wav（clean_m.py 產生）
  - jingle=true 的那一行前面會先播片頭音樂（約 4.6 秒，原創合成，無版權問題）
"""
import json, subprocess, sys, os, argparse
import numpy as np
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sfx, jingle2 as JG, room
SR = 44100
ap = argparse.ArgumentParser()
ap.add_argument("plan"); ap.add_argument("--src", required=True); ap.add_argument("--cl", required=True)
ap.add_argument("--date", required=True); ap.add_argument("--out", required=True); ap.add_argument("--redo")
ap.add_argument("--tmp", default="/tmp/mix_raw.f32")
ap.add_argument("--room", type=float, default=0.0, help="人聲房間殘響量；0＝不加（預設）。舊版是 0.16")
ap.add_argument("--bitrate", default="128k")
a = ap.parse_args()
plan = json.load(open(a.plan))
REDO = json.load(open(a.redo)) if a.redo and os.path.exists(a.redo) else {}

def load(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).astype(np.float64)

# 主持人後期鏈：與 ~/工具/總務碎碎念/post_chain_light.sh 相同的 EQ／壓縮／去齒音（響度最後整集一起做）
H_CHAIN = ("highpass=f=80,lowshelf=f=220:g=-1.75,equalizer=f=1000:t=q:w=0.8:g=1.5,"
           "equalizer=f=3500:t=q:w=0.9:g=-2.5,highshelf=f=8000:g=-1.5,"
           "acompressor=threshold=-20dB:ratio=2:attack=10:release=150:makeup=1,deesser=i=0.25:m=0.5:f=0.5")
# Gemini 第二聲音本身就乾淨飽滿，只做高通、輕壓縮、去齒音，不改音色
G_CHAIN = "highpass=f=80,acompressor=threshold=-20dB:ratio=2:attack=10:release=150:makeup=1,deesser=i=0.25:m=0.5:f=0.5"
def ffchain(x, af):
    pad = np.zeros(int(0.3 * SR))  # 前後墊靜音，避免壓縮器起頭吃字
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af, "-f", "f32le", "-"],
                       input=np.concatenate([pad, x, pad]).astype(np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(r.stdout, dtype=np.float32).astype(np.float64); return y[len(pad):len(pad) + len(x)]
BEST = json.load(open(f"{a.cl}/best.json")) if os.path.exists(f"{a.cl}/best.json") else {}
def is_gemini(x): return ".gemini" in str(BEST.get(str(x["i"]), ""))

def getseg(x):
    n = x["i"]
    if x["v"] == "M":
        sr, w = wavfile.read(f"{a.cl}/seg{n:02d}.wav"); return w.astype(np.float64)
    nm = REDO.get(str(n)) or x.get("name") or f"{a.date}_{n:02d}.haowei"
    return load(f"{a.src}/{nm}.mp3")

def speech_rms(s):
    w = int(0.02 * SR); n = len(s) // w; r = np.sqrt((s[:n * w].reshape(n, w) ** 2).mean(1)); m = r > 0.2 * np.percentile(r, 90)
    return float(np.sqrt((r[m] ** 2).mean())) if m.any() else float(r.mean())

segs = {x["i"]: getseg(x) for x in plan}
Hs = [segs[x["i"]] for x in plan if x["v"] == "H"]; Ms = [segs[x["i"]] for x in plan if x["v"] == "M"]
Mold = [segs[x["i"]] for x in plan if x["v"] == "M" and not is_gemini(x)]
if Mold:  # 舊的 BlueMagpie 第二聲音：長期頻譜調到接近主持人（±6dB 內）；Gemini 不需要
    f, ph = room.avg_spec(Hs); _, pm = room.avg_spec(Mold)
    for x in plan:
        if x["v"] == "M" and not is_gemini(x): segs[x["i"]] = room.eq_match(segs[x["i"]], ph, pm, f)
for x in plan:
    if x["v"] == "H": segs[x["i"]] = ffchain(segs[x["i"]], H_CHAIN)
    elif is_gemini(x): segs[x["i"]] = ffchain(segs[x["i"]], G_CHAIN)
TARGET = 0.11  # 兩個聲音的說話段 RMS 拉到同一值
for x in plan:
    s = segs[x["i"]] * (TARGET / speech_rms(segs[x["i"]])); segs[x["i"]] = room.room(s, a.room) if a.room > 0 else s

def pan(p):
    t = (p + 1) * np.pi / 4; return np.cos(t), np.sin(t)
def norm_peak(x, pk=0.9): return x * (pk / np.max(np.abs(x)))
SFX = {"trans": (norm_peak(sfx.trans(), 0.45), 1.15), "outro": (norm_peak(sfx.outro(), 0.5), 0.0)}
total = sum(len(v) for v in segs.values()) / SR + len(plan) * 0.6 + 50
n = int(SR * total); vL = np.zeros(n); vR = np.zeros(n); fx = np.zeros(n); swells = []
t = 1.0; timeline = []; JT = None
for x in plan:
    s = segs[x["i"]]
    if x.get("jingle"):
        jg = room.room(norm_peak(JG.jingle(4.6), 0.40), 0.18); jt = t + 0.35; s0 = int(jt * SR)
        fx[s0:s0 + len(jg)] += jg; JT = (round(jt, 2), round(jt + 4.6, 2)); t = jt + 4.0
    else:
        t += x.get("gap", 0.35)
    gl, gr = pan(-0.05 if x["v"] == "H" else 0.08)
    p = int(t * SR); vL[p:p + len(s)] += s * gl; vR[p:p + len(s)] += s * gr
    timeline.append((round(t, 2), round(t + len(s) / SR, 2), x["v"], x["i"]))
    t += len(s) / SR
    k = x.get("sfx")
    if k in SFX:
        sig, lead = SFX[k]; p2 = int((t + 0.1) * SR); fx[p2:p2 + len(sig)] += room.room(sig, 0.12)[:len(sig)]
        swells.append((t, t + len(sig) / SR, 3.2 if k != "outro" else 4.5))
        t += 0.1 + lead if k != "outro" else 0.1 + len(sig) / SR * 0.6
end = t + 1.5; N = int(end * SR); vL = vL[:N]; vR = vR[:N]; fx = fx[:N]
rms = np.sqrt(np.mean(np.concatenate([vL, vR]) ** 2) + 1e-12)
b = sfx.bed(end + 5)[:N]; g = np.full(N, 1.0)
for s_, e_, gain in swells:
    i0 = max(int((s_ - 0.6) * SR), 0); i1 = min(int((e_ + 0.8) * SR), N); L = i1 - i0
    if L <= 0: continue
    w = np.sin(np.linspace(0, np.pi, L)) ** 0.7; g[i0:i1] = np.maximum(g[i0:i1], 1 + (gain - 1) * w)
if JT:  # 片頭音樂進行時把背景墊樂壓低
    g[int(JT[0] * SR):int(JT[1] * SR)] *= 0.15
fade = np.ones(N); fi = int(SR * 2.5); fade[:fi] = np.linspace(0, 1, fi); fo = int(SR * 5); fade[-fo:] = np.linspace(1, 0, fo)
beds = b * g * fade * (0.10 * rms / np.sqrt(np.mean(b ** 2)))
outL = vL + beds + fx; outR = vR + beds + fx
pk = max(np.max(np.abs(outL)), np.max(np.abs(outR))); print("peak", round(float(pk), 2), "min", round(end / 60, 2))
st = np.stack([outL, outR], axis=1).astype(np.float32)
if pk > 0.95: st *= 0.95 / pk
open(a.tmp, "wb").write(st.tobytes())
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", a.tmp, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-b:a", a.bitrate, "-ar", "44100", a.out], check=True)
os.remove(a.tmp)
json.dump(timeline + [("jingle", JT)], open(os.path.splitext(a.out)[0] + ".timeline.json", "w"), ensure_ascii=False)
print("done", a.out)
