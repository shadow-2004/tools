#!/usr/bin/env bash
# Full pipeline: cues -> audio -> frames -> cover -> MP4s.  Needs node + playwright (Chromium), python3 + numpy/scipy, ffmpeg.
set -euo pipefail
cd "$(dirname "$0")"
FR="${FRAMES_DIR:-$PWD/frames}"
mkdir -p "$FR" out && rm -f "$FR"/*.jpg

node render.cjs cues                       # sound-effect cue times from the animation timeline
python3 audio.py                           # -> out/iwan-music-sfx.wav
FRAMES_DIR="$FR" node render.cjs frames 3  # 1320 frames @ 1080x1920, 30 fps
node render.cjs cover 1.6                  # -> out/cover.jpg (first-frame hook, for the Reel cover)

VF="scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p"
X264=(-c:v libx264 -preset slow -crf 18 -profile:v high -level 4.2 -g 60 -colorspace bt709 -color_primaries bt709 -color_trc bt709)

ffmpeg -v error -y -framerate 30 -i "$FR/f%05d.jpg" -i out/iwan-music-sfx.wav -vf "$VF" "${X264[@]}" \
  -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest out/iwan-reel.mp4
ffmpeg -v error -y -i out/iwan-reel.mp4 -map 0:v -c copy -movflags +faststart out/iwan-reel-silent.mp4
ls -la out/*.mp4 out/*.wav out/cover.jpg
