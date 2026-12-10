#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 mp3 上傳到 GitHub Releases（每集一個 release，tag＝ep-<id>）。

由 GitHub Actions（.github/workflows/publish-audio.yml）執行，不在雲端 Claude 裡跑：
雲端 Claude 的 GitHub 權限不能建立 release，Actions 的 GITHUB_TOKEN 可以。

用法：
  python3 tools/upload_audio.py one <mp3 路徑> <id> "<release 標題>"
  python3 tools/upload_audio.py backfill        # 依 episodes.json，把 audio/ 裡還沒搬的集數全部上傳

- 需要 gh 與環境變數 GH_TOKEN、GITHUB_REPOSITORY（Actions 內建）。
- 可重複執行：release 已存在就沿用；同名附件大小相同就跳過，不同就刪掉重傳。
- 上傳後實際下載檢查：HTTP 200、大小一致、支援 Range（Apple Podcasts 要求）。
"""
import json, os, subprocess, sys, urllib.parse
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "artterlai-lang/ai-frontline")
ROOT = Path(__file__).resolve().parent.parent


def gh(*args, input_path=None, check=True):
    cmd = ["gh", "api", *args]
    if input_path:
        cmd += ["--input", str(input_path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"gh api 失敗：{' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r


def asset_url(ep_id, filename):
    return f"https://github.com/{REPO}/releases/download/ep-{ep_id}/{urllib.parse.quote(filename)}"


def get_or_create_release(ep_id, title):
    tag = f"ep-{ep_id}"
    r = gh(f"repos/{REPO}/releases/tags/{tag}", check=False)
    if r.returncode == 0:
        return json.loads(r.stdout)
    r = gh(f"repos/{REPO}/releases", "-X", "POST",
           "-f", f"tag_name={tag}", "-f", "target_commitish=main",
           "-f", f"name={title}",
           "-f", "body=本集音檔（Podcast RSS 的音檔連結指向這裡）。請勿刪除這個 release 或附件，否則 RSS 會斷。")
    return json.loads(r.stdout)


def verify(url, size):
    r = subprocess.run(["curl", "-sSL", "--retry", "5", "--retry-all-errors", "-o", "/dev/null",
                        "-w", "%{http_code} %{size_download}", url], capture_output=True, text=True)
    code, got = (r.stdout.split() + ["", ""])[:2]
    if code != "200" or int(got or 0) != size:
        raise SystemExit(f"下載檢查失敗：{url} → HTTP {code}，{got} bytes（應為 {size}）")
    r = subprocess.run(["curl", "-sSL", "-o", "/dev/null", "-r", "0-99", "-w", "%{http_code}", url],
                       capture_output=True, text=True)
    if r.stdout.strip() != "206":
        raise SystemExit(f"Range 檢查失敗：{url} → HTTP {r.stdout.strip()}（應為 206）")


def upload(mp3, ep_id, title):
    mp3 = Path(mp3)
    size = mp3.stat().st_size
    rel = get_or_create_release(ep_id, title)
    same = [a for a in rel.get("assets", []) if a["name"] == mp3.name]
    if same and same[0]["size"] == size:
        print(f"已存在，略過上傳：{mp3.name}")
    else:
        if same:
            gh(f"repos/{REPO}/releases/assets/{same[0]['id']}", "-X", "DELETE")
            print(f"大小不同，刪掉舊附件重傳：{mp3.name}")
        up = (f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets"
              f"?name={urllib.parse.quote(mp3.name)}")
        gh(up, "-X", "POST", "-H", "Content-Type: audio/mpeg", input_path=mp3)
        print(f"已上傳：{mp3.name}（{size} bytes）")
    url = asset_url(ep_id, mp3.name)
    verify(url, size)
    print(f"OK {url} {size}")
    return size


def main():
    a = sys.argv[1:]
    if a == ["backfill"]:
        eps = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
        for e in sorted(eps, key=lambda x: x["pub"]):
            if e.get("audio") == "release":
                continue
            src = ROOT / "audio" / e["file"]
            if not src.exists():
                raise SystemExit(f"找不到 {src}")
            size = upload(src, e["id"], e["title"])
            if size != e["bytes"]:
                raise SystemExit(f"{e['id']}：episodes.json bytes={e['bytes']} 與檔案 {size} 不符")
    elif len(a) == 4 and a[0] == "one":
        upload(a[1], a[2], a[3])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
