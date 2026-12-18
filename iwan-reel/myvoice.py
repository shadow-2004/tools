#!/usr/bin/env python3
"""Use your own voice recording as the voiceover.

    python3 myvoice.py <recording.(wav|mp3|m4a|ogg|...)>

  * transcribes the recording with ElevenLabs Scribe (time of every letter)
  * writes out/voice/transcript.txt  (what was actually said: put these exact words on screen)
  * writes out/voice/tight.wav + out/voice/alignment-tight.json for sync.py
Your timing is kept as recorded; only silence at the very start/end is trimmed.
Then:  VOICE_MODE=recording ./build.sh
"""
import json
import os
import subprocess
import sys

import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
VD = os.path.join(ROOT, "out", "voice")
API = "https://api.elevenlabs.io"
H = {"xi-api-key": "injected-by-proxy"}          # the real key is added by the network proxy

src = sys.argv[1]
os.makedirs(VD, exist_ok=True)
wav = os.path.join(VD, "tight.wav")
# mono 44.1k, trim leading/trailing silence (keep 0.12 s), remove rumble
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "44100",
                "-af", "highpass=f=70,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,"
                       "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.25,areverse",
                wav], check=True)

r = requests.post(f"{API}/v1/speech-to-text", headers=H,
                  data={"model_id": "scribe_v1", "timestamps_granularity": "character", "tag_audio_events": "false"},
                  files={"file": open(wav, "rb")}, timeout=300)
r.raise_for_status()
res = r.json()
json.dump(res, open(os.path.join(VD, "transcript.json"), "w"), ensure_ascii=False, indent=1)

# words the transcriber gets wrong (brand name heard as English letters)
FIX = {"E1": "إيوان", "E1،": "إيوان،", "E1.": "إيوان.", "I1": "إيوان", "Iwan": "إيوان", "IWAN": "إيوان"}
for w in res.get("words", []):
    if w.get("text") in FIX:
        w["text"] = FIX[w["text"]]
        w.pop("characters", None)
res["text"] = "".join(w["text"] for w in res.get("words", []) if w.get("type") != "audio_event")

chars, st, en = [], [], []
for w in res.get("words", []):
    if w.get("type") == "audio_event":
        continue
    cs = w.get("characters")
    if cs:
        for c in cs:
            chars.append(c["text"]); st.append(c["start"]); en.append(c["end"])
    else:                                   # spread the word's time over its letters
        t, n = w["text"], max(1, len(w["text"]))
        for i, c in enumerate(t):
            chars.append(c)
            st.append(w["start"] + (w["end"] - w["start"]) * i / n)
            en.append(w["start"] + (w["end"] - w["start"]) * (i + 1) / n)
json.dump({"alignment": {"characters": chars, "character_start_times_seconds": st, "character_end_times_seconds": en}},
          open(os.path.join(VD, "alignment-tight.json"), "w"), ensure_ascii=False)
open(os.path.join(VD, "transcript.txt"), "w").write(res.get("text", "").strip() + "\n")
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav],
                           capture_output=True, text=True).stdout)
print(f"recording: {dur:.1f}s, language: {res.get('language_code')}, {len([w for w in res.get('words', []) if w.get('type') == 'word'])} words")
print(res.get("text", ""))
