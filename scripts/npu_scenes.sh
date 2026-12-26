#!/bin/bash
# Rendered scenes -> 640 x 640 clips -> heads on the board's NPU -> back on this Mac: npu_scenes.sh SCENE [SCENE ...]
# Lock the board first. Writes ~/Datasets/fare-gate/synth/det/SCENE.heads_npu.jsonl; score with scripts/score_app.py ... heads_npu SCENE.
set -eu
cd "$(dirname "$0")/.."; r=/Volumes/StudioWork/fare-gate/renders; d=~/Datasets/fare-gate/synth; b=projects/dragonwing-fare-gate; list=()
for s in "$@"; do
  [ -s "$d/$s.mp4" ] || ffmpeg -v error -i "$r/$s/clip.mp4" -vf scale=640:640:flags=area -c:v libx264 -crf 12 -pix_fmt yuv420p "$d/$s.mp4" < /dev/null
  rsync -a "$d/$s.mp4" "iq9075:$b/clips/"; list+=("clips/$s.mp4")
done
rsync -a scripts/detect.py "iq9075:$b/scripts/"; rsync -a models/heads_w8a8.tflite "iq9075:$b/models/"
ssh iq9075 "cd $b && .venv/bin/python scripts/detect.py --npu --tag _npu --model heads --out det ${list[*]} > npu.log 2>&1; e=\$?; grep -E 'ms a frame|rror' npu.log; exit \$e"
for s in "$@"; do rsync -a "iq9075:$b/det/$s.heads_npu.jsonl" "$d/det/"; [ "$(wc -l < "$d/det/$s.heads_npu.jsonl")" -gt 0 ] || { echo "EMPTY $s"; exit 1; }; done
