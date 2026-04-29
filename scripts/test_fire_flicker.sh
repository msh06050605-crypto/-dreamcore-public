#!/bin/bash
# Fire flicker test — applies time-varying brightness/saturation to existing fire region.
# Keeps original pixel art intact, just modulates the light.

set -e

BASE="workspace/video_clips/manual/pixel_art_hooded_tra...-1940121681-0.png"
OUTPUT="workspace/output/test_fire_flicker.mp4"

# Fire region (tuned to this specific image's campfire)
FIRE_X=490
FIRE_Y=720
FIRE_W=250
FIRE_H=200
DURATION=60

mkdir -p "$(dirname "$OUTPUT")"

# Two sine waves at different frequencies → irregular natural flicker
# brightness oscillates ±0.06, saturation ±0.15
ffmpeg -y \
  -loop 1 -t ${DURATION} -i "$BASE" \
  -filter_complex "
    [0:v]split[base][fireregion];
    [fireregion]crop=${FIRE_W}:${FIRE_H}:${FIRE_X}:${FIRE_Y},
      eq=brightness='0.06*sin(2*PI*t*4)+0.03*sin(2*PI*t*7.3)':saturation='1+0.15*sin(2*PI*t*5)':eval=frame
    [fire];
    [base][fire]overlay=${FIRE_X}:${FIRE_Y}
  " \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -preset fast \
  -r 30 \
  "$OUTPUT"

echo "Output: $OUTPUT"
ls -lh "$OUTPUT"
