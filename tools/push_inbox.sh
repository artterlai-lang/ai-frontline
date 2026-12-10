#!/usr/bin/env bash
# 把一集 mp3 推到 audio-inbox 暫存分支，交給 GitHub Actions 上傳到 Releases，
# 再等到 release 網址可以下載為止。mp3 不會進 main 的歷史。
#
# 用法（在儲存庫根目錄執行）：
#   bash tools/push_inbox.sh <混好的 mp3> <id> "<集數標題>"
# 成功時最後一行印出：OK <網址> <bytes>
set -euo pipefail
mp3="$1"; id="$2"; title="$3"
file="$(basename "$mp3")"
size=$(stat -c %s "$mp3" 2>/dev/null || stat -f %z "$mp3")
repo_url="$(git remote get-url origin)"
url="https://github.com/artterlai-lang/ai-frontline/releases/download/ep-${id}/${file}"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp "$mp3" "$tmp/$file"
# push 觸發的 workflow 是讀「被推上去的 commit」裡的檔案，所以孤兒分支也要帶一份 workflow
mkdir -p "$tmp/.github/workflows"
cp "$(git rev-parse --show-toplevel)/.github/workflows/publish-audio.yml" "$tmp/.github/workflows/"
python3 - "$tmp/inbox.json" "$id" "$file" "$title" <<'PY'
import json, sys
p, i, f, t = sys.argv[1:]
json.dump({"id": i, "file": f, "title": t}, open(p, "w", encoding="utf-8"), ensure_ascii=False)
PY
git -C "$tmp" init -q -b audio-inbox
git -C "$tmp" add -A
git -C "$tmp" -c user.name="ai-frontline bot" -c user.email="bot@users.noreply.github.com" \
  commit -q -m "inbox ${id}"
for n in 1 2 3 4; do
  git -C "$tmp" push -f "$repo_url" audio-inbox:audio-inbox && break
  [ "$n" = 4 ] && { echo "推送 audio-inbox 失敗" >&2; exit 1; }
  sleep $((n * 5))
done

echo "已推送，等 GitHub Actions 上傳（最多 10 分鐘）…"
for i in $(seq 1 60); do
  code=$(curl -sL -r 0-0 -o /dev/null -w "%{http_code}" "$url" || true)
  if [ "$code" = "206" ]; then
    got=$(curl -sSL -o /dev/null -w "%{http_code} %{size_download}" "$url" || true)
    if [ "$got" = "200 $size" ]; then
      echo "OK $url $size"
      exit 0
    fi
    echo "下載檢查不符：$got（應為 200 $size）" >&2
    exit 1
  fi
  sleep 10
done
echo "逾時：$url 還不能下載。到 https://github.com/artterlai-lang/ai-frontline/actions 看「上傳音檔到 Releases」的錯誤。" >&2
exit 1
