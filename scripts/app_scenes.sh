#!/bin/bash
# The scored run: rendered scenes through the app itself, in IMSDK on the board, from the original clips: app_scenes.sh SCENE [SCENE ...]
# Lock the board first. Writes ~/Datasets/fare-gate/synth/det/SCENE.heads_imsdk.jsonl and .../app/SCENE/ (events, counts). Fails if a frame is lost.
set -eu
cd "$(dirname "$0")/.."; r=${RENDERS:-/Volumes/StudioWork/fare-gate/renders}; d=~/Datasets/fare-gate/synth; b=projects/dragonwing-fare-gate; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
uv run --quiet --with pyyaml scripts/scene_files.py "$r" "$t" "$@"
rsync -a --exclude __pycache__ scripts app "iq9075:$b/"; rsync -a models/heads_w8a8_6out.tflite "iq9075:$b/models/"; ssh iq9075 "mkdir -p $b/runs $b/clips"; rsync -a "$t/" "iq9075:$b/runs/"
for s in "$@"; do rsync -a "$r/$s/clip.mp4" "iq9075:$b/clips/$s-orig.mp4"; done
ssh iq9075 "docker start qimsdk-gate > /dev/null 2>&1 || bash $b/scripts/start_container.sh > /dev/null"
for s in "$@"; do ssh iq9075 "docker exec -e GST_DEBUG=1 -w /home/qimsdk/gate qimsdk-gate timeout 120 python3 scripts/gate_app.py --input clips/$s-orig.mp4 --lanes runs/$s.lanes.json --taps runs/$s.taps.jsonl --out runs/$s > $b/runs/$s.log 2>&1; grep -E 'frames in|FAILED' $b/runs/$s.log" < /dev/null
  mkdir -p "$d/app/$s"; rsync -a "iq9075:$b/runs/$s/" "$d/app/$s/"
  want=$(ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames -of csv=p=0 "$r/$s/clip.mp4"); got=$(wc -l < "$d/app/$s/heads.jsonl" | tr -d ' ')
  [ "$want" = "$got" ] || { echo "VOID $s: $got of $want frames"; exit 1; }; cp "$d/app/$s/heads.jsonl" "$d/det/$s.heads_imsdk.jsonl"; echo "$s: all $got frames"; done
ssh iq9075 "docker stop -t 2 qimsdk-gate > /dev/null"
