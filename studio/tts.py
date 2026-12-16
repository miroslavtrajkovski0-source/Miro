"""Narration with Kokoro (free, local, CPU). One WAV per beat + timing.json.

    python -m studio.tts episodes/<id>
"""
import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from .config import load_episode

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
SR = 24000
TAIL = 0.18  # breath after each beat, seconds


def ensure_models(model_dir):
    model_dir.mkdir(parents=True, exist_ok=True)
    for name in MODEL_FILES:
        dst = model_dir / name
        if not dst.exists():
            print(f"[tts] downloading {name}", flush=True)
            urllib.request.urlretrieve(MODEL_URL + name, dst)
    return [model_dir / n for n in MODEL_FILES]


def word_times(text, dur):
    """Approximate per-word timings by character weight (good enough for 2-3 word captions)."""
    words = text.split()
    weights = [len(re.sub(r"\W", "", w)) + 1.5 + (2.0 if w[-1:] in ",.;:!?" else 0) for w in words]
    total = sum(weights) or 1
    t, out = 0.0, []
    for w, k in zip(words, weights):
        d = dur * k / total
        out.append({"w": w, "s": round(t, 3), "e": round(t + d, 3)})
        t += d
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--models", default=os.environ.get("KOKORO_DIR", "models"))
    a = ap.parse_args(argv)
    from kokoro_onnx import Kokoro

    ep_dir = Path(a.episode)
    ep = load_episode(ep_dir)
    out = ep_dir / "build" / "audio"
    out.mkdir(parents=True, exist_ok=True)
    tim_path = out / "timing.json"
    timing = json.loads(tim_path.read_text()) if tim_path.exists() else {}
    k = Kokoro(*map(str, ensure_models(Path(a.models))))
    voice, lang, speed = ep.get("voice", "am_michael"), ep.get("lang", "en-us"), ep.get("speed", 1.08)
    for bid, beat in ep["_beats"].items():
        text = beat["say"].strip()
        wav = out / f"{bid}.wav"
        if bid in timing and timing[bid].get("text") == text and wav.exists():
            speech_len = sf.info(wav).duration
            timing[bid]["dur"] = round(max(beat.get("min_dur", 0), speech_len), 3)
            continue
        samples, sr = k.create(text, voice=voice, speed=speed, lang=lang)
        samples = np.concatenate([samples, np.zeros(int(TAIL * sr), dtype=samples.dtype)])
        sf.write(wav, samples, sr)
        speech = len(samples) / sr - TAIL
        dur = max(beat.get("min_dur", 0), len(samples) / sr)
        timing[bid] = {"text": text, "dur": round(dur, 3), "words": word_times(text, speech)}
        print(f"[tts] {bid} {dur:.2f}s", flush=True)
    tim_path.write_text(json.dumps(timing, indent=1))
    total = sum(timing[b]["dur"] for b in ep["_beats"])
    print(f"[tts] total narration {total / 60:.2f} min", flush=True)


if __name__ == "__main__":
    main()
