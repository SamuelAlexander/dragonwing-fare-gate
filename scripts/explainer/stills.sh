#!/bin/bash
# Stills of both shapes, four at a time, and a page of each: stills.sh OUT_FOLDER second ...
set -eu; cd "$(dirname "$0")/../.."; [ -f scripts/explainer/local.env ] && . scripts/explainer/local.env; O=$1; shift; mkdir -p "$O"
r="uv run --quiet --with numpy --with opencv-python-headless --with pillow --with fonttools"
for L in wide tall; do printf "$L $O %s\n" "$(echo "$@" | xargs -n $(( ($# + 1) / 2 )) | head -1)" "$(echo "$@" | xargs -n $(( ($# + 1) / 2 )) | tail -n +2)"; done | xargs -P 4 -L 1 $r scripts/explainer/film.py still
$r scripts/explainer/contact.py "$O/page-wide.jpg" 3 760 "$O"/wide-*.jpg & $r scripts/explainer/contact.py "$O/page-tall.jpg" 6 400 "$O"/tall-*.jpg & wait
