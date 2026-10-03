#!/usr/bin/env bash
set -e
INPUT="${1:-input.mp4}"; OUTPUT_DIR="${2:-frames}"; FPS="${3:-18}"
mkdir -p "$OUTPUT_DIR"
ffmpeg -hide_banner -loglevel warning -i "$INPUT" \
  -vf "fps=${FPS},scale='min(1920,iw)':-2" -q:v 2 "$OUTPUT_DIR/frame_%04d.png"
COUNT=$(find "$OUTPUT_DIR" -name 'frame_*.png' | wc -l | tr -d ' ')
echo "Extracted $COUNT frames."
[ "$COUNT" -ge 120 ] || { echo "ERROR: fewer than 120 frames."; exit 1; }
