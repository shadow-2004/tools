"""Synthesises the music bed + sound design for the IWAN reel, synced to out/cues.json.

    python3 audio.py            -> out/iwan-music-sfx.wav  (48 kHz stereo, peak-normalised)

Everything is generated from scratch (no samples), so there are no licensing issues.
Structure: tense drone + ticking clock (the problem) -> riser -> drop on the logo
(uplifting C-G-Am-F progression) -> breakdown -> final logo stinger.
"""
import json
import os

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
cfg = json.load(open(os.path.join(OUT, "cues.json")))
# Optional time warp from sync.py (voiceover-driven timing). Without it, animation time = output time.
WARP_PATH = os.path.join(OUT, "warp.json")
if os.path.exists(WARP_PATH):
    _w = json.load(open(WARP_PATH))
    _td, _tv = np.array(_w["anchors"]).T
    DUR = _w["dur"]
else:
    _td, _tv = np.array([0.0, cfg["dur"]]), np.array([0.0, cfg["dur"]])
    DUR = cfg["dur"]


def W(t):
    """Animation time -> output time."""
    return float(np.interp(t, _td, _tv, right=_tv[-1] + (t - _td[-1])))


N = int(DUR * SR)
rng = np.random.default_rng(2026)

music = np.zeros((2, N))
sfx = np.zeros((2, N))
send = np.zeros((2, N))  # reverb send


# ---------------------------------------------------------------- helpers
def ts(d):
    return np.arange(int(d * SR)) / SR


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def place(bus, t0, sig, gain=1.0, pan=0.0, rev=0.0):
    """Mix a mono or stereo signal into a bus at time t0 with constant-power pan."""
    i0 = int(round(t0 * SR))
    if sig.ndim == 1:
        a = (pan + 1) * np.pi / 4
        sig = np.vstack([sig * np.cos(a), sig * np.sin(a)])
    if i0 < 0:
        sig = sig[:, -i0:]
        i0 = 0
    n = min(sig.shape[1], N - i0)
    if n <= 0:
        return
    bus[:, i0:i0 + n] += sig[:, :n] * gain
    if rev:
        send[:, i0:i0 + n] += sig[:, :n] * gain * rev


def sos(kind, fc, order=2):
    return butter(order, fc, btype=kind, fs=SR, output="sos")


def filt(x, kind, fc, order=2):
    return sosfilt(sos(kind, fc, order), x)


def rbj(kind, fc, q):
    fc = min(max(fc, 20), SR * 0.45)
    w = 2 * np.pi * fc / SR
    al, c = np.sin(w) / (2 * q), np.cos(w)
    if kind == "low":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == "high":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    else:  # band
        b = [al, 0, -al]
    a = [1 + al, -2 * c, 1 - al]
    return np.array(b) / a[0], np.array(a) / a[0]


def sweep(x, f0, f1, kind="band", q=1.2, curve="exp", block=128):
    """Time-varying biquad: cutoff glides f0 -> f1 across the signal."""
    y = np.zeros_like(x)
    zi = np.zeros(2)
    n = len(x)
    for i in range(0, n, block):
        p = i / max(n - 1, 1)
        fc = f0 * (f1 / f0) ** p if curve == "exp" else f0 + (f1 - f0) * p
        b, a = rbj(kind, fc, q)
        y[i:i + block], zi = lfilter(b, a, x[i:i + block], zi=zi)
    return y


def noise(d):
    return rng.standard_normal(int(d * SR))


def env_exp(d, tau, attack=0.002):
    t = ts(d)
    e = np.exp(-t / tau)
    if attack > 0:
        e *= np.minimum(1, t / attack)
    return e


def saw(f, t, phase=0.0):
    return 2 * ((f * t + phase) % 1.0) - 1


def fade(sig, fin=0.005, fout=0.02):
    n = len(sig)
    a, b = min(int(fin * SR), n // 2), min(int(fout * SR), n // 2)
    if a:
        sig[:a] *= np.linspace(0, 1, a)
    if b:
        sig[-b:] *= np.linspace(1, 0, b)
    return sig


# ---------------------------------------------------------------- instruments
def kick(gain=1.0, f0=130, f1=44, decay=0.38):
    t = ts(decay * 2.2)
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / decay)
    click = filt(noise(0.006), "high", 2500) * 0.35
    s[: len(click)] += click
    return np.tanh(s * 1.6) * gain


def sub_boom(d=2.4, f0=70, f1=28):
    t = ts(d)
    f = f1 + (f0 - f1) * np.exp(-t / 0.25)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.9)
    return np.tanh(s * 1.3)


def crash(d=2.2):
    n = filt(noise(d), "high", 3500) * env_exp(d, 0.55, 0.001)
    return n


def snap(d=0.25, fc=1800):
    return filt(noise(d), "band", [fc * 0.6, fc * 1.8]) * env_exp(d, 0.05, 0.0005)


def pad_voice(notes, d, cutoff, gain, detune=0.11, attack=0.6, release=0.8, cutoff_end=None):
    t = ts(d)
    s = np.zeros(len(t))
    for m in notes:
        f = midi(m)
        for k, dt in enumerate((-detune, 0, detune)):
            s += saw(f * 2 ** (dt / 12), t, phase=rng.random()) * (0.7 if dt else 1.0)
    s /= len(notes) * 2.4
    if cutoff_end:
        s = sweep(s, cutoff, cutoff_end, "low", q=0.8)
    else:
        s = filt(s, "low", cutoff, 2)
    e = np.minimum(1, t / attack) * np.minimum(1, (d - t) / release).clip(0)
    return s * e * gain


def pluck(m, d=0.9, gain=1.0, bright=1.0):
    t = ts(d)
    f = midi(m)
    s = (np.sin(2 * np.pi * f * t) + 0.35 * bright * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.08)
         + 0.12 * bright * np.sin(6 * np.pi * f * t) * np.exp(-t / 0.05))
    return fade(s * env_exp(d, 0.22, 0.003) * gain)


def bell(m, d=2.5, gain=1.0):
    t = ts(d)
    f = midi(m)
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (tau))
            for r, a, tau in ((1, 1, 0.9), (2.01, 0.4, 0.5), (3.0, 0.2, 0.3), (4.2, 0.12, 0.2)))
    return fade(s * np.minimum(1, t / 0.004) * gain, 0.002, 0.1)


def bass_note(m, d, gain=1.0):
    t = ts(d)
    f = midi(m)
    s = np.sin(2 * np.pi * f * t) + 0.25 * saw(f, t)
    s = filt(s, "low", 420)
    return fade(np.tanh(s * 1.5) * gain, 0.004, 0.03)


def hat(gain=1.0, d=0.06):
    return filt(noise(d), "high", 8000) * env_exp(d, 0.018, 0.0005) * gain


# ---------------------------------------------------------------- sound effects
def whoosh(d=0.6, f0=250, f1=5000, gain=1.0):
    x = noise(d)
    y = sweep(x, f0, f1, "band", q=1.4)
    t = ts(d)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.6
    y = y * e
    pan = np.linspace(-0.7, 0.7, len(y))
    a = (pan + 1) * np.pi / 4
    return np.vstack([y * np.cos(a), y * np.sin(a)]) * gain


def riser(d, gain=1.0):
    t = ts(d)
    p = t / d
    nz = sweep(noise(d), 300, 9000, "band", q=0.9) * p ** 2.2
    f = 180 * (4.5 ** p)  # rising tone
    tone = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)) * p ** 2.5
    s = nz * 0.9 + tone * 0.18
    s[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    return s * gain


def glitch(d=0.42):
    out = np.zeros(int(d * SR))
    t0 = 0
    while t0 < d - 0.02:
        L = rng.uniform(0.015, 0.05)
        seg_t = ts(L)
        f = rng.choice([180, 320, 640, 1280, 2400, 90])
        sq = np.sign(np.sin(2 * np.pi * f * seg_t)) * 0.5 + rng.standard_normal(len(seg_t)) * 0.25
        sq = np.round(sq * 6) / 6  # crush
        i = int(t0 * SR)
        out[i:i + len(sq)] += sq[: len(out) - i] * rng.uniform(0.4, 1.0)
        t0 += L + rng.uniform(0, 0.025)
    return filt(out, "low", 7000) * env_exp(d, 0.3, 0.001)


def paper(d=0.12):
    return filt(noise(d), "band", [900, 4200]) * env_exp(d, 0.03, 0.002)


def scratch(d=0.3):
    t = ts(d)
    am = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 34 * t + 3 * np.sin(2 * np.pi * 7 * t)))
    return filt(noise(d), "band", [2200, 6000]) * am * np.sin(np.pi * t / d) ** 0.6


def sparkle(d=1.2, n=26, seed=1):
    r = np.random.default_rng(seed)
    out = np.zeros((2, int(d * SR) + SR))
    for _ in range(n):
        m = r.choice([84, 86, 88, 91, 93, 96])
        s = bell(m, 0.6, r.uniform(0.15, 0.4))
        tt = r.uniform(0, d) ** 1.3 / d ** 0.3
        i = int(tt * SR)
        p = r.uniform(-0.8, 0.8)
        a = (p + 1) * np.pi / 4
        out[0, i:i + len(s)] += s * np.cos(a)
        out[1, i:i + len(s)] += s * np.sin(a)
    return out


# ---------------------------------------------------------------- MUSIC
BEAT = 0.6
DROP = W(17.97)
BAR = BEAT * 4

# A) tension 0 -> DROP
A_END = W(14.9)
place(music, 0, pad_voice([45, 52, 57, 59, 60], A_END, 700, 0.42, attack=0.05, release=0.5), rev=0.35)
t = ts(A_END)
drone = (np.sin(2 * np.pi * 55 * t) * 0.5 + filt(saw(110, t), "low", 300) * 0.35) * np.minimum(1, t / 0.02) * np.minimum(1, (A_END - t) / 0.4).clip(0)
place(music, 0, drone, 0.55)
# warm swell when "تجربة" hits, then lift through the riser
place(music, W(14.58), pad_voice([41, 48, 53, 57, 64], W(16.18) - W(14.58), 1400, 0.42, attack=0.02, release=0.5), rev=0.5)
place(music, W(16.05), pad_voice([43, 50, 55, 60, 62], DROP - W(16.05) + 0.03, 900, 0.40, attack=0.6, release=0.05, cutoff_end=3200), rev=0.4)
# heartbeat pulse while the question is asked (4.05 -> 9.5)
k = W(4.05)
while k < W(9.5):
    place(music, k, kick(0.36, f0=90, f1=40, decay=0.25))
    place(music, k + 0.2, kick(0.20, f0=80, f1=40, decay=0.2))
    k += 1.2
# clock ticking through "ساعات فيديو، امتحان، شهادة" (10.05 -> 14.4)
k, i = W(10.1), 0
while k < W(14.4):
    s = filt(noise(0.02), "band", [2500, 6500]) * env_exp(0.02, 0.004, 0.0003)
    s += bell(96 if i % 2 == 0 else 91, 0.05, 0.25)[: len(s)]
    place(music, k, s, 0.55, pan=-0.25 if i % 2 else 0.25)
    k += 0.3
    i += 1

# B) uplifting section DROP -> 36.98
PROG = [("C", [48, 52, 55, 60, 64], 36, [72, 76, 79, 84]),
        ("G", [47, 50, 55, 59, 62], 43, [71, 74, 79, 83]),
        ("Am", [45, 52, 57, 60, 64], 45, [69, 72, 76, 81]),
        ("F", [45, 48, 53, 57, 60], 41, [69, 72, 77, 81])]
ARP = [0, 1, 2, 3, 2, 1, 2, 3]
END_B = W(36.98)
kicks = []
bar = 0
tb = DROP
while tb < END_B - 0.05:
    name, chord, root, arp = PROG[bar % 4]
    dlen = min(BAR, END_B - tb) + (0.9 if tb + BAR >= END_B else 0.15)
    cut0, cut1 = (900, 2600) if bar < 2 else (2600, 2600)
    place(music, tb, pad_voice(chord, dlen, cut0, 0.36, attack=0.03 if bar == 0 else 0.25, release=0.6, cutoff_end=cut1), rev=0.45)
    for j in range(8):
        tn = tb + j * BEAT / 2
        if tn >= END_B:
            break
        m = arp[ARP[j]] + (12 if (bar >= 4 and j in (3, 7)) else 0)
        g = 0.20 if bar < 2 else 0.26
        place(music, tn, pluck(m, 0.8, g, bright=1.0 if bar >= 2 else 0.6), pan=0.35 if j % 2 else -0.35, rev=0.6)
        if bar >= 1:
            place(music, tn, bass_note(root, BEAT / 2 * 0.92, 0.30))
    for j in range(4):
        tk = tb + j * BEAT
        if tk >= END_B:
            break
        if bar >= 1:
            kicks.append(tk)
            place(music, tk, kick(0.62))
        if bar >= 3 and j in (1, 3):
            place(music, tk, snap(0.25, 1500), 0.35, rev=0.35)
        if bar >= 4:
            place(music, tk + BEAT / 2, hat(0.22), pan=0.2)
            place(music, tk, hat(0.10, 0.04), pan=-0.2)
    tb += BAR
    bar += 1

# C) breakdown 36.98 -> 41.52 (pads + soft arp, no drums)
C1, C2, C3, FIN = W(36.98), W(38.95), W(40.25), W(41.52)
place(music, C1, pad_voice([45, 52, 57, 60, 64], C2 - C1 + 0.05, 1500, 0.34, attack=0.1, release=0.4), rev=0.5)
place(music, C2, pad_voice([41, 48, 53, 57, 60], C3 - C2 + 0.05, 1500, 0.34, attack=0.2, release=0.3), rev=0.5)
place(music, C3, pad_voice([43, 50, 55, 59, 62], FIN - C3 + 0.02, 1200, 0.32, attack=0.3, release=0.02, cutoff_end=4000), rev=0.4)
for j in range(40):
    tn = C1 + j * 0.3
    if tn > FIN - 0.22:
        break
    arp = [69, 72, 76, 81] if tn < C2 else ([69, 72, 77, 81] if tn < C3 else [71, 74, 79, 83])
    place(music, tn, pluck(arp[ARP[j % 8]], 0.7, 0.14, 0.5), pan=0.4 if j % 2 else -0.4, rev=0.7)

# D) final stinger 41.52 -> end
place(music, FIN, pad_voice([36, 48, 55, 60, 62, 64, 67], DUR - FIN, 2600, 0.42, attack=0.01, release=1.4), rev=0.6)
for m, dt in ((72, 0), (76, 0.02), (79, 0.04), (84, 0.06), (88, 0.08)):
    place(music, FIN + dt, bell(m, DUR - FIN, 0.12), pan=(m - 80) / 12, rev=0.8)
place(music, FIN, bass_note(36, 2.2, 0.35))

# sidechain duck pad/bass under kicks
duck = np.ones(N)
tt = np.arange(N) / SR
for tk in kicks:
    i0 = int(tk * SR)
    seg = tt[i0:i0 + int(0.4 * SR)] - tk
    duck[i0:i0 + len(seg)] = np.minimum(duck[i0:i0 + len(seg)], 1 - 0.45 * np.exp(-seg / 0.09))
music *= duck

# ---------------------------------------------------------------- SFX from cues
TAG_NOTES = [76, 79, 84]
tag_i = 0
for c in cfg["cues"]:
    t0, ty = W(c["t"]), c["type"]
    if ty == "boom":
        place(sfx, t0, sub_boom(2.0), 0.9)
        place(sfx, t0, snap(0.3, 900), 0.5, rev=0.4)
    elif ty == "impact":
        place(sfx, t0, sub_boom(2.4), 1.0)
        place(sfx, t0, kick(0.9, 150, 40, 0.5))
        place(sfx, t0, crash(2.2), 0.22, rev=0.5)
        place(sfx, t0, snap(0.35, 1200), 0.45, rev=0.6)
    elif ty == "hit":
        place(sfx, t0, kick(0.55, 120, 45, 0.3))
        place(sfx, t0, snap(0.2, 1600), 0.3, rev=0.4)
    elif ty == "whoosh":
        place(sfx, t0 - 0.28, whoosh(0.62, 220, 5200), 0.45, rev=0.2)
    elif ty == "swish":
        place(sfx, t0 - 0.12, whoosh(0.3, 800, 7000), 0.22)
    elif ty == "riser":
        d = W(c["end"]) - t0
        place(sfx, t0, riser(d), 0.32, rev=0.3)
    elif ty == "pop":
        tb_ = ts(0.09)
        f = 520 + 900 * (tb_ / 0.09)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(0.09, 0.03, 0.001)
        place(sfx, t0, s, 0.22, pan=rng.uniform(-0.4, 0.4), rev=0.2)
    elif ty == "tick":
        s = filt(noise(0.03), "band", [3000, 7000]) * env_exp(0.03, 0.005, 0.0003)
        place(sfx, t0, s, 0.35)
        place(sfx, t0, bell(93, 0.2, 0.18))
    elif ty == "thud":
        place(sfx, t0, kick(0.5, 110, 50, 0.12))
        place(sfx, t0, paper(0.12), 0.35, pan=rng.uniform(-0.3, 0.3))
    elif ty == "fall":
        place(sfx, t0, whoosh(0.5, 3000, 300), 0.3)
        for j in range(5):
            place(sfx, t0 + 0.06 + j * 0.07 + rng.uniform(0, 0.03), paper(0.1), 0.25, pan=rng.uniform(-0.6, 0.6))
    elif ty == "glitch":
        place(sfx, t0, glitch(0.42), 0.32)
        place(sfx, t0, kick(0.5, 100, 35, 0.4))
    elif ty == "scratch":
        place(sfx, t0, scratch(0.28), 0.22)
    elif ty == "shimmer":
        place(sfx, t0, sparkle(0.9, 18, seed=int(t0 * 10)), 0.55, rev=0.6)
    elif ty == "gather":
        x = sweep(noise(1.3), 6000, 400, "band", q=1.0)
        x *= np.linspace(0, 1, len(x)) ** 2
        place(sfx, t0, x, 0.18, rev=0.3)
        place(sfx, t0, sparkle(1.2, 24, seed=5), 0.4, rev=0.5)
    elif ty == "flow":
        place(sfx, t0, whoosh(1.2, 300, 6000), 0.22, rev=0.4)
        place(sfx, t0 + 0.3, sparkle(1.4, 18, seed=9), 0.35, rev=0.6)
    elif ty == "tag":
        m = TAG_NOTES[min(tag_i, 2)]
        tag_i += 1
        place(sfx, t0, bell(m, 1.6, 0.35), rev=0.6)
        place(sfx, t0, kick(0.25, 90, 45, 0.2))

# ---------------------------------------------------------------- reverb + master
def make_ir(rt60=2.3, d=3.0, pre=0.025):
    n = int(d * SR)
    t = np.arange(n) / SR
    env = np.exp(-6.91 * t / rt60)
    ir = []
    for _ in range(2):
        x = rng.standard_normal(n) * env
        x = filt(x, "low", 6500)
        x = filt(x, "high", 180)
        ir.append(np.concatenate([np.zeros(int(pre * SR)), x]))
    ir = np.array(ir)
    return ir / np.sqrt((ir ** 2).sum(axis=1, keepdims=True))


ir = make_ir()
wet = np.vstack([fftconvolve(send[0], ir[0])[:N], fftconvolve(send[1], ir[1])[:N]])
bed = music * 0.9 + sfx * 1.0 + wet * 0.55
bed = np.vstack([filt(bed[0], "high", 28), filt(bed[1], "high", 28)])

import wave

import pyloudnorm as pyln

meter = pyln.Meter(SR)


def master(x, lufs=-14.0, ceiling=0.74):
    """Loudness-normalise, then soft-limit peaks under the ceiling (~ -2.6 dBFS, so AAC stays under -1 dBTP)."""
    g = 10 ** ((lufs - meter.integrated_loudness(x.T)) / 20)
    x = x * g
    knee = 0.5
    k = np.abs(x) > knee
    x[k] = np.sign(x[k]) * (knee + (ceiling - knee) * np.tanh((np.abs(x[k]) - knee) / (ceiling - knee)))
    tail = int(0.6 * SR)
    x[:, -tail:] *= np.linspace(1, 0, tail) ** 1.5
    return x


def write(name, x):
    pcm = (np.clip(x, -1, 1).T * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote out/{name}  {x.shape[1] / SR:.2f}s  {meter.integrated_loudness(x.T):.1f} LUFS")


write("iwan-music-sfx.wav", master(bed.copy()))

VOICE = os.path.join(OUT, "voice", "voice.wav")
if os.path.exists(VOICE):
    with wave.open(VOICE) as w:
        v = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, 2).T / 32768
    v = v.mean(axis=0)[:N]
    v = np.pad(v, (0, N - len(v)))
    # voice chain: rumble cut, gentle presence lift, RMS compressor, a touch of room
    v = filt(v, "high", 85)
    b, a = (lambda A, w0, al: (np.array([1 + al * A, -2 * np.cos(w0), 1 - al * A]) / (1 + al / A),
                               np.array([1 + al / A, -2 * np.cos(w0), 1 - al / A]) / (1 + al / A)))(
        10 ** (2.5 / 40), 2 * np.pi * 4200 / SR, np.sin(2 * np.pi * 4200 / SR) / 2)
    v = lfilter(b, a, v)
    env = np.sqrt(lfilter([1 - np.exp(-1 / (0.02 * SR))], [1, -np.exp(-1 / (0.02 * SR))], v ** 2)) + 1e-9
    thr = 10 ** (-24 / 20) * np.max(np.abs(v))
    gain = np.where(env > thr, (env / thr) ** (1 / 3.0 - 1), 1.0)
    gain = lfilter([1 - np.exp(-1 / (0.01 * SR))], [1, -np.exp(-1 / (0.01 * SR))], gain)
    v = v * gain
    vroom = fftconvolve(v, ir[0] * 0.5 + ir[1] * 0.5)[:N] * 0.05
    vs = np.vstack([v + vroom, v + vroom])
    # duck the bed while the voice talks (~ -8 dB music, ~ -4 dB effects)
    venv = np.sqrt(lfilter([1 - np.exp(-1 / (0.12 * SR))], [1, -np.exp(-1 / (0.12 * SR))], v ** 2))
    venv = np.clip(venv / (np.percentile(venv[venv > 1e-4], 70) + 1e-9), 0, 1)
    music_d = music * (1 - 0.6 * venv)
    sfx_d = sfx * (1 - 0.35 * venv)
    bed_d = music_d * 0.9 + sfx_d + wet * (1 - 0.5 * venv) * 0.55
    bed_d = np.vstack([filt(bed_d[0], "high", 28), filt(bed_d[1], "high", 28)])
    # balance: voice sits ~9 LU above the ducked bed
    lv = meter.integrated_loudness(vs.T)
    lb = meter.integrated_loudness(bed_d.T)
    mix = vs * 10 ** ((-16 - lv) / 20) + bed_d * 10 ** ((-25 - lb) / 20)
    write("iwan-mix.wav", master(mix))
