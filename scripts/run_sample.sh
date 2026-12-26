#!/bin/bash
# On the board: one sample through the app, in IMSDK on the NPU: run_sample.sh NAME [--live | --reader]      (NAME is a folder in samples/)
# --live plays the clip at its real speed and sends the simulated ticket taps over MQTT while it runs. --reader does the same but sends no taps: they come from your own reader.
# Writes runs/NAME/.
set -eu
cd "$(dirname "$0")/.."; n=$1; mode=${2:-}; s=samples/$n; o=runs/$n; mkdir -p "$o"; [ -s "$s/clip.mp4" ] || { echo "no sample $n; there are: $(ls samples)"; exit 1; }
case "$mode" in ""|--live|--reader) ;; *) echo "unknown option $mode: use --live or --reader"; exit 1 ;; esac
D=(docker); docker info > /dev/null 2>&1 || D=(sudo docker)
"${D[@]}" start qimsdk-gate > /dev/null 2>&1 || bash scripts/start_container.sh > /dev/null
ours='^ *[0-9.]+ s  |frames in|FAILED'      # the app's own lines; the drivers print too, all of it is in runs/NAME/*.log
app() { "${D[@]}" exec -e GST_DEBUG=1 -w /home/qimsdk/gate qimsdk-gate timeout 120 python3 scripts/gate_app.py --input "$s/clip.mp4" --lanes "$s/lanes.json" --out "$o" "$@"; }
if [ -z "$mode" ]; then app --taps "$s/taps.jsonl" 2> "$o/errors.log" | tee "$o/app.log" | grep -E "$ours"; exit "${PIPESTATUS[0]}"; fi
"${D[@]}" exec qimsdk-gate sh -c 'python3 -c "import paho.mqtt" 2>/dev/null || pip3 install -q --break-system-packages --root-user-action=ignore paho-mqtt==2.2.0'
app --mqtt 127.0.0.1 > "$o/app.log" 2> "$o/errors.log" & a=$!
until grep -q '^caps:' "$o/app.log" 2>/dev/null; do kill -0 $a 2>/dev/null || { cat "$o/errors.log"; exit 1; }; sleep 0.02; done
if [ "$mode" = --reader ]; then echo "playing: send your taps to faregate/tap"; else python3 - "$s/taps.jsonl" <<'P' &
import json, subprocess, sys, time
t0 = time.time()
for r in map(json.loads, open(sys.argv[1])):
    time.sleep(max(0, t0 + r["t"] - time.time())); subprocess.run(["mosquitto_pub", "-h", "127.0.0.1", "-q", "1", "-t", "faregate/tap", "-m", json.dumps({"lane": r["lane"]})], check=True)
P
fi
e=0; wait $a || e=$?; grep -E "$ours" "$o/app.log"; exit $e
