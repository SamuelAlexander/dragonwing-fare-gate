#!/bin/bash
# All stills, then the sheet: draw.sh [frame numbers]
cd "$(dirname "$0")/../.."; [ -f scripts/explainer/local.env ] && . scripts/explainer/local.env      # CLIP_DIR, SEG_MODEL
r="uv run --quiet --with ai-edge-litert --with numpy --with opencv-python-headless --with pillow --with fonttools"
$r scripts/explainer/board.py media/storyboard "$@" 2>&1 | grep -v INFO; [ ! -f scripts/explainer/sheet.py ] || $r scripts/explainer/sheet.py media/storyboard media/storyboard/storyboard.jpg
