#!/bin/bash
# The app's own run on the video's scene: film_run.sh RENDER_DIR WORK. The board gets the scene as the tests did, 960 px at 12 frames a second (every second frame).
# A tall render gives its middle square: the same lens and view as every test scene. Lock the board first. Writes WORK/film.lanes.json, WORK/film.taps.jsonl and ~/Datasets/fare-gate/synth/app/film/. Staged for the video: never scored, never quoted.
set -euo pipefail
cd "$(dirname "$0")/.."; src=$1; w=$2; root=$(mktemp -d); trap 'rm -rf "$root"; ssh iq9075 "docker stop -t 2 qimsdk-gate > /dev/null"' EXIT; mkdir -p "$root/film" "$w"
first=$(ls "$src/frames" | head -1); ext=${first##*.}; n=${first%.*}
ffmpeg -v error -framerate 24 -start_number $((10#$n)) -i "$src/frames/%0${#n}d.$ext" -vf "crop=iw:min(iw\,ih),select='not(mod(n,2))',setpts=N/12/TB,scale=960:960:flags=area" -r 12 -f rawvideo -pix_fmt bgr24 - < /dev/null |
  ffmpeg -v error -f rawvideo -pix_fmt bgr24 -s 960x960 -r 12 -i - -c:v libx264 -profile:v high -crf 12 -pix_fmt yuv420p "$root/film/clip.mp4"      # through raw frames, as synth.py does: straight from JPEGs the clip is full range, and the board's decoder refuses it
python3 - "$src/projection.json" "$root/film/projection.json" <<'PY'
import json, sys
p = json.load(open(sys.argv[1])); c = p["camera"]; w, h = c["size"]
if h > w: c["sensor_mm"] *= w / h; c["size"] = [w, w]      # Blender fits the sensor to the longer side
json.dump(p, open(sys.argv[2], "w"))
PY
uv run --quiet --with pyyaml scripts/scene_files.py "$root" "$w" film
RENDERS="$root" bash scripts/app_scenes.sh film
