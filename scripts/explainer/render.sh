#!/bin/bash
# The film in a shape, rendered in parts side by side: render.sh wide|tall out.mp4   (needs `film.py masks` once)
set -eu
cd "$(dirname "$0")/../.."; [ -f scripts/explainer/local.env ] && . scripts/explainer/local.env; L=$1 OUT=$2 N=${PARTS:-3}; pids=()
r="uv run --quiet --with numpy --with opencv-python-headless --with pillow --with fonttools"
# A shape after the other, never both at once: a part takes 2 to 3 GB. The parts go to the folder of the output, not to the internal disk.
mkdir -p "$(dirname "$OUT")"; D=$(mktemp -d "$(cd "$(dirname "$OUT")" && pwd)/parts.XXXXXX"); export TMPDIR=$D
trap 'kill "${pids[@]}" 2> /dev/null || true; rm -rf "$D"' EXIT
for i in $(seq 0 $((N - 1))); do $r scripts/explainer/film.py render "$L" "$D/$i.mp4" --part "$i/$N" & pids+=($!); echo "file '$D/$i.mp4'" >> "$D/list"; done
for p in "${pids[@]}"; do wait "$p"; done
${FFMPEG:-ffmpeg} -v error -y -f concat -safe 0 -i "$D/list" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart "$OUT"
${FFPROBE:-ffprobe} -v error -show_entries stream=width,height,nb_frames:format=duration,size -of csv=p=0 "$OUT"
