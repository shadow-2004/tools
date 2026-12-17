"""Multi-voice version of the voiceover: several people talk instead of one narrator.

    python3 dialogue.py        -> out/voice/tight.wav + out/voice/alignment-tight.json + out/voice/speakers.json

Each line is generated separately with ElevenLabs v3 (with character timestamps) and cached in
out/voice/lines/, so re-running only pays for lines whose text or voice changed. Lines are then
cleaned (long pauses shortened, edges trimmed, loudness matched) and assembled with conversational
gaps. sync.py / audio.py / render.cjs then work exactly as for the single narrator.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import wave
from difflib import SequenceMatcher

import numpy as np
import pyloudnorm as pyln
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
VD = os.path.join(HERE, "out", "voice")
LD = os.path.join(VD, "lines")
os.makedirs(LD, exist_ok=True)
API = "https://api.elevenlabs.io"
H = {"xi-api-key": "injected-by-proxy"}  # the network proxy replaces this with the real key
SR = 44100
TEMPO = 1.04

# ElevenLabs default voices (usable via API on the free plan) that kept the Levantine dialect in tests.
CAST = {
    "narrator": ("Charlie", "IKne3meq5aSn9XLyUdCD"),
    "omar": ("Liam", "TX3LPaxmHKxFdv7VOQHJ"),
    "karim": ("Chris", "iP95p4xoKVk53GoZ742B"),
    "sara": ("Jessica", "cgSgspJ2msm6clMCkdW9"),
    "lina": ("Sarah", "EXAVITQu4vr4xnSDxMaL"),
}

# (speaker, line, gap after in seconds). Wording is the original script, split between people.
LINES = [
    ("omar", "إيوان مش مكان بتروح عليه عشان تتعلّم...", 0.18),
    ("sara", "على الأقل... مش بالمعنى اللي بتفكّر فيه.", 0.40),
    ("narrator", "إيوان بدأت من سؤال بسيط...", 0.30),
    ("karim", "ليش في ناس معها شهادات، وبتعرف معلومات كتير،", 0.10),
    ("lina", "بس لما تيجي تواجه سوق العمل، بتكتشف إنها لسّه مش جاهزة؟", 0.38),
    ("omar", "وليش التعليم صار أحيانًا عبارة عن ساعات فيديو، امتحان، وشهادة...", 0.12),
    ("sara", "بدل ما يكون تجربة بتغيّر من قدراتك؟", 0.55),
    ("narrator", "من هون إجِت إيوان.", 1.05),
    ("karim", "مش عشان نضيف دورة جديدة لقائمة دوراتك،", 0.10),
    ("narrator", "لكن عشان نبني تجربة تعليمية مختلفة...", 0.30),
    ("lina", "تبدأ بالمعرفة،", 0.10),
    ("omar", "وتمرّ بالتجربة،", 0.10),
    ("sara", "وتنتهي بقدرتك على الإنجاز.", 0.45),
    ("karim", "من التكنولوجيا", 0.05),
    ("lina", "والأمن السيبراني،", 0.05),
    ("omar", "للأعمال", 0.05),
    ("sara", "والإدارة", 0.05),
    ("karim", "والتسويق...", 0.30),
    ("narrator", "بنجمع أهل المعرفة والخبرة،", 0.45),
    ("narrator", "وبنحوّل خبراتهم لمسارات تعليمية إلها معنى.", 0.55),
    ("lina", "إيوان مش بس شو بتتعلّم...", 0.15),
    ("omar", "إيوان شو بتقدر تعمل باللي تعلّمته.", 0.60),
    ("narrator", "IWAN. Gather. Practise. Advance.", 0.0),
]


def _norm(s):
    s = re.sub(r"[\u064B-\u0652\u0670\u0640.\u060C,\u061F?!\u2026:\u202b\u202c]", "", s)
    s = re.sub("[أإآ]", "ا", s).replace("ى", "ي").replace("ة", "ه").lower()
    return " ".join(s.split())


def heard_ok(mp3, text):
    """Speech-to-text check: v3 sometimes turns a dialect line into formal Arabic."""
    r = requests.post(f"{API}/v1/speech-to-text", headers=H, data={"model_id": "scribe_v1"},
                      files={"file": open(mp3, "rb")}, timeout=120)
    if r.status_code >= 400:
        return True, "(stt unavailable)"
    heard = r.json().get("text", "")
    return SequenceMatcher(None, _norm(text), _norm(heard)).ratio() >= 0.85, heard


def _request(vid, text, model):
    body = {"text": text, "model_id": model,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "use_speaker_boost": True}}
    if model == "eleven_v3":
        body["language_code"] = "ar"
    else:
        body["voice_settings"].update({"stability": 0.45, "style": 0.3, "speed": 1.08})
    r = requests.post(f"{API}/v1/text-to-speech/{vid}/with-timestamps", params={"output_format": "mp3_44100_128"},
                      headers=H, json=body, timeout=300)
    if r.status_code >= 400:
        raise SystemExit(f"HTTP {r.status_code} {r.text[:300]}")
    return r.json()


def gen(speaker, text):
    name, vid = CAST[speaker]
    base = hashlib.sha1(f"v3|{vid}|{text}".encode()).hexdigest()[:12]
    ok_file = os.path.join(LD, f"{base}.ok")
    if os.path.exists(ok_file):
        key = open(ok_file).read().strip()
    else:
        key = None
        attempts = [(base, "eleven_v3"), (base + "-2", "eleven_v3"), (base + "-3", "eleven_v3"), (base + "-v2", "eleven_multilingual_v2")]
        for kk, model in attempts:
            mp3, js = os.path.join(LD, f"{kk}.mp3"), os.path.join(LD, f"{kk}.json")
            if not os.path.exists(js):
                d = _request(vid, text, model)
                open(mp3, "wb").write(base64.b64decode(d["audio_base64"]))
                json.dump(d["alignment"], open(js, "w"), ensure_ascii=False)
            ok, heard = heard_ok(mp3, text)
            print(f"  {'ok ' if ok else 'BAD'} {name:8} [{model}] {heard}")
            if ok:
                key = kk
                break
        key = key or base
        open(ok_file, "w").write(key)
    mp3, js = os.path.join(LD, f"{key}.mp3"), os.path.join(LD, f"{key}.json")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64), json.load(open(js))


def clean(x, al):
    """Trim edges, shorten inner pauses; return audio and a time-remap function."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    db = 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    loud = np.where(db > -40)[0]
    a = max(0, (loud[0] - 3) * hop)
    b = min(len(x), (loud[-1] + 6) * hop)
    cuts = [(0, a)]
    i = loud[0]
    while i < loud[-1]:
        if db[i] >= -40:
            i += 1
            continue
        j = i
        while j < loud[-1] and db[j] < -40:
            j += 1
        dur = (j - i) * 0.01
        if dur >= 0.25:
            keep = 0.26 if dur >= 0.5 else 0.15
            cuts.append((int((i * 0.01 + keep / 2) * SR), int((j * 0.01 - keep / 2) * SR)))
        i = j
    cuts.append((b, len(x)))
    xf = int(0.006 * SR)
    parts, pos = [], 0
    for c0, c1 in cuts:
        seg = x[pos:c0].copy()
        if len(seg) > 2 * xf:
            seg[:xf] *= np.linspace(0, 1, xf)
            seg[-xf:] *= np.linspace(1, 0, xf)
        parts.append(seg)
        pos = c1
    y = np.concatenate(parts)

    def remap(t):
        s, shift = t * SR, 0.0
        for c0, c1 in cuts:
            if s >= c1:
                shift += c1 - c0
            elif s > c0:
                shift += s - c0
        return max(0.0, (s - shift) / SR)

    return y, remap


meter = pyln.Meter(SR)
out, chars, starts, ends, segs = [], [], [], [], []
t = 0.0
for k, (spk, text, gap) in enumerate(LINES):
    x, al = gen(spk, text)
    y, remap = clean(x, al)
    if len(y) > SR * 0.4:
        y *= 10 ** ((-20 - meter.integrated_loudness(y)) / 20)     # match loudness between speakers
    else:
        y *= 10 ** ((-20 - 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9) - 3) / 20)
    if k:
        chars.append("\n")
        starts.append(t - 0.01)
        ends.append(t - 0.01)
    for c, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        chars.append(c)
        starts.append(t + remap(s))
        ends.append(t + remap(e))
    segs.append({"speaker": spk, "voice": CAST[spk][0], "text": text, "start": t, "end": t + len(y) / SR})
    out.append(y)
    t += len(y) / SR
    out.append(np.zeros(int(gap * SR)))
    t += gap

z = np.concatenate(out)
z = z / max(1e-9, np.max(np.abs(z))) * 0.9
tmp = os.path.join(VD, "dialogue-raw.wav")
with wave.open(tmp, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((z * 32767).astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", f"atempo={TEMPO}", os.path.join(VD, "tight.wav")],
               check=True)
os.remove(tmp)
starts = [s / TEMPO for s in starts]
ends = [e / TEMPO for e in ends]
for s in segs:
    s["start"] /= TEMPO
    s["end"] /= TEMPO
json.dump({"model": "eleven_v3", "mode": "dialogue", "text": "".join(chars),
           "alignment": {"characters": chars, "character_start_times_seconds": starts, "character_end_times_seconds": ends}},
          open(os.path.join(VD, "alignment-tight.json"), "w"), ensure_ascii=False)
json.dump(segs, open(os.path.join(VD, "speakers.json"), "w"), ensure_ascii=False, indent=1)
print(f"dialogue: {len(LINES)} lines, {len(z) / SR / TEMPO:.2f}s")
