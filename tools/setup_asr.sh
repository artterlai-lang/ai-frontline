#!/bin/bash
# 安裝「聆聽校對」的兩位聽寫員（雲端工作環境用；模型從 GitHub 下載，約 400 MB）
set -e
D="${1:-$HOME/asr}"; mkdir -p "$D"; cd "$D"
pip install --break-system-packages -q sherpa-onnx pypinyin opencc-python-reimplemented numpy
R=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
for n in sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17 sherpa-onnx-paraformer-zh-2024-03-09; do
  [ -d "$n" ] || { curl -sL "$R/$n.tar.bz2" | tar xj; }
done
cp "$(dirname "$0")"/listen_check.py "$(dirname "$0")"/splice.py "$D"/
echo "聽寫員就緒：$D"
