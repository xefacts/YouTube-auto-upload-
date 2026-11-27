#!/usr/bin/env bash
# Green screen video ko background image/video par composite karta hai.
# Usage: ./key_and_composite.sh green.mp4 background.jpg output.mp4
set -euo pipefail
GREEN="${1:?green screen video do}"
BG="${2:?background do}"
OUT="${3:?output do}"
ffmpeg -y -i "$GREEN" -i "$BG" -filter_complex \
"[1:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080[bg];\
[0:v]chromakey=0x00FF00:0.12:0.05,despill=type=green[keyed];\
[bg][keyed]overlay=0:0:format=auto,format=yuv420p" \
-c:v libx264 -crf 14 -preset medium -c:a copy -movflags +faststart "$OUT"
echo "Done: $OUT"
