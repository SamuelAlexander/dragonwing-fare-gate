#!/bin/bash
# On the board: one scene through the app at its real speed, tickets arriving live over MQTT (simulated taps), a staff-only zone added: mqtt_taps.sh SCENE
# Needs runs/SCENE.taps.jsonl and runs/SCENE-zone.lanes.json. Writes runs/SCENE-mqtt/ and what a subscriber saw, runs/SCENE-mqtt/broker.log.
set -eu
cd "$(dirname "$0")/.."; s=$1; o=runs/$s-mqtt; mkdir -p "$o"; rm -f "$o"/*
docker start qimsdk-gate > /dev/null 2>&1 || bash scripts/start_container.sh > /dev/null
docker exec qimsdk-gate sh -c 'python3 -c "import paho.mqtt" 2>/dev/null || pip3 install -q --break-system-packages --root-user-action=ignore paho-mqtt==2.2.0'
mosquitto_sub -h 127.0.0.1 -t 'faregate/#' -F '%I %t %p' > "$o/broker.log" & sub=$!; trap 'kill $sub 2>/dev/null || true' EXIT
docker exec -e GST_DEBUG=1 -w /home/qimsdk/gate qimsdk-gate timeout 120 python3 scripts/gate_app.py --input "clips/$s-orig.mp4" --lanes "runs/$s-zone.lanes.json" --mqtt 127.0.0.1 --out "$o" > "$o/app.log" 2>&1 & app=$!
until grep -q '^caps:' "$o/app.log" 2>/dev/null; do kill -0 $app 2>/dev/null || { cat "$o/app.log"; exit 1; }; sleep 0.02; done; t0=$(date +%s.%N)
while read -r t lane; do
  sleep "$(python3 -c "import time; print(max(0, $t0 + $t - time.time()))")"; mosquitto_pub -h 127.0.0.1 -q 1 -t faregate/tap -m "{\"lane\": \"$lane\"}"
done < <(python3 -c "import json; [print(r['t'], r['lane']) for r in sorted(map(json.loads, open('runs/$s.taps.jsonl')), key=lambda r: r['t'])]")
wait $app || { echo "APP FAILED"; tail -20 "$o/app.log"; exit 1; }; sleep 0.5
grep 'frames in' "$o/app.log"; echo "broker saw: $(grep -c 'faregate/tap' "$o/broker.log") taps, $(grep -c 'faregate/event' "$o/broker.log") events, $(grep -c 'faregate/counts' "$o/broker.log") counts"
