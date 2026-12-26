#!/bin/bash
# On the board: detect.sh MODEL TAG RUN... Splits the clips over two processes. Usage: board_detect.sh heads none 1AM020 1PM030
set -eu
cd "$(dirname "$0")/.."; m=$1; cap=$2; shift 2; n="--threads 4"; [ "$m" = person ] && n="--npu"
a=(); b=(); i=0; for r in "$@"; do if ((i++ % 2)); then b+=("clips/$r.mp4"); else a+=("clips/$r.mp4"); fi; done
.venv/bin/python scripts/detect.py $n --model "$m" --cap "$cap" --out det "${a[@]}" > "log_$m-$cap-a" 2>&1 &
[ ${#b[@]} -gt 0 ] && .venv/bin/python scripts/detect.py $n --model "$m" --cap "$cap" --out det "${b[@]}" > "log_$m-$cap-b" 2>&1 &
wait; grep -h -E "ms a frame|Error|rror:" log_$m-$cap-*
