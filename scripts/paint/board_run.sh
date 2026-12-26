#!/bin/bash
# The lifelike clip through the app on the IQ-9075: board_run.sh DIR OUT       (DIR: what prepare.py wrote. Lock the board first.)
# 1. the scored run, saved taps. 2. the same clip live, taps and events over MQTT, every message logged. 3. speed: the clip 25 times over, no taps.
# Writes OUT/scored, OUT/live (heads, events, counts, app.log), OUT/mqtt.log, OUT/speed.log. Fails if a frame is lost. The app is the published one, unchanged.
set -euo pipefail
cd "$(dirname "$0")/../.."; d=$1; o=$2; b=projects/dragonwing-fare-gate; mkdir -p "$o"; t=$(mktemp -d)
trap 'rm -rf "$t"; ssh iq9075 "docker stop -t 2 qimsdk-gate > /dev/null" || true' EXIT
for i in $(seq 25); do echo "file '$(cd "$d" && pwd)/clip.mp4'"; done > "$t/list"; ffmpeg -v error -f concat -safe 0 -i "$t/list" -c copy "$t/long.mp4"
ssh iq9075 "mkdir -p $b/samples/painted $b/runs"; rsync -a --exclude __pycache__ scripts app "iq9075:$b/"; rsync -a "$d/clip.mp4" "$d/lanes.json" "$d/taps.jsonl" "$t/long.mp4" "iq9075:$b/samples/painted/"
ssh iq9075 "cd $b && md5sum models/heads_w8a8_6out.tflite && bash scripts/run_sample.sh painted" < /dev/null | tee "$o/scored.log"; rsync -a "iq9075:$b/runs/painted/" "$o/scored/"
ssh iq9075 "cd $b && { timeout 25 mosquitto_sub -h 127.0.0.1 -v -t 'faregate/#' > runs/painted/mqtt.log 2>&1 & } ; sleep 1; bash scripts/run_sample.sh painted --live; wait" < /dev/null | tee "$o/live.log"
rsync -a "iq9075:$b/runs/painted/" "$o/live/"; mv "$o/live/mqtt.log" "$o/mqtt.log"
ssh iq9075 "cd $b && docker exec -e GST_DEBUG=1 -w /home/qimsdk/gate qimsdk-gate timeout 120 python3 scripts/gate_app.py --input samples/painted/long.mp4 --lanes samples/painted/lanes.json --out runs/painted-long 2>/dev/null | grep 'frames in'" < /dev/null | tee "$o/speed.log"
want=$(ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames -of csv=p=0 "$d/clip.mp4")
for r in scored live; do got=$(wc -l < "$o/$r/heads.jsonl" | tr -d ' '); [ "$got" = "$want" ] || { echo "VOID $r: $got of $want frames"; exit 1; }; echo "$r: all $got frames"; done
