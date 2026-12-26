#!/bin/bash
# The README's GIFs from the film: gifs.sh HERO.mp4 FILM_WIDE.mp4 [HUB_COVER.gif]     (HERO: film.py render hero)
set -eu; cd "$(dirname "$0")/../.."; h=$1 f=$2
gif() { ${FFMPEG:-ffmpeg} -v error -y -ss "$3" -t "$4" -i "$2" -vf "fps=$5,scale=$6:-1:flags=lanczos,hqdn3d=1.5:1.5:4:4,split[a][b];[a]palettegen=max_colors=200:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" "$1"; ls -la "$1" | awk '{print $9, int($5/1024) " KB"}'; }
gif images/hero.gif "$h" 0 14 10 720 & gif images/two-heads.gif "$f" 6 5 10 960 & gif images/tickets-and-heads.gif "$f" 11.4 4.3 10 960 &
[ $# -lt 3 ] || gif "$3" "$h" 3.6 5.6 10 720 &                                 # the catch alone; the Project Hub takes 5 MB at most
wait
