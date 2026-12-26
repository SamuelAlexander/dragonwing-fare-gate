#!/bin/bash
# The README's clips and stills, drawn from the app's own runs on the board (scripts/draw.py stops if a number differs): readme_media.sh [SCENE_CLIP ...]
# Clips: catch suitcase packs hair zone gap. Run through offload. Writes images/*.gif and images/*.jpg; the drawn MP4s stay in the work folder.
set -eu
cd "$(dirname "$0")/.."; r=/Volumes/StudioWork/fare-gate/renders; w=/Volumes/StudioWork/fare-gate/readme; d=~/Datasets/fare-gate/synth/app; mkdir -p "$w" images
uv run --quiet --with pyyaml scripts/scene_files.py "$r" "$w" pairs-d normal-a packs-a pairs-e long-e tune-d gap-40 gap-30 gap-25; uv run --quiet --with pyyaml scripts/zone_file.py "$r" "$w" tune-d lane3 6.8 8.5 > /dev/null
draw() { local s=$1 lanes=$2; shift 2; [ -s "$w/$s.mp4" ] && [ $# = 0 ] || uv run --quiet --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/draw.py "$r/$s/clip.mp4" "$w/$lanes.lanes.json" "$w/$s.taps.jsonl" "$d/$s" "$w/$s.mp4" --wall "$r/clean-wall/still_0000_frames.jpg" "$@"; }
gif() { ffmpeg -v error -y -ss "$2" -t "$3" -i "$1" ${6:+-ss "$2" -t "$3" -i "$6"} -filter_complex "$5,split[a][b];[a]palettegen=max_colors=${colors:-160}:stats_mode=${stats:-diff}[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" "$4"; ls -la "$4" | awk '{print $9, int($5/1024) " KB"}'; }
for c in ${@:-catch suitcase packs hair zone gap}; do case $c in
  catch) draw pairs-d pairs-d; gif "$w/pairs-d.mp4" 3.6 5.2 images/catch-and-miss.gif "[0:v]scale=640:-1:flags=lanczos";;
  suitcase) draw normal-a normal-a; gif "$w/normal-a.mp4" 2.6 5.4 images/suitcases.gif "[0:v]scale=640:-1:flags=lanczos";;
  packs) draw packs-a packs-a; gif "$w/packs-a.mp4" 4.0 5.0 images/backpacks.gif "[0:v]scale=640:-1:flags=lanczos";;
  hair) draw pairs-e pairs-e & draw long-e long-e & wait      # the middle lane of both, side by side
    uv run --quiet --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/caption_strip.py "$w/strip.png" 850 904 "Ponytail" "Long loose hair"
    ffmpeg -v error -y -ss 9.4 -t 2.6 -i "$w/pairs-e.mp4" -ss 9.4 -t 2.6 -i "$w/long-e.mp4" -loop 1 -framerate 12 -t 2.6 -i "$w/strip.png" -filter_complex "[0:v]crop=420:780:330:48,pad=430:780:0:0:0x0D1715[l];[1:v]crop=420:780:330:48[q];[l][q]hstack[v];[v][2:v]vstack=shortest=1[o]" -map "[o]" -c:v libx264 -crf 14 -pix_fmt yuv420p "$w/hair.mp4"
    gif "$w/hair.mp4" 0 2.6 images/same-woman-two-hairstyles.gif "[0:v]scale=680:-1:flags=lanczos";;
  gap)      # the middle gate, the same pair at three gaps
    for g in 40 30 25; do draw gap-$g gap-$g --span 3.0 5.7 & done; wait
    uv run --quiet --with pillow --with numpy --with fonttools --with opencv-python-headless scripts/caption_strip.py "$w/strip3.png" 1280 904 "0.4 m apart" "0.3 m apart" "Touching, 0.25 m"
    ffmpeg -v error -y -i "$w/gap-40.mp4" -i "$w/gap-30.mp4" -i "$w/gap-25.mp4" -loop 1 -framerate 12 -i "$w/strip3.png" -filter_complex "[0:v]crop=420:780:330:48,pad=430:780:0:0:0x0D1715[l];[1:v]crop=420:780:330:48,pad=430:780:0:0:0x0D1715[m];[2:v]crop=420:780:330:48[q];[l][m][q]hstack=3[v];[v][3:v]vstack=shortest=1[o]" -map "[o]" -c:v libx264 -crf 14 -pix_fmt yuv420p "$w/gap.mp4"
    colors=256 stats=full gif "$w/gap.mp4" 0 2.6 images/three-gaps.gif "[0:v]scale=860:-1:flags=lanczos";;
  zone) draw tune-d tune-d-zone; gif "$w/tune-d.mp4" 5.2 4.6 images/staff-zone.gif "[0:v]scale=640:-1:flags=lanczos";;
esac; done
