"""Tightens the ElevenLabs narration for a reel: shortens long pauses and nudges the tempo,
remapping the character timestamps so the word sync stays exact.

    python3 tighten.py [tempo]     # default tempo 1.05
in : out/voice/narration.mp3 + out/voice/alignment.json
out: out/voice/tight.wav       + out/voice/alignment-tight.json
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
VD = os.path.join(HERE, "out", "voice")
SR = 44100
TEMPO = float(sys.argv[1]) if len(sys.argv) > 1 else 1.05
SIL_DB, MIN_SIL = -38.0, 0.25          # what counts as a pause
SHORT, LONG = 0.17, 0.30               # pause length kept (phrase / sentence)
XF = int(0.008 * SR)                   # crossfade at each cut

raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(VD, "narration.mp3"), "-f", "f32le", "-ac", "1",
                      "-ar", str(SR), "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32).astype(np.float64)
hop = int(0.01 * SR)
n = len(x) // hop
db = 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
silent = db < SIL_DB

cuts = []  # (start_sample, end_sample) removed
i = 0
while i < n:
    if not silent[i]:
        i += 1
        continue
    j = i
    while j < n and silent[j]:
        j += 1
    dur = (j - i) * 0.01
    if i == 0:
        keep = 0.05
        cuts.append((0, int((dur - keep) * SR)))
    elif j >= n:
        keep = 0.35
        cuts.append((int((i * 0.01 + keep) * SR), len(x)))
    elif dur >= MIN_SIL:
        keep = LONG if dur >= 0.5 else SHORT
        a = int((i * 0.01 + keep / 2) * SR)
        b = int((j * 0.01 - keep / 2) * SR)
        if b - a > 2 * XF:
            cuts.append((a, b))
    i = j

out, pos = [], 0
for a, b in cuts:
    seg = x[pos:a].copy()
    if out and len(seg) > XF:
        seg[:XF] *= np.linspace(0, 1, XF)
    if len(seg) > XF and b < len(x):
        seg[-XF:] *= np.linspace(1, 0, XF)
    out.append(seg)
    pos = b
out.append(x[pos:])
y = np.concatenate(out)

removed = np.array([(a, b - a) for a, b in cuts], dtype=float)


def remap(t):
    s = t * SR
    shift = 0.0
    for a, L in removed:
        if s >= a + L:
            shift += L
        elif s > a:
            shift += s - a
    return (s - shift) / SR / TEMPO


tmp = os.path.join(VD, "tight-raw.wav")
with wave.open(tmp, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", f"atempo={TEMPO}", os.path.join(VD, "tight.wav")],
               check=True)
os.remove(tmp)

d = json.load(open(os.path.join(VD, "alignment.json")))
al = d["alignment"]
al["character_start_times_seconds"] = [remap(t) for t in al["character_start_times_seconds"]]
al["character_end_times_seconds"] = [remap(t) for t in al["character_end_times_seconds"]]
d["tightened"] = {"tempo": TEMPO, "pauses_cut": len(cuts)}
json.dump(d, open(os.path.join(VD, "alignment-tight.json"), "w"), ensure_ascii=False)
print(f"{len(x) / SR:.2f}s -> {len(y) / SR / TEMPO:.2f}s  ({len(cuts)} pauses shortened, tempo x{TEMPO})")

# ---- dramatic beats: extra silence after key lines (logo reveal, scene changes)
BEATS = [("قدراتك؟", 0.35), ("إجِت إيوان.", 0.85), ("والخبرة،", 0.40), ("إلها معنى.", 0.30), ("باللي تعلّمته.", 0.45)]
with wave.open(os.path.join(VD, "tight.wav")) as w:
    sr2 = w.getframerate()
    z = np.frombuffer(w.readframes(w.getnframes()), "<i2").copy()
chars = al["characters"]
text = "".join(chars)
starts, ends = al["character_start_times_seconds"], al["character_end_times_seconds"]
for phrase, extra in sorted(BEATS, key=lambda b: -text.index(b[0])):  # from the end, so earlier times stay valid
    k = text.index(phrase) + len(phrase) - 1
    t = ends[k] + 0.06
    i = int(t * sr2)
    z = np.concatenate([z[:i], np.zeros(int(extra * sr2), "<i2"), z[i:]])
    for j in range(k + 1, len(chars)):
        starts[j] += extra
        ends[j] += extra
with wave.open(os.path.join(VD, "tight.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr2)
    w.writeframes(z.tobytes())
json.dump(d, open(os.path.join(VD, "alignment-tight.json"), "w"), ensure_ascii=False)
print(f"added {sum(b[1] for b in BEATS):.2f}s of dramatic pauses -> {len(z) / sr2:.2f}s")
