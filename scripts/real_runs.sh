#!/bin/bash
# One Juelich session, from 4K film to heads: real_runs.sh SESSION (2PM). Cuts the gate area on this Mac, runs the 8-bit head model on the board's NPU in two processes, fetches the boxes.
# Lock the board first. Sessions are independent, so run them at the same time. Writes ~/Datasets/fare-gate/real/RUN.{mp4,json} and .../real/det/RUN.heads_npu.jsonl.
set -eu
cd "$(dirname "$0")/.."; k=$1; real=~/Datasets/fare-gate/real; b=projects/dragonwing-fare-gate; runs=(); mkdir -p "$real/det"
for f in ~/Datasets/fare-gate/juelich-2022-luggage/top1/"$k"*.mp4; do runs+=("$(basename "$f" .mp4)"); done; echo "$k: ${#runs[@]} runs"
offload --local --name "fare-juelich-$k" -- uv run --quiet --with numpy scripts/juelich_prep.py "${runs[@]}"
rsync -a scripts/detect.py "iq9075:$b/scripts/"; rsync -a $(printf "$real/%s.mp4 " "${runs[@]}") "iq9075:$b/clips/"
h=$(( (${#runs[@]} + 1) / 2 )); pids=()
for part in 0 1; do c=$(printf 'clips/%s.mp4 ' "${runs[@]:$((part * h)):$h}")
  ssh iq9075 "cd $b && .venv/bin/python scripts/detect.py --npu --tag _npu --model heads --out det $c > npu-$k-$part.log 2>&1; e=\$?; grep -E 'rror' npu-$k-$part.log; exit \$e" < /dev/null & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
rsync -a $(printf "iq9075:$b/det/%s.heads_npu.jsonl " "${runs[@]}") "$real/det/"
for r in "${runs[@]}"; do n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$real/$r.mp4"); g=$(wc -l < "$real/det/$r.heads_npu.jsonl" | tr -d ' '); [ "$n" = "$g" ] || { echo "VOID $r: $g of $n frames"; exit 1; }; done; echo "$k: all frames of ${#runs[@]} runs"
