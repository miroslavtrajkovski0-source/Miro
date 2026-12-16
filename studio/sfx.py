"""Synthesised foley (no samples, no licence): every sound is made from noise and sine waves.

Beats ask for sounds in episode.json:  "sfx": [[0.40, "pop"], [0.55, "gulp"]]
(the time is a fraction of the beat when <= 1.0, otherwise seconds from the beat start).
"""
import numpy as np

SR = 24000


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _lp(x, cut):
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def _bp(x, lo, hi):
    return _lp(x, hi) - _lp(x, lo)


def _norm(x, peak):
    return (x / (np.abs(x).max() + 1e-9) * peak).astype(np.float32)


def whoosh(sec=0.4, seed=0):
    rng = np.random.default_rng(seed)
    t = _t(sec)
    n = rng.standard_normal(len(t))
    y = np.zeros_like(n)
    acc = 0.0
    cut = 0.02 + 0.22 * np.sin(np.pi * t / sec) ** 2
    for i in range(len(n)):
        acc += cut[i] * (n[i] - acc)
        y[i] = acc
    return _norm(y * np.sin(np.pi * t / sec) ** 1.5, 0.16)


def pop(seed=1):
    """Bubble-gum pop: sharp snap + a short rubbery 'tok'."""
    rng = np.random.default_rng(seed)
    t = _t(0.18)
    snap = _bp(rng.standard_normal(len(t)), 800, 6000) * np.exp(-t * 120)
    f = 320 * np.exp(-t * 18) + 140
    tok = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28)
    return _norm(snap * 1.4 + tok, 0.55)


def chew(seed=2, n=6, gap=0.22):
    """Wet, squishy chewing: soft clicks of filtered noise."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int((n * gap + 0.2) * SR))
    for k in range(n):
        t = _t(0.12)
        x = _bp(rng.standard_normal(len(t)), 300, 2200) * np.exp(-t * 35) * (0.7 + 0.3 * rng.random())
        s = int(k * gap * SR)
        out[s:s + len(x)] += x
    return _norm(out, 0.22)


def gasp(seed=3):
    rng = np.random.default_rng(seed)
    t = _t(0.45)
    x = _bp(rng.standard_normal(len(t)), 900, 5000)
    env = np.minimum(1, t / 0.08) * np.exp(-np.maximum(0, t - 0.15) * 9)
    return _norm(x * env, 0.2)


def gulp(seed=4):
    """Cartoon swallow: a wet click and a low 'glug' that drops in pitch."""
    rng = np.random.default_rng(seed)
    t = _t(0.42)
    f = 210 * np.exp(-t * 4.5) + 70
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t / 0.02) * np.exp(-t * 7)
    click = _bp(rng.standard_normal(len(t)), 400, 3000) * np.exp(-t * 60)
    return _norm(body + 0.5 * click, 0.6)


def squish(seed=5, sec=0.7):
    """Muscle squeeze: low wobbling, wet rumble."""
    rng = np.random.default_rng(seed)
    t = _t(sec)
    x = _lp(rng.standard_normal(len(t)), 420) * (1 + 0.6 * np.sin(2 * np.pi * 7 * t))
    tone = np.sin(2 * np.pi * (90 + 30 * np.sin(2 * np.pi * 3 * t)) * t) * 0.4
    env = np.sin(np.pi * t / sec) ** 1.2
    return _norm((x + tone) * env, 0.4)


def bubbles(seed=6, sec=1.2, count=7):
    """Fizzing acid: little rising 'blip' chirps."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(sec * SR))
    for _ in range(count):
        t = _t(rng.uniform(0.05, 0.11))
        f0 = rng.uniform(350, 900)
        f = f0 * (1 + 2.5 * t / t[-1])
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / t[-1])
        s = int(rng.uniform(0, sec - 0.12) * SR)
        out[s:s + len(x)] += x * rng.uniform(0.4, 1)
    return _norm(out, 0.18)


def plop(seed=7):
    """Something dropping into liquid."""
    t = _t(0.35)
    f = 180 + 700 * (1 - np.exp(-t * 14))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14) * np.minimum(1, t / 0.005)
    return _norm(x, 0.45)


def ding(seed=8):
    """Soft 'solved it' chime."""
    t = _t(1.1)
    x = sum(np.sin(2 * np.pi * f * t) * a * np.exp(-t * d) for f, a, d in ((1318.5, 1, 4), (1975.5, 0.5, 6), (2637, 0.25, 9)))
    return _norm(x * np.minimum(1, t / 0.003), 0.2)


def flush(seed=9):
    rng = np.random.default_rng(seed)
    t = _t(1.4)
    x = _bp(rng.standard_normal(len(t)), 150, 2500) * (1 + 0.5 * np.sin(2 * np.pi * 5 * t))
    env = np.minimum(1, t / 0.15) * np.exp(-np.maximum(0, t - 0.5) * 3)
    return _norm(x * env, 0.25)


SOUNDS = {"whoosh": whoosh, "pop": pop, "chew": chew, "gasp": gasp, "gulp": gulp, "squish": squish,
          "bubbles": bubbles, "plop": plop, "ding": ding, "flush": flush}


def make(name):
    return SOUNDS[name]()
