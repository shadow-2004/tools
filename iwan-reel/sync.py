"""Locks the animation to the voiceover.

Matches every on-screen word (out/cues.json -> words, in animation time) to the same word in the
ElevenLabs alignment (out/voice/alignment.json, in voice time) and writes a monotonic piecewise-linear
time warp: out/warp.json (+ out/warp.js for the browser preview). render.cjs and audio.py read it, so
each word pops in just as it is spoken, and the music/SFX move with the picture.
Also writes out/voice/voice.wav (48 kHz stereo, placed on the final timeline).
"""
import json
import os
import re
import subprocess
from difflib import SequenceMatcher

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
VOFF = 0.30   # voice starts this long after frame 0 (the hook text is already on screen)
LEAD = 0.10   # words appear this much before they are spoken
HOLD = 1.9    # end card stays this long after the last spoken word ends

cues = json.load(open(os.path.join(OUT, "cues.json")))
_tight = os.path.exists(os.path.join(OUT, "voice", "alignment-tight.json"))
al = json.load(open(os.path.join(OUT, "voice", "alignment-tight.json" if _tight else "alignment.json")))["alignment"]
SRC = os.path.join(OUT, "voice", "tight.wav" if _tight else "narration.mp3")


def norm(w):
    w = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", w)          # harakat, tatweel
    w = re.sub(r"[.\u060C,\u061F?!\u2026:\u061B\"'«»]", "", w)  # punctuation
    w = re.sub("[أإآ]", "ا", w).replace("ى", "ي").replace("ة", "ه").lower()
    if w == "iwan":
        w = "ايوان"
    if w.startswith("لل"):
        w = "ال" + w[2:]
    if w.startswith("و") and len(w) > 3:
        w = w[1:]
    return w


# spoken words with times
vw, cur, st, en = [], "", 0.0, 0.0
for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
    if ch.isspace():
        if cur:
            vw.append((cur, st, en))
        cur = ""
        continue
    if not cur:
        st = s
    cur += ch
    en = e
if cur:
    vw.append((cur, st, en))
vw = [(w, s, e) for w, s, e in vw if norm(w)]

# on-screen words (multi-word labels expand; only their first word may anchor)
dw = []
for w in cues["words"]:
    for k, p in enumerate(w["text"].split()):
        if norm(p):
            dw.append((p, w["t"], k == 0))

A, B = [norm(x[0]) for x in dw], [norm(x[0]) for x in vw]
sm = SequenceMatcher(None, A, B, autojunk=False)
pairs = []
for blk in sm.get_matching_blocks():
    for k in range(blk.size):
        pairs.append((blk.a + k, blk.b + k))
matched = len(pairs)

anchors = [(0.0, 0.0)]
for ia, ib in pairs:
    p, td, ok = dw[ia]
    if not ok or td <= 0.05:
        continue
    tv = VOFF + vw[ib][1] - LEAD
    t0, v0 = anchors[-1]
    if td <= t0 + 0.04 or tv <= v0 + 0.04:
        continue
    slope = (tv - v0) / (td - t0)
    if not 0.33 <= slope <= 3.2:
        continue
    anchors.append((td, tv))

last_end = VOFF + vw[-1][2]
t_last, v_last = anchors[-1]
d_end = cues["dur"]
v_end = max(last_end + HOLD, v_last + (d_end - t_last))
anchors.append((d_end, v_end))

slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(anchors, anchors[1:])]
json.dump({"anchors": anchors, "dur": v_end, "voice_offset": VOFF}, open(os.path.join(OUT, "warp.json"), "w"))
open(os.path.join(OUT, "warp.js"), "w").write("window.WARP=" + json.dumps({"anchors": anchors, "dur": v_end}) + ";\n")

subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC,
                "-af", f"adelay={int(VOFF * 1000)}:all=1,apad", "-t", f"{v_end:.3f}", "-ar", "48000", "-ac", "2",
                os.path.join(OUT, "voice", "voice.wav")], check=True)

print(f"on-screen words: {len(dw)}  spoken words: {len(vw)}  matched: {matched}  anchors: {len(anchors)}")
print(f"voice ends {last_end:.2f}s  ->  video length {v_end:.2f}s")
print(f"local speed range: {min(slopes):.2f}x .. {max(slopes):.2f}x (1 = unchanged)")
unmatched = [dw[i][0] for i in range(len(dw)) if i not in {a for a, _ in pairs}]
if unmatched:
    print("not matched (follow neighbours):", " ".join(unmatched))
