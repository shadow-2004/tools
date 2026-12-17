#!/usr/bin/env python3
"""Lip-sync data for the on-screen characters.

    python3 cast.py      -> out/cast.js   (window.CASTDATA)

Reads out/voice/speakers.json (who says which line, voice time),
out/voice/alignment-tight.json (character timings, voice time) and
out/voice/voice.wav (the voice on the final timeline). For every frame it
works out the mouth width / height of whoever is speaking:
  * the letter being pronounced picks the mouth shape (viseme)
  * the loudness of the voice at that moment sets how far it opens
Output times are voice time + voice_offset (see sync.py).
"""
import json
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
VD = os.path.join(OUT, "voice")
FPS = 30

warp = json.load(open(os.path.join(OUT, "warp.json")))
VOFF = warp.get("voice_offset", 0.30)
DUR = warp["dur"]
NF = int(round(DUR * FPS)) + 1

segs = json.load(open(os.path.join(VD, "speakers.json")))
al = json.load(open(os.path.join(VD, "alignment-tight.json")))
al = al.get("alignment", al)
chars = al["characters"]
cst = al["character_start_times_seconds"]
cen = al["character_end_times_seconds"]

# ---- loudness envelope of the voice track (already on the output timeline) ----
with wave.open(os.path.join(VD, "voice.wav")) as w:
    sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
x = x.reshape(-1, ch).mean(axis=1)
LEAD = 0.035                      # the mouth moves a hair before the sound
env = np.zeros(NF)
hw = int(sr / FPS)
for f in range(NF):
    c = int((f / FPS + LEAD) * sr)
    seg = x[max(0, c - hw): c + hw]
    env[f] = np.sqrt(np.mean(seg ** 2)) if len(seg) else 0
act = env[env > 0.004]
ref = np.percentile(act, 92) if len(act) else 1
env = np.clip(env / ref, 0, 1.25) ** 0.6

# ---- visemes: (width, max height) of the open mouth, in character units ----
SHAPES = {
    "A": (56, 48),   # ا ع ح ه — wide open
    "E": (64, 24),   # ي ِ — wide, flat
    "O": (36, 36),   # و ُ — round
    "M": (46, 0),    # م ب — lips pressed
    "F": (50, 12),   # ف — lip under teeth
    "C": (52, 29),   # other consonants
}
VIS = {}
for c in "اآأإىعحهةَaAٱ":
    VIS[c] = "A"
for c in "يِئeEiIy":
    VIS[c] = "E"
for c in "وؤُoOuUwW":
    VIS[c] = "O"
for c in "مبmMbBpP":
    VIS[c] = "M"
for c in "فfFvV":
    VIS[c] = "F"


def vis(c):
    if c.isspace() or c in ".,،؟?!…-—:;\"'«»":
        return None
    return VIS.get(c, "C")


# per frame: which character is being pronounced
fshape = [None] * NF
k = 0
order = sorted(range(len(chars)), key=lambda i: cst[i])
for i in order:
    v = vis(chars[i])
    if v is None:
        continue
    a = int(np.floor((cst[i] + VOFF) * FPS))
    b = int(np.ceil((cen[i] + VOFF) * FPS))
    for f in range(max(0, a), min(NF, max(b, a + 1))):
        # keep the most "visible" shape when two letters share a frame
        prev = fshape[f]
        if prev is None or SHAPES[v][1] > SHAPES[prev][1] or v == "M":
            fshape[f] = v

# who is speaking at each frame
who = [None] * NF
for s in segs:
    a = int((s["start"] + VOFF) * FPS)
    b = int((s["end"] + VOFF) * FPS) + 1
    for f in range(max(0, a), min(NF, b)):
        who[f] = s["speaker"]

mw = np.zeros(NF)
mh = np.zeros(NF)
for f in range(NF):
    if who[f] is None or fshape[f] is None:
        mw[f], mh[f] = 44, 0
        continue
    wv, hv = SHAPES[fshape[f]]
    e = env[f]
    if e < 0.10:
        mw[f], mh[f] = 44, 0
        continue
    mw[f] = wv
    mh[f] = hv * (0.45 + 0.55 * min(e, 1.1)) if hv else 0
# smooth (1-2-1) so shapes blend instead of snapping, but keep closures crisp
mw2, mh2 = mw.copy(), mh.copy()
for f in range(1, NF - 1):
    mw2[f] = (mw[f - 1] + 2 * mw[f] + mw[f + 1]) / 4
    mh2[f] = (mh[f - 1] + 2 * mh[f] + mh[f + 1]) / 4
    if fshape[f] == "M" and who[f]:
        mh2[f] = min(mh2[f], 2)

# ---- staging plan: who is on screen when ----
#   person id -> that person alone in the big arch (narrator lines keep the last person, listening)
#   'group'   -> all four in a row of small arches
#   'hide'    -> nobody; the graphics get the full frame (logo reveal, experts, end card)
HIDE_IF = ("من هون", "بنجمع", "بنحو", "IWAN")
GROUP_FROM, GROUP_TO = "تبدأ بالمعرفة", "والتسويق"
plan, group = [], False


def setm(t, m):
    if not plan or plan[-1][1] != m:
        plan.append([round(max(0.0, t), 3), m])


for s in segs:
    t0, txt, spk = s["start"] + VOFF, s["text"], s["speaker"]
    if GROUP_FROM in txt:
        group = True
    if spk == "narrator":
        if any(k in txt for k in HIDE_IF):
            group = False
            setm(t0 - 0.05, "hide")
        continue
    setm(t0 - 0.15, "group" if group else spk)
    if GROUP_TO in txt:
        group = False
plan[0][0] = 0.0
# after the tagline, the whole group comes back for the end card
last = segs[-1]
if last["speaker"] == "narrator":
    setm(last["end"] + VOFF + 0.1, "finale")

data = {
    "fps": FPS,
    "dur": round(DUR, 3),
    "segs": [{"who": s["speaker"], "t0": round(s["start"] + VOFF, 3), "t1": round(s["end"] + VOFF, 3),
              "q": "؟" in s["text"] or "?" in s["text"]} for s in segs],
    "mw": [int(round(v)) for v in mw2],
    "mh": [int(round(v)) for v in mh2],
    "env": [round(float(v), 2) for v in env],
    "plan": plan,
}
open(os.path.join(OUT, "cast.js"), "w").write("window.CASTDATA=" + json.dumps(data, separators=(",", ":")) + ";\n")
talk = sum(1 for v in mh2 if v > 2)
print("plan:", " ".join(f"{t}:{m}" for t, m in plan))
print(f"cast.js: {NF} frames, {len(segs)} lines, mouth open on {talk} frames ({talk / FPS:.1f}s)")
