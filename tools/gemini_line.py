#!/usr/bin/env python3
"""AI 前線第二聲音（對談角色）：用 Gemini 語音念一行稿，輸出 WAV。只用標準函式庫，配音站直接呼叫。

用法：python3 gemini_line.py --text-file 稿.txt --out 輸出.wav [--voice Sulafat] [--model gemini-3.8-flash-tts]
金鑰：--key-file（預設 ~/SynologyDrive/nono banana工作室/gemini_key.txt，和短影音同一份）或環境變數 GEMINI_API_KEY。
      金鑰只由程式讀取，不印出、不寫進儲存庫。
設定和短影音／長影音 Gemini 旁白一致：同一個模型、同一段「台灣口音、不要播音腔、一字不差」的風格指示。
"""
import argparse, base64, json, os, struct, sys, time, urllib.error, urllib.request

API = "https://generativelanguage.googleapis.com/v1beta/interactions"
STYLE = ("台灣人說國語的自然口音，像跟同事聊天一樣親切、輕鬆，語速自然，不要播音腔。"
         "一字不差照稿唸，不要自己加或刪任何字，包括語助詞。"
         "多音字和兩岸讀音不同的字，一律用台灣教育部國語辭典的讀音（例如星期的期念二聲、企業的企念四聲、垃圾念ㄌㄜˋㄙㄜˋ）。"
         "你是 Podcast 裡坐在主持人旁邊的來賓，用好奇、真誠的語氣接話或提問")


def find_audio(o):
    if isinstance(o, dict):
        if isinstance(o.get("data"), str) and len(o["data"]) > 2000: return o["data"]
        o = list(o.values())
    if isinstance(o, list):
        for v in reversed(o):
            r = find_audio(v)
            if r: return r
    return None


def wav_header(n, sr=24000):
    return b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, sr, sr * 2, 2, 16) + b"data" + struct.pack("<I", n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="Sulafat"); ap.add_argument("--model", default="gemini-3.8-flash-tts")
    ap.add_argument("--key-file", default="~/SynologyDrive/nono banana工作室/gemini_key.txt")
    a = ap.parse_args()
    kf = os.path.expanduser(a.key_file)
    key = open(kf).read().strip() if os.path.exists(kf) else os.environ.get("GEMINI_API_KEY", "")
    if not key: sys.exit("找不到 Gemini 金鑰")
    text = " ".join(l.strip() for l in open(a.text_file, encoding="utf-8") if l.strip())
    body = {"model": a.model,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                       "annotations": [{"type": "speech_metadata", "style": STYLE}]}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": a.voice}]}}
    for t in range(1, 5):
        try:
            req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                         headers={"content-type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = find_audio(json.loads(r.read()))
            if not d: raise RuntimeError("回應裡沒有音訊")
            b = base64.b64decode(d)
            open(a.out, "wb").write(b if b[:4] == b"RIFF" else wav_header(len(b)) + b)
            print("ok", a.voice, a.out); return
        except urllib.error.HTTPError as e:
            msg = f"HTTP {e.code} {e.read().decode(errors='ignore')[:200]}"; wait = 20 if e.code == 429 else 3 * t
        except Exception as e:
            msg = str(e)[:200]; wait = 3 * t
        print(f"第 {t} 次失敗：{msg}", file=sys.stderr); time.sleep(wait)
    sys.exit(1)


if __name__ == "__main__":
    main()
