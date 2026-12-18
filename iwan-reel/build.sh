#!/usr/bin/env bash
# Full pipeline. Needs node + playwright (Chromium), python3 + numpy/scipy/pyloudnorm/requests, ffmpeg.
#
# Voiceover (optional, needs an ElevenLabs key on the network proxy):
#   python3 dialogue.py                      (default: 5 voices in conversation, lines cached in out/voice/lines)
#   python3 tts.py narrate <voice_id> eleven_multilingual_v2     (XI_SPEED=1.12 XI_FREE=1 on the free plan)
# If out/voice/alignment.json exists, the video is re-timed so every word pops in as it is spoken.
set -euo pipefail
cd "$(dirname "$0")"
FR="${FRAMES_DIR:-$PWD/frames}"
mkdir -p "$FR" out && rm -f "$FR"/*.jpg

node render.cjs cues                         # cue + spoken-word times from the animation timeline
VOICE_MODE="${VOICE_MODE:-dialogue}"          # dialogue (several people) | narrator (one voice) | recording (your own voice)
if [ "$VOICE_MODE" = dialogue ] && [ -d out/voice/lines ]; then
  python3 dialogue.py                        # multi-voice conversation (cached lines, auto dialect check)
  python3 sync.py
elif [ "$VOICE_MODE" = recording ]; then        # your own recording: python3 myvoice.py <file> first
  python3 sync.py
elif [ -f out/voice/alignment.json ]; then
  python3 tighten.py 1.05                    # shorter pauses, dramatic beats, remapped word times
  python3 sync.py                            # word-level time warp -> out/warp.json, out/voice/voice.wav
else
  rm -f out/warp.json out/warp.js out/iwan-mix.wav
fi
if [ "$VOICE_MODE" = dialogue ] && [ -f out/warp.json ] && [ -f out/voice/speakers.json ]; then
  python3 cast.py                            # on-screen characters: who is on stage + lip-sync -> out/cast.js
  node render.cjs cues                       # again, now with the character entrance sounds
else
  rm -f out/cast.js
fi
python3 audio.py                             # out/iwan-music-sfx.wav (+ out/iwan-mix.wav with the voice)
FRAMES_DIR="$FR" node render.cjs frames 3    # 1080x1920 @ 30 fps
COVER_T="${COVER_T:-$([ "$VOICE_MODE" = recording ] && echo 2.9 || echo 1.6)}"
node render.cjs cover "$COVER_T"             # out/cover.jpg

VF="scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p"
X264=(-c:v libx264 -preset slow -crf 18 -profile:v high -level 4.2 -g 60 -colorspace bt709 -color_primaries bt709 -color_trc bt709)
AAC=(-c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest)

ffmpeg -v error -y -framerate 30 -i "$FR/f%05d.jpg" -vf "$VF" "${X264[@]}" -movflags +faststart out/iwan-reel-silent.mp4
if [ -f out/iwan-mix.wav ]; then
  ffmpeg -v error -y -i out/iwan-reel-silent.mp4 -i out/iwan-mix.wav -map 0:v -map 1:a -c:v copy "${AAC[@]}" out/iwan-reel.mp4
  ffmpeg -v error -y -i out/iwan-reel-silent.mp4 -i out/iwan-music-sfx.wav -map 0:v -map 1:a -c:v copy "${AAC[@]}" out/iwan-reel-music-only.mp4
else
  ffmpeg -v error -y -i out/iwan-reel-silent.mp4 -i out/iwan-music-sfx.wav -map 0:v -map 1:a -c:v copy "${AAC[@]}" out/iwan-reel.mp4
fi
ls -la out/*.mp4 out/*.wav out/cover.jpg
