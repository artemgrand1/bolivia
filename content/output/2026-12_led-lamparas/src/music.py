#!/usr/bin/env python3
"""Original royalty-free cumbia-style loops (synthesized). Usage: music.py out.wav key_semitones seed"""
import sys, numpy as np, wave
SR = 44100
BPM = 98
beat = 60 / BPM
out, key, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = np.random.default_rng(seed)
bars = 24
N = int(SR * beat * 4 * bars) + SR
mix = np.zeros((N, 2))

def f(n): return 440 * 2 ** ((n - 69 + key) / 12)
def env(n, a=0.005, d=0.1, s=0.6, r=0.1, hold=None):
    t = np.arange(n) / SR
    e = np.minimum(t / a, 1) * (s + (1 - s) * np.exp(-t / d))
    rel = int(r * SR)
    if rel and rel < n: e[-rel:] *= np.linspace(1, 0, rel)
    return e
def add(sig, t, pan=0.0, g=1.0):
    i = int(t * SR); j = min(N, i + len(sig)); sig = sig[: j - i] * g
    mix[i:j, 0] += sig * (1 - pan) / 2 * 2 ** 0.5
    mix[i:j, 1] += sig * (1 + pan) / 2 * 2 ** 0.5
def lp(x, a):  # one-pole lowpass
    y = np.empty_like(x); acc = 0.0
    for k in range(len(x)): acc += a * (x[k] - acc); y[k] = acc
    return y

progs = [[(57, "m"), (62, "m"), (64, ""), (57, "m")],   # Am Dm E Am
         [(60, ""), (55, ""), (57, "m"), (53, "")],     # C G Am F
         [(62, "m"), (55, ""), (60, ""), (57, "m")]]    # Dm G C Am
prog = progs[seed % 3]
def chord(root, q):
    return [root, root + (3 if q == "m" else 4), root + 7]

# instruments
def bass(n, dur):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * f(n) * t) + 0.3 * np.sin(4 * np.pi * f(n) * t)
    return s * env(len(t), d=0.25, s=0.4, r=0.05)
def stab(notes, dur):
    t = np.arange(int(dur * SR)) / SR
    s = sum(np.sign(np.sin(2 * np.pi * f(n + 12) * t)) * 0.5 + np.sin(2 * np.pi * f(n + 12) * t) for n in notes)
    return lp(s, 0.15) * env(len(t), d=0.06, s=0.15, r=0.03) * 0.22
def guira(acc):
    n = int(0.09 * SR); x = rng.standard_normal(n)
    x = lp(x - lp(x, 0.3), 0.6)
    return x * env(n, a=0.002, d=0.03, s=0.0, r=0.0) * (0.10 if acc else 0.05)
def conga(pitch, g):
    n = int(0.25 * SR); t = np.arange(n) / SR
    fr = pitch * (1 + 0.6 * np.exp(-t * 40))
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 18) * g
def kick():
    n = int(0.3 * SR); t = np.arange(n) / SR
    fr = 55 * (1 + 2.5 * np.exp(-t * 30))
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 9) * 0.7
def lead(n, dur):
    t = np.arange(int(dur * SR)) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t)
    ph = 2 * np.pi * np.cumsum(f(n + 12) * vib) / SR
    s = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph))
    return s * env(len(t), a=0.02, d=0.3, s=0.7, r=0.06) * 0.18

scale = [0, 2, 3, 5, 7, 8, 10, 12]
for b in range(bars):
    t0 = b * 4 * beat
    root, q = prog[b % 4]
    notes = chord(root, q)
    for k in range(4):
        add(kick(), t0 + k * beat, 0, 0.9 if k in (0, 2) else 0.0)
    # bass: 1, 2&, 3, 4 (cumbia tumbao-ish)
    for pos, n in ((0, root - 24), (1.5, root - 17), (2, root - 24), (3, root - 17)):
        add(bass(n, beat * 0.9), t0 + pos * beat, 0, 0.55)
    # chord stabs on offbeats
    for k in range(4):
        add(stab(notes, beat * 0.4), t0 + (k + 0.5) * beat, -0.3, 1.0)
    # guira: 16ths pattern "chi-ki-chi"
    for s in range(16):
        if s % 4 in (0, 2, 3):
            add(guira(s % 4 == 0), t0 + s * beat / 4, 0.4)
    # congas
    for pos, p, g in ((1, 220, 0.25), (2.5, 180, 0.2), (3, 260, 0.28), (3.5, 220, 0.2)):
        add(conga(p, g), t0 + pos * beat, 0.25)
    # lead melody from bar 4 on, simple motif
    if b >= 4:
        motif = rng.choice(len(scale), size=6)
        for m, pos in enumerate((0, 0.5, 1, 2, 2.5, 3)):
            n = 57 + scale[motif[m]] if q == "m" else 57 + scale[motif[m]]
            # snap to chord tones on strong beats
            if pos in (0, 2): n = notes[m % 3]
            add(lead(n, beat * 0.45), t0 + pos * beat, -0.1, 1.0)

mix /= np.max(np.abs(mix)) + 1e-9
mix = np.tanh(mix * 1.4) * 0.85
data = (mix * 32767).astype(np.int16)
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
print(out, len(data) / SR)
