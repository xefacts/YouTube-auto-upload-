#!/usr/bin/env bash
# Hamari cinematic LUT + YouTube loudness (-14 LUFS) ek hi pass mein.
# Usage: ./apply_lut_and_loudnorm.sh input.mp4 output.mp4
set -euo pipefail
IN="${1:?input do}"
OUT="${2:?output do}"
LUT="$(cd "$(dirname "$0")/../../.." && pwd)/media-assets/assets/video-editing/luts/teal-orange-cinematic.cube"
ffmpeg -y -i "$IN" -vf "lut3d='$LUT'" \
-af "loudnorm=I=-14:TP=-1:LRA=11" \
-c:v libx264 -crf 16 -preset medium -c:a aac -b:a 320k -movflags +faststart "$OUT"
echo "Done: $OUT (LUT + -14 LUFS)"
