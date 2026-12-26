#!/bin/bash
# Render specs one after another through the studio's renderer and queue: render_specs.sh pairs-a pairs-b
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); out=/Volumes/StudioWork/fare-gate/renders
cd ~/Projects/studio/skills/synthetic-footage
for s in "$@"; do [ -s "$out/$s/clip.mp4" ] || offload --local --name "fare-$s" -- uv run --quiet scripts/synth.py "$here/specs/$s.yaml" "$out/$s" > "$out/$s.log" 2>&1 || echo "FAILED $s"; echo "done $s"; done
