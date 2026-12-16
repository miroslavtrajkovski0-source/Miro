"""Original background music, synthesised from scratch (no samples, no licence needed).

    python -m studio.music episodes/<id>   -> episodes/<id>/build/music.wav

A calm, curious loop: pad chords + plucked arpeggio + soft kick/hat. Settings come
from episode.json "music": {"bpm": 96, "key": "C", "mood": "curious", "seed": 1}.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
NOTES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
PROGRESSIONS = {
    "curious": [(0, "maj"), (9, "min"), (5, "maj"), (7, "maj")],   # I vi IV V
    "mystery": [(9, "min"), (5, "maj"), (0, "maj"), (7, "maj")],   # vi IV I V
    "tense": [(9, "min"), (7, "maj"), (5, "maj"), (4, "maj")],     # vi V IV III
    "playful": [(0, "maj"), (7, "maj"), (9, "min"), (5, "maj")],   # I V vi IV, bright and light
}
CHORD = {"maj": (0, 4, 7), "min": (0, 3, 7)}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def adsr(n, a=0.01, d=0.1, s=0.6, r=0.2):
    t = np.arange(n) / SR
    L = n / SR
    env = np.where(t < a, t / a, np.where(t < a + d, 1 - (1 - s) * (t - a) / d, s))
    rel = np.clip((L - t) / r, 0, 1)
    return env * rel


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):  # small one-pole filter; fine for a 40 s loop
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def pad(freqs, n):
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0.0, 0.12):  # detuned soft saws (few harmonics)
            ff = f * 2 ** (det / 12)
            for h in range(1, 6):
                x += np.sin(2 * np.pi * ff * h * t) / (h * 1.6)
    return x * adsr(n, a=0.6, d=0.5, s=0.8, r=0.8) / (len(freqs) * 6)


def pluck(f, n):
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) + 0.15 * np.sin(6 * np.pi * f * t))
    env = np.exp(-t * 7) * np.minimum(1, t / 0.004) * np.clip((n / SR - t) / 0.03, 0, 1)
    return lowpass(x, 3500) * env * 0.5


def kick(n):
    t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * np.minimum(1, t / 0.002) * np.clip((n / SR - t) / 0.02, 0, 1)


def hat(n, rng):
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = x - lowpass(x, 6000)
    return x * np.exp(-t * 60) * 0.25


def epiano(f, n):
    """Soft electric-piano note: sine + a quiet bell partial, fast attack, gentle decay."""
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6) \
        + 0.08 * np.sin(2 * np.pi * 3.98 * f * t) * np.exp(-t * 14)
    return x * np.minimum(1, t / 0.006) * np.exp(-t * 2.2) * np.clip((n / SR - t) / 0.05, 0, 1)


def shaker(n, rng):
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = x - lowpass(x, 5000)
    return x * np.minimum(1, t / 0.01) * np.exp(-t * 45) * 0.18


def playful_loop(bpm, key, seed, bars):
    """Light, bouncy underscore for explainers: e-piano offbeat chords, round bass, shaker."""
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    bar_n = int(4 * beat * SR)
    out = np.zeros(bar_n * bars)
    root = 60 + NOTES[key]
    prog = PROGRESSIONS["playful"]
    q, e = bar_n // 4, bar_n // 8
    for b in range(bars):
        deg, kind = prog[b % 4]
        notes = [root + deg + i for i in CHORD[kind]]
        notes = [m - 12 if m > root + 9 else m for m in notes]
        s = b * bar_n
        for k in (0, 3, 6):  # syncopated stabs: 1, the "and" of 2, 4
            st = s + k * e
            L = min(e * 2, len(out) - st)
            for m in notes:
                out[st:st + L] += epiano(hz(m), L) * 0.12
        for k, (off, mul) in enumerate(((0, 0), (3, 0), (4, 7), (6, 12))):  # bass: root, root, fifth, octave
            st = s + off * e
            L = min(e * (3 if k == 0 else 2), len(out) - st)
            out[st:st + L] += np.sin(2 * np.pi * hz(root + deg - 24 + mul) * np.arange(L) / SR) * adsr(L, 0.01, 0.15, 0.5, 0.05) * 0.3
        if b >= 1:
            for k in range(8):
                st = s + k * e
                out[st:st + e] += shaker(e, rng) * (1.0 if k % 2 else 0.6)
        if b >= 2:
            for k in (0, 2):
                st = s + k * q
                out[st:st + q] += kick(q) * 0.25
    return out


def make_loop(bpm=96, key="C", mood="curious", seed=1, bars=16):
    if mood == "playful":
        out = playful_loop(bpm, key, seed, bars)
        out = out / (np.abs(out).max() + 1e-9) * 0.8
        d = int(0.011 * SR)
        right = np.concatenate([np.zeros(d), out[:-d]])
        return np.stack([out, 0.85 * right + 0.15 * out], 1).astype(np.float32)
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    bar_n = int(4 * beat * SR)
    total = bar_n * bars
    out = np.zeros(total)
    root = 48 + NOTES[key]
    prog = PROGRESSIONS.get(mood, PROGRESSIONS["curious"])
    arp_pattern = [0, 1, 2, 1, 0, 2, 1, 2]
    for b in range(bars):
        deg, kind = prog[b % 4]
        notes = [root + deg + i for i in CHORD[kind]]
        s = b * bar_n
        out[s:s + bar_n] += pad([hz(m) for m in notes], bar_n) * 0.9
        out[s:s + bar_n] += np.sin(2 * np.pi * hz(notes[0] - 12) * np.arange(bar_n) / SR) * adsr(bar_n, 0.05, 0.3, 0.5, 0.3) * 0.25
        if b >= 2:  # arpeggio enters after 2 bars
            step = bar_n // 8
            for k, idx in enumerate(arp_pattern):
                m = notes[idx] + 12 + (12 if (b // 4) % 2 and k % 4 == 3 else 0)
                st = s + k * step
                out[st:st + step * 2] += pluck(hz(m), min(step * 2, total - st)) * 0.22
        if b >= 4:  # light drums after 4 bars
            q = bar_n // 4
            for k in range(4):
                st = s + k * q
                if k in (0, 2):
                    out[st:st + q] += kick(q) * 0.35
                out[st + q // 2:st + q] += hat(q - q // 2, rng) * 0.3
    # gentle stereo-ish width via short delay, normalise
    out = out / (np.abs(out).max() + 1e-9) * 0.8
    fade = int(0.02 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    d = int(0.011 * SR)
    right = np.concatenate([np.zeros(d), out[:-d]])
    return np.stack([out, 0.85 * right + 0.15 * out], 1).astype(np.float32)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    a = ap.parse_args(argv)
    ep_dir = Path(a.episode)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    cfg = {"bpm": 96, "key": "C", "mood": "curious", "seed": 1, **ep.get("music", {})}
    dst = ep_dir / "build" / "music.wav"
    dst.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dst, make_loop(cfg["bpm"], cfg["key"], cfg["mood"], cfg["seed"]), SR)
    print(f"[music] {dst} ({cfg})")


if __name__ == "__main__":
    main()
