#!/bin/bash
# The README's hero and the Project Hub cover, from the 4:3 cut of the video: hero_gif.sh VIDEO_4x3 [HUB_COVER_OUT]. Run through offload.
set -eu; cd "$(dirname "$0")/.."; v=$1
gif() { ffmpeg -v error -y -t "$2" -i "$v" -vf "fps=$4,scale=$3:-1:flags=lanczos,hqdn3d=2:2:5:5,tpad=stop_mode=clone:stop_duration=$6,split[a][b];[a]palettegen=max_colors=$5:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" "$1"; ls -la "$1" | awk '{print $9, int($5/1024) " KB"}'; }
gif images/hero.gif 14 720 10 240 0          # one ticket and two people, then all gates: until the figures fade in
[ $# -lt 2 ] || { mkdir -p "$(dirname "$2")"; gif "$2" 6.5 800 12 160 1; }      # the catch alone; the hub takes 5 MB at most
