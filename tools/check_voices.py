#!/usr/bin/env python3
"""聆聽校對用：把各行人聲（主持人成品＋第二聲音乾淨檔）依序接起來，行與行之間留 1 秒，
輸出 voices.mp3 與 lines.txt（一行一段，行數＝段數），再交給 listen_check.py 聽。
用法：python3 check_voices.py plan.json --src <成品資料夾> --cl <cl資料夾> --date YYYYMMDD --out <資料夾> [--redo redo.json]
"""
import json, subprocess, sys, os, argparse
import numpy as np
from scipy.io import wavfile
ap = argparse.ArgumentParser(); ap.add_argument("plan"); ap.add_argument("--src", required=True); ap.add_argument("--cl", required=True)
ap.add_argument("--date", required=True); ap.add_argument("--out", required=True); ap.add_argument("--redo"); a = ap.parse_args()
SR = 44100; plan = json.load(open(a.plan)); REDO = json.load(open(a.redo)) if a.redo and os.path.exists(a.redo) else {}
def load(p): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout, dtype=np.float32)
parts = []
for x in plan:
    n = x["i"]
    if x["v"] == "M": s = wavfile.read(f"{a.cl}/seg{n:02d}.wav")[1].astype("float32")
    else: s = load(f"{a.src}/{REDO.get(str(n)) or x.get('name') or a.date + '_%02d.haowei' % n}.mp3")
    parts += [s, np.zeros(SR, dtype="float32")]
os.makedirs(a.out, exist_ok=True); raw = f"{a.out}/voices.f32"; np.concatenate(parts).tofile(raw)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw, "-b:a", "64k", f"{a.out}/voices.mp3"], check=True); os.remove(raw)
open(f"{a.out}/lines.txt", "w", encoding="utf-8").write("\n".join(x["text"] for x in plan) + "\n"); print("voices.mp3 / lines.txt 完成，共", len(plan), "段")
