#!/usr/bin/env bash
set -e
INPUT_DIR="${1:-frames}"; OUTPUT_DIR="${2:-public/animations/product/v1}"; QUALITY="${3:-72}"
mkdir -p "$OUTPUT_DIR"
ffmpeg -hide_banner -loglevel error -i "$INPUT_DIR/frame_%04d.png" \
  -c:v libwebp -quality "$QUALITY" -compression_level 5 "$OUTPUT_DIR/frame_%04d.webp"
COUNT=$(find "$OUTPUT_DIR" -name 'frame_*.webp' | wc -l | tr -d ' ')
echo "Generated $COUNT WebP frames."
[ "$COUNT" -ge 120 ] || { echo "ERROR: fewer than 120 WebP frames."; exit 1; }
