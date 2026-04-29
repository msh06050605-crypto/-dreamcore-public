#!/bin/bash
# Fire flicker overlay test — composites animated CC0 campfire sprite on base pixel art image.
# Uses nearest-neighbor scaling to preserve pixel grid.

set -e

BASE="workspace/video_clips/manual/pixel_art_hooded_tra...-1940121681-0.png"
SPRITE="workspace/overlays/fire/campfire-sprite-sheet.png"
OUTPUT="workspace/output/test_fire_loop.mp4"

# Overlay placement (tuned to user's 1024x1024 image — campfire at ~center-right bottom)
FIRE_SCALE=160      # scaled sprite size (32 * 5 = 160 for pixel-perfect 5x)
FIRE_X=450          # top-left X for overlay (centers on fire visual)
FIRE_Y=700          # top-left Y
FPS=8               # sprite animation speed
DURATION=60         # test video length (seconds)
FRAME_COUNT=4       # frames in sprite sheet
FRAME_SIZE=32       # source frame width/height

mkdir -p "$(dirname "$OUTPUT")"

ffmpeg -y \
  -loop 1 -t ${DURATION} -i "$BASE" \
  -loop 1 -t ${DURATION} -i "$SPRITE" \
  -filter_complex "
    [1:v]
      crop=${FRAME_SIZE}:${FRAME_SIZE}:'mod(trunc(t*${FPS}),${FRAME_COUNT})*${FRAME_SIZE}':0,
      scale=${FIRE_SCALE}:${FIRE_SCALE}:flags=neighbor
    [fire];
    [0:v][fire] overlay=${FIRE_X}:${FIRE_Y}:shortest=0
  " \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -preset fast \
  -r 30 \
  "$OUTPUT"

echo "Output: $OUTPUT"
ls -lh "$OUTPUT"
